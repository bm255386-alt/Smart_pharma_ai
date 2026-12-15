# -*- coding: utf-8 -*-
"""
بحث موحّد عبر كل مصادر المعرفة (knowledge.db) + قاعدة الأدوية
الأساسية (drugs.db)، باستخدام فهرسة نصية كاملة (SQLite FTS5) بدل
المطابقة الضبابية (fuzzy) القديمة على نصوص طويلة.

ليه اتغيرت الطريقة؟
  النسخة القديمة كانت بتستخدم rapidfuzz.partial_ratio لكل كلمة في
  كلام المريض ضد كل نص طويل (زي indications / uses_summary).
  المشكلة: partial_ratio بيدّي سكور عالي لو لقى تشابه حروف جزئي في
  أي حتة جوه نص طويل، حتى لو الكلمتين مالهومش علاقة بالمعنى —
  وده كان سبب ظهور لوشن تساقط الشعر مع سؤال عن الكحة، وأوزمبيك مع
  طلب عام لمقالة.

  الحل هنا: فهرس بحث نصي حقيقي (FTS5) بيطابق كلمات كاملة (أو بداية
  كلمة)، مش تطابق حروف عشوائي، ومرتّب بمعيار BM25 (نفس فكرة محركات
  البحث)، وبيفضّل النتايج اللي فيها أكتر من كلمة من كلام المريض
  (مش كلمة واحدة بس اتصادف وجودها). وده كمان سريع جدًا حتى لو
  الداتا وصلت لمئات الآلاف من الصفوف (زي الـ808 ألف سؤال AHD).

  الفهرس بيتبني/يتجدد لوحده أول ما تتغيّر الداتا (عدد الصفوف يختلف
  عن آخر مرة) — مفيش خطوة يدوية مطلوبة بعد كل build_knowledge.py.

الاستخدام:
    from knowledge_search import search_everything
    results = search_everything("عندي صداع وسخونية")
"""
import os
import re
import sqlite3

DB_PATH = "data/processed/drugs.db"
KNOWLEDGE_DB_PATH = "data/processed/knowledge.db"

STOPWORDS = {
    "عندي", "عندى", "انا", "أنا", "في", "فى", "من", "بقى", "كده",
    "يا", "ايه", "اي", "أي", "دوا", "دواء", "حاجة", "لل", "ال",
    "محتاج", "محتاجة", "عايز", "عايزة", "بعاني", "باعاني",
    "ولا", "او", "أو", "مع", "كمان", "شوية", "شويه",
    # كلمات عامة/مساعدة بتتكرر في أي نص طبي من غير ما تميّز حاجة
    # (زي "سبب"/"علاج") — وجودها كـtoken كان بيسبب تطابقات عشوائية
    # مع نصوص مالهاش علاقة بالسؤال الحقيقي
    "سبب", "اسباب", "أسباب", "ممكن", "اعرف", "أعرف", "عارف",
    "ازاي", "إزاي", "هل", "ليه",
    # صفات شدة/حدة عامة (شديد/خفيف/بسيط) بتتكرر في أي وصف طبي
    # (أي دواء أو مرض بيتوصف بـ"شديد" أو "خفيف" في حتة ما)، فلوحدها
    # مبتميزش حاجة وبتسبب تطابقات عشوائية مع العرض الحقيقي المقصود
    "شديد", "شديدة", "شديده", "خفيف", "خفيفة", "خفيفه",
    "بسيط", "بسيطة", "بسيطه", "قوي", "قوية", "قويه",
    # stopwords إنجليزي بسيطة (رسايل زي "i am tired" بتكتب بالإنجلش
    # أحيانًا) عشان كلمة زي "am" متطابقش عشوائي مع "Amaryl" مثلاً
    "i", "am", "is", "are", "the", "a", "an", "to", "of", "in",
    "on", "at", "my", "me", "and", "or", "it", "this", "that",
    # كلمات فعل/سؤال عامة جدًا ("اعمل ايه؟" = "what do I do؟"، "طب"
    # كلمة عامية بتتقال قبل أي سؤال تاني زي "طب وبعدين؟") بتتلزق
    # بالعرض الحقيقي في كلام المريض من غير ما تضيف أي معنى طبي،
    # وبتسبب تطابقات عشوائية لو العرض نفسه مرجعش حاجة (OR fallback
    # بيمسك أي نص فيه "اعمل" أو "طب")
    "اعمل", "أعمل", "عمل", "طب",
    # "حل"/"الحل" ("الحل" -> "حل" بعد شيل "ال") كلمة عامة جدًا
    # ("الحل"، "حل المشكلة") بتتكرر في عشرات المقالات والأسئلة
    # المالهاش علاقة ببعض، وده اللي كان بيسبب ظهور مقالات زي "الورم
    # الحليمي" (حليمي بتبدأ بنفس حرفين "حل") مع سؤال "طب ايه الحل"
    "حل", "الحل",
}

