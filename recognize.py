import cv2
import sqlite3
import re
import easyocr
from pyzbar.pyzbar import decode
from PIL import Image
from rapidfuzz import fuzz, process
import numpy as np
from functools import lru_cache
from failure_log import log_failed_case
from warning_flags import extract_warning_flags


def normalize_name(name):
    name = str(name).upper()
    name = re.sub(r"[^\w\s]", " ", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip()

# كلمات ملح/شكل كيميائي/روابط بتفرق بين اسم المادة الفعالة في جدول drugs
# واسمها في formulary_details (خصوصًا في الأدوية المركّبة من أكتر من مادة فعالة،
# زي "metformin hcl + sitagliptin" مقابل "sitagliptin and metformin hydrochloride").
# بنشيلها عشان نعمل مطابقة بالمواد الفعالة الأساسية بس، مش بالنص الحرفي بالظبط.
SALT_NOISE_WORDS = {
    "AND", "ORAL", "HYDROCHLORIDE", "HCL", "SODIUM", "POTASSIUM", "SULFATE",
    "SULPHATE", "PHOSPHATE", "MALEATE", "BESYLATE", "CITRATE", "ACETATE",
    "TARTRATE", "MESYLATE", "FUMARATE", "SUCCINATE", "HEMIFUMARATE",
    "DIHYDRATE", "MONOHYDRATE", "ANHYDROUS",
}


def core_active_tokens(name):
    """مجموعة (set) من أسماء المواد الفعالة الأساسية بعد شيل كلمات الملح/الروابط،
    عشان نقدر نلاقي تطابق حتى لو ترتيب الكلمات أو صيغة الملح مختلفة."""
    words = normalize_name(name).split(" ")
    words = frozenset(w for w in words if w and w not in SALT_NOISE_WORDS)
    return words


_ACTIVE_NORM_INDEX = None


def _build_active_norm_index():
    """بيبني (مرة واحدة بس، ومتخزن) خريطة من "مجموعة المواد الفعالة الأساسية"
    لـ active_norm الأصلي في formulary_details، عشان نستخدمها كـ fallback
    لما المطابقة الحرفية الكاملة متلاقيش حاجة (حالة الأدوية المركّبة غالبًا)."""
    global _ACTIVE_NORM_INDEX
    if _ACTIVE_NORM_INDEX is not None:
        return _ACTIVE_NORM_INDEX

    index = {}
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT active_norm FROM formulary_details WHERE active_norm IS NOT NULL")
    for (active_norm,) in cursor.fetchall():
        key = core_active_tokens(active_norm)
        if key and key not in index:
            index[key] = active_norm
    conn.close()
    _ACTIVE_NORM_INDEX = index
    return index


DB_PATH = "data/processed/drugs.db"
OCR_CONFIDENCE_THRESHOLD = 0.35
MATCH_THRESHOLD = 75
MIN_TEXT_LENGTH_FOR_MATCH = 4

OCR_MIN_TEXT_LENGTH_FOR_MATCH = 5
OCR_MATCH_THRESHOLD = 85
OCR_CONFIDENT_AVG_SCORE_THRESHOLD = 90

print("جاري تحميل نموذج EasyOCR...")
reader = easyocr.Reader(['en', 'ar'])
print("تم التحميل.\n")


def load_drug_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, arabic, active, barcode, slug,
               uses_summary, uses_summary_en,
               warnings_summary, warnings_summary_en,
               warning_high_blood_pressure, warning_diabetes, warning_pregnancy,
               warning_lactation, warning_kidney, warning_liver, warning_heart,
               manufacturer, drug_class, drug_class_ar, category, route, route_ar, scientific_name,
               image_local, price, scientific_name_ar, manufacturer_ar, matched_fda_ingredients,
               company, units
        FROM drugs
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows

DRUG_ROWS = load_drug_database()


def get_local_drug_info(row):
    info = {
        "uses_summary": row[5],
        "uses_summary_en": row[6],
        "warnings_summary": row[7],
        "warnings_summary_en": row[8],
        "warning_high_blood_pressure": row[9],
        "warning_diabetes": row[10],
        "warning_pregnancy": row[11],
        "warning_lactation": row[12],
        "warning_kidney": row[13],
        "warning_liver": row[14],
        "warning_heart": row[15],
        "manufacturer": row[16],
        "drug_class": row[17],
        "drug_class_ar": row[18],
        "category": row[19],
        "route": row[20],
        "route_ar": row[21],
        "scientific_name": row[22],
        "image_local": row[23],
        "price": row[24],
        "scientific_name_ar": row[25],
        "manufacturer_ar": row[26],
        "company": row[28] if len(row) > 28 else None,
        "units": row[29] if len(row) > 29 else None,
    }
    matched_fda = row[27] if len(row) > 27 else None
    info.update(get_supplementary_dosage_storage(row[2], matched_fda))
    return info


_EDA_SIMILARS_INDEX = None


def _load_eda_similars_index():
    """بيحمّل جدول eda_similars (بيانات هيئة الدواء المصرية الرسمية عن
    الأدوية المتشابهة/البدائل) مرة واحدة بس ويخزّنه في الذاكرة. لو الجدول
    لسه مش موجود (import_eda_similars.py لسه ما اتشغلش)، بيرجع [] بهدوء
    من غير ما يوقّف التطبيق."""
    global _EDA_SIMILARS_INDEX
    if _EDA_SIMILARS_INDEX is not None:
        return _EDA_SIMILARS_INDEX
    index = []
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT trade_name, similars, similars_images, alternatives,
                   alternatives_images, similars_images_local, alternatives_images_local
            FROM eda_similars
            """
        )
        for row in cursor.fetchall():
            index.append({
                "trade_name": row[0],
                "trade_name_key": extract_letters_only(row[0]),
                "similars": row[1],
                "similars_images": row[2],
                "alternatives": row[3],
                "alternatives_images": row[4],
                "similars_images_local": row[5],
                "alternatives_images_local": row[6],
            })
        conn.close()
    except sqlite3.OperationalError:
        pass
    _EDA_SIMILARS_INDEX = index
    return index


def _local_image_to_url(raw_path):
    """بيحوّل مسار محلي زي 'images\\1A1.jpg' (جاي من ملف الهيئة زي ما هو)
    لمسار نسبي يعرف الفرونت إند يجيبه من السيرفر بتاعنا إحنا (عن طريق
    route جديد /eda_images/<اسم الملف> في app.py)."""
    if not raw_path:
        return None
    filename = raw_path.replace("\\", "/").split("/")[-1]
    return f"/eda_images/{filename}" if filename else None


def _parse_eda_list(raw_names, raw_images_remote, raw_images_local):
    """بيحوّل نص خام (أسماء متفصولة بـ | ، وصور متفصولة بـ ;) لقايمة
    عناصر {name, image}، بمحاذاة كل اسم بالصورة اللي في نفس ترتيبه.
    الأولوية للصورة المحلية (عندنا إحنا، أضمن وأسرع)، وإلا برجع لرابط
    الهيئة الخارجي لو موجود."""
    if not raw_names:
        return []
    names = [n.strip() for n in re.split(r"[|\n]", raw_names) if n.strip()]
    remote_imgs = [i.strip() for i in (raw_images_remote or "").split(";") if i.strip()]
    local_imgs = [i.strip() for i in (raw_images_local or "").split(";") if i.strip()]
    results = []
    for i, name in enumerate(names):
        img = _local_image_to_url(local_imgs[i]) if i < len(local_imgs) else None
        if not img and i < len(remote_imgs):
            img = remote_imgs[i]
        results.append({"name": name, "image": img})
    return results


def get_eda_official_alternatives(drug_name_ar, drug_name_en, limit=3):
    """بيدوّر على بدائل رسمية من هيئة الدواء المصرية (EDA Similars) بمطابقة
    تقريبية (fuzzy) لاسم الدواء التجاري — لأن أسماء EDA فيها خلط عربي/
    إنجليزي وكلمات وصفية زيادة (زي "FLEXPEN"، "PREFILLD PEN")، فمطابقة
    حرفية كاملة هتفشل غالبًا. لو مفيش تطابق كويس (أعلى من العتبة)، بترجع
    [] عشان get_alternatives يرجع تلقائيًا لطريقة المادة الفعالة القديمة."""
    index = _load_eda_similars_index()
    if not index:
        return []

    candidates = [item["trade_name_key"] for item in index]
    best_score, best_item = 0, None
    for name in filter(None, [drug_name_ar, drug_name_en]):
        key = extract_letters_only(name)
        if not key:
            continue
        match = process.extractOne(key, candidates, scorer=fuzz.token_set_ratio)
        if match and match[1] > best_score:
            best_score, best_item = match[1], index[match[2]]

    if not best_item or best_score < 80:
        return []

    combined = (
        _parse_eda_list(
            best_item["alternatives"], best_item["alternatives_images"], best_item["alternatives_images_local"]
        )
        + _parse_eda_list(
            best_item["similars"], best_item["similars_images"], best_item["similars_images_local"]
        )
    )
    return combined[:limit]


@lru_cache(maxsize=2048)
def get_alternatives(active_name, exclude_slug=None, limit=5, drug_name_ar=None, drug_name_en=None):
    """بيرجع أدوية بديلة. الأولوية لبدائل هيئة الدواء المصرية الرسمية
    (EDA Similars) لو الدواء مذكور عندها، وإلا برجع لنفس الطريقة القديمة
    (أدوية بنفس المادة الفعالة من جدول drugs)."""
    if drug_name_ar or drug_name_en:
        eda_alts = get_eda_official_alternatives(drug_name_ar, drug_name_en, limit=3)
        if eda_alts:
            return [
                {
                    "name": a["name"],
                    "arabic": a["name"],
                    "manufacturer": None,
                    "slug": None,
                    "image": a.get("image"),
                    "source": "eda_official",
                }
                for a in eda_alts
            ]

    if not active_name:
        return []
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT name, arabic, manufacturer, slug FROM drugs WHERE active = ? AND slug != ? LIMIT ?",
        (active_name, exclude_slug or "", limit),
    )
    rows = cursor.fetchall()
    conn.close()
    return [
        {"name": r[0], "arabic": r[1], "manufacturer": r[2], "slug": r[3], "source": "active_ingredient"}
        for r in rows
    ]


@lru_cache(maxsize=2048)
def get_supplementary_dosage_storage(active_name, matched_fda_ingredients=None):
    """بيجيب الجرعة والتخزين وموانع الاستعمال وتفاعلات الأدوية وبيانات الدكتور الإضافية من formulary_details"""
    if not active_name:
        return {}
    norm_active = normalize_name(active_name)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT dosage_regimen, storage, contraindications, drug_interactions,
               pediatric_use, side_effects, frequency_ar,
               warnings_precautions, monitoring_parameters, dosage_adjustment,
               contraindications_ar, contraindications_tags,
               interaction_avoid_ar, interaction_modify_ar,
               interaction_monitor_ar, food_interactions_ar,
               dosing_category, dosage_ar, dose_per_kg_mg, max_single_dose_mg,
               frequency_per_day, min_age_years, renal_hepatic_ar, storage_ar,
               common_side_effects_ar, serious_side_effects_ar
        FROM formulary_details WHERE active_norm = ? LIMIT 1
        """,
        (norm_active,),
    )
    row = cursor.fetchone()

    if not row:
        index = _build_active_norm_index()

        fallback_norm = None
        if matched_fda_ingredients:
            fda_key = frozenset(
                normalize_name(part) for part in matched_fda_ingredients.split("|") if part.strip()
            )
            fallback_norm = index.get(fda_key)

        if not fallback_norm:
            key = core_active_tokens(active_name)
            fallback_norm = index.get(key) if key else None

        if fallback_norm:
            cursor.execute(
                """
                SELECT dosage_regimen, storage, contraindications, drug_interactions,
                       pediatric_use, side_effects, frequency_ar,
                       warnings_precautions, monitoring_parameters, dosage_adjustment,
                       contraindications_ar, contraindications_tags,
                       interaction_avoid_ar, interaction_modify_ar,
                       interaction_monitor_ar, food_interactions_ar,
                       dosing_category, dosage_ar, dose_per_kg_mg, max_single_dose_mg,
                       frequency_per_day, min_age_years, renal_hepatic_ar, storage_ar,
                       common_side_effects_ar, serious_side_effects_ar
                FROM formulary_details WHERE active_norm = ? LIMIT 1
                """,
                (fallback_norm,),
            )
            row = cursor.fetchone()

    conn.close()
    if not row:
        return {}
    return {
        "dosage_regimen": row[0],
        "storage": row[1],
        "contraindications": row[2],
        "drug_interactions": row[3],
        "pediatric_use": row[4],
        "side_effects": row[5],
        "frequency_ar": row[6],
        "warnings_precautions": row[7],
        "monitoring_parameters": row[8],
        "dosage_adjustment": row[9],
        "contraindications_ar": row[10],
        "contraindications_tags": row[11],
        "interaction_avoid_ar": row[12],
        "interaction_modify_ar": row[13],
        "interaction_monitor_ar": row[14],
        "food_interactions_ar": row[15],
        "dosing_category": row[16],
        "dosage_ar": row[17],
        "dose_per_kg_mg": row[18],
        "max_single_dose_mg": row[19],
        "frequency_per_day": row[20],
        "min_age_years": row[21],
        "renal_hepatic_ar": row[22],
        "storage_ar": row[23],
        "common_side_effects_ar": row[24],
        "serious_side_effects_ar": row[25],
    }


