import json
import os
import sqlite3
from flask import Flask, jsonify, request, render_template_string

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "kisan-sathi-2027-secret-key"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "storage_data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "agrismart_front.db")
OWNER_NAME = "तेजस पवार"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS land_surveys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            district_name TEXT NOT NULL DEFAULT '',
            taluka_name TEXT NOT NULL DEFAULT '',
            village_name TEXT NOT NULL DEFAULT '',
            gat_number TEXT NOT NULL DEFAULT '',
            owner_name TEXT NOT NULL DEFAULT '',
            tenure_type TEXT NOT NULL DEFAULT '',
            satbara_area_text TEXT NOT NULL DEFAULT '',
            crop_note TEXT NOT NULL DEFAULT '',
            place_name TEXT NOT NULL DEFAULT '',
            area_sq_m REAL NOT NULL DEFAULT 0,
            perimeter_m REAL NOT NULL DEFAULT 0,
            area_acres REAL NOT NULL DEFAULT 0,
            area_gunthas REAL NOT NULL DEFAULT 0,
            points_json TEXT NOT NULL DEFAULT '[]',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("PRAGMA table_info(land_surveys)")
    cols = [r[1] for r in cursor.fetchall()]
    add_cols = {
        "district_name": "TEXT NOT NULL DEFAULT ''",
        "taluka_name": "TEXT NOT NULL DEFAULT ''",
        "village_name": "TEXT NOT NULL DEFAULT ''",
        "owner_name": "TEXT NOT NULL DEFAULT ''",
        "tenure_type": "TEXT NOT NULL DEFAULT ''",
        "satbara_area_text": "TEXT NOT NULL DEFAULT ''",
        "crop_note": "TEXT NOT NULL DEFAULT ''",
    }
    for col_name, col_def in add_cols.items():
        if col_name not in cols:
            cursor.execute(f"ALTER TABLE land_surveys ADD COLUMN {col_name} {col_def}")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_crops (
            crop_id TEXT PRIMARY KEY,
            variety TEXT NOT NULL DEFAULT '',
            start_date TEXT NOT NULL DEFAULT '',
            stage_index INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assistant_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


init_db()


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def smart_assistant_reply(query: str, crop_name: str = "", acres: float = 1.0) -> str:
    q = (query or "").strip()
    ql = q.lower()
    owner_keys = [
        "ओनर", "मालक", "निर्माता", "बनवलं", "बनवणारा", "नाव काय", "कोण आहे",
        "owner", "creator", "maker", "developer", "who made", "who built"
    ]
    if any(k in q or k in ql for k in owner_keys):
        return (
            "या 'किसान साथी' ॲपचे निर्माते आणि ओनर तेजस पवार आहेत. "
            "शेतकऱ्यांच्या सोयीसाठी द्राक्ष, फ्लॉवर व इतर पिकांसाठी हे ॲप तेजस पवार यांनी तयार केले आहे."
        )
    if "एकर" in q or "औषध" in q or "पावडर" in q or "फवारणी" in q or "acre" in ql:
        water_l = round(175 * max(acres, 0.1))
        return (
            f"{acres} एकर ({crop_name or 'पीक'}) साठी फवारणी व पावडर/खत नियोजन: "
            f"साधारण {water_l} लिटर स्वच्छ पाणी वापरा; लेबलनुसार पावडर/औषध मोजून प्रथम वेगळ्या भांड्यात स्लरी तयार करा."
        )
    return f"तुमच्या '{q}' या प्रश्नाची नोंद घेतली आहे. (किसान साथी — ओनर: तेजस पवार)"


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="mr">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>किसान साथी</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-main: #0c131d;
            --bg-card: #152030;
            --bg-soft: #1d2b40;
            --text-main: #f8fafc;
            --text-muted: #9fb0c7;
            --accent: #16a34a;
            --accent-hover: #15803d;
            --danger: #dc2626;
            --border: rgba(159, 176, 199, 0.16);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: 'Noto Sans Devanagari', sans-serif;
        }

        body {
            background: linear-gradient(180deg, #0b111a 0%, var(--bg-main) 100%);
            color: var(--text-main);
            min-height: 100vh;
            line-height: 1.65;
            padding-bottom: 88px;
            overflow-x: hidden;
        }

        .startup-effects {
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 0;
            overflow: hidden;
        }

        .grape-orb {
            position: absolute;
            border-radius: 50%;
            opacity: 0.15;
            animation: floatEffect 9s ease-in-out infinite;
        }

        .grape-orb.purple {
            width: 150px;
            height: 150px;
            background: #9333ea;
            top: 10%;
            left: 5%;
        }

        .grape-orb.green {
            width: 190px;
            height: 190px;
            background: #22c55e;
            bottom: 14%;
            right: 6%;
            animation-delay: -3.5s;
        }

        @keyframes floatEffect {
            0%, 100% { transform: translateY(0px) scale(1); }
            50% { transform: translateY(-16px) scale(1.05); }
        }

        @keyframes cardEnter {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }

        .card, .screen.active .card {
            animation: cardEnter 0.45s ease both;
        }

        .header {
            background: rgba(21, 32, 48, 0.96);
            border-bottom: 1px solid var(--border);
            padding: 14px 20px;
            position: sticky;
            top: 0;
            z-index: 1000;
        }

        .header-inner {
            max-width: 1060px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
        }

        .brand {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .logo {
            width: 42px;
            height: 42px;
            border-radius: 12px;
            background: rgba(22, 163, 74, 0.18);
            border: 1px solid rgba(22, 163, 74, 0.45);
            display: grid;
            place-items: center;
            font-size: 20px;
        }

        .brand-title { font-size: 19px; font-weight: 700; }
        .brand-sub { font-size: 12px; color: var(--text-muted); }

        .header-actions {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .pill-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 999px;
            padding: 6px 14px;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
        }

        .pill-btn.active {
            background: rgba(22, 163, 74, 0.22);
            border-color: rgba(22, 163, 74, 0.75);
            color: #86efac;
        }

        .tag {
            font-size: 12px;
            font-weight: 600;
            color: #fde68a;
            background: rgba(234, 179, 8, 0.12);
            border: 1px solid rgba(234, 179, 8, 0.35);
            padding: 6px 12px;
            border-radius: 999px;
        }

        .wrap {
            position: relative;
            z-index: 1;
            max-width: 1060px;
            margin: 24px auto;
            padding: 0 18px 30px;
            transition: max-width 0.25s ease;
        }

        body.phone-preview .wrap {
            max-width: 420px;
        }

        .card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
        }

        .welcome-title { font-size: 23px; font-weight: 700; margin-bottom: 4px; }
        .respect-line { color: #86efac; font-size: 14px; font-weight: 600; margin-bottom: 14px; }

        .gemini-bar {
            background: var(--bg-soft);
            border: 1px solid rgba(74, 222, 128, 0.35);
            border-radius: 14px;
            padding: 12px;
            margin-bottom: 16px;
        }

        .gemini-row {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }

        .gemini-row input { flex: 1; min-width: 200px; }

        .gemini-reply {
            margin-top: 10px;
            background: var(--bg-main);
            border-left: 4px solid #22c55e;
            border-radius: 10px;
            padding: 10px 12px;
            font-size: 13px;
            white-space: pre-line;
        }

        .quick-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 14px;
        }

        .quick-btn {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 16px;
            color: var(--text-main);
            text-align: left;
            cursor: pointer;
            transition: border-color 0.2s ease, transform 0.2s ease, background 0.2s ease;
        }

        .quick-btn:hover {
            border-color: rgba(22, 163, 74, 0.85);
            background: rgba(22, 163, 74, 0.14);
            transform: translateY(-2px);
        }

        .quick-icon { font-size: 24px; display: block; margin-bottom: 8px; }
        .quick-name { font-size: 16px; font-weight: 700; display: block; margin-bottom: 4px; }
        .quick-desc { font-size: 13px; color: var(--text-muted); display: block; }

        .screen { display: none; }
        .screen.active { display: block; }

        .top-bar-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 14px;
            flex-wrap: wrap;
        }

        .screen-title { font-size: 20px; font-weight: 700; color: #86efac; }

        .back-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 8px 14px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
        }

        .crop-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(145px, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }

        .crop-card {
            background: var(--bg-soft);
            border: 2px solid var(--border);
            border-radius: 14px;
            padding: 12px 8px;
            text-align: center;
            cursor: pointer;
            transition: transform 0.15s ease, border-color 0.15s ease;
        }

        .crop-card:hover { transform: translateY(-2px); border-color: #22c55e; }
        .crop-card.selected { border-color: #22c55e; background: rgba(22, 163, 74, 0.22); }
        .crop-photo-circle {
            width: 54px; height: 54px; margin: 0 auto 6px; border-radius: 50%;
            background: var(--bg-main); display: grid; place-items: center; font-size: 30px;
        }
        .crop-name { font-size: 15px; font-weight: 700; }

        .powder-box {
            background: var(--bg-soft);
            border: 1px solid rgba(56, 189, 248, 0.45);
            border-radius: 14px;
            padding: 14px;
            margin-top: 12px;
        }

        .powder-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 10px;
            margin-top: 10px;
        }

        .powder-card {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 12px;
        }

        .powder-title { font-size: 15px; font-weight: 700; color: #fde68a; }
        .powder-company { font-size: 12px; color: #7dd3fc; margin-bottom: 4px; }
        .powder-dose { font-size: 13px; color: #86efac; }

        .grid-2 {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 10px;
            margin-bottom: 12px;
        }

        input, select {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 12px;
            color: var(--text-main);
            font-size: 14px;
            width: 100%;
        }

        .btn {
            border: none;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
        }

        .btn-green { background: var(--accent); color: #fff; }
        .btn-blue { background: #2563eb; color: #fff; }
        .btn-amber { background: #d97706; color: #fff; }

        #map {
            width: 100%;
            height: 280px;
            border-radius: 12px;
            border: 1px solid var(--border);
            margin-top: 10px;
        }

        .saved-list {
            margin-top: 14px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .saved-item {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 13px;
            display: flex;
            justify-content: space-between;
            gap: 10px;
            flex-wrap: wrap;
        }

        .bottom-taskbar {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: rgba(15, 23, 36, 0.98);
            border-top: 1px solid var(--border);
            padding: 8px 14px;
            z-index: 1500;
        }

        .taskbar-inner {
            max-width: 1060px;
            margin: 0 auto;
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }
    </style>
</head>
<body>
<div class="startup-effects">
    <div class="grape-orb purple"></div>
    <div class="grape-orb green"></div>
</div>

<header class="header">
    <div class="header-inner">
        <div class="brand">
            <div class="logo">🌾</div>
            <div>
                <div class="brand-title">किसान साथी</div>
                <div class="brand-sub">शेतकऱ्यांसाठी मुख्य डॅशबोर्ड • ओनर: तेजस पवार</div>
            </div>
        </div>
        <div class="header-actions">
            <button id="phonePreviewBtn" class="pill-btn" onclick="togglePhonePreview()">फोन व्ह्यू</button>
            <span class="tag">साइन इन: tejaspawar272008@gmail.com</span>
        </div>
    </div>
</header>

<main class="wrap">
    <section id="screen-home" class="screen active">
        <div class="card">
            <div class="welcome-title">नमस्कार शेतकरी</div>
            <div class="respect-line">अन्नदात्याच्या कष्टाला मनापासून सलाम.</div>

            <div class="gemini-bar">
                <div class="gemini-row">
                    <input id="assistantInput" type="text" placeholder="उदा. 'या ॲपचा ओनर कोण?' किंवा '१ एकर औषध प्रमाण'" onkeydown="if(event.key==='Enter') askAssistant()" />
                    <button class="btn btn-blue" onclick="askAssistant()">विचारा</button>
                    <button class="btn btn-amber" onclick="voiceAsk()">🎤 माइक</button>
                </div>
                <div id="assistantBox" class="gemini-reply">असिस्टंट सज्ज आहे. ओनरबद्दल विचारून पहा: "या ॲपचा ओनर कोण?"</div>
            </div>

            <div class="quick-grid">
                <button class="quick-btn" onclick="openScreen('land')">
                    <span class="quick-icon">📐</span>
                    <span class="quick-name">जमीन मोजणी</span>
                    <span class="quick-desc">जिल्हा, गाव, गट नोंद, नकाशा व सेव्ह</span>
                </button>
                <button class="quick-btn" onclick="openScreen('weather')">
                    <span class="quick-icon">🌦️</span>
                    <span class="quick-name">हवामान</span>
                    <span class="quick-desc">आजचे लोकेशन, ऋतू व फवारणी सल्ला</span>
                </button>
                <button class="quick-btn" onclick="openScreen('crops')">
                    <span class="quick-icon">🌱</span>
                    <span class="quick-name">पीक व्यवस्थापन व पावडर</span>
                    <span class="quick-desc">द्राक्ष, फ्लॉवर व १ एकर औषध/पावडर प्रमाण</span>
                </button>
                <button class="quick-btn" onclick="openScreen('records')">
                    <span class="quick-icon">📒</span>
                    <span class="quick-name">माझ्या नोंदी</span>
                    <span class="quick-desc">सेव्ह केलेला शेतकरी व जमीन डेटा</span>
                </button>
            </div>
        </div>
    </section>

    <section id="screen-land" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title">📐 जमीन मोजणी व नोंद</div>
                <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
            </div>
            <div class="grid-2">
                <input id="landOwner" type="text" placeholder="शेतकऱ्याचे नाव" />
                <input id="landVillage" type="text" placeholder="गाव" />
                <input id="landGat" type="text" placeholder="गट नंबर" />
                <input id="landAcres" type="number" step="0.01" value="1.0" placeholder="एकर" />
            </div>
            <input id="landNote" type="text" placeholder="पीक / मोजणी नोंद" style="margin-bottom:10px;" />
            <button class="btn btn-green" onclick="saveSurveyData()">जमीन नोंद सेव्ह करा</button>
            <div id="landStatus" style="margin-top:8px; font-size:13px; color:#86efac;"></div>
            <div id="map"></div>
            <div id="surveyList" class="saved-list"></div>
        </div>
    </section>

    <section id="screen-weather" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title">🌦️ हवामान व फवारणी मार्गदर्शन</div>
                <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
            </div>
            <p style="font-size:14px; color:#9fb0c7;">
                सकाळी ७ ते १० आणि संध्याकाळी ४ नंतर शांत वाऱ्यामध्ये फवारणी करा. दुपारच्या कडक उन्हात औषध/पावडर फवारणी टाळा.
            </p>
        </div>
    </section>

    <section id="screen-crops" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title">🌱 पीक व्यवस्थापन व १ एकर पावडर प्रमाण</div>
                <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
            </div>

            <div class="crop-grid" id="cropCards">
                <div class="crop-card selected" onclick="selectCrop('द्राक्ष', this)">
                    <div class="crop-photo-circle">🍇</div>
                    <div class="crop-name">द्राक्ष</div>
                </div>
                <div class="crop-card" onclick="selectCrop('फ्लॉवर', this)">
                    <div class="crop-photo-circle">🥦</div>
                    <div class="crop-name">फ्लॉवर</div>
                </div>
                <div class="crop-card" onclick="selectCrop('कांदा', this)">
                    <div class="crop-photo-circle">🧅</div>
                    <div class="crop-name">कांदा</div>
                </div>
                <div class="crop-card" onclick="selectCrop('टोमॅटो', this)">
                    <div class="crop-photo-circle">🍅</div>
                    <div class="crop-name">टोमॅटो</div>
                </div>
            </div>

            <div class="grid-2">
                <div>
                    <label style="font-size:12px; color:#9fb0c7;">क्षेत्र (एकर)</label>
                    <input id="calcAcres" type="number" step="0.25" value="1.0" oninput="renderPowderCalc()" />
                </div>
                <div>
                    <label style="font-size:12px; color:#9fb0c7;">छाटणी / लागवड तारीख</label>
                    <input id="cropStartDate" type="date" onchange="saveCropState()" />
                </div>
            </div>

            <div class="powder-box">
                <div style="font-size:15px; font-weight:700; color:#fde68a;" id="powderHeading">
                    द्राक्ष — १ एकर पावडर / औषध व पाणी प्रमाण
                </div>
                <div class="powder-grid" id="powderCards"></div>
            </div>
        </div>
    </section>

    <section id="screen-records" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title">📒 माझ्या नोंदी</div>
                <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
            </div>
            <div id="recordsMirror" class="saved-list"></div>
        </div>
    </section>
</main>

<div class="bottom-taskbar">
    <div class="taskbar-inner">
        <button class="btn btn-green" onclick="openScreen('home')">🏠 मुख्य पान</button>
        <button class="btn btn-blue" onclick="openScreen('crops'); selectCrop('द्राक्ष');">🍇 द्राक्ष</button>
        <button class="btn btn-amber" onclick="openScreen('crops'); selectCrop('फ्लॉवर');">🥦 फ्लॉवर</button>
    </div>
</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const STORAGE_KEY = "kisan_sathi_saved_surveys_v1";
let currentCrop = "द्राक्ष";
let mapInstance = null;

const POWDER_DATA = {
    "द्राक्ष": [
        { name: "बुरशीनाशक पावडर (WP/WG)", company: "Bayer / Syngenta / UPL (लेबलनुसार)", dosePerAcre: "२५० ते ३०० ग्रॅम / एकर", waterPerAcre: "१८० ते २०० लिटर पाणी" },
        { name: "विद्राव्य खत व सूक्ष्म अन्नद्रव्य", company: "Mahadhan / IFFCO / Aries", dosePerAcre: "१ ते १.५ किलो / एकर", waterPerAcre: "१८० ते २०० लिटर पाणी" }
    ],
    "फ्लॉवर": [
        { name: "अळी / रसशोषक नियंत्रण पावडर", company: "Syngenta / Corteva / FMC", dosePerAcre: "१५० ते २०० ग्रॅम / एकर", waterPerAcre: "१५० ते १८० लिटर पाणी" },
        { name: "बोरॉन व कॅल्शियम पोषण", company: "Aries / Yara / Mahadhan", dosePerAcre: "२०० ग्रॅम / एकर", waterPerAcre: "१५० लिटर पाणी" }
    ],
    "कांदा": [
        { name: "करपा / बुरशी नियंत्रण पावडर", company: "UPL / Dhanuka / Bayer", dosePerAcre: "२५० ग्रॅम / एकर", waterPerAcre: "१६० ते २०० लिटर पाणी" },
        { name: "पालाश व सूक्ष्म अन्नद्रव्य", company: "IFFCO / Mahadhan", dosePerAcre: "१ किलो / एकर", waterPerAcre: "१८० लिटर पाणी" }
    ],
    "टोमॅटो": [
        { name: "पांढरी माशी / रसशोषक पावडर", company: "Bayer / Syngenta / Godrej", dosePerAcre: "१५० ते २०० ग्रॅम / एकर", waterPerAcre: "१६० ते २०० लिटर पाणी" },
        { name: "कॅल्शियम नायट्रेट व सूक्ष्म घटक", company: "Yara / Mahadhan", dosePerAcre: "१ किलो / एकर", waterPerAcre: "१८० लिटर पाणी" }
    ]
};

function openScreen(name) {
    document.querySelectorAll(".screen").forEach(s => s.classList.remove("active"));
    const el = document.getElementById("screen-" + name);
    if (el) el.classList.add("active");
    if (name === "land") ensureMap();
    if (name === "crops") renderPowderCalc();
    if (name === "records") loadSurveys();
}

function togglePhonePreview() {
    document.body.classList.toggle("phone-preview");
    document.getElementById("phonePreviewBtn").classList.toggle("active");
}

function selectCrop(crop, cardEl = null) {
    currentCrop = crop;
    document.querySelectorAll(".crop-card").forEach(c => c.classList.remove("selected"));
    if (cardEl) {
        cardEl.classList.add("selected");
    } else {
        document.querySelectorAll(".crop-card").forEach(c => {
            if (c.textContent.includes(crop)) c.classList.add("selected");
        });
    }
    renderPowderCalc();
    saveCropState();
}

function renderPowderCalc() {
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    const water = Math.round(175 * acres);
    const heading = document.getElementById("powderHeading");
    const grid = document.getElementById("powderCards");
    if (!heading || !grid) return;
    heading.textContent = `${currentCrop} — ${acres} एकर पावडर / औषध व पाणी प्रमाण (अंदाजे ${water} लिटर पाणी)`;
    const list = POWDER_DATA[currentCrop] || POWDER_DATA["द्राक्ष"];
    grid.innerHTML = list.map(item => `
        <div class="powder-card">
            <div class="powder-title">${escapeHtml(item.name)}</div>
            <div class="powder-company">कंपनी: ${escapeHtml(item.company)}</div>
            <div class="powder-dose">प्रमाण: ${escapeHtml(item.dosePerAcre)} (${acres} एकरसाठी समायोजित)</div>
            <div style="font-size:12px; color:#9fb0c7; margin-top:4px;">पाणी: ${escapeHtml(item.waterPerAcre)} (एकूण अंदाजे ${water} लिटर)</div>
        </div>
    `).join("");
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function loadLocal() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]"); }
    catch (e) { return []; }
}

function saveLocal(arr) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(arr)); }
    catch (e) {}
}

function renderList(items) {
    const html = (!items || !items.length)
        ? "<div class='saved-item'>अद्याप कोणतीही नोंद सेव्ह केलेली नाही.</div>"
        : items.map(r => `
            <div class="saved-item">
                <div>
                    <strong>${escapeHtml(r.owner_name || "-")}</strong> • गाव: ${escapeHtml(r.village_name || "-")} • गट: ${escapeHtml(r.gat_number || "-")}
                    <div style="color:#9fb0c7;">नोंद: ${escapeHtml(r.crop_note || "-")}</div>
                </div>
                <div style="color:#86efac; font-weight:700;">${escapeHtml(String(r.area_acres ?? 1))} एकर</div>
            </div>
        `).join("");
    const sList = document.getElementById("surveyList");
    const rMirror = document.getElementById("recordsMirror");
    if (sList) sList.innerHTML = html;
    if (rMirror) rMirror.innerHTML = html;
}

async function loadSurveys() {
    const local = loadLocal();
    if (local.length) renderList(local);
    try {
        const res = await fetch("/api/surveys");
        if (res.ok) {
            const data = await res.json();
            saveLocal(data.surveys || []);
            renderList(data.surveys || []);
        }
    } catch (e) {}
}

async function saveSurveyData() {
    const payload = {
        owner_name: document.getElementById("landOwner").value.trim(),
        village_name: document.getElementById("landVillage").value.trim(),
        gat_number: document.getElementById("landGat").value.trim(),
        area_acres: parseFloat(document.getElementById("landAcres").value || "1"),
        crop_note: document.getElementById("landNote").value.trim(),
        place_name: document.getElementById("landVillage").value.trim() || "महाराष्ट्र"
    };
    if (!payload.owner_name) {
        document.getElementById("landStatus").textContent = "कृपया शेतकऱ्याचे नाव टाका.";
        return;
    }
    const local = loadLocal();
    local.unshift(payload);
    saveLocal(local);
    renderList(local);

    try {
        const res = await fetch("/api/surveys", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const data = await res.json();
            saveLocal(data.surveys || local);
            renderList(data.surveys || local);
            document.getElementById("landStatus").textContent = "डेटा कायमस्वरूपी सेव्ह झाला ✓";
        }
    } catch (e) {
        document.getElementById("landStatus").textContent = "ब्राउझरमध्ये सेव्ह झाले.";
    }
}

async function saveCropState() {
    const startDate = document.getElementById("cropStartDate")?.value || "";
    try {
        await fetch("/api/crops", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ crop_id: currentCrop, variety: currentCrop, start_date: startDate })
        });
    } catch (e) {}
}

