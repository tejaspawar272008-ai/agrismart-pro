import json
import os
import sqlite3
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

# १. सुरक्षित कॉन्फिगरेशन (कोणतीही हार्डकोडेड सीक्रेट की किंवा वैयक्तिक ईमेल नाही)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
DB_PATH = os.environ.get("KISAN_DB_PATH", "kisan_sathi.db")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS farm_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                crop_name TEXT DEFAULT '',
                location_label TEXT DEFAULT '',
                area_acres TEXT DEFAULT '',
                note_type TEXT DEFAULT 'नोंद',
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()


def build_fallback_advice(question: str, crop_name: str, location_label: str, has_photo: bool) -> str:
    q_low = (question or "").lower()
    crop_txt = crop_name or "निवडलेले पीक"
    loc_txt = location_label or "तुमचा परिसर"

    if any(k in q_low for k in ["बाजारभाव", "बाजार भाव", "दर", "मार्केट", "भाव", "पॅकिंग", "जाळी"]):
        return (
            f"बाजारभाव व विक्री मार्गदर्शन ({crop_txt} • {loc_txt}):\n"
            "• प्रत्यक्ष दैनिक बाजारभाव आणि निर्यात/होलसेल दर रोजच्या आवक, मागणी व दर्जानुसार बदलतात; व्यवहारापूर्वी संबंधित APMC किंवा खरेदी केंद्राशी खात्री करा.\n"
            "• द्राक्षासाठी मण्याचा आकार, घडाचा दर्जा, देठ मजबुती आणि लोकल/निर्यात पॅकिंग/वजन नियोजनानुसार दर ठरतो.\n"
            "• इतर पिकांसाठी ओलावा, स्वच्छता, एकसारखी प्रतवारी आणि क्रेट/पोती पॅकिंग नीट ठेवल्यास चांगला दर मिळण्यास मदत होते."
        )

    if any(k in q_low for k in ["हवामान", "पाऊस", "तापमान", "वारा", "weather"]):
        return (
            f"हवामान व फवारणी नियोजन ({loc_txt}):\n"
            "• 'हवामान' विभागात लाइव्ह GPS वरून ताज्या तापमानाची, आर्द्रतेची आणि पावसाची शक्यता तपासा.\n"
            "• ढगाळ हवामान, जास्त आर्द्रता किंवा वाऱ्याचा वेग जास्त असल्यास फवारणी पुढे ढकला.\n"
            "• कोणतेही पीक रक्षक किंवा खत वापरण्यापूर्वी लेबलवरील सूचना वाचा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
        )

    if any(k in q_low for k in ["रोग", "कीड", "डाग", "करपा", "भुरी", "मावा", "थ्रिप्स", "पिवळे", "पीक डॉक्टर"]) or has_photo:
        photo_note = "तुम्ही फोटो जोडला आहे; पानाच्या दोन्ही बाजू, खोड/घड आणि संपूर्ण झाडाचा स्पष्ट फोटो तपासून लक्षणांची खात्री करा.\n" if has_photo else ""
        return (
            f"पीक डॉक्टर प्राथमिक मार्गदर्शन ({crop_txt} • {loc_txt}):\n"
            f"{photo_note}"
            "• प्रादुर्भावग्रस्त पाने/भाग वेगळे काढून नष्ट करा आणि शेतातील स्वच्छता राखा.\n"
            "• खत, पाणी व संभाव्य रोग-किडीचा प्रादुर्भाव एकत्रित तपासून टप्प्याटप्प्याने नियोजन करा.\n"
            "• पिकाच्या अवस्थेनुसार योग्य पर्यायासाठी कृषी तज्ज्ञांचा सल्ला घ्या आणि लेबलवरील प्रमाण व सुरक्षित कालावधीचे काटेकोर पालन करा."
        )

    return (
        f"मार्गदर्शन ({crop_txt} • {loc_txt}):\n"
        "• तुमचा प्रश्न नोंदवला आहे. पिकाची अवस्था, मागील फवारणी/खत आणि परिसरातील हवामान लक्षात घेऊन नियोजन करा.\n"
        "• अधिक अचूक उत्तरासाठी पीक निवडा, बाजारभाव केंद्र, हवामान किंवा माझ्या नोंदी हा विभाग उघडून पुढील प्रश्न विचारा.\n"
        "• कोणतेही कृषी निविष्ठा/खत/औषध वापरण्यापूर्वी लेबल तपासा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
    )


