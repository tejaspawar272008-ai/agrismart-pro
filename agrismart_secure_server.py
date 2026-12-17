import json
import os
import sqlite3
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
DB_PATH = os.environ.get("KISAN_DB_PATH", "kisan_futuristic.db")


def init_db():
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()


def ask_gemini_or_fallback(prompt: str) -> str:
    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?{urlencode({'key': GEMINI_API_KEY})}"
            payload = {
                "system_instruction": {
                    "parts": [{
                        "text": "तुम्ही 'किसान साथी' ॲपचे सहाय्यक आहात. सुरुवातीला स्वतःचा किंवा कोणाचाही परिचय देऊ नका; थेट, स्पष्ट आणि उपयुक्त मराठीत उत्तर द्या. औषध/खत/फवारणी असल्यास लेबल व कृषी तज्ज्ञांचा सल्ला घ्या असे सांगा."
                    }]
                },
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4, "maxOutputTokens": 900},
            }
            req = Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                cands = data.get("candidates") or []
                if cands:
                    parts = (cands[0].get("content") or {}).get("parts") or []
                    out = "\n".join(p.get("text", "") for p in parts if isinstance(p.get("text"), str)).strip()
                    if out:
                        return out
        except Exception:
            pass

    return (
        "तुमचा प्रश्न नोंदवला गेला आहे:\n"
        f"“{prompt}”\n\n"
        "• पिकाची अवस्था, मागील खत/पाणी/फवारणी आणि स्थानिक हवामान तपासून पुढील नियोजन करा.\n"
        "• कोणतेही खत किंवा पीक रक्षक वापरण्यापूर्वी लेबलवरील सूचना वाचा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
    )


