import base64
import json
import os
import sqlite3
import time
from collections import defaultdict, deque
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Flask, jsonify, make_response, render_template_string, request

app = Flask(__name__)

# १. एन्व्हायरनमेंट व्हेरिएबल्सवर आधारित सुरक्षित कॉन्फिगरेशन
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
DB_PATH = os.environ.get("KISAN_DB_PATH", "kisan_sathi_live.db")

AGMARKNET_API_URL = os.environ.get("AGMARKNET_API_URL", "").strip()
AGMARKNET_API_KEY = os.environ.get("AGMARKNET_API_KEY", "").strip()

MAX_IMAGE_BYTES = 3 * 1024 * 1024
RATE_LIMIT_WINDOW_SEC = 60
RATE_LIMIT_MAX_REQUESTS = 40
_rate_buckets: dict[str, deque] = defaultdict(deque)


def get_client_ip() -> str:
    xff = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return xff or (request.remote_addr or "unknown")


def is_rate_limited(ip_addr: str) -> bool:
    now = time.time()
    q = _rate_buckets[ip_addr]
    while q and (now - q[0]) > RATE_LIMIT_WINDOW_SEC:
        q.popleft()
    if len(q) >= RATE_LIMIT_MAX_REQUESTS:
        return True
    q.append(now)
    return False


@app.before_request
def security_gate():
    if request.path.startswith("/api/") and is_rate_limited(get_client_ip()):
        return jsonify({
            "ok": False,
            "answer": "खूप जास्त विनंत्या आल्या आहेत; कृपया १ मिनिटानंतर पुन्हा प्रयत्न करा.",
            "error": "rate_limit_exceeded",
        }), 429


@app.after_request
def attach_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), microphone=(self), camera=(self)"
    response.headers["Cache-Control"] = "no-store"
    return response


def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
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


def validate_image_data_url(data_url: str) -> tuple[bool, str, str]:
    if not data_url:
        return True, "", ""
    if not data_url.startswith("data:image/") or "," not in data_url:
        return False, "", "अवैध इमेज फॉरमॅट."
    header, b64_part = data_url.split(",", 1)
    allowed_mimes = {
        "data:image/jpeg;base64",
        "data:image/jpg;base64",
        "data:image/png;base64",
        "data:image/webp;base64",
    }
    if header.lower() not in allowed_mimes:
        return False, "", "फक्त JPG, PNG किंवा WEBP इमेज स्वीकारली जाते."
    mime_type = header.split(";")[0].replace("data:", "").strip().lower()
    if mime_type == "image/jpg":
        mime_type = "image/jpeg"
    clean_b64 = "".join(b64_part.split())
    try:
        raw_bytes = base64.b64decode(clean_b64, validate=True)
    except Exception:
        return False, "", "इमेज डेटा वाचता आला नाही."
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        return False, "", "इमेजचा आकार 3 MB पेक्षा जास्त आहे."
    return True, mime_type, clean_b64


def fetch_live_market_rates(crop_query: str) -> dict:
    if not AGMARKNET_API_URL:
        return {
            "live": False,
            "message": "लाइव्ह सरकारी बाजारभाव API (AGMARKNET_API_URL) सेट केलेला नाही; कोणताही खोटा दर दाखवला जाणार नाही.",
            "records": [],
        }
    try:
        params = {"format": "json", "limit": "10"}
        if AGMARKNET_API_KEY:
            params["api-key"] = AGMARKNET_API_KEY
        if crop_query:
            params["filters[commodity]"] = crop_query
        sep = "&" if "?" in AGMARKNET_API_URL else "?"
        url = f"{AGMARKNET_API_URL}{sep}{urlencode(params)}"
        req = Request(url, headers={"User-Agent": "KisanSathiLive/1.0"})
        with urlopen(req, timeout=12) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        records = payload.get("records") or []
        return {
            "live": True,
            "message": "लाइव्ह API वरून मिळालेली माहिती:",
            "records": records[:10],
        }
    except Exception:
        return {
            "live": False,
            "message": "लाइव्ह बाजारभाव API शी सध्या संपर्क होऊ शकला नाही.",
            "records": [],
        }