def call_gemini_marathi(prompt_text: str, crop_name: str, location_label: str, has_photo: bool, image_data_url: str = "") -> tuple[str, str]:
    if not GEMINI_API_KEY:
        return build_fallback_advice(prompt_text, crop_name, location_label, has_photo), "fallback_no_key"

    system_rules = (
        "तुम्ही 'किसान साथी' या मराठी शेती मार्गदर्शक ॲपमधील सहाय्यक आहात. "
        "प्रत्येक उत्तरात सुरुवातीला स्वतःची ओळख किंवा कोणाचाही परिचय पुन्हा पुन्हा देऊ नका; थेट, स्पष्ट आणि उपयुक्त मराठीत उत्तर द्या. "
        "पासवर्ड, API की, सर्व्हर तपशील किंवा खाजगी माहिती कधीही देऊ नका. "
        "औषध, खत किंवा फवारणीचा उल्लेख आल्यास नेहमी लेबलवरील सूचना आणि कृषी तज्ज्ञांच्या सल्ल्याचा संदर्भ द्या. "
        "बाजारभावाबाबत बोलताना रोजचे दर बदलतात हे स्पष्ट ठेवा."
    )

    parts = [{"text": f"{system_rules}\n\nसंदर्भ — पीक: {crop_name or 'अनिश्चित'}, ठिकाण: {location_label or 'अनिश्चित'}\nप्रश्न: {prompt_text}"}]

    if image_data_url and image_data_url.startswith("data:image/") and "," in image_data_url:
        header, b64_data = image_data_url.split(",", 1)
        mime_type = header.split(";")[0].replace("data:", "").strip() or "image/jpeg"
        if b64_data.strip():
            parts.append({"inline_data": {"mime_type": mime_type, "data": b64_data.strip()}})

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.45, "maxOutputTokens": 1200},
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?{urlencode({'key': GEMINI_API_KEY})}"
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            candidates = data.get("candidates") or []
            if candidates:
                c_parts = (candidates[0].get("content") or {}).get("parts") or []
                text_out = "\n".join(p.get("text", "") for p in c_parts if isinstance(p.get("text"), str)).strip()
                if text_out:
                    return text_out, "gemini"
    except Exception:
        pass

    return build_fallback_advice(prompt_text, crop_name, location_label, has_photo), "fallback_error"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="mr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>किसान साथी</title>
  <style>
    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }

    html, body {
      margin: 0;
      padding: 0;
      width: 100%;
      min-height: 100vh;
      background: #07110d;
      color: #f1f5f9;
      font-family: "Noto Sans Devanagari", "Segoe UI", system-ui, -apple-system, sans-serif;
      line-height: 1.55;
      overflow-x: hidden;
    }

    .app-shell {
      width: 100%;
      max-width: 680px;
      margin: 0 auto;
      padding: 12px 14px 104px 14px;
    }

    .ks-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 12px 14px;
      margin-bottom: 14px;
      background: #0f221a;
      border: 1px solid rgba(52, 211, 153, 0.28);
      border-radius: 16px;
    }

    .ks-brand {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }

    .ks-logo {
      width: 40px;
      height: 40px;
      border-radius: 12px;
      background: rgba(16, 185, 129, 0.16);
      border: 1px solid rgba(52, 211, 153, 0.4);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
      flex-shrink: 0;
    }

    .ks-title {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      color: #ecfdf5;
    }

    .ks-subtitle {
      margin: 2px 0 0 0;
      font-size: 12px;
      color: #94a3b8;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .ks-card {
      background: #0d1c16;
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 16px;
      padding: 14px;
      margin-bottom: 14px;
    }

    .ks-section-title {
      margin: 0 0 6px 0;
      font-size: 16px;
      font-weight: 700;
      color: #ecfdf5;
    }

    .ks-muted {
      margin: 0 0 10px 0;
      font-size: 12px;
      color: #94a3b8;
    }

    .ks-input, .ks-select {
      width: 100%;
      padding: 10px 12px;
      border-radius: 11px;
      border: 1px solid rgba(148, 163, 184, 0.28);
      background: #07110d;
      color: #f8fafc;
      font-size: 14px;
      font-family: inherit;
      outline: none;
      margin-bottom: 10px;
    }

    .ks-textarea {
      min-height: 78px;
      resize: vertical;
    }

    .ks-input:focus, .ks-select:focus {
      border-color: #34d399;
    }

    .ks-btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }

    .ks-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      padding: 10px 13px;
      border-radius: 11px;
      border: 1px solid transparent;
      font-size: 13px;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
    }

    .ks-btn-primary {
      background: #10b981;
      color: #04130d;
      flex: 1 1 120px;
    }

    .ks-btn-mic {
      background: #d97706;
      color: #fffbeb;
      flex: 1 1 120px;
    }

    .ks-btn-mic.listening {
      background: #dc2626;
      color: #ffffff;
    }

    .ks-btn-secondary {
      background: #132820;
      color: #e2e8f0;
      border-color: rgba(148, 163, 184, 0.25);
      flex: 1 1 130px;
    }

    .ks-grid-2 {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 10px;
    }

    .ks-crop-btn {
      display: flex;
      align-items: center;
      gap: 7px;
      padding: 9px 10px;
      border-radius: 11px;
      border: 1px solid rgba(148, 163, 184, 0.22);
      background: #08140f;
      color: #e2e8f0;
      font-size: 12px;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
      text-align: left;
    }

    .ks-crop-btn.active {
      border-color: #34d399;
      background: rgba(16, 185, 129, 0.18);
      color: #a7f3d0;
    }

    .ks-preview-wrap {
      display: none;
      margin: 10px 0;
      padding: 8px;
      border-radius: 12px;
      background: #07110d;
      border: 1px dashed rgba(52, 211, 153, 0.35);
    }

    .ks-preview-wrap img {
      display: block;
      max-width: 100%;
      max-height: 200px;
      border-radius: 8px;
      margin: 0 auto 6px auto;
    }

    .ks-answer-box {
      margin-top: 10px;
      padding: 13px 14px;
      border-radius: 12px;
      background: #07120e;
      border-left: 4px solid #10b981;
      color: #e2e8f0;
      font-size: 14px;
      line-height: 1.65;
      max-height: 360px;
      overflow-y: auto;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .ks-info-box {
      padding: 11px 12px;
      border-radius: 12px;
      background: #081510;
      border: 1px solid rgba(52, 211, 153, 0.22);
      font-size: 13px;
      color: #e2e8f0;
      margin-bottom: 10px;
      white-space: pre-line;
    }

    .ks-thread-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 260px;
      overflow-y: auto;
    }

    .ks-bubble {
      padding: 9px 12px;
      border-radius: 12px;
      font-size: 13px;
      line-height: 1.5;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .ks-bubble-user {
      align-self: flex-end;
      background: rgba(16, 185, 129, 0.2);
      border: 1px solid rgba(52, 211, 153, 0.35);
      max-width: 88%;
    }

    .ks-bubble-bot {
      align-self: flex-start;
      background: #08140f;
      border: 1px solid rgba(148, 163, 184, 0.2);
      max-width: 94%;
    }

    .ks-taskbar {
      position: fixed;
      left: 0;
      right: 0;
      bottom: 0;
      z-index: 50;
      background: #0a1712;
      border-top: 1px solid rgba(52, 211, 153, 0.28);
      padding: 6px 8px;
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 4px;
    }

    .ks-tab-btn {
      background: transparent;
      border: 1px solid transparent;
      border-radius: 10px;
      color: #94a3b8;
      padding: 5px 2px;
      font-size: 11px;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
      min-width: 0;
    }

    .ks-tab-btn.active {
      color: #6ee7b7;
      background: rgba(16, 185, 129, 0.14);
      border-color: rgba(52, 211, 153, 0.3);
    }

    .ks-tab-sub {
      font-size: 10px;
      color: #a7f3d0;
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .ks-plus-sheet {
      display: none;
      position: fixed;
      left: 50%;
      bottom: 66px;
      transform: translateX(-50%);
      width: min(92vw, 420px);
      z-index: 60;
      background: #0f221a;
      border: 1px solid rgba(52, 211, 153, 0.45);
      border-radius: 16px;
      padding: 10px;
      box-shadow: 0 14px 32px rgba(0, 0, 0, 0.65);
    }

    .ks-sheet-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
  </style>
</head>
<body>
  <div class="app-shell">
    <header class="ks-header">
      <div class="ks-brand">
        <div class="ks-logo">🌾</div>
        <div>
          <h1 class="ks-title">किसान साथी</h1>
          <p class="ks-subtitle">शेतकऱ्यांसाठी मुख्य डॅशबोर्ड • पब्लिक कृषी मार्गदर्शन</p>
        </div>
      </div>
      <button type="button" class="ks-btn ks-btn-secondary" style="flex:0 0 auto;padding:7px 10px;font-size:12px;" onclick="togglePlusMenu()">
        + पर्याय
      </button>
    </header>

    <!-- मुख्य पान व पीक डॉक्टर -->
    <section id="screen-home" class="ks-card">
      <h2 class="ks-section-title">नमस्कार शेतकरी — पीक डॉक्टर व सल्ला</h2>
      <p class="ks-muted">पिकांचे रोग/किडी/डाग/कमतरता, खत-पाणी, हवामान किंवा बाजारभावाबद्दल विचारा.</p>

      <textarea
        id="questionInput"
        class="ks-input ks-textarea"
        placeholder="उदा. द्राक्ष पानांवर डाग पडले आहेत, काय करावे? किंवा खत व पाणी नियोजन कसे असावे?"
      ></textarea>

      <div class="ks-btn-row">
        <button type="button" id="askBtn" class="ks-btn ks-btn-primary" onclick="askAssistant()">विचारा</button>
        <button type="button" id="micBtn" class="ks-btn ks-btn-mic" onclick="toggleVoiceInput()">🎤 माइक</button>
        <button type="button" id="stopMicBtn" class="ks-btn ks-btn-secondary" style="display:none;background:#7f1d1d;color:#fecaca;" onclick="stopVoiceInput()">⏹ स्टॉप</button>
      </div>

      <div class="ks-btn-row">
        <button type="button" class="ks-btn ks-btn-secondary" onclick="triggerImagePicker(false)">🖼️ फोटो अपलोड करा</button>
        <button type="button" class="ks-btn ks-btn-secondary" onclick="triggerImagePicker(true)">📷 कॅमेरा फोटो</button>
      </div>

      <input type="file" id="photoInput" accept="image/*" style="display:none;" onchange="handlePhotoSelected(event)">
      <input type="file" id="cameraInput" accept="image/*" capture="environment" style="display:none;" onchange="handlePhotoSelected(event)">
      <input type="file" id="driveInput" accept="*/*" style="display:none;" onchange="handlePhotoSelected(event)">

      <div id="voiceStatus" class="ks-muted">माइक तयार आहे. बोलून झाल्यावर 'विचारा' दाबा.</div>

      <div id="photoPreviewWrap" class="ks-preview-wrap">
        <img id="photoPreviewImg" alt="निवडलेला फोटो">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#94a3b8;">
          <span id="photoFileName">फोटो निवडला</span>
          <button type="button" onclick="clearSelectedPhoto()" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-weight:700;">काढा</button>
        </div>
      </div>

      <div class="ks-btn-row">
        <button type="button" class="ks-btn ks-btn-secondary" onclick="speakCurrentAnswer()">🔊 उत्तर ऐका</button>
        <button type="button" class="ks-btn ks-btn-secondary" onclick="stopSpeech()">⏹ आवाज बंद</button>
      </div>

      <div id="answerBox" class="ks-answer-box">
        येथे पीक सल्ला, रोग/कीड मार्गदर्शन, खत-पाणी, हवामान आणि बाजारभाव माहिती दिसेल. (औषध/खत वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.)
      </div>

      <div style="margin-top:12px;">
        <div class="ks-muted">एकच कायमस्वरूपी चॅट धागा (मागील संवाद जतन)</div>
        <div id="chatThreadBox" class="ks-thread-list"></div>
      </div>
    </section>

    <!-- पिके, प्रतवारी व बाजारभाव मार्गदर्शिका -->
    <section id="screen-crops" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">पिके, प्रतवारी व बाजारभाव मार्गदर्शिका</h2>
      <p class="ks-muted">पीक निवडा — निवडलेले पीक खालच्या टास्कबारमध्ये दिसेल आणि प्रतवारी/बाजार माहिती अपडेट होईल.</p>

      <div id="cropButtonsGrid" class="ks-grid-2"></div>
      <div id="cropGuidanceBox" class="ks-info-box"></div>

      <div class="ks-btn-row">
        <button type="button" class="ks-btn ks-btn-primary" onclick="askSelectedCropMarket()">या पिकाचा बाजारभाव व विक्री सल्ला विचारा</button>
        <button type="button" class="ks-btn ks-btn-secondary" onclick="speakCropGuidance()">🔊 पिकाची माहिती ऐका</button>
      </div>
    </section>

    <!-- हवामान (लाइव्ह GPS + Open-Meteo) -->
    <section id="screen-weather" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">लाइव्ह GPS हवामान व फवारणी सल्ला</h2>
      <p class="ks-muted">तुमच्या प्रत्यक्ष GPS ठिकाणानुसार Open-Meteo वरून ताजी हवामान माहिती घेतली जाते.</p>

      <div class="ks-btn-row">
        <button type="button" class="ks-btn ks-btn-primary" onclick="detectLiveLocation()">📍 लाइव्ह GPS हवामान तपासा</button>
        <button type="button" class="ks-btn ks-btn-secondary" onclick="speakWeatherInfo()">🔊 हवामान ऐका</button>
      </div>

      <div id="weatherInfoBox" class="ks-info-box">
        लाइव्ह GPS हवामान तपासण्यासाठी वरील बटणावर क्लिक करा.
      </div>
    </section>

    <!-- जमीन मोजणी व नोंदी -->
    <section id="screen-survey" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">जमीन मोजणी व शेती नोंदी</h2>
      <p class="ks-muted">क्षेत्र, ठिकाण व पिकाची स्थिती नोंदवा — नोंदी SQLite मध्ये सेव्ह राहतील.</p>

      <input id="surveyLocation" class="ks-input" type="text" placeholder="ठिकाण / गाव / तालुका (उदा. पालखेड, नाशिक)">
      <input id="surveyArea" class="ks-input" type="text" placeholder="क्षेत्र (उदा. 1.5 एकर किंवा 60 गुंठे)">
      <select id="surveyType" class="ks-select">
        <option value="पिकाची स्थिती नोंद">पिकाची स्थिती नोंद</option>
        <option value="जमीन मोजणी नोंद">जमीन मोजणी नोंद</option>
        <option value="खत / पाणी / फवारणी नोंद">खत / पाणी / फवारणी नोंद</option>
      </select>
      <textarea id="surveyNotes" class="ks-input ks-textarea" placeholder="आजची स्थिती, मोजणी तपशील किंवा पुढील नियोजन लिहा..."></textarea>

      <div class="ks-btn-row">
        <button type="button" class="ks-btn ks-btn-primary" onclick="saveSurveyData()">नोंद सेव्ह करा</button>
        <button type="button" class="ks-btn ks-btn-secondary" onclick="loadSurveyLogs()">नोंदी रिफ्रेश करा</button>
      </div>

      <div id="surveyStatus" class="ks-muted"></div>
      <div id="surveyLogsList" class="ks-info-box">कोणतीही नोंद अद्याप लोड केलेली नाही.</div>
    </section>

    <!-- शेती नियोजन व साठवणूक मदत -->
    <section id="screen-plan" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">खत, पाणी, काढणी व साठवणूक मार्गदर्शन</h2>
      <div id="planGuidanceBox" class="ks-info-box">
        • खत व पाणी: पिकाची वाढ, जमिनीचा प्रकार आणि हवामानानुसार टप्प्याटप्प्याने नियोजन करा; वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.
        • काढणी व साठवणूक: योग्य पक्वतेवर काढणी करून स्वच्छता, प्रतवारी आणि ओलावा/तापमान नियंत्रण राखा.
        • बाजारभाव: प्रत्यक्ष दर रोज बदलतात; विक्रीपूर्वी जवळच्या मार्केटमधील आवक व खरेदीदारांची खात्री करा.
      </div>
      <button type="button" class="ks-btn ks-btn-secondary" onclick="speakPlanGuidance()">🔊 मार्गदर्शन ऐका</button>
    </section>
  </div>

  <!-- + बॉटम मेनू (गॅलरी, कॅमेरा, ड्राइव्ह) -->
  <div id="plusMenuSheet" class="ks-plus-sheet">
    <div class="ks-sheet-grid">
      <button type="button" class="ks-btn ks-btn-secondary" onclick="togglePlusMenu();triggerImagePicker(false);">🖼️ गॅलरी</button>
      <button type="button" class="ks-btn ks-btn-secondary" onclick="togglePlusMenu();triggerImagePicker(true);">📷 कॅमेरा</button>
      <button type="button" class="ks-btn ks-btn-secondary" onclick="togglePlusMenu();triggerDrivePicker();">☁️ ड्राइव्ह</button>
    </div>
  </div>

  <!-- खालचा टास्कबार -->
  <nav class="ks-taskbar" aria-label="मुख्य नेव्हिगेशन">
    <button type="button" id="tab-home" class="ks-tab-btn active" onclick="openScreen('home')">
      <span>🩺 मुख्य/डॉक्टर</span>
      <span class="ks-tab-sub">सल्ला</span>
    </button>
    <button type="button" id="tab-crops" class="ks-tab-btn" onclick="openScreen('crops')">
      <span>🌱 पिके</span>
      <span id="navSelectedCropLabel" class="ks-tab-sub">द्राक्ष</span>
    </button>
    <button type="button" id="tab-weather" class="ks-tab-btn" onclick="openScreen('weather')">
      <span>🌤️ हवामान</span>
      <span class="ks-tab-sub">GPS</span>
    </button>
    <button type="button" id="tab-survey" class="ks-tab-btn" onclick="openScreen('survey')">
      <span>📐 मोजणी/नोंदी</span>
      <span class="ks-tab-sub">SQLite</span>
    </button>
    <button type="button" id="tab-plan" class="ks-tab-btn" onclick="openScreen('plan')">
      <span>📦 नियोजन</span>
      <span class="ks-tab-sub">विक्री</span>
    </button>
  </nav>

  <script>
    const STORAGE_KEYS = {
      thread: "kisan_sathi_single_thread_v1",
      crop: "kisan_sathi_selected_crop_v1",
      location: "kisan_sathi_location_v1",
      weather: "kisan_sathi_weather_cache_v1"
    };

    const CROPS_DATA = [
      {
        name: "द्राक्ष (Grapes)",
        icon: "🍇",
        markets: "नाशिक, पिंपळगाव बसवंत, लासलगाव, सांगली, तासगाव, सोलापूर",
        grading: "एकसारखा मणी आकार, घडाचा दर्जा, मजबूत हिरवा देठ व पॅकिंग/वजन नियोजन.",
        advice: "प्रत्यक्ष दर रोज बदलतात; दर्जा व मार्केट/निर्यात निकषानुसार विक्री नियोजन करा. लेबल व तज्ज्ञांचा सल्ला घ्या."
      },
      {
        name: "टोमॅटो (Tomato)",
        icon: "🍅",
        markets: "नारायणगाव, जुन्नर, पुणे, नाशिक, कोल्हापूर, नागपूर",
        grading: "कडकपणा, रंग व आकारानुसार प्रतवारी; क्रेटमध्ये योग्य पॅकिंग.",
        advice: "आवक व मागणीप्रमाणे दर बदलतात; क्रेटमध्ये दाटीवाटी टाळा."
      },
      {
        name: "कांदा (Onion)",
        icon: "🧅",
        markets: "लासलगाव, पिंपळगाव बसवंत, उमराणे, चांदवड, पुणे, सोलापूर",
        grading: "आकार, रंग, सुकलेली मान आणि कुज/डाग नसलेला माल.",
        advice: "काढणीनंतर नीट सुकवून साठवणूक किंवा विक्रीचा निर्णय घ्या."
      },
      {
        name: "सोयाबीन (Soybean)",
        icon: "🫘",
        markets: "लातूर, अकोला, वाशीम, अमरावती, छत्रपती संभाजीनगर, नांदेड",
        grading: "योग्य ओलावा, स्वच्छ चाळणी आणि कमी डाग/काळे दाणे.",
        advice: "मळणी व सुकवणीनंतर जवळच्या APMC दरांचा आढावा घ्या."
      },
      {
        name: "कापूस (Cotton)",
        icon: "☁️",
        markets: "अकोला, यवतमाळ, जळगाव, धुळे, परभणी, जालना, वर्धा",
        grading: "स्वच्छ, कोरडा, कचरा/ओलावा नसलेला पांढरा कापूस.",
        advice: "वेगवेगळ्या प्रतीचा कापूस न मिसळता स्वच्छ साठवा."
      },
      {
        name: "हरभरा (Gram)",
        icon: "🟡",
        markets: "लातूर, अकोला, जळगाव, अमरावती, बीड, अहिल्यानगर",
        grading: "एकसारखा दाणा, कीडमुक्त आणि योग्य प्रकारे वाळवलेला माल.",
        advice: "साठवणुकीत कीड नियंत्रण व बाजारातील आवक तपासून विक्री करा."
      },
      {
        name: "तूर (Tur)",
        icon: "🌾",
        markets: "लातूर, अकोला, वाशीम, अमरावती, धाराशिव, बुलढाणा",
        grading: "भरलेले दाणे, कमी ओलावा आणि स्वच्छ प्रतवारी.",
        advice: "दाणे नीट वाळवून पोती बंद करा व मार्केट दर तपासा."
      },
      {
        name: "मका (Maize)",
        icon: "🌽",
        markets: "जळगाव, धुळे, छत्रपती संभाजीनगर, सांगली, कोल्हापूर",
        grading: "कमी ओलावा व बुरशी/डाग नसलेले दाणे.",
        advice: "पुरेसा वाळवल्याशिवाय साठवणूक करू नका."
      },
      {
        name: "ऊस (Sugarcane)",
        icon: "🎋",
        markets: "कोल्हापूर, सांगली, सातारा, पुणे, अहिल्यानगर, सोलापूर",
        grading: "पक्वता, स्वच्छ तोडणी व नोंदणीकृत कारखाना नियोजन.",
        advice: "गट नोंद व वाहतुकीचे अंतर लक्षात घेऊन नियोजन करा."
      },
      {
        name: "डाळिंब (Pomegranate)",
        icon: "🍎",
        markets: "सांगोला, सोलापूर, पंढरपूर, अहिल्यानगर, नाशिक",
        grading: "रंग, गोडी, आकार व डाग/क्रॅकिंग नसलेली प्रतवारी.",
        advice: "प्रतवारीप्रमाणे क्रेट/बॉक्स पॅकिंग व वाहतूक काळजीपूर्वक करा."
      },
      {
        name: "संत्रा / मोसंबी (Citrus)",
        icon: "🍊",
        markets: "नागपूर, अमरावती, छत्रपती संभाजीनगर, जालना, अहिल्यानगर",
        grading: "आकार, रसाचे प्रमाण आणि सालीचा दर्जा.",
        advice: "पक्वता व हंगामी मागणी तपासून तोडणी नियोजन करा."
      },
      {
        name: "केळी (Banana)",
        icon: "🍌",
        markets: "जळगाव, सोलापूर, नांदेड, हिंगोली व होलसेल मंड्या",
        grading: "फणी/बोटांचा आकार, देठ मजबुती आणि पॅकिंग.",
        advice: "वाहतुकीदरम्यान खरचटणे टाळण्यासाठी काळजी घ्या."
      },
      {
        name: "लिंबू (Lemon)",
        icon: "🍋",
        markets: "सोलापूर, पुणे, नाशिक, अकोला",
        grading: "निरोगी साल, रसाचे प्रमाण आणि एकसारखा आकार.",
        advice: "ताजी तोडणी आणि प्रतवारी करून बाजाराचा आढावा घ्या."
      }
    ];

    let selectedPhotoDataUrl = "";
    let selectedPhotoName = "";
    let recognition = null;
    let isListening = false;
    let latestWeatherText = "लाइव्ह GPS हवामान तपासण्यासाठी वरील बटणावर क्लिक करा.";

    function readStorage(key, fallback) {
      try {
        const raw = localStorage.getItem(key);
        return raw ? JSON.parse(raw) : fallback;
      } catch (e) {
        return fallback;
      }
    }

    function writeStorage(key, value) {
      try {
        localStorage.setItem(key, JSON.stringify(value));
      } catch (e) {}
    }

    function getSelectedCrop() {
      return localStorage.getItem(STORAGE_KEYS.crop) || CROPS_DATA[0].name;
    }

    function setSelectedCrop(name) {
      localStorage.setItem(STORAGE_KEYS.crop, name);
      updateCropNavbarLabel();
      renderCropsSection();
    }

    function updateCropNavbarLabel() {
      const full = getSelectedCrop();
      const shortName = full.split(" ")[0] || full;
      const el = document.getElementById("navSelectedCropLabel");
      if (el) el.textContent = shortName;
    }

    function openScreen(screenKey) {
      const screens = ["home", "crops", "weather", "survey", "plan"];
      screens.forEach((k) => {
        const sec = document.getElementById("screen-" + k);
        const tab = document.getElementById("tab-" + k);
        if (sec) sec.style.display = k === screenKey ? "block" : "none";
        if (tab) tab.classList.toggle("active", k === screenKey);
      });
      if (screenKey === "survey") {
        loadSurveyLogs();
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function togglePlusMenu() {
      const sheet = document.getElementById("plusMenuSheet");
      if (!sheet) return;
      sheet.style.display = sheet.style.display === "block" ? "none" : "block";
    }

    function triggerImagePicker(useCamera) {
      const el = document.getElementById(useCamera ? "cameraInput" : "photoInput");
      if (el) el.click();
    }

    function triggerDrivePicker() {
      const el = document.getElementById("driveInput");
      if (el) el.click();
    }

    function handlePhotoSelected(event) {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      selectedPhotoName = file.name || "फाइल";
      const reader = new FileReader();
      reader.onload = function(e) {
        selectedPhotoDataUrl = e.target.result || "";
        const wrap = document.getElementById("photoPreviewWrap");
        const img = document.getElementById("photoPreviewImg");
        const label = document.getElementById("photoFileName");
        if (label) label.textContent = selectedPhotoName;
        if (img && selectedPhotoDataUrl.startsWith("data:image/")) {
          img.src = selectedPhotoDataUrl;
          img.style.display = "block";
        } else if (img) {
          img.style.display = "none";
        }
        if (wrap) wrap.style.display = "block";
      };
      reader.readAsDataURL(file);
    }

    function clearSelectedPhoto() {
      selectedPhotoDataUrl = "";
      selectedPhotoName = "";
      ["photoInput", "cameraInput", "driveInput"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = "";
      });
      const wrap = document.getElementById("photoPreviewWrap");
      if (wrap) wrap.style.display = "none";
    }

    function initVoiceRecognition() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return null;
      const rec = new SR();
      rec.lang = "mr-IN";
      rec.continuous = true;
      rec.interimResults = true;

      rec.onresult = function(event) {
        let transcript = "";
        for (let i = 0; i < event.results.length; i++) {
          transcript += event.results[i][0].transcript;
        }
        const qBox = document.getElementById("questionInput");
        if (qBox && transcript.trim()) {
          qBox.value = transcript.trim();
        }
      };

      rec.onerror = function() {
        const st = document.getElementById("voiceStatus");
        if (st) st.textContent = "माइक परवानगी किंवा आवाज उपलब्ध नसल्यास प्रश्न लिहून 'विचारा' दाबा.";
      };

      rec.onend = function() {
        if (isListening) {
          try { rec.start(); } catch (e) {}
        } else {
          setMicUiState(false);
        }
      };
      return rec;
    }

    function setMicUiState(active) {
      const micBtn = document.getElementById("micBtn");
      const stopBtn = document.getElementById("stopMicBtn");
      const st = document.getElementById("voiceStatus");
      if (micBtn) micBtn.classList.toggle("listening", active);
      if (stopBtn) stopBtn.style.display = active ? "inline-flex" : "none";
      if (st) {
        st.textContent = active
          ? "माइक चालू आहे... बोला, आणि पूर्ण झाल्यावर '⏹ स्टॉप' किंवा 'विचारा' दाबा."
          : "माइक तयार आहे. बोलून झाल्यावर 'विचारा' दाबा.";
      }
    }

    function toggleVoiceInput() {
      if (isListening) {
        stopVoiceInput();
        return;
      }
      if (!recognition) recognition = initVoiceRecognition();
      if (!recognition) {
        const st = document.getElementById("voiceStatus");
        if (st) st.textContent = "या ब्राउझरमध्ये व्हॉइस माइक उपलब्ध नाही; कृपया प्रश्न टाइप करा.";
        return;
      }
      isListening = true;
      setMicUiState(true);
      try { recognition.start(); } catch (e) {}
    }

    function stopVoiceInput() {
      isListening = false;
      setMicUiState(false);
      if (recognition) {
        try { recognition.stop(); } catch (e) {}
      }
    }

    function renderChatThread() {
      const box = document.getElementById("chatThreadBox");
      if (!box) return;
      const list = readStorage(STORAGE_KEYS.thread, []);
      if (!list.length) {
        box.innerHTML = '<div class="ks-muted">अद्याप कोणताही प्रश्न विचारलेला नाही.</div>';
        return;
      }
      box.innerHTML = list.slice(-10).map((item) => {
        const cls = item.role === "user" ? "ks-bubble ks-bubble-user" : "ks-bubble ks-bubble-bot";
        const safeText = String(item.text || "").replace(/</g, "&lt;");
        return `<div class="${cls}">${safeText}</div>`;
      }).join("");
    }

    function appendChatTurn(userText, botText) {
      const list = readStorage(STORAGE_KEYS.thread, []);
      if (userText) list.push({ role: "user", text: userText });
      if (botText) list.push({ role: "assistant", text: botText });
      writeStorage(STORAGE_KEYS.thread, list.slice(-30));
      renderChatThread();
    }

    async function askAssistant(customQuestion) {
      stopVoiceInput();
      const qBox = document.getElementById("questionInput");
      const ansBox = document.getElementById("answerBox");
      const question = (typeof customQuestion === "string" ? customQuestion : (qBox ? qBox.value : "")).trim();

      if (!question && !selectedPhotoDataUrl) {
        if (ansBox) ansBox.textContent = "कृपया प्रश्न लिहा/बोला किंवा फोटो निवडा.";
        return;
      }

      const finalQuestion = question || "या फोटोतील पिकाची स्थिती, संभाव्य रोग/कीड/कमतरता आणि पुढील मार्गदर्शन सांगा.";
      const cropName = getSelectedCrop();
      const locationLabel = localStorage.getItem(STORAGE_KEYS.location) || "";
      const thread = readStorage(STORAGE_KEYS.thread, []).slice(-6);

      if (ansBox) ansBox.textContent = "उत्तर तयार होत आहे...";

      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: finalQuestion,
            crop_name: cropName,
            location_label: locationLabel,
            image_data_url: selectedPhotoDataUrl,
            history: thread
          })
        });
        const data = await res.json();
        const answerText = data.answer || "उत्तर उपलब्ध होऊ शकले नाही.";
        if (ansBox) ansBox.textContent = answerText;
        appendChatTurn(finalQuestion, answerText);
        if (typeof customQuestion !== "string" && qBox) qBox.value = "";
        clearSelectedPhoto();
      } catch (err) {
        const fallback = "सर्व्हरशी संपर्क होऊ शकला नाही; कृपया पुन्हा प्रयत्न करा.";
        if (ansBox) ansBox.textContent = fallback;
        appendChatTurn(finalQuestion, fallback);
      }
    }

    function speakText(txt) {
      if (!txt || !("speechSynthesis" in window)) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(txt);
        utter.lang = "mr-IN";
        utter.rate = 0.96;
        window.speechSynthesis.speak(utter);
      } catch (e) {}
    }

    function stopSpeech() {
      try {
        if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      } catch (e) {}
    }

    function speakCurrentAnswer() {
      const box = document.getElementById("answerBox");
      if (box) speakText(box.innerText || "");
    }

    function speakCropGuidance() {
      const box = document.getElementById("cropGuidanceBox");
      if (box) speakText(box.innerText || "");
    }

    function speakWeatherInfo() {
      speakText(latestWeatherText);
    }

    function speakPlanGuidance() {
      const box = document.getElementById("planGuidanceBox");
      if (box) speakText(box.innerText || "");
    }

    function renderCropsSection() {
      const grid = document.getElementById("cropButtonsGrid");
      const box = document.getElementById("cropGuidanceBox");
      const activeName = getSelectedCrop();
      const activeObj = CROPS_DATA.find((c) => c.name === activeName) || CROPS_DATA[0];

      if (grid) {
        grid.innerHTML = CROPS_DATA.map((c) => {
          const isAct = c.name === activeObj.name;
          return `<button type="button" class="ks-crop-btn ${isAct ? "active" : ""}" onclick="setSelectedCrop('${c.name.replace(/'/g, "\\'")}')">
            <span>${c.icon}</span>
            <span>${c.name}</span>
          </button>`;
        }).join("");
      }

      if (box) {
        box.textContent =
          `निवडलेले पीक: ${activeObj.name}\n` +
          `प्रमुख बाजार: ${activeObj.markets}\n` +
          `प्रतवारी व पॅकिंग: ${activeObj.grading}\n` +
          `विक्री व दर मार्गदर्शक: ${activeObj.advice}`;
      }
    }

    function askSelectedCropMarket() {
      const cropName = getSelectedCrop();
      openScreen("home");
      askAssistant(`${cropName} या पिकाचा बाजारभाव, प्रतवारी, पॅकिंग आणि विक्री नियोजनाबद्दल सविस्तर मार्गदर्शन द्या.`);
    }

    async function detectLiveLocation() {
      const box = document.getElementById("weatherInfoBox");
      if (!("geolocation" in navigator)) {
        latestWeatherText = "या डिव्हाइसवर GPS उपलब्ध नाही.";
        if (box) box.textContent = latestWeatherText;
        return;
      }
      if (box) box.textContent = "लाइव्ह GPS लोकेशन आणि हवामान तपासत आहे...";

      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          try {
            const lat = pos.coords.latitude.toFixed(4);
            const lon = pos.coords.longitude.toFixed(4);
            const wUrl = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto`;
            const res = await fetch(wUrl);
            const w = await res.json();
            const cur = w.current || {};
            const daily = w.daily || {};
            const locText = `GPS (${lat}, ${lon})`;
            localStorage.setItem(STORAGE_KEYS.location, locText);
            const sLoc = document.getElementById("surveyLocation");
            if (sLoc && !sLoc.value.trim()) sLoc.value = locText;

            latestWeatherText =
              `लाइव्ह GPS ठिकाण: ${locText}\n` +
              `आताचे तापमान: ${cur.temperature_2m ?? "-"}°C | कमाल/किमान: ${(daily.temperature_2m_max && daily.temperature_2m_max[0]) ?? "-"}° / ${(daily.temperature_2m_min && daily.temperature_2m_min[0]) ?? "-"}°C\n` +
              `आर्द्रता: ${cur.relative_humidity_2m ?? "-"}% | पाऊस शक्यता: ${(daily.precipitation_probability_max && daily.precipitation_probability_max[0]) ?? 0}% | वारा: ${cur.wind_speed_10m ?? "-"} km/h\n` +
              `फवारणी सल्ला: हवामानाचा अंदाज तपासूनच फवारणी व पाणी नियोजन करा; लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.`;

            if (box) box.textContent = latestWeatherText;
          } catch (e) {
            latestWeatherText = "हवामान डेटा मिळवण्यात अडचण आली; कृपया पुन्हा प्रयत्न करा.";
            if (box) box.textContent = latestWeatherText;
          }
        },
        () => {
          latestWeatherText = "कृपया ब्राउझर किंवा फोनमध्ये GPS / Location परवानगी (Allow) द्या.";
          if (box) box.textContent = latestWeatherText;
        },
        { enableHighAccuracy: true, timeout: 10000 }
      );
    }

    async function saveSurveyData() {
      const locEl = document.getElementById("surveyLocation");
      const areaEl = document.getElementById("surveyArea");
      const typeEl = document.getElementById("surveyType");
      const notesEl = document.getElementById("surveyNotes");
      const statusEl = document.getElementById("surveyStatus");

      const details = (notesEl ? notesEl.value : "").trim();
      if (!details) {
        if (statusEl) statusEl.textContent = "कृपया मोजणी किंवा स्थितीची माहिती लिहा.";
        return;
      }

      const locationLabel = (locEl ? locEl.value : "").trim() || localStorage.getItem(STORAGE_KEYS.location) || "";
      if (locationLabel) localStorage.setItem(STORAGE_KEYS.location, locationLabel);

      try {
        const res = await fetch("/api/logs", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            crop_name: getSelectedCrop(),
            location_label: locationLabel,
            area_acres: (areaEl ? areaEl.value : "").trim(),
            note_type: typeEl ? typeEl.value : "नोंद",
            details
          })
        });
        const data = await res.json();
        if (data.ok) {
          if (notesEl) notesEl.value = "";
          if (statusEl) statusEl.textContent = "नोंद यशस्वीपणे सेव्ह झाली.";
          loadSurveyLogs();
        } else {
          if (statusEl) statusEl.textContent = data.error || "नोंद सेव्ह करता आली नाही.";
        }
      } catch (e) {
        if (statusEl) statusEl.textContent = "नेटवर्क एररमुळे नोंद सेव्ह झाली नाही.";
      }
    }

    async function loadSurveyLogs() {
      const listEl = document.getElementById("surveyLogsList");
      if (!listEl) return;
      try {
        const res = await fetch("/api/logs");
        const data = await res.json();
        const logs = data.logs || [];
        if (!logs.length) {
          listEl.textContent = "अद्याप कोणतीही नोंद सेव्ह केलेली नाही.";
          return;
        }
        listEl.textContent = logs
          .map((row) => `#${row.id} [${row.created_at}] ${row.note_type} | पीक: ${row.crop_name || "-"} | ठिकाण: ${row.location_label || "-"} | क्षेत्र: ${row.area_acres || "-"}\n${row.details}`)
          .join("\n\n");
      } catch (e) {
        listEl.textContent = "नोंदी लोड करता आल्या नाहीत.";
      }
    }

    document.addEventListener("DOMContentLoaded", () => {
      updateCropNavbarLabel();
      renderCropsSection();
      renderChatThread();
    });
  </script>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "service": "kisan-sathi"})


