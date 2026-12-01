import csv
import os
import secrets
import sqlite3
from datetime import date, datetime
from typing import Optional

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


# ---------- Database auto-build (server start aagumbodhu) ----------
def build_database_if_needed():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS areas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            lat REAL,
            lng REAL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS crimes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            area_id INTEGER,
            crime_type TEXT,
            crime_date TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sos_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lat REAL,
            lng REAL,
            note TEXT,
            created_at TEXT
        )
        """
    )

    area_count = cur.execute("SELECT COUNT(*) FROM areas").fetchone()[0]
    if area_count == 0:
        cur.executemany("INSERT INTO areas (name, lat, lng) VALUES (?, ?, ?)", AREA_LIST)

        if os.path.exists(CSV_PATH):
            with open(CSV_PATH, newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    area = cur.execute(
                        "SELECT id FROM areas WHERE name = ?", (row["area"].strip(),)
                    ).fetchone()
                    if area is None:
                        continue
                    cur.execute(
                        "INSERT INTO crimes (area_id, crime_type, crime_date) VALUES (?, ?, ?)",
                        (area[0], row["crime_type"].strip(), row["crime_date"].strip()),
                    )

    conn.commit()
    conn.close()


build_database_if_needed()


# ---------- Request data shapes ----------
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


# ---------- Safety score ----------
def recency_factor(crime_date_text):
    crime_date = datetime.strptime(crime_date_text, "%Y-%m-%d").date()
    days_old = (date.today() - crime_date).days
    if days_old <= 30:
        return 1.0
    if days_old <= 90:
        return 0.7
    if days_old <= 180:
        return 0.5
    return 0.3


def calculate_areas():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    areas = conn.execute("SELECT * FROM areas").fetchall()

    result = []
    for area in areas:
        crimes = conn.execute(
            "SELECT crime_type, crime_date FROM crimes WHERE area_id = ?",
            (area["id"],),
        ).fetchall()

        risk = 0
        for crime in crimes:
            weight = WEIGHTS.get(crime["crime_type"], 1)
            risk += weight * recency_factor(crime["crime_date"])

        result.append({
            "name": area["name"],
            "lat": area["lat"],
            "lng": area["lng"],
            "crimes": len(crimes),
            "risk": round(risk, 1),
        })
    conn.close()

    max_risk = max((r["risk"] for r in result), default=1) or 1
    for r in result:
        r["score"] = round(100 - (r["risk"] / max_risk) * 95)

    return result


# Link open pannina direct ah map ku poga
@app.get("/")
def home():
    return RedirectResponse(url="/app/")


@app.get("/areas")
def get_areas():
    return calculate_areas()


# ---------- SOS ----------
@app.post("/sos")
def create_sos(sos: SOSIn):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO sos_events (lat, lng, note, created_at) VALUES (?, ?, ?, ?)",
        (sos.lat, sos.lng, sos.note, datetime.now().isoformat(timespec="seconds")),
    )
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


# ---------- Automatic emergency call & SMS (Twilio) ----------
def get_twilio_settings():
    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    number = os.environ.get("TWILIO_NUMBER")
    if sid and token and number:
        return sid, token, number
    try:
        import twilio_config
        return twilio_config.ACCOUNT_SID, twilio_config.AUTH_TOKEN, twilio_config.TWILIO_NUMBER
    except Exception:
        return None


@app.post("/sos/call")
def sos_call(data: CallIn):
    settings = get_twilio_settings()
    if settings is None:
        raise HTTPException(status_code=500, detail="Twilio is not set up")

    digits = "".join(ch for ch in data.to if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Invalid phone number")
    
    to_number = "+" + digits

    # Location link create pannu (Google Maps)
    location_link = ""
    if data.lat is not None and data.lng is not None:
        location_link = f"https://maps.google.com/?q={data.lat},{data.lng}"
    
    # 1. SMS Message
    sms_message = f"EMERGENCY from SAFEHER! Your contact needs help. Live Location: {location_link if location_link else 'Not available'}"

    # 2. Voice Call Message
    call_message = (
        "Emergency alert from SAFEHER. Your contact needs help right now. "
        "Please check your SMS for the live location and call them immediately."
    )
    twiml = (
        "<Response>"
        "<Say voice='alice' language='en-IN'>" + call_message + "</Say>"
        "<Pause length='1'/>"
        "<Say voice='alice' language='en-IN'>" + call_message + "</Say>"
        "</Response>"
    )

    try:
        from twilio.rest import Client

        sid, token, number = settings
        client = Client(sid, token)

        # 1. SMS Anuppu
        sms = client.messages.create(
            body=sms_message,
            from_=number,
            to=to_number
        )
        
        # 2. Call Pannu
        call = client.calls.create(to=to_number, from_=number, twiml=twiml)
        
        return {
            "status": "calling_and_sms_sent", 
            "call_sid": call.sid, 
            "sms_sid": sms.sid
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))


# ---------- Live location sharing ----------
# Memory la irukkum (server restart aana clear aagum)
SHARES = {}


@app.post("/share/start")
def start_share(loc: Location):
    share_id = secrets.token_urlsafe(6)
    SHARES[share_id] = {
        "lat": loc.lat,
        "lng": loc.lng,
        "updated": datetime.now().isoformat(timespec="seconds"),
        "active": True,
    }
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


# ---------- Frontend ----------
FRONTEND_FOLDER = os.path.join(BASE_FOLDER, "..", "frontend")
app.mount("/app", StaticFiles(directory=FRONTEND_FOLDER, html=True), name="frontend")