FUTURISTIC_HTML = """<!DOCTYPE html>
<html lang="mr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>किसान साथी — Futuristic</title>
  <style>
    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }

    :root {
      --bg-dark: #050811;
      --surface: rgba(15, 23, 42, 0.78);
      --surface-strong: #0f172a;
      --border: rgba(52, 211, 153, 0.25);
      --accent: #10b981;
      --accent-glow: rgba(16, 185, 129, 0.35);
      --neon-cyan: #22d3ee;
      --text: #f8fafc;
      --muted: #94a3b8;
    }

    html, body {
      margin: 0;
      padding: 0;
      min-height: 100vh;
      background:
        radial-gradient(circle at 15% 10%, rgba(16, 185, 129, 0.22), transparent 42%),
        radial-gradient(circle at 85% 20%, rgba(34, 211, 238, 0.16), transparent 45%),
        var(--bg-dark);
      color: var(--text);
      font-family: "Noto Sans Devanagari", "Segoe UI", system-ui, sans-serif;
      overflow-x: hidden;
    }

    @keyframes fadeSlideUp {
      from { opacity: 0; transform: translateY(10px); }
      to { opacity: 1; transform: translateY(0); }
    }

    @keyframes pulseRing {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.6); }
      70% { box-shadow: 0 0 0 12px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }

    .shell {
      max-width: 720px;
      margin: 0 auto;
      padding: 14px 14px 96px 14px;
      animation: fadeSlideUp 0.35s ease;
    }

    .top-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 14px 16px;
      border-radius: 20px;
      background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(15, 23, 42, 0.88));
      border: 1px solid var(--border);
      backdrop-filter: blur(16px);
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
      margin-bottom: 14px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .orb {
      width: 44px;
      height: 44px;
      border-radius: 14px;
      background: linear-gradient(135deg, #10b981, #06b6d4);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
      box-shadow: 0 0 18px var(--accent-glow);
    }

    .app-name {
      margin: 0;
      font-size: 18px;
      font-weight: 800;
      letter-spacing: 0.2px;
    }

    .app-tag {
      margin: 2px 0 0 0;
      font-size: 11px;
      color: var(--neon-cyan);
    }

    .pill-badge {
      padding: 6px 11px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: rgba(16, 185, 129, 0.14);
      color: #6ee7b7;
      border: 1px solid rgba(52, 211, 153, 0.35);
    }

    .hero-cards {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }

    .fx-card-btn {
      border: 1px solid rgba(148, 163, 184, 0.18);
      border-radius: 18px;
      background: var(--surface);
      backdrop-filter: blur(14px);
      padding: 13px;
      color: var(--text);
      font-family: inherit;
      text-align: left;
      cursor: pointer;
      transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }

    .fx-card-btn:hover {
      transform: translateY(-2px);
      border-color: rgba(52, 211, 153, 0.55);
      box-shadow: 0 8px 22px rgba(16, 185, 129, 0.16);
    }

    .fx-card-btn.active {
      border-color: var(--accent);
      background: linear-gradient(145deg, rgba(16, 185, 129, 0.2), rgba(15, 23, 42, 0.92));
      box-shadow: 0 0 20px rgba(16, 185, 129, 0.2);
    }

    .fx-card-title {
      font-size: 14px;
      font-weight: 700;
      color: #ecfdf5;
    }

    .fx-card-desc {
      font-size: 11px;
      color: var(--muted);
      margin-top: 3px;
    }

    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 22px;
      padding: 16px;
      backdrop-filter: blur(16px);
      box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45);
      animation: fadeSlideUp 0.25s ease;
    }

    .panel-title {
      margin: 0 0 4px 0;
      font-size: 16px;
      font-weight: 800;
    }

    .panel-sub {
      margin: 0 0 12px 0;
      font-size: 12px;
      color: var(--muted);
    }

    .prompt-box {
      width: 100%;
      min-height: 84px;
      border-radius: 16px;
      border: 1px solid rgba(148, 163, 184, 0.24);
      background: rgba(2, 6, 23, 0.85);
      color: var(--text);
      padding: 12px;
      font-size: 14px;
      font-family: inherit;
      resize: vertical;
      outline: none;
      margin-bottom: 10px;
    }

    .prompt-box:focus {
      border-color: var(--neon-cyan);
      box-shadow: 0 0 0 3px rgba(34, 211, 238, 0.14);
    }

    .action-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }

    .btn {
      border: none;
      border-radius: 14px;
      padding: 10px 14px;
      font-size: 13px;
      font-weight: 700;
      font-family: inherit;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: transform 0.14s ease, opacity 0.14s ease;
    }

    .btn:active {
      transform: scale(0.97);
    }

    .btn-send {
      flex: 1 1 130px;
      background: linear-gradient(135deg, #10b981, #059669);
      color: #03130c;
      box-shadow: 0 6px 18px rgba(16, 185, 129, 0.35);
    }

    .btn-mic {
      flex: 1 1 120px;
      background: linear-gradient(135deg, #f59e0b, #d97706);
      color: #1c1003;
    }

    .btn-mic.live {
      background: #ef4444;
      color: #ffffff;
      animation: pulseRing 1.4s infinite;
    }

    .btn-ghost {
      flex: 1 1 120px;
      background: rgba(30, 41, 59, 0.85);
      color: #e2e8f0;
      border: 1px solid rgba(148, 163, 184, 0.24);
    }

    .output-box {
      margin-top: 10px;
      padding: 14px;
      border-radius: 16px;
      background: rgba(2, 6, 23, 0.9);
      border-left: 4px solid var(--neon-cyan);
      font-size: 14px;
      line-height: 1.65;
      white-space: pre-wrap;
      min-height: 76px;
    }

    .status-line {
      font-size: 12px;
      color: var(--neon-cyan);
      margin-bottom: 6px;
    }

    .dock {
      position: fixed;
      left: 50%;
      bottom: 10px;
      transform: translateX(-50%);
      width: min(95vw, 680px);
      background: rgba(15, 23, 42, 0.92);
      border: 1px solid rgba(52, 211, 153, 0.32);
      backdrop-filter: blur(18px);
      border-radius: 999px;
      padding: 6px 8px;
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 4px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.65);
      z-index: 50;
    }

    .dock-btn {
      background: transparent;
      border: none;
      border-radius: 999px;
      color: var(--muted);
      padding: 8px 4px;
      font-size: 11px;
      font-weight: 700;
      font-family: inherit;
      cursor: pointer;
    }

    .dock-btn.active {
      background: rgba(16, 185, 129, 0.22);
      color: #6ee7b7;
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="top-bar">
      <div class="brand">
        <div class="orb">🌾</div>
        <div>
          <h1 class="app-name">किसान साथी</h1>
          <p class="app-tag">FUTURISTIC AGRI STUDIO • LIVE</p>
        </div>
      </div>
      <span id="activeTabBadge" class="pill-badge">सल्ला</span>
    </header>

    <div class="hero-cards">
      <button type="button" class="fx-card-btn active" data-go="ask">
        <div class="fx-card-title">⚡ पीक डॉक्टर व सल्ला</div>
        <div class="fx-card-desc">रोग/कीड, खत-पाणी व प्रश्न</div>
      </button>
      <button type="button" class="fx-card-btn" data-go="market">
        <div class="fx-card-title">📊 पिके व बाजारभाव</div>
        <div class="fx-card-desc">प्रतवारी, पॅकिंग व मार्केट</div>
      </button>
      <button type="button" class="fx-card-btn" data-go="weather">
        <div class="fx-card-title">🌤️ लाइव्ह GPS हवामान</div>
        <div class="fx-card-desc">Open-Meteo हवामान अंदाज</div>
      </button>
      <button type="button" class="fx-card-btn" data-go="history">
        <div class="fx-card-title">💾 सेव्ह संवाद</div>
        <div class="fx-card-desc">SQLite मध्ये जतन नोंदी</div>
      </button>
    </div>

    <section id="view-ask" class="panel">
      <h2 class="panel-title">स्मार्ट शेती सल्ला</h2>
      <p class="panel-sub">प्रश्न लिहा किंवा माइकवरून बोला; प्रत्येक बटण लगेच प्रतिसाद देईल.</p>

      <div id="liveStatus" class="status-line">तयार आहे.</div>
      <textarea id="qInput" class="prompt-box" placeholder="उदा. द्राक्ष किंवा टोमॅटोवर डाग दिसल्यास काय काळजी घ्यावी?"></textarea>

      <div class="action-row">
        <button type="button" id="sendBtn" class="btn btn-send">↑ विचारा</button>
        <button type="button" id="micBtn" class="btn btn-mic">🎤 माइक</button>
        <button type="button" id="speakBtn" class="btn btn-ghost">🔊 ऐका</button>
      </div>

      <div id="ansBox" class="output-box">येथे तुमचे उत्तर दिसेल. (औषध/खत वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.)</div>
    </section>

    <section id="view-market" class="panel" style="display:none;">
      <h2 class="panel-title">पिके व बाजारभाव नियोजन</h2>
      <p class="panel-sub">प्रत्यक्ष दर रोज बदलतात; दर्जा, ओलावा, प्रतवारी व पॅकिंग तपासून विक्री करा.</p>
      <div class="action-row">
        <button type="button" class="btn btn-ghost quick-crop" data-q="द्राक्ष पिकाची प्रतवारी, पॅकिंग आणि विक्री नियोजन सांगा.">🍇 द्राक्ष</button>
        <button type="button" class="btn btn-ghost quick-crop" data-q="कांदा व सोयाबीन साठवणूक आणि बाजारभाव नियोजन सांगा.">🧅 कांदा / सोयाबीन</button>
        <button type="button" class="btn btn-ghost quick-crop" data-q="कापूस, हरभरा व तूर प्रतवारी आणि विक्री मार्गदर्शन सांगा.">☁️ कापूस / कडधान्य</button>
      </div>
      <div id="marketBox" class="output-box">वरीलपैकी कोणत्याही पिकावर क्लिक करा — थेट मार्गदर्शन येथे दिसेल.</div>
    </section>

    <section id="view-weather" class="panel" style="display:none;">
      <h2 class="panel-title">लाइव्ह GPS हवामान</h2>
      <p class="panel-sub">तुमच्या लोकेशननुसार Open-Meteo वरून हवामान तपासा.</p>
      <div class="action-row">
        <button type="button" id="gpsBtn" class="btn btn-send">📍 लाइव्ह हवामान तपासा</button>
      </div>
      <div id="weatherBox" class="output-box">लाइव्ह हवामान तपासण्यासाठी बटण दाबा.</div>
    </section>

    <section id="view-history" class="panel" style="display:none;">
      <h2 class="panel-title">सेव्ह झालेला चॅट डेटा (SQLite)</h2>
      <p class="panel-sub">तुमचे मागील प्रश्न आणि उत्तरे येथे दिसतील.</p>
      <div class="action-row">
        <button type="button" id="reloadHistBtn" class="btn btn-ghost">🔄 रिफ्रेश करा</button>
      </div>
      <div id="historyBox" class="output-box">नोंदी लोड होत आहेत...</div>
    </section>
  </div>

  <nav class="dock">
    <button type="button" class="dock-btn active" data-go="ask">⚡ सल्ला</button>
    <button type="button" class="dock-btn" data-go="market">📊 बाजार</button>
    <button type="button" class="dock-btn" data-go="weather">🌤️ हवामान</button>
    <button type="button" class="dock-btn" data-go="history">💾 नोंदी</button>
  </nav>

  <script>
    (function() {
      const labels = { ask: "सल्ला", market: "बाजार", weather: "हवामान", history: "नोंदी" };
      let rec = null;
      let listening = false;

      function setStatus(msg) {
        const el = document.getElementById("liveStatus");
        if (el) el.textContent = msg;
      }

      function switchView(viewName) {
        ["ask", "market", "weather", "history"].forEach((name) => {
          const sec = document.getElementById("view-" + name);
          if (sec) sec.style.display = name === viewName ? "block" : "none";
        });
        document.querySelectorAll("[data-go]").forEach((btn) => {
          btn.classList.toggle("active", btn.getAttribute("data-go") === viewName);
        });
        const badge = document.getElementById("activeTabBadge");
        if (badge) badge.textContent = labels[viewName] || "सल्ला";
        if (viewName === "history") loadHistory();
      }

      document.querySelectorAll("[data-go]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const target = btn.getAttribute("data-go");
          if (target) switchView(target);
        });
      });

      async function sendQuestion(customText, targetBoxId) {
        const inputEl = document.getElementById("qInput");
        const boxEl = document.getElementById(targetBoxId || "ansBox");
        const text = (typeof customText === "string" ? customText : (inputEl ? inputEl.value : "")).trim();
        if (!text) {
          setStatus("कृपया प्रश्न लिहा किंवा बोला.");
          return;
        }
        setStatus("उत्तर येत आहे...");
        if (boxEl) boxEl.textContent = "प्रक्रिया सुरू आहे...";
        try {
          const r = await fetch("/api/ask", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question: text })
          });
          const data = await r.json();
          const ans = data.answer || "उत्तर मिळाले नाही.";
          if (boxEl) boxEl.textContent = ans;
          if (!customText && inputEl) inputEl.value = "";
          setStatus("उत्तर तयार आहे.");
        } catch (err) {
          if (boxEl) boxEl.textContent = "नेटवर्क किंवा सर्व्हर प्रतिसादात अडचण आली; कृपया पुन्हा प्रयत्न करा.";
          setStatus("ऑफलाइन/एरर स्थिती.");
        }
      }

      const sendBtn = document.getElementById("sendBtn");
      if (sendBtn) sendBtn.addEventListener("click", () => sendQuestion());

      document.querySelectorAll(".quick-crop").forEach((b) => {
        b.addEventListener("click", () => {
          const q = b.getAttribute("data-q") || "";
          sendQuestion(q, "marketBox");
        });
      });

      const micBtn = document.getElementById("micBtn");
      if (micBtn) {
        micBtn.addEventListener("click", () => {
          const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
          if (!SR) {
            setStatus("या ब्राउझरमध्ये माइक उपलब्ध नाही; कृपया प्रश्न टाइप करा.");
            return;
          }
          if (!rec) {
            rec = new SR();
            rec.lang = "mr-IN";
            rec.continuous = true;
            rec.interimResults = true;
            rec.onresult = (e) => {
              let out = "";
              for (let i = 0; i < e.results.length; i++) out += e.results[i][0].transcript;
              const qEl = document.getElementById("qInput");
              if (qEl && out.trim()) qEl.value = out.trim();
            };
            rec.onend = () => {
              listening = false;
              micBtn.classList.remove("live");
              micBtn.textContent = "🎤 माइक";
              setStatus("माइक थांबला.");
            };
          }
          if (!listening) {
            listening = true;
            micBtn.classList.add("live");
            micBtn.textContent = "⏹ स्टॉप";
            setStatus("ऐकणे चालू आहे...");
            try { rec.start(); } catch (e) {}
          } else {
            listening = false;
            micBtn.classList.remove("live");
            micBtn.textContent = "🎤 माइक";
            try { rec.stop(); } catch (e) {}
          }
        });
      }

      const speakBtn = document.getElementById("speakBtn");
      if (speakBtn) {
        speakBtn.addEventListener("click", () => {
          const txt = (document.getElementById("ansBox")?.innerText || "").trim();
          if (!txt || !("speechSynthesis" in window)) return;
          window.speechSynthesis.cancel();
          const u = new SpeechSynthesisUtterance(txt);
          u.lang = "mr-IN";
          window.speechSynthesis.speak(u);
        });
      }

      const gpsBtn = document.getElementById("gpsBtn");
      if (gpsBtn) {
        gpsBtn.addEventListener("click", () => {
          const wBox = document.getElementById("weatherBox");
          if (!("geolocation" in navigator)) {
            if (wBox) wBox.textContent = "या डिव्हाइसवर GPS उपलब्ध नाही.";
            return;
          }
          if (wBox) wBox.textContent = "GPS हवामान तपासत आहे...";
          navigator.geolocation.getCurrentPosition(async (pos) => {
            try {
              const lat = pos.coords.latitude.toFixed(4);
              const lon = pos.coords.longitude.toFixed(4);
              const res = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=auto`);
              const d = await res.json();
              const cur = d.current || {};
              if (wBox) {
                wBox.textContent =
                  `GPS: ${lat}, ${lon}\n` +
                  `तापमान: ${cur.temperature_2m ?? "-"}°C\n` +
                  `आर्द्रता: ${cur.relative_humidity_2m ?? "-"}%\n` +
                  `वारा: ${cur.wind_speed_10m ?? "-"} km/h\n` +
                  `फवारणीसाठी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.`;
              }
            } catch (e) {
              if (wBox) wBox.textContent = "हवामान माहिती मिळाली नाही.";
            }
          }, () => {
            if (wBox) wBox.textContent = "कृपया Location (GPS) परवानगी द्या.";
          });
        });
      }

      async function loadHistory() {
        const hBox = document.getElementById("historyBox");
        if (!hBox) return;
        try {
          const r = await fetch("/api/history");
          const d = await r.json();
          const items = d.items || [];
          if (!items.length) {
            hBox.textContent = "अद्याप कोणताही संवाद सेव्ह नाही.";
            return;
          }
          hBox.textContent = items.map((x) => `[${x.created_at}] ${x.role === "user" ? "प्रश्न" : "उत्तर"}: ${x.message}`).join("\n\n");
        } catch (e) {
          hBox.textContent = "नोंदी लोड करता आल्या नाहीत.";
        }
      }

      const reloadHistBtn = document.getElementById("reloadHistBtn");
      if (reloadHistBtn) reloadHistBtn.addEventListener("click", loadHistory);
    })();
  </script>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def home():
    return render_template_string(FUTURISTIC_HTML)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "app": "kisan-sathi-futuristic"})


@app.route("/api/ask", methods=["POST"])
def api_ask():
    body = request.get_json(silent=True) or {}
    question = str(body.get("question") or "").strip()[:1500]
    if not question:
        return jsonify({"ok": False, "answer": "कृपया प्रश्न लिहा."}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    answer = ask_gemini_or_fallback(question)

    try:
        with sqlite3.connect(DB_PATH, timeout=10) as conn:
            conn.execute("INSERT INTO chat_history (role, message, created_at) VALUES (?, ?, ?)", ("user", question, now))
            conn.execute("INSERT INTO chat_history (role, message, created_at) VALUES (?, ?, ?)", ("assistant", answer, now))
            conn.commit()
    except Exception:
        pass

    return jsonify({"ok": True, "answer": answer})


@app.route("/api/history", methods=["GET"])
def api_history():
    try:
        with sqlite3.connect(DB_PATH, timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT role, message, created_at FROM chat_history ORDER BY id DESC LIMIT 20").fetchall()
            return jsonify({"ok": True, "items": [dict(r) for r in rows]})
    except Exception:
        return jsonify({"ok": True, "items": []})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
