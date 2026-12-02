<<<<<<< HEAD
import sqlite3
import random
from datetime import date, timedelta

# Database file create aagum (illana open aagum)
conn = sqlite3.connect("safeher.db")
cur = conn.cursor()

# Pazhaya tables irundha delete pannu (thirumba run panna clean ah irukkum)
cur.execute("DROP TABLE IF EXISTS crimes")
cur.execute("DROP TABLE IF EXISTS areas")

# Table 1: areas
cur.execute("""
CREATE TABLE areas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    lat REAL,
    lng REAL
)
""")

# Table 2: crimes
cur.execute("""
CREATE TABLE crimes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id INTEGER,
    crime_type TEXT,
    crime_date TEXT
)
""")

# Areas add pannu
areas = [
    ("Gandhipuram", 11.0183, 76.9725),
    ("RS Puram", 11.0089, 76.9500),
    ("Ukkadam", 10.9900, 76.9600),
    ("Peelamedu", 11.0270, 77.0200),
    ("Singanallur", 10.9990, 77.0230),
    ("Saibaba Colony", 11.0300, 76.9400),
    ("Race Course", 10.9980, 76.9780),
]
cur.executemany("INSERT INTO areas (name, lat, lng) VALUES (?, ?, ?)", areas)

# SAMPLE crime count ovvoru area kum
crime_counts = {
    "Gandhipuram": 18,
    "RS Puram": 6,
    "Ukkadam": 34,
    "Peelamedu": 10,
    "Singanallur": 21,
    "Saibaba Colony": 4,
    "Race Course": 8,
}

crime_types = ["Harassment", "Stalking", "Assault", "Sexual offence", "Theft"]

random.seed(42)  # ovvoru thadavayum same sample data varum

rows = cur.execute("SELECT id, name FROM areas").fetchall()
for area_id, name in rows:
    for i in range(crime_counts[name]):
        crime_type = random.choice(crime_types)
        days_ago = random.randint(0, 365)   # last 1 year kulla
        crime_date = (date.today() - timedelta(days=days_ago)).isoformat()
        cur.execute(
            "INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)",
            (area_id, crime_type, crime_date),
        )

conn.commit()
conn.close()
=======
import sqlite3
import random
from datetime import date, timedelta

# Database file create aagum (illana open aagum)
conn = sqlite3.connect("safeher.db")
cur = conn.cursor()

# Pazhaya tables irundha delete pannu (thirumba run panna clean ah irukkum)
cur.execute("DROP TABLE IF EXISTS crimes")
cur.execute("DROP TABLE IF EXISTS areas")

# Table 1: areas
cur.execute("""
CREATE TABLE areas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    lat REAL,
    lng REAL
)
""")

# Table 2: crimes
cur.execute("""
CREATE TABLE crimes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    area_id INTEGER,
    crime_type TEXT,
    crime_date TEXT
)
""")

# Areas add pannu
areas = [
    ("Gandhipuram", 11.0183, 76.9725),
    ("RS Puram", 11.0089, 76.9500),
    ("Ukkadam", 10.9900, 76.9600),
    ("Peelamedu", 11.0270, 77.0200),
    ("Singanallur", 10.9990, 77.0230),
    ("Saibaba Colony", 11.0300, 76.9400),
    ("Race Course", 10.9980, 76.9780),
]
cur.executemany("INSERT INTO areas (name, lat, lng) VALUES (?, ?, ?)", areas)

# SAMPLE crime count ovvoru area kum
crime_counts = {
    "Gandhipuram": 18,
    "RS Puram": 6,
    "Ukkadam": 34,
    "Peelamedu": 10,
    "Singanallur": 21,
    "Saibaba Colony": 4,
    "Race Course": 8,
}

crime_types = ["Harassment", "Stalking", "Assault", "Sexual offence", "Theft"]

random.seed(42)  # ovvoru thadavayum same sample data varum

rows = cur.execute("SELECT id, name FROM areas").fetchall()
for area_id, name in rows:
    for i in range(crime_counts[name]):
        crime_type = random.choice(crime_types)
        days_ago = random.randint(0, 365)   # last 1 year kulla
        crime_date = (date.today() - timedelta(days=days_ago)).isoformat()
        cur.execute(
            "INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)",
            (area_id, crime_type, crime_date),
        )

conn.commit()
conn.close()
>>>>>>> deac248706674ccfccc057db35cef530ad79f44a
print("Database ready! safeher.db created with sample data.")