def build_flags_from_local_data(formulary):
    if not formulary:
        return []
    flag_map = [
        ("warning_high_blood_pressure", "⚠️ تحذير لمرضى ارتفاع ضغط الدم"),
        ("warning_diabetes", "⚠️ تحذير لمرضى السكر"),
        ("warning_kidney", "⚠️ تحذير لمرضى الكلى"),
        ("warning_liver", "⚠️ تحذير لمرضى الكبد"),
        ("warning_heart", "⚠️ تحذير لمرضى القلب"),
    ]
    flags = []
    for key, label in flag_map:
        value = formulary.get(key)
        if value in (1, "1", True):
            flags.append({"label_ar": label})
    return flags


def build_pllr_section(formulary):
    formulary = formulary or {}
    pregnancy_flag = formulary.get("warning_pregnancy") in (1, "1", True)
    lactation_flag = formulary.get("warning_lactation") in (1, "1", True)

    return {
        "pregnancy": {
            "has_warning": pregnancy_flag,
            "text": (
                "⚠️ هذا الدواء له تحذير مسجّل خاص بالاستخدام أثناء الحمل — "
                "لا يُستخدم أثناء الحمل إلا بإشراف طبيب."
                if pregnancy_flag else
                "لا يوجد تحذير خاص مسجّل لدينا حول الحمل لهذا الدواء — "
                "لكن استشيري الطبيب دائمًا قبل استخدام أي دواء أثناء الحمل."
            ),
        },
        "lactation": {
            "has_warning": lactation_flag,
            "text": (
                "⚠️ هذا الدواء له تحذير مسجّل خاص بالاستخدام أثناء الرضاعة الطبيعية — "
                "لا يُستخدم أثناء الرضاعة إلا بإشراف طبيب."
                if lactation_flag else
                "لا يوجد تحذير خاص مسجّل لدينا حول الرضاعة لهذا الدواء — "
                "لكن استشيري الطبيب دائمًا قبل استخدام أي دواء أثناء الرضاعة."
            ),
        },
        "reproductive_potential": {
            "data_available": False,
            "text": (
                "لا تتوفر لدينا حاليًا بيانات عن تأثير هذا الدواء على الخصوبة "
                "أو ضرورة استخدام وسيلة منع حمل أثناء العلاج — هذا الجزء يحتاج "
                "مصدر بيانات رسمي إضافي (مثل DailyMed) لم يُضَف بعد."
            ),
        },
    }