_AR_DIACRITICS = re.compile(r"[ؗ-ًؚ-ْٰۖ-ۭ]")


# بادئات شائعة بتتلزق بـ"ال" التعريف (للحمل = ل + الحمل، بالصداع =
# ب + الصداع...) — بنشيلها عشان "حمل" في سؤال المريض تتطابق مع
# "للحمل"/"بالحمل" جوه نص طويل. اتعمد عدم شيل ل/ب/ك/ف/و لوحدهم
# (من غير "ال" بعدهم) لأن ده بيكسر كلمات حقيقية قصيرة (زي "لحم").
_AR_COMPOUND_AL_PREFIXES = ("وال", "بال", "كال", "فال", "لل")


def _strip_leading_al(word):
    """بيشيل \"ال\" التعريف (وتركيباتها الشائعة مع حروف الجر الملزوقة)
    من أول الكلمة، عشان كلمة مكتوبة من غير \"ال\" في سؤال المريض
    تتطابق مع نفسها متعرّفة جوه نص طويل. مش مثالية 100% لكنها تقنية
    قياسية في معالجة العربي (زي Light Stemming) وبتحسّن المطابقة
    أكتر بكتير مما بتضر."""
    for p in _AR_COMPOUND_AL_PREFIXES:
        if word.startswith(p) and len(word) > len(p) + 1:
            return word[len(p):]
    if word.startswith("ال") and len(word) > 3:
        return word[2:]
    # حرف الجر "ب" الملزوق (بدوخة -> دوخة، بصداع -> صداع) — ده نمط
    # شائع جدًا في وصف الأعراض بالعامية ("حاسس بـ...")، وكان قبل كده
    # مش بيتشال فعلق بيبوّظ البحث عن العرض الحقيقي. بنشيله بس لو
    # الكلمة الباقية طولها 3 أحرف فأكتر، عشان منبوظش كلمات حقيقية
    # قصيرة بتبدأ بـ"ب" أصلاً (زي "بيت"، "بنت").
    if word.startswith("ب") and len(word) >= 5:
        return word[1:]
    return word


def _normalize_ar(text):
    """توحيد الحروف المتشابهة شكلاً (أ/إ/آ -> ا، ى -> ي، ة -> ه...)
    وشيل \"ال\" التعريف من كل كلمة، عشان الفهرس والبحث يطابقوا بعض
    حتى لو فيه اختلاف إملائي بسيط أو الكلمة معرّفة في نص وغير
    معرّفة في التانية."""
    if not text:
        return ""
    text = text.lower()  # توحيد الحروف اللاتينية (I/am vs i/am) قبل أي مطابقة
    text = _AR_DIACRITICS.sub("", text)
    text = re.sub("[إأآا]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه")
    text = text.replace("ؤ", "و").replace("ئ", "ي")
    words = [_strip_leading_al(w) for w in text.split()]
    text = " ".join(words)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _tokenize(text):
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    words = text.split()
    tokens = []
    for w in words:
        w2 = w
        if w2.startswith("و") and len(w2) > 3:
            w2 = w2[1:]
        if w2 in STOPWORDS or len(w2) < 2:
            continue
        norm = _normalize_ar(w2)
        if norm and norm not in STOPWORDS:
            tokens.append(norm)
    return tokens


# -------------------- فهرسة FTS5 -------------------- #

