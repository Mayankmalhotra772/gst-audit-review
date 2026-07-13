import sqlite3
import os

db_path = "data/app_v3.db"

if not os.path.exists(db_path):
    # Try absolute path from v3 directory
    db_path = "/Users/mayankmalhotra/Developer/thesis/gst-audit-review/v3/data/app_v3.db"

if not os.path.exists(db_path):
    print(f"Error: Database file does not exist at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all nodes
cursor.execute("SELECT node_id, kind, act, num, label, heading FROM nodes")
nodes = cursor.fetchall()

print(f"Total nodes in database: {len(nodes)}")

# Print first 20 nodes to inspect database fields
print("\n=== SAMPLE NODES ===")
for r in nodes[:20]:
    print(r)

cgst_sections_present = set()
cgst_rules_present = set()
igst_sections_present = set()

for node_id, kind, act, num, label, heading in nodes:
    # Print the values to verify matching case
    act_lower = (act or "").strip().lower()
    kind_lower = (kind or "").strip().lower()
    
    if act_lower == "cgst":
        if kind_lower == "section":
            try:
                clean_num = ''.join(c for c in num if c.isdigit())
                if clean_num:
                    cgst_sections_present.add(int(clean_num))
            except ValueError:
                pass
        elif kind_lower == "rule" or kind_lower == "rules" or "rule" in kind_lower:
            try:
                clean_num = ''.join(c for c in num if c.isdigit())
                if clean_num:
                    cgst_rules_present.add(int(clean_num))
            except ValueError:
                pass
    elif act_lower == "igst" and kind_lower == "section":
        try:
            clean_num = ''.join(c for c in num if c.isdigit())
            if clean_num:
                igst_sections_present.add(int(clean_num))
        except ValueError:
            pass

# Check missing CGST Sections (1 to 174)
missing_cgst_sections = []
for i in range(1, 175):
    if i not in cgst_sections_present:
        missing_cgst_sections.append(i)

# Check missing CGST Rules (1 to 162)
missing_cgst_rules = []
for i in range(1, 163):
    if i not in cgst_rules_present:
        missing_cgst_rules.append(i)

# Check missing IGST Sections (1 to 25)
missing_igst_sections = []
for i in range(1, 26):
    if i not in igst_sections_present:
        missing_igst_sections.append(i)

print("\n=== COVERAGE REPORT ===")
print(f"CGST Act Sections present: {len(cgst_sections_present)}/174 (Missing: {len(missing_cgst_sections)})")
if missing_cgst_sections:
    print(f"Missing CGST Sections: {missing_cgst_sections}")

print(f"\nCGST Rules present: {len(cgst_rules_present)}/162 (Missing: {len(missing_cgst_rules)})")
if missing_cgst_rules:
    print(f"Missing CGST Rules: {missing_cgst_rules}")

print(f"\nIGST Act Sections present: {len(igst_sections_present)}/25 (Missing: {len(missing_igst_sections)})")
if missing_igst_sections:
    print(f"Missing IGST Sections: {missing_igst_sections}")

conn.close()