def normalize_arabic(text):
    text = str(text)
    text = re.sub(r"[إأآا]", "ا", text)
    text = re.sub(r"ة", "ه", text)
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = re.sub(r"ى", "ي", text)
    return text


CONDITION_FLAG_MAP = {
    "diabetes": ("warning_diabetes", "عندك سكر، والدواء ده ليه تحذير خاص لمرضى السكر"),
    "hypertension": ("warning_high_blood_pressure", "عندك ضغط مرتفع، والدواء ده ليه تحذير خاص لمرضى الضغط"),
    "pregnancy": ("warning_pregnancy", "انتِ حامل، والدواء ده ليه تحذير أثناء الحمل"),
    "lactation": ("warning_lactation", "بترضعي، والدواء ده ليه تحذير أثناء الرضاعة"),
    "kidney": ("warning_kidney", "عندك مرض كلى، والدواء ده ليه تحذير خاص لمرضى الكلى"),
    "liver": ("warning_liver", "عندك مرض كبد، والدواء ده ليه تحذير خاص لمرضى الكبد"),
    "heart": ("warning_heart", "عندك مرض قلب، والدواء ده ليه تحذير خاص لمرضى القلب"),
}

ALLERGY_KEYWORDS = {
    "penicillin": {
        "label_ar": "حساسية من البنسلين ومجموعته",
        "keywords": [
            "بنسلين", "اموكسيسيلين", "أموكسيسيلين", "اموكسيسلين",
            "penicillin", "amoxicillin", "ampicillin", "augmentin",
        ],
    },
    "aspirin_nsaid": {
        "label_ar": "حساسية من الأسبرين/مضادات الالتهاب (NSAIDs)",
        "keywords": [
            "اسبرين", "أسبرين", "ايبوبروفين", "إيبوبروفين", "ديكلوفيناك",
            "nsaid", "aspirin", "ibuprofen", "diclofenac",
        ],
    },
    "sulfa": {
        "label_ar": "حساسية من أدوية السلفا",
        "keywords": ["سلفا", "sulfa", "sulfonamide", "sulfamethoxazole"],
    },
}

TEXT_CONDITION_KEYWORDS = {
    "asthma": {
        "label_ar": "الربو أو الحساسية الصدرية",
        "keywords": ["ربو", "حساسية صدرية", "asthma", "bronchospasm", "bronchial"],
    },
    "epilepsy": {
        "label_ar": "الصرع",
        "keywords": ["صرع", "تشنج", "epilepsy", "seizure", "convulsion"],
    },
    "peptic_ulcer": {
        "label_ar": "القرحة أو مشاكل الجهاز الهضمي",
        "keywords": ["قرحة", "قرحه", "جهاز هضمي", "ulcer", "peptic", "gastric", "gi bleeding"],
    },
    "thyroid": {
        "label_ar": "مشاكل الغدة الدرقية",
        "keywords": ["غدة درقية", "غده درقيه", "الدرقية", "thyroid", "hyperthyroid", "hypothyroid"],
    },
}


def _normalize_for_search(text):
    return normalize_arabic(str(text or "")).lower()


@lru_cache(maxsize=2048)
def _get_openfda_enrichment_text(matched_fda_ingredients):
    if not matched_fda_ingredients:
        return ""
    parts = [p.strip() for p in matched_fda_ingredients.split("|") if p.strip()]
    if not parts:
        return ""
    texts = []
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        placeholders = ",".join("?" for _ in parts)
        cursor.execute(f"""
            SELECT contraindications, warnings, warnings_and_cautions, boxed_warning,
                   drug_interactions, pregnancy, nursing_mothers
            FROM openfda_enrichment
            WHERE ingredient_key IN ({placeholders}) AND found = 1
        """, parts)
        for row in cursor.fetchall():
            texts.extend(filter(None, row))
        conn.close()
    except sqlite3.OperationalError:
        pass
    return " ".join(texts)


