import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATABASES = [
    ROOT / "backend" / "data" / "app.db",
    ROOT / "backend" / "data" / "app.db.demo",
    ROOT / "backend" / "data" / "app.db.dev"
]

TARGET_STR = " [multi_provision -> Section 74 r/w Section 122 and Rule 138]"

def main():
    for db_path in DATABASES:
        if not db_path.exists():
            print(f"Skipping non-existent DB: {db_path}")
            continue
        try:
            conn = sqlite3.connect(db_path)
            # Find matching rows
            rows = conn.execute(
                "SELECT id, original_text FROM paragraphs WHERE original_text LIKE ?",
                (f"%{TARGET_STR}%",)
            ).fetchall()
            
            if not rows:
                print(f"No matching rows in {db_path.name}")
                conn.close()
                continue
                
            print(f"Found {len(rows)} matching rows in {db_path.name}. Updating...")
            
            conn.execute(
                "UPDATE paragraphs SET original_text = REPLACE(original_text, ?, '') WHERE original_text LIKE ?",
                (TARGET_STR, f"%{TARGET_STR}%")
            )
            conn.commit()
            conn.close()
            print(f"Successfully updated {db_path.name}")
        except Exception as e:
            print(f"Error updating {db_path.name}: {e}")

if __name__ == "__main__":
    main()
