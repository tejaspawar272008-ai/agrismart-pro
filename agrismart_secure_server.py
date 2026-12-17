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
DB_PATH = os.environ.get("KISAN_DB_PATH", "kisan_robotic_future.db")


def init_db():
    with sqlite3.connect(DB_PATH, timeout=10) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS robot_agri_logs (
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
                        "text": (
                            "तुम्ही 'किसान साथी' या भविष्यकाळातील रोबोटिक शेती ॲपचे सहाय्यक आहात. "
                            "सुरुवातीला स्वतःचा किंवा कोणाचाही परिचय पुन्हा पुन्हा देऊ नका; थेट, स्पष्ट, ठाम आणि उपयुक्त मराठीत उत्तर द्या. "
                            "कोणताही खोटा आकडा किंवा काल्पनिक बाजारभाव देऊ नका. "
                            "औषध, खत किंवा फवारणीचा उल्लेख आल्यास नेहमी लेबलवरील सूचना आणि कृषी तज्ज्ञांचा सल्ला घ्या असे स्पष्ट सांगा."
                        )
                    }]
                },
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4, "maxOutputTokens": 950},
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
        "रोबोटिक फील्ड सिस्टिम — सल्ला नोंद:\n"
        f"विनंती: “{prompt}”\n\n"
        "• पिकाची अवस्था, मागील खत/पाणी/फवारणी आणि लाइव्ह हवामान तपासून पुढील नियोजन करा.\n"
        "• कोणतेही खत किंवा पीक रक्षक वापरण्यापूर्वी लेबलवरील सूचना वाचा आणि कृषी तज्ज्ञांचा सल्ला घ्या."
    )


