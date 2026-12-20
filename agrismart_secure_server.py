import os
import re
import json
import urllib.request
import urllib.error
from flask import Flask, Response, request, jsonify

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
PREFERRED_MODEL = os.environ.get("GEMINI_MODEL", "").strip()

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="mr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>किसान साथी — शेतीचा तुमचा डिजिटल मित्र</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: 'Noto Sans Devanagari', sans-serif; }

    .ks-shell.dark {
      --bg: #07130d; --surface: #0d2117; --surface-2: #132e20;
      --border: #1e4732; --text: #eefaf3; --muted: #9bc2ad;
      --accent: #22c55e; --accent-text: #052010;
      --bubble-user: #14532d; --bubble-bot: #10291c;
      --danger: #ef4444; --modal-bg: #0a1b12; --backdrop: rgba(2, 8, 5, 0.92);
    }
    .ks-shell.light {
      --bg: #f3faf6; --surface: #ffffff; --surface-2: #e6f4ec;
      --border: #b7dec8; --text: #0b2416; --muted: #3d634d;
      --accent: #16a34a; --accent-text: #ffffff;
      --bubble-user: #dcfce7; --bubble-bot: #eef7f1;
      --danger: #dc2626; --modal-bg: #ffffff; --backdrop: rgba(10, 36, 22, 0.78);
    }
    .ks-shell {
      min-height: 100vh; background: var(--bg); color: var(--text);
      display: flex; justify-content: center;
    }
    .ks-frame {
      width: 100%; max-width: 480px; min-height: 100vh;
      background: var(--bg); display: flex; flex-direction: column;
      border-left: 1px solid var(--border); border-right: 1px solid var(--border);
      position: relative;
    }

    /* SPLASH SCREEN */
    #splashScreen {
      position: fixed; inset: 0; z-index: 90;
      background: radial-gradient(circle at 50% 35%, #164e32 0%, #07130d 72%);
      color: #eefaf3; display: flex; flex-direction: column;
      align-items: center; justify-content: center; padding: 24px; text-align: center;
      cursor: pointer;
    }
    .splash-ring {
      width: 122px; height: 122px; border-radius: 34px;
      background: linear-gradient(145deg, #22c55e, #0f766e);
      padding: 3px; box-shadow: 0 18px 42px rgba(34, 197, 94, 0.35);
      animation: splashPop 0.7s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    }
    .splash-inner {
      width: 100%; height: 100%; border-radius: 31px;
      background: #0b2217; display: flex; align-items: center; justify-content: center;
    }
    @keyframes splashPop {
      0% { transform: scale(0.6) rotate(-6deg); opacity: 0; }
      75% { transform: scale(1.04) rotate(1deg); opacity: 1; }
      100% { transform: scale(1) rotate(0deg); opacity: 1; }
    }
    .splash-bar {
      width: 190px; height: 5px; border-radius: 999px;
      background: rgba(255,255,255,0.14); overflow: hidden; margin-top: 22px;
    }
    .splash-bar > div {
      height: 100%; width: 0%; border-radius: 999px;
      background: linear-gradient(90deg, #4ade80, #22c55e);
      animation: loadBar 0.7s ease-in-out forwards;
    }
    @keyframes loadBar {
      0% { width: 0%; }
      65% { width: 82%; }
      100% { width: 100%; }
    }

    /* FULL LOGIN PAGE */
    #loginGate {
      width: 100%; padding: 18px 16px 32px;
      display: none; flex-direction: column; justify-content: center;
      background: var(--bg);
    }
    .login-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 22px; padding: 20px 16px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.22);
    }
    .logo-badge {
      width: 84px; height: 84px; border-radius: 24px; margin: 0 auto 10px;
      background: linear-gradient(135deg, #22c55e, #15803d);
      display: flex; align-items: center; justify-content: center;
      box-shadow: 0 10px 24px rgba(34, 197, 94, 0.28);
    }
    .field-group { margin-top: 11px; }
    .field-label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 4px; }
    .verify-row { display: flex; gap: 6px; align-items: center; }
    .eye-btn {
      width: 40px; height: 40px; border-radius: 12px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); display: inline-flex; align-items: center;
      justify-content: center; cursor: pointer; font-size: 16px; flex-shrink: 0;
    }
    .verify-btn {
      padding: 10px 12px; border-radius: 12px; border: 1px solid var(--accent);
      background: var(--surface-2); color: var(--text); font-size: 12px;
      font-weight: 700; cursor: pointer; white-space: nowrap;
    }
    .verify-btn.ok { background: var(--accent); color: var(--accent-text); }
    .err-text { font-size: 12px; color: var(--danger); margin-top: 6px; font-weight: 600; }
    .ok-text { font-size: 12px; color: var(--accent); margin-top: 4px; font-weight: 600; }
    .link-btn {
      background: none; border: none; color: var(--muted); font-size: 11px;
      text-decoration: underline; cursor: pointer; margin-top: 4px;
    }

    /* MAIN APP */
    #mainAppContainer {
      display: none; flex-direction: column; flex: 1; width: 100%;
    }
    .ks-top {
      display: flex; align-items: center; justify-content: space-between;
      padding: 12px 14px; background: var(--surface);
      border-bottom: 1px solid var(--border); position: sticky; top: 0; z-index: 20;
      gap: 8px;
    }
    .ks-icon-btn {
      width: 36px; height: 36px; border-radius: 10px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); display: inline-flex; align-items: center;
      justify-content: center; cursor: pointer; font-size: 15px; flex-shrink: 0;
    }
    .ks-main {
      flex: 1; padding: 14px 14px 156px;
      display: flex; flex-direction: column; gap: 14px;
    }
    .ks-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 14px;
    }
    .ks-crop-grid {
      display: grid; grid-template-columns: repeat(3, 1fr);
      gap: 10px; margin-top: 12px;
    }
    .ks-crop-tile {
      border: 1px solid var(--border); border-radius: 12px;
      overflow: hidden; background: var(--surface-2);
      cursor: pointer; text-align: center; color: var(--text);
      position: relative;
    }
    .ks-crop-tile.selected {
      border: 2px solid var(--accent);
      box-shadow: 0 0 0 1px var(--accent);
    }
    .ks-crop-tile img {
      width: 100%; height: 68px; object-fit: cover; display: block;
      background: var(--surface-2);
    }
    .ks-crop-badge {
      position: absolute; top: 6px; right: 6px;
      background: var(--accent); color: var(--accent-text);
      font-size: 11px; font-weight: 700; padding: 2px 6px; border-radius: 999px;
    }
    .ks-chip-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
    .ks-chip {
      padding: 7px 12px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); font-size: 13px; cursor: pointer; white-space: nowrap;
    }
    .ks-chip.active {
      background: var(--accent); color: var(--accent-text);
      border-color: var(--accent); font-weight: 700;
    }
    .ks-search-box {
      display: flex; align-items: center; gap: 6px; margin-top: 10px;
    }
    .ks-chat-list { display: flex; flex-direction: column; gap: 10px; }
    .ks-msg-user {
      align-self: flex-end; background: var(--bubble-user);
      border: 1px solid var(--border); padding: 10px 14px;
      border-radius: 14px 14px 4px 14px; max-width: 85%; font-size: 14px;
    }
    .ks-msg-bot {
      align-self: flex-start; background: var(--bubble-bot);
      border: 1px solid var(--border); padding: 12px 14px;
      border-radius: 14px 14px 14px 4px; max-width: 92%;
      font-size: 14px; line-height: 1.55; white-space: pre-line;
    }
    .ks-dock {
      position: fixed; bottom: 62px; left: 50%; transform: translateX(-50%);
      width: 100%; max-width: 480px; background: var(--surface);
      border-top: 1px solid var(--border); padding: 8px 12px; z-index: 25;
    }
    .ks-quick-scroll { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 8px; }
    .ks-input-row { display: flex; align-items: center; gap: 6px; }
    .ks-input {
      flex: 1; padding: 10px 12px; border-radius: 12px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); font-size: 14px; width: 100%;
    }
    .ks-nav {
      position: fixed; bottom: 0; left: 50%; transform: translateX(-50%);
      width: 100%; max-width: 480px; height: 62px;
      background: var(--surface); border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(4, 1fr); z-index: 30;
    }
    .ks-nav-item {
      border: none; background: transparent; color: var(--muted);
      display: flex; flex-direction: column; align-items: center;
      justify-content: center; gap: 3px; font-size: 12px; cursor: pointer;
    }
    .ks-nav-item.active { color: var(--accent); font-weight: 700; }
    .ks-primary-btn {
      width: 100%; padding: 12px 14px; border-radius: 12px;
      border: none; background: var(--accent); color: var(--accent-text);
      font-weight: 700; font-size: 15px; cursor: pointer;
    }
    .ks-secondary-btn {
      width: 100%; padding: 10px 14px; border-radius: 12px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); font-weight: 600; font-size: 14px; cursor: pointer;
    }

    /* SOLID OPAQUE OVERLAY & CARD FOR VARIETY & STAGE STEPS */
    .ks-overlay {
      position: fixed; inset: 0; background-color: var(--backdrop);
      z-index: 70; display: flex; justify-content: center; align-items: center;
      padding: 12px;
    }
    .ks-overlay-card {
      width: 100%; max-width: 460px; max-height: 90vh;
      overflow-y: auto; background-color: var(--modal-bg);
      border: 1.5px solid var(--accent); border-radius: 20px; padding: 16px;
      color: var(--text); box-shadow: 0 24px 54px rgba(0,0,0,0.65);
    }
    .ks-close-btn {
      width: 38px; height: 38px; border-radius: 12px;
      border: 1px solid var(--border); background-color: var(--surface-2);
      color: var(--text); font-size: 18px; font-weight: 700;
      cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
      flex-shrink: 0;
    }
    .hidden { display: none !important; }
  </style>
