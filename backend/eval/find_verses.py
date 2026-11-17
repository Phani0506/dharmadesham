import sqlite3

conn = sqlite3.connect("dharmadesham/backend/scriptures.db")
c = conn.cursor()

print("--- Ramayana Matches ---")
queries = [
    "RAM_01_001_001",
    "RAM_01_001_002",
    "RAM_01_002_014",
    "RAM_03_001_001",
]
for q in queries:
    r = c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE id = ?", (q,)).fetchone()
    if r:
        print(r[0], r[1], r[2][:50].replace("\n", " "))

print("\nSearching Ramayana for 'रामो विग्रहवान् धर्मः' or similar:")
for r in c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE scripture = 'RAMAYANA' AND sanskrit LIKE '%विग्रहवान्%' LIMIT 5").fetchall():
    print(r[0], r[1], r[2][:60].replace("\n", " "))

print("\nSearching Ramayana for 'सत्यमेव' or truth in Ayodhya Kanda:")
for r in c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE scripture = 'RAMAYANA' AND sanskrit LIKE '%सत्यमेवानृशंसं च%' LIMIT 5").fetchall():
    print(r[0], r[1], r[2][:60].replace("\n", " "))
if not c.fetchall():
    for r in c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE scripture = 'RAMAYANA' AND source_reference LIKE '%Ayodhya Kanda Sarga 109%' LIMIT 3").fetchall():
        print(r[0], r[1], r[2][:60].replace("\n", " "))

print("\n--- Mahabharata Matches ---")
queries_m = [
    "MBH_01_001_001",
    "MBH_01_001_002",
    "MBH_01_056_033",
    "MBH_18_005_049",
]
for q in queries_m:
    r = c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE id = ?", (q,)).fetchone()
    if r:
        print(r[0], r[1], r[2][:50].replace("\n", " "))

print("\nSearching Mahabharata for 'यतो धर्मस्ततो जयः':")
for r in c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE scripture = 'MAHABHARATA' AND sanskrit LIKE '%यतो धर्मस्ततो जय%' LIMIT 5").fetchall():
    print(r[0], r[1], r[2][:60].replace("\n", " "))

print("\nSearching Mahabharata for 'ऊर्ध्वबाहुर्' (Bharata Savitri):")
for r in c.execute("SELECT id, source_reference, sanskrit FROM verses WHERE scripture = 'MAHABHARATA' AND sanskrit LIKE '%ऊर्ध्वबाहु%' LIMIT 5").fetchall():
    print(r[0], r[1], r[2][:60].replace("\n", " "))

conn.close()

