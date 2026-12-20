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
      --danger: #ef4444;
    }
    .ks-shell.light {
      --bg: #f3faf6; --surface: #ffffff; --surface-2: #e6f4ec;
      --border: #b7dec8; --text: #0b2416; --muted: #3d634d;
      --accent: #16a34a; --accent-text: #ffffff;
      --bubble-user: #dcfce7; --bubble-bot: #eef7f1;
      --danger: #dc2626;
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
      flex: 1; padding: 14px 14px 190px;
      display: flex; flex-direction: column; gap: 14px;
    }
    .ks-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 14px;
    }
    .ks-crop-grid {
      display: grid; grid-template-columns: repeat(3, 1fr);
      gap: 10px; margin-top: 10px;
    }
    .ks-crop-tile {
      border: 1px solid var(--border); border-radius: 12px;
      overflow: hidden; background: var(--surface-2);
      cursor: pointer; text-align: center; color: var(--text);
    }
    .ks-crop-tile.active { border: 2px solid var(--accent); }
    .ks-crop-tile img { width: 100%; height: 68px; object-fit: cover; display: block; }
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
    .hidden { display: none !important; }
    .modal-bg {
      position: fixed; inset: 0; background: rgba(0,0,0,0.78);
      z-index: 45; display: flex; justify-content: center; align-items: flex-end;
    }
    .modal-box {
      width: 100%; max-width: 480px; max-height: 88vh;
      overflow-y: auto; border-radius: 20px 20px 0 0;
    }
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
          <section id="tab-home">
            <div class="ks-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <div>
                  <div style="font-weight:700;font-size:16px;">माझी शेती स्थिती</div>
                  <div id="autoLocationLine" style="font-size:12px;color:var(--muted);margin-top:2px;"></div>
                </div>
                <button type="button" class="ks-icon-btn" data-speak="माझी शेती स्थिती. आधी पीक निवडा, मग वाण निवडा. त्यानुसार कामांचे वेळापत्रक बदलेल." onclick="speakFromEl(this)">🔊</button>
              </div>
              <p style="font-size:13px;color:var(--muted);margin-top:6px;">
                १. पीक निवडा २. वाण निवडा — सल्ला व वेळापत्रक आपोआप बदलेल.
              </p>
              <div id="cropLabel" style="margin-top:12px;font-weight:600;font-size:14px;">१. पीक निवडा — निवडलेले नाही</div>
              <div id="cropGrid" class="ks-crop-grid"></div>
              <div id="varietySection" class="hidden">
                <div style="margin-top:14px;font-weight:600;font-size:14px;">२. वाण (व्हेरायटी) निवडा</div>
                <div id="varietyChips" class="ks-chip-row"></div>
                <div id="scheduleTitle" style="margin-top:16px;font-weight:700;font-size:15px;"></div>
                <div id="scheduleList" style="display:flex;flex-direction:column;gap:8px;margin-top:8px;"></div>
              </div>

              <div id="savedMemoryBox" style="margin-top:14px;padding:10px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);font-size:12px;">
                <div style="font-weight:700;margin-bottom:4px;">💾 सेव्ह केलेली शेती व पिकाची स्थिती (ईमेलनुसार कायमस्वरूपी)</div>
                <div id="savedMemoryText" style="color:var(--muted);">अजून विशेष स्थिती नोंदवलेली नाही. बागेची/पिकाची स्थिती सांगितल्यावर ती येथे कायमस्वरूपी सेव्ह होईल.</div>
              </div>
            </div>

            <div id="previewBox" class="ks-card hidden" style="display:flex;align-items:center;gap:10px;">
              <img id="previewImg" src="" alt="फोटो" style="width:58px;height:58px;border-radius:10px;object-fit:cover;" />
              <div style="flex:1;font-size:13px;">फोटो जोडला आहे. प्रश्न पाठवा.</div>
              <button type="button" class="ks-icon-btn" onclick="removeImage()">✖</button>
            </div>

            <div id="chatList" class="ks-chat-list"></div>
          </section>

          <section id="tab-crops" class="hidden">
            <div class="ks-card">
              <div id="cropsMenuHeading" style="font-weight:700;font-size:16px;">राज्यातील सर्व पिके</div>
              <p id="cropsMenuSub" style="font-size:13px;color:var(--muted);margin-top:4px;">कोणत्याही पिकावर क्लिक करून संपूर्ण माहिती व सल्ला पाहा.</p>
              <div id="cropsFullList" class="ks-crop-grid"></div>
            </div>
            <div class="ks-card">
              <div style="font-weight:700;font-size:15px;margin-bottom:8px;">बाजारभाव स्थिती</div>
              <div style="padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);font-size:13px;">
                <div id="marketMsg">या बाजारासाठी आत्ताचे दर उपलब्ध झाले नाहीत. नंतर पुन्हा प्रयत्न करा किंवा जवळचा अन्य बाजार निवडा.</div>
                <button type="button" class="ks-primary-btn" style="margin-top:10px;" onclick="retryMarket()">पुन्हा प्रयत्न करा</button>
              </div>
            </div>
          </section>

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
            <button type="button" class="ks-icon-btn" onclick="startVoice()">🎤</button>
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

  <div id="cropModal" class="modal-bg hidden">
    <div id="cropModalContent" class="ks-card modal-box"></div>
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
      rice: 'https://images.unsplash.com/photo-1536304993881-ff6e9eefa2a6?auto=format&fit=crop&w=400&q=80'
    };

    function makeCropObj(id, name, image, season, soil, irrigation, duration, harvest, packing, varieties, carePoints, schedule) {
      return { id, name, image, season, soil, irrigation, duration, harvest, packing, varieties, carePoints, schedule };
    }

    const DEFAULT_SCHEDULE = [
      { range: 'दिवस १–२०', task: 'जमीन तयारी, योग्य वाणाची निवड व पेरणी/लागवड आणि पहिले हलके सिंचन.' },
      { range: 'दिवस २१–५०', task: 'तण नियंत्रण, कोळपणी/खुरपणी आणि पिकाच्या गरजेनुसार खत व्यवस्थापन.' },
      { range: 'दिवस ५१–८५', task: 'फुलोरा व दाणे/फळे भरण्याची अवस्था; कीड व रोगांची नियमित तपासणी.' },
      { range: 'दिवस ८६–१२०', task: 'पक्वता तपासणी, काढणी, प्रतवारी व योग्य साठवण/बाजारभाव नियोजन.' }
    ];

    const ALL_CROPS = [
      makeCropObj('grapes', 'द्राक्ष', IMG.grapes, 'डिसेंबर – एप्रिल', 'चिकणमाती ते गाळणी माती', 'ठिबक सिंचन — दर ५–६ दिवसांनी', '४–५ महिने (काढणीपर्यंत)', 'फेब्रुवारी – एप्रिल', '२ किलो / ४ किलो पेटी; थंड कोठारी ०–२°C साठवण', ['थॉमसन सीडलेस', 'शरद', 'सोनाका', 'प्लेन सीडलेस'], [
        'वेलीची छाटणी डिसेंबरमध्ये करा.',
        'बोर्डो मिश्रणाने बुरशी नियंत्रण ठेवा.',
        'गुच्छांवर कापडी कव्हर वापरून फळांचे संरक्षण करा.'
      ], [
        { range: 'दिवस १–१५', task: 'वेलीची छाटणी व फांद्या घडवणे; बोर्डो मिश्रणाची फवारणी.' },
        { range: 'दिवस १६–३०', task: 'दबाव बाष्पी व सुरी तोडणी; पहिले हलके पाणी.' },
        { range: 'दिवस ३१–४५', task: 'पानदुरुस्ती (सूक्ष्म छाटणी) व गुच्छ निवड.' },
        { range: 'दिवस ४६–६०', task: 'फुलोरा — मण्यांची अर्क वाढवणी; हलके पाणी.' },
        { range: 'दिवस ६१–९०', task: 'फळ घडल्यावर गुच्छ वाढीसाठी पोटॅश व ठिबक पाणी.' },
        { range: 'दिवस ९१–१२०', task: 'गुच्छांवर कापडी कव्हर घालणे; बुरशी नियंत्रण.' },
        { range: 'दिवस १२१–१५०', task: 'तोडणीपूर्वी तयारी, ग्रेडिंग व पॅकिंग; बाजारभाव पहा.' }
      ]),
      makeCropObj('tomato', 'टोमॅटो', IMG.tomato, 'खरीप / रब्बी / उन्हाळी', 'चांगला निचरा होणारी मध्यम काळी जमीन', 'ठिबक सिंचन — जमिनीच्या मगदुराप्रमाणे', '७०–९० दिवस', 'लागवडीनंतर १०–१२ आठवड्यांपासून', 'क्रेट किंवा जाळीच्या पिशव्यांत सावलीत साठवण', ['अभिषेक', 'भाग्यश्री', 'संकरित वाण'], [
        'पाने पिवळसर पडत असल्यास नत्र/सूक्ष्म अन्नद्रव्ये तपासा.',
        'पानांवर ठिपके दिसल्यास बुरशीनाशकाचा कृषी सल्ला घ्या.',
        'ओलावा एकसारखा ठेवा जेणेकरून फळे फुटणार नाहीत.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('onion', 'कांदा', IMG.onion, 'रब्बी / खरीप / लेट खरीप', 'भुसभुशीत, मध्यम ते भारी निचऱ्याची जमीन', 'दर ७–१० दिवसांनी आवश्यकतेनुसार पाणी', '९५–१२० दिवस', 'मान पडल्यावर व पाला सुकल्यावर काढणी', 'गोणपाट / जाळी पोती; हवेशीर जागी साठवण', ['एन-५३', 'पुना फुरसुंगी', 'ॲग्रोफाउंड लाईट रेड'], [
        'काढणीपूर्वी १०–१२ दिवस पाणी बंद करा.',
        'साठवणीपूर्वी कांदा चांगला सुकवून घ्या.',
        'फुलकिडी आणि करपा रोगासाठी वेळेवर तपासणी करा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('cotton', 'कापूस', IMG.cotton, 'खरीप', 'काळी कसदार व निचऱ्याची जमीन', 'पावसाचा खंड पडल्यास ठिबक/पाट पाणी', '१५०–१८० दिवस', 'बोंडे पूर्ण उमलल्यावर टप्प्याटप्प्याने वेचणी', 'स्वच्छ व कोरड्या गोणपाटात साठवण', ['बीटी संकरित वाण', 'देशी कापूस', 'सुपर कॉटन'], [
        'गुलाबी बोंड अळीसाठी कामगंध सापळे व नियमित सर्वेक्षण करा.',
        'ओलावा टिकवून ठेवण्यासाठी आच्छादन व योग्य अंतर ठेवा.',
        'पिकाची पाने कोरडी असताना कापूस वेचा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('soybean', 'सोयाबीन', IMG.soybean, 'खरीप', 'मध्यम ते भारी निचऱ्याची जमीन', 'शेंगा भरताना पाण्याचा ताण टाळा', '८५–१०५ दिवस', '८०–८५% पाने पिवळी पडून गळल्यावर कापणी', 'चांगले वाळवून पोत्यांत साठवण', ['जेएस-३३५', 'एमएयुएस-७१', 'केडीएस-७२६'], [
        'पेरणीपूर्वी बीजप्रक्रिया व योग्य अंतर राखा.',
        'पाने खाणारी अळी व तांबेरा रोगासाठी तपासणी करा.',
        'शेंगा भरण्याच्या काळात ओलावा राखा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('sugarcane', 'ऊस', IMG.sugarcane, 'आडसाली / पूर्व हंगामी / सुरू', 'खोल, सुपीक व निचऱ्याची काळी जमीन', 'ठिबक किंवा दर ८–१२ दिवसांनी सिंचन', '१२–१८ महिने', 'कांड्या परिपक्व झाल्यावर तोडणी', 'लवकरात लवकर कारखान्यात/गळीतास पाठवा', ['को-८६०३२', 'एमएस-१०००१', 'को-एम-०२६५'], [
        'बेणे निवडताना निरोगी व डोळे सुस्थितीत असलेली कांडी निवडा.',
        'भरणी व खतांचे हप्ते वेळेवर द्या.',
        'खोडकिडा व लोकरी माव्यासाठी लक्ष ठेवा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('wheat', 'गहू', IMG.wheat, 'रब्बी', 'मध्यम ते भारी पाण्याचा निचरा होणारी जमीन', 'मुकुटमुळे, कांडी, फुलोरा व दाणे भरताना पाणी', '१००–१२० दिवस', 'ओंब्या पिवळ्या पडून दाणे टणक झाल्यावर कापणी', 'वाळवून कोरड्या जागी पोत्यांत साठवण', ['लोकवन', 'एचडी-२९६७', 'त्र्यंबक'], [
        'मुकुटमुळे फुटण्याच्या अवस्थेत (२१ दिवसांनी) पाणी चुकवू नका.',
        'तांबेरा व माव्यासाठी वेळेवर निरीक्षण करा.',
        'दाणे भरण्याच्या वेळी कडक उष्णतेत हलके पाणी द्या.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('maize', 'मका', IMG.maize, 'खरीप / रब्बी / उन्हाळी', 'चांगला निचरा होणारी गाळणी ते मध्यम जमीन', 'तुरा येणे व कणसात दाणे भरताना पाणी', '८५–११० दिवस', 'कणसाची साल पिवळसर व दाणे टणक झाल्यावर काढणी', 'चांगले वाळवून साठवण करा', ['संकरित मका', 'आफ्रिकन टॉल', 'स्वीट कॉर्न'], [
        'अमेरिकन लष्करी अळीसाठी पोंग्याची तपासणी करा.',
        'कणसात दाणे भरताना जमिनीत पुरेसा ओलावा ठेवा.',
        'पेरणीचे अंतर व खत डोस संतुलित ठेवा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('pomegranate', 'डाळिंब', IMG.pomegranate, 'मृग / हस्त / आंबे बहार', 'हलकी ते मध्यम निचऱ्याची जमीन', 'ठिबक सिंचन — हंगाम व बागेच्या वयाप्रमाणे', '५–६ महिने (बहार धरल्यापासून)', 'फळांचा रंग व आवाज तपासून तोडणी', 'क्रेट/बॉक्समध्ये ग्रेडिंग करून साठवण', ['भगवा', 'सुपर भगवा', 'गणेश'], [
        'तेल्या व मर रोगासाठी स्वच्छता व कृषी सल्ला पाळा.',
        'फळ तडकणे टाळण्यासाठी ठिबक ओलावा स्थिर ठेवा.',
        'फळांवर बुरशी/कीड दिसल्यास तात्काळ तपासणी करा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('banana', 'केळी', IMG.banana, 'खरीप / रब्बी / उन्हाळी', 'सेंद्रिय पदार्थयुक्त, खोल व निचऱ्याची जमीन', 'ठिबक सिंचन — दररोज/आवश्यकतेनुसार', '११–१४ महिने', 'बोटांची कडा भरल्यावर व रंग बदलल्यावर कापणी', 'घड सावलीत ठेवून क्रेट/पॅकिंग करा', ['ग्रँड नैन', 'श्रींती', 'बसराई'], [
        'झुंड पडू नये म्हणून बांबूचा आधार द्या.',
        'करपा व विषाणूजन्य रोगासाठी बाग तपासा.',
        'नत्र व पोटॅश खतांचे हप्ते वेळेवर द्या.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('chili', 'मिरची', IMG.chili, 'खरीप / रब्बी / उन्हाळी', 'चांगला निचरा होणारी मध्यम जमीन', 'दर ६–८ दिवसांनी किंवा ठिबकने पाणी', '९०–१५० दिवस', 'लाल/हिरव्या मिरच्या पूर्ण तयार झाल्यावर तोडणी', 'सावलीत सुकवून पोत्यात/क्रेटमध्ये साठवण', ['तेजा', 'संकरित मिरची', 'पुसा ज्वाला'], [
        'चुरडा-मुरडा व फुलकिडीसाठी सुरुवातीपासून लक्ष ठेवा.',
        'जास्त पाणी साचू देऊ नका.',
        'फळधारणेवेळी सूक्ष्म अन्नद्रव्ये तपासा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('groundnut', 'भुईमूग', IMG.groundnut, 'खरीप / उन्हाळी', 'भुसभुशीत, वाळू-मिश्रित मध्यम जमीन', 'आऱ्या सुटताना व शेंगा पोसताना पाणी', '९५–११५ दिवस', 'पाने पिवळी पडून शेंगांची साल आतून काळी झाल्यावर काढणी', 'शेंगा चांगल्या वाळवून साठवण करा', ['टॅग-२४', 'जेएल-५०१', 'एसबी-११'], [
        'आऱ्या जमिनीत जाताना माती भुसभुशीत ठेवा.',
        'टिक्का व तांबेरा रोगासाठी लक्ष ठेवा.',
        'कॅल्शियम व जिप्समचा वापर योग्य वेळी करा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('chickpea', 'हरभरा', IMG.chickpea, 'रब्बी', 'मध्यम ते भारी पाण्याचा निचरा होणारी जमीन', 'घाटे भरताना आवश्यकतेनुसार १–२ पाणी', '९०–११० दिवस', 'पाने सुकून घाटे वाळल्यावर कापणी', 'वाळवून स्वच्छ करून साठवण करा', ['विजय', 'दिग्विजय', 'जाकी-९२१८'], [
        'घाटे अळीसाठी पक्षीथांबे व कामगंध सापळे वापरा.',
        'मर रोगासाठी पेरणीपूर्वी बीजप्रक्रिया करा.',
        'अति पाणी देणे टाळा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('mango', 'आंबा', IMG.mango, 'उन्हाळी (मोहर नोव्हेंबर–फेब्रुवारी)', 'चांगला निचरा होणारी जांभ्या/मध्यम जमीन', 'फळधारणेनंतर दर १०–१५ दिवसांनी पाणी', 'मोहरापासून ३.५–४.५ महिने', 'एप्रिल – जून (कोय कडक व पक्वता आल्यावर)', 'लाकडी/पुठ्ठ्याच्या क्रेटमध्ये गवत/पेंढ्यासह पॅकिंग', ['हापूस', 'केशर', 'पायरी'], [
        'मोहर व फळधारणेवेळी तुडतुडे व भुरी रोगाकडे लक्ष द्या.',
        'फळगळ रोखण्यासाठी संतुलित सिंचन करा.',
        'पक्वतेची खात्री करूनच तोडणी करा.'
      ], DEFAULT_SCHEDULE),
      makeCropObj('rice', 'भात / तांदूळ', IMG.rice, 'खरीप', 'पाणी साठवून ठेवणारी चिकण/गाळणी जमीन', 'रोप लावणीनंतर व पोटरी/फुलोरा काळात पाणी', '११०–१४० दिवस', '८०% लोंब्या पिवळ्या पडून दाणे भरल्यावर कापणी', 'मळणी करून चांगले वाळवून साठवण करा', ['इंद्रायणी', 'कोलम', 'रत्ना'], [
        'रोपवाटिका व मुख्य शेतात तण नियंत्रण ठेवा.',
        'करपा व खोडकिडीसाठी नियमित तपासणी करा.',
        'काढणीपूर्वी ७–१० दिवस पाणी काढून टाका.'
      ], DEFAULT_SCHEDULE)
    ];

    const STATE_CROP_IDS = {
      'महाराष्ट्र': ['grapes', 'cotton', 'soybean', 'onion', 'tomato', 'sugarcane', 'wheat', 'pomegranate', 'banana', 'chili', 'groundnut', 'chickpea', 'mango', 'maize', 'rice'],
      'कर्नाटक': ['rice', 'maize', 'cotton', 'sugarcane', 'groundnut', 'chickpea', 'grapes', 'pomegranate', 'banana', 'mango', 'tomato', 'onion'],
      'गुजरात': ['cotton', 'groundnut', 'wheat', 'maize', 'onion', 'tomato', 'banana', 'mango', 'chili', 'rice'],
      'मध्य प्रदेश': ['soybean', 'wheat', 'chickpea', 'maize', 'cotton', 'onion', 'tomato', 'rice'],
      'तेलंगणा': ['rice', 'cotton', 'maize', 'chili', 'soybean', 'groundnut', 'mango', 'tomato'],
      'गोवा': ['rice', 'mango', 'banana', 'groundnut', 'chili'],
      'राजस्थान': ['wheat', 'chickpea', 'maize', 'groundnut', 'onion', 'tomato', 'cotton']
    };

    function getCropsForState(stateName) {
      const ids = STATE_CROP_IDS[stateName] || STATE_CROP_IDS['महाराष्ट्र'];
      const list = ids.map(id => ALL_CROPS.find(c => c.id === id)).filter(Boolean);
      return list.length ? list : ALL_CROPS.slice(0, 6);
    }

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
    const STAGES = ['पेरणी झाली', 'वाढत आहे', 'फुले आली', 'फळे धरली', 'तोडणीस तयार', 'काढणी झाली'];

    let darkMode = true;
    let isVerified = false;
    let currentEmail = '';
    try { currentEmail = localStorage.getItem('ks_active_email') || ''; } catch (e) {}
    let farmerProfile = { email: '', pwHash: '', state: '', district: '', taluka: '', village: '', stage: 'वाढत आहे', cropId: '', variety: '' };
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
      if (/फुलोरा|फुले आली|मोहर/i.test(s)) return 'फुले आली';
      if (/फळे धरली|मणी|घड|शेंगा|कणस/i.test(s)) return 'फळे धरली';
      if (/तोडणी|काढणी|वेचणी/i.test(s)) return 'तोडणीस तयार';
      if (/पेरणी|लागवड/i.test(s)) return 'पेरणी झाली';
      return '';
    }

    function captureImportantMemory(questionText, cropName, varietyName) {
      if (!currentEmail) return;
      const q = String(questionText || '').trim();
      if (!q) return;
      const detectedStage = detectStageFromText(q);
      if (detectedStage) {
        farmerProfile.stage = detectedStage;
      }
      const isImportant = Boolean(detectedStage) ||
        /बाग|स्थिती|अवस्था|दिवस|फवारणी|खत|पाणी|रोग|कीड|वाण|पीक|शेत|ठिबक|लागवड|छाटणी/i.test(q);
      if (!isImportant) return;

      const labelPrefix = cropName ? `${cropName}${varietyName ? ' (' + varietyName + ')' : ''}: ` : '';
      const entry = `${labelPrefix}${q}`.slice(0, 220);
      persistentNotes = [entry, ...persistentNotes.filter(x => x !== entry)].slice(0, 8);
      try {
        localStorage.setItem(memoryStorageKeyForEmail(currentEmail), JSON.stringify(persistentNotes));
      } catch (e) {}
      saveCurrentProfile();
      renderMemoryBox();
    }

    function renderMemoryBox() {
      const el = document.getElementById('savedMemoryText');
      if (!el) return;
      if (!persistentNotes.length) {
        el.textContent = 'अजून विशेष स्थिती नोंदवलेली नाही. बागेची/पिकाची स्थिती सांगितल्यावर ती येथे कायमस्वरूपी सेव्ह होईल.';
        return;
      }
      el.innerHTML = persistentNotes.map(n => `<div>• ${escapeAttr(n)}</div>`).join('');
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
        village: vi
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
          farmerProfile = { ...farmerProfile, ...JSON.parse(raw) };
        } else {
          farmerProfile = {
            email: currentEmail, pwHash: '', state: '', district: '', taluka: '', village: '',
            stage: 'वाढत आहे', cropId: '', variety: ''
          };
        }
        persistentNotes = JSON.parse(localStorage.getItem(memoryStorageKeyForEmail(currentEmail)) || '[]');
      } catch (e) {
        persistentNotes = [];
      }
      if (farmerProfile.cropId) {
        const c = ALL_CROPS.find(x => x.id === farmerProfile.cropId);
        if (c) {
          document.getElementById('cropLabel').textContent = '१. पीक निवडा — ' + c.name;
          document.getElementById('varietySection').classList.remove('hidden');
          renderVarietyAndSchedule(c, farmerProfile.variety || c.varieties[0]);
        }
      }
      updateFarmerUI();
      renderHome();
      renderCropsTab();
      renderRecords();
      renderMemoryBox();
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
      document.getElementById('autoLocationLine').textContent = `📍 ${locStr || 'महाराष्ट्र'} • स्टेज: ${farmerProfile.stage || 'वाढत आहे'}`;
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
        u.rate = 0.98;
        u.pitch = 1.0;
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
      if (name === 'crops') renderCropsTab();
      if (name === 'weather') loadWeather();
      if (name === 'records') renderRecords();
    }

    function renderHome() {
      const stateCrops = getCropsForState(farmerProfile.state || 'महाराष्ट्र').slice(0, 6);
      const grid = document.getElementById('cropGrid');
      grid.innerHTML = stateCrops.map(c => `
        <button type="button" class="ks-crop-tile ${farmerProfile.cropId === c.id ? 'active' : ''}" onclick="selectCrop('${c.id}')">
          <img src="${c.image}" alt="${escapeAttr(c.name)}" />
          <div style="padding:6px 4px;font-size:13px;font-weight:600;">${escapeAttr(c.name)}</div>
        </button>
      `).join('');

      document.getElementById('quickScroll').innerHTML = QUICK_CHIPS.map(q =>
        `<button type="button" class="ks-chip" data-q="${escapeAttr(q)}" onclick="sendMsg(this.getAttribute('data-q'))">${escapeAttr(q)}</button>`
      ).join('');
      renderChat();
      renderMemoryBox();
    }

    function selectCrop(id) {
      const c = ALL_CROPS.find(x => x.id === id);
      if (!c) return;
      farmerProfile.cropId = c.id;
      farmerProfile.variety = c.varieties[0];
      saveCurrentProfile();
      document.getElementById('cropLabel').textContent = '१. पीक निवडा — ' + c.name;
      document.getElementById('varietySection').classList.remove('hidden');
      renderHome();
      renderVarietyAndSchedule(c, farmerProfile.variety);
    }

    function renderVarietyAndSchedule(cropObj, varietyVal) {
      const c = cropObj || ALL_CROPS.find(x => x.id === farmerProfile.cropId);
      if (!c) return;
      const vNow = varietyVal || farmerProfile.variety || c.varieties[0];
      document.getElementById('varietyChips').innerHTML = c.varieties.map(v =>
        `<button type="button" class="ks-chip ${vNow === v ? 'active' : ''}" data-v="${escapeAttr(v)}" onclick="selectVariety(this.getAttribute('data-v'))">${escapeAttr(v)}</button>`
      ).join('');
      document.getElementById('scheduleTitle').textContent = c.name + ' — दिवसानुसार कामांचे वेळापत्रक';
      document.getElementById('scheduleList').innerHTML = c.schedule.map(s => `
        <div style="padding:10px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <div style="font-weight:700;font-size:13px;">${escapeAttr(s.range)}</div>
            <div style="font-size:13px;margin-top:2px;">${escapeAttr(s.task)}</div>
          </div>
          <button type="button" class="ks-icon-btn" data-speak="${escapeAttr(s.range + '. ' + s.task)}" onclick="speakFromEl(this)">🔊</button>
        </div>
      `).join('');
    }

    function selectVariety(v) {
      farmerProfile.variety = v;
      saveCurrentProfile();
      renderVarietyAndSchedule();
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
      const activeCrop = ALL_CROPS.find(x => x.id === farmerProfile.cropId);
      const cropName = activeCrop ? activeCrop.name : '';
      const varietyName = farmerProfile.variety || '';
      const regionStr = [farmerProfile.village, farmerProfile.taluka, farmerProfile.district, farmerProfile.state].filter(Boolean).join(', ');
      const stateCropNames = getCropsForState(farmerProfile.state || 'महाराष्ट्र').map(c => c.name).join(', ');

      captureImportantMemory(txt, cropName, varietyName);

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
            crop: cropName,
            variety: varietyName,
            stage: farmerProfile.stage || '',
            region: regionStr,
            stateCrops: stateCropNames,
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

    function startVoice() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { speakMarathi('या ब्राउझरमध्ये थेट आवाज ओळखणे उपलब्ध नाही. कृपया प्रश्न लिहा.'); return; }
      const r = new SR();
      r.lang = 'mr-IN';
      r.onresult = e => {
        const spoken = e.results[0][0].transcript;
        const inp = document.getElementById('chatInput');
        inp.value = inp.value ? inp.value + ' ' + spoken : spoken;
      };
      r.start();
    }

    function renderCropsTab() {
      const stName = farmerProfile.state || 'महाराष्ट्र';
      const list = getCropsForState(stName);
      document.getElementById('cropsMenuHeading').textContent = `${stName} — सर्व पिके`;
      document.getElementById('cropsMenuSub').textContent = `${stName} राज्यातील सर्व पिकांमधून कधीही पीक निवडा किंवा फोटोवर क्लिक करून माहिती पाहा.`;
      document.getElementById('cropsFullList').innerHTML = list.map(c => `
        <button type="button" class="ks-crop-tile ${farmerProfile.cropId === c.id ? 'active' : ''}" onclick="openCropModal('${c.id}')">
          <img src="${c.image}" alt="${escapeAttr(c.name)}" />
          <div style="padding:7px 4px;font-size:13px;font-weight:700;">${escapeAttr(c.name)}</div>
        </button>
      `).join('');
    }

    function pickThisCropFromModal(id) {
      selectCrop(id);
      document.getElementById('cropModal').classList.add('hidden');
      switchTab('home');
    }

    function openCropModal(id) {
      const c = ALL_CROPS.find(x => x.id === id);
      if (!c) return;
      document.getElementById('cropModalContent').innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div style="font-weight:700;font-size:18px;">${escapeAttr(c.name)} — संपूर्ण माहिती</div>
          <button type="button" class="ks-icon-btn" onclick="document.getElementById('cropModal').classList.add('hidden')">✖</button>
        </div>
        <img src="${c.image}" style="width:100%;height:150px;object-fit:cover;border-radius:12px;margin-top:10px;" />
        <div style="margin-top:10px;">
          <button type="button" class="ks-primary-btn" onclick="pickThisCropFromModal('${c.id}')">✓ हे पीक निवडा व वेळापत्रक पहा</button>
        </div>
        <div style="font-size:13px;margin-top:10px;display:flex;flex-direction:column;gap:4px;">
          <div><strong>हंगाम:</strong> ${escapeAttr(c.season)}</div>
          <div><strong>माती:</strong> ${escapeAttr(c.soil)}</div>
          <div><strong>पाणी / सिंचन:</strong> ${escapeAttr(c.irrigation)}</div>
          <div><strong>मुदत:</strong> ${escapeAttr(c.duration)}</div>
          <div><strong>काढणी:</strong> ${escapeAttr(c.harvest)}</div>
          <div><strong>पॅकिंग:</strong> ${escapeAttr(c.packing)}</div>
          <div><strong>वाण:</strong> ${escapeAttr(c.varieties.join(', '))}</div>
        </div>
        <div style="font-weight:700;font-size:14px;margin-top:12px;">काळजी / सल्ला</div>
        <div style="display:flex;flex-direction:column;gap:6px;margin-top:6px;">
          ${c.carePoints.map(pt => `
            <div style="padding:8px;border-radius:10px;background:var(--surface-2);display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;">
              <span>• ${escapeAttr(pt)}</span>
              <button type="button" class="ks-icon-btn" data-speak="${escapeAttr(pt)}" onclick="speakFromEl(this)">🔊</button>
            </div>
          `).join('')}
        </div>
        <div style="display:flex;gap:8px;margin-top:12px;">
          <input id="modalAsk" class="ks-input" />
          <button type="button" class="ks-icon-btn" style="background:var(--accent);color:var(--accent-text);" data-crop="${escapeAttr(c.name)}" onclick="askFromModal(this.getAttribute('data-crop'))">➤</button>
        </div>
      `;
      document.getElementById('cropModal').classList.remove('hidden');
    }

    function askFromModal(cropName) {
      const val = document.getElementById('modalAsk').value.trim();
      if (!val) return;
      document.getElementById('cropModal').classList.add('hidden');
      switchTab('home');
      sendMsg(cropName + ': ' + val);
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
        persistentNotes = [`${rec.crop} (${rec.stage}): ${rec.notes}`, ...persistentNotes].slice(0, 8);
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
      renderMemoryBox();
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
    state_crops: str = "",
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
        if crop:
            ctx_bits.append(f"निवडलेले पीक: {crop}")
        if variety:
            ctx_bits.append(f"वाण: {variety}")
        if stage:
            ctx_bits.append(f"सध्याची स्टेज: {stage}")
        if state_crops:
            ctx_bits.append(f"राज्यातील प्रमुख पिके: {state_crops}")
        if saved_memory:
            ctx_bits.append(f"ईमेलमध्ये सेव्ह केलेली स्थिती/नोंदी: {saved_memory}")
        ctx_str = (" शेतकरी व पिकाची संदर्भ माहिती: " + "; ".join(ctx_bits) + ".") if ctx_bits else ""

        system_instruction = (
            "तू एक सर्वसमावेशक, हुशार आणि मदतीला तत्पर AI असिस्टंट व 'पीक डॉक्टर' आहात. "
            "अ‍ॅपमध्ये उपलब्ध सर्व पिके, शेतकऱ्याचे राज्य/भाग, सध्याची पिकाची स्टेज आणि ईमेलमध्ये सेव्ह "
            "केलेली बागेची/पिकाची माहिती तुला समजते. कोणताही प्रश्न किंवा कोणताही फोटो आल्यास स्पष्ट, "
            "अचूक आणि सोप्या मराठीत थेट उत्तर द्या. शेतकऱ्याच्या पिकाची स्टेज आणि सेव्ह केलेली माहिती "
            "लक्षात घेऊन सल्ला द्या; आवश्यक वाटल्यास शेवटी एक-दोन सोपे प्रश्न विचारा."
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
        state_crops = str(data.get("stateCrops") or "")
        saved_memory = str(data.get("savedMemory") or "")
        reply = call_gemini(
            question,
            image_data_url,
            history,
            crop,
            variety,
            stage,
            region,
            state_crops=state_crops,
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
