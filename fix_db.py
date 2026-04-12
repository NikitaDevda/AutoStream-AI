import sqlite3
import os

db_path = "autostream.db"

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    try:
        # thread_id column add karne ki koshish karein
        conn.execute("ALTER TABLE conversations ADD COLUMN thread_id TEXT;")
        conn.commit()
        print("✅ Column 'thread_id' successfully add ho gaya!")
    except sqlite3.OperationalError:
        print("⚠️ Column 'thread_id' shayad pehle se hi hai.")
    finally:
        conn.close()
else:
    print("❌ autostream.db file nahi mili. Path check karein.")