import csv
import os
import secrets
import sqlite3
from datetime import date, datetime
from typing import Optional
import requests

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_FOLDER = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_FOLDER, "safeher.db")
CSV_PATH = os.path.join(BASE_FOLDER, "data", "crimes.csv")

WEIGHTS = {
    "Theft": 2,
    "Harassment": 3,
    "Stalking": 4,
    "Assault": 5,
    "Sexual offence": 5,
}

AREA_LIST = [
    ("Gandhipuram", 11.0183, 76.9725),
    ("RS Puram", 11.0089, 76.9500),
    ("Ukkadam", 10.9900, 76.9600),
    ("Peelamedu", 11.0270, 77.0200),
    ("Singanallur", 10.9990, 77.0230),
    ("Saibaba Colony", 11.0300, 76.9400),
    ("Race Course", 10.9980, 76.9780),
]


def build_database_if_needed():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS areas (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, lat REAL, lng REAL)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS crimes (id INTEGER PRIMARY KEY AUTOINCREMENT, area_id INTEGER, crime_type TEXT, crime_date TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS sos_events (id INTEGER PRIMARY KEY AUTOINCREMENT, lat REAL, lng REAL, note TEXT, created_at TEXT)""")
    # **MUKKIYAM: Reports table create pannu**
    cur.execute("""CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, lat REAL, lng REAL, description TEXT, created_at TEXT)""")

    area_count = cur.execute("SELECT COUNT(*) FROM areas").fetchone()[0]
    if area_count == 0:
        cur.executemany("INSERT INTO areas (name, lat, lng) VALUES (?, ?, ?)", AREA_LIST)
        if os.path.exists(CSV_PATH):
            with open(CSV_PATH, newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    area = cur.execute("SELECT id FROM areas WHERE name = ?", (row["area"].strip(),)).fetchone()
                    if area:
                        cur.execute("INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)", (area[0], row["crime_type"].strip(), row["crime_date"].strip()))
    conn.commit()
    conn.close()

build_database_if_needed()

class Location(BaseModel):
    lat: float
    lng: float

class SOSIn(BaseModel):
    lat: float
    lng: float
    note: str = ""

class CallIn(BaseModel):
    to: str
    lat: Optional[float] = None
    lng: Optional[float] = None

class ReportIn(BaseModel):
    lat: float
    lng: float
    description: str

def recency_factor(crime_date_text):
    crime_date = datetime.strptime(crime_date_text, "%Y-%m-%d").date()
    days_old = (date.today() - crime_date).days
    if days_old <= 30: return 1.0
    if days_old <= 90: return 0.7
    if days_old <= 180: return 0.5
    return 0.3

def calculate_areas():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    areas = conn.execute("SELECT * FROM areas").fetchall()
    result = []
    for area in areas:
        crimes = conn.execute("SELECT crime_type, crime_date FROM crimes WHERE area_id = ?", (area["id"],)).fetchall()
        risk = 0
        for crime in crimes:
            risk += WEIGHTS.get(crime["crime_type"], 1) * recency_factor(crime["crime_date"])
        result.append({"name": area["name"], "lat": area["lat"], "lng": area["lng"], "crimes": len(crimes), "risk": round(risk, 1)})
    conn.close()
    max_risk = max((r["risk"] for r in result), default=1) or 1
    for r in result:
        r["score"] = round(100 - (r["risk"] / max_risk) * 95)
    return result

@app.get("/")
def home():
    return RedirectResponse(url="/app/")

@app.get("/areas")
def get_areas():
    return calculate_areas()

@app.post("/sos")
def create_sos(sos: SOSIn):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO sos_events (lat, lng, note, created_at) VALUES (?, ?, ?, ?)", (sos.lat, sos.lng, sos.note, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()
    return {"status": "saved"}

@app.get("/sos")
def list_sos():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM sos_events ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ---------- Fast2SMS SMS Function ----------
def send_fast2sms(phone_number: str, message: str):
    api_key = os.environ.get("FAST2SMS_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="Fast2SMS API Key not set")
    
    url = "https://www.fast2sms.com/dev/bulkV2"
    payload = {
        "route": "q",
        "message": message,
        "language": "english",
        "flash": 0,
        "numbers": phone_number,
    }
    headers = {
        "authorization": api_key,
    }
    
    try:
        response = requests.post(url, data=payload, headers=headers)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"SMS failed: {str(error)}")

@app.post("/sos/sms")
def sos_sms(data: CallIn):
    digits = "".join(ch for ch in data.to if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Invalid phone number")
    
    location_link = ""
    if data.lat is not None and data.lng is not None:
        location_link = f"https://maps.google.com/?q={data.lat},{data.lng}"
    
    message = f"EMERGENCY from SAFEHER! Your contact needs help. Live Location: {location_link if location_link else 'Not available'}"
    
    result = send_fast2sms(digits, message)
    return {"status": "sms_sent", "response": result}

# ---------- Community Incident Reporting ----------
@app.post("/report")
def submit_report(data: ReportIn):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO reports (lat, lng, description, created_at) VALUES (?, ?, ?, ?)",
        (data.lat, data.lng, data.description, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()
    return {"status": "reported"}

@app.get("/reports")
def list_reports():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 100").fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ---------- Live location sharing ----------
SHARES = {}

@app.post("/share/start")
def start_share(loc: Location):
    share_id = secrets.token_urlsafe(6)
    SHARES[share_id] = {"lat": loc.lat, "lng": loc.lng, "updated": datetime.now().isoformat(timespec="seconds"), "active": True}
    return {"id": share_id}

@app.post("/share/{share_id}/update")
def update_share(share_id: str, loc: Location):
    if share_id not in SHARES:
        raise HTTPException(status_code=404, detail="Share not found")
    SHARES[share_id]["lat"] = loc.lat
    SHARES[share_id]["lng"] = loc.lng
    SHARES[share_id]["updated"] = datetime.now().isoformat(timespec="seconds")
    return {"status": "updated"}

@app.post("/share/{share_id}/stop")
def stop_share(share_id: str):
    if share_id in SHARES:
        SHARES[share_id]["active"] = False
    return {"status": "stopped"}

@app.get("/share/{share_id}")
def get_share(share_id: str):
    if share_id not in SHARES:
        raise HTTPException(status_code=404, detail="Share not found")
    return SHARES[share_id]

FRONTEND_FOLDER = os.path.join(BASE_FOLDER, "..", "frontend")
app.mount("/app", StaticFiles(directory=FRONTEND_FOLDER, html=True), name="frontend")