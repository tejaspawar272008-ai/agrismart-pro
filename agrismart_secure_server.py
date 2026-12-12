import json
import os
import sqlite3
import urllib.request
import urllib.error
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
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()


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


def is_owner_query(query: str) -> bool:
  q = (query or "").strip()
  ql = q.lower()
  owner_keys = [
      "ओनर",
      "मालक",
      "निर्माता",
      "बनवलं",
      "बनवणारा",
      "कोणी बनवलं",
      "कोण आहे",
      "कोण तयार केलं",
      "डेव्हलपर",
      "owner",
      "creator",
      "maker",
      "developer",
      "who made",
      "who built",
      "who owns",
  ]
  return any(k in q or k in ql for k in owner_keys)


def call_gemini_api(
    query: str, crop_name: str = "", acres: float = 1.0, loc_name: str = ""
) -> str:
  if not GEMINI_API_KEY:
    return ""
  prompt = (
      "तू 'किसान साथी' या मराठी शेती ॲपचा बुद्धिमान सहाय्यक आहेस. "
      "तुझ्या निर्मात्याचे व ओनरचे नाव 'तेजस पवार' आहे. "
      "वापरकर्त्याने विचारलेल्या प्रश्नाचे अचूक, सविस्तर, प्रामाणिक आणि स्पष्ट उत्तर मराठीत दे. "
      "औषध/खताबाबत कोणताही खोटा दावा न करता लेबल व कृषी तज्ज्ञांच्या सल्ल्याचा उल्लेख कर. "
      f"सध्या निवडलेले पीक: {crop_name or 'द्राक्ष'}, क्षेत्र: {acres} एकर, लोकेशन: {loc_name or 'दिंडोरी, नाशिक'}. "
      f"प्रश्न: {query}"
  )
  url = (
      "https://generativelanguage.googleapis.com/v1beta/models/"
      f"gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
  )
  payload = {"contents": [{"parts": [{"text": prompt}]}]}
  req = urllib.request.Request(
      url,
      data=json.dumps(payload).encode("utf-8"),
      headers={"Content-Type": "application/json"},
      method="POST",
  )
  try:
    with urllib.request.urlopen(req, timeout=12) as resp:
      data = json.loads(resp.read().decode("utf-8"))
      cands = data.get("candidates") or []
      if cands:
        parts = (cands[0].get("content") or {}).get("parts") or []
        texts = [p.get("text", "") for p in parts if p.get("text")]
        return "\n".join(texts).strip()
  except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
    return ""
  return ""