def _ensure_fts(conn, table, text_expr, fts_table):
    """
    بيتأكد إن فيه فهرس FTS5 لجدول معيّن، ومتزامن مع عدد صفوفه الحالي.
    لو عدد الصفوف اتغيّر (build_knowledge.py اتشغّل تاني وضاف داتا
    جديدة)، بيعيد بناء الفهرس تلقائيًا.
    """
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        real_count = cur.fetchone()[0]
    except sqlite3.OperationalError:
        return False  # الجدول نفسه مش موجود في الداتابيز دي

    try:
        cur.execute(f"SELECT COUNT(*) FROM {fts_table}")
        fts_count = cur.fetchone()[0]
    except sqlite3.OperationalError:
        fts_count = -1

    if fts_count == real_count:
        return True

    cur.execute(f"DROP TABLE IF EXISTS {fts_table}")
    cur.execute(f"CREATE VIRTUAL TABLE {fts_table} USING fts5(body)")
    cur.execute(
        f"INSERT INTO {fts_table}(rowid, body) "
        f"SELECT rowid, normalize_ar({text_expr}) FROM {table}"
    )
    conn.commit()
    return True


def _fts_term(token):
    """بيحوّل الكلمة لصيغة استعلام FTS5. لو الكلمة طويلة بما يكفي
    (3 أحرف فأكتر)، بنطابقها بـ prefix (*) عشان "دوخة" تطابق "دوخه"/
    "دوختني" جوه نص طويل. لكن لو الكلمة قصيرة جدًا (حرفين)، الـ
    prefix بيبقى خطير: أي كلمة تانية طويلة تبدأ بنفس الحرفين
    (زي "حل" اللي بتطابق "حليمي"، "حلق"، "حلو"...) بتدخل كنتيجة
    مالهاش علاقة بالمعنى المقصود، فبنطابقها بالظبط (من غير *) بدل كده."""
    return f'"{token}"' if len(token) <= 2 else f'"{token}"*'


def _build_match_queries(tokens):
    """استعلامات نجرّبها بالترتيب: الأدق (كل الكلمات مع بعض) الأول،
    وبعدين الأوسع (أي كلمة) كحل أخير لو الأول مرجعش حاجة."""
    safe = [t.replace('"', "") for t in tokens if t]
    if not safe:
        return []
    queries = []
    if len(safe) >= 2:
        queries.append((" AND ".join(_fts_term(t) for t in safe), True))
    queries.append((" OR ".join(_fts_term(t) for t in safe), False))
    return queries


def _fts_search(conn, fts_table, tokens, limit):
    """بيرجع [(rowid, score)] مرتبة: الأحسن أولًا (أكتر كلمات متطابقة،
    وبعدين أحسن ترتيب BM25)."""
    queries = _build_match_queries(tokens)
    if not queries:
        return []
    cur = conn.cursor()
    for match_q, is_and in queries:
        try:
            cur.execute(
                f"SELECT rowid, bm25({fts_table}), body FROM {fts_table} "
                f"WHERE {fts_table} MATCH ? ORDER BY bm25({fts_table}) LIMIT ?",
                (match_q, limit * 4),
            )
            rows = cur.fetchall()
        except sqlite3.OperationalError:
            rows = []
        if not rows:
            continue
        scored = []
        for rowid, rank, body in rows:
            hits = len(tokens) if is_and else sum(1 for t in tokens if t in (body or ""))
            scored.append((rowid, hits, -rank))
        scored.sort(key=lambda r: (r[1], r[2]), reverse=True)
        return [(rowid, score) for rowid, hits, score in scored[:limit]]
    return []


def _clean_brand_header(header):
    header = header or ""
    header = re.sub(
        r"^(معلومات تخص دواء|دواعي استعمال اقراص|دواعي استعمال|"
        r"الاثار الجانبية لدواء|الجرعات من دواء|اقراص|شراب|كبسولات)\s*",
        "",
        header,
    ).strip()
    return header


def _connect_with_normalize(path):
    conn = sqlite3.connect(path)
    conn.create_function("normalize_ar", 1, _normalize_ar)
    return conn