def build_marathi_fallback(question: str, crop_name: str, location_label: str, has_photo: bool, weather_summary: str = "") -> str:
    q_low = (question or "").lower()
    crop_txt = crop_name or "निवडलेले पीक"
    loc_txt = location_label or "तुमचे ठिकाण"
    w_line = f"\n• लाइव्ह हवामान: {weather_summary}" if weather_summary else ""

    if any(k in q_low for k in ["बाजारभाव", "बाजार भाव", "दर", "मार्केट", "भाव", "पॅकिंग", "विक्री"]):
        return (
            f"बाजारभाव व विक्री मार्गदर्शन ({crop_txt} • {loc_txt}):\n"
            "• प्रत्यक्ष दैनिक बाजारभाव आणि निर्यात/होलसेल दर रोजच्या आवक, मागणी व दर्जानुसार बदलतात; व्यवहारापूर्वी संबंधित APMC किंवा खरेदी केंद्राशी खात्री करा.\n"
            "• द्राक्षासाठी मण्याचा आकार, घडाचा दर्जा, देठ मजबुती आणि पॅकिंग/वजन नियोजन महत्त्वाचे असते; इतर पिकांसाठी ओलावा, स्वच्छता, प्रतवारी आणि क्रेट/पोती पॅकिंग तपासा."
            f"{w_line}"
        )

    if any(k in q_low for k in ["हवामान", "पाऊस", "तापमान", "वारा", "फवारणी", "weather"]):
        return (
            f"हवामान व फवारणी मार्गदर्शन ({loc_txt}):\n"
            "• 'हवामान' विभागात लाइव्ह GPS वरून ताज्या तापमानाची, आर्द्रतेची, वाऱ्याच्या वेगाची आणि पावसाची शक्यता तपासा.\n"
            "• पाऊस शक्यता जास्त असल्यास किंवा वाऱ्याचा वेग जास्त असल्यास फवारणी पुढे ढकला.\n"
            "• कोणतेही पीक रक्षक किंवा खत वापरण्यापूर्वी लेबलवरील सूचना वाचा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
            f"{w_line}"
        )

    if any(k in q_low for k in ["रोग", "कीड", "डाग", "करपा", "भुरी", "मावा", "थ्रिप्स", "पिवळे", "पीक डॉक्टर"]) or has_photo:
        photo_note = "• फोटो तपासून पानाच्या दोन्ही बाजू, खोड/घड आणि संपूर्ण झाडाची लक्षणे नीट अभ्यासा.\n" if has_photo else ""
        return (
            f"पीक डॉक्टर सल्ला ({crop_txt} • {loc_txt}):\n"
            f"{photo_note}"
            "• बाधित पाने/भाग वेगळे काढून शेताबाहेर नष्ट करा आणि शेतात पाणी साचू देऊ नका.\n"
            "• खत, पाणी व संभाव्य रोग/किडीचा प्रादुर्भाव एकत्रित तपासून टप्प्याटप्प्याने नियोजन करा.\n"
            "• पिकाच्या अवस्थेनुसार योग्य पर्यायासाठी कृषी तज्ज्ञांचा सल्ला घ्या आणि लेबलवरील प्रमाण व सुरक्षित कालावधीचे पालन करा."
            f"{w_line}"
        )

    return (
        f"शेती सल्ला ({crop_txt} • {loc_txt}):\n"
        "• तुमचा प्रश्न एकाच कायमस्वरूपी चॅट धाग्यात नोंदवला आहे.\n"
        "• पिकाची अवस्था, मागील खत/पाणी/फवारणी आणि लाइव्ह हवामान तपासून पुढील नियोजन करा.\n"
        "• कोणतेही खत किंवा पीक रक्षक वापरण्यापूर्वी लेबल तपासा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
        f"{w_line}"
    )