def smart_assistant_reply(
    query: str, crop_name: str = "", acres: float = 1.0, loc_name: str = ""
) -> str:
  q = (query or "").strip()
  ql = q.lower()
  place = (loc_name or "दिंडोरी, नाशिक").strip()

  if is_owner_query(q):
    return (
        "या 'किसान साथी' ॲपचे निर्माते आणि ओनर तेजस पवार आहेत. "
        "शेतकऱ्यांच्या सोयीसाठी द्राक्ष, फ्लॉवर, कांदा, टोमॅटो आणि इतर सर्व प्रमुख पिकांसाठी जमीन मोजणी, "
        "लोकेशननुसार हवामान व फवारणी मार्गदर्शन आणि एकरनुसार नियोजन सुलभ व्हावे म्हणून तेजस पवार यांनी हे ॲप तयार केले आहे."
    )

  gemini_ans = call_gemini_api(q, crop_name=crop_name, acres=acres, loc_name=place)
  if gemini_ans:
    return gemini_ans

  if (
      "खासियत" in q
      or "फायदे" in q
      or "वैशिष्ट्य" in q
      or "काय करतं" in q
      or "feature" in ql
  ):
    return (
        "'किसान साथी' ॲपची खासियत अशी आहे की यामध्ये शेतकऱ्यांसाठी एकाच ठिकाणी उपयुक्त सुविधा दिल्या आहेत. "
        "एक म्हणजे जमीन मोजणी, नकाशा आणि गट, गाव व क्षेत्राची नोंद ठेवता येते. "
        "दोन म्हणजे द्राक्ष, फ्लॉवर, कांदा, टोमॅटो, गहू, ज्वारी, बाजरी, मका, सोयाबीन, कपाशी, हरभरा, ऊस आणि भुईमूग या पिकांसाठी टप्प्यानुसार मार्गदर्शक नियोजन व पाणी/खत माहिती मिळते. "
        "तीन म्हणजे लोकेशननुसार हवामान व फवारणी वेळेची माहिती मिळते, आणि वाचता न येणाऱ्या शेतकऱ्यांसाठी प्रत्येक महत्त्वाच्या माहितीसोबत स्पीकरवरून ऐकण्याची सोय आहे."
    )

  crops_known = [
      "द्राक्ष",
      "फ्लॉवर",
      "कांदा",
      "टोमॅटो",
      "गहू",
      "ज्वारी",
      "बाजरी",
      "मका",
      "सोयाबीन",
      "कपाशी",
      "हरभरा",
      "ऊस",
      "भुईमूग",
  ]
  for c in crops_known:
    if c in q:
      water_l = round(175 * max(acres, 0.1))
      return (
          f"{c} पिकासाठी {acres} एकर ({place}) मार्गदर्शक नियोजन: "
          f"फवारणीसाठी अंदाजे {water_l} लिटर स्वच्छ पाण्याचा वापर आणि योग्य नोझल ठेवा. "
          "कोणतीही पावडर, बुरशीनाशक, कीटकनाशक किंवा विद्राव्य खत वापरण्यापूर्वी उत्पादनाच्या लेबलवरील सूचना व कृषी तज्ज्ञांचा/कृषी सेवा केंद्राचा सल्ला घ्या. "
          "सकाळी किंवा संध्याकाळी शांत वाऱ्यात फवारणी करा आणि जमिनीतील ओलाव्यानुसार पाणी नियोजन ठेवा."
      )

  if (
      "हवामान" in q
      or "पाऊस" in q
      or "ऊन्ह" in q
      or "वारा" in q
      or "weather" in ql
  ):
    return (
        f"{place} व तुमच्या लोकेशननुसार हवामान व फवारणी सल्ला: "
        "फवारणीसाठी सकाळी ७ ते १० किंवा संध्याकाळी ४ नंतर शांत वाऱ्याची वेळ योग्य असते. "
        "दुपारच्या कडक उन्हात, जोरदार वाऱ्यात किंवा पावसाची शक्यता असताना फवारणी टाळावी."
    )

  if (
      "जमीन" in q
      or "मोजणी" in q
      or "गट" in q
      or "सातबारा" in q
      or "गुंठा" in q
      or "land" in ql
  ):
    gunthas = round(acres * 40.0, 2)
    return (
        f"जमीन मोजणी माहिती ({acres} एकर = अंदाजे {gunthas} गुंठे): "
        "जमीन मोजणी विभागात शेतकऱ्याचे नाव, गाव, गट नंबर आणि क्षेत्र नोंदवून नकाशावर तपासता येते. "
        "अधिकृत सातबारा/मोजणी कागदपत्रांशी ताडून नोंद सेव्ह करावी."
    )

  return (
      f"तुमच्या '{q}' या प्रश्नाचे उत्तर: पिकाचे नाव, एकर क्षेत्र आणि तुमचे गाव/लोकेशन सांगितल्यास "
      "अधिक योग्य मार्गदर्शक माहिती देता येईल. कोणताही औषध/खत डोस नेहमी लेबल व कृषी तज्ज्ञांच्या सल्ल्यानेच निश्चित करा."
  )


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

        .voice-status-bar {
            margin-top: 8px;
            font-size: 12px;
            color: #86efac;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            flex-wrap: wrap;
        }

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

        .speaker-mini {
            background: rgba(37, 99, 235, 0.2);
            color: #93c5fd;
            border: 1px solid rgba(59, 130, 246, 0.45);
            border-radius: 999px;
            padding: 5px 11px;
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
        }

        .crop-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(135px, 1fr));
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
            width: 52px; height: 52px; margin: 0 auto 6px; border-radius: 50%;
            background: var(--bg-main); display: grid; place-items: center; font-size: 28px;
        }
        .crop-name { font-size: 14px; font-weight: 700; }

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

        .weather-box {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            margin-top: 10px;
        }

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
                    <input id="assistantInput" type="text" placeholder="प्रश्न बोला किंवा लिहा (उदा. 'या ॲपची खासियत काय आहे?' किंवा 'सोयाबीन नियोजन')" onkeydown="if(event.key==='Enter') askAssistant()" />
                    <button class="btn btn-blue" onclick="askAssistant()">विचारा</button>
                    <button id="micBtn" class="btn btn-amber" onclick="voiceAsk()">🎤 माइक</button>
                </div>
                <div class="voice-status-bar">
                    <span id="voiceStatus">माइक ऐकायला सज्ज आहे. प्रश्न विचारल्यावर उत्तर मजकुरात आणि आवाजात मिळेल.</span>
                    <button class="speaker-mini" onclick="speakElementText('assistantBox')">🔊 उत्तर ऐका</button>
                </div>
                <div id="assistantBox" class="gemini-reply">नमस्कार! मी किसान साथी सहाय्यक आहे. तुम्हाला काय जाणून घ्यायचे आहे? प्रश्न बोला किंवा लिहा; मी सविस्तर उत्तर देईन.</div>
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
                    <span class="quick-desc">तुमच्या लोकेशननुसार हवामान व फवारणी सल्ला</span>
                </button>
                <button class="quick-btn" onclick="openScreen('crops')">
                    <span class="quick-icon">🌱</span>
                    <span class="quick-name">सर्व पिके व मार्गदर्शन</span>
                    <span class="quick-desc">द्राक्ष, फ्लॉवर, गहू, सोयाबीन, कापूस, ऊस व इतर</span>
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
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="speaker-mini" onclick="speakLandInfo()">🔊 ऐका</button>
                    <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
                </div>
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
                <div class="screen-title">🌦️ तुमच्या लोकेशननुसार हवामान व फवारणी</div>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="btn btn-blue" style="padding:6px 12px; font-size:12px;" onclick="detectLiveLocation()">📍 माझे लोकेशन</button>
                    <button class="speaker-mini" onclick="speakElementText('weatherDetails')">🔊 ऐका</button>
                    <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
                </div>
            </div>
            <div id="weatherDetails" class="weather-box">
                <div id="weatherLocationLine" style="font-size:15px; font-weight:700; color:#fde68a; margin-bottom:6px;">
                    लोकेशन: दिंडोरी, नाशिक (महाराष्ट्र)
                </div>
                <div id="weatherLiveLine" style="font-size:14px; color:#86efac; margin-bottom:8px;">
                    लाइव्ह हवामान लोड होत आहे...
                </div>
                <p id="weatherSprayAdvice" style="font-size:13px; color:#cbd5e1;">
                    सकाळी ७ ते १० आणि संध्याकाळी ४ नंतर शांत वाऱ्यात फवारणी करा. कडक उन्हात किंवा जोराच्या वाऱ्यात फवारणी टाळावी.
                </p>
            </div>
        </div>
    </section>

    <section id="screen-crops" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title">🌱 सर्व पिके, पावडर/औषध प्रकार व नियोजन</div>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="speaker-mini" onclick="speakCropGuide()">🔊 माहिती ऐका</button>
                    <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
                </div>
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
                <div class="crop-card" onclick="selectCrop('गहू', this)">
                    <div class="crop-photo-circle">🌾</div>
                    <div class="crop-name">गहू</div>
                </div>
                <div class="crop-card" onclick="selectCrop('ज्वारी', this)">
                    <div class="crop-photo-circle">🌾</div>
                    <div class="crop-name">ज्वारी</div>
                </div>
                <div class="crop-card" onclick="selectCrop('बाजरी', this)">
                    <div class="crop-photo-circle">🌿</div>
                    <div class="crop-name">बाजरी</div>
                </div>
                <div class="crop-card" onclick="selectCrop('मका', this)">
                    <div class="crop-photo-circle">🌽</div>
                    <div class="crop-name">मका</div>
                </div>
                <div class="crop-card" onclick="selectCrop('सोयाबीन', this)">
                    <div class="crop-photo-circle">🫘</div>
                    <div class="crop-name">सोयाबीन</div>
                </div>
                <div class="crop-card" onclick="selectCrop('कपाशी', this)">
                    <div class="crop-photo-circle">☁️</div>
                    <div class="crop-name">कपाशी</div>
                </div>
                <div class="crop-card" onclick="selectCrop('हरभरा', this)">
                    <div class="crop-photo-circle">🌱</div>
                    <div class="crop-name">हरभरा</div>
                </div>
                <div class="crop-card" onclick="selectCrop('ऊस', this)">
                    <div class="crop-photo-circle">🎋</div>
                    <div class="crop-name">ऊस</div>
                </div>
                <div class="crop-card" onclick="selectCrop('भुईमूग', this)">
                    <div class="crop-photo-circle">🥜</div>
                    <div class="crop-name">भुईमूग</div>
                </div>
            </div>

            <div class="grid-2">
                <div>
                    <label style="font-size:12px; color:#9fb0c7;">क्षेत्र (एकर)</label>
                    <input id="calcAcres" type="number" step="0.25" value="1.0" oninput="renderPowderCalc()" />
                </div>
                <div>
                    <label style="font-size:12px; color:#9fb0c7;">लागवड / पेरणी / छाटणी तारीख</label>
                    <input id="cropStartDate" type="date" onchange="saveCropState()" />
                </div>
            </div>

            <div class="powder-box">
                <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                    <div style="font-size:15px; font-weight:700; color:#fde68a;" id="powderHeading">
                        द्राक्ष — मार्गदर्शक नियोजन
                    </div>
                    <button class="speaker-mini" onclick="speakElementText('powderCards')">🔊 पावडर व नियोजन ऐका</button>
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
let currentLocationLabel = "दिंडोरी, नाशिक";
let currentLat = 20.2025;
let currentLon = 73.8350;
let mapInstance = null;
let isListening = false;

