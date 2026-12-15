"""
build_knowledge.py
يبني قاعدة معرفة موحدة (knowledge.db) من ملفات CSV المجمعة (روشيتا، فيزيتا، هيئة الدواء)
ويربطها بقاعدة الأدوية (drugs.db) لو موجودة.

الاستخدام:
    python build_knowledge.py <فولدر_الـCSV> [مسار_drugs.db]
مثال:
    python build_knowledge.py data\\collected data\\processed\\drugs.db
"""
import sys, os, re, csv, json, sqlite3, unicodedata, collections, datetime
import pandas as pd

SRC = sys.argv[1] if len(sys.argv) > 1 else "."
DRUGS_DB = sys.argv[2] if len(sys.argv) > 2 else r"data\processed\drugs.db"
OUT_DB = os.path.join(os.path.dirname(DRUGS_DB) or ".", "knowledge.db")
if len(sys.argv) > 3:
    OUT_DB = sys.argv[3]
csv.field_size_limit(10**9)

# ------------------------------------------------------------------ مطابقة أسماء ملفات عربي (مش حساسة لشكل الـUnicode)
def _norm_filename(s):
    # NFC و NFD بيكتبوا نفس الحرف العربي (زي "أ") بشكل مختلف في البايتات
    # جوّه، وده بيخلي المقارنة المباشرة بالاسم تفشل من غير ما يظهر أي
    # غلط واضح. بنرجّع كل اسم لنفس الشكل القياسي (NFC) قبل المقارنة.
    return unicodedata.normalize("NFC", s).strip().lower()

_DIR_FILES_CACHE = None

def _list_src_files():
    global _DIR_FILES_CACHE
    if _DIR_FILES_CACHE is None:
        try:
            _DIR_FILES_CACHE = os.listdir(SRC)
        except OSError:
            _DIR_FILES_CACHE = []
    return _DIR_FILES_CACHE

def rd(name):
    # 1) محاولة مباشرة بنفس الاسم
    p = os.path.join(SRC, name)
    if os.path.exists(p):
        return pd.read_csv(p, encoding="utf-8-sig", dtype=str, engine="python", on_bad_lines="warn").fillna("")

    # 2) لو مش لاقيها، دوّر في قايمة ملفات الفولدر بمقارنة متسامحة
    #    (NFC/NFD + حالة الأحرف) بدل ما نستسلم على طول
    target = _norm_filename(name)
    for real_name in _list_src_files():
        if _norm_filename(real_name) == target:
            print(f"  [لقيته بشكل مختلف شكليًا] {name}  ->  {real_name}")
            p2 = os.path.join(SRC, real_name)
            return pd.read_csv(p2, encoding="utf-8-sig", dtype=str, engine="python", on_bad_lines="warn").fillna("")

    print("  [مش موجود]", name)
    return pd.DataFrame()

# ------------------------------------------------------------------ أدوات نص
AR_DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

def nfkc(s):
    return unicodedata.normalize("NFKC", s or "")

def norm_ar(s):
    s = nfkc(s).lower().translate(AR_DIG)
    s = re.sub(r"[ً-ْـ]", "", s)
    s = re.sub("[أإآ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", s).strip()

BOILER = [
    r"تسجيلك عضوية يعني موافقتك علي سياسة الخصوصية وشروط الاستخدام\s*\.?",
    r"^الرئيسية\s*\d*\s*", r"\bفيسبوك\b", r"\bإنستجرام\b",
]
URL_RX = re.compile(r"(https?://\S+|www\.\S+|\b\S+\.(com|net|org|gov\.eg|tel)\S*|@\w+)", re.I)
def scrub(t):
    """يشيل أي لينك أو دومين أو حساب سوشيال من النص (المستخدم ما يشوفش أي لينك خارجي)."""
    return re.sub(r"[ \t]+", " ", URL_RX.sub("", t or "")).strip()

def strip_boiler(t):
    t = t or ""
    t = "\n".join(l for l in t.split("\n") if not re.search(r"الأسباب والأعراض والعلاج\s*\d|^\s*(الأمراض|التغذية|صحة المرأة|صحة الأطفال)\s*\d", l))
    for b in BOILER:
        t = re.sub(b, " ", t, flags=re.M)
    return re.sub(r"[ \t]+", " ", t).strip()

