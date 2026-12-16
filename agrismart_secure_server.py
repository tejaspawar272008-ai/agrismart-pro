import base64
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
        "ओनर", "मालक", "निर्माता", "बनवलं", "बनवणारा", "कोणी बनवलं",
        "कोण आहे", "कोण तयार केलं", "डेव्हलपर", "owner", "creator",
        "maker", "developer", "who made", "who built", "who owns"
    ]
    return any(k in q or k in ql for k in owner_keys)


def _parse_data_url(image_data_url: str):
    if not image_data_url or not isinstance(image_data_url, str):
        return None, None
    s = image_data_url.strip()
    if s.startswith("data:") and ";base64," in s:
        header, b64_part = s.split(";base64,", 1)
        mime = header[5:].strip() or "image/jpeg"
        return mime, b64_part.strip()
    return "image/jpeg", s


def call_gemini_api(query: str, crop_name: str = "", acres: float = 1.0, loc_name: str = "", image_data_url: str = "") -> str:
    if not GEMINI_API_KEY:
        print("[GEMINI ERR] GEMINI_API_KEY is empty in environment")
        return ""
    prompt = (
        "तू 'किसान साथी' या मराठी शेती ॲपचा सहाय्यक आहेस. "
        "निर्मात्याचे व ओनरचे नाव 'तेजस पवार' आहे. "
        "वापरकर्त्याने विचारलेल्या प्रश्नाचे अचूक, सविस्तर आणि स्पष्ट उत्तर मराठीत दे. "
        "फोटो दिला असल्यास पिकाची/पानाची/जमिनीची स्थिती नीट तपासून मराठीत सविस्तर सल्ला दे. "
        "औषध/खताबाबत लेबल व कृषी तज्ज्ञांच्या सल्ल्याचा उल्लेख कर. "
        f"सध्याचे पीक: {crop_name or 'निवडलेले पीक'}, क्षेत्र: {acres} एकर, लोकेशन: {loc_name or 'पालखेड / दिंडोरी, नाशिक'}. "
        f"प्रश्न: {query or 'फोटो तपासून सविस्तर मार्गदर्शन करा.'}"
    )
    parts = [{"text": prompt}]
    mime, b64_data = _parse_data_url(image_data_url)
    if mime and b64_data:
        try:
            raw_bytes = base64.b64decode(b64_data, validate=False)
            if 0 < len(raw_bytes) <= 8 * 1024 * 1024:
                parts.append({
                    "inline_data": {
                        "mime_type": mime,
                        "data": base64.b64encode(raw_bytes).decode("ascii")
                    }
                })
            else:
                print(f"[GEMINI WARN] Image size out of range: {len(raw_bytes)} bytes")
        except Exception as img_err:
            print(f"[GEMINI IMG ERR] {img_err}")

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    )
    payload = {"contents": [{"parts": parts}]}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            if cands:
                out_parts = (cands[0].get("content") or {}).get("parts") or []
                texts = [p.get("text", "") for p in out_parts if p.get("text")]
                res = "\n".join(texts).strip()
                if res:
                    return res
            print(f"[GEMINI EMPTY] Response without text: {str(data)[:300]}")
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        print(f"[GEMINI HTTP ERR] {e.code} {e.reason} -> {err_body}")
    except Exception as e:
        print(f"[GEMINI ERR] {type(e).__name__}: {e}")
    return ""


