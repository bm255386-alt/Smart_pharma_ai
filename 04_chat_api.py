# scripts/04_chat_api.py - API بسيط فوق نفس المساعد الطبي (03_chat_app.py)
# ما بيعدلش في 03_chat_app.py خالص - بس بيحمله كموديول ويستخدم respond()
# الموجودة فيه مباشرة، عشان ميحصلش تحميل مزدوج للموديلات (embedder,
# chromadb, قاموس اللهجات...) ومنفس زمن تشغيل بطيء مرتين.
import importlib.util
import sys
from pathlib import Path

from flask import Flask, request, jsonify
from flask_cors import CORS

SCRIPTS_DIR = Path(__file__).parent
CHAT_APP_PATH = SCRIPTS_DIR / "03_chat_app.py"

# اسم الملف بيبدأ برقم (03_chat_app) فمينفعش نعمل "import" عادي بيه
# (مش اسم موديول بايثون صالح أصلاً) - فبنحمّله يدويًا بمساره الكامل.
spec = importlib.util.spec_from_file_location("chat_app_core", CHAT_APP_PATH)
chat_app_core = importlib.util.module_from_spec(spec)
sys.modules["chat_app_core"] = chat_app_core
spec.loader.exec_module(chat_app_core)
# تنفيذ السطر ده بيشغّل كل حاجة في 03_chat_app.py (تحميل الموديلات،
# الاتصال بـ ChromaDB، تحميل قاموس اللهجات...) ما عدا الجزء اللي تحت
# "if __name__ == '__main__':" بتاعه (يعني من غير ما يفتح واجهة
# Gradio على بورت 7860) - فبنقدر نستخدم دالة respond() بتاعته مباشرة.

app = Flask(__name__)
CORS(app)  # يسمح لفرونت إند "واثق" (شغال على بورت/أصل مختلف) يكلم الـ API ده


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"status": "error", "reply": "يرجى كتابة سؤالك أو وصف الأعراض."})

    try:
        reply = chat_app_core.respond(message, [])
        return jsonify({"status": "ok", "reply": reply})
    except Exception as e:
        return jsonify({"status": "error", "reply": f"حدث خطأ في معالجة السؤال: {e}"})


if __name__ == "__main__":
    print(" API الشات الطبي شغال على http://127.0.0.1:5050")
    app.run(host="0.0.0.0", port=5050, debug=False)