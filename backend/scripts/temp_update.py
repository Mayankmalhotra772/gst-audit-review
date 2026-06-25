import sqlite3
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATABASES = [
    ROOT / "backend" / "data" / "app.db",
    ROOT / "backend" / "data" / "app.db.demo",
    ROOT / "backend" / "data" / "app.db.dev"
]

# Regex to match any tag like [something -> something]
TAG_PATTERN = re.compile(r"\s*\[[^\]]*->[^\]]*\]")

def clean_text(text: str) -> str:
    cleaned = TAG_PATTERN.sub("", text)
    # Collapse double spaces if any were left by the removal
    return " ".join(cleaned.split()).strip()

def main():
    for db_path in DATABASES:
        if not db_path.exists():
            print(f"Skipping non-existent DB: {db_path}")
            continue
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT id, original_text FROM paragraphs").fetchall()
            
            updated_count = 0
            for row in rows:
                orig = row["original_text"]
                cleaned = clean_text(orig)
                if orig != cleaned:
                    conn.execute(
                        "UPDATE paragraphs SET original_text = ? WHERE id = ?",
                        (cleaned, row["id"])
                    )
                    updated_count += 1
            
            if updated_count > 0:
                conn.commit()
                print(f"Successfully updated {updated_count} rows in {db_path.name}")
            else:
                print(f"No rows needed updating in {db_path.name}")
            conn.close()
        except Exception as e:
            print(f"Error updating {db_path.name}: {e}")

if __name__ == "__main__":
    main()