def _split_free_text_terms(text):
    return [t.strip() for t in re.split(r"[،,\n]+", text or "") if len(t.strip()) >= 3]


def _resolve_med_name_to_slug(name, exclude_slug=None, min_score=85):
    name = (name or "").strip()
    if not name:
        return None
    matches = search_suggestions(name, limit=1)
    if not matches:
        return None
    best = matches[0]
    if best["score"] < min_score:
        return None
    candidate_slug = best["row"][4]
    if candidate_slug == exclude_slug:
        return None
    return candidate_slug


def check_user_contraindications(slug, profile):
    profile = profile or {}
    row = SLUG_LOOKUP.get(slug)
    if not row:
        return {"flagged": False, "reasons": []}

    info = get_local_drug_info(row)
    reasons = []

    conditions = set(profile.get("conditions") or [])
    repro = profile.get("reproductive") or {}
    if repro.get("possible_pregnancy") or repro.get("pregnant_now"):
        conditions.add("pregnancy")
    if repro.get("breastfeeding"):
        conditions.add("lactation")

    for cond in conditions:
        mapping = CONDITION_FLAG_MAP.get(cond)
        if not mapping:
            continue
        flag_key, label = mapping
        if info.get(flag_key) in (1, "1", True):
            reasons.append({"type": "condition", "label_ar": f"⚠️ {label}"})

    matched_fda_ingredients = row[27] if len(row) > 27 else None
    openfda_text = _get_openfda_enrichment_text(matched_fda_ingredients)

    haystack = _normalize_for_search(" ".join(filter(None, [
        info.get("contraindications_ar"), info.get("contraindications"),
        info.get("contraindications_tags"), info.get("warnings_precautions"),
        info.get("food_interactions_ar"), openfda_text,
    ])))

    for cond in conditions:
        entry = TEXT_CONDITION_KEYWORDS.get(cond)
        if not entry:
            continue
        if haystack and any(_normalize_for_search(kw) in haystack for kw in entry["keywords"]):
            reasons.append({
                "type": "condition_text",
                "label_ar": f"⚠️ عندك {entry['label_ar']}، والدواء ده مذكور في بيانات موانع الاستعمال/التحذيرات بتاعته (فحص تقريبي بالكلمات المفتاحية)",
            })

    renal_hepatic_text = (info.get("renal_hepatic_ar") or "").strip()
    if renal_hepatic_text and ("kidney" in conditions or "liver" in conditions):
        reasons.append({
            "type": "renal_hepatic_note",
            "label_ar": f"ℹ️ بما إن عندك مشكلة في الكبد/الكلى، في تعديل جرعة مسجّل لهذا الدواء: {renal_hepatic_text}",
        })

    age = profile.get("age")
    min_age = info.get("min_age_years")
    try:
        if age is not None and min_age not in (None, ""):
            age_f, min_age_f = float(age), float(min_age)
            if age_f < min_age_f:
                reasons.append({
                    "type": "age",
                    "label_ar": f"⚠️ السن المسجل عندك ({age_f:g} سنة) أقل من السن الأدنى الموصى بيه لهذا الدواء ({min_age_f:g} سنة)",
                })
    except (TypeError, ValueError):
        pass

    for allergy_key in set(profile.get("allergies") or []):
        entry = ALLERGY_KEYWORDS.get(allergy_key)
        if not entry:
            continue
        if any(_normalize_for_search(kw) in haystack for kw in entry["keywords"]):
            reasons.append({
                "type": "allergy",
                "label_ar": f"⚠️ عندك {entry['label_ar']}، والدواء ده مذكور في بيانات موانع الاستعمال/التحذيرات بتاعته",
            })

    drug_identity = _normalize_for_search(" ".join(filter(None, [row[0], row[1], row[2]])))
    for item in (profile.get("allergy_drugs") or []):
        name = _normalize_for_search((item or {}).get("name"))
        if len(name) >= 3 and name in drug_identity:
            reaction = (item or {}).get("reaction") or ""
            reasons.append({
                "type": "specific_drug_allergy",
                "label_ar": f"⚠️ أنت مسجّل إن عندك حساسية من دواء بنفس اسم/مادة هذا الدواء" + (f" (رد الفعل اللي ذكرته: {reaction})" if reaction else ""),
            })

    for item in (profile.get("past_reactions") or []):
        name = _normalize_for_search((item or {}).get("name"))
        if len(name) >= 3 and name in drug_identity:
            reaction = (item or {}).get("reaction") or ""
            reasons.append({
                "type": "past_reaction",
                "label_ar": f"ℹ️ أنت ذكرت إنه حصلك قبل كده أعراض مزعجة مع دواء بنفس الاسم ده" + (f": {reaction}" if reaction else "") + " — مش حساسية مناعية بالضرورة، بس يستاهل تستشير الصيدلي",
            })

    for term in _split_free_text_terms(profile.get("other_allergies_text")):
        if haystack and _normalize_for_search(term) in haystack:
            reasons.append({
                "type": "other_allergy",
                "label_ar": f"⚠️ ذكرت إن عندك حساسية من \"{term}\" — ده مذكور في بيانات موانع الاستعمال بتاعة الدواء ده (فحص تقريبي)",
            })

    for term in _split_free_text_terms(profile.get("supplements_text")):
        if haystack and _normalize_for_search(term) in haystack:
            reasons.append({
                "type": "supplement",
                "label_ar": f"⚠️ ذكرت إنك بتاخد \"{term}\" — ده مذكور في بيانات تفاعلات/تحذيرات الدواء ده (فحص تقريبي، استشر الصيدلي)",
            })

    if profile.get("smoking") and haystack:
        if any(_normalize_for_search(kw) in haystack for kw in ["تدخين", "دخان", "smoking", "tobacco"]):
            reasons.append({
                "type": "smoking",
                "label_ar": "⚠️ أنت مدخّن، وفي تحذير/ملاحظة مسجّلة عن التدخين مع هذا الدواء",
            })
    if profile.get("alcohol") and haystack:
        if any(_normalize_for_search(kw) in haystack for kw in ["كحول", "alcohol"]):
            reasons.append({
                "type": "alcohol",
                "label_ar": "⚠️ أنت ذكرت إنك بتشرب كحول، وفي تحذير/ملاحظة مسجّلة عن الكحول مع هذا الدواء",
            })

    for med_name in (profile.get("current_meds") or []):
        other_slug = _resolve_med_name_to_slug(med_name, exclude_slug=slug)
        if not other_slug:
            continue
        interaction = check_interaction(slug, other_slug)
        if interaction.get("warning"):
            reasons.append({
                "type": "interaction",
                "label_ar": f"⚠️ {interaction['warning']} (من ضمن أدويتك الحالية المسجّلة)",
            })

    for term in _split_free_text_terms(profile.get("other_text")):
        if haystack and _normalize_for_search(term) in haystack:
            reasons.append({
                "type": "text",
                "label_ar": f"⚠️ ذكرت \"{term}\" في ملفك الصحي — ده مذكور في بيانات موانع الاستعمال بتاعة الدواء ده (فحص تقريبي، استشر الصيدلي للتأكد)",
            })

    return {"flagged": len(reasons) > 0, "reasons": reasons}