const CROP_GUIDES = {
    "द्राक्ष": {
        season: "ऑक्टोबर छाटणी / एप्रिल छाटणी",
        waterBase: 190,
        items: [
            { kind: "पावडर प्रकार: बुरशीनाशक पावडर (WP/WG)", note: "डाऊनी व भुरी व्यवस्थापनासाठी — प्रमाण व डोस लेबल व कृषी तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१८० ते २०० लिटर पाणी / एकर" },
            { kind: "पावडर प्रकार: विद्राव्य खत व सूक्ष्म अन्नद्रव्य", note: "काडी व घड विकासासाठी — प्रथम स्वतंत्र भांड्यात विरघळवून लेबलनुसार वापरा.", water: "१८० ते २०० लिटर पाणी / एकर" }
        ]
    },
    "फ्लॉवर": {
        season: "खरीप / रब्बी / उन्हाळी लागवड",
        waterBase: 165,
        items: [
            { kind: "पावडर प्रकार: कीटक नियंत्रण पावडर/द्रावण", note: "अळी व रसशोषक किडींसाठी — योग्य डोस लेबल व तज्ज्ञ सल्ल्यानुसार ठरवा.", water: "१५० ते १८० लिटर पाणी / एकर" },
            { kind: "पावडर प्रकार: सूक्ष्म अन्नद्रव्य (बोरॉन/कॅल्शियम)", note: "गड्डा पोषणासाठी — लेबल व माती/पिक स्थितीनुसार वापर करा.", water: "१५० लिटर पाणी / एकर" }
        ]
    },
    "कांदा": {
        season: "खरीप / रांगडा / रब्बी",
        waterBase: 175,
        items: [
            { kind: "पावडर प्रकार: बुरशी नियंत्रण पावडर", note: "करपा व पातीवरील डागांसाठी — डोस लेबल व कृषी सल्ल्यानुसार घ्या.", water: "१६० ते २०० लिटर पाणी / एकर" },
            { kind: "पावडर प्रकार: पोषण व अन्नद्रव्य नियोजन", note: "कांदा फुगवणीच्या टप्प्यात — लेबलनुसार व ओलावा पाहून नियोजन करा.", water: "१७० ते १९० लिटर पाणी / एकर" }
        ]
    },
    "टोमॅटो": {
        season: "खरीप / रब्बी / उन्हाळी",
        waterBase: 175,
        items: [
            { kind: "पावडर प्रकार: रसशोषक/किड नियंत्रण", note: "पांढरी माशी व किडींसाठी — प्रमाण लेबल व तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१६० ते २०० लिटर पाणी / एकर" },
            { kind: "पावडर प्रकार: कॅल्शियम व सूक्ष्म घटक", note: "फळधारणा व प्रत राखण्यासाठी — लेबलनुसार वापर करा.", water: "१७५ लिटर पाणी / एकर" }
        ]
    },
    "गहू": {
        season: "रब्बी हंगाम (नोव्हेंबर–डिसेंबर पेरणी)",
        waterBase: 160,
        items: [
            { kind: "पीक नियोजन: मुकुटमुळे व फुटवे अवस्था", note: "मुकुटमुळे फुटण्याच्या वेळी पाणी नियोजन महत्त्वाचे; खत व औषध मात्रा कृषी तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: ओंबी येणे व दाणे भरणे", note: "जमिनीतील ओलावा कायम ठेवून तज्ज्ञ सल्ल्यानुसार पोषण व्यवस्थापन करा.", water: "१६० लिटर पाणी / एकर" }
        ]
    },
    "ज्वारी": {
        season: "खरीप / रब्बी हंगाम",
        waterBase: 160,
        items: [
            { kind: "पीक नियोजन: उगवण ते वाढ अवस्था", note: "तण व किडींचे वेळेवर नियंत्रण; औषध व खत प्रमाण लेबल व तज्ज्ञ सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: कणूस व दाणे भरणे", note: "पुरेसा ओलावा ठेवून हंगामानुसार काळजी घ्या.", water: "१६० लिटर पाणी / एकर" }
        ]
    },
    "बाजरी": {
        season: "खरीप / उन्हाळी हंगाम",
        waterBase: 150,
        items: [
            { kind: "पीक नियोजन: पेरणी व विरळणी", note: "जास्त पाणी साचू देऊ नका; खत व फवारणी प्रमाण तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१४० ते १६० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: कणीस भरण्याची अवस्था", note: "योग्य वेळी ओलावा व किड नियंत्रणाकडे लक्ष द्या.", water: "१५० लिटर पाणी / एकर" }
        ]
    },
    "मका": {
        season: "खरीप / रब्बी / उन्हाळी",
        waterBase: 170,
        items: [
            { kind: "पीक नियोजन: पोंगा व कणूस अवस्था", note: "पोंग्यातील किडी व अन्नद्रव्यांसाठी लेबल व तज्ज्ञ सल्ल्यानुसार नियोजन करा.", water: "१६० ते १८० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: पाणी व खत व्यवस्थापन", note: "फुलोरा व दाणे भरताना पाण्याचा ताण येऊ देऊ नका.", water: "१७० लिटर पाणी / एकर" }
        ]
    },
    "सोयाबीन": {
        season: "खरीप हंगाम (जून–जुलै पेरणी)",
        waterBase: 165,
        items: [
            { kind: "पीक नियोजन: फांद्या व फुलोरा अवस्था", note: "अळी, तण व बुरशीसाठी लेबल व कृषी तज्ज्ञांच्या सल्ल्यानुसार प्रमाण ठरवा.", water: "१५० ते १८० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: शेंगा व दाणे भरणे", note: "जमिनीतील ओलावा व किड निरीक्षणावर लक्ष ठेवा.", water: "१६५ लिटर पाणी / एकर" }
        ]
    },
    "कपाशी": {
        season: "खरीप हंगाम",
        waterBase: 180,
        items: [
            { kind: "पीक नियोजन: पाते, फुले व बोंडे अवस्था", note: "रसशोषक किडी व बोंड अळीसाठी लेबल व तज्ज्ञांच्या सल्ल्यानुसारच वापर करा.", water: "१७० ते २०० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: खत व पाणी संतुलन", note: "वाढीच्या टप्प्यानुसार खत व पाणी नियोजन ठेवा.", water: "१८० लिटर पाणी / एकर" }
        ]
    },
    "हरभरा": {
        season: "रब्बी हंगाम (ऑक्टोबर–नोव्हेंबर)",
        waterBase: 155,
        items: [
            { kind: "पीक नियोजन: घाटे अळी व मर नियंत्रण", note: "पिकाची पाहणी करून आवश्यकतेनुसार व तज्ज्ञांच्या सल्ल्यानुसार उपाय करा.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: फुलोरा व घाटे भरणे", note: "अतिपाणी टाळून योग्य वेळी हलके पाणी द्या.", water: "१५५ लिटर पाणी / एकर" }
        ]
    },
    "ऊस": {
        season: "आडसाली / सुरू / खोडवा",
        waterBase: 200,
        items: [
            { kind: "पीक नियोजन: फुटवे व कांडी बांधणी", note: "ठिबक/पाटपाणी आणि खत मात्रा माती परीक्षण व तज्ज्ञ सल्ल्यानुसार घ्या.", water: "१८० ते २२० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: किड व रोग लक्ष", note: "पानांवर डाग किंवा किड दिसल्यास लेबल व तज्ज्ञ सल्ल्यानुसार नियंत्रण करा.", water: "२०० लिटर पाणी / एकर" }
        ]
    },
    "भुईमूग": {
        season: "खरीप / उन्हाळी हंगाम",
        waterBase: 160,
        items: [
            { kind: "पीक नियोजन: आऱ्या सुटणे व शेंगा भरणे", note: "भुसभुशीत माती व योग्य ओलावा राखा; खत/औषध तज्ज्ञ सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "पीक नियोजन: पर्णरोग लक्ष", note: "टिक्का/तांबेरा दिसल्यास लेबल व कृषी सल्ल्यानुसार उपाय करा.", water: "१६० लिटर पाणी / एकर" }
        ]
    }
};

function openScreen(name) {
    document.querySelectorAll(".screen").forEach(s => s.classList.remove("active"));
    const el = document.getElementById("screen-" + name);
    if (el) el.classList.add("active");
    if (name === "land") ensureMap();
    if (name === "weather") fetchWeatherForLocation(currentLat, currentLon, currentLocationLabel);
    if (name === "crops") renderPowderCalc();
    if (name === "records") loadSurveys();
}

function togglePhonePreview() {
    document.body.classList.toggle("phone-preview");
    document.getElementById("phonePreviewBtn").classList.toggle("active");
}

function speakMarathi(text) {
    const cleanText = (text || "").trim();
    if (!cleanText || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(cleanText);
    utter.lang = "mr-IN";
    utter.rate = 0.98;
    const voices = window.speechSynthesis.getVoices() || [];
    const mrVoice = voices.find(v => (v.lang || "").toLowerCase().startsWith("mr")) ||
                    voices.find(v => (v.lang || "").toLowerCase().startsWith("hi"));
    if (mrVoice) utter.voice = mrVoice;
    window.speechSynthesis.speak(utter);
}

function speakElementText(id) {
    const el = document.getElementById(id);
    if (!el) return;
    const txt = (el.innerText || el.textContent || "").trim();
    if (txt) speakMarathi(txt);
}

function speakCropGuide() {
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    const g = CROP_GUIDES[currentCrop] || CROP_GUIDES["द्राक्ष"];
    const summary = `${currentCrop} पिकासाठी ${acres} एकर नियोजन. हंगाम: ${g.season}. ` +
        g.items.map(i => `${i.kind}. ${i.note}`).join(" ");
    speakMarathi(summary);
}

function speakLandInfo() {
    const owner = document.getElementById("landOwner")?.value || "शेतकरी";
    const village = document.getElementById("landVillage")?.value || "गाव";
    const gat = document.getElementById("landGat")?.value || "गट नंबर";
    const acres = document.getElementById("landAcres")?.value || "१";
    speakMarathi(`जमीन मोजणी: नाव ${owner}, गाव ${village}, गट नंबर ${gat}, क्षेत्र ${acres} एकर.`);
}

async function fetchWeatherForLocation(lat, lon, label) {
    currentLat = lat;
    currentLon = lon;
    currentLocationLabel = label;
    document.getElementById("weatherLocationLine").textContent = `लोकेशन: ${label}`;
    document.getElementById("weatherLiveLine").textContent = "हवामान माहिती घेत आहे...";
    try {
        const url = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&timezone=auto`;
        const res = await fetch(url);
        if (!res.ok) throw new Error("weather err");
        const data = await res.json();
        const cur = data.current || {};
        const temp = cur.temperature_2m ?? "--";
        const hum = cur.relative_humidity_2m ?? "--";
        const wind = cur.wind_speed_10m ?? "--";
        const msg = `तापमान: ${temp}°C • आर्द्रता: ${hum}% • वारा: ${wind} किमी/तास`;
        document.getElementById("weatherLiveLine").textContent = msg;
        const advice = wind > 15
            ? "सध्या वारा जास्त आहे; फवारणीसाठी वारा कमी होण्याची वाट पहा."
            : "सध्या वारा साधारण आहे; सकाळी किंवा संध्याकाळी फवारणीसाठी लेबल व तज्ज्ञ सल्ल्यानुसार नियोजन करा.";
        document.getElementById("weatherSprayAdvice").textContent = advice;
    } catch (e) {
        document.getElementById("weatherLiveLine").textContent =
            "लाइव्ह हवामान डेटा सध्या उपलब्ध नाही; स्थानिक हवामान तपासूनच फवारणी करा.";
    }
}

function detectLiveLocation() {
    if (!navigator.geolocation) {
        fetchWeatherForLocation(20.2025, 73.8350, "दिंडोरी, नाशिक (डिफॉल्ट)");
        return;
    }
    document.getElementById("weatherLiveLine").textContent = "तुमचे लोकेशन शोधत आहे...";
    navigator.geolocation.getCurrentPosition(
        (pos) => {
            const lat = pos.coords.latitude.toFixed(4);
            const lon = pos.coords.longitude.toFixed(4);
            fetchWeatherForLocation(lat, lon, `तुमचे लोकेशन (${lat}, ${lon})`);
            if (mapInstance) mapInstance.setView([lat, lon], 12);
        },
        () => {
            fetchWeatherForLocation(20.2025, 73.8350, "दिंडोरी, नाशिक (लोकेशन परवानगी नसल्याने)");
        }
    );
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
    const g = CROP_GUIDES[currentCrop] || CROP_GUIDES["द्राक्ष"];
    const water = Math.round((g.waterBase || 175) * acres);
    const heading = document.getElementById("powderHeading");
    const grid = document.getElementById("powderCards");
    if (!heading || !grid) return;
    heading.textContent = `${currentCrop} (${g.season}) — ${acres} एकर मार्गदर्शक नियोजन (अंदाजे ${water} लिटर पाणी)`;
    grid.innerHTML = g.items.map(item => `
        <div class="powder-card">
            <div class="powder-title">${escapeHtml(item.kind)}</div>
            <div class="powder-company">${escapeHtml(item.note)}</div>
            <div class="powder-dose">पाणी: ${escapeHtml(item.water)} (अंदाजे एकूण ${water} लिटर)</div>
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
        place_name: document.getElementById("landVillage").value.trim() || currentLocationLabel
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
    document.getElementById("assistantBox").textContent = "अचूक उत्तर तयार करत आहे...";
    document.getElementById("voiceStatus").textContent = "उत्तर शोधत आहे...";
    try {
        const res = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                query: q,
                crop_name: currentCrop,
                acres: acres,
                loc_name: currentLocationLabel
            })
        });
        const data = await res.json();
        const ans = data.answer || "";
        document.getElementById("assistantBox").textContent = ans;
        document.getElementById("voiceStatus").textContent = "उत्तर तयार आहे — आवाज सुरू करत आहे...";
        speakMarathi(ans);
    } catch (e) {
        const fallback = "सर्व्हरशी संपर्क होऊ शकला नाही; कृपया पुन्हा प्रयत्न करा.";
        document.getElementById("assistantBox").textContent = fallback;
        document.getElementById("voiceStatus").textContent = fallback;
        speakMarathi(fallback);
    }
}