ROBOTIC_FUTURE_HTML = """<!DOCTYPE html>
<html lang="mr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>किसान साथी — ROBOTIC FUTURE</title>
  <style>
    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }

    :root {
      --void: #03060c;
      --panel: rgba(9, 17, 32, 0.86);
      --line: rgba(34, 211, 238, 0.28);
      --cyan: #22d3ee;
      --emerald: #10b981;
      --amber: #f59e0b;
      --text: #f1f5f9;
      --muted: #94a3b8;
    }

    html, body {
      margin: 0;
      padding: 0;
      min-height: 100vh;
      background-color: var(--void);
      background-image:
        linear-gradient(rgba(34, 211, 238, 0.04) 1px, transparent 1px),
        linear-gradient(90deg, rgba(34, 211, 238, 0.04) 1px, transparent 1px),
        radial-gradient(circle at 20% 0%, rgba(16, 185, 129, 0.2), transparent 45%),
        radial-gradient(circle at 85% 15%, rgba(34, 211, 238, 0.18), transparent 45%);
      background-size: 28px 28px, 28px 28px, 100% 100%, 100% 100%;
      color: var(--text);
      font-family: "Noto Sans Devanagari", "Segoe UI", system-ui, sans-serif;
      overflow-x: hidden;
    }

    @keyframes scanGlow {
      0%, 100% { box-shadow: 0 0 18px rgba(34, 211, 238, 0.2), inset 0 0 12px rgba(16, 185, 129, 0.08); }
      50% { box-shadow: 0 0 28px rgba(16, 185, 129, 0.34), inset 0 0 16px rgba(34, 211, 238, 0.14); }
    }

    @keyframes riseIn {
      from { opacity: 0; transform: translateY(10px) scale(0.99); }
      to { opacity: 1; transform: translateY(0) scale(1); }
    }

    @keyframes micPulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.65); }
      70% { box-shadow: 0 0 0 13px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }

    .hud-wrap {
      max-width: 740px;
      margin: 0 auto;
      padding: 14px 14px 98px 14px;
      animation: riseIn 0.35s ease;
    }

    .hud-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 14px 16px;
      border-radius: 20px;
      background: linear-gradient(125deg, rgba(16, 185, 129, 0.16), rgba(9, 17, 32, 0.94));
      border: 1px solid var(--line);
      backdrop-filter: blur(16px);
      animation: scanGlow 4s infinite ease-in-out;
      margin-bottom: 14px;
    }

    .hud-brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .bot-core {
      width: 46px;
      height: 46px;
      border-radius: 14px;
      background: linear-gradient(135deg, var(--cyan), var(--emerald));
      color: #031018;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
      font-weight: 900;
      box-shadow: 0 0 20px rgba(34, 211, 238, 0.4);
    }

    .hud-title {
      margin: 0;
      font-size: 18px;
      font-weight: 800;
      letter-spacing: 0.3px;
    }

    .hud-sub {
      margin: 2px 0 0 0;
      font-size: 11px;
      color: var(--cyan);
      letter-spacing: 0.5px;
    }

    .hud-chip {
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 800;
      background: rgba(34, 211, 238, 0.12);
      color: var(--cyan);
      border: 1px solid rgba(34, 211, 238, 0.4);
    }

    .matrix-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }

    .node-btn {
      border: 1px solid rgba(148, 163, 184, 0.2);
      border-radius: 18px;
      background: var(--panel);
      backdrop-filter: blur(14px);
      padding: 13px;
      color: var(--text);
      font-family: inherit;
      text-align: left;
      cursor: pointer;
      transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }

    .node-btn:hover {
      transform: translateY(-2px);
      border-color: var(--cyan);
    }

    .node-btn.active {
      border-color: var(--emerald);
      background: linear-gradient(145deg, rgba(16, 185, 129, 0.2), rgba(9, 17, 32, 0.95));
      box-shadow: 0 0 22px rgba(16, 185, 129, 0.22);
    }

    .node-title {
      font-size: 14px;
      font-weight: 700;
      color: #ecfdf5;
    }

    .node-desc {
      font-size: 11px;
      color: var(--muted);
      margin-top: 3px;
    }

    .console-card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 16px;
      backdrop-filter: blur(16px);
      box-shadow: 0 16px 38px rgba(0, 0, 0, 0.55);
      animation: riseIn 0.25s ease;
    }

    .console-title {
      margin: 0 0 4px 0;
      font-size: 16px;
      font-weight: 800;
    }

    .console-sub {
      margin: 0 0 12px 0;
      font-size: 12px;
      color: var(--muted);
    }

    .cmd-input {
      width: 100%;
      min-height: 86px;
      border-radius: 16px;
      border: 1px solid rgba(34, 211, 238, 0.26);
      background: rgba(2, 6, 15, 0.9);
      color: var(--text);
      padding: 12px;
      font-size: 14px;
      font-family: inherit;
      resize: vertical;
      outline: none;
      margin-bottom: 10px;
    }

    .cmd-input:focus {
      border-color: var(--emerald);
      box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.16);
    }

    .btn-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }

    .fx-btn {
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
      transition: transform 0.14s ease;
    }

    .fx-btn:active {
      transform: scale(0.97);
    }

    .fx-primary {
      flex: 1 1 130px;
      background: linear-gradient(135deg, var(--emerald), #059669);
      color: #03130c;
      box-shadow: 0 6px 20px rgba(16, 185, 129, 0.35);
    }

    .fx-mic {
      flex: 1 1 120px;
      background: linear-gradient(135deg, var(--amber), #d97706);
      color: #1c1003;
    }

    .fx-mic.live {
      background: #ef4444;
      color: #ffffff;
      animation: micPulse 1.3s infinite;
    }

    .fx-sec {
      flex: 1 1 120px;
      background: rgba(15, 23, 42, 0.92);
      color: #e2e8f0;
      border: 1px solid rgba(148, 163, 184, 0.25);
    }

    .telemetry-box {
      margin-top: 10px;
      padding: 14px;
      border-radius: 16px;
      background: rgba(2, 6, 15, 0.94);
      border-left: 4px solid var(--cyan);
      font-size: 14px;
      line-height: 1.65;
      white-space: pre-wrap;
      min-height: 78px;
    }

    .hud-status {
      font-size: 12px;
      color: var(--emerald);
      margin-bottom: 6px;
    }

    .bot-dock {
      position: fixed;
      left: 50%;
      bottom: 10px;
      transform: translateX(-50%);
      width: min(95vw, 700px);
      background: rgba(9, 17, 32, 0.94);
      border: 1px solid var(--line);
      backdrop-filter: blur(18px);
      border-radius: 999px;
      padding: 6px 8px;
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 4px;
      box-shadow: 0 14px 34px rgba(0, 0, 0, 0.7);
      z-index: 50;
    }

    .dock-item {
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

    .dock-item.active {
      background: rgba(34, 211, 238, 0.16);
      color: var(--cyan);
    }
  </style>
</head>
<body>
  <div class="hud-wrap">
    <header class="hud-header">
      <div class="hud-brand">
        <div class="bot-core">🤖</div>
        <div>
          <h1 class="hud-title">किसान साथी</h1>
          <p class="hud-sub">ROBOTIC AGRI CORE • FUTURE OS</p>
        </div>
      </div>
      <span id="hudBadge" class="hud-chip">कमांड</span>
    </header>

    <div class="matrix-grid">
      <button type="button" class="node-btn active" data-go="ask">
        <div class="node-title">⚡ पीक डॉक्टर कोर</div>
        <div class="node-desc">रोग/कीड, खत-पाणी व प्रश्न</div>
      </button>
      <button type="button" class="node-btn" data-go="market">
        <div class="node-title">📡 पिके व बाजार नियोजन</div>
        <div class="node-desc">प्रतवारी, पॅकिंग व विक्री</div>
      </button>
      <button type="button" class="node-btn" data-go="weather">
        <div class="node-title">🌐 लाइव्ह GPS हवामान</div>
        <div class="node-desc">Open-Meteo सेन्सर अंदाज</div>
      </button>
      <button type="button" class="node-btn" data-go="history">
        <div class="node-title">💾 मेमरी लॉग्स</div>
        <div class="node-desc">SQLite मध्ये सेव्ह नोंदी</div>
      </button>
    </div>

    <section id="view-ask" class="console-card">
      <h2 class="console-title">रोबोटिक शेती कमांड कन्सोल</h2>
      <p class="console-sub">प्रश्न लिहा किंवा माइकवरून बोला; थेट आणि स्पष्ट उत्तर मिळेल.</p>

      <div id="hudStatus" class="hud-status">सिस्टिम तयार आहे.</div>
      <textarea id="qInput" class="cmd-input" placeholder="उदा. द्राक्ष किंवा कांदा पिकासाठी खत, पाणी व रोग नियोजन कसे असावे?"></textarea>

      <div class="btn-strip">
        <button type="button" id="sendBtn" class="fx-btn fx-primary">↑ पाठवा</button>
        <button type="button" id="micBtn" class="fx-btn fx-mic">🎤 माइक</button>
        <button type="button" id="speakBtn" class="fx-btn fx-sec">🔊 ऐका</button>
      </div>

      <div id="ansBox" class="telemetry-box">येथे उत्तर दिसेल. (औषध/खत वापरण्यापूर्वी लेबल व कृषी तज्ज्ञांचा सल्ला घ्या.)</div>
    </section>

    <section id="view-market" class="console-card" style="display:none;">
      <h2 class="console-title">पिके, प्रतवारी व विक्री नियोजन</h2>
      <p class="console-sub">प्रत्यक्ष दर रोज बदलतात; दर्जा, ओलावा, प्रतवारी व पॅकिंग तपासून विक्री करा.</p>
      <div class="btn-strip">
        <button type="button" class="fx-btn fx-sec quick-crop" data-q="द्राक्ष पिकाची प्रतवारी, पॅकिंग आणि विक्री नियोजन सांगा.">🍇 द्राक्ष</button>
        <button type="button" class="fx-btn fx-sec quick-crop" data-q="कांदा व सोयाबीन साठवणूक आणि विक्री नियोजन सांगा.">🧅 कांदा / सोयाबीन</button>
        <button type="button" class="fx-btn fx-sec quick-crop" data-q="कापूस, हरभरा व तूर प्रतवारी आणि विक्री मार्गदर्शन सांगा.">☁️ कापूस / कडधान्य</button>
      </div>
      <div id="marketBox" class="telemetry-box">वरीलपैकी कोणत्याही पिकावर क्लिक करा.</div>
    </section>

    <section id="view-weather" class="console-card" style="display:none;">
      <h2 class="console-title">लाइव्ह GPS हवामान</h2>
      <p class="console-sub">तुमच्या लोकेशननुसार Open-Meteo वरून हवामान तपासा.</p>
      <div class="btn-strip">
        <button type="button" id="gpsBtn" class="fx-btn fx-primary">📍 लाइव्ह हवामान तपासा</button>
      </div>
      <div id="weatherBox" class="telemetry-box">लाइव्ह हवामान तपासण्यासाठी बटण दाबा.</div>
    </section>

    <section id="view-history" class="console-card" style="display:none;">
      <h2 class="console-title">सेव्ह लॉग्स (SQLite)</h2>
      <p class="console-sub">मागील प्रश्न आणि उत्तरे येथे दिसतील.</p>
      <div class="btn-strip">
        <button type="button" id="reloadHistBtn" class="fx-btn fx-sec">🔄 रिफ्रेश करा</button>
      </div>
      <div id="historyBox" class="telemetry-box">नोंदी लोड होत आहेत...</div>
    </section>
  </div>

  <nav class="bot-dock">
    <button type="button" class="dock-item active" data-go="ask">⚡ कमांड</button>
    <button type="button" class="dock-item" data-go="market">📡 पिके</button>
    <button type="button" class="dock-item" data-go="weather">🌐 हवामान</button>
    <button type="button" class="dock-item" data-go="history">💾 लॉग्स</button>
  </nav>

  <script>
    (function() {
      const chips = { ask: "कमांड", market: "पिके", weather: "हवामान", history: "लॉग्स" };
      let rec = null;
      let listening = false;

      function setStatus(msg) {
        const el = document.getElementById("hudStatus");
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
        const badge = document.getElementById("hudBadge");
        if (badge) badge.textContent = chips[viewName] || "कमांड";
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
        setStatus("प्रक्रिया सुरू आहे...");
        if (boxEl) boxEl.textContent = "उत्तर तयार होत आहे...";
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
          if (boxEl) boxEl.textContent = "सर्व्हर किंवा नेटवर्क प्रतिसादात अडचण आली; कृपया पुन्हा प्रयत्न करा.";
          setStatus("एरर स्थिती.");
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
            hBox.textContent = "अद्याप कोणताही लॉग सेव्ह नाही.";
            return;
          }
          hBox.textContent = items.map((x) => `[${x.created_at}] ${x.role === "user" ? "प्रश्न" : "उत्तर"}: ${x.message}`).join("\n\n");
        } catch (e) {
          hBox.textContent = "लॉग्स लोड करता आले नाहीत.";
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
    return render_template_string(ROBOTIC_FUTURE_HTML)


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "app": "kisan-sathi-robotic-future"})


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
            conn.execute("INSERT INTO robot_agri_logs (role, message, created_at) VALUES (?, ?, ?)", ("user", question, now))
            conn.execute("INSERT INTO robot_agri_logs (role, message, created_at) VALUES (?, ?, ?)", ("assistant", answer, now))
            conn.commit()
    except Exception:
        pass

    return jsonify({"ok": True, "answer": answer})


@app.route("/api/history", methods=["GET"])
def api_history():
    try:
        with sqlite3.connect(DB_PATH, timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT role, message, created_at FROM robot_agri_logs ORDER BY id DESC LIMIT 20").fetchall()
            return jsonify({"ok": True, "items": [dict(r) for r in rows]})
    except Exception:
        return jsonify({"ok": True, "items": []})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