def call_gemini_marathi(
    question: str,
    crop_name: str,
    location_label: str,
    weather_summary: str,
    history: list,
    mime_type: str = "",
    clean_b64: str = "",
) -> tuple[str, str]:
    has_photo = bool(mime_type and clean_b64)
    if not GEMINI_API_KEY:
        return build_marathi_fallback(question, crop_name, location_label, has_photo, weather_summary), "fallback_no_key"

    safe_hist = []
    if isinstance(history, list):
        for item in history[-6:]:
            if isinstance(item, dict):
                role = "user" if item.get("role") == "user" else "model"
                txt = str(item.get("text") or "").strip()[:600]
                if txt:
                    safe_hist.append({"role": role, "parts": [{"text": txt}]})

    system_instruction = (
        "तुम्ही 'किसान साथी' या मराठी शेती ॲपचे सहाय्यक आहात. "
        "प्रत्येक उत्तरात सुरुवातीला स्वतःचा किंवा कोणाचाही परिचय पुन्हा पुन्हा देऊ नका; थेट, स्पष्ट, सुटसुटीत आणि उपयुक्त मराठीत उत्तर द्या. "
        "कोणताही खोटा आकडा, काल्पनिक बाजारभाव किंवा खोटे हवामान सांगू नका. "
        "पासवर्ड, API की, सर्व्हर कोड किंवा खाजगी माहिती कधीही उघड करू नका. "
        "औषध, खत किंवा फवारणीचा संदर्भ आल्यास नेहमी लेबलवरील सूचना आणि कृषी तज्ज्ञांचा सल्ला घ्या असे स्पष्ट सांगा."
    )

    context_line = (
        f"संदर्भ -> निवडलेले पीक: {crop_name or 'अनिश्चित'} | "
        f"ठिकाण: {location_label or 'अनिश्चित'} | "
        f"लाइव्ह हवामान: {weather_summary or 'उपलब्ध नाही'}"
    )

    user_parts = [{"text": f"{context_line}\n\nप्रश्न: {question}"}]
    if has_photo:
        user_parts.append({"inline_data": {"mime_type": mime_type, "data": clean_b64}})

    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": safe_hist + [{"role": "user", "parts": user_parts}],
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 1200},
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
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                c_parts = (candidates[0].get("content") or {}).get("parts") or []
                out = "\n".join(p.get("text", "") for p in c_parts if isinstance(p.get("text"), str)).strip()
                if out:
                    return out, "gemini"
    except Exception:
        pass

    return build_marathi_fallback(question, crop_name, location_label, has_photo, weather_summary), "fallback_error"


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
      background: radial-gradient(circle at 20% 0%, #0d2b20 0%, #06110d 55%, #030806 100%);
      color: #f1f5f9;
      font-family: "Noto Sans Devanagari", "Segoe UI", system-ui, -apple-system, sans-serif;
      line-height: 1.55;
      overflow-x: hidden;
    }

    .app-shell {
      width: 100%;
      max-width: 720px;
      margin: 0 auto;
      padding: 12px 14px 98px 14px;
    }

    .ks-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 12px 14px;
      margin-bottom: 12px;
      background: #0f221a;
      border: 1px solid rgba(52, 211, 153, 0.32);
      border-radius: 16px;
    }

    .ks-brand {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }

    .ks-logo {
      width: 42px;
      height: 42px;
      border-radius: 12px;
      background: rgba(16, 185, 129, 0.16);
      border: 1px solid rgba(52, 211, 153, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 21px;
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

    .ks-dash-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 12px;
    }

    .ks-dash-tile {
      background: #0d1c16;
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 14px;
      padding: 10px 12px;
      color: #e2e8f0;
      font-family: inherit;
      text-align: left;
      cursor: pointer;
    }

    .ks-dash-tile.active {
      border-color: #34d399;
      background: rgba(16, 185, 129, 0.16);
    }

    .ks-dash-tile-title {
      font-size: 13px;
      font-weight: 700;
      color: #a7f3d0;
    }

    .ks-dash-tile-sub {
      font-size: 11px;
      color: #94a3b8;
      margin-top: 2px;
    }

    .ks-card {
      background: #0d1c16;
      border: 1px solid rgba(148, 163, 184, 0.2);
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
          <p class="ks-subtitle">शेतकऱ्यांसाठी डॅशबोर्ड • पीक डॉक्टर, बाजार व GPS हवामान</p>
        </div>
      </div>
      <button type="button" id="plusMenuToggleBtn" class="ks-btn ks-btn-secondary" style="flex:0 0 auto;padding:7px 10px;font-size:12px;">
        + पर्याय
      </button>
    </header>

    <div class="ks-dash-grid" aria-label="त्वरित विभाग">
      <button type="button" id="tile-home" class="ks-dash-tile active" data-view="home">
        <div class="ks-dash-tile-title">🩺 पीक डॉक्टर व सल्ला</div>
        <div class="ks-dash-tile-sub">रोग/कीड, फोटो, माइक व चॅट</div>
      </button>
      <button type="button" id="tile-crops" class="ks-dash-tile" data-view="crops">
        <div class="ks-dash-tile-title">📊 पिके व बाजारभाव</div>
        <div class="ks-dash-tile-sub">प्रतवारी, पॅकिंग व मार्केट</div>
      </button>
      <button type="button" id="tile-weather" class="ks-dash-tile" data-view="weather">
        <div class="ks-dash-tile-title">🌤️ लाइव्ह GPS हवामान</div>
        <div class="ks-dash-tile-sub">Open-Meteo प्रत्यक्ष अंदाज</div>
      </button>
      <button type="button" id="tile-survey" class="ks-dash-tile" data-view="survey">
        <div class="ks-dash-tile-title">📐 जमीन मोजणी व नोंदी</div>
        <div class="ks-dash-tile-sub">SQLite शेती नोंदी</div>
      </button>
    </div>

    <section id="screen-home" class="ks-card">
      <h2 class="ks-section-title">नमस्कार शेतकरी — पीक डॉक्टर व सल्ला</h2>
      <p class="ks-muted">पिकांचे रोग/किडी/डाग/कमतरता, खत-पाणी, हवामान किंवा बाजारभावाबद्दल विचारा.</p>

      <textarea
        id="questionInput"
        class="ks-input ks-textarea"
        placeholder="उदा. द्राक्ष पानांवर डाग पडले आहेत, काय करावे? किंवा खत व पाणी नियोजन कसे असावे?"
      ></textarea>

      <div class="ks-btn-row">
        <button type="button" id="askBtn" class="ks-btn ks-btn-primary">विचारा</button>
        <button type="button" id="micBtn" class="ks-btn ks-btn-mic">🎤 माइक</button>
        <button type="button" id="stopMicBtn" class="ks-btn ks-btn-secondary" style="display:none;background:#7f1d1d;color:#fecaca;">⏹ स्टॉप</button>
      </div>

      <div class="ks-btn-row">
        <button type="button" id="galleryUploadBtn" class="ks-btn ks-btn-secondary">🖼️ फोटो अपलोड करा</button>
        <button type="button" id="cameraCaptureBtn" class="ks-btn ks-btn-secondary">📷 कॅमेरा फोटो</button>
      </div>

      <input type="file" id="photoInput" accept="image/jpeg,image/png,image/webp" style="display:none;">
      <input type="file" id="cameraInput" accept="image/jpeg,image/png,image/webp" capture="environment" style="display:none;">
      <input type="file" id="driveInput" accept="image/jpeg,image/png,image/webp" style="display:none;">

      <div id="voiceStatus" class="ks-muted">माइक तयार आहे. बोलून झाल्यावर 'विचारा' दाबा.</div>

      <div id="photoPreviewWrap" class="ks-preview-wrap">
        <img id="photoPreviewImg" alt="निवडलेला फोटो">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#94a3b8;">
          <span id="photoFileName">फोटो निवडला</span>
          <button type="button" id="clearPhotoBtn" style="background:none;border:none;color:#fca5a5;cursor:pointer;font-weight:700;">काढा</button>
        </div>
      </div>

      <div class="ks-btn-row">
        <button type="button" id="speakAnswerBtn" class="ks-btn ks-btn-secondary">🔊 उत्तर ऐका</button>
        <button type="button" id="stopSpeechBtn" class="ks-btn ks-btn-secondary">⏹ आवाज बंद</button>
      </div>

      <div id="answerBox" class="ks-answer-box">
        येथे पीक सल्ला, रोग/कीड मार्गदर्शन, खत-पाणी, हवामान आणि बाजारभाव माहिती दिसेल. (औषध/खत वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.)
      </div>

      <div style="margin-top:12px;">
        <div class="ks-muted">एकच कायमस्वरूपी चॅट धागा</div>
        <div id="chatThreadBox" class="ks-thread-list"></div>
      </div>
    </section>

    <section id="screen-crops" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">पिके, प्रतवारी व बाजारभाव मार्गदर्शिका</h2>
      <p class="ks-muted">पीक निवडा — निवडलेले पीक खालच्या टास्कबारमध्ये दिसेल.</p>

      <div id="cropButtonsGrid" class="ks-grid-2"></div>
      <div id="cropGuidanceBox" class="ks-info-box"></div>

      <div class="ks-btn-row">
        <button type="button" id="liveMarketBtn" class="ks-btn ks-btn-primary">🌐 लाइव्ह API बाजारभाव तपासा</button>
        <button type="button" id="askCropMarketBtn" class="ks-btn ks-btn-secondary">सविस्तर विक्री सल्ला विचारा</button>
        <button type="button" id="speakCropBtn" class="ks-btn ks-btn-secondary">🔊 माहिती ऐका</button>
      </div>
      <div id="liveMarketApiBox" class="ks-info-box" style="display:none;"></div>
    </section>

    <section id="screen-weather" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">लाइव्ह GPS हवामान व फवारणी सल्ला</h2>
      <p class="ks-muted">तुमच्या प्रत्यक्ष GPS ठिकाणानुसार Open-Meteo वरून ताजी हवामान माहिती घेतली जाते.</p>

      <div class="ks-btn-row">
        <button type="button" id="detectWeatherBtn" class="ks-btn ks-btn-primary">📍 लाइव्ह GPS हवामान तपासा</button>
        <button type="button" id="speakWeatherBtn" class="ks-btn ks-btn-secondary">🔊 हवामान ऐका</button>
      </div>

      <div id="weatherInfoBox" class="ks-info-box">
        लाइव्ह GPS हवामान तपासण्यासाठी वरील बटणावर क्लिक करा.
      </div>
    </section>

    <section id="screen-survey" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">जमीन मोजणी व शेती नोंदी</h2>
      <p class="ks-muted">क्षेत्र, ठिकाण व पिकाची स्थिती नोंदवा — नोंदी SQLite मध्ये सेव्ह राहतील.</p>

      <input id="surveyLocation" class="ks-input" type="text" placeholder="ठिकाण / गाव / तालुका">
      <input id="surveyArea" class="ks-input" type="text" placeholder="क्षेत्र (उदा. 1.5 एकर किंवा 60 गुंठे)">
      <select id="surveyType" class="ks-select">
        <option value="पिकाची स्थिती नोंद">पिकाची स्थिती नोंद</option>
        <option value="जमीन मोजणी नोंद">जमीन मोजणी नोंद</option>
        <option value="खत / पाणी / फवारणी नोंद">खत / पाणी / फवारणी नोंद</option>
      </select>
      <textarea id="surveyNotes" class="ks-input ks-textarea" placeholder="आजची स्थिती, मोजणी तपशील किंवा पुढील नियोजन लिहा..."></textarea>

      <div class="ks-btn-row">
        <button type="button" id="saveSurveyBtn" class="ks-btn ks-btn-primary">नोंद सेव्ह करा</button>
        <button type="button" id="refreshLogsBtn" class="ks-btn ks-btn-secondary">नोंदी रिफ्रेश करा</button>
      </div>

      <div id="surveyStatus" class="ks-muted"></div>
      <div id="surveyLogsList" class="ks-info-box">कोणतीही नोंद अद्याप लोड केलेली नाही.</div>
    </section>

    <section id="screen-plan" class="ks-card" style="display:none;">
      <h2 class="ks-section-title">खत, पाणी, काढणी व साठवणूक मार्गदर्शन</h2>
      <div id="planGuidanceBox" class="ks-info-box">
        • खत व पाणी: पिकाची वाढ, जमिनीचा प्रकार आणि हवामानानुसार टप्प्याटप्प्याने नियोजन करा; वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.
        • काढणी व साठवणूक: योग्य पक्वतेवर काढणी करून स्वच्छता, प्रतवारी आणि ओलावा/तापमान नियंत्रण राखा.
        • बाजारभाव: प्रत्यक्ष दर रोज बदलतात; विक्रीपूर्वी जवळच्या मार्केटमधील आवक व खरेदीदारांची खात्री करा.
      </div>
      <button type="button" id="speakPlanBtn" class="ks-btn ks-btn-secondary">🔊 मार्गदर्शन ऐका</button>
    </section>
  </div>

  <div id="plusMenuSheet" class="ks-plus-sheet">
    <div class="ks-sheet-grid">
      <button type="button" id="sheetGalleryBtn" class="ks-btn ks-btn-secondary">🖼️ गॅलरी</button>
      <button type="button" id="sheetCameraBtn" class="ks-btn ks-btn-secondary">📷 कॅमेरा</button>
      <button type="button" id="sheetDriveBtn" class="ks-btn ks-btn-secondary">☁️ ड्राइव्ह</button>
    </div>
  </div>

  <nav class="ks-taskbar" aria-label="मुख्य नेव्हिगेशन">
    <button type="button" id="tab-home" class="ks-tab-btn active" data-view="home">
      <span>🩺 मुख्य/डॉक्टर</span>
      <span class="ks-tab-sub">सल्ला</span>
    </button>
    <button type="button" id="tab-crops" class="ks-tab-btn" data-view="crops">
      <span>🌱 पिके</span>
      <span id="navSelectedCropLabel" class="ks-tab-sub">द्राक्ष</span>
    </button>
    <button type="button" id="tab-weather" class="ks-tab-btn" data-view="weather">
      <span>🌤️ हवामान</span>
      <span class="ks-tab-sub">GPS</span>
    </button>
    <button type="button" id="tab-survey" class="ks-tab-btn" data-view="survey">
      <span>📐 मोजणी/नोंदी</span>
      <span class="ks-tab-sub">SQLite</span>
    </button>
    <button type="button" id="tab-plan" class="ks-tab-btn" data-view="plan">
      <span>📦 नियोजन</span>
      <span class="ks-tab-sub">विक्री</span>
    </button>
  </nav>

  <script>
    const STORAGE_KEYS = {
      thread: "kisan_sathi_live_thread_v1",
      crop: "kisan_sathi_live_crop_v1",
      location: "kisan_sathi_live_location_v1",
      weather: "kisan_sathi_live_weather_v1"
    };

    const CROPS_DATA = [
      { name: "द्राक्ष (Grapes)", icon: "🍇", markets: "नाशिक, पिंपळगाव बसवंत, लासलगाव, सांगली, तासगाव, सोलापूर", grading: "एकसारखा मणी आकार, घडाचा दर्जा, मजबूत हिरवा देठ व पॅकिंग/वजन नियोजन.", advice: "प्रत्यक्ष दर रोज बदलतात; दर्जा व मार्केट/निर्यात निकषानुसार विक्री नियोजन करा. लेबल व तज्ज्ञांचा सल्ला घ्या." },
      { name: "टोमॅटो (Tomato)", icon: "🍅", markets: "नारायणगाव, जुन्नर, पुणे, नाशिक, कोल्हापूर, नागपूर", grading: "कडकपणा, रंग व आकारानुसार प्रतवारी; क्रेटमध्ये योग्य पॅकिंग.", advice: "आवक व मागणीप्रमाणे दर बदलतात; क्रेटमध्ये दाटीवाटी टाळा." },
      { name: "कांदा (Onion)", icon: "🧅", markets: "लासलगाव, पिंपळगाव बसवंत, उमराणे, चांदवड, पुणे, सोलापूर", grading: "आकार, रंग, सुकलेली मान आणि कुज/डाग नसलेला माल.", advice: "काढणीनंतर नीट सुकवून साठवणूक किंवा विक्रीचा निर्णय घ्या." },
      { name: "सोयाबीन (Soybean)", icon: "🫘", markets: "लातूर, अकोला, वाशीम, अमरावती, छत्रपती संभाजीनगर, नांदेड", grading: "योग्य ओलावा, स्वच्छ चाळणी आणि कमी डाग/काळे दाणे.", advice: "मळणी व सुकवणीनंतर जवळच्या APMC दरांचा आढावा घ्या." },
      { name: "कापूस (Cotton)", icon: "☁️", markets: "अकोला, यवतमाळ, जळगाव, धुळे, परभणी, जालना, वर्धा", grading: "स्वच्छ, कोरडा, कचरा/ओलावा नसलेला पांढरा कापूस.", advice: "वेगवेगळ्या प्रतीचा कापूस न मिसळता स्वच्छ साठवा." },
      { name: "हरभरा (Gram)", icon: "🟡", markets: "लातूर, अकोला, जळगाव, अमरावती, बीड, अहिल्यानगर", grading: "एकसारखा दाणा, कीडमुक्त आणि योग्य प्रकारे वाळवलेला माल.", advice: "साठवणुकीत कीड नियंत्रण व बाजारातील आवक तपासून विक्री करा." },
      { name: "तूर (Tur)", icon: "🌾", markets: "लातूर, अकोला, वाशीम, अमरावती, धाराशिव, बुलढाणा", grading: "भरलेले दाणे, कमी ओलावा आणि स्वच्छ प्रतवारी.", advice: "दाणे नीट वाळवून पोती बंद करा व मार्केट दर तपासा." },
      { name: "मका (Maize)", icon: "🌽", markets: "जळगाव, धुळे, छत्रपती संभाजीनगर, सांगली, कोल्हापूर", grading: "कमी ओलावा व बुरशी/डाग नसलेले दाणे.", advice: "पुरेसा वाळवल्याशिवाय साठवणूक करू नका." },
      { name: "ऊस (Sugarcane)", icon: "🎋", markets: "कोल्हापूर, सांगली, सातारा, पुणे, अहिल्यानगर, सोलापूर", grading: "पक्वता, स्वच्छ तोडणी व नोंदणीकृत कारखाना नियोजन.", advice: "गट नोंद व वाहतुकीचे अंतर लक्षात घेऊन नियोजन करा." },
      { name: "डाळिंब (Pomegranate)", icon: "🍎", markets: "सांगोला, सोलापूर, पंढरपूर, अहिल्यानगर, नाशिक", grading: "रंग, गोडी, आकार व डाग/क्रॅकिंग नसलेली प्रतवारी.", advice: "प्रतवारीप्रमाणे क्रेट/बॉक्स पॅकिंग व वाहतूक काळजीपूर्वक करा." },
      { name: "संत्रा / मोसंबी (Citrus)", icon: "🍊", markets: "नागपूर, अमरावती, छत्रपती संभाजीनगर, जालना, अहिल्यानगर", grading: "आकार, रसाचे प्रमाण आणि सालीचा दर्जा.", advice: "पक्वता व हंगामी मागणी तपासून तोडणी नियोजन करा." },
      { name: "केळी (Banana)", icon: "🍌", markets: "जळगाव, सोलापूर, नांदेड, हिंगोली व होलसेल मंड्या", grading: "फणी/बोटांचा आकार, देठ मजबुती आणि पॅकिंग.", advice: "वाहतुकीदरम्यान खरचटणे टाळण्यासाठी काळजी घ्या." },
      { name: "लिंबू (Lemon)", icon: "🍋", markets: "सोलापूर, पुणे, नाशिक, अकोला", grading: "निरोगी साल, रसाचे प्रमाण आणि एकसारखा आकार.", advice: "ताजी तोडणी आणि प्रतवारी करून बाजाराचा आढावा घ्या." }
    ];

    const APP_STATE = {
      activeView: "home",
      selectedPhotoDataUrl: "",
      selectedPhotoName: "",
      recognition: null,
      isListening: false,
      latestWeatherText: localStorage.getItem(STORAGE_KEYS.weather) || "लाइव्ह GPS हवामान तपासण्यासाठी वरील बटणावर क्लिक करा."
    };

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

    function showView(screenKey) {
      APP_STATE.activeView = screenKey;
      const screens = ["home", "crops", "weather", "survey", "plan"];
      screens.forEach((k) => {
        const sec = document.getElementById("screen-" + k);
        const tab = document.getElementById("tab-" + k);
        const tile = document.getElementById("tile-" + k);
        if (sec) sec.style.display = k === screenKey ? "block" : "none";
        if (tab) tab.classList.toggle("active", k === screenKey);
        if (tile) tile.classList.toggle("active", k === screenKey);
      });
      const sheet = document.getElementById("plusMenuSheet");
      if (sheet) sheet.style.display = "none";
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

    function triggerPicker(inputId) {
      const el = document.getElementById(inputId);
      if (el) el.click();
    }

    function handlePhotoSelected(event) {
      const file = event.target.files && event.target.files[0];
      if (!file) return;
      if (file.size > 3 * 1024 * 1024) {
        const ansBox = document.getElementById("answerBox");
        if (ansBox) ansBox.textContent = "कृपया 3 MB पेक्षा लहान फोटो निवडा.";
        return;
      }
      APP_STATE.selectedPhotoName = file.name || "फाइल";
      const reader = new FileReader();
      reader.onload = function(e) {
        APP_STATE.selectedPhotoDataUrl = e.target.result || "";
        const wrap = document.getElementById("photoPreviewWrap");
        const img = document.getElementById("photoPreviewImg");
        const label = document.getElementById("photoFileName");
        if (label) label.textContent = APP_STATE.selectedPhotoName;
        if (img && APP_STATE.selectedPhotoDataUrl.startsWith("data:image/")) {
          img.src = APP_STATE.selectedPhotoDataUrl;
          img.style.display = "block";
        }
        if (wrap) wrap.style.display = "block";
      };
      reader.readAsDataURL(file);
    }

    function clearSelectedPhoto() {
      APP_STATE.selectedPhotoDataUrl = "";
      APP_STATE.selectedPhotoName = "";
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
        if (APP_STATE.isListening) {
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
      if (APP_STATE.isListening) {
        stopVoiceInput();
        return;
      }
      if (!APP_STATE.recognition) APP_STATE.recognition = initVoiceRecognition();
      if (!APP_STATE.recognition) {
        const st = document.getElementById("voiceStatus");
        if (st) st.textContent = "या ब्राउझरमध्ये व्हॉइस माइक उपलब्ध नाही; कृपया प्रश्न टाइप करा.";
        return;
      }
      APP_STATE.isListening = true;
      setMicUiState(true);
      try { APP_STATE.recognition.start(); } catch (e) {}
    }

    function stopVoiceInput() {
      APP_STATE.isListening = false;
      setMicUiState(false);
      if (APP_STATE.recognition) {
        try { APP_STATE.recognition.stop(); } catch (e) {}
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
      const askBtn = document.getElementById("askBtn");
      const question = (typeof customQuestion === "string" ? customQuestion : (qBox ? qBox.value : "")).trim();

      if (!question && !APP_STATE.selectedPhotoDataUrl) {
        if (ansBox) ansBox.textContent = "कृपया प्रश्न लिहा/बोला किंवा फोटो निवडा.";
        return;
      }

      const finalQuestion = question || "या फोटोतील पिकाची स्थिती, संभाव्य रोग/कीड/कमतरता आणि पुढील मार्गदर्शन सांगा.";
      const cropName = getSelectedCrop();
      const locationLabel = localStorage.getItem(STORAGE_KEYS.location) || "";
      const weatherCache = localStorage.getItem(STORAGE_KEYS.weather) || "";
      const thread = readStorage(STORAGE_KEYS.thread, []).slice(-6);

      if (ansBox) ansBox.textContent = "उत्तर तयार होत आहे...";
      if (askBtn) askBtn.disabled = true;

      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: finalQuestion,
            crop_name: cropName,
            location_label: locationLabel,
            weather_summary: weatherCache,
            image_data_url: APP_STATE.selectedPhotoDataUrl,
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
      } finally {
        if (askBtn) askBtn.disabled = false;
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

    function renderCropsSection() {
      const grid = document.getElementById("cropButtonsGrid");
      const box = document.getElementById("cropGuidanceBox");
      const activeName = getSelectedCrop();
      const activeObj = CROPS_DATA.find((c) => c.name === activeName) || CROPS_DATA[0];

      if (grid) {
        grid.innerHTML = "";
        CROPS_DATA.forEach((c) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "ks-crop-btn" + (c.name === activeObj.name ? " active" : "");
          btn.innerHTML = `<span>${c.icon}</span><span>${c.name}</span>`;
          btn.addEventListener("click", () => setSelectedCrop(c.name));
          grid.appendChild(btn);
        });
      }

      if (box) {
        box.textContent =
          `निवडलेले पीक: ${activeObj.name}\n` +
          `प्रमुख बाजार: ${activeObj.markets}\n` +
          `प्रतवारी व पॅकिंग: ${activeObj.grading}\n` +
          `विक्री व दर मार्गदर्शक: ${activeObj.advice}`;
      }
    }

    async function fetchLiveMarketFromServer() {
      const apiBox = document.getElementById("liveMarketApiBox");
      if (!apiBox) return;
      apiBox.style.display = "block";
      apiBox.textContent = "लाइव्ह बाजारभाव API तपासून पाहत आहे...";
      const cropName = getSelectedCrop().split(" ")[0];
      try {
        const res = await fetch(`/api/market?crop=${encodeURIComponent(cropName)}`);
        const data = await res.json();
        if (data.live && Array.isArray(data.records) && data.records.length) {
          const lines = data.records.slice(0, 6).map((r) => {
            const mkt = r.market || r.Market || "-";
            const mod = r.modal_price || r.Modal_Price || r.modal || "-";
            const comm = r.commodity || r.Commodity || cropName;
            return `• ${comm} (${mkt}): किमान ${r.min_price || r.Min_Price || "-"} / कमाल ${r.max_price || r.Max_Price || "-"} / सरासरी ₹${mod}`;
          });
          apiBox.textContent = `${data.message}\n` + lines.join("\n");
        } else {
          apiBox.textContent = data.message || "लाइव्ह बाजारभाव डेटा उपलब्ध नाही.";
        }
      } catch (e) {
        apiBox.textContent = "बाजारभाव API तपासताना अडचण आली.";
      }
    }

    async function detectLiveLocation() {
      const box = document.getElementById("weatherInfoBox");
      if (!("geolocation" in navigator)) {
        APP_STATE.latestWeatherText = "या डिव्हाइसवर GPS उपलब्ध नाही.";
        if (box) box.textContent = APP_STATE.latestWeatherText;
        return;
      }
      if (box) box.textContent = "लाइव्ह GPS लोकेशन आणि हवामान तपासत आहे...";

      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          try {
            const lat = pos.coords.latitude.toFixed(4);
            const lon = pos.coords.longitude.toFixed(4);
            const wUrl = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto`;
            const gUrl = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lon}&accept-language=mr,en`;

            const [wRes, gRes] = await Promise.all([
              fetch(wUrl),
              fetch(gUrl).catch(() => null)
            ]);
            const w = await wRes.json();
            let placeLabel = `GPS (${lat}, ${lon})`;
            if (gRes && gRes.ok) {
              try {
                const g = await gRes.json();
                const a = g.address || {};
                const parts = [a.village || a.town || a.city || a.suburb, a.county, a.state].filter(Boolean);
                if (parts.length) placeLabel = `${parts.join(", ")} (${lat}, ${lon})`;
              } catch (e) {}
            }

            const cur = w.current || {};
            const daily = w.daily || {};
            const rainProb = (daily.precipitation_probability_max && daily.precipitation_probability_max[0]) ?? 0;
            const windSpeed = cur.wind_speed_10m ?? 0;
            const sprayNote = (rainProb >= 50 || windSpeed >= 18)
              ? "सध्या पावसाची शक्यता किंवा वाऱ्याचा वेग जास्त असल्याने फवारणी टाळा/पुढे ढकला; लेबल व तज्ज्ञांचा सल्ला घ्या."
              : "हवामानाचा अंदाज तपासूनच फवारणी व पाणी नियोजन करा; लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.";

            localStorage.setItem(STORAGE_KEYS.location, placeLabel);
            const sLoc = document.getElementById("surveyLocation");
            if (sLoc && !sLoc.value.trim()) sLoc.value = placeLabel;

            APP_STATE.latestWeatherText =
              `ठिकाण: ${placeLabel}\n` +
              `तापमान: ${cur.temperature_2m ?? "-"}°C (कमाल/किमान: ${(daily.temperature_2m_max && daily.temperature_2m_max[0]) ?? "-"}° / ${(daily.temperature_2m_min && daily.temperature_2m_min[0]) ?? "-"}°C)\n` +
              `आर्द्रता: ${cur.relative_humidity_2m ?? "-"}% | पाऊस शक्यता: ${rainProb}% | वारा: ${windSpeed} km/h\n` +
              `फवारणी सल्ला: ${sprayNote}`;

            localStorage.setItem(STORAGE_KEYS.weather, APP_STATE.latestWeatherText);
            if (box) box.textContent = APP_STATE.latestWeatherText;
          } catch (e) {
            APP_STATE.latestWeatherText = "हवामान डेटा मिळवण्यात अडचण आली; कृपया पुन्हा प्रयत्न करा.";
            if (box) box.textContent = APP_STATE.latestWeatherText;
          }
        },
        () => {
          APP_STATE.latestWeatherText = "कृपया ब्राउझर किंवा फोनमध्ये GPS / Location परवानगी (Allow) द्या.";
          if (box) box.textContent = APP_STATE.latestWeatherText;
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

    function bindAllEvents() {
      document.querySelectorAll("[data-view]").forEach((el) => {
        el.addEventListener("click", () => {
          const targetView = el.getAttribute("data-view");
          if (targetView) showView(targetView);
        });
      });

      document.getElementById("plusMenuToggleBtn")?.addEventListener("click", togglePlusMenu);
      document.getElementById("sheetGalleryBtn")?.addEventListener("click", () => { togglePlusMenu(); triggerPicker("photoInput"); });
      document.getElementById("sheetCameraBtn")?.addEventListener("click", () => { togglePlusMenu(); triggerPicker("cameraInput"); });
      document.getElementById("sheetDriveBtn")?.addEventListener("click", () => { togglePlusMenu(); triggerPicker("driveInput"); });

      document.getElementById("galleryUploadBtn")?.addEventListener("click", () => triggerPicker("photoInput"));
      document.getElementById("cameraCaptureBtn")?.addEventListener("click", () => triggerPicker("cameraInput"));
      document.getElementById("photoInput")?.addEventListener("change", handlePhotoSelected);
      document.getElementById("cameraInput")?.addEventListener("change", handlePhotoSelected);
      document.getElementById("driveInput")?.addEventListener("change", handlePhotoSelected);
      document.getElementById("clearPhotoBtn")?.addEventListener("click", clearSelectedPhoto);

      document.getElementById("askBtn")?.addEventListener("click", () => askAssistant());
      document.getElementById("micBtn")?.addEventListener("click", toggleVoiceInput);
      document.getElementById("stopMicBtn")?.addEventListener("click", stopVoiceInput);

      document.getElementById("speakAnswerBtn")?.addEventListener("click", () => {
        speakText(document.getElementById("answerBox")?.innerText || "");
      });
      document.getElementById("stopSpeechBtn")?.addEventListener("click", stopSpeech);

      document.getElementById("liveMarketBtn")?.addEventListener("click", fetchLiveMarketFromServer);
      document.getElementById("askCropMarketBtn")?.addEventListener("click", () => {
        const cropName = getSelectedCrop();
        showView("home");
        askAssistant(`${cropName} या पिकाचा बाजारभाव, प्रतवारी, पॅकिंग आणि विक्री नियोजनाबद्दल सविस्तर मार्गदर्शन द्या.`);
      });
      document.getElementById("speakCropBtn")?.addEventListener("click", () => {
        speakText(document.getElementById("cropGuidanceBox")?.innerText || "");
      });

      document.getElementById("detectWeatherBtn")?.addEventListener("click", detectLiveLocation);
      document.getElementById("speakWeatherBtn")?.addEventListener("click", () => speakText(APP_STATE.latestWeatherText));

      document.getElementById("saveSurveyBtn")?.addEventListener("click", saveSurveyData);
      document.getElementById("refreshLogsBtn")?.addEventListener("click", loadSurveyLogs);

      document.getElementById("speakPlanBtn")?.addEventListener("click", () => {
        speakText(document.getElementById("planGuidanceBox")?.innerText || "");
      });
    }

    document.addEventListener("DOMContentLoaded", () => {
      bindAllEvents();
      updateCropNavbarLabel();
      renderCropsSection();
      renderChatThread();
      const wBox = document.getElementById("weatherInfoBox");
      if (wBox && APP_STATE.latestWeatherText) {
        wBox.textContent = APP_STATE.latestWeatherText;
      }
    });
  </script>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    return make_response(render_template_string(HTML_TEMPLATE))


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "service": "kisan-sathi"})


@app.route("/api/market", methods=["GET"])
def api_market():
    crop_q = str(request.args.get("crop") or "").strip()[:80]
    info = fetch_live_market_rates(crop_q)
    return jsonify({"ok": True, **info})


@app.route("/api/ask", methods=["POST"])
def api_ask():
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return jsonify({"ok": False, "answer": "अवैध विनंती."}), 400

    question = str(body.get("question") or "").strip()[:2000]
    crop_name = str(body.get("crop_name") or "").strip()[:120]
    location_label = str(body.get("location_label") or "").strip()[:180]
    weather_summary = str(body.get("weather_summary") or "").strip()[:500]
    image_data_url = str(body.get("image_data_url") or "").strip()
    history = body.get("history") if isinstance(body.get("history"), list) else []

    ok_img, mime_type, clean_b64 = validate_image_data_url(image_data_url)
    if not ok_img:
        return jsonify({"ok": False, "answer": clean_b64}), 400

    if not question and not clean_b64:
        return jsonify({"ok": False, "answer": "कृपया प्रश्न लिहा/बोला किंवा फोटो पाठवा."}), 400

    answer, source = call_gemini_marathi(
        question=question or "या फोटोतील पिकाची स्थिती व मार्गदर्शन सांगा.",
        crop_name=crop_name,
        location_label=location_label,
        weather_summary=weather_summary,
        history=history,
        mime_type=mime_type,
        clean_b64=clean_b64,
    )
    return jsonify({"ok": True, "answer": answer, "source": source})


@app.route("/api/logs", methods=["GET", "POST"])
def api_logs():
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify({"ok": False, "error": "अवैध डेटा."}), 400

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