LATIN = re.compile(r"[A-Za-z]")
def latin_ratio(s):
    s = s or ""
    return sum(1 for c in s if LATIN.match(c)) / max(len(s), 1)

# ------------------------------------------------------------------ قاعدة النتيجة
if os.path.exists(OUT_DB):
    os.remove(OUT_DB)
db = sqlite3.connect(OUT_DB)
db.executescript("""
create table disease_articles(
  id integer primary key, title text, condition text, condition_norm text, category text,
  intro text, causes text, symptoms text, diagnosis text, treatment text,
  see_doctor text, prevention text, faq text, summary text, source text, quality text);
create table drug_pages(
  id integer primary key, title text, brand text, brand_norm text, indications text,
  how_to_use text, contraindications text, side_effects text, storage text,
  warnings text, alternatives text, category text, drug_id integer, match_score real, source text);
create table qa(
  id integer primary key, specialty text, specialty_norm text, asker_age integer, asker_sex text,
  question text, answer text, lang text, answer_kind text, quality text, source text);
create table safety_alerts(
  id integer primary key, file_name text, alert_type text, year integer, title text,
  text_clean text, text_quality text, drug_names text, source text);
create table alert_drug_link(alert_id integer, drug_id integer, matched_name text, score real);
create table hospitals(name text, source text);
create table clinics(name text, specialties text, insurances text);
create table topics(specialty text, title text);
create table articles_misc(category text, title text, text text, quality text);
create table articles_all(id integer primary key, file text, kind text, title text, text text, has_drugs integer);
create table drug_guide_items(article_id integer, complaint text, brand_header text, uses_text text, active_text text);
create table recall_items(alert_id integer, alert_type text, product_head text, batch_numbers text, year integer);
create table clinic_insurance(clinic text, insurer text);
""")

report = []
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    report.append(s)

# ------------------------------------------------------------------ 1) مقالات الأمراض (روشيتا)
HEADS = [
    ("causes",    r"^(اسباب|أسباب)\b"),
    ("symptoms",  r"^(اعراض|أعراض)\b"),
    ("diagnosis", r"^(طريقة تشخيص|تشخيص)\b"),
    ("treatment", r"^(علاج|العلاج|طرق علاج)\b"),
    ("see_doctor", r"^متى (يجب|ينبغي|يلزم)"),
    ("prevention", r"^نصائح للوقاية|^طرق الوقاية|^الوقاية"),
    ("faq",       r"^أسئلة شائعة|^اسئلة شائعة"),
    ("summary",   r"^ملخص المقالة"),
    ("complications", r"^مضاعفات"),
]
def split_sections(text):
    lines = [l.strip() for l in text.split("\n")]
    cur, out = "intro", collections.defaultdict(list)
    for l in lines:
        if not l:
            continue
        if len(l) < 60 and not l.endswith(("،", ".")):
            for key, rx in HEADS:
                if re.search(rx, l):
                    cur = key
                    break
            else:
                out[cur].append(l)
            continue
        out[cur].append(l)
    return {k: "\n".join(v) for k, v in out.items()}

def condition_of(title):
    t = re.sub(r"[:：].*$", "", title or "").strip()
    return t

def category_guess(cond):
    n = norm_ar(cond)
    rules = [("عيون", r"عين|شبكيه|مياه|جفاف العين|حول"), ("نفسي", r"اكتئاب|قلق|توتر|وسواس|ذهان|نفس"),
             ("اطفال", r"اطفال|رضع|حصبه|سعال ديكي"), ("نساء", r"حمل|مبيض|رحم|دوره|ثدي"),
             ("اذن وانف وحنجره", r"اذن|سمع|طنين|لوز|جيوب|انف"), ("جهاز هضمي", r"معده|قولون|كبد|امساك|اسهال|مري|مرارة"),
             ("قلب وضغط", r"قلب|ضغط|شرايين|خفقان|جلطه"), ("سكر وغدد", r"سكر|غده|درقيه|هرمون"),
             ("اعصاب", r"صداع|صرع|خرف|باركنسون|دوخه|اعصاب|شلل"), ("جلدية", r"جلد|حب الشباب|اكزيما|صدفيه|فطريات"),
             ("تنفس", r"ربو|رئه|تنفس|كحه|انفلونزا|برد"), ("عظام", r"عظام|مفصل|روماتيزم|غضروف|فقرات|ظهر"),
             ("كلى ومسالك", r"كلى|مثانه|بول|بروستاتا")]
    for cat, rx in rules:
        if re.search(rx, n):
            return cat
    return "عام"