def extract_letters_only(text):
    text = normalize_arabic(str(text))
    text = re.sub(r"\d+", "", text)
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


_DOSAGE_FORM_SPLIT_RE = re.compile(
    r"\d|mg\b|ml\b|gm\b|mcg\b|iu\b|tablet|tablets|capsule|capsules|cap\b|caps\b|"
    r"syrup|suspension|solution|injection|inj\b|amp\b|ampoule|vial|cream|ointment|"
    r"drop|drops|sachet|gel|lotion|spray|film|coated",
    re.IGNORECASE,
)


def extract_brand_name(full_name):
    """بياخد الاسم الكامل من قاعدة البيانات (زي 'Fortamind 1000mg/4ml 5 Amp
    For IV/IM Inj') ويرجع بس الاسم التجاري الأساسي ('Fortamind') - الجزء
    قبل أول رقم أو كلمة شكل صيدلاني. لو الجزء المقطوع قصير جدًا (أقل من
    3 حروف فعلية، زي 'A' من 'A1 Cream')، مش اسم تجاري حقيقي خالص - فبنرجع
    الاسم الكامل زي ما هو بدل ما نرجّع حرف واحد ممكن يتطابق مع أي حاجة
    بالغلط."""
    if not full_name:
        return full_name
    match = _DOSAGE_FORM_SPLIT_RE.search(full_name)
    if match:
        candidate = full_name[:match.start()].strip(" -/")
        if len(extract_letters_only(candidate)) >= 3:
            return candidate
    return full_name.strip()


NAMES_LETTERS_ONLY = {row[0]: extract_letters_only(row[0]) for row in DRUG_ROWS}
ARABIC_NAMES_LETTERS_ONLY = {row[1]: extract_letters_only(row[1]) for row in DRUG_ROWS if row[1]}

BRAND_NAMES_LETTERS_ONLY = {row[0]: extract_letters_only(extract_brand_name(row[0])) for row in DRUG_ROWS}

BARCODE_LOOKUP = {row[3]: row for row in DRUG_ROWS if row[3]}
SLUG_LOOKUP = {row[4]: row for row in DRUG_ROWS if row[4]}

SYMPTOM_SEARCH_INDEX = [
    {
        "row": row,
        "uses_text": " ".join(filter(None, [row[5], row[6]])),
    }
    for row in DRUG_ROWS
    if row[5] or row[6]
]
SYMPTOM_MATCH_THRESHOLD = 80

SYMPTOM_STOPWORDS = {
    "عندي", "عندى", "انا", "أنا", "في", "فى", "من", "بقى", "كده",
    "يا", "ايه", "اي", "أي", "دوا", "دواء", "حاجة", "لل", "ال",
    "محتاج", "محتاجة", "عايز", "عايزة", "بعاني", "باعاني", "من",
    "ولا", "او", "أو", "مع", "كمان", "شوية", "شويه",
}


def _tokenize_symptom_query(text):
    text = re.sub(r"[^\w\s]", " ", text)
    words = text.split()
    tokens = []
    for w in words:
        w2 = w
        if w2.startswith("و") and len(w2) > 3:
            w2 = w2[1:]
        if w2 in SYMPTOM_STOPWORDS or len(w2) < 2:
            continue
        tokens.append(w2)
    return tokens or [text.strip()]


def search_by_symptom(user_text, limit=8):
    clean_input = user_text.strip()
    if not clean_input:
        return []

    choices = [item["uses_text"] for item in SYMPTOM_SEARCH_INDEX]
    tokens = _tokenize_symptom_query(clean_input)

    best_per_drug = {}
    for token in tokens:
        matches = process.extract(token, choices, scorer=fuzz.partial_ratio, limit=limit * 3)
        for matched_text, score, idx in matches:
            if score < SYMPTOM_MATCH_THRESHOLD:
                continue
            row = SYMPTOM_SEARCH_INDEX[idx]["row"]
            name_key = row[0]
            prev = best_per_drug.get(name_key)
            if prev is None or score > prev[0]:
                best_per_drug[name_key] = (score, token, row)

    ranked = sorted(best_per_drug.values(), key=lambda t: t[0], reverse=True)

    results = []
    for score, matched_keyword, row in ranked[:limit]:
        info = get_local_drug_info(row)
        results.append({
            "name": info.get("name"),
            "arabic": info.get("arabic"),
            "slug": info.get("slug"),
            "uses_summary": row[5] or row[6],
            "matched_keyword": matched_keyword,
            "score": round(score, 1),
        })

    return results


OCR_GENERIC_TERMS = {
    "tablet", "tablets", "film", "coated", "capsule", "capsules",
    "syrup", "suspension", "solution", "injection", "cream",
    "ointment", "drop", "drops", "sachet", "sachets", "vial",
    "ampoule", "gel", "lotion", "spray", "mg", "ml", "gm", "fc", "tabs", "tab",
    "date", "batch", "lot", "exp", "expiry", "expire", "expires",
    "mfg", "mfd", "manufactured", "manufacturing", "made", "production",
    "store", "stored", "storing", "keep", "keeping", "daily", "once",
    "twice", "thrice", "before", "after", "meals", "meal", "food",
    "dry", "cool", "place", "reach", "children", "child", "out",
    "below", "above", "temperature", "degree", "degrees", "celsius",
    "net", "wt", "weight", "pack", "packing", "box", "carton", "strip",
    "code", "bar", "serial", "number", "reg", "registration", "no",
    "address", "website", "www", "tel", "fax", "email", "mail",
    "egypt", "cairo", "industrial", "pharma", "pharmaceutical",
    "pharmaceuticals", "company", "co", "ltd", "industries",
    "authority", "ministry", "health", "quality", "control", "approved",
    "product", "products", "contains", "each", "instructions",
    "insert", "leaflet", "patient", "physician", "doctor",
    "prescription", "rx", "only", "use", "uses", "directions",
    "indication", "indications", "dosage", "dose", "adult", "adults",
    "store", "room", "light", "sunlight", "direct", "moisture",
    "www", "http", "https", "com", "net", "org",
}