def search_drugs_db(user_text, limit=5):
    """من drugs.db مباشرة (uses_summary) — المصدر الأوثق."""
    if not os.path.exists(DB_PATH):
        return []
    conn = _connect_with_normalize(DB_PATH)
    if not _ensure_fts(
        conn, "drugs",
        "COALESCE(uses_summary,'') || ' ' || COALESCE(uses_summary_en,'')",
        "drugs_fts",
    ):
        conn.close()
        return []

    tokens = _tokenize(user_text)
    hits = _fts_search(conn, "drugs_fts", tokens, limit * 2)

    cur = conn.cursor()
    results, seen = [], set()
    for rowid, score in hits:
        cur.execute(
            "SELECT name, arabic, slug, uses_summary, uses_summary_en "
            "FROM drugs WHERE rowid = ?",
            (rowid,),
        )
        row = cur.fetchone()
        if not row or row[0] in seen:
            continue
        seen.add(row[0])
        results.append({
            "source": "drugs_db",
            "name": row[0],
            "arabic": row[1],
            "slug": row[2],
            "uses_summary": row[3] or row[4],
            "score": round(score, 2),
        })
        if len(results) >= limit:
            break
    conn.close()
    return results


def search_knowledge_db(user_text, limit=5):
    """من knowledge.db: drug_guide_items + drug_pages + disease_articles + qa."""
    empty = {"complaint_guides": [], "drug_pages": [], "articles": [], "qa": []}
    if not os.path.exists(KNOWLEDGE_DB_PATH):
        return empty

    conn = _connect_with_normalize(KNOWLEDGE_DB_PATH)
    tokens = _tokenize(user_text)
    cur = conn.cursor()
    out = {}

    # 1) دليل أدوية لشكوى (من مقالات روشيتا) — من مقالة، مش نشرة رسمية
    if _ensure_fts(
        conn, "drug_guide_items",
        "COALESCE(complaint,'') || ' ' || COALESCE(brand_header,'') || ' ' || "
        "COALESCE(uses_text,'') || ' ' || COALESCE(active_text,'')",
        "drug_guide_items_fts",
    ):
        hits = _fts_search(conn, "drug_guide_items_fts", tokens, limit * 4)
        per_article = {}
        for rowid, score in hits:
            cur.execute(
                "SELECT complaint, brand_header, uses_text, active_text "
                "FROM drug_guide_items WHERE rowid = ?",
                (rowid,),
            )
            row = cur.fetchone()
            if not row:
                continue
            brand = _clean_brand_header(row[1])
            key = (row[0], brand)
            snippet = (row[2] or "").strip()
            entry = per_article.get(key)
            if entry is None or len(snippet) > len(entry["snippet"]):
                per_article[key] = {
                    "source": "article_drug_guide",
                    "article_title": row[0],
                    "brand": brand,
                    "snippet": snippet[:300],
                    "active_ingredient": row[3],
                    "score": round(score, 2),
                }
        out["complaint_guides"] = sorted(
            per_article.values(), key=lambda g: g["score"], reverse=True
        )[:limit]
    else:
        out["complaint_guides"] = []

    # 2) صفحات دواء كاملة
    if _ensure_fts(
        conn, "drug_pages",
        "COALESCE(title,'') || ' ' || COALESCE(indications,'')",
        "drug_pages_fts",
    ):
        hits = _fts_search(conn, "drug_pages_fts", tokens, limit * 3)
        pages, seen = [], set()
        for rowid, score in hits:
            cur.execute(
                "SELECT title, brand, indications, side_effects, drug_id "
                "FROM drug_pages WHERE rowid = ?",
                (rowid,),
            )
            row = cur.fetchone()
            if not row or row[0] in seen:
                continue
            seen.add(row[0])
            pages.append({
                "source": "article_drug_page",
                "title": row[0],
                "brand": row[1],
                "indications": (row[2] or "")[:300],
                "linked_drug_id": row[4],
                "score": round(score, 2),
            })
            if len(pages) >= limit:
                break
        out["drug_pages"] = pages
    else:
        out["drug_pages"] = []

    # 3) مقالات أمراض
    if _ensure_fts(
        conn, "disease_articles",
        "COALESCE(title,'') || ' ' || COALESCE(condition,'') || ' ' || "
        "COALESCE(symptoms,'') || ' ' || COALESCE(treatment,'') || ' ' || "
        "COALESCE(causes,'')",
        "disease_articles_fts",
    ):
        hits = _fts_search(conn, "disease_articles_fts", tokens, limit * 3)
        articles, seen = [], set()
        for rowid, score in hits:
            cur.execute(
                "SELECT title, condition, treatment FROM disease_articles WHERE rowid = ?",
                (rowid,),
            )
            row = cur.fetchone()
            if not row or row[0] in seen:
                continue
            seen.add(row[0])
            articles.append({
                "source": "disease_article",
                "title": row[0],
                "condition": row[1],
                "treatment_snippet": (row[2] or "")[:300],
                "score": round(score, 2),
            })
            if len(articles) >= limit:
                break
        out["articles"] = articles
    else:
        out["articles"] = []

    # 4) أسئلة وأجوبة — بنفضّل جودة "مقبول"، ولو الفلتر ده مرجعش حاجة
    #    (زي الركود اللي ظهر قبل كده) بنرجع لأي نتيجة تانية بدل ما
    #    نرجّع صفر نتايج بالغلط
    if _ensure_fts(
        conn, "qa",
        "COALESCE(question,'') || ' ' || COALESCE(specialty,'')",
        "qa_fts",
    ):
        hits = _fts_search(conn, "qa_fts", tokens, limit * 4)
        preferred, fallback = [], []
        for rowid, score in hits:
            cur.execute(
                "SELECT question, answer, specialty, quality FROM qa WHERE rowid = ?",
                (rowid,),
            )
            row = cur.fetchone()
            if not row:
                continue
            entry = {
                "source": "qa",
                "question": row[0],
                "answer": (row[1] or "")[:400],
                "specialty": row[2],
                "score": round(score, 2),
            }
            (preferred if row[3] == "مقبول" else fallback).append(entry)
        out["qa"] = (preferred or fallback)[:limit]
    else:
        out["qa"] = []

    conn.close()
    return out