a = rd("roshita_الأمراض.csv")
n_dis = 0
if len(a):
    a = a[a.title.fillna("").str.contains("الأسباب والأعراض والعلاج")]
    for _, r in a.iterrows():
        txt = strip_boiler(r.clean_text)
        sec = split_sections(txt)
        cond = condition_of(r.title)
        filled = sum(1 for k in ("causes", "symptoms", "treatment", "see_doctor") if sec.get(k))
        db.execute("insert into disease_articles(title,condition,condition_norm,category,intro,causes,symptoms,"
                   "diagnosis,treatment,see_doctor,prevention,faq,summary,source,quality) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (r.title, cond, norm_ar(cond), category_guess(cond), sec.get("intro"), sec.get("causes"),
                    sec.get("symptoms"), sec.get("diagnosis"), sec.get("treatment"), sec.get("see_doctor"),
                    sec.get("prevention"), sec.get("faq"), sec.get("summary"), "roshita",
                    "كامل" if filled >= 3 else "ناقص"))
        n_dis += 1
log("مقالات الأمراض:", n_dis)

# ------------------------------------------------------------------ 2) صفحات الأدوية (روشيتا)
DR_HEADS = [
    ("indications",     r"^دواعي (استعمال|الاستعمال|استخدام)"),
    ("how_to_use",      r"^(طريقة|كيفية) (استعمال|استخدام)|^إرشادات استخدام|^ارشادات استخدام"),
    ("contraindications", r"^موانع (استعمال|الاستعمال|استخدام)"),
    ("side_effects",    r"^الأعراض الجانبية|^الاعراض الجانبية"),
    ("storage",         r"^ظروف الحفظ|^التخزين"),
    ("warnings",        r"^تحذيرات"),
    ("alternatives",    r"^بدائل"),
]
FORM_WORDS = r"(مجم|ملجم|جم|جرام|مل|وحدة|اقراص|أقراص|قرص|كبسولات|كبسولة|شراب|نقط|قطره|قطرة|امبولات|حقن|فيال|قلم|جل|كريم|مرهم|سبراي|بخاخ|لبوس|اكياس|اكياس|معجون|شريط|لعلاج.*|لتحسين.*|لدعم.*|مضاد.*|لمرض.*)"
def brand_from_title(t):
    t = norm_ar(t)
    t = re.sub(r"\d+([./]\d+)?", " ", t)
    t = re.sub(r"\b" + FORM_WORDS + r"\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

b = rd("roshita_مقالات_طبية.csv")
drug_pages = []
if len(b):
    b = b[b.clean_text.fillna("").str.contains("مواصفات الدواء")]
    for _, r in b.iterrows():
        lines = [l.strip() for l in strip_boiler(r.clean_text).split("\n") if l.strip()]
        cur, out = "intro", collections.defaultdict(list)
        category = lines[0] if lines else ""
        for l in lines:
            hit = None
            if len(l) < 70:
                for key, rx in DR_HEADS:
                    if re.search(rx, l):
                        hit = key
                        break
            if hit:
                cur = hit
            else:
                out[cur].append(l)
        sec = {k: "\n".join(v) for k, v in out.items()}
        bn = brand_from_title(r.title)
        drug_pages.append((r.title, bn, sec, category))
log("صفحات الأدوية:", len(drug_pages))

# ------------------------------------------------------------------ ربط بقاعدة الأدوية
drug_index = {}   # أول كلمة من الاسم (normalized) -> [(id, name_norm)]
have_drugs = os.path.exists(DRUGS_DB)
if have_drugs:
    dcon = sqlite3.connect(DRUGS_DB)
    try:
        id_col = "id"
        dcon.execute("select id from drugs limit 1")
    except sqlite3.OperationalError:
        id_col = "rowid"  # لو عمود id مش موجود، rowid موجود دايمًا في SQLite
    for did, name, arabic in dcon.execute(f"select {id_col}, name, arabic from drugs"):
        for nm in (name, arabic):
            nn = norm_ar(nm or "")
            nn = re.sub(r"\d.*$", "", nn).strip()
            if len(nn) >= 3:
                drug_index.setdefault(nn.split(" ")[0], []).append((did, nn))
    log("قاعدة الأدوية اتحملت. أسماء مفهرسة:", len(drug_index))
else:
    log("[تنبيه] drugs.db مش موجود في", DRUGS_DB, "ـ الربط هيتخطى.")

def match_drug(name_norm):
    """مطابقة محافظة: لازم الاسم كله (من غير أرقام) يساوي بداية اسم الدواء."""
    if not name_norm:
        return None, 0.0
    first = name_norm.split(" ")[0]
    cands = drug_index.get(first, [])
    best, score = None, 0.0
    for did, nn in cands:
        if nn == name_norm:
            return did, 1.0
        if nn.startswith(name_norm) or name_norm.startswith(nn):
            s = min(len(nn), len(name_norm)) / max(len(nn), len(name_norm))
            if s > score:
                best, score = did, s
    return (best, round(score, 2)) if score >= 0.6 else (None, 0.0)

linked = 0
for title, bn, sec, category in drug_pages:
    did, sc = match_drug(bn) if have_drugs else (None, 0.0)
    linked += 1 if did else 0
    db.execute("insert into drug_pages(title,brand,brand_norm,indications,how_to_use,contraindications,side_effects,"
               "storage,warnings,alternatives,category,drug_id,match_score,source) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (title, bn, bn, sec.get("indications"), sec.get("how_to_use"), sec.get("contraindications"),
                sec.get("side_effects"), sec.get("storage"), sec.get("warnings"), sec.get("alternatives"),
                category, did, sc, "roshita"))
