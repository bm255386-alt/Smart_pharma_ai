# scripts/03_chat_app.py - المساعد الطبي الذكي (النسخة النهائية - لا أخطاء لغوية)
import os
import re
import json
import difflib
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

import torch
import chromadb
import ollama
import gradio as gr
from sentence_transformers import SentenceTransformer

# =============================================================================
# بلوك 1: الإعدادات والمسارات
# =============================================================================
ROOT = Path(__file__).parent.parent
KB_DIR = ROOT / "kb"
PROC_DIR = ROOT / "data" / "processed"
DICT_DIR = ROOT / "data" / "dictionaries"
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

LLM_MODEL = "qwen2.5:7b"
EMB_MODEL = "BAAI/bge-m3"
COLLECTION_NAME = "medical_kb"
DRUG_MAP_FILE = PROC_DIR / "drug_names_map.json"
DIALECT_FILE = DICT_DIR / "egyptian_medical_dialect.json"

# =============================================================================
# بلوك 2: Logging
# =============================================================================
class ChatLogger:
    def __init__(self):
        self.log_file = LOG_DIR / "chat_log.jsonl"
        self.error_file = LOG_DIR / "errors.log"
        logging.basicConfig(
            filename=str(self.error_file),
            level=logging.ERROR,
            format="%(asctime)s | %(levelname)s | %(message)s",
            encoding="utf-8",
        )

    def log_chat(self, question: str, answer: str, search_type: str,
                 sources: List[str], emergency: bool = False):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "timestamp": datetime.now().isoformat(),
                    "question": question,
                    "answer": answer[:500],
                    "search_type": search_type,
                    "sources": sources,
                    "emergency": emergency
                }, ensure_ascii=False) + "\n")
        except Exception as e:
            logging.error(f"Logging error: {e}")

logger = ChatLogger()

# =============================================================================
# بلوك 3: دوال استخراج وتنظيف النصوص
# =============================================================================
def extract_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(extract_text(item.get("text") or item.get("content")))
        return " ".join(p for p in parts if p).strip()
    if isinstance(content, dict):
        return extract_text(content.get("text") or content.get("content"))
    return str(content)

def clean_context_text(text: str) -> str:
    """ينظف النص من الأحرف الغريبة والإنجليزية"""
    if not text:
        return ""
    # إزالة النص الصيني
    text = re.sub(r'[\u4e00-\u9fff]+', '', text)
    # إزالة اللينكات
    text = re.sub(r'https?://\S+', '', text)
    # إزالة النص الإنجليزي بين قوسين
    text = re.sub(r'\([A-Za-z\s]+\)', '', text)
    # تنظيف المسافات
    text = re.sub(r'\s+', ' ', text).strip()
    return text

# =============================================================================
# بلوك 4: Post-Processing صارم جداً + Validation
# =============================================================================
def has_foreign_chars(text: str) -> bool:
    """يتحقق من وجود حروف أجنبية (لاتينية، سيريلية، صينية، إلخ)"""
    # السماح فقط بالعربية، الأرقام، والرموز الأساسية
    foreign_pattern = re.compile(r'[A-Za-z\u0400-\u04FF\u4e00-\u9fff]')
    return bool(foreign_pattern.search(text))

def clean_reply_strict(text: str) -> str:
    """
    تنظيف صارم للرد:
    1. إزالة أي حرف لاتيني أو سيريلي أو صيني
    2. إصلاح الجمل المكسورة
    3. إزالة المصادر
    """
    if not text:
        return text
    
    # 1. إزالة المصادر
    text = re.sub(r'\n+📚\s*\*\*المصادر:\*\*.*', '', text, flags=re.DOTALL)
    text = re.sub(r'\n+المصادر:.*', '', text, flags=re.DOTALL)
    text = re.sub(r'\n+Sources:.*', '', text, flags=re.DOTALL)
    
    # 2. إزالة أي كلمة تحتوي على حروف لاتينية (مثل "للتثقيф" أو "الأنفلوانza")
    # نزيل الكلمة بالكامل إذا فيها حرف أجنبي
    text = re.sub(r'\S*[A-Za-z\u0400-\u04FF\u4e00-\u9fff]\S*', '', text)
    
    # 3. إزالة الحروف الأجنبية المفردة المتبقية
    text = re.sub(r'[A-Za-z\u0400-\u04FF\u4e00-\u9fff]', '', text)
    
    # 4. إزالة الأقواس الفاضية
    text = re.sub(r'\(\s*\)', '', text)
    text = re.sub(r'\[\s*\]', '', text)
    
    # 5. تنظيف المسافات والرموز
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s+([.,،؛:])', r'\1', text)
    text = re.sub(r'([.,،؛:])\s*', r'\1 ', text)
    
    # 6. إصلاح الجمل المكسورة (مثل "مثل ثلاث مرات يومياً")
    # نزيل "مثل" إذا كانت في نهاية جملة بدون اسم بعدها
    text = re.sub(r'مثل\s+([^\s]+)\s+يومياً', r'\1 يومياً', text)
    
    return text.strip()

