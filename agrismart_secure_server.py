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
                font-size: 22px;
                font-weight: 700;
                margin-bottom: 6px;
            }

            .welcome-text {
                color: var(--text-muted);
                font-size: 15px;
            }

            .quick-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
                gap: 14px;
                margin-top: 16px;
            }

            .quick-btn {
                background: var(--bg-soft);
                border: 1px solid var(--border);
                border-radius: 14px;
                padding: 16px;
                color: var(--text-main);
                text-align: left;
                cursor: pointer;
                transition: border-color 0.2s ease, transform 0.15s ease;
            }

            .quick-btn:hover {
                border-color: rgba(22, 163, 74, 0.7);
                transform: translateY(-1px);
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

            .guide-box {
                background: var(--bg-soft);
                border-left: 4px solid var(--accent);
                border-radius: 10px;
                padding: 14px 16px;
                font-size: 15px;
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
            <!-- १. स्वागत आणि सोपी सुरुवात -->
            <section class="card">
                <h1 class="welcome-title">नमस्कार शेतकरी बांधवांनो</h1>
                <p class="welcome-text">
                    ॲप वापरण्याचा सराव नसला तरी काळजी करू नका. खालीलपैकी कोणत्याही एका सोप्या पर्यायावर क्लिक करा—पुढची पायरी तुम्हाला लगेच दिसेल.
                </p>

                <div class="quick-grid">
                    <button class="quick-btn" onclick="selectGuide('land')">
                        <span class="quick-icon">📐</span>
                        <span class="quick-name">माझी जमीन व मोजणी</span>
                        <span class="quick-desc">शेताची माहिती व मोजणी सोप्या पद्धतीने</span>
                    </button>

                    <button class="quick-btn" onclick="selectGuide('weather')">
                        <span class="quick-icon">🌦️</span>
                        <span class="quick-name">आजचे हवामान व सल्ला</span>
                        <span class="quick-desc">पाऊस, तापमान आणि कामाचे नियोजन</span>
                    </button>

                    <button class="quick-btn" onclick="selectGuide('crop')">
                        <span class="quick-icon">🌱</span>
                        <span class="quick-name">पीक व रोग मदत</span>
                        <span class="quick-desc">रोग, कीड आणि खत माहिती सोप्या भाषेत</span>
                    </button>

                    <button class="quick-btn" onclick="selectGuide('records')">
                        <span class="quick-icon">📒</span>
                        <span class="quick-name">माझ्या नोंदी व खर्च</span>
                        <span class="quick-desc">कामाची व खर्चाची छोटी नोंद सुरक्षित ठेवा</span>
                    </button>
                </div>
            </section>

            <!-- २. थेट मार्गदर्शक पट्टी -->
            <section class="card">
                <div class="section-head">पुढे काय करायचे? (सोपे मार्गदर्शन)</div>
                <div class="guide-box" id="guide-box">
                    सुरुवात करण्यासाठी वरील चारपैकी कोणत्याही एका बटणावर क्लिक करा. प्रत्येक पायरी सोप्या शब्दांत समजावून सांगितली जाईल.
                </div>
            </section>

            <!-- ३. हलकी आणि सुरक्षित नोंद -->
            <section class="card">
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
            const guides = {
                land: "पायरी १: तुमच्या शेताचा गट नंबर किंवा हद्द लक्षात घ्या. पुढील टप्प्यात आपण नकाशा आणि मोजणीचा भाग सोप्या बटणांसह येथे जोडणार आहोत.",
                weather: "पायरी १: शेतातील कोणतेही काम करण्यापूर्वी आजचे तापमान, वारा आणि पावसाची शक्यता पाहणे फायद्याचे ठरते.",
                crop: "पायरी १: पानांवर किंवा पिकावर वेगळे डाग किंवा किडी दिसल्यास काय करायचे याचे सोपे टप्पे आपण या विभागात मांडणार आहोत.",
                records: "पायरी १: खत, बियाणे किंवा मजुरीचा छोटासा तपशील खाली लिहून जतन करता येतो—त्यामुळे वर्षअखेरीस हिशोब सोपा होतो."
            };

            function selectGuide(key) {
                document.getElementById("guide-box").innerText = guides[key];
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