function voiceAsk() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        document.getElementById("voiceStatus").textContent = "या ब्राउझरमध्ये माइक उपलब्ध नाही; कृपया प्रश्न टाइप करा.";
        return;
    }
    if (isListening) return;
    if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
    }

    const rec = new SR();
    rec.lang = "mr-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
        isListening = true;
        document.getElementById("voiceStatus").textContent = "🎤 माइक चालू आहे — तुमचा प्रश्न बोला...";
    };

    rec.onresult = (e) => {
        const spoken = (e.results[0][0].transcript || "").trim();
        document.getElementById("assistantInput").value = spoken;
        document.getElementById("voiceStatus").textContent = `ऐकलेला प्रश्न: "${spoken}"`;
        askAssistant();
    };

    rec.onerror = () => {
        isListening = false;
        document.getElementById("voiceStatus").textContent = "माइक परवानगी किंवा आवाजासाठी पुन्हा 🎤 माइक दाबा.";
    };

    rec.onend = () => {
        isListening = false;
    };

    try {
        rec.start();
    } catch (err) {
        isListening = false;
    }
}

function ensureMap() {
    if (mapInstance || typeof L === "undefined") return;
    mapInstance = L.map("map").setView([currentLat, currentLon], 10);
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


@app.route("/api/crops", methods=["POST"])
def api_crops():
  init_db()
  body = request.get_json(silent=True) or {}
  crop_id = (body.get("crop_id") or "द्राक्ष").strip()
  variety = (body.get("variety") or crop_id).strip()
  start_date = (body.get("start_date") or "").strip()
  conn = sqlite3.connect(DB_PATH)
  cur = conn.cursor()
  cur.execute(
      """
        INSERT INTO saved_crops (crop_id, variety, start_date)
        VALUES (?, ?, ?)
        ON CONFLICT(crop_id) DO UPDATE SET
            variety=excluded.variety,
            start_date=excluded.start_date,
            updated_at=CURRENT_TIMESTAMP
    """,
      (crop_id, variety, start_date),
  )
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
  loc_name = (body.get("loc_name") or "दिंडोरी, नाशिक").strip()
  ans = smart_assistant_reply(q, crop_name, acres, loc_name)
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