def validate_response(text: str) -> Tuple[bool, str]:
    """
    يتحقق من جودة الرد.
    Returns: (is_valid, error_message)
    """
    if not text:
        return False, "الرد فارغ"
    
    if has_foreign_chars(text):
        return False, "يحتوي على حروف أجنبية"
    
    # التحقق من جمل مكسورة
    if re.search(r'مثل\s+ثلاث\s+مرات', text):
        return False, "جملة مكسورة (مثل ثلاث مرات)"
    
    if re.search(r'مثل\s+\d+', text):
        return False, "جملة مكسورة (مثل + رقم)"
    
    return True, ""

# =============================================================================
# بلوك 5: تحميل النماذج والبيانات
# =============================================================================
print("⏳ جاري تحميل النماذج والبيانات...")
device = "cuda" if torch.cuda.is_available() else "cpu"

embedder = SentenceTransformer(EMB_MODEL, device=device)
if device == "cuda":
    embedder.half()

client = chromadb.PersistentClient(path=str(KB_DIR))
collection = client.get_collection(COLLECTION_NAME)
print(f"✅ الفهرس: {collection.count():,} سجل | الجهاز: {device}")

# تحميل خريطة الأدوية
drug_names_list: List[str] = []
drug_name_to_id: Dict[str, str] = {}
if DRUG_MAP_FILE.exists():
    with open(DRUG_MAP_FILE, 'r', encoding='utf-8') as f:
        drug_map = json.load(f)
        drug_names_list = list(drug_map.keys())
        drug_name_to_id = drug_map
    print(f"✅ أسماء الأدوية: {len(drug_names_list):,}")

# =============================================================================
# بلوك 6: قاموس اللهجات
# =============================================================================
DIALECT_DICT: Dict[str, str] = {}