def is_mostly_generic(text_piece):
    words = extract_letters_only(text_piece).split()
    if not words:
        return True

    generic_count = 0
    for w in words:
        if w in OCR_GENERIC_TERMS:
            generic_count += 1
        else:
            best = process.extractOne(w, OCR_GENERIC_TERMS, scorer=fuzz.ratio)
            if best and best[1] >= 80:
                generic_count += 1

    return generic_count == len(words)


def preprocess_image_for_ocr(image_path):
    img = cv2.imread(image_path)
    if img is None:
        return image_path

    height, width = img.shape[:2]
    if max(height, width) < 1500:
        scale = 1500 / max(height, width)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    sharpen_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    sharpened = cv2.filter2D(enhanced, -1, sharpen_kernel)
    return cv2.cvtColor(sharpened, cv2.COLOR_GRAY2BGR)


_QR_NAME_STOPWORDS = {
    "mg", "ml", "mcg", "g", "iu", "xr", "sr", "er", "cr", "od", "tab", "tabs",
    "tablet", "tablets", "capsule", "capsules", "cap", "caps", "syrup",
    "drops", "drop", "cream", "gel", "inj", "injection", "amp", "www", "http",
    "https", "com", "net", "org", "html", "htm", "php", "index", "product",
    "products", "drug", "drugs", "medicine", "med", "info", "page",
}


def extract_name_candidate_from_qr_url(url_value):
    try:
        path_part = url_value.rstrip("/").split("/")[-1]
        path_part = path_part.split("?")[0].split("#")[0]
        tokens = re.split(r"[^A-Za-z؀-ۿ]+", path_part)
        words = [t for t in tokens if t and len(t) >= 3 and t.lower() not in _QR_NAME_STOPWORDS]
        if not words:
            return None
        return " ".join(words)
    except Exception:
        return None


def try_barcode(image_path):
    try:
        img = Image.open(image_path)
        barcodes = decode(img)
    except Exception:
        return None

    if not barcodes:
        return None

    decoded_values = []
    for barcode in barcodes:
        try:
            value = barcode.data.decode("utf-8")
        except (UnicodeDecodeError, AttributeError):
            continue

        decoded_values.append(value)

        if value in BARCODE_LOOKUP:
            return BARCODE_LOOKUP[value]

        if value.startswith("http"):
            slug_guess = value.rstrip("/").split("/")[-1]
            if slug_guess in SLUG_LOOKUP:
                return SLUG_LOOKUP[slug_guess]

            name_guess = extract_name_candidate_from_qr_url(value)
            if name_guess:
                return {"qr_name_guess": name_guess, "raw_code": value}

    if decoded_values:
        return {"unmatched_code": decoded_values[0]}

    return None


def combined_scorer(s1, s2, **kwargs):
    token_score = fuzz.token_set_ratio(s1, s2)
    partial_score = fuzz.partial_ratio(s1, s2)
    # partial_ratio عنده مشكلة معروفة: بيديله سكور عالي جدًا ووهمي لما
    # يكون طول أحد النصين قصير جدًا مقارنة بالتاني (زي اسم دواء قصير
    # مقابل نص OCR طويل)، حتى لو مفيش تطابق حقيقي. بنخفّف تأثيره لما
    # يكون فيه فرق طول كبير بين النصين، عشان النسب المعروضة متبقاش
    # كلها 100% وهمي.
    len_ratio = min(len(s1), len(s2)) / max(len(s1), len(s2), 1)
    if len_ratio < 0.5:
        partial_score *= len_ratio + 0.5
    return max(token_score, partial_score)


def search_drug_by_name(user_input, min_length=MIN_TEXT_LENGTH_FOR_MATCH, min_score=MATCH_THRESHOLD):
    clean_input = extract_letters_only(user_input)

    if len(clean_input) < min_length:
        return None

    best_en = process.extractOne(clean_input, NAMES_LETTERS_ONLY, scorer=combined_scorer)
    best_en_brand = process.extractOne(clean_input, BRAND_NAMES_LETTERS_ONLY, scorer=combined_scorer)
    best_ar = process.extractOne(clean_input, ARABIC_NAMES_LETTERS_ONLY, scorer=combined_scorer)

    candidates = []

    if best_en and best_en[1] >= min_score:
        matched_name = [k for k, v in NAMES_LETTERS_ONLY.items() if v == best_en[0]][0]
        matching_row = [row for row in DRUG_ROWS if row[0] == matched_name][0]
        candidates.append({"row": matching_row, "score": best_en[1]})

    if best_en_brand and best_en_brand[1] >= min_score:
        matched_name = [k for k, v in BRAND_NAMES_LETTERS_ONLY.items() if v == best_en_brand[0]][0]
        matching_row = [row for row in DRUG_ROWS if row[0] == matched_name][0]
        candidates.append({"row": matching_row, "score": best_en_brand[1]})

    if best_ar and best_ar[1] >= min_score:
        matched_arabic = [k for k, v in ARABIC_NAMES_LETTERS_ONLY.items() if v == best_ar[0]][0]
        matching_row = [row for row in DRUG_ROWS if row[1] == matched_arabic][0]
        candidates.append({"row": matching_row, "score": best_ar[1]})

    if not candidates:
        return None

    return max(candidates, key=lambda c: c["score"])


def search_suggestions(user_input, limit=3):
    clean_input = extract_letters_only(user_input)

    matches_en = process.extract(clean_input, NAMES_LETTERS_ONLY, scorer=combined_scorer, limit=limit * 3)
    matches_en_brand = process.extract(clean_input, BRAND_NAMES_LETTERS_ONLY, scorer=combined_scorer, limit=limit * 3)
    matches_ar = process.extract(clean_input, ARABIC_NAMES_LETTERS_ONLY, scorer=combined_scorer, limit=limit * 3)

    all_candidates = []

    for matched_clean, score, _ in matches_en:
        if score < MATCH_THRESHOLD:
            continue
        matched_name = [k for k, v in NAMES_LETTERS_ONLY.items() if v == matched_clean][0]
        matching_row = [row for row in DRUG_ROWS if row[0] == matched_name][0]
        all_candidates.append({"row": matching_row, "score": score})

    for matched_clean, score, _ in matches_en_brand:
        if score < MATCH_THRESHOLD:
            continue
        matched_name = [k for k, v in BRAND_NAMES_LETTERS_ONLY.items() if v == matched_clean][0]
        matching_row = [row for row in DRUG_ROWS if row[0] == matched_name][0]
        all_candidates.append({"row": matching_row, "score": score})

    for matched_clean, score, _ in matches_ar:
        if score < MATCH_THRESHOLD:
            continue
        matched_arabic = [k for k, v in ARABIC_NAMES_LETTERS_ONLY.items() if v == matched_clean][0]
        matching_row = [row for row in DRUG_ROWS if row[1] == matched_arabic][0]
        all_candidates.append({"row": matching_row, "score": score})

    all_candidates.sort(key=lambda c: c["score"], reverse=True)

    suggestions = []
    seen_names = set()
    for c in all_candidates:
        name_key = c["row"][0]
        if name_key in seen_names:
            continue
        seen_names.add(name_key)
        suggestions.append(c)
        if len(suggestions) >= limit:
            break

    return suggestions