</head>
<body>
  <div id="splashScreen" onclick="finishSplashAndOpen()">
    <div class="splash-ring">
      <div class="splash-inner">
        <svg width="74" height="74" viewBox="0 0 80 80" fill="none">
          <circle cx="40" cy="40" r="34" fill="#143b28" stroke="#4ade80" stroke-width="2.5"/>
          <path d="M40 58V28" stroke="#86efac" stroke-width="3.5" stroke-linecap="round"/>
          <path d="M40 42C27 42 21 33 22 23C32 23 40 30 40 42Z" fill="#22c55e"/>
          <path d="M40 35C52 35 58 27 57 18C48 18 40 24 40 35Z" fill="#4ade80"/>
          <path d="M25 61C31 56 49 56 55 61" stroke="#bbf7d0" stroke-width="3" stroke-linecap="round"/>
        </svg>
      </div>
    </div>
    <div style="font-size:24px;font-weight:700;margin-top:16px;letter-spacing:0.3px;">किसान साथी</div>
    <div style="font-size:13px;color:#a7f3d0;margin-top:4px;">शेतीच्या सर्व गरजांसाठी तुमचा डिजिटल डॉक्टर व सहाय्यक</div>
    <div class="splash-bar"><div></div></div>
  </div>

  <script>
    window.__ksSplashDismissed = false;
    window.__ksDismissSplashNow = function () {
      if (window.__ksSplashDismissed) return;
      window.__ksSplashDismissed = true;
      var sp = document.getElementById('splashScreen');
      if (sp) { sp.style.display = 'none'; sp.remove(); }
      var lg = document.getElementById('loginGate');
      var mn = document.getElementById('mainAppContainer');
      var hasActive = false;
      try {
        var em = (localStorage.getItem('ks_active_email') || '').trim().toLowerCase();
        if (em) {
          var raw = localStorage.getItem('ks_profile_' + em.replace(/[^a-z0-9@._-]/g, '_'));
          if (raw) {
            var p = JSON.parse(raw);
            if (p && p.pwHash && p.state && p.district && p.taluka && p.village) hasActive = true;
          }
        }
      } catch (e) {}
      if (hasActive) {
        if (lg) lg.style.display = 'none';
        if (mn) mn.style.display = 'flex';
      } else {
        if (mn) mn.style.display = 'none';
        if (lg) lg.style.display = 'flex';
      }
    };
    setTimeout(window.__ksDismissSplashNow, 750);
    document.addEventListener('DOMContentLoaded', function () {
      setTimeout(window.__ksDismissSplashNow, 750);
    });
  </script>

  <div id="appShell" class="ks-shell dark">
    <div class="ks-frame">
      <div id="loginGate">
        <div class="login-card">
          <div class="logo-badge">
            <svg width="56" height="56" viewBox="0 0 80 80" fill="none">
              <path d="M40 60V24" stroke="#ffffff" stroke-width="4" stroke-linecap="round"/>
              <path d="M40 43C25 43 18 33 19 21C31 21 40 29 40 43Z" fill="#dcfce7"/>
              <path d="M40 35C54 35 61 26 60 15C49 15 40 22 40 35Z" fill="#bbf7d0"/>
              <circle cx="60" cy="56" r="11" fill="#052010"/>
              <path d="M60 51V61M55 56H65" stroke="#4ade80" stroke-width="2.6" stroke-linecap="round"/>
            </svg>
          </div>
          <div style="text-align:center;">
            <div style="font-size:21px;font-weight:700;">किसान साथी</div>
            <div style="font-size:12px;color:var(--muted);margin-top:2px;">तुमच्या शेतीतील प्रत्येक समस्येवर मार्गदर्शक ॲप</div>
          </div>

          <form id="loginForm" onsubmit="submitLogin(event)" novalidate>
            <div class="field-group">
              <label class="field-label">ईमेल आयडी *</label>
              <input id="inEmail" type="email" class="ks-input" oninput="onCredentialInput()" required />
            </div>

            <div class="field-group">
              <label class="field-label">पासवर्ड *</label>
              <div class="verify-row">
                <input id="inPassword" type="password" class="ks-input" oninput="onCredentialInput()" required />
                <button type="button" id="eyeBtn" class="eye-btn" onclick="togglePasswordVisibility()" title="पासवर्ड पहा/लपवा">👁️</button>
                <button type="button" id="verifyBtn" class="verify-btn" onclick="verifyCredentials()">व्हेरिफाय</button>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                <div id="verifyMsg" class="hidden"></div>
                <button type="button" class="link-btn" onclick="resetPasswordForEmail()">नवीन पासवर्ड सेट करा</button>
              </div>
            </div>

            <div class="field-group">
              <label class="field-label">स्टेट (राज्य) *</label>
              <select id="selState" class="ks-input" onchange="onStateChange()" required></select>
            </div>

            <div class="field-group">
              <label class="field-label">जिल्हा *</label>
              <select id="selDistrict" class="ks-input" onchange="onDistrictChange()" required></select>
            </div>

            <div class="field-group">
              <label class="field-label">तालुका *</label>
              <select id="selTaluka" class="ks-input" onchange="onTalukaChange()" required></select>
            </div>

            <div class="field-group">
              <label class="field-label">गाव *</label>
              <select id="selVillage" class="ks-input" required></select>
            </div>

            <div id="formError" class="err-text hidden"></div>

            <div class="field-group" style="margin-top:16px;">
              <button type="submit" class="ks-primary-btn">सबमिट</button>
            </div>
          </form>
        </div>
      </div>

      <div id="mainAppContainer">
        <header class="ks-top">
          <div style="min-width:0;">
            <div style="font-size:17px;font-weight:700;">किसान साथी — AI असिस्टंट</div>
            <div id="farmerBanner" onclick="reopenLogin()" style="font-size:11px;color:var(--muted);cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></div>
          </div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="ks-icon-btn" onclick="reopenLogin()" title="लॉगिन पेज">👤</button>
            <button type="button" class="ks-icon-btn" onclick="clearChat()" title="संवाद साफ करा">🗑️</button>
            <button type="button" class="ks-icon-btn" id="themeBtn" onclick="toggleTheme()" title="थीम बदला">☀️</button>
          </div>
        </header>

        <main class="ks-main">
          <!-- स्वच्छ पहिला पेज (होम / AI चॅट) -->
          <section id="tab-home">
            <div class="ks-card" style="padding:10px 12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <div id="savedSummaryCompact" style="font-size:12px;color:var(--muted);line-height:1.45;">
                  तुमची निवडलेली पिके, वाण व बागाची स्थिती AI ला आपोआप समजेल. "पिके" मध्ये जाऊन पिके व वाण सेव्ह करा.
                </div>
                <button type="button" class="ks-chip" style="padding:5px 10px;font-size:12px;" onclick="switchTab('crops')">पिके निवडा</button>
              </div>
            </div>

            <div id="previewBox" class="ks-card hidden" style="display:flex;align-items:center;gap:10px;">
              <img id="previewImg" src="" alt="फोटो" style="width:58px;height:58px;border-radius:10px;object-fit:cover;" />
              <div style="flex:1;font-size:13px;">फोटो जोडला आहे. प्रश्न पाठवा.</div>
              <button type="button" class="ks-icon-btn" onclick="removeImage()">✖</button>
            </div>

            <div id="chatList" class="ks-chat-list"></div>
          </section>

          <!-- पिके टॅब -->
          <section id="tab-crops" class="hidden">
            <div class="ks-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <div>
                  <div id="cropsMenuHeading" style="font-weight:700;font-size:16px;">महाराष्ट्रातील सर्व पिके</div>
                  <p id="cropsMenuSub" style="font-size:12px;color:var(--muted);margin-top:2px;">
                    पिकांवर क्लिक करून सर्व वाण व बागाची स्थिती निवडा, किंवा खालील "पिके सेव्ह करा" दाबा.
                  </p>
                </div>
                <button type="button" class="ks-icon-btn" data-speak="महाराष्ट्रातील सर्व पिके. पीक शोधा, निवडा, त्याचे वाण व बागाची स्थिती ठरवा आणि सेव्ह करा." onclick="speakFromEl(this)">🔊</button>
              </div>

              <div class="ks-search-box">
                <input id="cropSearchInput" type="text" class="ks-input" placeholder="पीक किंवा वाण शोधा (उदा. द्राक्ष, शरद, कांदा, ऊस...)" oninput="renderCropsTab()" />
                <button type="button" class="ks-icon-btn" onclick="startVoiceForInput('cropSearchInput')" title="आवाजाने पीक शोधा">🎤</button>
                <button type="button" class="ks-icon-btn" onclick="clearCropSearch()" title="सर्च साफ करा">✖</button>
              </div>

              <div id="selectedCropsBar" style="margin-top:10px;font-size:12px;color:var(--accent);font-weight:600;"></div>

              <div id="cropsFullList" class="ks-crop-grid"></div>

              <div style="margin-top:14px;">
                <button type="button" class="ks-primary-btn" onclick="saveSelectedCropsFromTab()">✓ निवडलेली पिके सेव्ह करा</button>
              </div>
            </div>

            <div class="ks-card">
              <div style="font-weight:700;font-size:15px;margin-bottom:8px;">बाजारभाव स्थिती</div>
              <div style="padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);font-size:13px;">
                <div id="marketMsg">या बाजारासाठी आत्ताचे दर उपलब्ध झाले नाहीत. नंतर पुन्हा प्रयत्न करा किंवा जवळचा अन्य बाजार निवडा.</div>
                <button type="button" class="ks-primary-btn" style="margin-top:10px;" onclick="retryMarket()">पुन्हा प्रयत्न करा</button>
              </div>
            </div>
          </section>

          <!-- हवामान टॅब -->
          <section id="tab-weather" class="hidden">
            <div class="ks-card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                  <div style="font-weight:700;font-size:18px;">हवामान</div>
                  <div id="weatherPlace" style="font-size:13px;color:var(--muted);"></div>
                </div>
                <button type="button" class="ks-icon-btn" onclick="loadWeather()">🔄</button>
              </div>
              <div id="weatherBody" style="margin-top:14px;">हवामान माहिती लोड होत आहे...</div>
            </div>
          </section>

          <!-- जमीन नोंदी टॅब -->
          <section id="tab-records" class="hidden">
            <div class="ks-card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                  <div style="font-weight:700;font-size:17px;">जमीन नोंदी</div>
                  <div id="recordOwnerSub" style="font-size:12px;color:var(--muted);"></div>
                </div>
                <button type="button" class="ks-chip active" onclick="toggleRecordForm()">+ नवी नोंद</button>
              </div>

              <form id="recordForm" class="hidden" onsubmit="saveRecord(event)" style="display:flex;flex-direction:column;gap:10px;margin-top:14px;">
                <div>
                  <label style="font-size:13px;">शेताचे नाव *</label>
                  <input id="fName" class="ks-input" required style="margin-top:4px;" />
                </div>
                <div>
                  <label style="font-size:13px;">क्षेत्र *</label>
                  <div style="display:flex;gap:8px;margin-top:4px;">
                    <input id="fArea" class="ks-input" required />
                    <button type="button" class="ks-chip active" id="u-एकर" onclick="setUnit('एकर')">एकर</button>
                    <button type="button" class="ks-chip" id="u-हेक्टर" onclick="setUnit('हेक्टर')">हेक्टर</button>
                    <button type="button" class="ks-chip" id="u-गुंठा" onclick="setUnit('गुंठा')">गुंठा</button>
                  </div>
                </div>
                <div>
                  <label style="font-size:13px;">ठिकाण / गाव *</label>
                  <input id="fVillage" class="ks-input" required style="margin-top:4px;" />
                </div>
                <div>
                  <label style="font-size:13px;">पीक *</label>
                  <input id="fCrop" class="ks-input" required style="margin-top:4px;" />
                </div>
                <div>
                  <label style="font-size:13px;">पिकाची स्थिती</label>
                  <div id="stageChips" class="ks-chip-row"></div>
                </div>
                <div>
                  <label style="font-size:13px;">टिपा</label>
                  <textarea id="fNotes" class="ks-input" style="margin-top:4px;min-height:70px;"></textarea>
                </div>
                <button type="submit" class="ks-primary-btn">जतन करा</button>
              </form>

              <div id="recordsList" style="display:flex;flex-direction:column;gap:10px;margin-top:14px;"></div>
            </div>
          </section>
        </main>

        <div id="composerDock" class="ks-dock">
          <div id="quickScroll" class="ks-quick-scroll"></div>
          <div class="ks-input-row">
            <input id="chatInput" class="ks-input" onkeydown="if(event.key==='Enter') sendMsg()" />
            <button type="button" class="ks-icon-btn" onclick="startVoiceForInput('chatInput')">🎤</button>
            <button type="button" class="ks-icon-btn" onclick="triggerFilePicker('camInput')">📷</button>
            <button type="button" class="ks-icon-btn" onclick="triggerFilePicker('galInput')">🖼️</button>
            <input id="camInput" type="file" accept="image/*" capture="environment" style="display:none;" onchange="handleFile(event)" />
            <input id="galInput" type="file" accept="image/*" style="display:none;" onchange="handleFile(event)" />
            <button type="button" class="ks-icon-btn" style="background:var(--accent);color:var(--accent-text);" onclick="sendMsg()">➤</button>
          </div>
        </div>

        <nav class="ks-nav">
          <button type="button" class="ks-nav-item active" id="nav-home" onclick="switchTab('home')"><span>🏠</span><span>मुख्य</span></button>
          <button type="button" class="ks-nav-item" id="nav-crops" onclick="switchTab('crops')"><span>🌱</span><span>पिके</span></button>
          <button type="button" class="ks-nav-item" id="nav-weather" onclick="switchTab('weather')"><span>⛅</span><span>हवामान</span></button>
          <button type="button" class="ks-nav-item" id="nav-records" onclick="switchTab('records')"><span>📍</span><span>जमीन</span></button>
        </nav>
      </div>
    </div>
  </div>

  <!-- पायरी १: पिकाचे सर्व वाण निवडण्याचा ठोस बॅकग्राउंड असलेला इंटरफेस -->
  <div id="varietyModal" class="ks-overlay hidden">
    <div id="varietyModalCard" class="ks-overlay-card"></div>
  </div>

  <!-- पायरी २: बागाची स्थिती / टप्पा ठोस बॅकग्राउंड असलेला इंटरफेस -->
  <div id="stageModal" class="ks-overlay hidden">
    <div id="stageModalCard" class="ks-overlay-card"></div>
  </div>

  <script>
    const MH_DISTRICTS = [
      'अकोला', 'अमरावती', 'अहिल्यानगर', 'छत्रपती संभाजीनगर', 'बीड', 'भंडारा', 'बुलढाणा',
      'चंद्रपूर', 'धुळे', 'गडचिरोली', 'गोंदिया', 'हिंगोली', 'जळगाव', 'जालना', 'कोल्हापूर',
      'लातूर', 'मुंबई शहर', 'मुंबई उपनगर', 'नागपूर', 'नांदेड', 'नंदुरबार', 'नाशिक', 'धाराशिव',
      'पालघर', 'परभणी', 'पुणे', 'रायगड', 'रत्नागिरी', 'सांगली', 'सातारा', 'सिंधुदुर्ग',
      'सोलापूर', 'ठाणे', 'वर्धा', 'वाशीम', 'यवतमाळ'
    ];

    const OTHER_STATE_DISTRICTS = {
      'कर्नाटक': ['बेळगाव', 'विजयपूर', 'कलबुर्गी', 'बंगळुरू अर्बन', 'म्हैसूर'],
      'गुजरात': ['सुरत', 'अहमदाबाद', 'वडोदरा', 'राजकोट', 'नवसारी'],
      'मध्य प्रदेश': ['इंदूर', 'भोपाळ', 'जबलपूर', 'उज्जैन', 'बुरहानपूर'],
      'तेलंगणा': ['हैदराबाद', 'निजामाबाद', 'करीमनगर', 'वारंगल', 'खम्मम'],
      'गोवा': ['उत्तर गोवा', 'दक्षिण गोवा'],
      'राजस्थान': ['जयपूर', 'जोधपूर', 'उदयपूर', 'कोटा']
    };

    const TALUKAS_BY_DISTRICT = {
      'नाशिक': ['नाशिक', 'दिंडोरी', 'निफाड', 'सिन्नर', 'येवला', 'चांदवड', 'कळवण', 'बागलाण', 'इगतपुरी', 'मालेगाव'],
      'पुणे': ['पुणे शहर', 'हवेली', 'बारामती', 'जुन्नर', 'आंबेगाव', 'खेड', 'शिरूर', 'इंदापूर', 'दौंड', 'मुळशी', 'मावळ', 'भोर', 'वेल्हा'],
      'अहिल्यानगर': ['नगर', 'संगमनेर', 'कोपरगाव', 'राहुरी', 'श्रीरामपूर', 'नेवासा', 'पाथर्डी', 'शेवगाव', 'पारनेर', 'कर्जत'],
      'सांगली': ['मिरज', 'तासगाव', 'कवठेमहांकाळ', 'जत', 'खानापूर', 'वाळवा', 'पलूस', 'कडेगाव'],
      'सातारा': ['सातारा', 'कराड', 'फलटण', 'वाई', 'कोरेगाव', 'खटाव', 'माण', 'पाटण', 'जावली'],
      'सोलापूर': ['उत्तर सोलापूर', 'दक्षिण सोलापूर', 'बार्शी', 'पंढरपूर', 'सांगोले', 'माळशिरस', 'मंगळवेढा', 'अक्कलकोट']
    };

    const VILLAGES_BY_TALUKA = {
      'दिंडोरी': ['दिंडोरी', 'वणी', 'ओझरखेड', 'करंजवण', 'पालखेड', 'मोहाडी', 'कोशिंबे'],
      'निफाड': ['निफाड', 'लासलगाव', 'पिंपळगाव बसवंत', 'ओझर', 'सायखेडा', 'चांदोरी'],
      'नाशिक': ['नाशिक', 'गिरणारे', 'माडसांगवी', 'मखमलाबाद', 'सातपूर'],
      'बारामती': ['बारामती', 'माळेगाव बुद्रुक', 'निरावागज', 'सुपा', 'वडगाव निंबाळकर'],
      'जुन्नर': ['जुन्नर', 'नारायणगाव', 'आळेफाटा', 'ओतूर', 'बेल्हे']
    };

    const IMG = {
      grapes: 'https://images.unsplash.com/photo-1537640538966-79f369143f8f?auto=format&fit=crop&w=400&q=80',
      tomato: 'https://images.unsplash.com/photo-1592924357228-91a4daadcfea?auto=format&fit=crop&w=400&q=80',
      onion: 'https://images.unsplash.com/photo-1508747703725-719777637510?auto=format&fit=crop&w=400&q=80',
      cotton: 'https://images.unsplash.com/photo-1594897030264-87b6b2f6f0f0?auto=format&fit=crop&w=400&q=80',
      soybean: 'https://images.unsplash.com/photo-1589927986089-35812388d1f4?auto=format&fit=crop&w=400&q=80',
      sugarcane: 'https://images.unsplash.com/photo-1523348837708-15d4a09cfac2?auto=format&fit=crop&w=400&q=80',
      wheat: 'https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?auto=format&fit=crop&w=400&q=80',
      maize: 'https://images.unsplash.com/photo-1551754655-cd27e38d2076?auto=format&fit=crop&w=400&q=80',
      pomegranate: 'https://images.unsplash.com/photo-1615485290382-441e4d049cb5?auto=format&fit=crop&w=400&q=80',
      banana: 'https://images.unsplash.com/photo-1571771894821-ce9b6c11b08e?auto=format&fit=crop&w=400&q=80',
      chili: 'https://images.unsplash.com/photo-1583119022894-919a68a3d0e3?auto=format&fit=crop&w=400&q=80',
      groundnut: 'https://images.unsplash.com/photo-1567892737950-30c4db37cd89?auto=format&fit=crop&w=400&q=80',
      chickpea: 'https://images.unsplash.com/photo-1515543904379-3d7578be2e34?auto=format&fit=crop&w=400&q=80',
      mango: 'https://images.unsplash.com/photo-1553279768-865429fa0078?auto=format&fit=crop&w=400&q=80',
      rice: 'https://images.unsplash.com/photo-1536304993881-ff6e9eefa2a6?auto=format&fit=crop&w=400&q=80',
      turmeric: 'https://images.unsplash.com/photo-1615485500704-8e990f9900f7?auto=format&fit=crop&w=400&q=80',
      watermelon: 'https://images.unsplash.com/photo-1587049352846-4a222e784d38?auto=format&fit=crop&w=400&q=80',
      brinjal: 'https://images.unsplash.com/photo-1615484477778-ca3b77940c25?auto=format&fit=crop&w=400&q=80',
      orange: 'https://images.unsplash.com/photo-1547514701-42782101795e?auto=format&fit=crop&w=400&q=80'
    };

    function makeCropObj(id, name, image, varieties) {
      return { id, name, image, varieties };
    }

    const ALL_CROPS = [
      makeCropObj('grapes', 'द्राक्ष', IMG.grapes, [
        'थॉमसन सीडलेस', 'शरद सीडलेस', 'सोनाका', 'प्लेन सीडलेस', 'माणिक चमन',
        'सुपर सोनाका', 'क्रिमसन सीडलेस', 'रेड ग्लोब', 'तास-ए-गणेश', '२-ए क्लोन',
        'फ्लेम सीडलेस', 'अर्का श्याम', 'अर्कावती', 'जम्बो सीडलेस', 'सुधाकर', 'नवरांग'
      ]),
      makeCropObj('onion', 'कांदा', IMG.onion, [
        'एन-५३', 'पुना फुरसुंगी', 'ॲग्रोफाउंड लाईट रेड', 'ॲग्रोफाउंड डार्क रेड',
        'भीमा किरण', 'भीमा शक्ती', 'भीमा रेड', 'भीमा सुपर', 'प्रशांत',
        'अर्का निकेतन', 'अर्का कल्याण', 'बसंत-७८०', 'रब्बी कांदा वाण', 'खरीप कांदा वाण'
      ]),
      makeCropObj('tomato', 'टोमॅटो', IMG.tomato, [
        'अभिषेक', 'भाग्यश्री', 'अर्का रक्षक', 'अर्का सम्राट', 'अर्का विकास',
        'पूसा रूबी', 'पूसा गौरव', 'लक्ष्मी', 'संकल्प', 'अवतार / संकरित वाण', 'चेरी टोमॅटो'
      ]),
      makeCropObj('cotton', 'कापूस', IMG.cotton, [
        'बीटी संकरित वाण (BG-II)', 'देशी कापूस', 'सुपर कॉटन', 'लॉंग स्टेपल वाण',
        'अजित १५५', 'राशी-२', 'मल्लिका', 'पीकेव्ही-०८१', 'यशोधन'
      ]),
      makeCropObj('soybean', 'सोयाबीन', IMG.soybean, [
        'जेएस-३३५', 'जेएस-९३०५', 'जेएस-९५६०', 'एमएयुएस-७१', 'एमएयुएस-१५८',
        'एमएयुएस-१६२', 'केडीएस-७२६ (फुले संगम)', 'केडीएस-३४४', 'एनआरसी-३७', 'एनआरसी-८६'
      ]),
      makeCropObj('sugarcane', 'ऊस', IMG.sugarcane, [
        'को-८६०३२', 'को-एम-०२६५', 'एमएस-१०००१', 'व्हीएसआय-४३४', 'को-९४०१२',
        'को-सी-६७१', 'व्हीएसआय-८००५', 'फुले २६५'
      ]),
      makeCropObj('wheat', 'गहू', IMG.wheat, [
        'लोकवन', 'एचडी-२९६७', 'एचडी-२१८९', 'त्र्यंबक (एनआयएडब्ल्यू-३०१)',
        'नेट्रावती (एनआयएडब्ल्यू-९१७)', 'गोदावरी (एनआयएडब्ल्यू-१४१५)', 'फुले समाधान', 'मॅक्रोनी गहू'
      ]),
      makeCropObj('pomegranate', 'डाळिंब', IMG.pomegranate, [
        'भगवा', 'सुपर भगवा', 'गणेश', 'मृदुला', 'आरक्ता', 'रुबी', 'फुले भगवा सुपर'
      ]),
      makeCropObj('banana', 'केळी', IMG.banana, [
        'ग्रँड नैन (जी-९)', 'श्रींती', 'बसराई', 'लाल केळी (रेड बनाना)',
        'येलक्की', 'सफेद वेलची', 'पुव्हन'
      ]),
      makeCropObj('chili', 'मिरची', IMG.chili, [
        'तेजा', 'पुसा ज्वाला', 'ब्याडगी', 'अग्निरेखा', 'फुले ज्योती',
        'परभणी तेज', 'संकरित हिरवी मिरची', 'सिमला मिरची / ढोबळी'
      ]),
      makeCropObj('groundnut', 'भुईमूग', IMG.groundnut, [
        'टॅग-२४', 'जेएल-५०१', 'एसबी-११', 'फुले प्रगती', 'फुले उन्नती', 'टीपीजी-४१', 'कोकण गौरव'
      ]),
      makeCropObj('chickpea', 'हरभरा', IMG.chickpea, [
        'विजय', 'दिग्विजय', 'जाकी-९२१८', 'विशाल', 'फुले विक्रम', 'काका-२', 'बीडीएनजी-७९७'
      ]),
      makeCropObj('mango', 'आंबा', IMG.mango, [
        'हापूस (अल्फोन्सो)', 'केशर', 'पायरी', 'तोतापुरी', 'रत्ना', 'सिंधू', 'लंगडा', 'दशहरी'
      ]),
      makeCropObj('maize', 'मका', IMG.maize, [
        'संकरित मका', 'आफ्रिकन टॉल', 'स्वीट कॉर्न', 'बेबी कॉर्न', 'पी-३३९६', 'फुले महाकांक्षा'
      ]),
      makeCropObj('rice', 'भात / तांदूळ', IMG.rice, [
        'इंद्रायणी', 'कोलम', 'रत्ना', 'बासमती', 'फुले समृद्धी', 'सह्याद्री भात', 'कर्जत-२', 'आंबेमोहोर'
      ]),
      makeCropObj('jowar', 'ज्वारी', IMG.wheat, [
        'मालदांडी ३५-१', 'फुले वसुंधरा', 'फुले रेवती', 'सीएसएच-९', 'परभणी मोती', 'सीएसएच-२५'
      ]),
      makeCropObj('bajra', 'बाजरी', IMG.maize, [
        'धनशक्ती', 'महाबीज बाजरी', '८६-एम-८६', 'प्रो-अॅग्रो बाजरी', 'आदिशक्ती'
      ]),
      makeCropObj('turmeric', 'हळद', IMG.turmeric, [
        'सेलम', 'फुले स्वरूपा', 'कृष्णा', 'राजापुरी', 'प्रतिभा', 'सोनिया'
      ]),
      makeCropObj('ginger', 'आले', IMG.turmeric, [
        'माहिम', 'रिओ-डी-जनेरो', 'हिमाचल वाण', 'नादिया', 'वरदा'
      ]),
      makeCropObj('orange', 'संत्रा / मोसंबी', IMG.orange, [
        'नागपुरी संत्रा', 'न्यूसेलार मोसंबी', 'काटोल गोल्ड', 'साई सरबती', 'फुले मोसंबी'
      ]),
      makeCropObj('watermelon', 'कलिंगड / खरबूज', IMG.watermelon, [
        'शुगर बेबी', 'किरण', 'नामधारी कलिंगड', 'अर्का मानिक', 'मधुरा खरबूज', 'हनीड्यू'
      ]),
      makeCropObj('brinjal', 'वांगी / भेंडी / भाजीपाला', IMG.brinjal, [
        'मांजरी गोटा', 'वैशाली वांगी', 'प्रगती वांगी', 'राधिका भेंडी', 'परभणी क्रांती',
        'अर्का अनामिका भेंडी', 'पुसा ड्रमस्टिक (शेवगा)', 'कोबी / फ्लॉवर वाण'
      ]),
      makeCropObj('pulses', 'तूर / मूग / उडीद', IMG.chickpea, [
        'बीडीएन-७११ तूर', 'आयसीपीएल-८७ तूर', 'फुले तृप्ती तूर', 'कोपरगाव मूग',
        'वैभव मूग', 'टीएयु-१ उडीद', 'बीडीयु-१ उडीद'
      ]),
      makeCropObj('oilseeds', 'तीळ / सूर्यफूल / करडई', IMG.soybean, [
        'फुले तीळ', 'एकेटी-६४ तीळ', 'मॉडर्न सूर्यफूल', 'फुले भास्कर सूर्यफूल',
        'भीमा करडई', 'एसएस-५६ करडई'
      ]),
      makeCropObj('fruits_other', 'पेरू / पपई / सीताफळ / चिकू', IMG.mango, [
        'लखनौ-४९ (सरदार) पेरू', 'तायवान पिंक पेरू', 'रेड लेडी पपई', 'तायवान पपई',
        'एनएमके-१ गोल्डन सीताफळ', 'बालानगर सीताफळ', 'कालीपत्ती चिकू', 'क्रिकेट बॉल चिकू'
      ])
    ];

    function escapeAttr(str) {
      return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/"/g, '&quot;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    }

    function speakFromEl(el) {
      if (!el) return;
      speakMarathi(el.getAttribute('data-speak') || '');
    }

    const QUICK_CHIPS = ['पाने पिवळसर पडत आहेत', 'पानांवर ठिपके दिसत आहेत', 'आज फवारणी करावी का?', 'खत व्यवस्थापन सांगा'];
    const STAGES = ['छाटणी झाली', 'पेरणी / लागवड झाली', 'वाढत आहे', 'फुले / मोहर आली', 'फळे / मणी धरली', 'तोडणीस तयार'];

    let darkMode = true;
    let isVerified = false;
    let currentEmail = '';
    try { currentEmail = localStorage.getItem('ks_active_email') || ''; } catch (e) {}

    let farmerProfile = {
      email: '',
      pwHash: '',
      state: '',
      district: '',
      taluka: '',
      village: '',
      stage: 'वाढत आहे',
      cropId: '',
      variety: '',
      selectedCropIds: [],
      varietiesByCrop: {},
      conditionByCrop: {}
    };

    let activeModalCropId = '';
    let tempModalVarieties = [];
    let tempModalStage = 'वाढत आहे';
    let tempModalConditionNote = '';

    let persistentNotes = [];
    let attachedImage = null;
    let selectedUnit = 'एकर';
    let selectedStage = 'पेरणी झाली';
    let gpsCoords = null;
    let messages = [{ sender: 'bot', text: 'नमस्कार! मी तुमचा AI असिस्टंट व पीक डॉक्टर आहे. कोणताही प्रश्न विचारा किंवा फोटो टाका.' }];

    function hashPassword(pw) {
      let h = 2166136261;
      for (let i = 0; i < pw.length; i++) {
        h ^= pw.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      return (h >>> 0).toString(16);
    }

    function profileStorageKeyForEmail(email) {
      return `ks_profile_${(email || '').toLowerCase().trim().replace(/[^a-z0-9@._-]/g, '_')}`;
    }

    function memoryStorageKeyForEmail(email) {
      return `ks_memory_${(email || 'guest').toLowerCase().trim().replace(/[^a-z0-9@._-]/g, '_')}`;
    }

    function emailKey(prefix) {
      const safe = (currentEmail || 'guest').toLowerCase().trim().replace(/[^a-z0-9@._-]/g, '_');
      return `${prefix}_${safe}`;
    }

    function detectStageFromText(txt) {
      const s = String(txt || '');
      if (/छाटणी|प्रुनिंग/i.test(s)) return 'छाटणी झाली';
      if (/फुलोरा|फुले आली|मोहर/i.test(s)) return 'फुले / मोहर आली';
      if (/फळे धरली|मणी|घड|शेंगा|कणस/i.test(s)) return 'फळे / मणी धरली';
      if (/तोडणी|काढणी|वेचणी/i.test(s)) return 'तोडणीस तयार';
      if (/पेरणी|लागवड/i.test(s)) return 'पेरणी / लागवड झाली';
      return '';
    }

    function captureImportantMemory(questionText, cropName, varietyName) {
      const q = String(questionText || '').trim();
      if (!q) return;
      const detectedStage = detectStageFromText(q);
      if (detectedStage) farmerProfile.stage = detectedStage;
      const isImportant = Boolean(detectedStage) ||
        /बाग|स्थिती|अवस्था|दिवस|फवारणी|खत|पाणी|रोग|कीड|वाण|पीक|शेत|ठिबक|लागवड|छाटणी|प्लॉट/i.test(q);
      if (!isImportant) return;

      const labelPrefix = cropName ? `${cropName}${varietyName ? ' (' + varietyName + ')' : ''}: ` : '';
      const entry = `${labelPrefix}${q}`.slice(0, 220);
      persistentNotes = [entry, ...persistentNotes.filter(x => x !== entry)].slice(0, 10);
      if (currentEmail) {
        try { localStorage.setItem(memoryStorageKeyForEmail(currentEmail), JSON.stringify(persistentNotes)); } catch (e) {}
      }
      saveCurrentProfile();
      renderHomeSummary();
    }

    function buildFarmContextForAI() {
      const ids = Array.isArray(farmerProfile.selectedCropIds) ? farmerProfile.selectedCropIds : [];
      const cropsInfo = ids.map(id => {
        const c = ALL_CROPS.find(x => x.id === id);
        if (!c) return '';
        const vars = (farmerProfile.varietiesByCrop && farmerProfile.varietiesByCrop[id]) || [];
        const cond = (farmerProfile.conditionByCrop && farmerProfile.conditionByCrop[id]) || '';
        const vPart = vars.length ? `वाण: [${vars.join(', ')}]` : '';
        const cPart = cond ? `स्थिती: ${cond}` : '';
        return `${c.name} (${[vPart, cPart].filter(Boolean).join(' | ') || 'निवडलेले पीक'})`;
      }).filter(Boolean);

      const parts = [];
      if (cropsInfo.length) parts.push(`निवडलेली पिके व वाण: ${cropsInfo.join(' ; ')}`);
      if (farmerProfile.stage) parts.push(`मुख्य टप्पा: ${farmerProfile.stage}`);
      if (persistentNotes.length) parts.push(`नोंदी: ${persistentNotes.join(' | ')}`);
      return parts.join(' || ');
    }

    function renderHomeSummary() {
      const el = document.getElementById('savedSummaryCompact');
      if (!el) return;
      const ids = Array.isArray(farmerProfile.selectedCropIds) ? farmerProfile.selectedCropIds : [];
      if (!ids.length) {
        el.textContent = 'अजून पिके निवडलेली नाहीत. "पिके" टॅबमध्ये जाऊन तुमची पिके, वाण व बागाची स्थिती सेव्ह करा.';
        return;
      }
      const summary = ids.map(id => {
        const c = ALL_CROPS.find(x => x.id === id);
        if (!c) return '';
        const vars = (farmerProfile.varietiesByCrop && farmerProfile.varietiesByCrop[id]) || [];
        const cond = (farmerProfile.conditionByCrop && farmerProfile.conditionByCrop[id]) || '';
        return `• ${c.name}${vars.length ? ' (' + vars.join(', ') + ')' : ''}${cond ? ' — ' + cond : ''}`;
      }).filter(Boolean);
      el.innerHTML = `<div style="font-weight:700;color:var(--text);margin-bottom:2px;">सेव्ह केलेली पिके व स्थिती (AI ला समजते):</div>${summary.join('<br>')}`;
    }

    function togglePasswordVisibility() {
      const inp = document.getElementById('inPassword');
      const btn = document.getElementById('eyeBtn');
      const isPass = inp.type === 'password';
      inp.type = isPass ? 'text' : 'password';
      btn.textContent = isPass ? '🙈' : '👁️';
    }

    function resetPasswordForEmail() {
      const em = document.getElementById('inEmail').value.trim().toLowerCase();
      const pw = document.getElementById('inPassword').value;
      if (!em || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(em)) {
        setVerifyStatus(false, 'आधी वैध ईमेल आयडी टाका.');
        return;
      }
      if (!pw || pw.length < 6) {
        setVerifyStatus(false, 'नवीन पासवर्ड (किमान ६ अक्षरे) टाका.');
        return;
      }
      try {
        const existingRaw = localStorage.getItem(profileStorageKeyForEmail(em));
        const existing = existingRaw ? JSON.parse(existingRaw) : { email: em };
        existing.pwHash = hashPassword(pw);
        localStorage.setItem(profileStorageKeyForEmail(em), JSON.stringify(existing));
      } catch (e) {}
      setVerifyStatus(true, 'नवीन पासवर्ड सेट व व्हेरिफाय झाला.');
      hideFormError();
    }

    function populateStates(selected = '') {
      const states = ['महाराष्ट्र', ...Object.keys(OTHER_STATE_DISTRICTS)];
      const sel = document.getElementById('selState');
      sel.innerHTML = '<option value="">-- राज्य निवडा --</option>' + states.map(s =>
        `<option value="${s}" ${s === selected ? 'selected' : ''}>${s}</option>`
      ).join('');
    }

    function populateDistricts(stateVal, selected = '') {
      const sel = document.getElementById('selDistrict');
      if (!stateVal) {
        sel.innerHTML = '<option value="">-- जिल्हा निवडा --</option>';
        populateTalukas('', '');
        return;
      }
      const list = stateVal === 'महाराष्ट्र' ? MH_DISTRICTS : (OTHER_STATE_DISTRICTS[stateVal] || ['मध्यवर्ती जिल्हा', 'उत्तर जिल्हा', 'दक्षिण जिल्हा']);
      const opts = selected && !list.includes(selected) ? [selected, ...list] : list;
      sel.innerHTML = '<option value="">-- जिल्हा निवडा --</option>' + opts.map(d =>
        `<option value="${d}" ${d === selected ? 'selected' : ''}>${d}</option>`
      ).join('');
      populateTalukas(sel.value, '');
    }

    function populateTalukas(districtVal, selected = '') {
      const sel = document.getElementById('selTaluka');
      if (!districtVal) {
        sel.innerHTML = '<option value="">-- तालुका निवडा --</option>';
        populateVillages('', '');
        return;
      }
      const list = TALUKAS_BY_DISTRICT[districtVal] || [`${districtVal} पूर्व`, `${districtVal} पश्चिम`, `${districtVal} मध्य`];
      const opts = selected && !list.includes(selected) ? [selected, ...list] : list;
      sel.innerHTML = '<option value="">-- तालुका निवडा --</option>' + opts.map(t =>
        `<option value="${t}" ${t === selected ? 'selected' : ''}>${t}</option>`
      ).join('');
      populateVillages(sel.value, '');
    }

    function populateVillages(talukaVal, selected = '') {
      const sel = document.getElementById('selVillage');
      if (!talukaVal) {
        sel.innerHTML = '<option value="">-- गाव निवडा --</option>';
        return;
      }
      const list = VILLAGES_BY_TALUKA[talukaVal] || [`${talukaVal} गाव १`, `${talukaVal} गाव २`, `${talukaVal} गाव ३`];
      const opts = selected && !list.includes(selected) ? [selected, ...list] : list;
      sel.innerHTML = '<option value="">-- गाव निवडा --</option>' + opts.map(v =>
        `<option value="${v}" ${v === selected ? 'selected' : ''}>${v}</option>`
      ).join('');
    }

    function onStateChange() { populateDistricts(document.getElementById('selState').value, ''); }
    function onDistrictChange() { populateTalukas(document.getElementById('selDistrict').value, ''); }
    function onTalukaChange() { populateVillages(document.getElementById('selTaluka').value, ''); }

    function setVerifyStatus(ok, text) {
      isVerified = !!ok;
      const vBtn = document.getElementById('verifyBtn');
      const msgEl = document.getElementById('verifyMsg');
      vBtn.classList.toggle('ok', isVerified);
      vBtn.textContent = isVerified ? '✓ व्हेरिफाय' : 'व्हेरिफाय';
      if (!text) {
        msgEl.textContent = '';
        msgEl.className = 'hidden';
        return;
      }
      msgEl.textContent = text;
      msgEl.className = isVerified ? 'ok-text' : 'err-text';
    }

    function onCredentialInput() {
      setVerifyStatus(false, '');
      hideFormError();
    }

    function showFormError(msg) {
      const el = document.getElementById('formError');
      el.textContent = msg;
      el.classList.remove('hidden');
    }

    function hideFormError() {
      const el = document.getElementById('formError');
      el.textContent = '';
      el.classList.add('hidden');
    }

    function verifyCredentials() {
      const em = document.getElementById('inEmail').value.trim().toLowerCase();
      const pw = document.getElementById('inPassword').value;

      if (!em || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(em)) {
        setVerifyStatus(false, 'वैध ईमेल आयडी टाका.');
        return false;
      }
      if (!pw || pw.length < 6) {
        setVerifyStatus(false, 'पासवर्ड किमान ६ अक्षरांचा असणे आवश्यक आहे.');
        return false;
      }

      try {
        const savedRaw = localStorage.getItem(profileStorageKeyForEmail(em));
        const candidateHash = hashPassword(pw);
        if (savedRaw) {
          const saved = JSON.parse(savedRaw);
          if (saved.pwHash && saved.pwHash !== candidateHash) {
            setVerifyStatus(false, 'पासवर्ड चुकीचा आहे. योग्य पासवर्ड टाका किंवा "नवीन पासवर्ड सेट करा" वापरा.');
            return false;
          }
        }
      } catch (e) {}

      setVerifyStatus(true, 'पडताळणी पूर्ण झाली.');
      hideFormError();
      return true;
    }

    function submitLogin(e) {
      e.preventDefault();
      hideFormError();

      const em = document.getElementById('inEmail').value.trim().toLowerCase();
      const pw = document.getElementById('inPassword').value;
      const st = document.getElementById('selState').value;
      const di = document.getElementById('selDistrict').value;
      const ta = document.getElementById('selTaluka').value;
      const vi = document.getElementById('selVillage').value;

      if (!em || !pw || !st || !di || !ta || !vi) {
        showFormError('सर्व माहिती भरणे आवश्यक आहे. कोणताही पर्याय रिकामा ठेवू नका.');
        return;
      }

      if (!verifyCredentials()) {
        showFormError('ईमेल किंवा पासवर्ड बरोबर नाही. योग्य पासवर्ड टाकून व्हेरिफाय करा.');
        return;
      }

      currentEmail = em;
      try { localStorage.setItem('ks_active_email', currentEmail); } catch (err) {}
      let existing = {};
      try {
        const existingRaw = localStorage.getItem(profileStorageKeyForEmail(currentEmail));
        if (existingRaw) existing = JSON.parse(existingRaw);
      } catch (err) {}

      farmerProfile = {
        ...existing,
        email: currentEmail,
        pwHash: existing.pwHash || hashPassword(pw),
        state: st,
        district: di,
        taluka: ta,
        village: vi,
        selectedCropIds: Array.isArray(existing.selectedCropIds) ? existing.selectedCropIds : [],
        varietiesByCrop: existing.varietiesByCrop || {},
        conditionByCrop: existing.conditionByCrop || {}
      };
      saveCurrentProfile();
      loadProfileForEmail(currentEmail);

      openMainAppView();
      switchTab('home');
      renderRecords();
      messages.push({
        sender: 'bot',
        text: `स्वागत आहे! ${vi}, ता. ${ta}, जि. ${di}, ${st} या ठिकाणासाठी तुमचे खाते (${currentEmail}) सुरू झाले आहे.`
      });
      renderChat();
    }

    function openMainAppView() {
      const loginEl = document.getElementById('loginGate');
      const mainEl = document.getElementById('mainAppContainer');
      if (loginEl) loginEl.style.display = 'none';
      if (mainEl) mainEl.style.display = 'flex';
    }

    function openLoginView() {
      const loginEl = document.getElementById('loginGate');
      const mainEl = document.getElementById('mainAppContainer');
      if (mainEl) mainEl.style.display = 'none';
      if (loginEl) loginEl.style.display = 'flex';
    }

    function loadProfileForEmail(email) {
      currentEmail = (email || '').trim().toLowerCase();
      try {
        if (currentEmail) localStorage.setItem('ks_active_email', currentEmail);
        const raw = currentEmail ? localStorage.getItem(profileStorageKeyForEmail(currentEmail)) : null;
        if (raw) {
          const parsed = JSON.parse(raw);
          farmerProfile = {
            ...farmerProfile,
            ...parsed,
            selectedCropIds: Array.isArray(parsed.selectedCropIds) ? parsed.selectedCropIds : (parsed.cropId ? [parsed.cropId] : []),
            varietiesByCrop: parsed.varietiesByCrop || {},
            conditionByCrop: parsed.conditionByCrop || {}
          };
        } else {
          farmerProfile = {
            email: currentEmail, pwHash: '', state: '', district: '', taluka: '', village: '',
            stage: 'वाढत आहे', cropId: '', variety: '',
            selectedCropIds: [], varietiesByCrop: {}, conditionByCrop: {}
          };
        }
        persistentNotes = JSON.parse(localStorage.getItem(memoryStorageKeyForEmail(currentEmail)) || '[]');
      } catch (e) {
        persistentNotes = [];
      }
      updateFarmerUI();
      renderHome();
      renderCropsTab();
      renderRecords();
    }

    function saveCurrentProfile() {
      if (!currentEmail) return;
      farmerProfile.email = currentEmail;
      try {
        localStorage.setItem(profileStorageKeyForEmail(currentEmail), JSON.stringify(farmerProfile));
      } catch (e) {}
      updateFarmerUI();
    }

    function updateFarmerUI() {
      const locParts = [farmerProfile.village, farmerProfile.taluka, farmerProfile.district, farmerProfile.state].filter(Boolean);
      const locStr = locParts.join(', ');
      document.getElementById('farmerBanner').textContent = `${currentEmail || 'लॉगिन करा'} • ${locStr || 'महाराष्ट्र'}`;
      document.getElementById('recordOwnerSub').textContent = `${currentEmail || 'अतिथी'} • ${locStr || 'महाराष्ट्र'}`;
      const fVil = document.getElementById('fVillage');
      if (fVil && !fVil.value.trim() && locStr) fVil.value = locStr;
    }

    function showLoginGate() {
      openLoginView();
      hideFormError();
      document.getElementById('inEmail').value = currentEmail || '';
      document.getElementById('inPassword').value = '';
      document.getElementById('inPassword').type = 'password';
      document.getElementById('eyeBtn').textContent = '👁️';
      setVerifyStatus(false, '');

      populateStates(farmerProfile.state || '');
      populateDistricts(farmerProfile.state || '', farmerProfile.district || '');
      populateTalukas(farmerProfile.district || '', farmerProfile.taluka || '');
      populateVillages(farmerProfile.taluka || '', farmerProfile.village || '');
    }

    function reopenLogin() { showLoginGate(); }

    function matchOption(selectEl, candidates) {
      if (!selectEl) return '';
      const opts = Array.from(selectEl.options).map(o => o.value).filter(Boolean);
      for (const cand of candidates) {
        if (!cand) continue;
        const cLow = cand.toLowerCase();
        const found = opts.find(o => o.toLowerCase() === cLow || o.toLowerCase().includes(cLow) || cLow.includes(o.toLowerCase()));
        if (found) return found;
      }
      return '';
    }

    async function detectAutoLocation() {
      if (!navigator.geolocation) return;
      navigator.geolocation.getCurrentPosition(async (pos) => {
        gpsCoords = { lat: pos.coords.latitude, lon: pos.coords.longitude };
        let addr = {};
        try {
          const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${gpsCoords.lat}&lon=${gpsCoords.lon}&accept-language=mr,en`);
          const j = await r.json();
          addr = j.address || {};
        } catch (e) {}

        const stSel = document.getElementById('selState');
        const matchedState = matchOption(stSel, [addr.state]);
        if (matchedState && !stSel.value) {
          stSel.value = matchedState;
          populateDistricts(matchedState, '');
        }

        const diSel = document.getElementById('selDistrict');
        const matchedDist = matchOption(diSel, [addr.state_district, addr.district]);
        if (matchedDist && !diSel.value) {
          diSel.value = matchedDist;
          populateTalukas(matchedDist, '');
        }

        const taSel = document.getElementById('selTaluka');
        const matchedTal = matchOption(taSel, [addr.county, addr.subdistrict, addr.block]);
        if (matchedTal && !taSel.value) {
          taSel.value = matchedTal;
          populateVillages(matchedTal, '');
        }

        const viSel = document.getElementById('selVillage');
        const matchedVil = matchOption(viSel, [addr.village, addr.town, addr.suburb, addr.city]);
        if (matchedVil && !viSel.value) {
          viSel.value = matchedVil;
        }
      }, () => {}, { enableHighAccuracy: true, timeout: 9000 });
    }

    function pickClearVoice() {
      if (!('speechSynthesis' in window)) return null;
      const voices = window.speechSynthesis.getVoices() || [];
      if (!voices.length) return null;
      const mrVoices = voices.filter(v => (v.lang || '').toLowerCase().startsWith('mr'));
      const hiOrInVoices = voices.filter(v => {
        const l = (v.lang || '').toLowerCase();
        return l.startsWith('hi') || l.includes('-in');
      });
      const pool = mrVoices.length ? mrVoices : (hiOrInVoices.length ? hiOrInVoices : voices);
      return pool.find(v => /google|natural|neural|india/i.test(v.name)) || pool[0];
    }

    function speakMarathi(text) {
      if (!('speechSynthesis' in window)) return;
      const cleanText = String(text || '')
        .replace(/\*\*+/g, '')
        .replace(/[#•🔊📍🌱⛅🏠]/g, ' ')
        .replace(/\s+/g, ' ')
        .trim();
      if (!cleanText) return;

      window.speechSynthesis.cancel();
      const chunks = cleanText.match(/[^।.!?;\n]+[।.!?;\n]?/g) || [cleanText];
      const chosen = pickClearVoice();

      chunks.forEach((part) => {
        const segment = part.trim();
        if (!segment) return;
        const u = new SpeechSynthesisUtterance(segment);
        if (chosen) {
          u.voice = chosen;
          u.lang = chosen.lang || 'mr-IN';
        } else {
          u.lang = 'mr-IN';
        }
        u.rate = 0.88;
        u.pitch = 0.96;
        u.volume = 1.0;
        window.speechSynthesis.speak(u);
      });
    }

    if ('speechSynthesis' in window && typeof window.speechSynthesis.onvoiceschanged !== 'undefined') {
      window.speechSynthesis.onvoiceschanged = () => { pickClearVoice(); };
    }

    function toggleTheme() {
      darkMode = !darkMode;
      const shell = document.getElementById('appShell');
      shell.className = 'ks-shell ' + (darkMode ? 'dark' : 'light');
      document.getElementById('themeBtn').textContent = darkMode ? '☀️' : '🌙';
    }

    function switchTab(name) {
      openMainAppView();
      ['home', 'crops', 'weather', 'records'].forEach(t => {
        const sec = document.getElementById('tab-' + t);
        const nav = document.getElementById('nav-' + t);
        if (sec) sec.classList.toggle('hidden', t !== name);
        if (nav) nav.classList.toggle('active', t === name);
      });
      const dock = document.getElementById('composerDock');
      if (dock) dock.classList.toggle('hidden', name !== 'home');
      if (name === 'home') renderHome();
      if (name === 'crops') renderCropsTab();
      if (name === 'weather') loadWeather();
      if (name === 'records') renderRecords();
    }

    function renderHome() {
      document.getElementById('quickScroll').innerHTML = QUICK_CHIPS.map(q =>
        `<button type="button" class="ks-chip" data-q="${escapeAttr(q)}" onclick="sendMsg(this.getAttribute('data-q'))">${escapeAttr(q)}</button>`
      ).join('');
      renderHomeSummary();
      renderChat();
    }

    async function shrinkDataUrl(dataUrl) {
      return new Promise((resolve) => {
        const img = new Image();
        img.onload = () => {
          const maxW = 768;
          const scale = img.width > maxW ? maxW / img.width : 1;
          const w = Math.max(1, Math.round(img.width * scale));
          const h = Math.max(1, Math.round(img.height * scale));
          const canvas = document.createElement('canvas');
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext('2d');
          if (!ctx) return resolve(dataUrl);
          ctx.drawImage(img, 0, 0, w, h);
          resolve(canvas.toDataURL('image/jpeg', 0.72));
        };
        img.onerror = () => resolve(dataUrl);
        img.src = dataUrl;
      });
    }

    async function sendMsg(custom) {
      const inp = document.getElementById('chatInput');
      const txt = (custom || inp.value).trim();
      const rawImg = attachedImage;
      if (!txt && !rawImg) return;

      const finalTxt = txt || 'हा फोटो पाहून काय दिसते ते आणि सविस्तर माहिती सांगा.';
      const imgToSend = rawImg ? await shrinkDataUrl(rawImg) : null;
      const ids = Array.isArray(farmerProfile.selectedCropIds) ? farmerProfile.selectedCropIds : [];
      const cropNames = ids.map(id => (ALL_CROPS.find(x => x.id === id) || {}).name).filter(Boolean).join(', ');
      const varietyNames = Object.values(farmerProfile.varietiesByCrop || {}).flat().filter(Boolean).join(', ');
      const regionStr = [farmerProfile.village, farmerProfile.taluka, farmerProfile.district, farmerProfile.state].filter(Boolean).join(', ');
      const farmContextStr = buildFarmContextForAI();

      captureImportantMemory(txt, cropNames, varietyNames);

      const historyPayload = messages.slice(-6).map(m => ({
        role: m.sender === 'user' ? 'user' : 'model',
        text: String(m.text || '').slice(0, 600)
      }));

      messages.push({ sender: 'user', text: finalTxt, image: rawImg });
      const typingIdx = messages.push({ sender: 'bot', text: 'तपासत आहे...' }) - 1;
      if (!custom) inp.value = '';
      removeImage();
      renderChat();

      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 50000);

      try {
        const res = await fetch('/api/ask', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({
            question: finalTxt,
            image: imgToSend,
            history: historyPayload,
            crop: cropNames,
            variety: varietyNames,
            stage: farmerProfile.stage || '',
            region: regionStr,
            farmContext: farmContextStr,
            savedMemory: persistentNotes.join(' | ')
          })
        });
        clearTimeout(timer);
        if (!res.ok) {
          messages[typingIdx] = { sender: 'bot', text: `सर्व्हर त्रुटी (${res.status}). कृपया पुन्हा प्रयत्न करा.` };
        } else {
          const data = await res.json();
          messages[typingIdx] = { sender: 'bot', text: data.reply || 'उत्तर मिळाले नाही.' };
        }
      } catch (e) {
        clearTimeout(timer);
        const reason = e && e.name === 'AbortError'
          ? 'सर्व्हरला उत्तर देण्यास वेळ लागला. कृपया पुन्हा प्रयत्न करा.'
          : 'नेटवर्क किंवा सर्व्हरशी संपर्क होऊ शकला नाही. कृपया पुन्हा प्रयत्न करा.';
        messages[typingIdx] = { sender: 'bot', text: reason };
      }
      renderChat();
    }

    function clearChat() {
      messages = [{ sender: 'bot', text: 'संवाद साफ केला आहे. नवीन प्रश्न किंवा फोटो टाका.' }];
      renderChat();
    }

    function renderChat() {
      document.getElementById('chatList').innerHTML = messages.map((m, i) => `
        <div class="${m.sender === 'user' ? 'ks-msg-user' : 'ks-msg-bot'}">
          ${m.image ? `<img src="${m.image}" style="width:100%;max-height:180px;object-fit:cover;border-radius:10px;margin-bottom:8px;" />` : ''}
          <div>${escapeAttr(m.text)}</div>
          ${m.sender === 'bot' ? `<div style="margin-top:6px;text-align:right;"><button type="button" class="ks-icon-btn" style="width:30px;height:30px;" onclick="speakMarathi(messages[${i}].text)">🔊</button></div>` : ''}
        </div>
      `).join('');
    }

    function triggerFilePicker(inputId) {
      const el = document.getElementById(inputId);
      if (!el) return;
      el.value = '';
      el.click();
    }

    function handleFile(e) {
      const file = e && e.target && e.target.files ? e.target.files[0] : null;
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        attachedImage = reader.result;
        const imgEl = document.getElementById('previewImg');
        const boxEl = document.getElementById('previewBox');
        if (imgEl) imgEl.src = attachedImage;
        if (boxEl) boxEl.classList.remove('hidden');
        switchTab('home');
      };
      reader.readAsDataURL(file);
    }

    function removeImage() {
      attachedImage = null;
      document.getElementById('previewBox').classList.add('hidden');
    }

    function startVoiceForInput(inputId, onDoneCallback) {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        speakMarathi('या ब्राउझरमध्ये थेट आवाज ओळखणे उपलब्ध नाही. कृपया टाइप करा.');
        return;
      }
      const r = new SR();
      r.lang = 'mr-IN';
      r.onresult = e => {
        const spoken = e.results[0][0].transcript;
        const inp = document.getElementById(inputId);
        if (inp) {
          inp.value = inp.value ? (inp.value + ' ' + spoken) : spoken;
          inp.dispatchEvent(new Event('input'));
        }
        if (typeof onDoneCallback === 'function') onDoneCallback(spoken);
      };
      r.start();
    }

    function clearCropSearch() {
      const inp = document.getElementById('cropSearchInput');
      if (inp) inp.value = '';
      renderCropsTab();
    }

    function renderCropsTab() {
      const q = (document.getElementById('cropSearchInput')?.value || '').trim().toLowerCase();
      const filtered = ALL_CROPS.filter(c => {
        if (!q) return true;
        const inName = c.name.toLowerCase().includes(q);
        const inVars = c.varieties.some(v => v.toLowerCase().includes(q));
        return inName || inVars;
      });

      const selIds = Array.isArray(farmerProfile.selectedCropIds) ? farmerProfile.selectedCropIds : [];
      const selNames = selIds.map(id => (ALL_CROPS.find(x => x.id === id) || {}).name).filter(Boolean);
      const barEl = document.getElementById('selectedCropsBar');
      if (barEl) {
        barEl.textContent = selNames.length
          ? `निवडलेली पिके (${selNames.length}): ${selNames.join(', ')}`
          : 'कोणत्याही पिकावर क्लिक करून सर्व वाण व बागाची स्थिती निवडा.';
      }

      const listEl = document.getElementById('cropsFullList');
      if (!listEl) return;
      if (!filtered.length) {
        listEl.innerHTML = '<div style="grid-column:1/-1;font-size:13px;color:var(--muted);padding:10px;">या नावाचे पीक सापडले नाही.</div>';
        return;
      }

      listEl.innerHTML = filtered.map(c => {
        const isSel = selIds.includes(c.id);
        const vCount = ((farmerProfile.varietiesByCrop || {})[c.id] || []).length;
        return `
          <button type="button" class="ks-crop-tile ${isSel ? 'selected' : ''}" onclick="openVarietyStep('${c.id}')">
            ${isSel ? `<span class="ks-crop-badge">${vCount > 0 ? vCount + ' वाण' : '✓'}</span>` : ''}
            <img src="${c.image}" alt="${escapeAttr(c.name)}" />
            <div style="padding:7px 4px;font-size:13px;font-weight:700;">${escapeAttr(c.name)}</div>
          </button>
        `;
      }).join('');
    }

    function saveSelectedCropsFromTab() {
      saveCurrentProfile();
      renderHomeSummary();
      messages.push({
        sender: 'bot',
        text: 'तुमची निवडलेली पिके, वाण व बागाची स्थिती सेव्ह झाली आहे. आता यानुसार सल्ला मिळेल.'
      });
      renderChat();
      switchTab('home');
    }

    function openVarietyStep(cropId) {
      const crop = ALL_CROPS.find(x => x.id === cropId);
      if (!crop) return;
      activeModalCropId = cropId;
      const existingVars = (farmerProfile.varietiesByCrop && farmerProfile.varietiesByCrop[cropId]) || [];
      tempModalVarieties = [...existingVars];
      renderVarietyModal(crop, '');
      document.getElementById('varietyModal').classList.remove('hidden');
    }

    function closeVarietyModal() {
      document.getElementById('varietyModal').classList.add('hidden');
    }

    function toggleTempVariety(varName) {
      const idx = tempModalVarieties.indexOf(varName);
      if (idx >= 0) tempModalVarieties.splice(idx, 1);
      else tempModalVarieties.push(varName);
      const crop = ALL_CROPS.find(x => x.id === activeModalCropId);
      const q = document.getElementById('varSearchInput')?.value || '';
      if (crop) renderVarietyModal(crop, q);
    }

    function addCustomVariety() {
      const inp = document.getElementById('customVarInput');
      const val = (inp?.value || '').trim();
      if (!val) return;
      if (!tempModalVarieties.includes(val)) tempModalVarieties.push(val);
      inp.value = '';
      const crop = ALL_CROPS.find(x => x.id === activeModalCropId);
      const q = document.getElementById('varSearchInput')?.value || '';
      if (crop) renderVarietyModal(crop, q);
    }

    function renderVarietyModal(crop, filterText = '') {
      const f = (filterText || '').trim().toLowerCase();
      const allOptions = Array.from(new Set([...crop.varieties, ...tempModalVarieties]));
      const visibleVars = allOptions.filter(v => !f || v.toLowerCase().includes(f));

      document.getElementById('varietyModalCard').innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <div style="font-weight:700;font-size:17px;">${escapeAttr(crop.name)} — वाण (व्हेरायटी) निवडा</div>
            <div style="font-size:12px;color:var(--muted);">एकापेक्षा जास्त वाण (सर्व प्लॉटसाठी) निवडू शकता.</div>
          </div>
          <button type="button" class="ks-close-btn" onclick="closeVarietyModal()" title="बंद करा">✖</button>
        </div>

        <div class="ks-search-box">
          <input id="varSearchInput" type="text" class="ks-input" value="${escapeAttr(filterText)}" placeholder="वाण शोधा..." oninput="renderVarietyModal(ALL_CROPS.find(x=>x.id===activeModalCropId), this.value)" />
          <button type="button" class="ks-icon-btn" onclick="startVoiceForInput('varSearchInput', v => renderVarietyModal(ALL_CROPS.find(x=>x.id===activeModalCropId), v))" title="माईकने वाण शोधा">🎤</button>
        </div>

        <div style="margin-top:10px;font-size:12px;color:var(--accent);font-weight:600;">
          निवडलेले वाण (${tempModalVarieties.length}): ${tempModalVarieties.length ? escapeAttr(tempModalVarieties.join(', ')) : 'कोणतेही नाही'}
        </div>

        <div class="ks-chip-row" style="margin-top:10px;">
          ${visibleVars.map(v => {
            const active = tempModalVarieties.includes(v);
            return `<button type="button" class="ks-chip ${active ? 'active' : ''}" data-v="${escapeAttr(v)}" onclick="toggleTempVariety(this.getAttribute('data-v'))">${active ? '✓ ' : ''}${escapeAttr(v)}</button>`;
          }).join('')}
        </div>

        <div style="display:flex;gap:6px;margin-top:12px;">
          <input id="customVarInput" type="text" class="ks-input" placeholder="इतर वाणाचे नाव लिहा..." />
          <button type="button" class="ks-chip active" onclick="addCustomVariety()">+ जोडा</button>
        </div>

        <div style="display:flex;gap:8px;margin-top:16px;">
          <button type="button" class="ks-secondary-btn" onclick="closeVarietyModal()">रद्द करा</button>
          <button type="button" class="ks-primary-btn" onclick="proceedToStageStep()">पुढे — बागाची स्थिती →</button>
        </div>
      `;
    }

    function proceedToStageStep() {
      const cropId = activeModalCropId;
      closeVarietyModal();
      const crop = ALL_CROPS.find(x => x.id === cropId);
      if (!crop) return;
      tempModalStage = farmerProfile.stage || 'वाढत आहे';
      tempModalConditionNote = (farmerProfile.conditionByCrop && farmerProfile.conditionByCrop[cropId]) || '';
      renderStageModal(crop);
      document.getElementById('stageModal').classList.remove('hidden');
    }

    function closeStageModal() {
      document.getElementById('stageModal').classList.add('hidden');
    }

    function renderStageModal(crop) {
      document.getElementById('stageModalCard').innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <div style="font-weight:700;font-size:17px;">${escapeAttr(crop.name)} — बागाची / पिकाची स्थिती</div>
            <div style="font-size:12px;color:var(--muted);">वाण: ${tempModalVarieties.length ? escapeAttr(tempModalVarieties.join(', ')) : 'निवडलेले नाही'}</div>
          </div>
          <button type="button" class="ks-close-btn" onclick="closeStageModal()" title="बंद करा">✖</button>
        </div>

        <div style="margin-top:12px;font-size:13px;font-weight:600;">सध्याचा टप्पा निवडा:</div>
        <div class="ks-chip-row">
          ${STAGES.map(st => `
            <button type="button" class="ks-chip ${tempModalStage === st ? 'active' : ''}" data-st="${escapeAttr(st)}" onclick="tempModalStage=this.getAttribute('data-st'); tempModalConditionNote=document.getElementById('condNoteInput').value; renderStageModal(ALL_CROPS.find(x=>x.id===activeModalCropId));">${escapeAttr(st)}</button>
          `).join('')}
        </div>

        <div style="margin-top:12px;font-size:13px;font-weight:600;">बागेची / पिकाची सविस्तर स्थिती (माईक किंवा टाइप करून लिहा):</div>
        <div class="ks-search-box">
          <input id="condNoteInput" type="text" class="ks-input" value="${escapeAttr(tempModalConditionNote)}" placeholder="उदा. छाटणीनंतर २५ दिवस झाले, ३ प्लॉट आहेत, मणी सेट होत आहेत..." />
          <button type="button" class="ks-icon-btn" onclick="startVoiceForInput('condNoteInput')" title="माईकने स्थिती सांगा">🎤</button>
        </div>

        <div style="display:flex;gap:8px;margin-top:16px;">
          <button type="button" class="ks-secondary-btn" onclick="closeStageModal(); openVarietyStep(activeModalCropId);">← मागे</button>
          <button type="button" class="ks-primary-btn" onclick="saveCropVarietyAndStage()">✓ सेव्ह करा</button>
        </div>
      `;
    }

    function saveCropVarietyAndStage() {
      const cropId = activeModalCropId;
      const crop = ALL_CROPS.find(x => x.id === cropId);
      if (!crop) return;
      const noteVal = (document.getElementById('condNoteInput')?.value || '').trim();
      const combinedCond = [tempModalStage, noteVal].filter(Boolean).join(' — ');

      if (!Array.isArray(farmerProfile.selectedCropIds)) farmerProfile.selectedCropIds = [];
      if (!farmerProfile.selectedCropIds.includes(cropId)) farmerProfile.selectedCropIds.push(cropId);

      farmerProfile.cropId = cropId;
      farmerProfile.variety = tempModalVarieties[0] || '';
      farmerProfile.stage = tempModalStage || 'वाढत आहे';
      farmerProfile.varietiesByCrop = farmerProfile.varietiesByCrop || {};
      farmerProfile.varietiesByCrop[cropId] = [...tempModalVarieties];
      farmerProfile.conditionByCrop = farmerProfile.conditionByCrop || {};
      farmerProfile.conditionByCrop[cropId] = combinedCond;

      const memLine = `${crop.name}${tempModalVarieties.length ? ' [' + tempModalVarieties.join(', ') + ']' : ''}: ${combinedCond}`;
      persistentNotes = [memLine, ...persistentNotes.filter(x => x !== memLine)].slice(0, 10);
      if (currentEmail) {
        try { localStorage.setItem(memoryStorageKeyForEmail(currentEmail), JSON.stringify(persistentNotes)); } catch (e) {}
      }

      saveCurrentProfile();
      closeStageModal();
      renderCropsTab();
      renderHomeSummary();
      messages.push({
        sender: 'bot',
        text: `सेव्ह झाले! पीक: ${crop.name}${tempModalVarieties.length ? ', वाण: ' + tempModalVarieties.join(', ') : ''}, स्थिती: ${combinedCond}.`
      });
      renderChat();
      switchTab('home');
    }

    function retryMarket() {
      document.getElementById('marketMsg').textContent = 'सध्या या बाजाराचे थेट दर सर्व्हरवरून उपलब्ध नाहीत. कृषी उत्पन्न बाजार समितीच्या नोंदणीकृत दरांची खात्री करा.';
    }

    async function loadWeather() {
      const body = document.getElementById('weatherBody');
      body.textContent = 'हवामान माहिती लोड होत आहे...';
      const renderW = async (lat, lon) => {
        try {
          const url = `https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation_probability&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto`;
          const res = await fetch(url);
          const data = await res.json();
          const temp = (data.current?.temperature_2m ?? 27.3).toFixed(1);
          const hum = Math.round(data.current?.relative_humidity_2m ?? 30);
          const rain = Math.round(data.current?.precipitation_probability ?? 0);
          const wind = (data.current?.wind_speed_10m ?? 5.2).toFixed(1);
          const days = ['आज', 'शनिवार', 'रविवार', 'सोमवार', 'मंगळवार'];
          const rows = (data.daily?.time || [0,1,2,3,4]).slice(0,5).map((_, idx) => {
            const mn = Math.round(data.daily?.temperature_2m_min?.[idx] ?? 15);
            const mx = Math.round(data.daily?.temperature_2m_max?.[idx] ?? 29);
            const rp = Math.round(data.daily?.precipitation_probability_max?.[idx] ?? 0);
            return `<div style="display:flex;justify-content:space-between;padding:10px 12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);font-size:13px;"><strong>${days[idx]}</strong><span>${mn}° / ${mx}°</span><span>${rp}%</span></div>`;
          }).join('');

          const speakSummary = `सध्याचे तापमान ${temp} अंश सेल्सिअस, आर्द्रता ${hum} टक्के आणि पावसाची शक्यता ${rain} टक्के आहे.`;
          body.innerHTML = `
            <div style="padding:14px;border-radius:14px;background:var(--surface-2);display:flex;justify-content:space-between;align-items:center;">
              <div style="font-size:34px;font-weight:700;">${temp}°C</div>
              <button type="button" class="ks-icon-btn" data-speak="${escapeAttr(speakSummary)}" onclick="speakFromEl(this)">🔊</button>
            </div>
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px;">
              <div class="ks-card" style="padding:10px;"><div style="font-size:12px;color:var(--muted);">आर्द्रता</div><div style="font-weight:700;">${hum}%</div></div>
              <div class="ks-card" style="padding:10px;"><div style="font-size:12px;color:var(--muted);">पाऊस शक्यता</div><div style="font-weight:700;">${rain}%</div></div>
              <div class="ks-card" style="padding:10px;"><div style="font-size:12px;color:var(--muted);">वारा वेग</div><div style="font-weight:700;">${wind}</div></div>
            </div>
            <div style="margin-top:12px;padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);">
              <div style="font-weight:700;font-size:14px;">उद्याचा सल्ला</div>
              <p style="font-size:13px;margin-top:4px;">उद्या पावसाची शक्यता ${rain}% आहे. फवारणी व पाणी नियोजन हवामानानुसार करा.</p>
            </div>
            <div style="font-weight:700;font-size:15px;margin-top:14px;">पुढील ५ दिवसांचा अंदाज — पावसाची शक्यता व तापमान.</div>
            <div style="display:flex;flex-direction:column;gap:8px;margin-top:8px;">${rows}</div>
            <div style="font-size:11px;color:var(--muted);margin-top:12px;">स्रोत: Open-Meteo. कृषीविषयक अँडव्हॉइजरी सूचना पहा व कृषी तज्ज्ञांचा सल्ला घ्या.</div>
          `;
        } catch (err) {
          body.textContent = 'हवामान डेटा लोड करण्यात अडचण आली. कृपया पुन्हा प्रयत्न करा.';
        }
      };

      if (gpsCoords) {
        renderW(gpsCoords.lat, gpsCoords.lon);
      } else if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          p => renderW(p.coords.latitude, p.coords.longitude),
          () => renderW(19.9975, 73.7898),
          { timeout: 7000 }
        );
      } else {
        renderW(19.9975, 73.7898);
      }
    }

    function toggleRecordForm() {
      document.getElementById('recordForm').classList.toggle('hidden');
      const fVil = document.getElementById('fVillage');
      const locDefault = [farmerProfile.village, farmerProfile.taluka, farmerProfile.district].filter(Boolean).join(', ');
      if (!fVil.value.trim() && locDefault) fVil.value = locDefault;
      renderStageChips();
    }

    function setUnit(u) {
      selectedUnit = u;
      ['एकर', 'हेक्टर', 'गुंठा'].forEach(x => {
        document.getElementById('u-' + x).classList.toggle('active', x === u);
      });
    }

    function renderStageChips() {
      document.getElementById('stageChips').innerHTML = STAGES.map(st =>
        `<button type="button" class="ks-chip ${selectedStage === st ? 'active' : ''}" data-st="${escapeAttr(st)}" onclick="selectedStage=this.getAttribute('data-st');renderStageChips();">${escapeAttr(st)}</button>`
      ).join('');
    }

    function saveRecord(e) {
      e.preventDefault();
      const locDefault = [farmerProfile.village, farmerProfile.taluka, farmerProfile.district].filter(Boolean).join(', ');
      const rec = {
        farmName: document.getElementById('fName').value.trim(),
        area: document.getElementById('fArea').value.trim(),
        unit: selectedUnit,
        village: document.getElementById('fVillage').value.trim() || locDefault,
        crop: document.getElementById('fCrop').value.trim(),
        stage: selectedStage,
        notes: document.getElementById('fNotes').value.trim()
      };
      if (!rec.farmName || !rec.area || !rec.village || !rec.crop) return;
      farmerProfile.stage = selectedStage;
      if (currentEmail && rec.notes) {
        persistentNotes = [`${rec.crop} (${rec.stage}): ${rec.notes}`, ...persistentNotes].slice(0, 10);
        try { localStorage.setItem(memoryStorageKeyForEmail(currentEmail), JSON.stringify(persistentNotes)); } catch (err) {}
      }
      saveCurrentProfile();
      const k = emailKey('kisan_records_py');
      let list = [];
      try { list = JSON.parse(localStorage.getItem(k) || '[]'); } catch (err) {}
      list.unshift(rec);
      try { localStorage.setItem(k, JSON.stringify(list)); } catch (err) {}
      e.target.reset();
      document.getElementById('recordForm').classList.add('hidden');
      renderRecords();
      renderHomeSummary();
    }

    function renderRecords() {
      let list = [];
      try { list = JSON.parse(localStorage.getItem(emailKey('kisan_records_py')) || '[]'); } catch (err) {}
      const box = document.getElementById('recordsList');
      if (!list.length) {
        box.innerHTML = '<div style="font-size:13px;color:var(--muted);">अजून कोणतीही नोंद नाही. "+ नवी नोंद" दाबून नोंद करा.</div>';
        return;
      }
      box.innerHTML = list.map(r => `
        <div style="padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);">
          <div style="font-weight:700;">${escapeAttr(r.farmName)} — ${escapeAttr(r.area)} ${escapeAttr(r.unit)}</div>
          <div style="font-size:13px;color:var(--muted);">${escapeAttr(r.village)} • पीक: ${escapeAttr(r.crop)} (${escapeAttr(r.stage)})</div>
          ${r.notes ? `<div style="font-size:13px;margin-top:4px;">${escapeAttr(r.notes)}</div>` : ''}
        </div>
      `).join('');
    }

    function finishSplashAndOpen() {
      window.__ksDismissSplashNow();
      try {
        const completeProfile = Boolean(
          currentEmail &&
          farmerProfile.pwHash &&
          farmerProfile.state &&
          farmerProfile.district &&
          farmerProfile.taluka &&
          farmerProfile.village
        );
        if (completeProfile) {
          openMainAppView();
        } else {
          showLoginGate();
        }
      } catch (e) {
        showLoginGate();
      }
    }

    try { loadProfileForEmail(currentEmail); } catch (e) {}
    try { renderCropsTab(); } catch (e) {}
    try { detectAutoLocation(); } catch (e) {}
    setTimeout(finishSplashAndOpen, 750);
  </script>
</body>
</html>
"""

BLOCKED_MODEL_TOKENS = ("tts", "live", "embedding", "imagen", "veo", "aqa", "bison", "gemma")

def is_chat_capable_model(name: str) -> bool:
    low = (name or "").lower()
    if not low or any(tok in low for tok in BLOCKED_MODEL_TOKENS):
        return False
    return "gemini" in low

def parse_data_url(data_url: str):
    if not data_url or not isinstance(data_url, str):
        return None, None
    match = re.match(r"^data:([a-zA-Z0-9.+-]+/[a-zA-Z0-9.+-]+);base64,(.+)$", data_url, re.DOTALL)
    if not match:
        return None, None
    mime_type = match.group(1).strip()
    b64_data = re.sub(r"\s+", "", match.group(2))
    return mime_type, b64_data

def discover_models(api_key: str):
    candidates = []
    if PREFERRED_MODEL:
        pref = PREFERRED_MODEL.replace("models/", "").strip()
        if is_chat_capable_model(pref):
            candidates.append(pref)
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for m in data.get("models") or []:
                methods = m.get("supportedGenerationMethods") or []
                name = str(m.get("name") or "").replace("models/", "").strip()
                if "generateContent" in methods and is_chat_capable_model(name):
                    if name not in candidates:
                        candidates.append(name)
    except Exception:
        pass
    for fallback in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        if fallback not in candidates:
            candidates.append(fallback)
    return candidates

def call_gemini(
    question: str,
    image_data_url: str,
    history: list,
    crop: str,
    variety: str,
    stage: str,
    region: str,
    farm_context: str = "",
    saved_memory: str = "",
) -> str:
    try:
        if not GEMINI_API_KEY:
            return (
                "GEMINI_API_KEY मिळाली नाही. Render च्या Environment मध्ये GEMINI_API_KEY जोडा "
                "आणि सर्व्हर रीस्टार्ट करा."
            )

        ctx_bits = []
        if region:
            ctx_bits.append(f"भाग: {region}")
        if farm_context:
            ctx_bits.append(f"शेतकऱ्याची पिके, वाण व स्थिती: {farm_context}")
        else:
            if crop:
                ctx_bits.append(f"निवडलेले पीक: {crop}")
            if variety:
                ctx_bits.append(f"वाण: {variety}")
            if stage:
                ctx_bits.append(f"सध्याची स्टेज: {stage}")
        if saved_memory:
            ctx_bits.append(f"सेव्ह केलेल्या नोंदी: {saved_memory}")
        ctx_str = (" शेतकरी व पिकाची संदर्भ माहिती: " + "; ".join(ctx_bits) + ".") if ctx_bits else ""

        system_instruction = (
            "तू एक सर्वसमावेशक, हुशार आणि मदतीला तत्पर AI असिस्टंट व 'पीक डॉक्टर' आहात. "
            "शेतकऱ्याने सेव्ह केलेली पिके, अनेक वाण आणि बागाची स्थिती/टप्पा तुला समजते. "
            "कोणताही प्रश्न किंवा कोणताही फोटो आल्यास स्पष्ट, अचूक आणि सोप्या मराठीत थेट उत्तर द्या. "
            "शेतकऱ्याची पिके, वाण व स्थिती लक्षात घेऊन सल्ला द्या; आवश्यक वाटल्यास शेवटी एक-दोन सोपे प्रश्न विचारा."
            + ctx_str
        )

        contents = []
        if isinstance(history, list):
            for item in history[-4:]:
                if not isinstance(item, dict):
                    continue
                role = "model" if item.get("role") == "model" else "user"
                msg_text = str(item.get("text") or "").strip()[:400]
                if msg_text and msg_text != "तपासत आहे...":
                    contents.append({"role": role, "parts": [{"text": msg_text}]})

        user_parts = [{"text": (question or "हा फोटो पाहून काय दिसते ते आणि सविस्तर माहिती सांगा.")[:1200]}]
        mime_type, b64_data = parse_data_url(image_data_url)
        if mime_type and b64_data and len(b64_data) < 3_500_000:
            user_parts.append({
                "inline_data": {
                    "mime_type": mime_type,
                    "data": b64_data,
                }
            })

        contents.append({"role": "user", "parts": user_parts})

        payload = json.dumps({
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
        }).encode("utf-8")

        last_error = "संपर्क होऊ शकला नाही."
        for model_name in discover_models(GEMINI_API_KEY):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={GEMINI_API_KEY}"
            )
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    candidates = body.get("candidates") or []
                    if candidates:
                        c_parts = (candidates[0].get("content") or {}).get("parts") or []
                        texts = [p.get("text", "") for p in c_parts if p.get("text")]
                        if texts:
                            return "\n".join(texts).strip()
            except urllib.error.HTTPError as err:
                err_msg = ""
                try:
                    err_msg = err.read().decode("utf-8", errors="ignore")
                except Exception:
                    err_msg = ""
                last_error = f"HTTP {err.code} ({model_name}): {err_msg[:160]}"
                if err.code in (400, 401, 403, 429):
                    return f"Gemini API अडचण — {last_error}"
                continue
            except Exception as exc:
                last_error = f"नेटवर्क/सर्व्हर त्रुटी ({model_name}): {str(exc)[:130]}"
                continue

        return f"Gemini प्रतिसाद मिळाला नाही — {last_error}"
    except Exception as exc:
        return f"सर्व्हरवर प्रक्रिया करताना त्रुटी आली: {str(exc)[:150]}"

@app.route("/api/ask", methods=["POST"])
def api_ask():
    try:
        data = request.get_json(silent=True) or {}
        question = str(data.get("question") or "").strip()
        image_data_url = str(data.get("image") or "")
        history = data.get("history") if isinstance(data.get("history"), list) else []
        crop = str(data.get("crop") or "")
        variety = str(data.get("variety") or "")
        stage = str(data.get("stage") or "")
        region = str(data.get("region") or "")
        farm_context = str(data.get("farmContext") or "")
        saved_memory = str(data.get("savedMemory") or "")
        reply = call_gemini(
            question,
            image_data_url,
            history,
            crop,
            variety,
            stage,
            region,
            farm_context=farm_context,
            saved_memory=saved_memory,
        )
        return jsonify({"reply": reply})
    except Exception as exc:
        return jsonify({"reply": f"सर्व्हरवर अंतर्गत त्रुटी आली: {str(exc)[:150]}"})

@app.route("/")
def index():
    return Response(HTML_PAGE, mimetype="text/html")

@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
