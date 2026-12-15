"""
تحويل ملف articles_data.json إلى قاعدة بيانات SQLite منفصلة.
لا يلمس drugs.db أبداً.
"""
import sqlite3
import json
import os

ARTICLES_DB_PATH = "data/articles.db"
JSON_FILE = "articles_data.json"

def init_articles_db():
    os.makedirs("data", exist_ok=True)
    
    conn = sqlite3.connect(ARTICLES_DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            title TEXT,
            text TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_shown (
            date TEXT UNIQUE,
            article_id TEXT
        )
    """)
    
    if os.path.exists(JSON_FILE):
        count = 0
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    art = json.loads(line)
                    if "id" in art and "title" in art and "text" in art:
                        cursor.execute(
                            "INSERT OR IGNORE INTO articles (id, title, text) VALUES (?, ?, ?)",
                            (art["id"], art["title"], art["text"])
                        )
                        count += 1
                except json.JSONDecodeError as e:
                    print(f"⚠️ السطر {line_num}: بيانات غير صالحة")
        
        print(f"✅ تم إدخال {count} مقال بنجاح!")
    else:
        print(f"❌ لم يتم العثور على ملف {JSON_FILE}")
    
    conn.commit()
    conn.close()
    print(f"💾 قاعدة البيانات محفوظة في: {ARTICLES_DB_PATH}")

if __name__ == "__main__":
    init_articles_db()