def get_text_height(bbox):
    y_coords = [point[1] for point in bbox]
    return max(y_coords) - min(y_coords)


def _rotate_cv_image(image, angle):
    if angle == 90:
        return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    if angle == 180:
        return cv2.rotate(image, cv2.ROTATE_180)
    if angle == 270:
        return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return image


def _ocr_and_vote(image_source):
    results = reader.readtext(image_source)

    high_confidence_results = [
        (bbox, text, conf) for (bbox, text, conf) in results
        if conf >= OCR_CONFIDENCE_THRESHOLD
    ]
    if not high_confidence_results:
        return None, "", []

    vote_counter = {}
    for bbox, text_piece, conf in high_confidence_results:
        if len(extract_letters_only(text_piece)) < OCR_MIN_TEXT_LENGTH_FOR_MATCH:
            continue
        if is_mostly_generic(text_piece):
            continue
        match = search_drug_by_name(
            text_piece,
            min_length=OCR_MIN_TEXT_LENGTH_FOR_MATCH,
            min_score=OCR_MATCH_THRESHOLD,
        )
        if not match:
            continue
        height = get_text_height(bbox)
        key = match["row"][4]
        if key not in vote_counter:
            vote_counter[key] = {
                "row": match["row"], "count": 0,
                "total_score": 0, "max_height": 0,
            }
        vote_counter[key]["count"] += 1
        vote_counter[key]["total_score"] += match["score"]
        vote_counter[key]["max_height"] = max(vote_counter[key]["max_height"], height)

    combined_text_for_log = " | ".join(text for (_, text, _) in high_confidence_results)

    if not vote_counter:
        combined_match = search_drug_by_name(
            combined_text_for_log,
            min_length=OCR_MIN_TEXT_LENGTH_FOR_MATCH,
            min_score=OCR_MATCH_THRESHOLD,
        )
        if combined_match:
            vote_counter[combined_match["row"][4]] = {
                "row": combined_match["row"], "count": 1,
                "total_score": combined_match["score"], "max_height": 0,
            }
        else:
            return None, combined_text_for_log, []

    ranked = sorted(
        vote_counter.values(),
        key=lambda v: (v["count"], v["max_height"]),
        reverse=True,
    )

    best = ranked[0]
    avg_score = best["total_score"] / best["count"]
    best_result = {"row": best["row"], "score": avg_score}

    is_confident = best["count"] >= 2 and avg_score >= OCR_CONFIDENT_AVG_SCORE_THRESHOLD

    return best_result, combined_text_for_log, ([] if is_confident else ranked)


def try_ocr_match(image_path):
    processed_image = preprocess_image_for_ocr(image_path)
    best_result, combined_text, uncertain = _ocr_and_vote(processed_image)

    if best_result is not None:
        return best_result, combined_text, uncertain

    if not isinstance(processed_image, np.ndarray):
        return best_result, combined_text, uncertain

    for angle in (180, 90, 270):
        rotated = _rotate_cv_image(processed_image, angle)
        r_best, r_text, r_uncertain = _ocr_and_vote(rotated)
        if r_best is not None:
            return r_best, r_text, r_uncertain
        if r_text and not combined_text:
            combined_text = r_text

    return best_result, combined_text, uncertain


def get_fallback_note(formulary):
    if formulary and (formulary.get("uses_summary") or formulary.get("warnings_summary")):
        return None
    return " المعلومات التفصيلية عن الدواء ده لسه مش متوفرة في قاعدة بياناتنا — استشر الصيدلي أو الطبيب قبل الاستخدام."


NEPHROTOXIC_KEYWORDS = {
    "ibuprofen": "مسكنات الالتهاب (NSAIDs) زي الإيبوبروفين",
    "diclofenac": "مسكنات الالتهاب (NSAIDs) زي الديكلوفيناك",
    "naproxen": "مسكنات الالتهاب (NSAIDs) زي النابروكسين",
    "mefenamic": "مسكنات الالتهاب (NSAIDs) زي حمض الميفيناميك",
    "indomethacin": "مسكنات الالتهاب (NSAIDs) زي الإندوميثاسين",
    "ketorolac": "مسكنات الالتهاب (NSAIDs) زي الكيتورولاك",
    "celecoxib": "مسكنات الالتهاب (NSAIDs) زي السيليكوكسيب",
    "aspirin": "الأسبرين بجرعات عالية ومستمرة",
    "gentamicin": "المضادات الحيوية من مجموعة الأمينوجليكوزيد زي الجنتاميسين",
    "amikacin": "المضادات الحيوية من مجموعة الأمينوجليكوزيد زي الأميكاسين",
    "tobramycin": "المضادات الحيوية من مجموعة الأمينوجليكوزيد زي التوبراميسين",
    "vancomycin": "مضاد حيوي الفانكومايسين",
}


def check_nephrotoxic_warning(active_name):
    if not active_name:
        return None
    norm = normalize_name(active_name).lower()
    for keyword, label in NEPHROTOXIC_KEYWORDS.items():
        if keyword in norm:
            return {
                "active_matched": keyword,
                "message": (
                    f"⚠️ الدواء ده من ضمن {label} — الاستمرار على النوع ده من "
                    "الأدوية بكتر وعلى مدار وقت طويل من غير استشارة طبيب ممكن يأثر "
                    "على وظائف الكلى مع الوقت. لو محتاج تاخده باستمرار، استشر طبيب "
                    "أولاً، واحرص إنك تشرب مياه كفاية يوميًا عشان تساعد الكلى تتخلص "
                    "من المادة الفعالة بأمان."
                ),
            }
    return None