def load_dialect_dictionary():
    global DIALECT_DICT
    if DIALECT_FILE.exists():
        try:
            with open(DIALECT_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            entries = data.get("entries", [])
            for entry in entries:
                category = entry.get("category", "")
                standard = entry.get("standard_arabic", "")
                word = entry.get("dialect_word", "").strip()
                variations = entry.get("variations", [])
                confidence = entry.get("confidence", 0.9)

                if confidence >= 0.89 and standard and word:
                    DIALECT_DICT[word] = standard
                    for var in variations:
                        v = var.strip()
                        if v and v != word:
                            DIALECT_DICT[v] = standard
            print(f"✅ قاموس اللهجات: {len(DIALECT_DICT):,} كلمة")
        except Exception as e:
            print(f"⚠️ خطأ في تحميل القاموس: {e}")

load_dialect_dictionary()

def expand_dialect(text: str) -> str:
    result = text
    sorted_words = sorted(DIALECT_DICT.keys(), key=len, reverse=True)
    for word in sorted_words:
        pattern = rf'\b{re.escape(word)}\b'
        result = re.sub(pattern, DIALECT_DICT[word], result, flags=re.IGNORECASE)
    return result

# =============================================================================
# بلوك 7: فحص الطوارئ
# =============================================================================
EMERGENCY_PATTERNS = [
    r"(الم|وجع|ضغط|ضيق|نغزه)\s*(شديد\w*\s*)?(في|ف|ب)?\s*(ال)?(صدر|قلب)",
    r"(صعوبه|ضيق|انقطاع)\s*(في\s*)?(ال)?(تنفس|نفس)",
    r"(مش قادر|مش عارف)\s*(أتنفس|انفس)",
    r"(اغماء|اغمي\s*عل\w*|فقدت\s*الوعي|فاقد\s*الوعي|غيبوبه)",
    r"نزيف\s*(شديد|حاد|غزير)|(بنزف|بينزف)\s*(كتير|جامد|بشده)",
    r"(وشه?|وجهي|فمي)\s*\w*\s*(مايل|اعوج)|(شلل|خدر)\s*(مفاجئ|فجاه)",
    r"جرعه\s*(زايده|زائده)|تسمم|ابتلع\w*\s*(سم|مبيد|منظف)",
    r"(حامل|حمل)\s*.*(نزيف|نزول\s*دم\s*(كتير|شديد))",
    r"(اقتل|اذي|اوذي)\s*نفسي|انتحر|مش\s*عايز\s*اعيش",
]
EMERGENCY_REGEX = [re.compile(p, re.IGNORECASE) for p in EMERGENCY_PATTERNS]

def check_emergency(text: str) -> Optional[str]:
    if any(r.search(text) for r in EMERGENCY_REGEX):
        return (
            "⚠️ **تنبيه طوارئ:** الأعراض اللي ذكرتها ممكن تكون خطيرة وتحتاج تدخل فوري.\n\n"
            "🚑 اتصل بالإسعاف **123** أو روح أقرب طوارئ فورًا.\n\n"
            "⚕️ هذا المساعد للمعلومات العامة فقط ولا يغني عن التقييم الطبي العاجل."
        )
    return None

# =============================================================================
# بلوك 8: البحث الهجين
# =============================================================================
def search_drug_by_name(drug_name: str) -> Tuple[Optional[str], List[str], str]:
    drug_name_lower = drug_name.lower().strip()

    # Stage 1: Exact match
    if drug_name_lower in drug_name_to_id:
        drug_id = drug_name_to_id[drug_name_lower]
        print(f"[بحث دواء] Exact match: ID = {drug_id}")
        res = collection.get(ids=[drug_id], include=["documents", "metadatas"])
        if res["documents"] and res["documents"][0]:
            doc = clean_context_text(res["documents"][0])
            return doc if doc else None, [f"💊 دواء: {drug_name}"], "exact_match"

    # Stage 2: Prefix match
    prefix_matches = [name for name in drug_names_list if name.lower().startswith(drug_name_lower)]
    if prefix_matches:
        matched_name = prefix_matches[0]
        print(f"[بحث دواء] Prefix match: '{matched_name}'")
        emb = embedder.encode([matched_name], normalize_embeddings=True).tolist()
        res = collection.query(query_embeddings=emb, n_results=2, where={"source": "drug"})
        if res["documents"] and res["documents"][0] and res["documents"][0][0]:
            doc = clean_context_text(res["documents"][0][0])
            return doc if doc else None, [f"💊 دواء: {matched_name}"], "prefix_match"

    # Stage 3: Fuzzy match (0.8)
    close_matches = difflib.get_close_matches(drug_name_lower, drug_names_list, n=3, cutoff=0.8)
    if close_matches:
        matched_name = close_matches[0]
        print(f"[بحث دواء] Fuzzy match (0.8): '{matched_name}'")
        emb = embedder.encode([matched_name], normalize_embeddings=True).tolist()
        res = collection.query(query_embeddings=emb, n_results=2, where={"source": "drug"})
        if res["documents"] and res["documents"][0] and res["documents"][0][0]:
            doc = clean_context_text(res["documents"][0][0])
            return doc if doc else None, [f"💊 دواء: {matched_name}"], "fuzzy_match_0.8"

    # Stage 4: Fuzzy match (0.7)
    close_matches = difflib.get_close_matches(drug_name_lower, drug_names_list, n=3, cutoff=0.7)
    if close_matches:
        matched_name = close_matches[0]
        print(f"[بحث دواء] Fuzzy match (0.7): '{matched_name}'")
        emb = embedder.encode([matched_name], normalize_embeddings=True).tolist()
        res = collection.query(query_embeddings=emb, n_results=2, where={"source": "drug"})
        if res["documents"] and res["documents"][0] and res["documents"][0][0]:
            doc = clean_context_text(res["documents"][0][0])
            return doc if doc else None, [f"💊 دواء: {matched_name}"], "fuzzy_match_0.7"

    return None, [], "not_found"

def search_symptoms_diseases(query: str) -> Tuple[str, List[str]]:
    expanded = expand_dialect(query)
    print(f"[بحث] السؤال الأصلي: '{query}'")
    print(f"[بحث] بعد اللهجات: '{expanded}'")
    
    emb = embedder.encode([expanded], normalize_embeddings=True).tolist()
    res = collection.query(query_embeddings=emb, n_results=8, where={"source": "qa"})

    context_parts = []
    sources = []
    if res["documents"] and res["documents"][0]:
        for i, doc in enumerate(res["documents"][0]):
            if not doc:
                continue
            doc = clean_context_text(doc)
            if not doc or len(doc) < 20:
                continue
            meta = res["metadatas"][0][i] if res["metadatas"] else {}
            name = meta.get("name", "سؤال طبي")
            context_parts.append(f"[💬 {name}]\n{doc}")
            sources.append(f"💬 {name}")

    return "\n\n---\n\n".join(context_parts), list(dict.fromkeys(sources))[:5]

# =============================================================================
# بلوك 9: SYSTEM PROMPT صارم جداً
# =============================================================================
SYSTEM_PROMPT = """أنت مساعد طبي ذكي متخصص في النظام الصحي المصري.

**قواعدك الصارمة جداً (لا تخالف أي منها):**

1. **أجب بالعربية الفصحى المبسطة فقط** - ممنوع استخدام أي كلمة إنجليزية أو روسية أو صينية أو أي لغة أخرى.
2. **اكتب أسماء الأدوية بالعربية فقط** - مثلاً: "باراسيتامول" وليس "paracetamol" أو "Paracetamol".
3. **لا تختلق أي معلومات** - اعتمد حصراً على "المعلومات المتاحة" المرفقة.
4. **لا تختلق أسماء أدوية** - إذا لم يكن الدواء في المعلومات المتاحة، لا تذكره أبداً.
5. **لا تختلق جرعات** - إذا لم تكن الجرعة في المعلومات المتاحة، لا تذكرها.
6. **لا تختلق طرق استخدام** - إذا لم تكن طريقة الاستخدام في المعلومات، لا تذكرها.
7. **إذا لم تكن المعلومات في النص المرفق، قل بصراحة**: "لا تتوفر معلومات كافية في قاعدة البيانات حول هذا الاستفسار."
8. **لا تذكر المصادر أبداً** في ردك.
9. للأعراض: اذكر الأسباب المحتملة (بدون تشخيص قاطع).
10. للدواء بالاسم: اذكر المادة الفعالة، الاستخدامات، موانع الاستعمال.
11. استخدم عبارات مثل "من الأسباب المحتملة" و"قد يشير إلى".

**تحذير مهم جداً:**
- إذا كانت المعلومات المتاحة لا تتعلق بالسؤال، **لا تستخدمها**.
- قل إنك لا تملك معلومات كافية بدلاً من اختلاق معلومات.
- **ممنوع اختلاق أسماء أدوية أو جرعات أو طرق استخدام غير موجودة في النص المرفق**.
- **ممنوع كتابة أي حرف إنجليزي أو روسي أو صيني في ردك**.

**أسلوب الرد:**
- منظم وواضح (استخدم نقاط وعناوين)
- مختصر (لا تتجاوز 200 كلمة)
- بالعربية المصرية المبسطة
- داعم ومطمئن"""

# =============================================================================
# بلوك 10: دالة الرد الرئيسية مع Retry Mechanism
# =============================================================================
def respond(message: str, history) -> str:
    message = extract_text(message)
    if not message.strip():
        return "يرجى كتابة سؤالك أو وصف الأعراض."

    # 1. فحص الطوارئ
    em = check_emergency(message)
    if em:
        logger.log_chat(message, em, "emergency", [], emergency=True)
        return em

    # 2. كشف نوع السؤال
    message_lower = message.lower().strip()
    
    drug_patterns = [
        r'(?:معلومات\s+عن\s+(?:دواء\s+)?|دواء\s+|دوا\s+)([^\s,،.!?]+)',
        r'^([^\s,،.!?]+(?:\s+[^\s,،.!?]+)?)\s+(?:لل|لـ|ل)(?:ال)?(?:صداع|حرارة|سخونية|كحة|بلغم|مغص|وجع|ألم)',
    ]
    
    is_drug_query = False
    drug_name = None
    for pattern in drug_patterns:
        match = re.search(pattern, message_lower)
        if match:
            is_drug_query = True
            drug_name = match.group(1).strip()
            break
    
    # 3. البحث
    context = ""
    sources = []
    search_type = ""

    if is_drug_query and drug_name:
        print(f"[Intent] Drug query: '{drug_name}'")
        context, sources, search_type = search_drug_by_name(drug_name)
        if not context:
            context, sources = search_symptoms_diseases(message)
            search_type = "drug_fallback"
    else:
        print(f"[Intent] General/Symptom query")
        context, sources = search_symptoms_diseases(message)
        search_type = "symptom"

    # 4. الرد
    if not context:
        msg = "عذرًا، لم أجد معلومات كافية حول هذا الاستفسار في قاعدة البيانات. يُرجى استشارة طبيب متخصص."
        logger.log_chat(message, msg, search_type, sources)
        return msg

    # 5. بناء المحادثة
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"المعلومات المتاحة:\n\n{context}\n\n---\n\nالسؤال: {message}\n\nأجب بناءً على المعلومات أعلاه فقط. لا تختلق معلومات. أجب بالعربية فقط."}
    ]

    # 6. الاستدعاء مع Retry Mechanism
    MAX_RETRIES = 3
    response_text = ""
    
    for attempt in range(MAX_RETRIES):
        try:
            result = ollama.chat(
                model=LLM_MODEL,
                messages=messages,
                options={
                    "temperature": 0.1,
                    "num_ctx": 4096,
                    "num_predict": 600,
                    "repeat_penalty": 1.5,
                    "top_p": 0.8,
                    "top_k": 20
                }
            )
            response_text = result["message"]["content"]
            
            # تنظيف الرد
            response_text = clean_reply_strict(response_text)
            
            # التحقق من جودة الرد
            is_valid, error_msg = validate_response(response_text)
            
            if is_valid:
                break  # الرد صالح، نخرج من الـ loop
            
            # لو الرد فيه أخطاء، نعيد المحاولة مع تحذير أقوى
            print(f"[Retry {attempt+1}/{MAX_RETRIES}] رد غير صالح: {error_msg}")
            messages.append({"role": "assistant", "content": response_text})
            messages.append({"role": "user", "content": " تحذير: ردك يحتوي على أخطاء. أعد الرد بالعربية فقط بدون أي حروف أجنبية أو جمل مكسورة."})
            
        except Exception as e:
            err = f" حدث خطأ في الاتصال بـ Ollama: {e}"
            logger.log_chat(message, err, "error", [])
            return err
    
    # لو كل المحاولات فشلت، نرجع رد افتراضي
    if not response_text or has_foreign_chars(response_text):
        response_text = "عذرًا، حدث خطأ في معالجة الرد. يُرجى استشارة طبيب متخصص."
    
    logger.log_chat(message, response_text, search_type, sources)
    return response_text

