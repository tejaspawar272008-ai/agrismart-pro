import os
import sqlite3
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-in-production")


def init_db():
  conn = sqlite3.connect("agrismart_front.db")
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS quick_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            note_text TEXT NOT NULL,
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
                --accent-hover: #15803d;
                --gold: #eab308;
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
                padding: 16px 20px;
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
            }

            .brand {
                display: flex;
                align-items: center;
                gap: 12px;
            }

            .logo {
                width: 44px;
                height: 44px;
                border-radius: 12px;
                background: rgba(22, 163, 74, 0.18);
                border: 1px solid rgba(22, 163, 74, 0.45);
                display: grid;
                place-items: center;
                font-size: 22px;
            }

            .brand-title {
                font-size: 20px;
                font-weight: 700;
            }

            .brand-sub {
                font-size: 12px;
                color: var(--text-muted);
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
                grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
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

            .note-form {
                display: grid;
                grid-template-columns: 1fr;
                gap: 12px;
                margin-top: 12px;
            }

            @media (min-width: 700px) {
                .note-form {
                    grid-template-columns: 180px 1fr auto;
                }
            }

            select, input {
                background: var(--bg-main);
                border: 1px solid var(--border);
                border-radius: 10px;
                padding: 11px 12px;
                color: var(--text-main);
                font-size: 14px;
            }

            .save-btn {
                background: var(--accent);
                color: #ffffff;
                border: none;
                border-radius: 10px;
                padding: 11px 18px;
                font-size: 14px;
                font-weight: 700;
                cursor: pointer;
            }

            .save-btn:hover {
                background: var(--accent-hover);
            }

            .notes-list {
                margin-top: 14px;
                display: flex;
                flex-direction: column;
                gap: 8px;
            }

            .note-item {
                background: var(--bg-soft);
                border: 1px solid var(--border);
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 14px;
                display: flex;
                justify-content: space-between;
                gap: 10px;
            }

            .msg {
                margin-top: 8px;
                font-size: 13px;
                color: #86efac;
                min-height: 18px;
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
                <div class="tag">मुख्य पान • २०२७ तयारी</div>
            </div>
        </header>

        <main class="wrap">
            <!-- १. स्वागत आणि ४ सोपी मुख्य बटणे -->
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
                        <span class="quick-desc">खर्च व कामाची सुरक्षित नोंद</span>
                    </button>
                </div>
            </section>

            <!-- २. निवडलेल्या भागाचा स्वतंत्र आणि हळूहळू बदलणारा बॉक्स -->
            <section class="card" id="module-section">
                <div class="section-head" id="module-heading">जमीन मोजणी — विभाग बॉक्स</div>
                <div class="module-box" id="module-box">
                    <div id="module-summary">
                        शेताच्या मोजणीचा हा मुख्य बॉक्स आहे. पुढील टप्प्यात येथे गट नंबर, नकाशा आणि एकर/गुंठे मोजणी सोप्या पद्धतीने जोडली जाईल.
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

            <!-- ३. हलकी आणि सुरक्षित नोंद -->
            <section class="card" id="notes-section">
                <div class="section-head">लहानशी नोंद ठेवा (कमी स्टोरेजमध्ये सुरक्षित)</div>
                <form class="note-form" onsubmit="saveNote(event)">
                    <select id="note-category">
                        <option value="जमीन">जमीन</option>
                        <option value="हवामान">हवामान</option>
                        <option value="पीक">पीक</option>
                        <option value="खर्च">खर्च</option>
                    </select>
                    <input type="text" id="note-text" maxlength="160" placeholder="उदा. आज फवारणीची नोंद किंवा खताची माहिती..." required>
                    <button type="submit" class="save-btn">नोंद जतन करा</button>
                </form>
                <div class="msg" id="note-msg"></div>
                <div class="notes-list" id="notes-list"></div>
            </section>
        </main>

        <script>
            const modules = {
                land: {
                    heading: "जमीन मोजणी — विभाग बॉक्स",
                    summary: "शेताच्या मोजणीचा हा मुख्य बॉक्स आहे. पुढील टप्प्यात येथे गट नंबर, नकाशा आणि एकर/गुंठे मोजणी सोप्या पद्धतीने जोडली जाईल.",
                    meta: [
                        ["भाग क्रमांक", "०१ • जमीन मोजणी"],
                        ["मोजणी पद्धत", "सोपी व स्पष्ट पायरी"],
                        ["स्थिती", "पुढील टप्प्यासाठी तयार"]
                    ],
                    category: "जमीन",
                    scrollToNotes: false
                },
                weather: {
                    heading: "हवामान व सल्ला — विभाग बॉक्स",
                    summary: "हवामान व सल्ला बॉक्स उघडला आहे. शेतातील काम करण्यापूर्वी तापमान, वारा आणि पावसाची शक्यता पाहून योग्य वेळ ठरवता येईल.",
                    meta: [
                        ["भाग क्रमांक", "०२ • हवामान व सल्ला"],
                        ["मुख्य लक्ष", "पाऊस, वारा व तापमान"],
                        ["स्थिती", "सल्ला मॉड्यूलसाठी तयार"]
                    ],
                    category: "हवामान",
                    scrollToNotes: false
                },
                crop: {
                    heading: "पीक व रोग मदत — विभाग बॉक्स",
                    summary: "पीक व रोग मदत बॉक्स उघडला आहे. पिकावरील डाग, किडी आणि खतांची माहिती सोप्या भाषेत टप्प्याटप्प्याने येथे जोडली जाईल.",
                    meta: [
                        ["भाग क्रमांक", "०३ • पीक व रोग मदत"],
                        ["मुख्य लक्ष", "रोग, कीड व खत माहिती"],
                        ["स्थिती", "पीक मार्गदर्शनासाठी तयार"]
                    ],
                    category: "पीक",
                    scrollToNotes: false
                },
                records: {
                    heading: "माझ्या नोंदी — विभाग बॉक्स",
                    summary: "माझ्या नोंदी बॉक्स उघडला आहे. खत, बियाणे, मजुरी किंवा कामाचा छोटा तपशील खालील नोंदीमध्ये कमी स्टोरेजमध्ये सुरक्षित जतन करता येतो.",
                    meta: [
                        ["भाग क्रमांक", "०४ • माझ्या नोंदी"],
                        ["स्टोरेज", "हलका SQLite डेटाबेस"],
                        ["स्थिती", "खालील नोंदीशी जोडलेले"]
                    ],
                    category: "खर्च",
                    scrollToNotes: true
                }
            };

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

                    const catSelect = document.getElementById("note-category");
                    if (catSelect && item.category) {
                        catSelect.value = item.category;
                    }

                    box.classList.remove("transitioning");
                }, 140);

                const targetEl = item.scrollToNotes ? document.getElementById("notes-section") : section;
                if (targetEl) {
                    targetEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
                }
            }

            async function loadNotes() {
                try {
                    const res = await fetch("/api/notes");
                    const data = await res.json();
                    const list = document.getElementById("notes-list");
                    list.innerHTML = "";
                    data.notes.forEach(item => {
                        const row = document.createElement("div");
                        row.className = "note-item";
                        row.innerHTML = `<span><strong>[${escapeHtml(item.category)}]</strong> ${escapeHtml(item.note_text)}</span><span style="color:#9fb0c7;font-size:12px;">${escapeHtml(item.created_at)}</span>`;
                        list.appendChild(row);
                    });
                } catch (e) {}
            }

            function escapeHtml(str) {
                return String(str)
                    .replace(/&/g, "&amp;")
                    .replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;")
                    .replace(/"/g, "&quot;");
            }

            async function saveNote(event) {
                event.preventDefault();
                const category = document.getElementById("note-category").value;
                const noteText = document.getElementById("note-text").value.trim();
                if (!noteText) return;

                const res = await fetch("/api/notes", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ category: category, note_text: noteText })
                });
                const data = await res.json();
                document.getElementById("note-msg").innerText = data.message || "नोंद जतन झाली.";
                document.getElementById("note-text").value = "";
                loadNotes();
            }

            window.onload = loadNotes;
        </script>
    </body>
    </html>
    """
  return render_template_string(html_template)


@app.route("/api/notes", methods=["GET"])
def get_notes():
  conn = sqlite3.connect("agrismart_front.db")
  conn.row_factory = sqlite3.Row
  cursor = conn.cursor()
  cursor.execute(
      "SELECT category, note_text, created_at FROM quick_notes ORDER BY id DESC"
      " LIMIT 10"
  )
  rows = [dict(r) for r in cursor.fetchall()]
  conn.close()
  return jsonify({"notes": rows})


@app.route("/api/notes", methods=["POST"])
def create_note():
  payload = request.get_json(silent=True) or {}
  allowed = {"जमीन", "हवामान", "पीक", "खर्च"}
  category = str(payload.get("category", "")).strip()
  note_text = str(payload.get("note_text", "")).strip()

  if category not in allowed or not note_text:
    return jsonify({"message": "कृपया योग्य विभाग आणि नोंद टाका."}), 400

  note_text = note_text[:160]

  conn = sqlite3.connect("agrismart_front.db")
  cursor = conn.cursor()
  cursor.execute(
      "INSERT INTO quick_notes (category, note_text) VALUES (?, ?)",
      (category, note_text),
  )
  conn.commit()
  conn.close()
  return jsonify({"message": "नोंद सुरक्षित जतन झाली."}), 201


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=5000)