def recognize_drug(image_path=None, manual_text=None):
    extracted_text = ""

    if image_path:
        barcode_result = try_barcode(image_path)
        unmatched_barcode_code = None
        recognition_method = "barcode"

        if isinstance(barcode_result, dict) and "qr_name_guess" in barcode_result:
            guess_text = barcode_result["qr_name_guess"]
            match = search_drug_by_name(guess_text)
            if match:
                barcode_result = match["row"]
                recognition_method = "qr_name_guess"
            else:
                suggestions = search_suggestions(guess_text)
                if suggestions:
                    enriched = []
                    for s in suggestions:
                        row = s["row"]
                        formulary = get_local_drug_info(row)
                        enriched.append({
                            "row": row,
                            "score": s["score"],
                            "formulary": formulary,
                            "flags": build_flags_from_local_data(formulary),
                            "doctor_flags": extract_warning_flags(formulary),
                            "alternatives": get_alternatives(
                                active_name=row[2], exclude_slug=row[4],
                                drug_name_ar=row[1], drug_name_en=row[0],
                            ),
                            "pllr": build_pllr_section(formulary),
                            "note": get_fallback_note(formulary),
                            "kidney_warning": check_nephrotoxic_warning(row[2]),
                        })
                    return {
                        "status": "suggestions", "method": "qr_name_guess",
                        "suggestions": enriched,
                        "qr_guess_text": guess_text,
                    }
                unmatched_barcode_code = barcode_result.get("raw_code")
                barcode_result = None

        if isinstance(barcode_result, dict) and "unmatched_code" in barcode_result:
            unmatched_barcode_code = barcode_result["unmatched_code"]
            barcode_result = None

        if barcode_result:
            formulary = get_local_drug_info(barcode_result)
            alternatives = get_alternatives(
                active_name=barcode_result[2], exclude_slug=barcode_result[4],
                drug_name_ar=barcode_result[1], drug_name_en=barcode_result[0],
            )
            doctor_flags = extract_warning_flags(formulary)
            return {
                "status": "success",
                "method": recognition_method,
                "drug": barcode_result,
                "formulary": formulary,
                "flags": build_flags_from_local_data(formulary),
                "doctor_flags": doctor_flags,
                "alternatives": alternatives,
                "pllr": build_pllr_section(formulary),
                "note": get_fallback_note(formulary),
                "kidney_warning": check_nephrotoxic_warning(barcode_result[2]),
            }

        ocr_result, extracted_text, uncertain_candidates = try_ocr_match(image_path)

        if ocr_result and not uncertain_candidates:
            formulary = get_local_drug_info(ocr_result["row"])
            alternatives = get_alternatives(
                active_name=ocr_result["row"][2], exclude_slug=ocr_result["row"][4],
                drug_name_ar=ocr_result["row"][1], drug_name_en=ocr_result["row"][0],
            )
            doctor_flags = extract_warning_flags(formulary)
            return {
                "status": "success",
                "method": "ocr",
                "drug": ocr_result["row"],
                "score": ocr_result["score"],
                "formulary": formulary,
                "flags": build_flags_from_local_data(formulary),
                "doctor_flags": doctor_flags,
                "alternatives": alternatives,
                "pllr": build_pllr_section(formulary),
                "note": get_fallback_note(formulary),
                "kidney_warning": check_nephrotoxic_warning(ocr_result["row"][2]),
            }

        if uncertain_candidates:
            suggestions = []
            for cand in uncertain_candidates[:3]:
                row = cand["row"]
                score = cand["total_score"] / cand["count"]
                formulary = get_local_drug_info(row)
                suggestions.append({
                    "row": row,
                    "score": score,
                    "formulary": formulary,
                    "flags": build_flags_from_local_data(formulary),
                    "doctor_flags": extract_warning_flags(formulary),
                    "alternatives": get_alternatives(
                        active_name=row[2], exclude_slug=row[4],
                        drug_name_ar=row[1], drug_name_en=row[0],
                    ),
                    "pllr": build_pllr_section(formulary),
                    "note": get_fallback_note(formulary),
                    "kidney_warning": check_nephrotoxic_warning(row[2]),
                })
            return {"status": "suggestions", "method": "ocr_uncertain", "suggestions": suggestions}

    if manual_text:
        suggestions = search_suggestions(manual_text)
        if suggestions:
            for s in suggestions:
                s["formulary"] = get_local_drug_info(s["row"])
                s["flags"] = build_flags_from_local_data(s["formulary"])
                s["doctor_flags"] = extract_warning_flags(s["formulary"])
                s["alternatives"] = get_alternatives(
                    active_name=s["row"][2], exclude_slug=s["row"][4],
                    drug_name_ar=s["row"][1], drug_name_en=s["row"][0],
                )
                s["pllr"] = build_pllr_section(s["formulary"])
                s["note"] = get_fallback_note(s["formulary"])
                s["kidney_warning"] = check_nephrotoxic_warning(s["row"][2])
            return {
                "status": "suggestions",
                "method": "manual",
                "suggestions": suggestions,
            }

    log_failed_case(
        original_image_path=image_path or "manual_search",
        extracted_text=extracted_text,
        barcode_value="",
        best_candidate="",
        best_score=0,
        reason="no_match_any_method",
    )
    return {"status": "failed", "message": "الدواء ده مش موجود عندي في قاعدة البيانات..."}


def check_interaction(slug_a, slug_b):
    row_a = SLUG_LOOKUP.get(slug_a)
    row_b = SLUG_LOOKUP.get(slug_b)
    if not row_a or not row_b:
        return {"status": "error", "message": "أحد الدواءين غير موجود في القاعدة"}

    info_a = get_local_drug_info(row_a)
    info_b = get_local_drug_info(row_b)
    active_a = (row_a[2] or "").strip().lower()
    active_b = (row_b[2] or "").strip().lower()

    RISK_FIELDS = [
        ("interaction_avoid_ar", "خطر: يُفضّل تجنب الجمع بين الدواءين تمامًا"),
        ("interaction_modify_ar", "تنبيه: قد يحتاج الجمع بين الدواءين لتعديل الجرعة تحت إشراف الطبيب"),
        ("interaction_monitor_ar", "ملاحظة: الجمع بين الدواءين يحتاج متابعة طبية دورية"),
    ]

    def scan(info, other_active):
        if not other_active:
            return None
        for field, message in RISK_FIELDS:
            text = (info.get(field) or "").lower()
            if other_active in text:
                return message
        return None

    warning = scan(info_a, active_b) or scan(info_b, active_a)

    result = {
        "status": "checked",
        "warning": None,
        "note": "ده فحص مبدئي .",
    }

    if warning:
        result["warning"] = f" {warning}: {row_a[0]} و{row_b[0]}"

    return result