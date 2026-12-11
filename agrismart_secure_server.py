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
APP_TITLE = "किसान साथी — AgriSmart Pro"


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


def answer_question(query: str) -> str:
  q = (query or "").strip()
  ql = q.lower()
  owner_keys = [
      "ओनर",
      "मालक",
      "निर्माता",
      "बनवलं",
      "बनवणारा",
      "नाव काय",
      "कोण आहे",
      "owner",
      "creator",
      "maker",
      "developer",
      "who made",
      "who built",
  ]
  if any(k in q or k in ql for k in owner_keys):
    return (
        f"या '{APP_TITLE}' ॲपचे निर्माते आणि ओनर तेजस पवार आहेत. "
        f"शेतकऱ्यांच्या सोयीसाठी द्राक्ष, फ्लॉवर व इतर पिकांसाठी हे ॲप तेजस पवार यांनी तयार केले आहे."
    )
  if (
      "एकर" in q
      or "औषध" in q
      or "पावडर" in q
      or "फवारणी" in q
      or "acre" in ql
  ):
    return (
        "१ एकर क्षेत्रासाठी फवारणी व पावडर/खत नियोजन: "
        "साधारण १५० ते २०० लिटर स्वच्छ पाणी प्रति एकर वापरा; लेबलनुसार प्रमाण मोजून प्रथम वेगळ्या भांड्यात स्लरी तयार करा."
    )
  return (
      f"तुमच्या '{q}' या प्रश्नाची नोंद घेतली आहे. "
      f"({APP_TITLE} — निर्मिती व ओनर: तेजस पवार)"
  )


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="mr">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>किसान साथी — तेजस पवार</title>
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
        .ambient-layer {
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 0;
            overflow: hidden;
        }
        .pulse-orb {
            position: absolute;
            border-radius: 50%;
            opacity: 0.16;
            animation: driftPulse 11s ease-in-out infinite;
        }
        .orb-one {
            width: 190px;
            height: 190px;
            background: #22c55e;
            top: 8%;
            left: -40px;
        }
        .orb-two {
            width: 220px;
            height: 220px;
            background: #a855f7;
            bottom: 14%;
            right: -60px;
            animation-delay: -4s;
        }
        @keyframes driftPulse {
            0%, 100% { transform: translateY(0px) scale(1); }
            50% { transform: translateY(-20px) scale(1.06); }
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
        .wrap {
            position: relative;
            z-index: 1;
            max-width: 1060px;
            margin: 20px auto;
            padding: 0 18px 30px;
        }
        .card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 16px;
            box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
        }
        .welcome-title { font-size: 22px; font-weight: 700; margin-bottom: 4px; }
        .respect-line { color: #86efac; font-size: 14px; font-weight: 600; margin-bottom: 14px; }
        .search-box {
            display: flex;
            gap: 8px;
            margin-bottom: 10px;
            flex-wrap: wrap;
        }
        input, select, textarea {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 12px;
            color: var(--text-main);
            font-size: 14px;
            width: 100%;
        }
        .search-box input { flex: 1; min-width: 220px; }
        .btn {
            border: none;
            border-radius: 10px;
            padding: 10px 16px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
            transition: transform 0.15s ease, filter 0.15s ease;
        }
        .btn:hover { transform: translateY(-1px); filter: brightness(1.06); }
        .btn-green { background: var(--accent); color: #fff; }
        .btn-blue { background: #2563eb; color: #fff; }
        .btn-amber { background: #d97706; color: #fff; }
        .answer-box {
            background: var(--bg-soft);
            border-left: 4px solid #22c55e;
            border-radius: 10px;
            padding: 12px 14px;
            font-size: 14px;
            white-space: pre-line;
        }
        .grid-2 {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 10px;
            margin-bottom: 12px;
        }
        #map {
            width: 100%;
            height: 300px;
            border-radius: 12px;
            border: 1px solid var(--border);
            margin-bottom: 12px;
        }
        .records-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
            margin-top: 12px;
        }
        .record-item {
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
<div class="ambient-layer">
    <div class="pulse-orb orb-one"></div>
    <div class="pulse-orb orb-two"></div>
</div>

<header class="header">
    <div class="header-inner">
        <div class="brand">
            <div class="logo">🌾</div>
            <div>
                <div class="brand-title">किसान साथी</div>
                <div class="brand-sub">ओनर व निर्माते: <strong>तेजस पवार</strong> • सर्व्हर स्टोरेज सक्रिय</div>
            </div>
        </div>
    </div>
</header>

<main class="wrap">
    <section class="card">
        <div class="welcome-title">नमस्कार शेतकरी</div>
        <div class="respect-line">अन्नदात्याच्या कष्टाला मनापासून सलाम. • ओनर: तेजस पवार</div>
        <div class="search-box">
            <input id="askInput" type="text" placeholder="उदा. 'या ॲपचा ओनर कोण?' किंवा '१ एकर औषध प्रमाण'" onkeydown="if(event.key==='Enter') runAsk()" />
            <button class="btn btn-blue" onclick="runAsk()">विचारा</button>
            <button class="btn btn-amber" onclick="startVoice()">🎤 माइक</button>
        </div>
        <div id="askOutput" class="answer-box">सर्च/असिस्टंट बार तयार आहे. ओनरबद्दल विचारून पहा: "या ॲपचा ओनर कोण?"</div>
    </section>

    <section class="card">
        <h2 style="font-size:17px; color:#86efac; margin-bottom:10px;">शेतकरी / जमीन नोंद सेव्ह करा (Persistent Storage)</h2>
        <div class="grid-2">
            <input id="ownerName" type="text" placeholder="शेतकऱ्याचे नाव" />
            <input id="villageName" type="text" placeholder="गाव" />
            <input id="gatNumber" type="text" placeholder="गट नंबर / सर्वे नंबर" />
            <input id="areaAcres" type="number" step="0.01" value="1.0" placeholder="एकर" />
        </div>
        <input id="cropNote" type="text" placeholder="पीक / काम / फवारणी नोंद" style="margin-bottom:12px;" />
        <button class="btn btn-green" onclick="saveSurvey()">डेटा सेव्ह करा</button>
        <div id="saveStatus" style="margin-top:8px; font-size:13px; color:#86efac;"></div>
        <div id="recordsList" class="records-list"></div>
    </section>

    <section class="card">
        <h2 style="font-size:17px; color:#86efac; margin-bottom:10px;">नकाशा दृश्य (Map)</h2>
        <div id="map"></div>
    </section>
</main>

<div class="bottom-taskbar">
    <div class="taskbar-inner">
        <button class="btn btn-green" onclick="window.scrollTo({top:0, behavior:'smooth'})">🏠 मुख्य पान</button>
        <button class="btn btn-blue" onclick="document.getElementById('ownerName').value='द्राक्ष बाग'; document.getElementById('cropNote').value='द्राक्ष पीक व्यवस्थापन';">🍇 द्राक्ष</button>
        <button class="btn btn-amber" onclick="document.getElementById('ownerName').value='फ्लॉवर प्लॉट'; document.getElementById('cropNote').value='फ्लॉवर पीक व्यवस्थापन';">🥦 फ्लॉवर</button>
    </div>
</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const LOCAL_SURVEY_KEY = "kisan_sathi_surveys_v1";

function loadLocalSurveys() {
    try {
        return JSON.parse(localStorage.getItem(LOCAL_SURVEY_KEY) || "[]");
    } catch (e) {
        return [];
    }
}

function saveLocalSurveys(items) {
    try {
        localStorage.setItem(LOCAL_SURVEY_KEY, JSON.stringify(items));
    } catch (e) {}
}

function renderSurveys(items) {
    const box = document.getElementById("recordsList");
    if (!items || !items.length) {
        box.innerHTML = "<div class='record-item'>अद्याप कोणतीही नोंद सेव्ह केलेली नाही.</div>";
        return;
    }
    box.innerHTML = items.map(r => `
        <div class="record-item">
            <div>
                <strong>${escapeHtml(r.owner_name || "-")}</strong> • गाव: ${escapeHtml(r.village_name || "-")} • गट: ${escapeHtml(r.gat_number || "-")}
                <div style="color:#9fb0c7;">नोंद: ${escapeHtml(r.crop_note || "-")}</div>
            </div>
            <div style="color:#86efac; font-weight:700;">${escapeHtml(String(r.area_acres ?? 1))} एकर</div>
        </div>
    `).join("");
}

function escapeHtml(s) {
    return String(s)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

async function fetchSurveys() {
    const local = loadLocalSurveys();
    if (local.length) renderSurveys(local);
    try {
        const res = await fetch("/api/surveys");
        if (res.ok) {
            const data = await res.json();
            saveLocalSurveys(data.surveys || []);
            renderSurveys(data.surveys || []);
        }
    } catch (e) {}
}

async function saveSurvey() {
    const payload = {
        owner_name: document.getElementById("ownerName").value.trim(),
        village_name: document.getElementById("villageName").value.trim(),
        gat_number: document.getElementById("gatNumber").value.trim(),
        area_acres: parseFloat(document.getElementById("areaAcres").value || "1"),
        crop_note: document.getElementById("cropNote").value.trim(),
        place_name: document.getElementById("villageName").value.trim() || "महाराष्ट्र"
    };
    if (!payload.owner_name) {
        document.getElementById("saveStatus").textContent = "कृपया शेतकऱ्याचे नाव टाका.";
        return;
    }
    const local = loadLocalSurveys();
    local.unshift(payload);
    saveLocalSurveys(local);
    renderSurveys(local);

    try {
        const res = await fetch("/api/surveys", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            const data = await res.json();
            saveLocalSurveys(data.surveys || local);
            renderSurveys(data.surveys || local);
            document.getElementById("saveStatus").textContent = "डेटा सर्व्हर व ब्राउझरमध्ये सेव्ह झाला ✓";
        }
    } catch (e) {
        document.getElementById("saveStatus").textContent = "ब्राउझरमध्ये सेव्ह झाले.";
    }
}

async function runAsk() {
    const q = document.getElementById("askInput").value.trim();
    if (!q) return;
    document.getElementById("askOutput").textContent = "उत्तर शोधत आहे...";
    try {
        const res = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query: q })
        });
        const data = await res.json();
        document.getElementById("askOutput").textContent = data.answer || "";
    } catch (e) {
        document.getElementById("askOutput").textContent = "सर्व्हरशी संपर्क होऊ शकला नाही.";
    }
}

