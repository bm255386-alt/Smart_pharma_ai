"""
إدارة قاعدة بيانات المقالات الطبية اليومية.
معزول تماماً عن drugs.db - لا يلمس جدول الأدوية.
"""
import sqlite3
from datetime import date
import os

ARTICLES_DB_PATH = "data/articles.db"

def _get_conn():
    """اتصال مؤقت بقاعدة بيانات المقالات."""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(ARTICLES_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_daily_article():
    """
    تجلب مقالاً عشوائياً لليوم الحالي.
    إذا تم اختيار مقال سابقاً اليوم، ترجعه.
    وإلا تختار مقالاً جديداً لم يُعرض اليوم.
    """
    today = date.today().isoformat()
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("SELECT article_id FROM daily_shown WHERE date = ?", (today,))
    row = cursor.fetchone()

    if row:
        article_id = row["article_id"]
    else:
        cursor.execute("""
            SELECT id FROM articles 
            WHERE id NOT IN (SELECT article_id FROM daily_shown WHERE date = ?)
            ORDER BY RANDOM() LIMIT 1
        """, (today,))
        random_row = cursor.fetchone()

        if not random_row:
            cursor.execute("DELETE FROM daily_shown WHERE date < ?", (today,))
            conn.commit()
            cursor.execute("SELECT id FROM articles ORDER BY RANDOM() LIMIT 1")
            random_row = cursor.fetchone()

        article_id = random_row["id"]
        cursor.execute(
            "INSERT INTO daily_shown (date, article_id) VALUES (?, ?)", 
            (today, article_id)
        )
        conn.commit()

    cursor.execute("SELECT id, title, text FROM articles WHERE id = ?", (article_id,))
    article = cursor.fetchone()
    conn.close()

    if article:
        return {
            "id": article["id"],
            "title": article["title"],
            "text": article["text"],
            "url": f"/article/{article['id']}"
        }
    return None


def get_article_by_id(article_id):
    """جلب مقال محدد بالـ ID"""
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, text FROM articles WHERE id = ?", (article_id,))
    article = cursor.fetchone()
    conn.close()
    
    if article:
        return {
            "id": article["id"],
            "title": article["title"],
            "text": article["text"]
        }
    return None
def get_all_articles(page=1, per_page=20, search=""):
    """قائمة المقالات بالترقيم مع بحث اختياري بالعنوان/النص."""
    conn = _get_conn()
    cursor = conn.cursor()
    offset = (max(page, 1) - 1) * per_page

    if search:
        like = f"%{search}%"
        total = cursor.execute(
            "SELECT COUNT(*) FROM articles WHERE title LIKE ? OR text LIKE ?",
            (like, like),
        ).fetchone()[0]
        rows = cursor.execute(
            "SELECT id, title FROM articles WHERE title LIKE ? OR text LIKE ? "
            "ORDER BY id DESC LIMIT ? OFFSET ?",
            (like, like, per_page, offset),
        ).fetchall()
    else:
        total = cursor.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        rows = cursor.execute(
            "SELECT id, title FROM articles ORDER BY id DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        ).fetchall()

    conn.close()
    return {
        "articles": [{"id": r["id"], "title": r["title"], "url": f"/article/{r['id']}"} for r in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
    }