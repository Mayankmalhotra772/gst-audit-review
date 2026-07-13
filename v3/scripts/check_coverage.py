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

# Check if any node is empty (has no text chunks or text is too short)
cursor.execute("""
    SELECT n.node_id, n.label, n.heading, COUNT(c.id) as chunk_count, SUM(LENGTH(c.text)) as total_len
    FROM nodes n
    LEFT JOIN chunks c ON c.node_id = n.id
    WHERE n.kind IN ('section', 'rule', 'rules')
    GROUP BY n.id
""")
node_chunk_info = cursor.fetchall()

empty_nodes = []
for node_id, label, heading, chunk_count, total_len in node_chunk_info:
    # If no chunks exist, or total text length is under 50 characters, flag it
    if chunk_count == 0 or not total_len or total_len < 50:
        empty_nodes.append((node_id, label, heading, chunk_count, total_len or 0))

cgst_sections_present = set()
cgst_rules_present = set()
igst_sections_present = set()

for node_id, kind, act, num, label, heading in nodes:
    # Print the values to verify matching case
    act_lower = (act or "").strip().lower()
    kind_lower = (kind or "").strip().lower()
    
    if act_lower == "cgst_act" and kind_lower == "section":
        try:
            clean_num = ''.join(c for c in num if c.isdigit())
            if clean_num:
                cgst_sections_present.add(int(clean_num))
        except ValueError:
            pass
    elif act_lower == "cgst_rules" and (kind_lower == "rule" or kind_lower == "rules" or "rule" in kind_lower):
        try:
            clean_num = ''.join(c for c in num if c.isdigit())
            if clean_num:
                cgst_rules_present.add(int(clean_num))
        except ValueError:
            pass
    elif act_lower == "igst_act" and kind_lower == "section":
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

print(f"\n=== EMPTY CHUNK BODIES CHECK ===")
print(f"Total empty nodes (structural headers with no body text chunks): {len(empty_nodes)}")
if empty_nodes:
    print("Empty nodes list:")
    for node_id, label, heading, cc, size in empty_nodes:
        print(f" - {node_id} ({label}): {heading} (chunks: {cc}, size: {size} bytes)")

conn.close()
