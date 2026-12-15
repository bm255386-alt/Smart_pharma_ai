import os
import uuid
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from recognize import (
    recognize_drug, check_interaction, search_by_symptom,
    check_user_contraindications,
)
from failure_log import log_failed_case, get_unreviewed_cases, mark_case_reviewed
import traceback
from knowledge_search import search_everything
from generate import generate_answer, NO_INFO_MARKER

app = Flask(__name__)
CORS(app)  # يسمح للفرونت إند (موقع مختلف) إنه يكلّم الـ API من غير مشاكل

UPLOAD_FOLDER = "data/uploads_temp"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# حماية بسيطة: نوع الملفات المسموح بيها بس، وحجم أقصى
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_FILE_SIZE_MB = 10
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE_MB * 1024 * 1024


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "message": "Smart Pharma AI API شغال"})


@app.route("/recognize", methods=["POST"])
def recognize_endpoint():
    if "image" not in request.files:
        return jsonify({"status": "error", "message": "مفيش صورة اتبعتت"}), 400

    file = request.files["image"]

    if file.filename == "":
        return jsonify({"status": "error", "message": "اسم الملف فاضي"}), 400

    if not allowed_file(file.filename):
        return jsonify({"status": "error", "message": "نوع الملف مش مسموح به (jpg, jpeg, png بس)"}), 400

    # اسم فريد لكل صورة عشان متتضاربش مع بعض لو أكتر من مستخدم بيستخدم في نفس الوقت
    temp_filename = f"{uuid.uuid4()}_{file.filename}"
    temp_path = os.path.join(UPLOAD_FOLDER, temp_filename)
    file.save(temp_path)

    try:
        result = recognize_drug(image_path=temp_path)
    except Exception as e:
        # أي استثناء غير متوقع (مكتبة ناقصة، صورة تالفة، ...) كان قبل كده
        # بيوقف الطلب بصفحة HTML من فلاسك، فالفرونت إند كان بيفشل في
        # تحويلها لـ JSON ويظهر رسالة "مقدرناش نوصل للسيرفر" المضلّلة
        # حتى لو السيرفر شغال فعلًا. دلوقتي بنرجّع خطأ JSON واضح،
        # وبنسجّل الحالة في نظام تسجيل الأخطاء عشان المراجعة لاحقًا.
        traceback.print_exc()
        log_failed_case(
            original_image_path=temp_path,
            reason=f"unexpected_exception: {type(e).__name__}: {e}",
        )
        return jsonify({
            "status": "error",
            "message": "حصلت مشكلة غير متوقعة أثناء تحليل الصورة. سجّلنا الحالة وهنراجعها.",
        }), 500
    finally:
        # نمسح الصورة المؤقتة بعد المعالجة علطول، سواء نجحت أو فشلت
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return jsonify(result)


@app.route("/search", methods=["POST"])
def search_endpoint():
    data = request.get_json(silent=True)

    if not data or "text" not in data or not data["text"].strip():
        return jsonify({"status": "error", "message": "محتاج تبعت اسم الدواء في الحقل text"}), 400

    result = recognize_drug(manual_text=data["text"].strip())
    return jsonify(result)


@app.route("/search_by_symptom", methods=["POST"])
def search_by_symptom_route():
    data = request.get_json(silent=True)

    if not data or "text" not in data or not data["text"].strip():
        return jsonify({"status": "error", "message": "محتاج تبعت وصف العرض في الحقل text"}), 400

    results = search_by_symptom(data["text"].strip())
    return jsonify({"status": "ok", "results": results})


@app.route("/ask", methods=["POST"])
def ask_route():
    """
    البحث الموحّد: بياخد كلام حر من المريض (عرض/شكوى) ويرجع كل حاجة
    ليها علاقة من كل المصادر عندنا (قاعدة الأدوية + مقالات روشيتا +
    أسئلة وأجوبة فيزيتا)، كل نتيجة معلّمة بمصدرها.
    """
    data = request.get_json(silent=True)

    if not data or "text" not in data or not data["text"].strip():
        return jsonify({"status": "error", "message": "محتاج تبعت وصف الشكوى في الحقل text"}), 400

    results = search_everything(data["text"].strip())
    return jsonify({"status": "ok", "results": results})


def _best_suggestion_score(suggestions):
    scores = [s.get("score", 0) for s in suggestions if isinstance(s.get("score", 0), (int, float))]
    return max(scores) if scores else 0


