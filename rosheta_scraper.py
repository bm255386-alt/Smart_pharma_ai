بيسحب من موقع روشته واحنا سيبينه لحد مانفكر هل هنخلي التطبيق يوصف دواء حسب المرض  


import json
import os
import requests
from bs4 import BeautifulSoup

# 1. تحديد الرابط المستهدف لموقع روشتة
TARGET_URL = "https://rosheta.com/drugs"

# إعداد الـ Headers لمنع حظر السكربت من قبل الموقع
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def scrape_rosheta_drugs():
    print("[*] جاري الاتصال بموقع روشتة وسحب البيانات...")
    
    try:
        response = requests.get(TARGET_URL, headers=HEADERS, timeout=10)
        
        if response.status_code != 200:
            print(f"[!] خطأ في الاتصال بالموقع. رمز الاستجابة: {response.status_code}")
            return []

        soup = BeautifulSoup(response.text, "html.parser")
        drugs_list = []

        # عدل هذا الكلاس حسب الهيكل الحقيقي لعناصر الأدوية في الموقع عند فحص الصفحة (Inspect)
        drug_cards = soup.find_all("div", class_="drug-card-class")

        for card in drug_cards:
            # استخراج اسم الدواء
            name_elem = card.find("h2", class_="drug-name")
            drug_name = name_elem.text.strip() if name_elem else "غير متوفر"

            # استخراج المادة الفعالة
            ingredient_elem = card.find("span", class_="active-ingredient")
            active_ingredient = ingredient_elem.text.strip() if ingredient_elem else "غير متوفر"

            # استخراج التركيز
            concentration_elem = card.find("span", class_="concentration")
            concentration = concentration_elem.text.strip() if concentration_elem else "غير متوفر"

            # تجميع البيانات في هيكل منظم
            drug_data = {
                "drug_name": drug_name,
                "active_ingredient": active_ingredient,
                "concentration": concentration,
                "source": "Rosheta"
            }

            drugs_list.append(drug_data)

        print(f"[+] تم بنجاح استخراج بيانات {len(drugs_list)} دواء!")
        return drugs_list

    except Exception as e:
        print(f"[!] حدث خطأ أثناء الـ Scraping: {e}")
        return []

def save_to_local_database(data):
    # إنشاء المجلد محلياً إذا لم يكن موجوداً
    output_dir = "data/processed"
    os.makedirs(output_dir, exist_ok=True)
    
    file_path = os.path.join(output_dir, "egyptian_drugs_local.json")

    # حفظ البيانات بصيغة JSON على جهازك
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    print(f"[✔] تم حفظ البيانات المحلية بنجاح في المسار: {file_path}")

if __name__ == "__main__":
    scraped_data = scrape_rosheta_drugs()
    
    if scraped_data:
        save_to_local_database(scraped_data)
    else:
        print("[!] لم يتم العثور على بيانات لاستخراجها (تأكد من مطابقة أسماء الـ CSS Classes لتصميم الموقع الفعلي).")