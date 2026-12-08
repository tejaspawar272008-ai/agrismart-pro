import sqlite3
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)


def init_db():
  conn = sqlite3.connect("agrismart.db")
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS farm_body_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
  conn.commit()
  conn.close()


init_db()


@app.route("/")
def index():
  html_template = """
    <!DOCTYPE html>
    <html lang="mr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AgriSmart Classic Pro</title>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet">
        <style>
            :root {
                --bg-canvas: #0b111e;
                --bg-surface: #121b2e;
                --bg-elevated: #18243d;
                --border-subtle: rgba(148, 163, 184, 0.16);
                --border-gold: rgba(212, 175, 55, 0.35);
                --text-primary: #f8fafc;
                --text-secondary: #94a3b8;
                --emerald: #10b981;
                --emerald-deep: #065f46;
                --gold: #eab308;
            }

            * {
                box-sizing: border-box;
                margin: 0;
                padding: 0;
                font-family: 'Noto Sans Devanagari', 'Plus Jakarta Sans', sans-serif;
            }

            body {
                background: radial-gradient(circle at top right, #132238 0%, var(--bg-canvas) 55%);
                color: var(--text-primary);
                min-height: 100vh;
                line-height: 1.6;
            }

            /* Top Classic Navigation Bar */
            .topbar {
                background: rgba(11, 17, 30, 0.92);
                backdrop-filter: blur(10px);
                border-bottom: 1px solid var(--border-subtle);
                padding: 16px 28px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                position: sticky;
                top: 0;
                z-index: 1000;
            }

            .brand-wrap {
                display: flex;
                align-items: center;
                gap: 14px;
            }

            .brand-logo {
                width: 42px;
                height: 42px;
                border-radius: 12px;
                background: linear-gradient(135deg, var(--emerald-deep), var(--emerald));
                border: 1px solid var(--border-gold);
                display: grid;
                place-items: center;
                font-size: 20px;
                box-shadow: 0 6px 18px rgba(16, 185, 129, 0.2);
            }

            .brand-title {
                font-size: 19px;
                font-weight: 700;
                letter-spacing: 0.2px;
            }

            .brand-subtitle {
                font-size: 12px;
                color: var(--text-secondary);
            }

            .edition-pill {
                padding: 6px 14px;
                border-radius: 999px;
                font-size: 12px;
                font-weight: 600;
                color: #fde68a;
                background: rgba(234, 179, 8, 0.12);
                border: 1px solid var(--border-gold);
            }

            /* Main App Shell */
            .app-shell {
                max-width: 1240px;
                margin: 28px auto;
                padding: 0 20px 40px;
                display: grid;
                grid-template-columns: 1fr;
                gap: 24px;
            }

            @media (min-width: 960px) {
                .app-shell {
                    grid-template-columns: 1.45fr 0.85fr;
                    align-items: start;
                }
            }

            .column {
                display: flex;
                flex-direction: column;
                gap: 24px;
            }

            /* Classic Premium Card */
            .panel {
                background: var(--bg-surface);
                border: 1px solid var(--border-subtle);
                border-radius: 18px;
                padding: 22px;
                box-shadow: 0 14px 34px rgba(0, 0, 0, 0.35);
            }

            .panel-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                padding-bottom: 14px;
                margin-bottom: 18px;
                border-bottom: 1px solid var(--border-subtle);
            }

            .panel-title {
                font-size: 17px;
                font-weight: 700;
                color: var(--text-primary);
            }

            .panel-tag {
                font-size: 11px;
                color: #6ee7b7;
                background: rgba(16, 185, 129, 0.12);
                border: 1px solid rgba(16, 185, 129, 0.28);
                padding: 4px 10px;
                border-radius: 8px;
                font-weight: 600;
            }

            /* Map Frame */
            #map {
                width: 100%;
                height: 430px;
                border-radius: 14px;
                border: 1px solid var(--border-subtle);
                overflow: hidden;
                z-index: 1;
            }

            /* Summary Strip */
            .summary-grid {
                display: grid;
                grid-template-columns: repeat(3, 1fr);
                gap: 14px;
                margin-top: 18px;
            }

            .stat-card {
                background: var(--bg-elevated);
                border: 1px solid var(--border-subtle);
                border-radius: 14px;
                padding: 14px;
            }

            .stat-label {
                font-size: 12px;
                color: var(--text-secondary);
                margin-bottom: 4px;
            }

            .stat-value {
                font-size: 17px;
                font-weight: 700;
                color: var(--text-primary);
            }

            /* Clean Controls & Slots */
            .action-row {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 12px;
                margin-top: 14px;
            }

            .btn {
                border: none;
                border-radius: 12px;
                padding: 13px 16px;
                font-size: 14px;
                font-weight: 700;
                cursor: pointer;
                transition: transform 0.15s ease, opacity 0.15s ease;
            }

            .btn:active {
                transform: scale(0.99);
            }

            .btn-primary {
                background: linear-gradient(135deg, #059669, #10b981);
                color: #ffffff;
            }

            .btn-secondary {
                background: var(--bg-elevated);
                color: var(--text-primary);
                border: 1px solid var(--border-subtle);
            }

            .slot-box {
                background: var(--bg-elevated);
                border: 1px dashed rgba(148, 163, 184, 0.28);
                border-radius: 14px;
                padding: 16px;
                color: var(--text-secondary);
                font-size: 14px;
            }

            .status-line {
                margin-top: 12px;
                font-size: 13px;
                color: #6ee7b7;
                min-height: 20px;
            }
        </style>
    </head>
    <body>
        <header class="topbar">
            <div class="brand-wrap">
                <div class="brand-logo">🌿</div>
                <div>
                    <div class="brand-title">AgriSmart Classic</div>
                    <div class="brand-subtitle">प्रीमियम जिओस्पेशियल व ॲग्री प्लॅटफॉर्म</div>
                </div>
            </div>
            <div class="edition-pill">CLASSIC FOUNDATION</div>
        </header>

        <main class="app-shell">
            <!-- Primary Visual Canvas -->
            <section class="column">
                <div class="panel">
                    <div class="panel-header">
                        <h2 class="panel-title">नकाशा व मुख्य कार्यक्षेत्र</h2>
                        <span class="panel-tag">CORE VIEW</span>
                    </div>

                    <div id="map"></div>

                    <div class="summary-grid">
                        <div class="stat-card">
                            <div class="stat-label">सक्रिय विभाग</div>
                            <div class="stat-value" id="active-module">मुख्य नकाशा</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">सिस्टीम स्थिती</div>
                            <div class="stat-value" style="color: #34d399;">तयार</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">लेआउट मोड</div>
                            <div class="stat-value" style="color: #fde047;">क्लासिक प्रो</div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Control & Modular Extension Column -->
            <aside class="column">
                <div class="panel">
                    <div class="panel-header">
                        <h2 class="panel-title">नियंत्रण पॅनेल</h2>
                        <span class="panel-tag">CONTROLS</span>
                    </div>

                    <div class="slot-box">
                        ॲपचा हा स्वच्छ आणि क्लासिक साचा तयार आहे. इथे आपण टप्प्याटप्प्याने हवे ते मॉड्यूल्स व्यवस्थित जोडणार आहोत.
                    </div>

                    <div class="action-row">
                        <button class="btn btn-primary" onclick="resetMapView()">नकाशा मूळ स्थितीत आणा</button>
                        <button class="btn btn-secondary" onclick="pingCore()">स्थिती तपासा</button>
                    </div>

                    <div class="status-line" id="status-text"></div>
                </div>

                <div class="panel">
                    <div class="panel-header">
                        <h2 class="panel-title">पुढील फीचर्ससाठी राखीव विभाग</h2>
                        <span class="panel-tag">MODULAR SLOT</span>
                    </div>

                    <div class="slot-box">
                        हा विभाग भविष्यातील अ‍ॅड-ऑन फीचर्ससाठी सज्ज ठेवला आहे—जेणेकरून मूळ बॉडी कधीही बिघडणार नाही.
                    </div>
                </div>
            </aside>
        </main>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script>
            const defaultCenter = [19.7515, 75.7139];
            const defaultZoom = 6;

            const map = L.map('map').setView(defaultCenter, defaultZoom);

            L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                attribution: 'Tiles &copy; Esri'
            }).addTo(map);

            function resetMapView() {
                map.setView(defaultCenter, defaultZoom);
                document.getElementById('active-module').innerText = "मुख्य नकाशा";
                document.getElementById('status-text').innerText = "नकाशा मूळ स्थितीत आणला आहे.";
            }

            function pingCore() {
                document.getElementById('status-text').innerText = "मुख्य साचा सुरळीत सुरू आहे.";
            }
        </script>
    </body>
    </html>
    """
  return render_template_string(html_template)


@app.route("/health")
def health():
  return jsonify({"status": "ok", "mode": "classic_foundation"})


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=5000)