@app.route("/chat", methods=["POST"])
def chat_route():
    """
    نقطة دخول واحدة للشات الحر: بتاخد أي رسالة من المستخدم (اسم دواء،
    عرض/شكوى، أو سؤال طبي عام) وتقرر هي إيه، وترجع رد نصي + بيانات
    مفصّلة حسب النوع.

    منطق القرار (قواعد بسيطة، من غير أي موديل):
      1) جرّب أول حاجة نسبة لاسم دواء حقيقي (زي البحث اليدوي العادي).
         لو السكور عالي (قريب جدًا من اسم دواء)، يبقى ده أكيد قصده
         دواء معيّن -> رجّع كارت الدواء كامل.
      2) غير كده، دوّر في كل مصادر المعرفة (knowledge_search) وابني
         رد نصي مختصر من أهم حاجة لقيناها من كل مصدر.
    """
    data = request.get_json(silent=True)
    if not data or "message" not in data or not data["message"].strip():
        return jsonify({"status": "error", "message": "اكتب رسالة الأول"}), 400

    text = data["message"].strip()

    drug_result = recognize_drug(manual_text=text)
    if drug_result.get("status") == "suggestions" and _best_suggestion_score(drug_result.get("suggestions", [])) >= 90:
        top = drug_result["suggestions"][0]
        name = top["formulary"].get("arabic") or top["formulary"].get("name")
        return jsonify({
            "status": "ok",
            "intent": "drug_info",
            "reply": f"ده أقرب حاجة لقيتها لكلامك: {name}. التفاصيل تحت:",
            "drug_result": drug_result,
        })

    knowledge = search_everything(text)

    # نحاول الأول نولّد رد طبيعي بالموديل المحلي (Ollama)، مبني فقط
    # على النتايج اللي لقيناها (RAG) — ولو حصل أي مشكلة (Ollama مش
    # شغال، تايم أوت، إلخ) بنرجع تلقائيًا للطريقة القديمة (تجميع
    # النتايج يدويًا) من غير ما نكسر الـ/chat خالص.
    ai_reply, used_model = generate_answer(text, knowledge)

    if ai_reply:
        reply = ai_reply
        # لو الموديل نفسه قال "معنديش معلومة كافية" (يعني النتايج اللي
        # لقيناها مش مرتبطة فعليًا بالسؤال رغم إننا بعتناها له)، لازم
        # مانظهرش كروت النتايج دي تحت — ده بيبان متناقض: رد بيقول
        # "معرفش" وتحته كروت لأدوية/مقالات شكلها إنها إجابة. فبنفضّي
        # الـ knowledge قبل ما نرجعه للفرونت إند في الحالة دي بس.
        if NO_INFO_MARKER in ai_reply:
            knowledge = {
                "drugs_db": [],
                "complaint_guides": [],
                "drug_pages": [],
                "articles": [],
                "qa": [],
            }
    else:
        reply_parts = []
        if knowledge.get("drugs_db"):
            d = knowledge["drugs_db"][0]
            reply_parts.append(f"من قاعدة الأدوية: دواء زي **{d['arabic'] or d['name']}** بيتسخدم لـ: {d['uses_summary'][:120]}")
        if knowledge.get("complaint_guides"):
            g = knowledge["complaint_guides"][0]
            reply_parts.append(f"من مقالة طبية: **{g['brand']}** ({g['article_title']})")
        if knowledge.get("articles"):
            a = knowledge["articles"][0]
            reply_parts.append(f"فيه مقالة عن **{a['condition'] or a['title']}** ممكن تفيدك")
        if knowledge.get("qa"):
            q = knowledge["qa"][0]
            reply_parts.append(f"فيه سؤال مشابه اتسأل لدكتور قبل كده عن {q['specialty'] or 'نفس الموضوع'}")

        if not reply_parts:
            reply = "معنديش معلومة كافية عن ده دلوقتي. جرب تكتب اسم الدواء أو تصف الشكوى بشكل مختلف."
        else:
            reply = "لقيت كذا حاجة ليها علاقة بكلامك:\n- " + "\n- ".join(reply_parts)

    return jsonify({
        "status": "ok",
        "intent": "knowledge_search",
        "reply": reply,
        "knowledge": knowledge,
        "ai_generated": bool(ai_reply),
    })


@app.route("/check_interaction", methods=["POST"])
def check_interaction_route():
    data = request.get_json(silent=True)

    if not data or "slug_a" not in data or "slug_b" not in data:
        return jsonify({"status": "error", "message": "محتاج تبعت slug_a و slug_b"}), 400

    slug_a = (data.get("slug_a") or "").strip()
    slug_b = (data.get("slug_b") or "").strip()

    if not slug_a or not slug_b:
        return jsonify({"status": "error", "message": "محتاج تبعت slug_a و slug_b"}), 400

    result = check_interaction(slug_a, slug_b)
    return jsonify(result)


@app.route("/check_contraindications", methods=["POST"])
def check_contraindications_route():
    """بتفحص دواء واحد (بالـ slug) مقابل الملف الصحي للمستخدم (أمراض/
    حساسيات)، اللي باعت بتاعه هو نفسه (متخزّن عنده محليًا، مش عندنا)."""
    data = request.get_json(silent=True)

    if not data or "slug" not in data:
        return jsonify({"status": "error", "message": "محتاج تبعت slug"}), 400

    result = check_user_contraindications(data.get("slug"), data.get("profile") or {})
    return jsonify({"status": "ok", **result})


# ============================================================
# صور بدائل هيئة الدواء المصرية (EDA Similars) — مجرد ملفات ثابتة
# بنقراها من data/raw/eda_similars/images/ عشان الفرونت إند يعرضها
# ============================================================
EDA_IMAGES_DIR = os.path.join("data", "raw", "eda_similars", "images")


@app.route("/eda_images/<path:filename>")
def eda_image_route(filename):
    return send_from_directory(EDA_IMAGES_DIR, filename)


# ============================================================
# مراجعة الحالات الفاشلة (نظام تسجيل الأخطاء) — عشان الفريق يراجع
# الصور/الأسماء اللي فشلت بعد النشر ويضيف الناقص لقاعدة البيانات
# ============================================================
FAILED_IMAGES_DIR = os.path.join("failed_cases", "images")


@app.route("/admin/failed_cases", methods=["GET"])
def admin_failed_cases():
    cases = get_unreviewed_cases(limit=100)
    for c in cases:
        if c.get("saved_image_path"):
            c["image_url"] = "/admin/failed_image/" + os.path.basename(c["saved_image_path"])
        else:
            c["image_url"] = None
    return jsonify({"status": "ok", "count": len(cases), "cases": cases})


@app.route("/admin/failed_image/<path:filename>")
def admin_failed_image_route(filename):
    return send_from_directory(FAILED_IMAGES_DIR, filename)


@app.route("/admin/failed_cases/<int:case_id>/review", methods=["POST"])
def admin_mark_reviewed(case_id):
    ok = mark_case_reviewed(case_id)
    return jsonify({"status": "ok" if ok else "error"})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000, use_reloader=False)
