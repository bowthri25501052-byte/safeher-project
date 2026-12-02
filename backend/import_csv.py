<<<<<<< HEAD
import csv
import os
import sqlite3

BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_FOLDER, "safeher.db")
CSV_PATH = os.path.join(BASE_FOLDER, "data", "crimes.csv")

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Pazhaya (dummy) crimes ellam delete pannu
cur.execute("DELETE FROM crimes")

added = 0
skipped = 0

with open(CSV_PATH, newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    for row in reader:
        area = cur.execute(
            "SELECT id FROM areas WHERE name = ?", (row["area"].strip(),)
        ).fetchone()

        if area is None:
            print("Area kedaikala, skip:", row["area"])
            skipped += 1
            continue

        cur.execute(
            "INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)",
            (area[0], row["crime_type"].strip(), row["crime_date"].strip()),
        )
        added += 1

conn.commit()
conn.close()
=======
import csv
import os
import sqlite3

BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_FOLDER, "safeher.db")
CSV_PATH = os.path.join(BASE_FOLDER, "data", "crimes.csv")

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Pazhaya (dummy) crimes ellam delete pannu
cur.execute("DELETE FROM crimes")

added = 0
skipped = 0

with open(CSV_PATH, newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    for row in reader:
        area = cur.execute(
            "SELECT id FROM areas WHERE name = ?", (row["area"].strip(),)
        ).fetchone()

        if area is None:
            print("Area kedaikala, skip:", row["area"])
            skipped += 1
            continue

        cur.execute(
            "INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)",
            (area[0], row["crime_type"].strip(), row["crime_date"].strip()),
        )
        added += 1

conn.commit()
conn.close()
>>>>>>> deac248706674ccfccc057db35cef530ad79f44a
print("Done!", added, "crimes added,", skipped, "skipped.")