async function askAssistant() {
    const q = document.getElementById("assistantInput").value.trim();
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    if (!q) return;
    document.getElementById("assistantBox").textContent = "उत्तर शोधत आहे...";
    try {
        const res = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query: q, crop_name: currentCrop, acres: acres })
        });
        const data = await res.json();
        document.getElementById("assistantBox").textContent = data.answer || "";
    } catch (e) {
        document.getElementById("assistantBox").textContent = "सर्व्हरशी संपर्क होऊ शकला नाही.";
    }
}

function voiceAsk() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        alert("या ब्राउझरमध्ये माइक उपलब्ध नाही.");
        return;
    }
    const rec = new SR();
    rec.lang = "mr-IN";
    rec.onresult = (e) => {
        document.getElementById("assistantInput").value = e.results[0][0].transcript;
        askAssistant();
    };
    rec.start();
}

function ensureMap() {
    if (mapInstance || typeof L === "undefined") return;
    mapInstance = L.map("map").setView([19.9975, 73.7898], 9);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap"
    }).addTo(mapInstance);
}

renderPowderCalc();
loadSurveys();
</script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/api/surveys", methods=["GET", "POST"])
def api_surveys():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        owner_name = (body.get("owner_name") or "").strip()
        village_name = (body.get("village_name") or "").strip()
        gat_number = (body.get("gat_number") or "").strip()
        crop_note = (body.get("crop_note") or "").strip()
        place_name = (body.get("place_name") or village_name).strip()
        area_acres = float(body.get("area_acres") or 1.0)
        area_sq_m = area_acres * 4046.8564224
        area_gunthas = area_acres * 40.0

        if owner_name:
            cur.execute("""
                INSERT INTO land_surveys (
                    village_name, gat_number, owner_name, crop_note,
                    place_name, area_sq_m, perimeter_m, area_acres, area_gunthas, points_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                village_name, gat_number, owner_name, crop_note,
                place_name, area_sq_m, 0.0, area_acres, area_gunthas, "[]"
            ))
            conn.commit()

    rows = [dict(r) for r in cur.execute("SELECT * FROM land_surveys ORDER BY id DESC").fetchall()]
    conn.close()
    return jsonify({"owner": OWNER_NAME, "surveys": rows})


@app.route("/api/crops", methods=["POST"])
def api_crops():
    init_db()
    body = request.get_json(silent=True) or {}
    crop_id = (body.get("crop_id") or "द्राक्ष").strip()
    variety = (body.get("variety") or crop_id).strip()
    start_date = (body.get("start_date") or "").strip()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO saved_crops (crop_id, variety, start_date)
        VALUES (?, ?, ?)
        ON CONFLICT(crop_id) DO UPDATE SET
            variety=excluded.variety,
            start_date=excluded.start_date,
            updated_at=CURRENT_TIMESTAMP
    """, (crop_id, variety, start_date))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/ask", methods=["POST"])
def api_ask():
    init_db()
    body = request.get_json(silent=True) or {}
    q = (body.get("query") or "").strip()
    crop_name = (body.get("crop_name") or "").strip()
    acres = float(body.get("acres") or 1.0)
    ans = smart_assistant_reply(q, crop_name, acres)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT INTO assistant_logs (question, answer) VALUES (?, ?)", (q, ans))
    conn.commit()
    conn.close()
    return jsonify({"owner": OWNER_NAME, "answer": ans})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
```[cite: 14]

आता हा संपूर्ण कोड वरती दिला आहे — तू लॅपटॉपवरून सहज कॉपी करून `app.py` मध्ये टाकून Commit आणि Deploy करू शकतोस. हा कोड टाकल्यावर तुझ्या पेजवर बदल दिसतोय का?
