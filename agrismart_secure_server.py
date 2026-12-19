import os
import re
import json
import urllib.request
import urllib.error
from flask import Flask, Response, request, jsonify

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
PREFERRED_MODEL = os.environ.get("GEMINI_MODEL", "").strip()

HTML_PAGE = """<!DOCTYPE html>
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
    }
    .ks-shell.light {
      --bg: #f3faf6; --surface: #ffffff; --surface-2: #e6f4ec;
      --border: #b7dec8; --text: #0b2416; --muted: #3d634d;
      --accent: #16a34a; --accent-text: #ffffff;
      --bubble-user: #dcfce7; --bubble-bot: #eef7f1;
    }
    .ks-shell {
      min-height: 100vh; background: var(--bg); color: var(--text);
      display: flex; justify-content: center;
    }
    .ks-frame {
      width: 100%; max-width: 480px; min-height: 100vh;
      background: var(--bg); display: flex; flex-direction: column;
      border-left: 1px solid var(--border); border-right: 1px solid var(--border);
    }
    .ks-top {
      display: flex; align-items: center; justify-content: space-between;
      padding: 14px 16px; background: var(--surface);
      border-bottom: 1px solid var(--border); position: sticky; top: 0; z-index: 20;
    }
    .ks-icon-btn {
      width: 38px; height: 38px; border-radius: 10px;
      border: 1px solid var(--border); background: var(--surface-2);
      color: var(--text); display: inline-flex; align-items: center;
      justify-content: center; cursor: pointer; font-size: 16px; flex-shrink: 0;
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
      width: 100%; padding: 11px 14px; border-radius: 12px;
      border: none; background: var(--accent); color: var(--accent-text);
      font-weight: 700; font-size: 14px; cursor: pointer;
    }
    .hidden { display: none !important; }
    .modal-bg {
      position: fixed; inset: 0; background: rgba(0,0,0,0.75);
      z-index: 45; display: flex; justify-content: center; align-items: flex-end;
    }
    .modal-box {
      width: 100%; max-width: 480px; max-height: 85vh;
      overflow-y: auto; border-radius: 20px 20px 0 0;
    }
  </style>
</head>
<body>
  <div id="appShell" class="ks-shell dark">
    <div class="ks-frame">
      <header class="ks-top">
        <div>
          <div style="font-size:18px;font-weight:700;">किसान साथी — AI असिस्टंट</div>
          <div style="font-size:12px;color:var(--muted);">कोणताही प्रश्न किंवा फोटो विचारा</div>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="ks-icon-btn" onclick="clearChat()" title="संवाद साफ करा">🗑️</button>
          <button class="ks-icon-btn" id="themeBtn" onclick="toggleTheme()" title="थीम बदला">☀️</button>
        </div>
      </header>

      <main class="ks-main">
        <section id="tab-home">
          <div class="ks-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div style="font-weight:700;font-size:16px;">माझी शेती स्थिती</div>
              <button class="ks-icon-btn" onclick="speakMarathi('माझी शेती स्थिती. आधी पीक निवडा, मग वाण निवडा. त्यानुसार कामांचे वेळापत्रक बदलेल.')">🔊</button>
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
          </div>

          <div id="previewBox" class="ks-card hidden" style="display:flex;align-items:center;gap:10px;margin-top:14px;">
            <img id="previewImg" src="" alt="फोटो" style="width:58px;height:58px;border-radius:10px;object-fit:cover;" />
            <div style="flex:1;font-size:13px;">फोटो जोडला आहे. प्रश्न पाठवा.</div>
            <button class="ks-icon-btn" onclick="removeImage()">✖</button>
          </div>

          <div id="chatList" class="ks-chat-list" style="margin-top:14px;"></div>
        </section>

        <section id="tab-crops" class="hidden">
          <div class="ks-card">
            <div style="font-weight:700;font-size:16px;">पिके व बाजारभाव</div>
            <p style="font-size:13px;color:var(--muted);margin-top:4px;">कोणत्याही पिकावर क्लिक करून संपूर्ण माहिती व सल्ला पाहा.</p>
            <div id="cropsFullList" style="display:flex;flex-direction:column;gap:12px;margin-top:12px;"></div>
          </div>
          <div class="ks-card" style="margin-top:14px;">
            <div style="font-weight:700;font-size:15px;margin-bottom:8px;">बाजारभाव स्थिती</div>
            <div style="padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);font-size:13px;">
              <div id="marketMsg">या बाजारासाठी आत्ताचे दर उपलब्ध झाले नाहीत. नंतर पुन्हा प्रयत्न करा किंवा जवळचा अन्य बाजार निवडा.</div>
              <button class="ks-primary-btn" style="margin-top:10px;" onclick="retryMarket()">पुन्हा प्रयत्न करा</button>
            </div>
          </div>
        </section>

        <section id="tab-weather" class="hidden">
          <div class="ks-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div>
                <div style="font-weight:700;font-size:18px;">हवामान</div>
                <div id="weatherPlace" style="font-size:13px;color:var(--muted);">📍 आपले ठिकाण</div>
              </div>
              <button class="ks-icon-btn" onclick="loadWeather()">🔄</button>
            </div>
            <div id="weatherBody" style="margin-top:14px;">हवामान माहिती लोड होत आहे...</div>
          </div>
        </section>

        <section id="tab-records" class="hidden">
          <div class="ks-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <div style="font-weight:700;font-size:17px;">जमीन नोंदी</div>
              <button class="ks-chip active" onclick="toggleRecordForm()">+ नवी नोंद</button>
            </div>

            <form id="recordForm" class="hidden" onsubmit="saveRecord(event)" style="display:flex;flex-direction:column;gap:10px;margin-top:14px;">
              <div>
                <label style="font-size:13px;">शेताचे नाव *</label>
                <input id="fName" class="ks-input" placeholder="उदा. मोठे शेत" required style="margin-top:4px;" />
              </div>
              <div>
                <label style="font-size:13px;">क्षेत्र *</label>
                <div style="display:flex;gap:8px;margin-top:4px;">
                  <input id="fArea" class="ks-input" placeholder="उदा. ३.५" required />
                  <button type="button" class="ks-chip active" id="u-एकर" onclick="setUnit('एकर')">एकर</button>
                  <button type="button" class="ks-chip" id="u-हेक्टर" onclick="setUnit('हेक्टर')">हेक्टर</button>
                  <button type="button" class="ks-chip" id="u-गुंठा" onclick="setUnit('गुंठा')">गुंठा</button>
                </div>
              </div>
              <div>
                <label style="font-size:13px;">ठिकाण / गाव</label>
                <input id="fVillage" class="ks-input" placeholder="उदा. गाव, तालुका" style="margin-top:4px;" />
              </div>
              <div>
                <label style="font-size:13px;">पीक</label>
                <input id="fCrop" class="ks-input" value="कांदा" style="margin-top:4px;" />
              </div>
              <div>
                <label style="font-size:13px;">पिकाची स्थिती</label>
                <div id="stageChips" class="ks-chip-row"></div>
              </div>
              <div>
                <label style="font-size:13px;">टिपा</label>
                <textarea id="fNotes" class="ks-input" placeholder="उदा. फवारणी २० तारखेला करायची आहे" style="margin-top:4px;min-height:70px;"></textarea>
              </div>
              <button type="submit" class="ks-primary-btn">जतन करा</button>
              <div style="padding:10px;border-radius:10px;background:var(--surface-2);font-size:12px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <span>या नोंदींमध्ये कोणतीही खाजगी माहिती (आधार, बँक, पॅन इ.) लिहू नका.</span>
                <button type="button" class="ks-icon-btn" onclick="speakMarathi('या नोंदींमध्ये कोणतीही खाजगी माहिती लिहू नका.')">🔊</button>
              </div>
            </form>

            <div id="recordsList" style="display:flex;flex-direction:column;gap:10px;margin-top:14px;"></div>
          </div>
        </section>
      </main>

      <div id="composerDock" class="ks-dock">
        <div id="quickScroll" class="ks-quick-scroll"></div>
        <div class="ks-input-row">
          <input id="chatInput" class="ks-input" placeholder="कोणताही प्रश्न लिहा, बोला किंवा फोटो टाका..." onkeydown="if(event.key==='Enter') sendMsg()" />
          <button class="ks-icon-btn" onclick="startVoice()" title="बोला">🎤</button>
          <button class="ks-icon-btn" onclick="document.getElementById('camInput').click()" title="कॅमेरा">📷</button>
          <button class="ks-icon-btn" onclick="document.getElementById('galInput').click()" title="गॅलरी">🖼️</button>
          <input id="camInput" type="file" accept="image/*" capture="environment" class="hidden" onchange="handleFile(event)" />
          <input id="galInput" type="file" accept="image/*" class="hidden" onchange="handleFile(event)" />
          <button class="ks-icon-btn" style="background:var(--accent);color:var(--accent-text);" onclick="sendMsg()">➤</button>
        </div>
      </div>

      <nav class="ks-nav">
        <button class="ks-nav-item active" id="nav-home" onclick="switchTab('home')"><span>🏠</span><span>मुख्य</span></button>
        <button class="ks-nav-item" id="nav-crops" onclick="switchTab('crops')"><span>🌱</span><span>पिके</span></button>
        <button class="ks-nav-item" id="nav-weather" onclick="switchTab('weather')"><span>⛅</span><span>हवामान</span></button>
        <button class="ks-nav-item" id="nav-records" onclick="switchTab('records')"><span>📍</span><span>जमीन</span></button>
      </nav>
    </div>
  </div>

  <div id="cropModal" class="modal-bg hidden">
    <div id="cropModalContent" class="ks-card modal-box"></div>
  </div>

  <script>
    const CROPS = [
      {
        id: 'grapes', name: 'द्राक्ष',
        image: 'https://images.unsplash.com/photo-1537640538966-79f369143f8f?auto=format&fit=crop&w=400&q=80',
        season: 'डिसेंबर – एप्रिल', soil: 'चिकणमाती ते गाळणी माती',
        irrigation: 'ठिबक सिंचन — दर ५–६ दिवसांनी', duration: '४–५ महिने (काढणीपर्यंत)',
        harvest: 'फेब्रुवारी – एप्रिल', packing: '२ किलो / ४ किलो पेटी; थंड कोठारी ०–२°C साठवण',
        varieties: ['थॉमसन सीडलेस', 'शरद', 'सोनाका', 'प्लेन सीडलेस'],
        carePoints: [
          'वेलीची छाटणी डिसेंबरमध्ये करा.',
          'बोर्डो मिश्रणाने बुरशी नियंत्रण ठेवा.',
          'गुच्छांवर कापडी कव्हर वापरून फळांचे संरक्षण करा.'
        ],
        schedule: [
          { range: 'दिवस १–१५', task: 'वेलीची छाटणी व फांद्या घडवणे; बोर्डो मिश्रणाची फवारणी.' },
          { range: 'दिवस १६–३०', task: 'दबाव बाष्पी व सुरी तोडणी; पहिले हलके पाणी.' },
          { range: 'दिवस ३१–४५', task: 'पानदुरुस्ती (सूक्ष्म छाटणी) व गुच्छ निवड.' },
          { range: 'दिवस ४६–६०', task: 'फुलोरा — मण्यांची अर्क वाढवणी; हलके पाणी.' },
          { range: 'दिवस ६१–९०', task: 'फळ घडल्यावर गुच्छ वाढीसाठी पोटॅश व ठिबक पाणी.' },
          { range: 'दिवस ९१–१२०', task: 'गुच्छांवर कापडी कव्हर घालणे; बुरशी नियंत्रण.' },
          { range: 'दिवस १२१–१५०', task: 'तोडणीपूर्वी तयारी, ग्रेडिंग व पॅकिंग; बाजारभाव पहा.' }
        ]
      },
      {
        id: 'tomato', name: 'टोमॅटो',
        image: 'https://images.unsplash.com/photo-1592924357228-91a4daadcfea?auto=format&fit=crop&w=400&q=80',
        season: 'खरीप / रब्बी / उन्हाळी', soil: 'चांगला निचरा होणारी मध्यम काळी जमीन',
        irrigation: 'ठिबक सिंचन — जमिनीच्या मगदुराप्रमाणे', duration: '७०–९० दिवस',
        harvest: 'लागवडीनंतर १०–१२ आठवड्यांपासून', packing: 'क्रेट किंवा जाळीच्या पिशव्यांत सावलीत साठवण',
        varieties: ['अभिषेक', 'भाग्यश्री', 'संकरित वाण'],
        carePoints: [
          'पाने पिवळसर पडत असल्यास नत्र/सूक्ष्म अन्नद्रव्ये तपासा.',
          'पानांवर ठिपके दिसल्यास बुरशीनाशकाचा कृषी सल्ला घ्या.',
          'ओलावा एकसारखा ठेवा जेणेकरून फळे फुटणार नाहीत.'
        ],
        schedule: [
          { range: 'दिवस १–१५', task: 'रोप लागवड व हलके पाणी; नांग्या भरणे.' },
          { range: 'दिवस १६–३५', task: 'तण नियंत्रण, मातीची भर व पहिला खत डोस.' },
          { range: 'दिवस ३६–६०', task: 'फुलोरा व फळधारणा; कीड/रोग तपासणी.' },
          { range: 'दिवस ६१–९०', task: 'पिकलेल्या फळांची नियमित तोडणी व प्रतवारी.' }
        ]
      },
      {
        id: 'onion', name: 'कांदा',
        image: 'https://images.unsplash.com/photo-1508747703725-719777637510?auto=format&fit=crop&w=400&q=80',
        season: 'रब्बी / खरीप / लेट खरीप', soil: 'भुसभुशीत, मध्यम ते भारी निचऱ्याची जमीन',
        irrigation: 'दर ७–१० दिवसांनी आवश्यकतेनुसार पाणी', duration: '९५–१२० दिवस',
        harvest: 'मान पडल्यावर व पाला सुकल्यावर काढणी', packing: 'गोणपाट / जाळी पोती; हवेशीर जागी साठवण',
        varieties: ['एन-५३', 'पुना फुरसुंगी', 'ॲग्रोफाउंड लाईट रेड'],
        carePoints: [
          'काढणीपूर्वी १०–१२ दिवस पाणी बंद करा.',
          'साठवणीपूर्वी कांदा चांगला सुकवून घ्या.',
          'फुलकिडी आणि करपा रोगासाठी वेळेवर तपासणी करा.'
        ],
        schedule: [
          { range: 'दिवस १–२०', task: 'रोप पुनर्लागवड व हलके सिंचन.' },
          { range: 'दिवस २१–५०', task: 'खुरपणी, नत्र खताचा दुसरा हप्ता व कीड नियंत्रण.' },
          { range: 'दिवस ५१–८५', task: 'कांदा पोसण्याची अवस्था; नियमित पाणी.' },
          { range: 'दिवस ८६–१२०', task: 'काढणी, वाळवणे व प्रतवारी करून विक्री/साठवण.' }
        ]
      }
    ];

    const QUICK_CHIPS = ['पाने पिवळसर पडत आहेत', 'पानांवर ठिपके दिसत आहेत', 'आज फवारणी करावी का?', 'खत व्यवस्थापन सांगा'];
    const STAGES = ['पेरणी झाली', 'वाढत आहे', 'फुले आली', 'फळे धरली', 'तोडणीस तयार', 'काढणी झाली'];

    let darkMode = true;
    let selectedCrop = null;
    let selectedVariety = '';
    let attachedImage = null;
    let selectedUnit = 'एकर';
    let selectedStage = 'पेरणी झाली';
    let messages = [{ sender: 'bot', text: 'नमस्कार! मी तुमचा AI असिस्टंट आहे. कोणताही प्रश्न लिहा/बोला किंवा कोणताही फोटो टाकून माहिती विचारा.' }];

    function pickSmoothVoice() {
      if (!('speechSynthesis' in window)) return null;
      const voices = window.speechSynthesis.getVoices() || [];
      if (!voices.length) return null;
      const mrVoices = voices.filter(v => (v.lang || '').toLowerCase().startsWith('mr'));
      const hiOrInVoices = voices.filter(v => {
        const l = (v.lang || '').toLowerCase();
        return l.startsWith('hi') || l.includes('-in');
      });
      const pool = mrVoices.length ? mrVoices : (hiOrInVoices.length ? hiOrInVoices : voices);
      const preferred = pool.find(v => /google|natural|neural|female|india|lekha|swara/i.test(v.name));
      return preferred || pool[0];
    }

    function speakMarathi(text) {
      if (!('speechSynthesis' in window)) return;
      const cleanText = String(text || '').replace(/\s+/g, ' ').trim();
      if (!cleanText) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(cleanText);
      const chosen = pickSmoothVoice();
      if (chosen) {
        u.voice = chosen;
        u.lang = chosen.lang || 'mr-IN';
      } else {
        u.lang = 'mr-IN';
      }
      u.rate = 0.92;
      u.pitch = 1.04;
      window.speechSynthesis.speak(u);
    }

    if ('speechSynthesis' in window && typeof window.speechSynthesis.onvoiceschanged !== 'undefined') {
      window.speechSynthesis.onvoiceschanged = () => { pickSmoothVoice(); };
    }

    function toggleTheme() {
      darkMode = !darkMode;
      const shell = document.getElementById('appShell');
      shell.className = 'ks-shell ' + (darkMode ? 'dark' : 'light');
      document.getElementById('themeBtn').textContent = darkMode ? '☀️' : '🌙';
    }

    function switchTab(name) {
      ['home', 'crops', 'weather', 'records'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('hidden', t !== name);
        document.getElementById('nav-' + t).classList.toggle('active', t === name);
      });
      document.getElementById('composerDock').classList.toggle('hidden', name !== 'home');
      if (name === 'weather') loadWeather();
      if (name === 'records') renderRecords();
    }

    function renderHome() {
      const grid = document.getElementById('cropGrid');
      grid.innerHTML = CROPS.map(c => `
        <button class="ks-crop-tile ${selectedCrop && selectedCrop.id === c.id ? 'active' : ''}" onclick="selectCrop('${c.id}')">
          <img src="${c.image}" alt="${c.name}" />
          <div style="padding:6px 4px;font-size:13px;font-weight:600;">${c.name}</div>
        </button>
      `).join('');

      document.getElementById('quickScroll').innerHTML = QUICK_CHIPS.map(q =>
        `<button class="ks-chip" onclick="sendMsg('${q}')">${q}</button>`
      ).join('');
      renderChat();
    }

    function selectCrop(id) {
      selectedCrop = CROPS.find(c => c.id === id);
      selectedVariety = selectedCrop.varieties[0];
      document.getElementById('cropLabel').textContent = '१. पीक निवडा — ' + selectedCrop.name;
      document.getElementById('varietySection').classList.remove('hidden');
      renderHome();
      renderVarietyAndSchedule();
    }

    function renderVarietyAndSchedule() {
      if (!selectedCrop) return;
      document.getElementById('varietyChips').innerHTML = selectedCrop.varieties.map(v =>
        `<button class="ks-chip ${selectedVariety === v ? 'active' : ''}" onclick="selectVariety('${v}')">${v}</button>`
      ).join('');
      document.getElementById('scheduleTitle').textContent = selectedCrop.name + ' — दिवसानुसार कामांचे वेळापत्रक';
      document.getElementById('scheduleList').innerHTML = selectedCrop.schedule.map(s => `
        <div style="padding:10px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <div style="font-weight:700;font-size:13px;">${s.range}</div>
            <div style="font-size:13px;margin-top:2px;">${s.task}</div>
          </div>
          <button class="ks-icon-btn" onclick="speakMarathi('${s.range}. ${s.task}')">🔊</button>
        </div>
      `).join('');
    }

    function selectVariety(v) {
      selectedVariety = v;
      renderVarietyAndSchedule();
    }

    async function shrinkDataUrl(dataUrl) {
      return new Promise((resolve) => {
        const img = new Image();
        img.onload = () => {
          const maxW = 1024;
          const scale = img.width > maxW ? maxW / img.width : 1;
          const w = Math.max(1, Math.round(img.width * scale));
          const h = Math.max(1, Math.round(img.height * scale));
          const canvas = document.createElement('canvas');
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext('2d');
          if (!ctx) return resolve(dataUrl);
          ctx.drawImage(img, 0, 0, w, h);
          resolve(canvas.toDataURL('image/jpeg', 0.82));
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

      const historyPayload = messages.slice(-8).map(m => ({
        role: m.sender === 'user' ? 'user' : 'model',
        text: m.text
      }));

      messages.push({ sender: 'user', text: finalTxt, image: rawImg });
      const typingIdx = messages.push({ sender: 'bot', text: 'तपासत आहे...' }) - 1;
      if (!custom) inp.value = '';
      removeImage();
      renderChat();

      try {
        const res = await fetch('/api/ask', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            question: finalTxt,
            image: imgToSend,
            history: historyPayload,
            crop: selectedCrop ? selectedCrop.name : '',
            variety: selectedVariety || ''
          })
        });
        const data = await res.json();
        messages[typingIdx] = { sender: 'bot', text: data.reply || 'उत्तर मिळाले नाही.' };
      } catch (e) {
        messages[typingIdx] = { sender: 'bot', text: 'सर्व्हरशी संपर्क होऊ शकला नाही. कृपया पुन्हा प्रयत्न करा.' };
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
          <div>${m.text}</div>
          ${m.sender === 'bot' ? `<div style="margin-top:6px;text-align:right;"><button class="ks-icon-btn" style="width:30px;height:30px;" onclick="speakMarathi(messages[${i}].text)">🔊</button></div>` : ''}
        </div>
      `).join('');
    }

    function handleFile(e) {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        attachedImage = reader.result;
        document.getElementById('previewImg').src = attachedImage;
        document.getElementById('previewBox').classList.remove('hidden');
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
      document.getElementById('cropsFullList').innerHTML = CROPS.map(c => `
        <div onclick="openCropModal('${c.id}')" style="border:1px solid var(--border);border-radius:14px;padding:12px;background:var(--surface-2);cursor:pointer;display:flex;gap:12px;align-items:center;">
          <img src="${c.image}" style="width:72px;height:72px;border-radius:10px;object-fit:cover;" />
          <div style="flex:1;">
            <div style="font-weight:700;font-size:16px;">${c.name}</div>
            <div style="font-size:12px;color:var(--muted);">हंगाम: ${c.season} • ${c.irrigation}</div>
            <div class="ks-chip-row">${c.varieties.map(v => `<span class="ks-chip">${v}</span>`).join('')}</div>
          </div>
        </div>
      `).join('');
    }

    function openCropModal(id) {
      const c = CROPS.find(x => x.id === id);
      if (!c) return;
      document.getElementById('cropModalContent').innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <div style="font-weight:700;font-size:18px;">${c.name} — माहिती</div>
          <button class="ks-icon-btn" onclick="document.getElementById('cropModal').classList.add('hidden')">✖</button>
        </div>
        <img src="${c.image}" style="width:100%;height:150px;object-fit:cover;border-radius:12px;margin-top:10px;" />
        <div style="font-size:13px;margin-top:10px;display:flex;flex-direction:column;gap:4px;">
          <div><strong>हंगाम:</strong> ${c.season}</div>
          <div><strong>माती:</strong> ${c.soil}</div>
          <div><strong>पाणी / सिंचन:</strong> ${c.irrigation}</div>
          <div><strong>मुदत:</strong> ${c.duration}</div>
          <div><strong>काढणी:</strong> ${c.harvest}</div>
          <div><strong>पॅकिंग:</strong> ${c.packing}</div>
        </div>
        <div style="font-weight:700;font-size:14px;margin-top:12px;">काळजी / सल्ला</div>
        <div style="display:flex;flex-direction:column;gap:6px;margin-top:6px;">
          ${c.carePoints.map(pt => `
            <div style="padding:8px;border-radius:10px;background:var(--surface-2);display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;">
              <span>• ${pt}</span>
              <button class="ks-icon-btn" onclick="speakMarathi('${pt}')">🔊</button>
            </div>
          `).join('')}
        </div>
        <div style="display:flex;gap:8px;margin-top:12px;">
          <input id="modalAsk" class="ks-input" placeholder="${c.name} बद्दल विचारा..." />
          <button class="ks-icon-btn" style="background:var(--accent);color:var(--accent-text);" onclick="askFromModal('${c.name}')">➤</button>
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

          body.innerHTML = `
            <div style="padding:14px;border-radius:14px;background:var(--surface-2);display:flex;justify-content:space-between;align-items:center;">
              <div style="font-size:34px;font-weight:700;">${temp}°C</div>
              <button class="ks-icon-btn" onclick="speakMarathi('सध्याचे तापमान ${temp} अंश सेल्सिअस, आर्द्रता ${hum} टक्के आणि पावसाची शक्यता ${rain} टक्के आहे.')">🔊</button>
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

      if (navigator.geolocation) {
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
        `<button type="button" class="ks-chip ${selectedStage === st ? 'active' : ''}" onclick="selectedStage='${st}';renderStageChips();">${st}</button>`
      ).join('');
    }

    function saveRecord(e) {
      e.preventDefault();
      const rec = {
        farmName: document.getElementById('fName').value.trim(),
        area: document.getElementById('fArea').value.trim(),
        unit: selectedUnit,
        village: document.getElementById('fVillage').value.trim() || 'नमूद नाही',
        crop: document.getElementById('fCrop').value.trim() || 'पीक',
        stage: selectedStage,
        notes: document.getElementById('fNotes').value.trim()
      };
      const list = JSON.parse(localStorage.getItem('kisan_records_py') || '[]');
      list.unshift(rec);
      localStorage.setItem('kisan_records_py', JSON.stringify(list));
      e.target.reset();
      document.getElementById('recordForm').classList.add('hidden');
      renderRecords();
    }

    function renderRecords() {
      const list = JSON.parse(localStorage.getItem('kisan_records_py') || '[]');
      const box = document.getElementById('recordsList');
      if (!list.length) {
        box.innerHTML = '<div style="font-size:13px;color:var(--muted);">अजून कोणतीही नोंद नाही. "+ नवी नोंद" दाबून नोंद करा.</div>';
        return;
      }
      box.innerHTML = list.map(r => `
        <div style="padding:12px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border);">
          <div style="font-weight:700;">${r.farmName} — ${r.area} ${r.unit}</div>
          <div style="font-size:13px;color:var(--muted);">${r.village} • पीक: ${r.crop} (${r.stage})</div>
          ${r.notes ? `<div style="font-size:13px;margin-top:4px;">${r.notes}</div>` : ''}
        </div>
      `).join('');
    }

    renderHome();
    renderCropsTab();
    renderRecords();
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
        with urllib.request.urlopen(req, timeout=15) as resp:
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

def call_gemini(question: str, image_data_url: str, history: list, crop: str, variety: str) -> str:
    if not GEMINI_API_KEY:
        return (
            "GEMINI_API_KEY मिळाली नाही. Render च्या Environment मध्ये GEMINI_API_KEY जोडा "
            "आणि सर्व्हर रीस्टार्ट करा."
        )

    context_bits = []
    if crop:
        context_bits.append(f"सध्या निवडलेले पीक: {crop}")
    if variety:
        context_bits.append(f"वाण: {variety}")
    ctx_str = (" (" + ", ".join(context_bits) + ")") if context_bits else ""

    system_instruction = (
        "तू एक सर्वसमावेशक, हुशार आणि मदतीला तत्पर AI असिस्टंट आहात. वापरकर्त्याने जगातील कोणत्याही "
        "विषयावर कोणताही प्रश्न विचारला किंवा कोणताही फोटो पाठवला (मग तो शेती, पीक, फळ/मणी/साईज, "
        "रोग, विज्ञान, तंत्रज्ञान, दैनंदिन जीवन किंवा कोणतीही वस्तू/चित्र असो), तर फोटो व प्रश्न काळजीपूर्वक "
        "पाहून स्पष्ट, अचूक आणि सोप्या मराठीत थेट उत्तर द्या. फोटोमध्ये काय दिसते, त्याची साईज/स्थिती "
        "काय वाटते आणि त्याबद्दल उपयुक्त माहिती काय आहे हे नीट समजावून सांगा." + ctx_str
    )

    contents = []
    if isinstance(history, list):
        for item in history[-6:]:
            if not isinstance(item, dict):
                continue
            role = "model" if item.get("role") == "model" else "user"
            msg_text = str(item.get("text") or "").strip()
            if msg_text and msg_text != "तपासत आहे...":
                contents.append({"role": role, "parts": [{"text": msg_text}]})

    user_parts = [{"text": question or "हा फोटो पाहून काय दिसते ते आणि सविस्तर माहिती सांगा."}]
    mime_type, b64_data = parse_data_url(image_data_url)
    if mime_type and b64_data:
        user_parts.append({
            "inline_data": {
                "mime_type": mime_type,
                "data": b64_data,
            }
        })

    contents.append({"role": "user", "parts": user_parts})

    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": system_instruction}]},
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
            with urllib.request.urlopen(req, timeout=30) as resp:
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
            last_error = f"HTTP {err.code} ({model_name}): {err_msg[:180]}"
            if err.code in (400, 401, 403, 429):
                return f"Gemini API अडचण — {last_error}"
            continue
        except Exception as exc:
            last_error = f"नेटवर्क/सर्व्हर त्रुटी ({model_name}): {str(exc)[:140]}"
            continue

    return f"Gemini प्रतिसाद मिळाला नाही — {last_error}"

@app.route("/api/ask", methods=["POST"])
def api_ask():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "").strip()
    image_data_url = str(data.get("image") or "")
    history = data.get("history") if isinstance(data.get("history"), list) else []
    crop = str(data.get("crop") or "")
    variety = str(data.get("variety") or "")
    reply = call_gemini(question, image_data_url, history, crop, variety)
    return jsonify({"reply": reply})

@app.route("/")
def index():
    return Response(HTML_PAGE, mimetype="text/html")

@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