# =============================================================================
# بلوك 11: واجهة Gradio
# =============================================================================
def create_interface():
    with gr.Blocks() as demo:
        gr.Markdown("#  المساعد الطبي الذكي")
        gr.Markdown(" للمعلومات العامة فقط ولا يغني عن استشارة الطبيب.")

        chatbot = gr.Chatbot(label="المحادثة الطبية", height=500)

        with gr.Row():
            msg = gr.Textbox(
                label="اكتب سؤالك الطبي هنا",
                placeholder="مثال: 'عندي دفى وصداع' أو 'معلومات عن دواء بنادول'",
                scale=4, lines=2,
            )
            submit_btn = gr.Button("إرسال ", variant="primary", scale=1)

        gr.Examples(
            examples=[
                "عندي سخونية وصداع وعيان من امبارح",
                "هل ينفع أخذ بنادول وأنا حامل؟",
                "معلومات عن دواء زولميجو",
                "عندي وجع في المعدة وغثيان بعد الأكل",
                "أشعر بألم شديد في الصدر وضيق تنفس",
                "عندي كحة وبلغم وحرارة، إيه العلاج؟",
            ],
            inputs=[msg], label="أمثلة",
        )

        clear_btn = gr.Button(" مسح المحادثة", variant="secondary")

        def user_submit(message, history):
            text = extract_text(message)
            if not text.strip():
                return "", history
            history = history + [{"role": "user", "content": text}]
            return "", history

        def bot_respond(history):
            if not history:
                return history
            last_text = extract_text(history[-1].get("content"))
            response = respond(last_text, history[:-1])
            history = history + [{"role": "assistant", "content": response}]
            return history

        msg.submit(user_submit, [msg, chatbot], [msg, chatbot]).then(bot_respond, chatbot, chatbot)
        submit_btn.click(user_submit, [msg, chatbot], [msg, chatbot]).then(bot_respond, chatbot, chatbot)
        clear_btn.click(lambda: [], None, chatbot)

    return demo

if __name__ == "__main__":
    demo = create_interface()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        inbrowser=True,
        theme=gr.themes.Soft(primary_hue="blue", secondary_hue="green"),
        css=".gradio-container { max-width: 1000px; margin: auto; }"
    )