def smart_assistant_reply(query: str, crop_name: str = "", acres: float = 1.0, loc_name: str = "", image_data_url: str = "") -> str:
    q = (query or "").strip()
    ql = q.lower()
    place = (loc_name or "पालखेड / दिंडोरी, नाशिक").strip()
    active_crop = (crop_name or "द्राक्ष").strip()

    if is_owner_query(q):
        return (
            "या 'किसान साथी' ॲपचे निर्माते आणि ओनर तेजस पवार आहेत. "
            "शेतकऱ्यांच्या सोयीसाठी पिकांची निवड, पिकाची सविस्तर माहिती, जमीन मोजणी "
            "आणि लोकेशननुसार हवामान व फवारणी मार्गदर्शन सुलभ व्हावे म्हणून तेजस पवार यांनी हे ॲप तयार केले आहे."
        )

    gemini_ans = call_gemini_api(q, crop_name=active_crop, acres=acres, loc_name=place, image_data_url=image_data_url)
    if gemini_ans:
        return gemini_ans

    if not GEMINI_API_KEY and image_data_url:
        return (
            f"तुम्ही पाठवलेला फोटो प्राप्त झाला आहे ({active_crop}, {acres} एकर, {place}). "
            "लाइव्ह Gemini फोटो-विश्लेषणासाठी सर्व्हरच्या Environment मध्ये GEMINI_API_KEY सेट करा. "
            "सध्याच्या माहितीसाठी: रोग, डाग किंवा किडीची लक्षणे असल्यास औषध/खताचा वापर नेहमी लेबल व कृषी तज्ज्ञांच्या सल्ल्यानेच करा."
        )

    if "खासियत" in q or "फायदे" in q or "वैशिष्ट्य" in q or "काय करतं" in q or "feature" in ql:
        return (
            "'किसान साथी' ॲपमध्ये होम पेजवर 'पीक निवडा' पर्याय आहे. "
            "तुम्ही निवडलेले पीक खालच्या टास्क बारमध्ये जोडले जाते आणि त्यावर क्लिक केल्यावर त्या पिकाची सविस्तर माहिती, "
            "पाणी व खत/पावडर नियोजन आणि त्या पिकाबद्दल प्रश्न विचारण्याची सुविधा मिळते."
        )

    crops_known = [
        "द्राक्ष", "फ्लॉवर", "कांदा", "टोमॅटो", "गहू", "ज्वारी",
        "बाजरी", "मका", "सोयाबीन", "कपाशी", "हरभरा", "ऊस", "भुईमूग"
    ]
    for c in crops_known:
        if c in q:
            water_l = round(175 * max(acres, 0.1))
            return (
                f"{c} पिकाबद्दल सविस्तर माहिती ({acres} एकर, {place}): "
                f"अंदाजे {water_l} लिटर स्वच्छ पाण्याचे नियोजन ठेवा. "
                "पावडर, बुरशीनाशक, कीटकनाशक किंवा खत वापरण्यापूर्वी लेबलवरील सूचना व कृषी तज्ज्ञांचा सल्ला घ्या. "
                "सकाळी किंवा संध्याकाळी शांत वाऱ्यात फवारणी करा आणि पिकाच्या अवस्थेनुसार पाणी व अन्नद्रव्ये द्या."
            )

    if "हवामान" in q or "पाऊस" in q or "ऊन्ह" in q or "वारा" in q or "weather" in ql:
        return (
            f"{place} व तुमच्या लोकेशननुसार हवामान व फवारणी मार्गदर्शन: "
            "सकाळी ७ ते १० किंवा संध्याकाळी ४ नंतर शांत वाऱ्याची वेळ फवारणीसाठी योग्य मानली जाते. "
            "कडक उन्हात, जोरदार वाऱ्यात किंवा पावसाची शक्यता असताना फवारणी टाळावी."
        )

    if "जमीन" in q or "मोजणी" in q or "गट" in q or "सातबारा" in q or "गुंठा" in q or "land" in ql:
        gunthas = round(acres * 40.0, 2)
        return (
            f"जमीन मोजणी ({acres} एकर = अंदाजे {gunthas} गुंठे): "
            "जमीन मोजणी विभागात नाव, गाव, गट नंबर आणि क्षेत्र नोंदवून नकाशावर तपासता येते. "
            "अधिकृत सातबारा/मोजणी कागदपत्रांशी ताडून नोंद सेव्ह करावी."
        )

    return (
        f"'{active_crop}' पिकाच्या संदर्भात '{q}' या प्रश्नाचे उत्तर: "
        f"सध्या {acres} एकर क्षेत्रासाठी पिकाची अवस्था आणि समस्या सांगितल्यास अधिक अचूक मार्गदर्शन देता येईल. "
        "कोणताही औषध/खत डोस नेहमी लेबल व कृषी तज्ज्ञांच्या सल्ल्यानेच वापरा."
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

        .photo-controls {
            margin-top: 10px;
            display: flex;
            gap: 8px;
            align-items: center;
            flex-wrap: wrap;
        }

        .photo-preview-box {
            margin-top: 10px;
            display: none;
            align-items: center;
            gap: 10px;
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 8px;
        }

        .photo-preview-box img {
            width: 72px;
            height: 72px;
            object-fit: cover;
            border-radius: 8px;
            border: 1px solid var(--border);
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

        .crop-detail-panel {
            background: var(--bg-soft);
            border: 1px solid rgba(74, 222, 128, 0.45);
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 14px;
        }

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
        .btn-soft { background: var(--bg-main); color: var(--text-main); border: 1px solid var(--border); padding: 7px 12px; font-size: 12px; }

        #map {
            width: 100%;
            height: 280px;
            border-radius: 12px;
            border: 1px solid var(--border);
            margin-top: 10px;
            background: #132235;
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
            align-items: center;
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
                    <input id="assistantInput" type="text" placeholder="प्रश्न बोला किंवा लिहा (उदा. 'द्राक्ष पानांवर डाग पडले आहेत काय करावे?')" onkeydown="if(event.key==='Enter') askAssistant()" />
                    <button class="btn btn-blue" onclick="askAssistant()">विचारा</button>
                    <button id="micBtn" class="btn btn-amber" onclick="voiceAsk()">🎤 माइक</button>
                </div>

                <div class="photo-controls">
                    <label class="btn btn-soft" style="cursor:pointer;">
                        📷 फोटो अपलोड करा
                        <input id="homePhotoUpload" type="file" accept="image/*" style="display:none;" onchange="handlePhotoFile(this)" />
                    </label>
                    <label class="btn btn-soft" style="cursor:pointer;">
                        📸 कॅमेरा फोटो
                        <input id="homeCameraCapture" type="file" accept="image/*" capture="environment" style="display:none;" onchange="handlePhotoFile(this)" />
                    </label>
                    <button id="clearPhotoBtn" class="btn btn-soft" style="display:none;" onclick="clearAttachedPhoto()">✕ फोटो काढा</button>
                </div>

                <div id="homePhotoPreviewBox" class="photo-preview-box">
                    <img id="homePhotoImg" alt="निवडलेला फोटो" />
                    <div id="homePhotoLabel" style="font-size:12px; color:#86efac;">फोटो जोडला आहे</div>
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
                    <span class="quick-name">पीक निवडा</span>
                    <span class="quick-desc">कोणतेही पीक निवडा व टास्क बारमध्ये जोडलेले पीक तपासा</span>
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
                    <button class="btn btn-blue" style="padding:6px 12px; font-size:12px;" onclick="detectLiveLocation()">📍 GPS लोकेशन</button>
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
                    लोकेशन: पालखेड / दिंडोरी, नाशिक (महाराष्ट्र)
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
                <div class="screen-title">🌱 पीक निवडा</div>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="speaker-mini" onclick="speakCropGuide()">🔊 पिकाची माहिती ऐका</button>
                    <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
                </div>
            </div>

            <div class="crop-grid" id="cropCards">
                <div class="crop-card" onclick="selectCrop('द्राक्ष', this)">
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
                        पीक निवडल्यावर त्याची सविस्तर माहिती येथे दिसेल
                    </div>
                    <button class="speaker-mini" onclick="speakElementText('powderCards')">🔊 माहिती ऐका</button>
                </div>
                <div class="powder-grid" id="powderCards"></div>
            </div>
        </div>
    </section>

    <section id="screen-crop-detail" class="screen">
        <div class="card">
            <div class="top-bar-row">
                <div class="screen-title" id="cropDetailTitle">पिकाची संपूर्ण माहिती</div>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="speaker-mini" onclick="speakElementText('cropDetailContent')">🔊 पूर्ण माहिती ऐका</button>
                    <button class="back-btn" onclick="openScreen('crops')">← पीक निवडा</button>
                    <button class="back-btn" onclick="openScreen('home')">← मुख्य पान</button>
                </div>
            </div>

            <div id="cropDetailContent" class="crop-detail-panel"></div>

            <div class="gemini-bar" style="margin-bottom:0;">
                <div style="font-size:14px; font-weight:700; color:#fde68a; margin-bottom:8px;" id="cropAskHeading">
                    या पिकाविषयी प्रश्न विचारा
                </div>
                <div class="gemini-row">
                    <input id="cropSpecificInput" type="text" placeholder="या पिकाबद्दल प्रश्न बोला किंवा लिहा (उदा. रोग, खत, पाणी, फवारणी)" onkeydown="if(event.key==='Enter') askAboutSelectedCrop()" />
                    <button class="btn btn-blue" onclick="askAboutSelectedCrop()">विचारा</button>
                    <button class="btn btn-amber" onclick="voiceAskForCrop()">🎤 माइक</button>
                </div>
                <div id="cropSpecificReply" class="gemini-reply">निवडलेल्या पिकाविषयी तुम्हाला कोणताही प्रश्न विचारता येईल; उत्तर मजकुरात आणि आवाजात मिळेल.</div>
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
    <div class="taskbar-inner" id="dynamicTaskbar"></div>
</div>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const STORAGE_KEY = "kisan_sathi_saved_surveys_v1";
let currentCrop = "";
let pinnedCrops = [];
let currentLocationLabel = "पालखेड / दिंडोरी, नाशिक";
let currentLat = 20.1450;
let currentLon = 73.7650;
let mapInstance = null;
let mapMarker = null;
let isListening = false;
let attachedPhotoDataUrl = "";

const CROP_ICONS = {
    "द्राक्ष": "🍇", "फ्लॉवर": "🥦", "कांदा": "🧅", "टोमॅटो": "🍅",
    "गहू": "🌾", "ज्वारी": "🌾", "बाजरी": "🌿", "मका": "🌽",
    "सोयाबीन": "🫘", "कपाशी": "☁️", "हरभरा": "🌱", "ऊस": "🎋", "भुईमूग": "🥜"
};

const CROP_GUIDES = {
    "द्राक्ष": {
        season: "ऑक्टोबर छाटणी / एप्रिल छाटणी",
        soilWater: "निचऱ्याची मध्यम ते भारी जमीन; वाढ व घड विकासानुसार ठिबक/पाणी नियोजन ठेवा.",
        waterBase: 190,
        items: [
            { kind: "बुरशीनाशक पावडर / फवारणी नियोजन", note: "डाऊनी व भुरी व्यवस्थापनासाठी लेबल व कृषी तज्ज्ञांच्या सल्ल्याने प्रमाण ठरवा.", water: "१८० ते २०० लिटर पाणी / एकर" },
            { kind: "अन्नद्रव्य व काडी/घड व्यवस्थापन", note: "प्रथम स्वतंत्र भांड्यात घोळून लेबल व तज्ज्ञ सल्ल्यानुसार वापर करा.", water: "१८० ते २०० लिटर पाणी / एकर" }
        ]
    },
    "फ्लॉवर": {
        season: "खरीप / रब्बी / उन्हाळी लागवड",
        soilWater: "सेंद्रिय पदार्थयुक्त सुपीक जमीन; गड्डा भरताना नियमित ओलावा ठेवा, पाणी साचू देऊ नका.",
        waterBase: 165,
        items: [
            { kind: "कीड व अळी नियंत्रण नियोजन", note: "अळी व रसशोषक किडींसाठी डोस लेबल व तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१५० ते १८० लिटर पाणी / एकर" },
            { kind: "गड्डा पोषण व सूक्ष्म अन्नद्रव्य", note: "बोरॉन/कॅल्शियम व खत नियोजन लेबल व कृषी सल्ल्यानुसार करा.", water: "१५० लिटर पाणी / एकर" }
        ]
    },
    "कांदा": {
        season: "खरीप / रांगडा / रब्बी",
        soilWater: "पाण्याचा निचरा होणारी पोयट्याची/मध्यम जमीन; कांदा पोसताना समतोल ओलावा ठेवा.",
        waterBase: 175,
        items: [
            { kind: "करपा व पातीवरील रोग नियोजन", note: "डोस लेबल व कृषी तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१६० ते २०० लिटर पाणी / एकर" },
            { kind: "कांदा फुगवण व अन्नद्रव्य नियोजन", note: "पिकाच्या अवस्थेनुसार लेबल व तज्ज्ञ सल्ल्यानुसार नियोजन करा.", water: "१७० ते १९० लिटर पाणी / एकर" }
        ]
    },
    "टोमॅटो": {
        season: "खरीप / रब्बी / उन्हाळी",
        soilWater: "चांगला निचरा असलेली जमीन; अनियमित पाण्यामुळे फळे तडकणे टाळण्यासाठी नियमित ओलावा ठेवा.",
        waterBase: 175,
        items: [
            { kind: "रसशोषक कीड व रोग व्यवस्थापन", note: "प्रमाण लेबल व तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१६० ते २०० लिटर पाणी / एकर" },
            { kind: "फळधारणा व कॅल्शियम पोषण", note: "लेबल व कृषी तज्ज्ञ सल्ल्यानुसार वापर करा.", water: "१७५ लिटर पाणी / एकर" }
        ]
    },
    "गहू": {
        season: "रब्बी हंगाम (नोव्हेंबर–डिसेंबर पेरणी)",
        soilWater: "मध्यम ते भारी जमीन; मुकुटमुळे फुटण्याच्या व दाणे भरण्याच्या वेळी पाणी अत्यंत महत्त्वाचे.",
        waterBase: 160,
        items: [
            { kind: "मुकुटमुळे व फुटवे नियोजन", note: "खत व औषध मात्रा कृषी तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "ओंबी व दाणे भरणे काळजी", note: "ओलावा कायम ठेवून तज्ज्ञ सल्ल्यानुसार व्यवस्थापन करा.", water: "१६० लिटर पाणी / एकर" }
        ]
    },
    "ज्वारी": {
        season: "खरीप / रब्बी हंगाम",
        soilWater: "मध्यम ते भारी जमीन; निचऱ्याची सोय व पिकाच्या अवस्थेनुसार पाणी नियोजन.",
        waterBase: 160,
        items: [
            { kind: "वाढ व कीड नियंत्रण", note: "औषध व खत प्रमाण लेबल व तज्ज्ञ सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "कणूस व दाणे भरणे", note: "पुरेसा ओलावा ठेवून हंगामानुसार काळजी घ्या.", water: "१६० लिटर पाणी / एकर" }
        ]
    },
    "बाजरी": {
        season: "खरीप / उन्हाळी हंगाम",
        soilWater: "हलकी ते मध्यम निचऱ्याची जमीन; साचलेले पाणी त्वरित बाहेर काढा.",
        waterBase: 150,
        items: [
            { kind: "पेरणी व विरळणी नियोजन", note: "खत व फवारणी प्रमाण तज्ज्ञांच्या सल्ल्यानुसार घ्या.", water: "१४० ते १६० लिटर पाणी / एकर" },
            { kind: "कणीस भरणे अवस्था", note: "योग्य वेळी ओलावा व किड नियंत्रणाकडे लक्ष द्या.", water: "१५० लिटर पाणी / एकर" }
        ]
    },
    "मका": {
        season: "खरीप / रब्बी / उन्हाळी",
        soilWater: "सेंद्रिय घटक असलेली निचऱ्याची जमीन; फुलोरा व दाणे भरताना पाण्याचा ताण टाळा.",
        waterBase: 170,
        items: [
            { kind: "पोंगा व कीड व्यवस्थापन", note: "लेबल व तज्ज्ञ सल्ल्यानुसार नियोजन करा.", water: "१६० ते १८० लिटर पाणी / एकर" },
            { kind: "कणूस विकास व खत नियोजन", note: "पिकाच्या गरजेनुसार पाणी व पोषण ठेवा.", water: "१७० लिटर पाणी / एकर" }
        ]
    },
    "सोयाबीन": {
        season: "खरीप हंगाम (जून–जुलै पेरणी)",
        soilWater: "मध्यम ते काळी निचऱ्याची जमीन; शेंगा भरताना जमिनीत ओलावा राखा.",
        waterBase: 165,
        items: [
            { kind: "अळी, तण व बुरशी नियोजन", note: "लेबल व कृषी तज्ज्ञांच्या सल्ल्यानुसार प्रमाण ठरवा.", water: "१५० ते १८० लिटर पाणी / एकर" },
            { kind: "फुलोरा व शेंगा भरणे", note: "किड निरीक्षणासह तज्ज्ञ सल्ल्यानुसार नियोजन करा.", water: "१६५ लिटर पाणी / एकर" }
        ]
    },
    "कपाशी": {
        season: "खरीप हंगाम",
        soilWater: "खोल काळी किंवा मध्यम निचऱ्याची जमीन; पाते, फुले व बोंडे अवस्थेत लक्ष ठेवा.",
        waterBase: 180,
        items: [
            { kind: "रसशोषक कीड व बोंड अळी लक्ष", note: "लेबल व तज्ज्ञांच्या सल्ल्यानुसारच वापर करा.", water: "१७० ते २०० लिटर पाणी / एकर" },
            { kind: "वाढ व पोषण नियोजन", note: "अवस्थेनुसार खत व पाणी संतुलन राखा.", water: "१८० लिटर पाणी / एकर" }
        ]
    },
    "हरभरा": {
        season: "रब्बी हंगाम (ऑक्टोबर–नोव्हेंबर)",
        soilWater: "चांगला निचरा असलेली मध्यम ते भारी जमीन; अतिपाणी व मर टाळा.",
        waterBase: 155,
        items: [
            { kind: "घाटे अळी व मर नियंत्रण", note: "पिकाची पाहणी करून तज्ज्ञांच्या सल्ल्यानुसार उपाय करा.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "फुलोरा व घाटे भरणे", note: "योग्य वेळी हलके पाणी द्या.", water: "१५५ लिटर पाणी / एकर" }
        ]
    },
    "ऊस": {
        season: "आडसाली / सुरू / खोडवा",
        soilWater: "सुपीक व निचऱ्याची जमीन; ठिबक/पाटपाणी व खतांचे टप्प्यानुसार नियोजन.",
        waterBase: 200,
        items: [
            { kind: "फुटवे व कांडी बांधणी नियोजन", note: "माती परीक्षण व तज्ज्ञ सल्ल्यानुसार खत/पाणी घ्या.", water: "१८० ते २२० लिटर पाणी / एकर" },
            { kind: "रोग व कीड निरीक्षण", note: "लेबल व तज्ज्ञ सल्ल्यानुसार नियंत्रण करा.", water: "२०० लिटर पाणी / एकर" }
        ]
    },
    "भुईमूग": {
        season: "खरीप / उन्हाळी हंगाम",
        soilWater: "भुसभुशीत, हलकी ते मध्यम निचऱ्याची जमीन; आऱ्या सुटताना ओलावा महत्त्वाचा.",
        waterBase: 160,
        items: [
            { kind: "आऱ्या व शेंगा भरणे नियोजन", note: "खत/औषध तज्ज्ञ सल्ल्यानुसार घ्या.", water: "१५० ते १७० लिटर पाणी / एकर" },
            { kind: "पर्णरोग नियंत्रण", note: "लेबल व कृषी सल्ल्यानुसार उपाय करा.", water: "१६० लिटर पाणी / एकर" }
        ]
    }
};

function handlePhotoFile(inputEl) {
    const file = inputEl && inputEl.files && inputEl.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function(ev) {
        attachedPhotoDataUrl = ev.target.result || "";
        const box = document.getElementById("homePhotoPreviewBox");
        const img = document.getElementById("homePhotoImg");
        const lbl = document.getElementById("homePhotoLabel");
        const clr = document.getElementById("clearPhotoBtn");
        if (box && img && attachedPhotoDataUrl) {
            img.src = attachedPhotoDataUrl;
            box.style.display = "flex";
            if (lbl) lbl.textContent = `फोटो जोडला: ${file.name}`;
            if (clr) clr.style.display = "inline-block";
        }
    };
    reader.readAsDataURL(file);
}

function clearAttachedPhoto() {
    attachedPhotoDataUrl = "";
    const box = document.getElementById("homePhotoPreviewBox");
    const img = document.getElementById("homePhotoImg");
    const clr = document.getElementById("clearPhotoBtn");
    const f1 = document.getElementById("homePhotoUpload");
    const f2 = document.getElementById("homeCameraCapture");
    if (img) img.src = "";
    if (box) box.style.display = "none";
    if (clr) clr.style.display = "none";
    if (f1) f1.value = "";
    if (f2) f2.value = "";
}

function renderTaskbar() {
    const bar = document.getElementById("dynamicTaskbar");
    if (!bar) return;
    let html = `<button class="btn btn-green" onclick="openScreen('home')">🏠 मुख्य पान</button>`;
    pinnedCrops.forEach(crop => {
        const icon = CROP_ICONS[crop] || "🌱";
        const safeCrop = crop.replace(/'/g, "\\'");
        html += `<button class="btn btn-blue" onclick="openCropDetail('${safeCrop}')">${icon} ${escapeHtml(crop)}</button>`;
    });
    bar.innerHTML = html;
}

function openScreen(name) {
    document.querySelectorAll(".screen").forEach(s => s.classList.remove("active"));
    const el = document.getElementById("screen-" + name);
    if (el) el.classList.add("active");
    if (name === "land") {
        ensureMap();
        setTimeout(() => {
            if (mapInstance) mapInstance.invalidateSize();
        }, 120);
    }
    if (name === "weather") fetchWeatherForLocation(currentLat, currentLon, currentLocationLabel);
    if (name === "crops") renderPowderCalc();
    if (name === "crop-detail") renderCropDetail();
    if (name === "records") loadSurveys();
}

function openCropDetail(crop) {
    currentCrop = crop;
    if (!pinnedCrops.includes(crop)) {
        pinnedCrops.push(crop);
        renderTaskbar();
    }
    openScreen("crop-detail");
}

function renderCropDetail() {
    const targetCrop = currentCrop || "द्राक्ष";
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    const g = CROP_GUIDES[targetCrop] || CROP_GUIDES["द्राक्ष"];
    const water = Math.round((g.waterBase || 175) * acres);
    const icon = CROP_ICONS[targetCrop] || "🌱";

    document.getElementById("cropDetailTitle").textContent = `${icon} ${targetCrop} — पिकाची संपूर्ण माहिती`;
    document.getElementById("cropAskHeading").textContent = `${targetCrop} पिकाविषयी प्रश्न विचारा`;
    document.getElementById("cropSpecificInput").placeholder = `${targetCrop} पिकाबद्दल प्रश्न बोला किंवा लिहा (उदा. रोग, खत, पाणी, फवारणी)`;

    document.getElementById("cropDetailContent").innerHTML = `
        <div style="font-size:16px; font-weight:700; color:#fde68a; margin-bottom:6px;">
            ${icon} ${escapeHtml(targetCrop)} (${escapeHtml(g.season)}) — ${acres} एकर नियोजन
        </div>
        <div style="font-size:13px; color:#cbd5e1; margin-bottom:8px;">
            <strong>जमीन व पाणी:</strong> ${escapeHtml(g.soilWater)} (अंदाजे फवारणी पाणी: <strong>${water} लिटर</strong>)
        </div>
        ${g.items.map(i => `
            <div style="background:var(--bg-main); border:1px solid var(--border); border-radius:10px; padding:10px 12px; margin-top:8px;">
                <div style="font-size:14px; font-weight:700; color:#86efac;">${escapeHtml(i.kind)}</div>
                <div style="font-size:13px; color:#cbd5e1;">${escapeHtml(i.note)}</div>
                <div style="font-size:12px; color:#7dd3fc; margin-top:3px;">पाणी: ${escapeHtml(i.water)}</div>
            </div>
        `).join("")}
    `;
}

function togglePhonePreview() {
    document.body.classList.toggle("phone-preview");
    document.getElementById("phonePreviewBtn").classList.toggle("active");
    if (mapInstance) {
        setTimeout(() => mapInstance.invalidateSize(), 150);
    }
}

function ensureSweetVoiceVisualizer() {
    let box = document.getElementById("kisanSweetVoiceBar");
    if (box) return box;

    box = document.createElement("div");
    box.id = "kisanSweetVoiceBar";
    box.style.cssText = [
        "display:none",
        "align-items:flex-end",
        "justify-content:center",
        "gap:5px",
        "height:34px",
        "margin:10px auto 4px auto",
        "padding:6px 14px",
        "border-radius:12px",
        "background:rgba(16, 185, 129, 0.12)",
        "border:1px solid rgba(52, 211, 153, 0.35)"
    ].join(";");

    const colors = ["#34d399", "#6ee7b7", "#a7f3d0", "#fbbf24", "#6ee7b7", "#34d399", "#a7f3d0", "#34d399"];
    for (let i = 0; i < 8; i++) {
        const bar = document.createElement("span");
        bar.className = "kisan-eq-bar";
        bar.style.cssText = [
            "display:inline-block",
            "width:6px",
            "height:8px",
            "border-radius:999px",
            `background:${colors[i % colors.length]}`,
            "transition:height 0.14s ease"
        ].join(";");
        box.appendChild(bar);
    }

    const listenBtn = document.querySelector("button[onclick*='speak'], #speakBtn, .speak-btn");
    if (listenBtn && listenBtn.parentElement) {
        listenBtn.parentElement.insertAdjacentElement("afterend", box);
    } else {
        document.body.appendChild(box);
    }
    return box;
}

function setSweetVisualizerActive(active, pitchVal = 1.25) {
    const box = ensureSweetVoiceVisualizer();
    if (!box._eqTimer) box._eqTimer = null;
    if (box._eqTimer) {
        clearInterval(box._eqTimer);
        box._eqTimer = null;
    }

    const bars = box.querySelectorAll(".kisan-eq-bar");
    if (!active) {
        bars.forEach((b) => { b.style.height = "7px"; });
        box.style.display = "none";
        return;
    }

    box.style.display = "flex";
    const boost = Math.max(0.8, Math.min(1.5, (pitchVal - 0.8) * 1.4 + 0.8));
    box._eqTimer = setInterval(() => {
        bars.forEach((b, idx) => {
            const wave = Math.sin(Date.now() / 130 + idx * 0.85) * 0.5 + 0.5;
            const rand = Math.random() * 0.65 + 0.35;
            const h = Math.max(7, Math.min(28, Math.round((7 + wave * 18 * rand) * boost)));
            b.style.height = `${h}px`;
        });
    }, 130);
}

function pickSweetMarathiVoice() {
    const synth = window.speechSynthesis;
    if (!synth) return null;
    const voices = synth.getVoices() || [];
    if (!voices.length) return null;

    const sweetHints = [
        "female", "woman", "girl", "zira", "heera", "lekha", "swara",
        "veena", "priya", "kavya", "aditi", "sunita", "google हिन्दी",
        "google marathi", "hi-in", "mr-in"
    ];

    let bestVoice = null;
    let bestScore = -999;

    for (const v of voices) {
        const name = (v.name || "").toLowerCase();
        const lang = (v.lang || "").toLowerCase();
        let score = 0;

        if (lang.startsWith("mr")) score += 50;
        else if (lang.startsWith("hi")) score += 40;
        else if (lang.startsWith("en-in")) score += 20;

        if (name.includes("female") || name.includes("woman") || name.includes("girl")) score += 35;
        for (const h of sweetHints) {
            if (name.includes(h) || lang.includes(h)) score += 15;
        }
        if (name.includes("google")) score += 10;
        if (name.includes("male") || name.includes("man") || name.includes("david") || name.includes("ravi")) score -= 25;

        if (score > bestScore) {
            bestScore = score;
            bestVoice = v;
        }
    }

    return bestVoice || voices[0];
}

function speakMarathi(text) {
    const cleanText = (text || "").replace(/[*#`_~]/g, "").trim();
    if (!cleanText || !("speechSynthesis" in window)) return;

    window.speechSynthesis.cancel();
    setSweetVisualizerActive(false);

    const chunks = cleanText.match(/[^।.!?…]+(?:[।.!?…]+|$)/g) || [cleanText];
    const chosenVoice = pickSweetMarathiVoice();
    let idx = 0;

    function speakNextChunk() {
        if (idx >= chunks.length) {
            setSweetVisualizerActive(false);
            return;
        }

        const part = chunks[idx].trim();
        idx += 1;
        if (!part) {
            speakNextChunk();
            return;
        }

        const utter = new SpeechSynthesisUtterance(part);
        if (chosenVoice) {
            utter.voice = chosenVoice;
            utter.lang = chosenVoice.lang || "mr-IN";
        } else {
            utter.lang = "mr-IN";
        }

        let pitch = 1.24;
        let rate = 0.96;
        if (part.endsWith("?")) {
            pitch = 1.34;
            rate = 0.98;
        } else if (part.endsWith("!")) {
            pitch = 1.30;
            rate = 1.00;
        } else if (part.length < 35) {
            pitch = 1.28;
            rate = 0.95;
        }

        utter.pitch = pitch;
        utter.rate = rate;
        utter.volume = 1.0;

        utter.onstart = () => setSweetVisualizerActive(true, pitch);
        utter.onend = () => {
            if (idx >= chunks.length) {
                setSweetVisualizerActive(false);
            } else {
                speakNextChunk();
            }
        };
        utter.onerror = () => setSweetVisualizerActive(false);

        window.speechSynthesis.speak(utter);
    }

    speakNextChunk();
}

if ("speechSynthesis" in window) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
        pickSweetMarathiVoice();
    };
}
function speakElementText(id) {
    const el = document.getElementById(id);
    if (!el) return;
    const txt = (el.innerText || el.textContent || "").trim();
    if (txt) speakMarathi(txt);
}

function speakCropGuide() {
    const targetCrop = currentCrop || "द्राक्ष";
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    const g = CROP_GUIDES[targetCrop] || CROP_GUIDES["द्राक्ष"];
    const summary = `${targetCrop} पिकासाठी ${acres} एकर माहिती. हंगाम: ${g.season}. ${g.soilWater} ` +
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
    currentLat = parseFloat(lat);
    currentLon = parseFloat(lon);
    currentLocationLabel = label;
    const locEl = document.getElementById("weatherLocationLine");
    const liveEl = document.getElementById("weatherLiveLine");
    const advEl = document.getElementById("weatherSprayAdvice");
    if (locEl) locEl.textContent = `लोकेशन: ${label}`;
    if (liveEl) liveEl.textContent = "हवामान माहिती घेत आहे...";
    try {
        const url = `https://api.open-meteo.com/v1/forecast?latitude=${currentLat}&longitude=${currentLon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&timezone=auto`;
        const res = await fetch(url);
        if (!res.ok) throw new Error("weather err");
        const data = await res.json();
        const cur = data.current || {};
        const temp = cur.temperature_2m ?? "--";
        const hum = cur.relative_humidity_2m ?? "--";
        const wind = cur.wind_speed_10m ?? "--";
        if (liveEl) liveEl.textContent = `तापमान: ${temp}°C • आर्द्रता: ${hum}% • वारा: ${wind} किमी/तास`;
        if (advEl) {
            advEl.textContent = wind > 15
                ? "सध्या वारा जास्त आहे; फवारणीसाठी वारा कमी होण्याची वाट पहा."
                : "सध्या वारा साधारण आहे; सकाळी किंवा संध्याकाळी फवारणीसाठी लेबल व तज्ज्ञ सल्ल्यानुसार नियोजन करा.";
        }
    } catch (e) {
        if (liveEl) liveEl.textContent = "लाइव्ह हवामान डेटा सध्या उपलब्ध नाही; स्थानिक हवामान तपासूनच फवारणी करा.";
    }
}

function detectLiveLocation() {
    const liveEl = document.getElementById("weatherLiveLine");
    const statusEl = document.getElementById("landStatus");
    if (!navigator.geolocation) {
        fetchWeatherForLocation(20.1450, 73.7650, "पालखेड / दिंडोरी, नाशिक (डिफॉल्ट)");
        return;
    }
    if (liveEl) liveEl.textContent = "तुमचे GPS लोकेशन शोधत आहे...";
    if (statusEl) statusEl.textContent = "GPS लोकेशन घेत आहे...";
    navigator.geolocation.getCurrentPosition(
        (pos) => {
            const lat = Number(pos.coords.latitude.toFixed(4));
            const lon = Number(pos.coords.longitude.toFixed(4));
            const label = `GPS लोकेशन (${lat}, ${lon})`;
            fetchWeatherForLocation(lat, lon, label);
            ensureMap();
            if (mapInstance) {
                mapInstance.setView([lat, lon], 14);
                if (mapMarker) mapMarker.setLatLng([lat, lon]);
                else mapMarker = L.marker([lat, lon]).addTo(mapInstance);
                mapInstance.invalidateSize();
            }
            if (statusEl) statusEl.textContent = `GPS लोकेशन अपडेट झाले: ${lat}, ${lon}`;
        },
        () => {
            fetchWeatherForLocation(20.1450, 73.7650, "पालखेड / दिंडोरी, नाशिक (लोकेशन परवानगी नसल्याने)");
            if (statusEl) statusEl.textContent = "GPS परवानगी मिळाली नाही; डिफॉल्ट लोकेशन ठेवले आहे.";
        },
        { enableHighAccuracy: true, timeout: 10000 }
    );
}

function selectCrop(crop, cardEl = null) {
    currentCrop = crop;
    if (!pinnedCrops.includes(crop)) {
        pinnedCrops.push(crop);
        renderTaskbar();
    }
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
    const heading = document.getElementById("powderHeading");
    const grid = document.getElementById("powderCards");
    if (!heading || !grid) return;
    if (!currentCrop) {
        heading.textContent = "कोणतेही पीक निवडा — निवडलेले पीक खालच्या टास्क बारमध्ये जोडले जाईल";
        grid.innerHTML = "";
        return;
    }
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    const g = CROP_GUIDES[currentCrop] || CROP_GUIDES["द्राक्ष"];
    const water = Math.round((g.waterBase || 175) * acres);
    heading.textContent = `${currentCrop} (${g.season}) — ${acres} एकर सविस्तर माहिती (अंदाजे ${water} लिटर पाणी)`;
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
    if (!currentCrop) return;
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
    if (!q && !attachedPhotoDataUrl) return;
    document.getElementById("assistantBox").textContent = "अचूक उत्तर तयार करत आहे...";
    document.getElementById("voiceStatus").textContent = "उत्तर शोधत आहे...";
    try {
        const res = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                query: q,
                crop_name: currentCrop || "द्राक्ष",
                acres: acres,
                loc_name: currentLocationLabel,
                image_data_url: attachedPhotoDataUrl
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

async function askAboutSelectedCrop() {
    const targetCrop = currentCrop || "द्राक्ष";
    const rawQ = document.getElementById("cropSpecificInput").value.trim();
    if (!rawQ) return;
    const q = `${targetCrop} पिकाबद्दल: ${rawQ}`;
    const acres = parseFloat(document.getElementById("calcAcres")?.value || "1") || 1;
    document.getElementById("cropSpecificReply").textContent = `${targetCrop} पिकासाठी उत्तर तयार करत आहे...`;
    try {
        const res = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                query: q,
                crop_name: targetCrop,
                acres: acres,
                loc_name: currentLocationLabel
            })
        });
        const data = await res.json();
        const ans = data.answer || "";
        document.getElementById("cropSpecificReply").textContent = ans;
        speakMarathi(ans);
    } catch (e) {
        const fallback = "सर्व्हरशी संपर्क होऊ शकला नाही; कृपया पुन्हा प्रयत्न करा.";
        document.getElementById("cropSpecificReply").textContent = fallback;
        speakMarathi(fallback);
    }
}

function voiceAskForCrop() {
    const targetCrop = currentCrop || "द्राक्ष";
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR || isListening) return;
    const rec = new SR();
    rec.lang = "mr-IN";
    rec.onstart = () => {
        isListening = true;
        document.getElementById("cropSpecificReply").textContent = `🎤 ${targetCrop} पिकाविषयी तुमचा प्रश्न बोला...`;
    };
    rec.onresult = (e) => {
        const spoken = (e.results[0][0].transcript || "").trim();
        document.getElementById("cropSpecificInput").value = spoken;
        askAboutSelectedCrop();
    };
    rec.onerror = () => { isListening = false; };
    rec.onend = () => { isListening = false; };
    try { rec.start(); } catch (err) { isListening = false; }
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
    mapInstance = L.map("map").setView([currentLat, currentLon], 11);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap"
    }).addTo(mapInstance);
    mapMarker = L.marker([currentLat, currentLon]).addTo(mapInstance);
}

renderTaskbar();
renderPowderCalc();
loadSurveys();
(function initKisanSmartLandAndStyle() {
    const PROFILE_KEY = "kisan_sathi_farmer_profile_v1";
    const LAND_LOG_KEY = "kisan_sathi_land_history_v1";
    const CONTEXT_KEY = "kisan_sathi_farm_context_v1";

    function safeRead(key, fallback) {
        try {
            const raw = localStorage.getItem(key);
            return raw ? JSON.parse(raw) : fallback;
        } catch (e) {
            return fallback;
        }
    }

    function safeWrite(key, value) {
        try {
            localStorage.setItem(key, JSON.stringify(value));
        } catch (e) {}
    }

    function hidePersonalOwnerBadge() {
        document.querySelectorAll("div, span, button, a").forEach((el) => {
            if (el.children.length === 0 && /tejaspawar272008@gmail\.com/i.test(el.textContent || "")) {
                const parent = el.closest("div");
                if (parent && parent.id !== "kisanFarmerSigninBar") {
                    parent.style.display = "none";
                } else {
                    el.style.display = "none";
                }
            }
        });
    }

    function injectAppStyleAndSplash() {
        if (!document.getElementById("kisanStyleSheet")) {
            const style = document.createElement("style");
            style.id = "kisanStyleSheet";
            style.textContent = `
                @keyframes kisanFadeOut {
                    0% { opacity: 1; transform: scale(1); }
                    75% { opacity: 1; transform: scale(1); }
                    100% { opacity: 0; transform: scale(1.03); pointer-events: none; visibility: hidden; }
                }
                @keyframes kisanPulseGlow {
                    0%, 100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.35); }
                    50% { box-shadow: 0 0 22px 4px rgba(52, 211, 153, 0.25); }
                }
                #kisanOpeningSplash {
                    position: fixed;
                    inset: 0;
                    z-index: 9999;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    background: radial-gradient(circle at top, #064e3b, #020617 75%);
                    color: #ecfdf5;
                    text-align: center;
                    padding: 24px;
                    animation: kisanFadeOut 1.8s ease forwards;
                }
                .kisan-splash-badge {
                    width: 74px;
                    height: 74px;
                    border-radius: 22px;
                    background: linear-gradient(135deg, #10b981, #eab308);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 36px;
                    margin-bottom: 14px;
                    animation: kisanPulseGlow 1.6s infinite;
                }
                #kisanClosingBanner {
                    display: none;
                    margin-top: 16px;
                    padding: 12px 16px;
                    border-radius: 14px;
                    background: linear-gradient(90deg, rgba(16,185,129,0.16), rgba(234,179,8,0.12));
                    border: 1px solid rgba(52,211,153,0.35);
                    color: #d1fae5;
                    font-size: 13px;
                    text-align: center;
                }
            `;
            document.head.appendChild(style);
        }

        if (!document.getElementById("kisanOpeningSplash")) {
            const splash = document.createElement("div");
            splash.id = "kisanOpeningSplash";
            splash.innerHTML = `
                <div class="kisan-splash-badge">🌱</div>
                <div style="font-size:24px;font-weight:800;letter-spacing:0.3px;">किसान साथी</div>
                <div style="font-size:13px;color:#a7f3d0;margin-top:6px;">शेतकऱ्याचा डिजिटल शेती सोबती</div>
            `;
            document.body.appendChild(splash);
            setTimeout(() => {
                if (splash && splash.parentElement) splash.remove();
            }, 1900);
        }

        if (!document.getElementById("kisanClosingBanner")) {
            const closeBox = document.createElement("div");
            closeBox.id = "kisanClosingBanner";
            closeBox.innerHTML = `🌿 <strong>किसान साथी</strong> — तुमची जमीन, पीक आणि प्रश्नांची नोंद फोनमध्ये सुरक्षित जतन केली आहे. पुन्हा भेटूया!`;
            document.body.appendChild(closeBox);
        }

        window.addEventListener("beforeunload", () => {
            const closeBox = document.getElementById("kisanClosingBanner");
            if (closeBox) closeBox.style.display = "block";
        });
    }

    function buildFarmerSigninBar() {
        if (document.getElementById("kisanFarmerSigninBar")) return;
        const profile = safeRead(PROFILE_KEY, { name: "", village: "", contact: "", signedIn: false });

        const bar = document.createElement("div");
        bar.id = "kisanFarmerSigninBar";
        bar.style.cssText = [
            "margin:10px 0",
            "padding:12px",
            "border-radius:14px",
            "background:rgba(6, 78, 59, 0.25)",
            "border:1px solid rgba(52, 211, 153, 0.35)",
            "color:#ecfdf5",
            "font-size:13px"
        ].join(";");

        bar.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <strong style="color:#6ee7b7;">👨‍🌾 शेतकरी साइन-इन व नोंद</strong>
                <span id="kisanSigninStatus" style="font-size:12px;color:#fde68a;">${profile.signedIn && profile.name ? `साइन इन: ${profile.name}` : "साइन इन बाकी आहे"}</span>
            </div>
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;">
                <input id="kisanFarmerName" type="text" placeholder="शेतकऱ्याचे नाव" value="${(profile.name || "").replace(/"/g, "&quot;")}"
                    style="padding:7px 9px;border-radius:8px;border:1px solid #1e293b;background:#0f172a;color:#fff;">
                <input id="kisanFarmerVillage" type="text" placeholder="गाव / तालुका / जिल्हा" value="${(profile.village || "").replace(/"/g, "&quot;")}"
                    style="padding:7px 9px;border-radius:8px;border:1px solid #1e293b;background:#0f172a;color:#fff;">
                <input id="kisanFarmerContact" type="text" placeholder="मोबाईल किंवा ईमेल" value="${(profile.contact || "").replace(/"/g, "&quot;")}"
                    style="padding:7px 9px;border-radius:8px;border:1px solid #1e293b;background:#0f172a;color:#fff;">
            </div>
            <div style="margin-top:8px;display:flex;gap:8px;align-items:center;">
                <button type="button" id="kisanSaveSigninBtn"
                    style="padding:7px 14px;border-radius:8px;border:none;background:#10b981;color:#022c22;font-weight:700;cursor:pointer;">
                    साइन इन सेव्ह करा
                </button>
                <span id="kisanSigninMsg" style="font-size:12px;color:#a7f3d0;"></span>
            </div>
        `;

        const anchor = document.body.firstElementChild;
        if (anchor && anchor.nextSibling) {
            anchor.parentElement.insertBefore(bar, anchor.nextSibling);
        } else {
            document.body.prepend(bar);
        }

        document.getElementById("kisanSaveSigninBtn").addEventListener("click", () => {
            const name = document.getElementById("kisanFarmerName").value.trim();
            const village = document.getElementById("kisanFarmerVillage").value.trim();
            const contact = document.getElementById("kisanFarmerContact").value.trim();
            const data = { name, village, contact, signedIn: Boolean(name || village || contact) };
            safeWrite(PROFILE_KEY, data);
            document.getElementById("kisanSigninStatus").textContent = data.signedIn
                ? `साइन इन: ${name || village || contact}`
                : "साइन इन बाकी आहे";
            document.getElementById("kisanSigninMsg").textContent = "माहिती फोनमध्ये सेव्ह झाली.";
        });
    }

    function buildLandMemoryPanel() {
        if (document.getElementById("kisanLandMemoryPanel")) return;

        const panel = document.createElement("div");
        panel.id = "kisanLandMemoryPanel";
        panel.style.cssText = [
            "margin:12px 0",
            "padding:12px",
            "border-radius:14px",
            "background:rgba(15, 23, 42, 0.82)",
            "border:1px solid rgba(251, 191, 36, 0.32)",
            "color:#f1f5f9",
            "font-size:13px"
        ].join(";");

        panel.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <strong style="color:#fcd34d;">🌾 जमिनीची नोंद, मागील प्रश्न व सेल्फ-सल्ला</strong>
                <button type="button" id="kisanClearLandLogBtn"
                    style="padding:4px 10px;border-radius:6px;border:1px solid #475569;background:transparent;color:#cbd5e1;font-size:11px;cursor:pointer;">
                    नोंद साफ करा
                </button>
            </div>
            <div id="kisanSelfAdviceBox" style="padding:9px 11px;border-radius:10px;background:rgba(16,185,129,0.12);border-left:3px solid #34d399;color:#d1fae5;margin-bottom:8px;font-size:12px;">
                सेल्फ-सल्ला: जमिनीबद्दल प्रश्न विचारल्यावर मागील नोंदींशी तुलना करून पुढचा सल्ला येथे आपोआप तयार होईल.
            </div>
            <div id="kisanLandHistoryList" style="max-height:180px;overflow-y:auto;font-size:12px;color:#cbd5e1;"></div>
        `;

        const statusBox = document.getElementById("kisanTodayStatusBox");
        if (statusBox && statusBox.parentElement) {
            statusBox.insertAdjacentElement("afterend", panel);
        } else {
            document.body.appendChild(panel);
        }

        document.getElementById("kisanClearLandLogBtn").addEventListener("click", () => {
            safeWrite(LAND_LOG_KEY, []);
            renderLandHistory();
        });

        renderLandHistory();
    }

    function generateSelfAdvice(logs, latestQuestion, latestAnswer) {
        const ctx = safeRead(CONTEXT_KEY, {});
        const tips = [];

        if (!logs.length) {
            return "सेल्फ-सल्ला: पहिला प्रश्न नोंदवला गेला आहे. अचूक सल्ल्यासाठी पिकाची स्टेज, तारीख आणि शक्य असल्यास पानाचा/जमिनीचा स्पष्ट फोटो जोडा.";
        }

        if (ctx.stage) {
            tips.push(`सध्याची स्टेज (${ctx.stage}) लक्षात घेऊन पाणी आणि खताचे नियोजन तपासा.`);
        } else {
            tips.push("पिकाची सध्याची स्टेज नमूद केल्यास सल्ला अधिक अचूक मिळेल.");
        }

        if (logs.length >= 2) {
            const prev = logs[logs.length - 2];
            tips.push(`मागील प्रश्न ("${prev.question.slice(0, 45)}...") आणि आत्ताच्या प्रश्नातील बदल तपासून फवारणी/पाणी वेळापत्रक जुळवा.`);
        }

        if (/फोटो|पाना|डाग|रोग|किड/i.test(latestQuestion + " " + latestAnswer)) {
            tips.push("रोग/किडीची खात्री करण्यासाठी प्रभावित पानाचा किंवा जमिनीचा स्पष्ट फोटो अपलोड करणे फायदेशीर ठरेल.");
        }

        return `सेल्फ-सल्ला: ${tips.join(" ")}`;
    }

    function renderLandHistory() {
        const listEl = document.getElementById("kisanLandHistoryList");
        const adviceEl = document.getElementById("kisanSelfAdviceBox");
        if (!listEl || !adviceEl) return;

        const logs = safeRead(LAND_LOG_KEY, []);
        if (!logs.length) {
            listEl.innerHTML = `<div style="color:#94a3b8;">अजून जमिनीच्या प्रश्नांची नोंद झालेली नाही.</div>`;
            return;
        }

        adviceEl.textContent = generateSelfAdvice(
            logs,
            logs[logs.length - 1].question || "",
            logs[logs.length - 1].answer || ""
        );

        listEl.innerHTML = logs
            .slice()
            .reverse()
            .slice(0, 12)
            .map((item) => `
                <div style="padding:7px 8px;margin-bottom:6px;border-radius:8px;background:#0f172a;border:1px solid #1e293b;">
                    <div style="color:#93c5fd;font-size:11px;">📅 ${item.time || ""} ${item.crop ? `| 🌱 ${item.crop}` : ""}</div>
                    <div style="color:#f8fafc;margin-top:2px;"><strong>प्रश्न:</strong> ${escapeHtml(item.question)}</div>
                    ${item.answer ? `<div style="color:#a7f3d0;margin-top:3px;"><strong>उत्तर/निरीक्षण:</strong> ${escapeHtml(item.answer.slice(0, 180))}${item.answer.length > 180 ? "..." : ""}</div>` : ""}
                </div>
            `)
            .join("");
    }

    function escapeHtml(str) {
        return (str || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    let lastSentQuestion = "";
    const origFetch = window.fetch;
    window.fetch = async function(input, init) {
        let extractedQuestion = "";
        try {
            const url = typeof input === "string" ? input : (input && input.url) || "";
            if (init && init.method && init.method.toUpperCase() === "POST" && typeof init.body === "string" && !/login|auth|token/i.test(url)) {
                const parsed = JSON.parse(init.body);
                const qField = ["message", "prompt", "question", "text"].find((k) => typeof parsed[k] === "string");
                if (qField) {
                    const rawQ = parsed[qField].split("\n\n[")[0].trim();
                    extractedQuestion = rawQ;
                    lastSentQuestion = rawQ;

                    const profile = safeRead(PROFILE_KEY, {});
                    const ctx = safeRead(CONTEXT_KEY, {});
                    const logs = safeRead(LAND_LOG_KEY, []);
                    const recentSummary = logs.slice(-3).map((x) => `प्र:${x.question} -> उ:${(x.answer || "").slice(0, 90)}`).join(" || ");

                    const memoryBlock = [
                        profile.name ? `शेतकरी: ${profile.name}` : "",
                        profile.village ? `गाव/परिसर: ${profile.village}` : "",
                        ctx.crops && ctx.crops.length ? `पिकं: ${ctx.crops.join(", ")}` : "",
                        ctx.stage ? `स्टेज: ${ctx.stage}` : "",
                        ctx.note ? `आजची स्थिती: ${ctx.note}` : "",
                        recentSummary ? `मागील जमिनीच्या नोंदी: ${recentSummary}` : "",
                        "सूचना: मागील नोंदी व सध्याच्या स्थितीचा संदर्भ ठेवून थेट पिकाच्या स्थितीवर अचूक सल्ला द्या. अनावश्यक कौतुक टाळा."
                    ].filter(Boolean).join(" | ");

                    if (memoryBlock && !parsed[qField].includes("मागील जमिनीच्या नोंदी:")) {
                        parsed[qField] = `${parsed[qField]}\n\n[${memoryBlock}]`;
                        init = Object.assign({}, init, { body: JSON.stringify(parsed) });
                    }
                }
            }
        } catch (e) {}

        const response = await origFetch.apply(this, arguments);

        try {
            if (extractedQuestion) {
                const clone = response.clone();
                const contentType = clone.headers.get("content-type") || "";
                let ansText = "";
                if (contentType.includes("application/json")) {
                    const data = await clone.json();
                    ansText = data.reply || data.answer || data.response || data.text ||
                        (data.candidates && data.candidates[0] && data.candidates[0].content &&
                         data.candidates[0].content.parts && data.candidates[0].content.parts[0] &&
                         data.candidates[0].content.parts[0].text) || "";
                } else {
                    ansText = await clone.text();
                }

                const ctx = safeRead(CONTEXT_KEY, {});
                const logs = safeRead(LAND_LOG_KEY, []);
                logs.push({
                    time: new Date().toLocaleString("mr-IN", { dateStyle: "short", timeStyle: "short" }),
                    crop: (ctx.crops && ctx.crops.join(", ")) || "",
                    question: extractedQuestion || lastSentQuestion,
                    answer: (typeof ansText === "string" ? ansText : "").replace(/[*#`_~]/g, "").trim()
                });
                safeWrite(LAND_LOG_KEY, logs.slice(-50));
                renderLandHistory();
            }
        } catch (e) {}

        return response;
    };

    function bootAll() {
        hidePersonalOwnerBadge();
        injectAppStyleAndSplash();
        buildFarmerSigninBar();
        buildLandMemoryPanel();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", bootAll);
    } else {
        bootAll();
    }
})();
(function initGrapeAndCropMasterIntelligence() {
    const MARKET_STATE_KEY = "kisan_sathi_market_hub_state_v1";
    const CONTEXT_KEY = "kisan_sathi_farm_context_v1";
    const LAND_LOG_KEY = "kisan_sathi_land_history_v1";
    const PERSISTENT_CHAT_KEY = "kisan_sathi_persistent_chat_v1";
    const LIVE_GPS_CACHE_KEY = "kisan_sathi_live_gps_weather_v1";

    const MAHARASHTRA_CROPS = [
        {
            id: "grapes",
            name: "द्राक्ष (Grapes)",
            icon: "🍇",
            category: "फळपिक / बागायत",
            markets: "पिंपळगाव बसवंत, लासलगाव, नाशिक, सांगली, तासगाव, पंढरपूर व निर्यात पॅकहाऊस",
            grading: "एक्सपोर्टसाठी एकसारखा मणी आकार, घडाचा वजन-आकार, देठ हिरवा व मजबूत, अवशेष तपासणी; पॅकिंगमध्ये किलो व जाळी/क्रेट वजन नियोजन; लोकलसाठी गोडी व चमक.",
            advice: "द्राक्षाचा दर प्रतिकिलो तसेच एक्सपोर्ट पॅकिंग/जाळी आणि मणी-घडाच्या दर्जावर अवलंबून असतो; प्रत्यक्ष दर दररोज बदलतात. सकाळी थंडीत तोडणी करून प्रतवारीप्रमाणे विक्रीचे नियोजन करा."
        },
        {
            id: "tomato",
            name: "टोमॅटो (Tomato)",
            icon: "🍅",
            category: "भाजीपाला",
            markets: "नारायणगाव, जुन्नर, पुणे, नाशिक, कोल्हापूर, नागपूर व जवळची APMC",
            grading: "लांबच्या बाजारासाठी हिरवट-लाल कडक फळे; स्थानिक विक्रीसाठी लाल व एकसारख्या फळे; क्रेटमध्ये व्यवस्थित पॅकिंग.",
            advice: "आवक व मागणीप्रमाणे क्रेट/किलो दर बदलतात; क्रेटमध्ये दाटीवाटी न करता प्रतवारी केल्यास बाजारभाव सुधारतो."
        },
        {
            id: "onion",
            name: "कांदा (Onion)",
            icon: "🧅",
            category: "कंदपिक",
            markets: "लासलगाव, पिंपळगाव बसवंत, उमराणे, चांदवड, मनमाड, पुणे व सोलापूर APMC",
            grading: "रंग, आकार, मान सुकलेली आणि कुज किंवा डाग नसलेला कांदा.",
            advice: "कांदा काढणीनंतर व्यवस्थित सुकवून घ्या; साठवणुकीचा की थेट विक्रीचा कांदा हे प्रतवारी व बाजारातील आवक पाहून ठरवा."
        },
        {
            id: "soybean",
            name: "सोयाबीन (Soybean)",
            icon: "🫘",
            category: "गळीतधान्य",
            markets: "लातूर, अकोला, वाशीम, अमरावती, छत्रपती संभाजीनगर, नांदेड व हिंगोली APMC",
            grading: "ओलावा सुरक्षित मर्यादेत, स्वच्छ चाळलेला, काळे किंवा डाग पडलेले दाणे कमी असलेला माल.",
            advice: "मळणी व सुकवणी नीट करून ओलावा तपासा; लिलावापूर्वी जवळच्या APMC मधील ताज्या आवक व दरांचा आढावा घ्या."
        },
        {
            id: "cotton",
            name: "कापूस (Cotton)",
            icon: "☁️",
            category: "रोकड पीक",
            markets: "अकोला, यवतमाळ, जळगाव, धुळे, परभणी, जालना, वर्धा व अधिकृत खरेदी केंद्रे",
            grading: "पांढराशुभ्र, कोरडा, पालापाचोळा व ओलावा नसलेला कापूस; वेगवेगळ्या दर्जाचा कापूस मिसळू नये.",
            advice: "पहिल्या व पुढील वेचणीचा कापूस स्वच्छ व कोरडा ठेवा; APMC लिलाव किंवा अधिकृत खरेदी व्यवस्थेद्वारे वजनाची खात्री करून विक्री करा."
        },
        {
            id: "gram",
            name: "हरभरा (Chana / Gram)",
            icon: "🟡",
            category: "कडधान्य",
            markets: "लातूर, अकोला, जळगाव, अमरावती, बीड, अहिल्यानगर व जवळची APMC",
            grading: "एकसारखा दाणा, कीड किंवा भुंगा नसलेला, स्वच्छ व योग्य प्रमाणात वाळवलेला हरभरा.",
            advice: "साठवणुकीत कीड लागू नये याची काळजी घ्या; बाजारपेठेतील मागणी व आवक पाहून टप्प्याटप्प्याने विक्रीचा विचार करा."
        },
        {
            id: "pigeonpea",
            name: "तूर (Tur / Pigeon Pea)",
            icon: "🌾",
            category: "कडधान्य",
            markets: "लातूर, अकोला, वाशीम, अमरावती, धाराशिव, बुलढाणा APMC",
            grading: "पूर्ण भरलेले दाणे, कमी ओलावा, कचरा किंवा माती विरहित व डाग नसलेला माल.",
            advice: "दाणे चांगले वाळवून पोती व्यवस्थित बंद करा; जवळच्या मोठ्या मार्केटमधील लिलाव व दर तपासा."
        },
        {
            id: "maize",
            name: "मका (Maize)",
            icon: "🌽",
            category: "तृणधान्य",
            markets: "जळगाव, धुळे, छत्रपती संभाजीनगर, सांगली, कोल्हापूर व जवळची APMC",
            grading: "कमी ओलावा, बुरशी किंवा काळा डाग नसलेले व भरलेले दाणे.",
            advice: "मका व्यवस्थित वाळवल्याशिवाय साठवू नका; पोल्ट्री, स्टार्च किंवा मंडी मागणीचा आढावा घेऊन विक्री करा."
        },
        {
            id: "sugarcane",
            name: "ऊस (Sugarcane)",
            icon: "🎋",
            category: "बारमाही / नगदी पीक",
            markets: "कोल्हापूर, सांगली, सातारा, पुणे, अहिल्यानगर, सोलापूर व नोंदणीकृत कारखाने",
            grading: "पक्व कांड्या, साखर उतारा, स्वच्छ तोडणी व वेळेवर गाळप नोंद.",
            advice: "ऊस तोडणीची नोंद व गट नियोजन अद्ययावत ठेवा; साखर उतारा व वाहतुकीचे अंतर लक्षात घेऊन नियोजन करा."
        },
        {
            id: "pomegranate",
            name: "डाळिंब (Pomegranate)",
            icon: "🍎",
            category: "फळपिक",
            markets: "सांगोला, सोलापूर, पंढरपूर, अहिल्यानगर, नाशिक व निर्यात/होलसेल मार्केट",
            grading: "आकर्षक लाल रंग, दाण्यांचा रंग व गोडी, फळांचा एकसारखा आकार, तेलकट डाग किंवा क्रॅकिंग नसलेली फळे.",
            advice: "तेलकट डाग व फळे फुटणे टाळून प्रतवारीप्रमाणे क्रेट किंवा बॉक्स पॅकिंग करा; मोठ्या मार्केटचा अभ्यास करा."
        },
        {
            id: "citrus",
            name: "संत्रा / मोसंबी (Orange & Sweet Lime)",
            icon: "🍊",
            category: "फळपिक",
            markets: "नागपूर, अमरावती (संत्रा); छत्रपती संभाजीनगर, जालना, अहिल्यानगर (मोसंबी)",
            grading: "आकार, रसाचे प्रमाण, सालीचा रंग व ताजेपणा यानुसार प्रतवारी.",
            advice: "बागेतील फळांची पक्वता आणि बाजारातील हंगामी मागणी तपासून तोडणी व विक्रीचे नियोजन करा."
        },
        {
            id: "banana",
            name: "केळी (Banana)",
            icon: "🍌",
            category: "फळपिक",
            markets: "जळगाव (रावेर/यावल), सोलापूर, नांदेड, हिंगोली व प्रमुख होलसेल मंड्या",
            grading: "फण्यांचा आकार, बोटांची लांबी व जाडी, देठ मजबुती व पिकवण्याचे नियोजन.",
            advice: "वाहतुकीदरम्यान खरचटणे व जास्त पिकणे टाळण्यासाठी पॅकिंग आणि वाहतूक वेळ अचूक ठेवा."
        },
        {
            id: "lemon",
            name: "लिंबू (Lemon)",
            icon: "🍋",
            category: "फळपिक / बागायत",
            markets: "सोलापूर, पुणे, नाशिक, अकोला व जवळची APMC",
            grading: "निरोगी साल, रसाचे प्रमाण, एकसारखा आकार आणि गोणपाट किंवा क्रेट पॅकिंग.",
            advice: "उन्हाळ्यात मागणी वाढते; ताजी तोडणी आणि प्रतवारी करून जवळच्या बाजारातील दर तपासा."
        }
    ];

    function injectFuturisticTheme() {
        if (document.getElementById("kisanFuturisticThemeStyle")) return;
        const st = document.createElement("style");
        st.id = "kisanFuturisticThemeStyle";
        st.textContent = `
            body {
                background: radial-gradient(circle at 15% 10%, #0b2926 0%, #050b16 48%, #020617 100%) !important;
                color: #f8fafc !important;
                padding-bottom: 105px !important;
                font-family: 'Segoe UI', system-ui, -apple-system, sans-serif !important;
            }
            section, .card, [class*="card"], [class*="panel"] {
                backdrop-filter: blur(14px);
                -webkit-backdrop-filter: blur(14px);
                border-radius: 18px !important;
                transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
            }
            #kisanMarketDashboardCard:hover {
                transform: translateY(-3px);
                border-color: #34d399 !important;
                box-shadow: 0 12px 28px rgba(16, 185, 129, 0.22);
            }
            @keyframes kisanPulseGlow {
                0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.55); }
                70% { box-shadow: 0 0 0 12px rgba(239, 68, 68, 0); }
                100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
            }
            .kisan-mic-live {
                background: #dc2626 !important;
                color: #fff !important;
                animation: kisanPulseGlow 1.4s infinite;
            }
        `;
        document.head.appendChild(st);
    }

    function stopMarathiSpeech() {
        try {
            if ("speechSynthesis" in window) window.speechSynthesis.cancel();
        } catch (e) {}
    }

    function speakMarathi(text) {
        if (!text) return;
        try {
            if (!("speechSynthesis" in window)) return;
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(text);
            utter.lang = "mr-IN";
            utter.rate = 0.96;
            utter.pitch = 1.04;
            const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
            const mrVoice = voices.find((v) => /mr|marathi|hi|india/i.test(`${v.lang} ${v.name}`));
            if (mrVoice) utter.voice = mrVoice;
            window.speechSynthesis.speak(utter);
        } catch (e) {}
    }

    function readJson(key, fallback) {
        try {
            return JSON.parse(localStorage.getItem(key) || JSON.stringify(fallback));
        } catch (e) {
            return fallback;
        }
    }

    function writeJson(key, val) {
        try {
            localStorage.setItem(key, JSON.stringify(val));
        } catch (e) {}
    }

    function stripInstructionTag(str) {
        if (typeof str !== "string") return "";
        return str.replace(/\n\n\[किसान_साथी_संदर्भ:[\s\S]*$/i, "").trim();
    }

    function readPersistentThread() {
        return readJson(PERSISTENT_CHAT_KEY, []);
    }

    function recordUserQuestion(userQ) {
        const cleanQ = stripInstructionTag(userQ);
        if (!cleanQ) return;
        const list = readPersistentThread();
        const last = list[list.length - 1];
        if (!last || last.role !== "user" || last.text !== cleanQ) {
            list.push({ role: "user", text: cleanQ, at: Date.now() });
            writeJson(PERSISTENT_CHAT_KEY, list.slice(-40));
        }
    }

    function recordAssistantAnswer(aiA) {
        const cleanA = cleanBoilerplateIntro(aiA);
        if (!cleanA) return;
        const list = readPersistentThread();
        const last = list[list.length - 1];
        if (!last || last.role !== "assistant" || last.text !== cleanA) {
            list.push({ role: "assistant", text: cleanA, at: Date.now() });
            writeJson(PERSISTENT_CHAT_KEY, list.slice(-40));
        }
    }

    function getPreviousUserQuestion(currentQ) {
        const cleanCurrent = stripInstructionTag(currentQ);
        const userQs = readPersistentThread()
            .filter((m) => m.role === "user" && m.text)
            .map((m) => m.text);
        if (!userQs.length) return "";
        if (userQs[userQs.length - 1] === cleanCurrent) {
            return userQs.length >= 2 ? userQs[userQs.length - 2] : "";
        }
        return userQs[userQs.length - 1];
    }

    function isAskingForPreviousQuestion(text) {
        const q = (text || "").toLowerCase();
        return /मगाचा\s*प्रश्न|मागचा\s*प्रश्न|आधीचा\s*प्रश्न|काय\s*विचारलं|काय\s*विचारला|काय\s*म्हणालो|काय\s*बोललो|सांग\s*परत/i.test(q);
    }

    function getCurrentCrop() {
        try {
            if (typeof window.currentCrop === "string" && window.currentCrop.trim()) {
                return window.currentCrop.trim();
            }
            const ctx = readJson(CONTEXT_KEY, {});
            if (Array.isArray(ctx.crops) && ctx.crops.length) {
                return ctx.crops[ctx.crops.length - 1];
            }
        } catch (e) {}
        return "";
    }

    function getSavedLocation() {
        try {
            if (typeof window.currentLocationLabel === "string" && window.currentLocationLabel.trim()) {
                return window.currentLocationLabel.trim();
            }
            const ctx = readJson(CONTEXT_KEY, {});
            if (ctx.location) return ctx.location;
        } catch (e) {}
        return "तुमचे सेव्ह केलेले ठिकाण";
    }

    async function fetchRealLiveGPSWeather() {
        return new Promise((resolve) => {
            if (!("geolocation" in navigator)) {
                resolve({ ok: false, error: "या डिव्हाइसवर GPS उपलब्ध नाही." });
                return;
            }
            navigator.geolocation.getCurrentPosition(
                async (pos) => {
                    try {
                        const lat = Number(pos.coords.latitude.toFixed(4));
                        const lon = Number(pos.coords.longitude.toFixed(4));
                        const [wRes, gRes] = await Promise.all([
                            fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto`),
                            fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${lat}&lon=${lon}&accept-language=mr,en`)
                        ]);
                        const wData = await wRes.json();
                        let placeName = `GPS (${lat}, ${lon})`;
                        try {
                            const gData = await gRes.json();
                            const addr = gData.address || {};
                            const city = addr.village || addr.town || addr.city || addr.suburb || addr.county || "";
                            const state = addr.state || "";
                            if (city || state) placeName = [city, state].filter(Boolean).join(", ");
                        } catch (e) {}

                        const cur = wData.current || {};
                        const daily = wData.daily || {};
                        const result = {
                            ok: true,
                            place: placeName,
                            lat,
                            lon,
                            temp: cur.temperature_2m,
                            humidity: cur.relative_humidity_2m,
                            wind: cur.wind_speed_10m,
                            rainNow: cur.precipitation,
                            maxTemp: Array.isArray(daily.temperature_2m_max) ? daily.temperature_2m_max[0] : null,
                            minTemp: Array.isArray(daily.temperature_2m_min) ? daily.temperature_2m_min[0] : null,
                            rainProb: Array.isArray(daily.precipitation_probability_max) ? daily.precipitation_probability_max[0] : null,
                            fetchedAt: new Date().toLocaleTimeString("mr-IN", { hour: "2-digit", minute: "2-digit" })
                        };
                        writeJson(LIVE_GPS_CACHE_KEY, result);
                        resolve(result);
                    } catch (err) {
                        resolve({ ok: false, error: "हवामान सर्व्हरशी संपर्क होऊ शकला नाही. इंटरनेट तपासा." });
                    }
                },
                () => {
                    resolve({ ok: false, error: "अचूक हवामानासाठी कृपया ब्राउझरमध्ये GPS / Location परवानगी (Allow) द्या." });
                },
                { enableHighAccuracy: true, timeout: 9000, maximumAge: 60000 }
            );
        });
    }

    function renderLiveWeatherCard(data) {
        let box = document.getElementById("kisanRealGpsWeatherCard");
        if (!box) {
            box = document.createElement("section");
            box.id = "kisanRealGpsWeatherCard";
            box.style.cssText = [
                "margin:14px auto",
                "max-width:980px",
                "padding:16px 18px",
                "border-radius:18px",
                "background:linear-gradient(135deg, rgba(14,116,144,0.28), rgba(15,23,42,0.94))",
                "border:1px solid rgba(56,189,248,0.5)",
                "color:#f8fafc",
                "box-shadow:0 12px 30px rgba(0,0,0,0.4)"
            ].join(";");
            const anchor = document.getElementById("kisanLandMemoryPanel");
            if (anchor && anchor.parentElement) {
                anchor.insertAdjacentElement("beforebegin", box);
            } else {
                document.body.prepend(box);
            }
        }
        if (!data.ok) {
            box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                <div style="font-size:13px;color:#fde68a;"><b>📍 लाइव्ह GPS हवामान:</b> ${data.error}</div>
                <button type="button" id="kisanRetryGpsBtn" style="padding:6px 12px;border-radius:10px;border:1px solid #38bdf8;background:#0c4a6e;color:#e0f2fe;font-size:12px;font-weight:700;cursor:pointer;">पुन्हा GPS तपासा</button>
            </div>`;
            const rb = document.getElementById("kisanRetryGpsBtn");
            if (rb) rb.onclick = async () => renderLiveWeatherCard(await fetchRealLiveGPSWeather());
            return;
        }
        box.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
                <div style="font-size:15px;font-weight:800;color:#7dd3fc;">🌤️ प्रत्यक्ष लाइव्ह GPS हवामान: ${data.place}</div>
                <span style="font-size:11px;color:#94a3b8;">GPS: ${data.lat}, ${data.lon} • वेळ: ${data.fetchedAt}</span>
            </div>
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;font-size:13px;">
                <div style="padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);">🌡️ आताचे तापमान: <b>${data.temp}°C</b></div>
                <div style="padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);">📈 कमाल / किमान: <b>${data.maxTemp}° / ${data.minTemp}°C</b></div>
                <div style="padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);">💧 आर्द्रता: <b>${data.humidity}%</b></div>
                <div style="padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);">🌧️ पाऊस शक्यता: <b>${data.rainProb ?? 0}%</b></div>
                <div style="padding:8px 10px;border-radius:10px;background:rgba(2,6,23,0.65);">💨 वारा वेग: <b>${data.wind} km/h</b></div>
            </div>
        `;
    }

    // खाजगी डेटा (पासवर्ड, कीज, सर्व्हर रचना) न पाठवता फक्त उघड शेती/ॲप संदर्भ एकत्र करणे
    function collectSafePublicContext() {
        const ctx = readJson(CONTEXT_KEY, {});
        const logs = readJson(LAND_LOG_KEY, []);
        const gps = readJson(LIVE_GPS_CACHE_KEY, null);
        const recentQs = Array.isArray(logs)
            ? logs.slice(-5).map((x) => x && x.question).filter(Boolean).join(" ; ")
            : "";

        let safeInputs = "";
        try {
            const inputs = Array.from(document.querySelectorAll("input, select"));
            const vals = inputs
                .filter((el) => {
                    const t = (el.type || "").toLowerCase();
                    const idOrName = `${el.id || ""} ${el.name || ""} ${el.placeholder || ""}`.toLowerCase();
                    return t !== "password" &&
                        !/password|pass|secret|token|key|auth|api|pin|otp/i.test(idOrName) &&
                        el.id !== "kisanFuturisticInput" &&
                        el.id !== "kmHubSearchInput";
                })
                .map((el) => {
                    const lbl = (el.placeholder || el.name || el.id || "").trim();
                    const v = (el.value || "").trim();
                    return v && lbl ? `${lbl}:${v}` : "";
                })
                .filter(Boolean)
                .slice(0, 5);
            safeInputs = vals.join(", ");
        } catch (e) {}

        const thread = readPersistentThread();
        const threadSummary = thread
            .slice(-10)
            .map((m) => `${m.role === "user" ? "वापरकर्ता" : "उत्तर"}: ${m.text}`)
            .join(" || ");

        const activeCrop = getCurrentCrop();
        const savedLoc = getSavedLocation();
        const st = readJson(MARKET_STATE_KEY, {});
        const chosenMarketCrop = st.selectedCropName || st.searchQuery || activeCrop || "अनिश्चित";

        const gpsText = gps && gps.ok
            ? `GPS_ठिकाण=${gps.place} | तापमान=${gps.temp}°C (कमाल ${gps.maxTemp}°/किमान ${gps.minTemp}°C) | आर्द्रता=${gps.humidity}% | पाऊस_शक्यता=${gps.rainProb}% | वारा=${gps.wind}km/h`
            : "";

        return [
            `ठिकाण=${savedLoc}`,
            gpsText,
            `पीक=${activeCrop || "निवडलेले नाही"}`,
            `बाजारभाव_पीक=${chosenMarketCrop}`,
            safeInputs ? `सार्वजनिक_नोंदी=[${safeInputs}]` : "",
            ctx.acres ? `क्षेत्र=${ctx.acres}` : "",
            threadSummary ? `चॅट_धागा=[${threadSummary}]` : (recentQs ? `मागील_प्रश्न=${recentQs}` : "")
        ].filter(Boolean).join(" | ");
    }

    function cleanBoilerplateIntro(text) {
        if (typeof text !== "string") return text;
        let out = text
            .replace(/^[^\n]*?(?:सहाय्यक|निर्माते|ओनर|मालक|संपादक)[^\n]*\n+/i, "")
            .replace(/नमस्कार[! ]*\s*मी\s*['"]?किसान\s+साथी['"]?[\s\S]*?(?=\n\n|\*\*|$)/i, "")
            .replace(/नमस्कार\s+शेतकरी\s+बंधू[,!]?\s*मी\s*['"]?किसान\s+साथी['"]?[\s\S]*?(?=\n\n|\*\*|$)/i, "")
            .replace(/(?:आमचे|या\s+ॲपचे)\s*\*?\*?\s*(?:निर्माते|ओनर|मालक|संपादक)[\s\S]*?(?=\n\n|\*\*|$)/i, "")
            .trim();
        return out || text.trim();
    }

    function scrubDefaultIntroInDom() {
        const nodes = Array.from(document.querySelectorAll("div, p, span"));
        nodes.forEach((el) => {
            if (el.children.length > 1) return;
            const txt = (el.innerText || "").trim();
            if (/^नमस्कार[! ]*मी\s+किसान\s+साथी\s+सहाय्यक\s+आहे/i.test(txt)) {
                el.innerText = "तुमचा प्रश्न बोला किंवा लिहा; मी थेट उत्तर देईन.";
            }
        });
    }

    function showGuideToast(msg) {
        let box = document.getElementById("kisanGuidedNavToast");
        if (!box) {
            box = document.createElement("div");
            box.id = "kisanGuidedNavToast";
            box.style.cssText = [
                "position:fixed",
                "bottom:88px",
                "left:50%",
                "transform:translateX(-50%)",
                "max-width:92vw",
                "width:560px",
                "padding:12px 15px",
                "border-radius:16px",
                "background:rgba(15,23,42,0.96)",
                "border:1px solid #34d399",
                "color:#f8fafc",
                "font-size:12px",
                "line-height:1.5",
                "box-shadow:0 12px 32px rgba(0,0,0,0.65)",
                "z-index:9999",
                "display:none"
            ].join(";");
            document.body.appendChild(box);
        }
        box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
            <div><b style="color:#6ee7b7;">🧭 मार्गदर्शन:</b> ${msg}</div>
            <button type="button" id="kisanCloseNavToast" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:6px;padding:2px 7px;cursor:pointer;font-size:11px;">✕</button>
        </div>`;
        box.style.display = "block";
        const closeBtn = document.getElementById("kisanCloseNavToast");
        if (closeBtn) closeBtn.onclick = () => { box.style.display = "none"; };
    }

    function clickElementByText(pattern) {
        const els = Array.from(document.querySelectorAll("button, a, div, h2, h3, span"));
        const match = els.find((el) => {
            const t = (el.innerText || "").trim();
            return el.children.length <= 3 && t.length > 0 && t.length < 45 && pattern.test(t);
        });
        if (match) {
            match.scrollIntoView({ behavior: "smooth", block: "center" });
            match.click();
            return match;
        }
        return null;
    }

    async function navigateAppByCommand(text) {
        const q = (text || "").toLowerCase();
        if (/हवामान|पाऊस|तापमान|weather/i.test(q)) {
            const liveW = await fetchRealLiveGPSWeather();
            renderLiveWeatherCard(liveW);
            const card = document.getElementById("kisanRealGpsWeatherCard");
            if (card) card.scrollIntoView({ behavior: "smooth", block: "center" });
            return liveW;
        }

        const wantsMove = /घेऊन\s*चल|ने\s*ना|दाखव|उघड|कुठे\s*आहे|जायचे\s*आहे|जाऊया|स्थिती\s*नोंद|माहिती\s*नोंद/i.test(q);
        if (!wantsMove) return null;

        if (/बाजार\s*भाव|मार्केट|दर/i.test(q)) {
            ensureMarketHub();
            const hub = document.getElementById("kisanMarketHubSection");
            if (hub) {
                hub.style.display = "block";
                if (/द्राक्ष|grape/i.test(q)) {
                    const st = readJson(MARKET_STATE_KEY, {});
                    st.selectedCropName = "द्राक्ष (Grapes)";
                    writeJson(MARKET_STATE_KEY, st);
                } else if (/टोमॅटो|tomato/i.test(q)) {
                    const st = readJson(MARKET_STATE_KEY, {});
                    st.selectedCropName = "टोमॅटो (Tomato)";
                    writeJson(MARKET_STATE_KEY, st);
                }
                renderMarketHub();
                hub.scrollIntoView({ behavior: "smooth", block: "start" });
                showGuideToast("बाजार भाव केंद्र उघडले आहे. येथे पीक निवडा/शोधा, मार्केट व प्रतवारी पाहा किंवा खालच्या स्पीकरने ऐका.");
            }
        } else if (/द्राक्ष|पीक\s*निवड|स्थिती\s*नोंद|लागवड|छाटणी/i.test(q)) {
            clickElementByText(/पीक\s*निवडा|पीक/i);
            showGuideToast("पीक निवडा विभागात नेले आहे. येथे पीक व माहिती निवडून खालील बॉक्समध्ये पुढील प्रश्न विचारता येईल.");
        } else if (/जमीन\s*मोजणी|मोजणी|एकरा/i.test(q)) {
            clickElementByText(/जमीन\s*मोजणी/i);
            showGuideToast("जमीन मोजणी विभागात नेले आहे.");
        } else if (/माझ्या\s*नोंदी|नोंद|हिस्ट्री/i.test(q)) {
            const mem = document.getElementById("kisanLandMemoryPanel");
            if (mem) mem.scrollIntoView({ behavior: "smooth", block: "center" });
            clickElementByText(/माझ्या\s*नोंदी/i);
            showGuideToast("माझ्या नोंदी विभागात आणले आहे.");
        }
        return null;
    }

    function ensureGeminiStyleBottomBar() {
        const oldSheet = document.getElementById("kisanPlusBottomSheet");
        const oldBar = document.getElementById("kisanGeminiBottomBar");
        const oldHistory = document.getElementById("kisanSingleChatHistoryBox");
        if (oldSheet) oldSheet.remove();
        if (oldBar) oldBar.remove();
        if (oldHistory) oldHistory.remove();

        const histBox = document.createElement("div");
        histBox.id = "kisanSingleChatHistoryBox";
        histBox.style.cssText = [
            "max-width:980px",
            "margin:12px auto 84px auto",
            "padding:12px 14px",
            "border-radius:18px",
            "background:rgba(15,23,42,0.82)",
            "border:1px solid rgba(148,163,184,0.22)",
            "display:none",
            "flex-direction:column",
            "gap:8px"
        ].join(";");

        const anchor = document.getElementById("kisanLandMemoryPanel");
        if (anchor && anchor.parentElement) {
            anchor.insertAdjacentElement("beforebegin", histBox);
        } else {
            document.body.appendChild(histBox);
        }

        function renderSingleThreadView() {
            const list = readPersistentThread();
            if (!list.length) {
                histBox.style.display = "none";
                return;
            }
            histBox.style.display = "flex";
            histBox.innerHTML = list.slice(-12).map((m) => {
                const isUser = m.role === "user";
                return `<div style="align-self:${isUser ? "flex-end" : "flex-start"};max-width:88%;padding:9px 13px;border-radius:16px;font-size:13px;line-height:1.45;background:${isUser ? "rgba(37,99,235,0.28)" : "rgba(30,41,59,0.92)"};border:1px solid ${isUser ? "rgba(96,165,250,0.45)" : "rgba(52,211,153,0.25)"};color:#f8fafc;">${(m.text || "").replace(/</g, "&lt;")}</div>`;
            }).join("");
        }

        const sheet = document.createElement("div");
        sheet.id = "kisanPlusBottomSheet";
        sheet.style.cssText = [
            "display:none",
            "position:fixed",
            "bottom:78px",
            "left:50%",
            "transform:translateX(-50%)",
            "width:min(92vw, 420px)",
            "padding:12px",
            "border-radius:22px",
            "background:#1e1f20",
            "border:1px solid rgba(255,255,255,0.12)",
            "box-shadow:0 18px 40px rgba(0,0,0,0.75)",
            "z-index:2147483647"
        ].join(";");

        sheet.innerHTML = `
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center;">
                <button type="button" id="kisanSheetGalleryBtn" style="padding:14px 6px;border-radius:16px;border:none;background:#2b2c2f;color:#e3e3e3;cursor:pointer;font-size:12px;font-weight:600;">
                    <div style="font-size:20px;margin-bottom:4px;">🖼️</div>गॅलरी
                </button>
                <button type="button" id="kisanSheetCameraBtn" style="padding:14px 6px;border-radius:16px;border:none;background:#2b2c2f;color:#e3e3e3;cursor:pointer;font-size:12px;font-weight:600;">
                    <div style="font-size:20px;margin-bottom:4px;">📷</div>कॅमेरा
                </button>
                <button type="button" id="kisanSheetDriveBtn" style="padding:14px 6px;border-radius:16px;border:none;background:#2b2c2f;color:#e3e3e3;cursor:pointer;font-size:12px;font-weight:600;">
                    <div style="font-size:20px;margin-bottom:4px;">☁️</div>ड्राइव्ह
                </button>
            </div>
        `;
        document.documentElement.appendChild(sheet);

        const bar = document.createElement("div");
        bar.id = "kisanGeminiBottomBar";
        bar.style.cssText = [
            "position:fixed",
            "bottom:12px",
            "left:50%",
            "transform:translateX(-50%)",
            "width:min(95vw, 720px)",
            "padding:7px 9px",
            "border-radius:999px",
            "background:#1e1f20",
            "border:1px solid rgba(255,255,255,0.14)",
            "box-shadow:0 10px 28px rgba(0,0,0,0.65)",
            "display:flex",
            "align-items:center",
            "gap:8px",
            "z-index:2147483646"
        ].join(";");

        bar.innerHTML = `
            <button type="button" id="kisanPlusMenuBtn"
                style="width:36px;height:36px;border-radius:50%;border:none;background:transparent;color:#e3e3e3;font-size:22px;line-height:1;cursor:pointer;flex-shrink:0;">
                +
            </button>
            <input id="kisanFuturisticInput" type="text" placeholder="Ask Gemini"
                style="flex:1;min-width:0;border:none;background:transparent;color:#e3e3e3;font-size:14px;outline:none;padding:4px 6px;">
            <button type="button" id="kisanMicToggleBtn"
                style="width:36px;height:36px;border-radius:50%;border:none;background:transparent;color:#e3e3e3;font-size:17px;cursor:pointer;flex-shrink:0;">
                🎤
            </button>
            <button type="button" id="kisanMicStopBtn"
                style="display:none;padding:0 11px;height:34px;border-radius:999px;border:none;background:#dc2626;color:#fff;font-size:12px;font-weight:700;cursor:pointer;flex-shrink:0;">
                ⏹ स्टॉप
            </button>
            <button type="button" id="kisanFuturisticSendBtn"
                style="width:38px;height:38px;border-radius:50%;border:none;background:#4c8df6;color:#0b1426;font-size:18px;font-weight:900;cursor:pointer;flex-shrink:0;">
                ↑
            </button>
        `;
        document.documentElement.appendChild(bar);

        const plusBtn = document.getElementById("kisanPlusMenuBtn");
        plusBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            sheet.style.display = sheet.style.display === "block" ? "none" : "block";
        });

        function triggerPicker(mode) {
            sheet.style.display = "none";
            const fileInp = document.createElement("input");
            fileInp.type = "file";
            fileInp.style.display = "none";
            if (mode === "gallery") fileInp.accept = "image/*";
            else if (mode === "camera") {
                fileInp.accept = "image/*";
                fileInp.capture = "environment";
            } else {
                fileInp.accept = "*/*";
            }
            fileInp.onchange = () => {
                const f = fileInp.files && fileInp.files[0];
                const targetFileInput = document.querySelector("input[type='file']:not([style*='display: none'])");
                if (f && targetFileInput) {
                    const dt = new DataTransfer();
                    dt.items.add(f);
                    targetFileInput.files = dt.files;
                    targetFileInput.dispatchEvent(new Event("change", { bubbles: true }));
                }
            };
            document.body.appendChild(fileInp);
            fileInp.click();
            setTimeout(() => fileInp.remove(), 4000);
        }

        document.getElementById("kisanSheetGalleryBtn").onclick = () => triggerPicker("gallery");
        document.getElementById("kisanSheetCameraBtn").onclick = () => triggerPicker("camera");
        document.getElementById("kisanSheetDriveBtn").onclick = () => triggerPicker("drive");

        const fInput = document.getElementById("kisanFuturisticInput");
        const micBtn = document.getElementById("kisanMicToggleBtn");
        const stopBtn = document.getElementById("kisanMicStopBtn");
        const sendBtn = document.getElementById("kisanFuturisticSendBtn");

        let recognition = null;
        let isListening = false;
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

        if (SpeechRec) {
            recognition = new SpeechRec();
            recognition.lang = "mr-IN";
            recognition.continuous = true;
            recognition.interimResults = true;

            recognition.onresult = (event) => {
                let transcript = "";
                for (let i = 0; i < event.results.length; i++) {
                    transcript += event.results[i][0].transcript;
                }
                if (transcript.trim()) fInput.value = transcript.trim();
            };

            recognition.onend = () => {
                if (isListening) {
                    try { recognition.start(); } catch (e) {}
                } else {
                    micBtn.classList.remove("kisan-mic-live");
                    stopBtn.style.display = "none";
                }
            };
        }

        function startContinuousMic() {
            if (!recognition) {
                clickElementByText(/माइक/i);
                return;
            }
            isListening = true;
            micBtn.classList.add("kisan-mic-live");
            stopBtn.style.display = "inline-flex";
            stopBtn.style.alignItems = "center";
            try { recognition.start(); } catch (e) {}
        }

        function stopContinuousMic() {
            isListening = false;
            micBtn.classList.remove("kisan-mic-live");
            stopBtn.style.display = "none";
            if (recognition) {
                try { recognition.stop(); } catch (e) {}
            }
        }

        micBtn.addEventListener("click", () => {
            if (isListening) stopContinuousMic();
            else startContinuousMic();
        });
        stopBtn.addEventListener("click", stopContinuousMic);

        function dispatchToMainApp() {
            stopContinuousMic();
            sheet.style.display = "none";
            const text = fInput.value.trim();
            if (!text) return;

            const nativeInput = Array.from(document.querySelectorAll("textarea, input[type='text']"))
                .find((el) => el.id !== "kisanFuturisticInput" && el.id !== "kmHubSearchInput");
            if (nativeInput) {
                nativeInput.value = text;
                nativeInput.dispatchEvent(new Event("input", { bubbles: true }));
                nativeInput.dispatchEvent(new Event("change", { bubbles: true }));
            }
            const askBtn = Array.from(document.querySelectorAll("button"))
                .find((b) => b.id !== "kisanFuturisticSendBtn" && /^(विचारा|पाठवा|Send|Ask)$/i.test((b.innerText || "").trim()));
            if (askBtn) {
                askBtn.click();
                fInput.value = "";
                setTimeout(renderSingleThreadView, 600);
                setTimeout(renderSingleThreadView, 1800);
            }
        }

        sendBtn.addEventListener("click", dispatchToMainApp);
        fInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                dispatchToMainApp();
            }
        });

        renderSingleThreadView();
    }

    function matchCropObj(queryStr) {
        const q = (queryStr || "").trim().toLowerCase();
        if (!q) return null;
        return MAHARASHTRA_CROPS.find((c) =>
            c.name.toLowerCase().includes(q) ||
            c.id.toLowerCase().includes(q) ||
            c.category.toLowerCase().includes(q) ||
            c.markets.toLowerCase().includes(q)
        ) || {
            id: "custom",
            name: queryStr.trim(),
            icon: "🌱",
            category: "महाराष्ट्र पीक",
            markets: `${getSavedLocation()} जवळील कृषी उत्पन्न बाजार समिती (APMC)`,
            grading: "पिकाचा प्रकार, ओलावा व ताजेपणा, स्वच्छता आणि प्रतवारीनुसार बाजारभाव ठरतो.",
            advice: "जवळच्या APMC मार्केटमधील ताज्या आवक व खरेदीदारांच्या मागणीनुसार विक्रीचे नियोजन करा."
        };
    }

    function getActiveCropObj() {
        const st = readJson(MARKET_STATE_KEY, {});
        const chosen = (st.selectedCropName && st.selectedCropName.trim()) ||
                       (st.searchQuery && st.searchQuery.trim()) ||
                       getCurrentCrop();
        return matchCropObj(chosen) || MAHARASHTRA_CROPS[0];
    }

    function ensureMarketHub() {
        if (document.getElementById("kisanMarketHubSection")) return;

        const hub = document.createElement("section");
        hub.id = "kisanMarketHubSection";
        hub.style.cssText = [
            "display:none",
            "margin:14px auto",
            "max-width:980px",
            "padding:18px",
            "border-radius:18px",
            "background:linear-gradient(180deg, rgba(15,23,42,0.98), rgba(2,6,23,0.98))",
            "border:1px solid rgba(52,211,153,0.55)",
            "color:#f8fafc",
            "box-shadow:0 16px 36px rgba(0,0,0,0.5)",
            "position:relative",
            "z-index:60"
        ].join(";");

        hub.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px;">
                <div>
                    <div style="font-size:17px;font-weight:800;color:#6ee7b7;">📊 महाराष्ट्र बाजार भाव व मार्केट मार्गदर्शन केंद्र</div>
                    <div id="kmHubLocSubtitle" style="font-size:12px;color:#94a3b8;margin-top:2px;"></div>
                </div>
                <button type="button" id="kmHubCloseBtn"
                    style="padding:6px 12px;border-radius:10px;border:1px solid #475569;background:#1e293b;color:#f1f5f9;cursor:pointer;font-size:12px;font-weight:700;">
                    ✕ बंद करा
                </button>
            </div>

            <div style="margin-bottom:10px;">
                <input id="kmHubSearchInput" type="text" placeholder="महाराष्ट्रातील कोणतेही पीक शोधा — उदा. द्राक्ष, टोमॅटो, कांदा, सोयाबीन, कापूस, हरभरा, ऊस, डाळिंब..."
                    style="width:100%;padding:10px 12px;border-radius:11px;border:1px solid #334155;background:#0b1220;color:#fff;font-size:13px;">
            </div>

            <div id="kmQuickChips" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;"></div>

            <div id="kmSelectedCropDetail"
                style="padding:14px;border-radius:14px;background:rgba(16,185,129,0.10);border:1px solid rgba(52,211,153,0.35);margin-bottom:14px;">
            </div>

            <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px;">
                <button type="button" id="kmAskDetailedMarketBtn"
                    style="padding:10px 15px;border-radius:11px;border:none;background:#10b981;color:#022c22;font-weight:800;cursor:pointer;font-size:13px;">
                    या पिकाचा सविस्तर बाजारभाव, मार्केट व विक्री सल्ला विचारा
                </button>
            </div>

            <div style="border-top:1px solid #1e293b;padding-top:12px;margin-bottom:14px;">
                <div style="font-size:13px;font-weight:800;color:#fbbf24;margin-bottom:8px;">
                    🌾 महाराष्ट्रातील सर्व प्रमुख पिकांची मार्केट व विक्री मार्गदर्शिका (एकत्रित यादी)
                </div>
                <div id="kmAllCropsGrid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;max-height:340px;overflow-y:auto;padding-right:4px;"></div>
            </div>

            <div id="kmBottomSpeakerBar"
                style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:10px 14px;border-radius:12px;background:#0b1220;border:1px solid rgba(52,211,153,0.4);">
                <div style="font-size:12px;color:#cbd5e1;">
                    <b>🔊 आवाज मदत:</b> वाचता येत नसल्यास खालचा स्पीकर दाबून माहिती ऐका.
                </div>
                <div style="display:flex;gap:8px;align-items:center;">
                    <button type="button" id="kmBottomSpeakerBtn" title="माहिती ऐका"
                        style="padding:7px 13px;border-radius:999px;border:1px solid #34d399;background:rgba(16,185,129,0.22);color:#a7f3d0;font-weight:800;cursor:pointer;font-size:12px;">
                        🔊 ऐका
                    </button>
                    <button type="button" id="kmStopSpeakerBtn" title="थांबवा"
                        style="padding:7px 11px;border-radius:999px;border:1px solid #475569;background:#1e293b;color:#f8fafc;font-weight:700;cursor:pointer;font-size:12px;">
                        ⏹
                    </button>
                </div>
            </div>
        `;

        const anchor = document.getElementById("kisanLandMemoryPanel");
        if (anchor && anchor.parentElement) {
            anchor.insertAdjacentElement("beforebegin", hub);
        } else {
            document.body.appendChild(hub);
        }

        document.getElementById("kmHubCloseBtn").addEventListener("click", () => {
            stopMarathiSpeech();
            hub.style.display = "none";
        });

        document.getElementById("kmHubSearchInput").addEventListener("input", (e) => {
            const val = e.target.value;
            const st = readJson(MARKET_STATE_KEY, {});
            st.searchQuery = val;
            if (val.trim()) {
                const hit = matchCropObj(val);
                if (hit) st.selectedCropName = hit.name;
            }
            writeJson(MARKET_STATE_KEY, st);
            renderMarketHub();
        });

        document.getElementById("kmAskDetailedMarketBtn").addEventListener("click", () => {
            stopMarathiSpeech();
            const cropObj = getActiveCropObj();
            const loc = getSavedLocation();
            const promptText = `${cropObj.name} या पिकाचा बाजारभाव काय असतो, किलो किंवा जाळी/क्रेट पॅकिंग व दर्जा कसा ठरतो, ${loc} जवळील योग्य मार्केट कोणते आणि विक्रीचे नियोजन कसे असावे याचे सविस्तर मार्गदर्शन द्या.`;
            const inputBox = Array.from(document.querySelectorAll("textarea, input[type='text']"))
                .find((el) => el.id !== "kmHubSearchInput" && el.id !== "kisanFuturisticInput");
            if (inputBox) {
                inputBox.value = promptText;
                inputBox.dispatchEvent(new Event("input", { bubbles: true }));
                inputBox.focus();
            }
            hub.style.display = "none";
            if (inputBox) inputBox.scrollIntoView({ behavior: "smooth", block: "center" });
        });

        document.getElementById("kmBottomSpeakerBtn").addEventListener("click", () => {
            const active = getActiveCropObj();
            const loc = getSavedLocation();
            speakMarathi(
                `${active.name} साठी माहिती. ठिकाण: ${loc}. प्रमुख बाजार: ${active.markets}. प्रतवारी: ${active.grading}. सल्ला: ${active.advice}`
            );
        });

        document.getElementById("kmStopSpeakerBtn").addEventListener("click", stopMarathiSpeech);

        renderMarketHub();
    }

    function renderMarketHub() {
        const sub = document.getElementById("kmHubLocSubtitle");
        const chips = document.getElementById("kmQuickChips");
        const detail = document.getElementById("kmSelectedCropDetail");
        const allGrid = document.getElementById("kmAllCropsGrid");
        if (!sub || !chips || !detail || !allGrid) return;

        const loc = getSavedLocation();
        const st = readJson(MARKET_STATE_KEY, {});
        const active = getActiveCropObj();

        sub.textContent = `सध्याचे ठिकाण: ${loc} • निवडलेले पीक: ${getCurrentCrop() || active.name}`;

        chips.innerHTML = MAHARASHTRA_CROPS.map((c) => {
            const isSel = c.name === active.name;
            return `<button type="button" data-pick-crop="${c.name}"
                style="padding:5px 10px;border-radius:999px;border:1px solid ${isSel ? "#34d399" : "#334155"};background:${isSel ? "rgba(16,185,129,0.25)" : "#0f172a"};color:${isSel ? "#a7f3d0" : "#cbd5e1"};font-size:11px;font-weight:700;cursor:pointer;">
                ${c.icon} ${c.name.split(" ")[0]}
            </button>`;
        }).join("");

        chips.querySelectorAll("[data-pick-crop]").forEach((b) => {
            b.addEventListener("click", () => {
                const chosenName = b.getAttribute("data-pick-crop");
                const nextSt = readJson(MARKET_STATE_KEY, {});
                nextSt.selectedCropName = chosenName;
                nextSt.searchQuery = chosenName.split(" ")[0];
                writeJson(MARKET_STATE_KEY, nextSt);
                const sInput = document.getElementById("kmHubSearchInput");
                if (sInput) sInput.value = nextSt.searchQuery;
                renderMarketHub();
            });
        });

        detail.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <div style="font-size:16px;font-weight:800;color:#a7f3d0;">${active.icon} ${active.name}</div>
                <div style="display:flex;align-items:center;gap:8px;">
                    <span style="font-size:11px;padding:3px 9px;border-radius:999px;background:#064e3b;color:#6ee7b7;font-weight:700;">${active.category}</span>
                    <button type="button" id="kmDetailSpeakBtn" title="ऐका"
                        style="padding:4px 9px;border-radius:999px;border:1px solid #34d399;background:rgba(16,185,129,0.2);color:#a7f3d0;font-size:11px;font-weight:700;cursor:pointer;">
                        🔊
                    </button>
                </div>
            </div>
            <div style="font-size:12px;line-height:1.55;color:#e2e8f0;margin-bottom:6px;">
                <b>📍 प्रमुख बाजार व खरेदी केंद्रे:</b> ${active.markets} (तुमचे लोकेशन: ${loc})
            </div>
            <div style="font-size:12px;line-height:1.55;color:#e2e8f0;margin-bottom:6px;">
                <b>📦 प्रतवारी व पॅकिंग/वजन निकष:</b> ${active.grading}
            </div>
            <div style="font-size:12px;line-height:1.55;color:#fde68a;">
                <b>💡 विक्री व दर मार्गदर्शक:</b> ${active.advice}
            </div>
            <div style="font-size:11px;color:#94a3b8;margin-top:8px;">
                * प्रत्यक्ष दैनिक बाजारभाव/एक्सपोर्ट दर रोज बदलतात; व्यवहारापूर्वी संबंधित APMC/खरेदी केंद्राशी खात्री करा.
            </div>
        `;

        const dSpeak = document.getElementById("kmDetailSpeakBtn");
        if (dSpeak) {
            dSpeak.addEventListener("click", () => {
                speakMarathi(`${active.name}. प्रमुख बाजार: ${active.markets}. प्रतवारी: ${active.grading}. सल्ला: ${active.advice}`);
            });
        }

        const q = (st.searchQuery || "").trim().toLowerCase();
        const filtered = q
            ? MAHARASHTRA_CROPS.filter((c) =>
                c.name.toLowerCase().includes(q) ||
                c.category.toLowerCase().includes(q) ||
                c.markets.toLowerCase().includes(q)
            )
            : MAHARASHTRA_CROPS;

        allGrid.innerHTML = (filtered.length ? filtered : MAHARASHTRA_CROPS).map((c) => `
            <div data-card-crop="${c.name}"
                style="padding:11px;border-radius:12px;background:#0b1220;border:1px solid ${c.name === active.name ? "#34d399" : "#1e293b"};cursor:pointer;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:4px;">
                    <div style="font-weight:800;font-size:13px;color:#f8fafc;">${c.icon} ${c.name}</div>
                    <button type="button" data-speak-crop="${c.name}" title="ऐका"
                        style="padding:2px 7px;border-radius:999px;border:1px solid #334155;background:#1e293b;color:#a7f3d0;font-size:11px;cursor:pointer;">
                        🔊
                    </button>
                </div>
                <div style="font-size:11px;color:#6ee7b7;margin-bottom:4px;">${c.category}</div>
                <div style="font-size:11px;color:#cbd5e1;line-height:1.4;margin-bottom:5px;"><b>मार्केट:</b> ${c.markets}</div>
                <div style="font-size:11px;color:#94a3b8;line-height:1.35;"><b>प्रतवारी/पॅकिंग:</b> ${c.grading}</div>
            </div>
        `).join("");

        allGrid.querySelectorAll("[data-speak-crop]").forEach((spkBtn) => {
            spkBtn.addEventListener("click", (ev) => {
                ev.stopPropagation();
                const cName = spkBtn.getAttribute("data-speak-crop");
                const obj = MAHARASHTRA_CROPS.find((x) => x.name === cName);
                if (obj) {
                    speakMarathi(`${obj.name}. प्रमुख बाजार: ${obj.markets}. सल्ला: ${obj.advice}`);
                }
            });
        });

        allGrid.querySelectorAll("[data-card-crop]").forEach((cardEl) => {
            cardEl.addEventListener("click", () => {
                const cName = cardEl.getAttribute("data-card-crop");
                const nextSt = readJson(MARKET_STATE_KEY, {});
                nextSt.selectedCropName = cName;
                writeJson(MARKET_STATE_KEY, nextSt);
                renderMarketHub();
                detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
            });
        });
    }

    function findDashboardGrid() {
        const headings = Array.from(document.querySelectorAll("div, h1, h2, h3, h4, span, p, button, a"));
        const target = headings.find((el) => {
            const t = (el.innerText || "").trim();
            return el.children.length <= 2 && t.length > 0 && t.length < 30 && /^(पीक निवडा|माझ्या नोंदी|जमीन मोजणी|हवामान)$/i.test(t);
        });
        if (!target) return null;
        let parent = target.parentElement;
        for (let i = 0; i < 4 && parent; i++) {
            const style = window.getComputedStyle(parent);
            if (style.display === "grid" || style.display === "flex") return parent;
            parent = parent.parentElement;
        }
        return target.parentElement ? target.parentElement.parentElement : null;
    }

    function addDashboardMarketCard() {
        if (document.getElementById("kisanMarketDashboardCard")) return;

        const card = document.createElement("div");
        card.id = "kisanMarketDashboardCard";
        card.style.cssText = [
            "cursor:pointer",
            "padding:18px",
            "border-radius:18px",
            "background:linear-gradient(145deg, rgba(16,185,129,0.16), rgba(15,23,42,0.92))",
            "border:1px solid rgba(52, 211, 153, 0.5)",
            "color:#f8fafc",
            "display:flex",
            "flex-direction:column",
            "gap:6px"
        ].join(";");

        card.innerHTML = `
            <div style="font-size:22px;line-height:1;">📊</div>
            <div style="font-size:16px;font-weight:800;color:#6ee7b7;">बाजार भाव</div>
            <div style="font-size:12px;color:#cbd5e1;line-height:1.45;">
                महाराष्ट्रातील सर्व पिकांची मार्केट, प्रतवारी व विक्री मार्गदर्शिका उघडा
            </div>
        `;

        card.addEventListener("click", () => {
            ensureMarketHub();
            const hub = document.getElementById("kisanMarketHubSection");
            const willOpen = hub.style.display !== "block";
            hub.style.display = willOpen ? "block" : "none";
            if (!willOpen) stopMarathiSpeech();
            if (willOpen) {
                const activeCrop = getCurrentCrop();
                const st = readJson(MARKET_STATE_KEY, {});
                if (activeCrop && !st.selectedCropName) {
                    const hit = matchCropObj(activeCrop);
                    if (hit) st.selectedCropName = hit.name;
                    writeJson(MARKET_STATE_KEY, st);
                }
                renderMarketHub();
                hub.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        });

        const grid = findDashboardGrid();
        if (grid) {
            grid.appendChild(card);
        } else {
            const anchor = document.getElementById("kisanLandMemoryPanel");
            if (anchor && anchor.parentElement) {
                anchor.insertAdjacentElement("beforebegin", card);
            } else {
                document.body.prepend(card);
            }
        }
    }

    const prevFetch = window.fetch;
    window.fetch = async function(input, init) {
        let rawUserQuestion = "";
        let prevUserQ = "";
        let liveWeatherSnap = null;
        try {
            const url = typeof input === "string" ? input : (input && input.url) || "";
            if (init && init.method && init.method.toUpperCase() === "POST" && typeof init.body === "string" && !/login|auth|token/i.test(url)) {
                const parsed = JSON.parse(init.body);
                const key = ["message", "prompt", "question", "text"].find((k) => typeof parsed[k] === "string");
                if (key && !parsed[key].includes("किसान_साथी_संदर्भ:")) {
                    rawUserQuestion = parsed[key].trim();
                    prevUserQ = getPreviousUserQuestion(rawUserQuestion);
                    recordUserQuestion(rawUserQuestion);
                    liveWeatherSnap = await navigateAppByCommand(rawUserQuestion);

                    const publicCtx = collectSafePublicContext();
                    const prevHint = isAskingForPreviousQuestion(rawUserQuestion) && prevUserQ
                        ? `आधी विचारलेला प्रश्न: "${prevUserQ}". `
                        : "";
                    const weatherRule = liveWeatherSnap && liveWeatherSnap.ok
                        ? `लाइव्ह_GPS_हवामान: ठिकाण=${liveWeatherSnap.place}, तापमान=${liveWeatherSnap.temp}°C (कमाल ${liveWeatherSnap.maxTemp}°/किमान ${liveWeatherSnap.minTemp}°C), आर्द्रता=${liveWeatherSnap.humidity}%, पाऊस_शक्यता=${liveWeatherSnap.rainProb}%, वारा=${liveWeatherSnap.wind}km/h. फक्त हेच खरे आकडे वापरा.`
                        : (liveWeatherSnap && !liveWeatherSnap.ok
                            ? `GPS_हवामान_स्थिती: ${liveWeatherSnap.error}`
                            : "");

                    const instruction = [
                        `किसान_साथी_संदर्भ: ${publicCtx}`,
                        prevHint ? `मागचा_प्रश्न: ${prevHint}` : "",
                        weatherRule,
                        "नियम: फक्त एकच सलग चॅट धागा आहे. सुरुवातीला स्वतःची किंवा ओनरची ओळख/प्रस्तावना देऊ नको; थेट विषयाचे उत्तर दे. पासवर्ड, API की किंवा अंतर्गत रचना कधीही उघड करू नको."
                    ].filter(Boolean).join(" | ");

                    parsed[key] = `${parsed[key]}\n\n[${instruction}]`;
                    init = Object.assign({}, init, { body: JSON.stringify(parsed) });
                }
            }
        } catch (e) {}

        const response = await prevFetch.apply(this, arguments);
        try {
            if (rawUserQuestion && response && response.clone) {
                const cloned = response.clone();
                const contentType = cloned.headers.get("content-type") || "";
                if (contentType.includes("application/json")) {
                    const data = await cloned.json();
                    const ansField = ["answer", "reply", "response", "text", "message"].find((f) => typeof data[f] === "string");
                    if (ansField) {
                        let cleaned = cleanBoilerplateIntro(data[ansField]);
                        if (isAskingForPreviousQuestion(rawUserQuestion) && prevUserQ && !cleaned.includes(prevUserQ)) {
                            cleaned = `तुम्ही आधी **"${prevUserQ}"** हा प्रश्न विचारला होता.\n\n${cleaned}`;
                        }
                        recordAssistantAnswer(cleaned);
                        if (cleaned !== data[ansField]) {
                            data[ansField] = cleaned;
                            return new Response(JSON.stringify(data), {
                                status: response.status,
                                statusText: response.statusText,
                                headers: response.headers
                            });
                        }
                    }
                }
            }
        } catch (e) {}
        return response;
    };

    function bootAllMarketHub() {
        injectFuturisticTheme();
        scrubDefaultIntroInDom();
        addDashboardMarketCard();
        ensureMarketHub();
        renderMarketHub();
        ensureGeminiStyleBottomBar();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", bootAllMarketHub);
    } else {
        bootAllMarketHub();
    }
    setTimeout(bootAllMarketHub, 450);
    setInterval(scrubDefaultIntroInDom, 900);
})();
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

    rows = [dict(r) for r in cur.execute("SELECT * FROM land_surveys ORDER BY id DESC")]
    conn.close()
    return jsonify({"owner": OWNER_NAME, "surveys": rows})


@app.route("/api/crops", methods=["POST"])
def api_crops():
    init_db()
    body = request.get_json(silent=True) or {}
    crop_id = (body.get("crop_id") or "").strip()
    if not crop_id:
        return jsonify({"ok": False})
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
    loc_name = (body.get("loc_name") or "पालखेड / दिंडोरी, नाशिक").strip()
    image_data_url = (body.get("image_data_url") or "").strip()
    ans = smart_assistant_reply(q, crop_name, acres, loc_name, image_data_url=image_data_url)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT INTO assistant_logs (question, answer) VALUES (?, ?)", (q or "[फोटो प्रश्न]", ans))
    conn.commit()
    conn.close()
    return jsonify({"owner": OWNER_NAME, "answer": ans})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