if have_drugs:
    log("صفحات أدوية اتربطت بدواء في قاعدتك:", linked, "من", len(drug_pages))

# ------------------------------------------------------------------ 3) أسئلة وأجوبة فيزيتا
# ------------------------------------------------------------------ 3) أسئلة وأجوبة فيزيتا
q = rd("vezeeta_qa_clean_classified.csv")
n_qa = 0

def clean_qa_text(text):
    """تنظيف تقني بسيط دون تقييم جودة المحتوى الطبي."""
    text = nfkc(text or "")
    text = scrub(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def qa_dedup_key(question, answer):
    """إنشاء مفتاح لمنع تكرار السؤال والإجابة."""
    return (
        norm_ar(question).lower(),
        norm_ar(answer).lower()
    )


seen_qa = set()

if len(q):
    for _, r in q.iterrows():

        question = clean_qa_text(r.question)
        answer = clean_qa_text(r.answer)

        # استبعاد السجلات الفارغة فقط
        if not question or not answer:
            continue

        # إزالة التكرار بعد توحيد النص
        key = qa_dedup_key(question, answer)

        if key in seen_qa:
            continue

        seen_qa.add(key)

        # استخراج عمر المريض إن توفر
        age = None
        info = r.get("asker_info", "") or ""

        m = re.search(
            r"(\d+)\s*(عاما|عاماً|سنة)",
            info.translate(AR_DIG)
        )

        if m:
            age = int(m.group(1))

        # استخراج الجنس إن توفر
        sex = (
            "ذكر" if "رجل" in info
            else "أنثى" if re.search(
                r"امرأة|سيدة|فتاة|بنت", info
            )
            else None
        )

        # تحديد لغة السؤال كمعلومة فقط
        lang = "en" if latin_ratio(question) > 0.5 else "ar"

        db.execute(
            """
            insert into qa(
                specialty,
                specialty_norm,
                asker_age,
                asker_sex,
                question,
                answer,
                lang,
                answer_kind,
                quality,
                source
            )
            values (?,?,?,?,?,?,?,?,?,?)
            """,
            (
                r.specialty_vezeeta,
                norm_ar(r.specialty_vezeeta),
                age,
                sex,
                question,
                answer,
                lang,
                None,
                None,
                "vezeeta"
            )
        )

        n_qa += 1

log("أسئلة وأجوبة فيزيتا (بعد التنظيف وإزالة التكرار):", n_qa)
# ------------------------------------------------------------------ 4) تنبيهات هيئة الدواء
e = rd("eda_pdfs_all_cleaned.csv")
n_al = 0
alerts_rows = []
if len(e):
    e["cleaned_text"] = e.cleaned_text.fillna("")
    e = e[e.cleaned_text.str.len() > 80]
    e = e.drop_duplicates(subset=["cleaned_text"])
    for _, r in e.iterrows():
        t = scrub(nfkc(r.cleaned_text))
        # جودة النص: الحروف المحذوفة (لام-ألف) علامة على استخراج مكسور
        broken = bool(re.search(r"اإل|اال|ال[ا]ل", t[:400])) and t.count("اإل") + t.count("اال") > 2
        q_ = "نص مشوه (راجع الـPDF)" if broken else "جيد"
        yr = int(r.year) if r.year and r.year.isdigit() and 2014 <= int(r.year) <= 2026 else None
        title = re.sub(r"^p\d+_\d+_", "", r.file_name or "")
        title = re.sub(r"\.pdf(\.pdf)?$", "", title).replace("-", " ")
        latin = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", title)
        db.execute("insert into safety_alerts(file_name,alert_type,year,title,text_clean,text_quality,drug_names,source) "
                   "values (?,?,?,?,?,?,?,?)", (r.file_name, r.doc_type, yr, title, t, q_, ", ".join(latin), "EDA"))
        n_al += 1
log("تنبيهات (بعد حذف المكرر):", n_al)

if have_drugs:
    cnt_link = 0
    for aid, names in db.execute("select id, drug_names from safety_alerts where drug_names != ''").fetchall():
        for nm in (names or "").split(", "):
            nn = norm_ar(nm)
            if len(nn) < 5:
                continue
            did, sc = match_drug(nn)
            if did and sc >= 0.8:
                db.execute("insert into alert_drug_link values (?,?,?,?)", (aid, did, nm, sc))
                cnt_link += 1
    log("روابط تنبيه ← دواء:", cnt_link)

# ------------------------------------------------------------------ 5) فيزيتا: روابط تحويل / مستشفيات / عيادات / مواضيع
# doctors_full_cleaned.csv مش بتحتوي دكاترة حقيقيين (أزرار فلاتر)، فمش بنستخدمه.
# جدول doctors هيتبني من سحب جديد (شوف المواصفات في الرد).
h = rd("cleaned_hospitals_list.csv")
for nm in (h.name.dropna().unique() if len(h) else []):
    db.execute("insert into hospitals values (?,?)", (nm, "vezeeta"))
log("مستشفيات:", db.execute("select count(*) from hospitals").fetchone()[0])

c = rd("clinic_pages_cleaned.csv")
for _, r in c.iterrows():
    db.execute("insert into clinics values (?,?,?)", (r.clinic_name, r.specialties, r.insurances))
log("عيادات:", len(c))

m = rd("medical_conditions_cleaned.csv")
for _, r in m.iterrows():
    db.execute("insert into topics values (?,?)", (r.specialty, r.condition_title))

# ------------------------------------------------------------------ 6) مقالات روشيتا الأخرى
# باقي مقالات "مقالات_طبية" (أعشاب، فيتامينات، عيون، نساء...) غير صفحات الأدوية
_mb = rd("roshita_مقالات_طبية.csv")
for _, r in (_mb.iterrows() if len(_mb) else []):
    if "مواصفات الدواء" in r.clean_text:
        continue
    t = strip_boiler(r.clean_text)
    if re.search(r"- (صفحة \d+ - )?روشتة", r.title or "") or len(t) < 400:
        continue
    db.execute("insert into articles_misc values (?,?,?,?)", ("مقالات طبية عامة", r.title, t, "مقبول"))

cats = {"roshita_صحة_المرأة.csv": "صحة المرأة", "roshita_الرجيم_وإنقاص_الوزن.csv": "تغذية وريجيم",
        "roshita_صحة_الأطفال.csv": "صحة الأطفال", "roshita_الأدوية.csv": "أدوية (مقالات)",
        "roshita_التغذية.csv": "تغذية"}
n_misc = 0
for f, cat in cats.items():
    x = rd(f)
    for _, r in x.iterrows():
        t = strip_boiler(r.clean_text)
        if re.search(r"- (صفحة \d+ - )?روشتة$", r.title or "") or len(t) < 400:
            continue          # صفحات قوائم مش مقالات
        db.execute("insert into articles_misc values (?,?,?,?)", (cat, r.title, t, "مقبول"))
        n_misc += 1
log("مقالات أخرى (حمل/ريجيم/أطفال):", n_misc)


# ------------------------------------------------------------------ 7) أسئلة وأجوبة مدفونة في medical_conditions (full_text)
SPECS = ["اطفال وحديثي الولادة","مخ واعصاب","جراحة اوعية دموية","جراحة عامة","نساء وتوليد","جراحة مخ واعصاب","جراحة أورام","اورام",
         "عظام","روماتيزم","صدر وجهاز تنفسي","جراحة قلب وصدر","مسالك بولية","انف واذن وحنجرة","ممارسة عامة","امراض دم","حساسية ومناعة",
         "علاج الآلام","نطق وتخاطب","طب المسنين","ذكورة وعقم","تخسيس وتغذية","جراحة سمنة ومناظير","عيون","علاج طبيعي واصابات ملاعب",
         "قلب واوعية دموية","كبد","جراحة تجميل","سمعيات","سكر وغدد صماء","جهاز هضمي ومناظير","حقن مجهري واطفال انابيب","كلى",
         "جراحة اطفال","جراحة عمود فقري","طب الأسرة","طب تقويمي","جلدية","اسنان","نفسي","باطنة"]
SPECS.sort(key=len, reverse=True)
known_q = {norm_ar(r[0]) for r in db.execute("select question from qa")}
added_topic_qa = 0
mc = rd("medical_conditions_cleaned.csv")
for _, row in mc.iterrows():
    blocks = re.split(r"\n(?=-\s*(?:سأل|سألت)\s)", row.full_text)
    for blk in blocks:
        if not re.match(r"-\s*(سأل|سألت)\s", blk):
            continue
        head = blk.split("\n")[0]
        m_age = re.search(r"(\d+)\s*عاماً?", head.translate(AR_DIG))
        sex = "ذكر" if re.match(r"-\s*سأل\s+رجل", head) else ("أنثى" if re.match(r"-\s*سألت", head) else None)
        # السؤال والجواب النضيفين من الجزء اللي بعد ###
        mq = re.search(r"###\s*(.+?)\n(.+)", blk, flags=re.S)
        if mq:
            question, answer = mq.group(1).strip(), mq.group(2).strip()
        else:
            body = re.sub(r"^-\s*\S+\s+\S+\s+تبلغ?\s+من العمر\s+\d+\s*عاماً?\s*", "", head)
            body = re.sub(r"^-\s*\S+\s+\S+\s+يبلغ\s+من العمر\s+\d+\s*عاماً?\s*", "", body)
            body = re.sub(r"\d{1,2}\s+\S+\s+\d{4}.*$", "", body)
            question, answer = body[:120].strip(), body[120:].strip()
        question, answer = scrub(question), scrub(re.sub(r"\n+", " ", answer))
        spec = next((sp for sp in SPECS if re.search(r"(دكتور|دكتورة)\s+" + re.escape(sp), head)), None)
        mdate = re.search(r"(\d{1,2}\s+\S+\s+\d{4})", head)
        nq = norm_ar(question)
        if not question.strip() or not answer.strip() or nq in known_q:
            continue
        known_q.add(nq)
        
        db.execute("insert into qa(specialty,specialty_norm,asker_age,asker_sex,question,answer,lang,answer_kind,quality,source) values (?,?,?,?,?,?,?,?,?,?)",
                   (spec or row.specialty, norm_ar(spec or row.specialty), int(m_age.group(1)) if m_age else None, sex,
                    question, answer, "en" if latin_ratio(question) > 0.5 else "ar",
                    None,
                    None, "vezeeta_topics"))
        added_topic_qa += 1
log("إجمالي الأسئلة والأجوبة:", db.execute("select count(*) from qa").fetchone()[0])
log("أسئلة Vezeeta:", db.execute("select count(*) from qa where source='vezeeta'").fetchone()[0])
log("أسئلة المقالات والموضوعات:", db.execute("select count(*) from qa where source='vezeeta_topics'").fetchone()[0])

# ------------------------------------------------------------------ 8) كل مقالات روشيتا (726) في جدول واحد + استخراج الأدوية المذكورة
RFILES = ["roshita_الأمراض.csv","roshita_مقالات_طبية.csv","roshita_صحة_المرأة.csv","roshita_صحة_الأطفال.csv",
          "roshita_الأدوية.csv","roshita_الرجيم_وإنقاص_الوزن.csv","roshita_التغذية.csv"]
FORM_RX = r"شراب|اقراص|أقراص|كبسولات|كبسولة|حقن|امبول|أمبول|لبوس|قطرة|نقط|مرهم|كريم|لصقة|بخاخ|جل|فيال"
ACT_RX = [r"(?:المادة|المواد) الفعالة(?: في [^،\.\n]{0,40})?\s*(?:هي|:)?\s*([^\.\n]{3,70})",
          r"(?:يحتوي|تحتوي)\s+(?:الدواء\s+|الحقن\s+|الاقراص\s+|الأقراص\s+|الشراب\s+)?(?:على|علي)\s+(?:المادة الفعالة\s+)?([^\.\n]{3,70})"]
def kind_of(f, title, txt):
    if "الأسباب والأعراض والعلاج" in title: return "مرض"
    if "مواصفات الدواء" in txt: return "صفحة دواء"
    if re.search(r"المادة الفعالة|يحتوي (على|علي)|تحتوي (على|علي)", txt) and re.search(FORM_RX, txt): return "دليل أدوية لشكوى/مرض"
    return {"roshita_صحة_المرأة.csv":"صحة المرأة","roshita_صحة_الأطفال.csv":"صحة الأطفال",
            "roshita_الرجيم_وإنقاص_الوزن.csv":"تغذية وريجيم","roshita_التغذية.csv":"تغذية"}.get(f, "مقال طبي عام")
n_all = n_items = 0
for f in RFILES:
    x = rd(f)
    for _, r in x.iterrows():
        t = strip_boiler(r.clean_text)
        if re.search(r"- (صفحة \d+ - )?روشتة", r.title or "") or len(t) < 400:
            continue                       # صفحة تصفح فاضية (مفيهاش محتوى)
        k = kind_of(f, r.title or "", t)
        has = int(k == "دليل أدوية لشكوى/مرض")
        cur = db.execute("insert into articles_all(file,kind,title,text,has_drugs) values (?,?,?,?,?)", (f, k, r.title, t, has))
        aid = cur.lastrowid
        n_all += 1
        if has:
            blocks, cur_h, buf = [], None, []
            for ln in [l.strip() for l in t.split("\n") if l.strip()]:
                is_head = len(ln) <= 75 and not ln.endswith(("،", ".", ":"))
                if is_head:
                    if cur_h is not None: blocks.append((cur_h, " ".join(buf)))
                    cur_h, buf = ln, []
                else:
                    buf.append(ln)
            if cur_h is not None: blocks.append((cur_h, " ".join(buf)))
            last_brand = None
            for h, body in blocks:
                if re.match(r"^(مكونات|المادة الفعالة|تركيبة)", h):
                    act = None
                    for rx in ACT_RX:
                        m = re.search(rx, h + " " + body)
                        if m: act = m.group(1).strip(); break
                    if last_brand is not None and act:
                        db.execute("update drug_guide_items set active_text=? where rowid=?", (act[:120], last_brand))
                    continue
                if re.search(FORM_RX, h) or re.search(r"[A-Za-z]{4,}", h):
                    act = None
                    for rx in ACT_RX:
                        m = re.search(rx, body)
                        if m: act = m.group(1).strip(); break
                    cur2 = db.execute("insert into drug_guide_items values (?,?,?,?,?)",
                                      (aid, r.title, h, body[:350], act[:120] if act else None))
                    last_brand = cur2.lastrowid
                    n_items += 1
log("كل مقالات روشيتا الحقيقية:", n_all, "| أدوية مذكورة داخل مقالات الشكاوى:", n_items)
log("   توزيع الأنواع:", db.execute("select kind,count(*) from articles_all group by 1").fetchall())

# ------------------------------------------------------------------ 9) منتجات + أرقام تشغيلة من نشرات السحب والغش
AR_CH = re.compile(r"[؀-ۿ]")
STRENGTH = re.compile(r"(?i)^\d+(\.\d+)?\s*(mg|mcg|ml|gm|g|iu|%)(/.*)?$")
def header_lines(t):
    ls = [l.strip() for l in nfkc(t).split("\n") if l.strip()]
    if ls and ls[0].startswith("[صفحة"): ls = ls[1:]
    out = []
    for l in ls[:14]:
        if AR_CH.search(l): break
        out.append(l)
    return out
def batch_tokens(head):
    res = []
    for l in head:
        for tok in re.split(r"[\s,،;]+", l):
            tok = tok.strip(".()")
            if (len(tok) >= 5 and re.search(r"\d", tok) and not STRENGTH.match(tok)
                    and not re.search(r"(?i)\d(mg|ml|mcg|gm)\b", tok) and not re.fullmatch(r"(19|20)\d\d", tok)):
                res.append(tok)
    return res
n_rec = n_rec_b = 0
for aid, atype, txt, yr in db.execute("select id, alert_type, text_clean, year from safety_alerts where alert_type in ('سحب وتشغيلات','غش دوائي')").fetchall():
    h = header_lines(txt)
    if not h: continue
    b = batch_tokens(h)
    db.execute("insert into recall_items values (?,?,?,?,?)", (aid, atype, " ".join(h[:4])[:160], ", ".join(b[:6]), yr))
    n_rec += 1; n_rec_b += 1 if b else 0
log("نشرات سحب/غش:", n_rec, "| استخرجنا منها رقم تشغيلة:", n_rec_b)

# ------------------------------------------------------------------ 10) التأمينات لكل عيادة
for _, r in c.iterrows():
    for ins in [x.strip() for x in (r.insurances or "").split("|") if x.strip()]:
        db.execute("insert into clinic_insurance values (?,?)", (r.clinic_name, ins))
log("عيادة × شركة تأمين:", db.execute("select count(*) from clinic_insurance").fetchone()[0])

db.executescript("""
create index i_dis_cond on disease_articles(condition_norm);
create index i_drug_id on drug_pages(drug_id);
create index i_qa_spec on qa(specialty_norm);
create index i_alert_link on alert_drug_link(drug_id);
""")
db.commit()

# ------------------------------------------------------------------ تقرير الجودة
log("\n=== جودة ===")
log("أمراض كاملة:", db.execute("select count(*) from disease_articles where quality='كامل'").fetchone()[0])
log("أسئلة جودتها مقبولة:", db.execute("select count(*) from qa where quality='مقبول'").fetchone()[0])
log("تنبيهات نصها جيد:", db.execute("select count(*) from safety_alerts where text_quality='جيد'").fetchone()[0])
log("توزيع أنواع التنبيهات:", db.execute("select alert_type,count(*) from safety_alerts group by 1").fetchall())
with open(os.path.join(os.path.dirname(OUT_DB) or ".", "knowledge_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(report))
log("\nاتحفظ:", OUT_DB)