def search_everything(user_text, limit=5):
    """الدالة الموحّدة: ترجع كل حاجة عندنا ليها علاقة بكلام المريض،
    من كل المصادر، كل واحدة معلّمة بمصدرها."""
    result = {"drugs_db": search_drugs_db(user_text, limit=limit)}
    result.update(search_knowledge_db(user_text, limit=limit))
    return result


if __name__ == "__main__":
    import sys
    import json

    query = " ".join(sys.argv[1:]) or "عندي صداع"
    print(f"=== البحث عن: {query} ===")
    print(json.dumps(search_everything(query), ensure_ascii=False, indent=2))


def get_full_drug_info(slug):
    """بتجيب كل أقسام drug_pages (مصدرها روشيتا) لدواء معيّن."""
    if not slug or not os.path.exists(DB_PATH) or not os.path.exists(KNOWLEDGE_DB_PATH):
        return None

    conn1 = sqlite3.connect(DB_PATH)
    row = conn1.execute("SELECT rowid FROM drugs WHERE slug = ?", (slug,)).fetchone()
    conn1.close()
    if not row:
        return None
    drug_rowid = row[0]

    conn2 = sqlite3.connect(KNOWLEDGE_DB_PATH)
    conn2.row_factory = sqlite3.Row
    page = conn2.execute(
        """SELECT title, indications, how_to_use, contraindications, side_effects,
                  storage, warnings, alternatives, category, source, match_score
           FROM drug_pages WHERE drug_id = ?
           ORDER BY match_score DESC LIMIT 1""",
        (drug_rowid,),
    ).fetchone()
    conn2.close()
    if not page:
        return None

    sections = {
        "دواعي الاستعمال": page["indications"],
        "طريقة الاستعمال": page["how_to_use"],
        "موانع الاستعمال": page["contraindications"],
        "الأعراض الجانبية": page["side_effects"],
        "طريقة التخزين": page["storage"],
        "تحذيرات واحتياطات": page["warnings"],
        "بدائل مذكورة في المصدر": page["alternatives"],
    }
    sections = {k: v for k, v in sections.items() if v and str(v).strip()}
    if not sections:
        return None

    return {"title": page["title"], "category": page["category"], "source": page["source"], "sections": sections}