@app.route("/api/ask", methods=["POST"])
def api_ask():
    body = request.get_json(silent=True) or {}
    question = str(body.get("question") or "").strip()
    crop_name = str(body.get("crop_name") or "").strip()
    location_label = str(body.get("location_label") or "").strip()
    image_data_url = str(body.get("image_data_url") or "").strip()

    if not question and not image_data_url:
        return jsonify({"ok": False, "answer": "कृपया प्रश्न लिहा/बोला किंवा फोटो पाठवा."}), 400

    answer, source = call_gemini_marathi(
        question=question or "पिकाची स्थिती सांगा.",
        crop_name=crop_name,
        location_label=location_label,
        has_photo=bool(image_data_url),
        image_data_url=image_data_url,
    )
    return jsonify({"ok": True, "answer": answer, "source": source})


@app.route("/api/logs", methods=["GET", "POST"])
def api_logs():
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        details = str(body.get("details") or "").strip()
        if not details:
            return jsonify({"ok": False, "error": "नोंदीचा तपशील आवश्यक आहे."}), 400

        crop_name = str(body.get("crop_name") or "").strip()[:120]
        location_label = str(body.get("location_label") or "").strip()[:160]
        area_acres = str(body.get("area_acres") or "").strip()[:80]
        note_type = str(body.get("note_type") or "नोंद").strip()[:80]
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M")

        with get_db_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO farm_logs (crop_name, location_label, area_acres, note_type, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (crop_name, location_label, area_acres, note_type, details[:2000], created_at),
            )
            conn.commit()
            new_id = cur.lastrowid

        return jsonify({"ok": True, "id": new_id, "created_at": created_at})

    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, crop_name, location_label, area_acres, note_type, details, created_at
            FROM farm_logs
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()

    return jsonify({"ok": True, "logs": [dict(r) for r in rows]})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
