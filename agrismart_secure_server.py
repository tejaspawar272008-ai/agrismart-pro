import os
import sqlite3
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-in-production")


def init_db():
  conn = sqlite3.connect("agrismart_front.db")
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            last_module TEXT NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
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


@app.route("/")
def index():
  html_template = """
    <!DOCTYPE html>
    <html lang="mr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>किसान साथी — मुख्य डॅशबोर्ड</title>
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

            html {
                scroll-behavior: smooth;
            }

            body {
                background: linear-gradient(180deg, #0b111a 0%, var(--bg-main) 100%);
                color: var(--text-main);
                min-height: 100vh;
                line-height: 1.65;
            }

            .header {
                background: rgba(21, 32, 48, 0.95);
                border-bottom: 1px solid var(--border);
                padding: 14px 20px;
                position: sticky;
                top: 0;
                z-index: 10;
            }

            .header-inner {
                max-width: 1040px;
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

            .brand-title {
                font-size: 19px;
                font-weight: 700;
            }

            .brand-sub {
                font-size: 12px;
                color: var(--text-muted);
            }

            .header-actions {
                display: flex;
                align-items: center;
                gap: 10px;
            }

            .view-btn {
                background: var(--bg-soft);
                color: var(--text-main);
                border: 1px solid var(--border);
                border-radius: 999px;
                padding: 6px 13px;
                font-size: 12px;
                font-weight: 600;
                cursor: pointer;
            }

            .view-btn.active {
                background: rgba(22, 163, 74, 0.22);
                border-color: rgba(22, 163, 74, 0.7);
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
                max-width: 1040px;
                margin: 24px auto;
                padding: 0 18px 40px;
                display: flex;
                flex-direction: column;
                gap: 20px;
                transition: max-width 0.25s ease;
            }

            body.phone-preview .wrap {
                max-width: 420px;
            }

            body.phone-preview .quick-grid {
                grid-template-columns: 1fr;
            }

            .card {
                background: var(--bg-card);
                border: 1px solid var(--border);
                border-radius: 16px;
                padding: 20px;
                box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
            }

            .welcome-title {
                font-size: 23px;
                font-weight: 700;
                margin-bottom: 4px;
            }

            .respect-line {
                color: #86efac;
                font-size: 14px;
                font-weight: 600;
                margin-bottom: 12px;
            }

            .quick-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
                gap: 14px;
                margin-top: 10px;
            }

            .quick-btn {
                background: var(--bg-soft);
                border: 1px solid var(--border);
                border-radius: 14px;
                padding: 16px;
                color: var(--text-main);
                text-align: left;
                cursor: pointer;
                transition: border-color 0.25s ease, transform 0.25s ease, background 0.25s ease;
            }

            .quick-btn:hover, .quick-btn.active {
                border-color: rgba(22, 163, 74, 0.85);
                background: rgba(22, 163, 74, 0.14);
                transform: translateY(-2px);
            }

            .quick-icon {
                font-size: 22px;
                display: block;
                margin-bottom: 8px;
            }

            .quick-name {
                font-size: 16px;
                font-weight: 700;
                display: block;
                margin-bottom: 4px;
            }

            .quick-desc {
                font-size: 13px;
                color: var(--text-muted);
                display: block;
            }

            .section-head {
                font-size: 17px;
                font-weight: 700;
                margin-bottom: 12px;
                color: #86efac;
            }

            .module-box {
                background: var(--bg-soft);
                border-left: 4px solid var(--accent);
                border-radius: 12px;
                padding: 16px;
                font-size: 15px;
                opacity: 1;
                transform: translateY(0);
                transition: opacity 0.35s ease, transform 0.35s ease;
            }

            .module-box.transitioning {
                opacity: 0.15;
                transform: translateY(8px);
            }

            .module-meta {
                margin-top: 10px;
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 10px;
            }

            .mini-pill {
                background: var(--bg-main);
                border: 1px solid var(--border);
                border-radius: 10px;
                padding: 10px 12px;
                font-size: 13px;
                color: var(--text-muted);
            }

            .mini-pill strong {
                display: block;
                color: var(--text-main);
                font-size: 14px;
                margin-top: 2px;
            }

            .moved-hint {
                margin-top: 14px;
                font-size: 13px;
                color: var(--text-muted);
            }
        </style>
    </head>
    <body>
        <header class="header">
            <div class="header-inner">
                <div class="brand">
                    <div class="logo">🌾</div>
                    <div>
                        <div class="brand-title">किसान साथी</div>
                        <div class="brand-sub">शेतकऱ्यांसाठी सोपा आणि विश्वासार्ह मुख्य डॅशबोर्ड</div>
                    </div>
                </div>
                <div class="header-actions">
                    <button class="view-btn" id="phone-toggle" onclick="togglePhonePreview()">फोन व्ह्यू</button>
                    <div class="tag">मुख्य पान • २०२७ तयारी</div>
                </div>
            </div>
        </header>

        <main class="wrap">
            <section class="card">
                <h1 class="welcome-title">नमस्कार शेतकरी</h1>
                <div class="respect-line">अन्नदात्याच्या कष्टाला मनापासून सलाम.</div>

                <div class="quick-grid">
                    <button class="quick-btn active" id="btn-land" onclick="openModule('land', 'btn-land')">
                        <span class="quick-icon">📐</span>
                        <span class="quick-name">जमीन मोजणी</span>
                        <span class="quick-desc">गट नंबर व क्षेत्रफळ माहिती</span>
                    </button>

                    <button class="quick-btn" id="btn-weather" onclick="openModule('weather', 'btn-weather')">
                        <span class="quick-icon">🌦️</span>
                        <span class="quick-name">हवामान व सल्ला</span>
                        <span class="quick-desc">पाऊस, तापमान व कामाची वेळ</span>
                    </button>

                    <button class="quick-btn" id="btn-crop" onclick="openModule('crop', 'btn-crop')">
                        <span class="quick-icon">🌱</span>
                        <span class="quick-name">पीक व रोग मदत</span>
                        <span class="quick-desc">कीड, रोग व खत मार्गदर्शन</span>
                    </button>

                    <button class="quick-btn" id="btn-records" onclick="openModule('records', 'btn-records')">
                        <span class="quick-icon">📒</span>
                        <span class="quick-name">माझ्या नोंदी</span>
                        <span class="quick-desc">खर्च व कामाची माहिती</span>
                    </button>
                </div>
            </section>

            <section class="card" id="module-section">
                <div class="section-head" id="module-heading">जमीन मोजणी — विभाग बॉक्स</div>
                <div class="module-box" id="module-box">
                    <div id="module-summary">
                        शेताच्या मोजणीचा हा मुख्य बॉक्स आहे. पुढील टप्प्यात येथे गट नंबर, नकाशा आणि क्षेत्रफळाची सोपी मोजणी जोडली जाईल.
                    </div>
                    <div class="module-meta" id="module-meta">
                        <div class="mini-pill">भाग क्रमांक<strong>०१ • जमीन मोजणी</strong></div>
                        <div class="mini-pill">मोजणी पद्धत<strong>सोपी व स्पष्ट पायरी</strong></div>
                        <div class="mini-pill">स्थिती<strong>पुढील टप्प्यासाठी तयार</strong></div>
                    </div>
                </div>
                <p class="moved-hint">
                    ॲप वापरण्याचा सराव नसला तरी काळजी करू नका. खालीलपैकी कोणत्याही एका सोप्या पर्यायावर क्लिक करा—पुढची पायरी तुम्हाला लगेच दिसेल.
                </p>
            </section>
        </main>

        <script>
            const modules = {
                land: {
                    heading: "जमीन मोजणी — विभाग बॉक्स",
                    summary: "शेताच्या मोजणीचा हा मुख्य बॉक्स आहे. पुढील टप्प्यात येथे गट नंबर, नकाशा आणि क्षेत्रफळाची सोपी मोजणी जोडली जाईल.",
                    meta: [
                        ["भाग क्रमांक", "०१ • जमीन मोजणी"],
                        ["मोजणी पद्धत", "सोपी व स्पष्ट पायरी"],
                        ["स्थिती", "पुढील टप्प्यासाठी तयार"]
                    ]
                },
                weather: {
                    heading: "हवामान व सल्ला — विभाग बॉक्स",
                    summary: "हवामान व सल्ला बॉक्स उघडला आहे. शेतातील काम करण्यापूर्वी तापमान, वारा आणि पावसाची शक्यता पाहून योग्य वेळ ठरवता येईल.",
                    meta: [
                        ["भाग क्रमांक", "०२ • हवामान व सल्ला"],
                        ["मुख्य लक्ष", "पाऊस, वारा व तापमान"],
                        ["स्थिती", "सल्ला मॉड्यूलसाठी तयार"]
                    ]
                },
                crop: {
                    heading: "पीक व रोग मदत — विभाग बॉक्स",
                    summary: "पीक व रोग मदत बॉक्स उघडला आहे. पिकावरील डाग, किडी आणि खतांची माहिती सोप्या भाषेत टप्प्याटप्प्याने येथे जोडली जाईल.",
                    meta: [
                        ["भाग क्रमांक", "०३ • पीक व रोग मदत"],
                        ["मुख्य लक्ष", "रोग, कीड व खत माहिती"],
                        ["स्थिती", "पीक मार्गदर्शनासाठी तयार"]
                    ]
                },
                records: {
                    heading: "माझ्या नोंदी — विभाग बॉक्स",
                    summary: "माझ्या नोंदी बॉक्स उघडला आहे. शेतातील कामाचा आणि खर्चाचा हिशोब ठेवण्याचा हा विभाग पुढील टप्प्यात येथे पूर्ण केला जाईल.",
                    meta: [
                        ["भाग क्रमांक", "०४ • माझ्या नोंदी"],
                        ["मुख्य लक्ष", "काम व खर्च माहिती"],
                        ["स्थिती", "पुढील टप्प्यासाठी तयार"]
                    ]
                }
            };

            function escapeHtml(str) {
                return String(str)
                    .replace(/&/g, "&amp;")
                    .replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;")
                    .replace(/"/g, "&quot;");
            }

            function togglePhonePreview() {
                document.body.classList.toggle("phone-preview");
                const btn = document.getElementById("phone-toggle");
                btn.classList.toggle("active");
            }

            function openModule(key, btnId) {
                document.querySelectorAll(".quick-btn").forEach(btn => btn.classList.remove("active"));
                const activeBtn = document.getElementById(btnId);
                if (activeBtn) activeBtn.classList.add("active");

                const item = modules[key];
                if (!item) return;

                const box = document.getElementById("module-box");
                const section = document.getElementById("module-section");

                box.classList.add("transitioning");
                setTimeout(() => {
                    document.getElementById("module-heading").innerText = item.heading;
                    document.getElementById("module-summary").innerText = item.summary;
                    document.getElementById("module-meta").innerHTML = item.meta
                        .map(([k, v]) => `<div class="mini-pill">${escapeHtml(k)}<strong>${escapeHtml(v)}</strong></div>`)
                        .join("");
                    box.classList.remove("transitioning");
                }, 140);

                if (section) {
                    section.scrollIntoView({ behavior: "smooth", block: "nearest" });
                }
            }
        </script>
    </body>
    </html>
    """
  return render_template_string(html_template)


@app.route("/health")
def health():
  return jsonify({"status": "ok"})


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=5000)
