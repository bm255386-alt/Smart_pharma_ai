# test_gpu.py
import torch
from sentence_transformers import SentenceTransformer
import time

print("=" * 60)
print("اختبار سرعة GPU الفعلية")
print("=" * 60)

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f" الجهاز المختار: {device.upper()}")
if device == "cuda":
    print(f" GPU: {torch.cuda.get_device_name(0)}")

print("\n جاري تحميل النموذج...")
model = SentenceTransformer("BAAI/bge-m3", device=device)
if device == "cuda":
    model.half()
    print(" تم تفعيل FP16 لتسريع GPU")

# اختبار السرعة
test_texts = ["هذا اختبار"] * 2000
print(f"\n جاري تشفير 2000 نص...")

start = time.time()
embeddings = model.encode(test_texts, batch_size=256, show_progress_bar=False)
elapsed = time.time() - start

speed = 2000 / elapsed
print(f"\n النتيجة:")
print(f"   الوقت: {elapsed:.2f} ثانية")
print(f"   السرعة: {speed:.0f} نص/ثانية")

if speed > 2000:
    print("    ممتاز جداً! GPU يعمل بكفاءة عالية")
elif speed > 500:
    print("    جيد! GPU يعمل")
else:
    print("    بطيء! قد يكون هناك مشكلة")