function startVoice() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        alert("या ब्राउझरमध्ये माइक (SpeechRecognition) उपलब्ध नाही.");
        return;
    }
    const rec = new SR();
    rec.lang = "mr-IN";
    rec.onresult = (e) => {
        document.getElementById("askInput").value = e.results[0][0].transcript;
        runAsk();
    };
    rec.start();
}

function initMap() {
    if (typeof L === "undefined") return;
    const map = L.map("map").setView([19.9975, 73.7898], 9);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap"
    }).addTo(map);
}

fetchSurveys();
initMap();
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
      cur.execute(
          """
                INSERT INTO land_surveys (
                    village_name, gat_number, owner_name, crop_note,
                    place_name, area_sq_m, perimeter_m, area_acres, area_gunthas, points_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
          (
              village_name,
              gat_number,
              owner_name,
              crop_note,
              place_name,
              area_sq_m,
              0.0,
              area_acres,
              area_gunthas,
              "[]",
          ),
      )
      conn.commit()

  rows = [
      dict(r) for r in cur.execute("SELECT * FROM land_surveys ORDER BY id DESC")
  ]
  conn.close()
  return jsonify({"owner": OWNER_NAME, "surveys": rows})


@app.route("/api/ask", methods=["POST"])
def api_ask():
  init_db()
  body = request.get_json(silent=True) or {}
  q = (body.get("query") or "").strip()
  ans = answer_question(q)
  conn = sqlite3.connect(DB_PATH)
  cur = conn.cursor()
  cur.execute(
      "INSERT INTO assistant_logs (question, answer) VALUES (?, ?)", (q, ans)
  )
  conn.commit()
  conn.close()
  return jsonify({"owner": OWNER_NAME, "answer": ans})


if __name__ == "__main__":
  init_db()
  port = int(os.environ.get("PORT", 5000))
  app.run(host="0.0.0.0", port=port, debug=False)
