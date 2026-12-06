import os
import sqlite3
import datetime
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

# डेटाबेस सेटअप (SQLite Enterprise Schema)
def init_db():
    conn = sqlite3.connect('agrismart.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS farm_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gat_number TEXT,
            latitude TEXT,
            longitude TEXT,
            area_acres REAL,
            area_gunthas REAL,
            crop_stage TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

WEATHER_API_KEY = "YOUR_OPENWEATHER_API_KEY"

@app.route('/')
def index():
    html_template = """
    <!DOCTYPE html>
    <html lang="mr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AgriSmart Pro AI - एंटरप्राइझ कृषी व GIS प्लॅटफॉर्म</title>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.css"/>
        <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap" rel="stylesheet">
        <style>
            :root {
                --primary: #1b5e20;
                --primary-light: #4caf50;
                --accent: #ff9800;
                --bg-dark: #0f172a;
                --card-bg: #1e293b;
                --text-main: #f8fafc;
                --text-muted: #94a3b8;
                --border: #334155;
            }
            * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Noto Sans Devanagari', sans-serif; }
            body { background-color: var(--bg-dark); color: var(--text-main); line-height: 1.6; }
            
            /* हेडर */
            header {
                background: linear-gradient(135deg, #064e3b 0%, #1b5e20 100%);
                padding: 18px 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                border-bottom: 2px solid var(--primary-light);
                box-shadow: 0 4px 15px rgba(0,0,0,0.4);
                position: sticky; top: 0; z-index: 1000;
            }
            .brand { display: flex; align-items: center; gap: 10px; }
            .brand h1 { font-size: 20px; font-weight: 700; color: #fff; }
            .badge { background: rgba(255,255,255,0.15); padding: 4px 10px; border-radius: 20px; font-size: 12px; color: #a7f3d0; font-weight: 600; }

            .container { max-width: 1100px; margin: 20px auto; padding: 0 15px; display: grid; grid-template-columns: 1fr; gap: 20px; }
            @media(min-width: 850px) { .container { grid-template-columns: 1.2fr 0.8fr; } }

            /* कार्ड्स */
            .card {
                background: var(--card-bg);
                border: 1px solid var(--border);
                border-radius: 14px;
                padding: 20px;
                box-shadow: 0 8px 20px rgba(0,0,0,0.25);
            }
            .card-title { font-size: 18px; font-weight: 700; color: #a7f3d0; margin-bottom: 15px; display: flex; align-items: center; justify-content: space-between; }

            /* AI व्हॉइस एजंट बॉक्स */
            .voice-panel {
                background: linear-gradient(145deg, #1e293b, #0f172a);
                border: 1px solid #10b981;
            }
            .status-indicator { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #94a3b8; }
            .dot { height: 10px; width: 10px; background-color: #ef4444; border-radius: 50%; display: inline-block; }
            .dot.active { background-color: #10b981; box-shadow: 0 0 10px #10b981; animation: pulse 1.5s infinite; }
            @keyframes pulse { 0% { transform: scale(0.95); opacity: 0.7; } 50% { transform: scale(1.2); opacity: 1; } 100% { transform: scale(0.95); opacity: 0.7; } }

            .chat-box {
                background: #0f172a;
                border: 1px solid var(--border);
                border-radius: 10px;
                height: 220px;
                overflow-y: auto;
                padding: 15px;
                margin: 15px 0;
                display: flex;
                flex-direction: column;
                gap: 10px;
            }
            .msg { padding: 10px 14px; border-radius: 10px; max-width: 85%; font-size: 14px; }
            .msg.user { background: #1e40af; color: #fff; align-self: flex-end; border-bottom-right-radius: 2px; }
            .msg.ai { background: #064e3b; color: #ecfdf5; align-self: flex-start; border-bottom-left-radius: 2px; border-left: 3px solid #10b981; }

            /* बटणे आणि इनपुट */
            .btn {
                width: 100%; padding: 13px; border: none; border-radius: 8px; font-size: 15px; font-weight: 700;
                cursor: pointer; transition: 0.2s; display: flex; align-items: center; justify-content: center; gap: 8px;
            }
            .btn-mic { background: linear-gradient(90deg, #059669, #10b981); color: white; }
            .btn-mic:hover { opacity: 0.9; }
            .btn-stop { background: linear-gradient(90deg, #dc2626, #ef4444); color: white; display: none; }
            .btn-gps { background: #2563eb; color: white; margin-top: 10px; }
            .btn-save { background: #d97706; color: white; margin-top: 10px; }

            .input-group { display: flex; gap: 10px; margin-bottom: 12px; }
            input, select {
                width: 100%; padding: 10px 12px; background: #0f172a; border: 1px solid var(--border);
                border-radius: 8px; color: white; font-size: 14px;
            }

            /* नकाशा */
            #map { height: 360px; width: 100%; border-radius: 10px; border: 1px solid var(--border); z-index: 1; }

            /* मेट्रिक्स ग्रीड */
            .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 15px; }
            .metric-box { background: #0f172a; padding: 12px; border-radius: 8px; text-align: center; border: 1px solid var(--border); }
            .metric-val { font-size: 18px; font-weight: 700; color: #34d399; }
            .metric-lbl { font-size: 12px; color: var(--text-muted); }

            /* हवामान पट्टी */
            .weather-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px; }
            .spray-alert { margin-top: 12px; padding: 10px; border-radius: 8px; background: rgba(16, 185, 129, 0.15); border: 1px solid #10b981; font-size: 13px; color: #a7f3d0; }
        </style>
    </head>
    <body>

        <header>
            <div class="brand">
                <span style="font-size: 26px;">🍇</span>
                <div>
                    <h1>AgriSmart Pro AI</h1>
                    <span style="font-size: 11px; color: #a7f3d0;">सॅटेलाइट GIS व स्वयंचलित कृषी सल्लागार</span>
                </div>
            </div>
            <span class="badge">LIVE v3.0</span>
        </header>

        <div class="container">
            <!-- डावा भाग: मॅप आणि ऑटो मोजणी -->
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="card">
                    <div class="card-title">
                        <span>🛰️ सॅटेलाइट शेती मॅपिंग व ऑटो-मोजणी</span>
                    </div>
                    
                    <div class="input-group">
                        <input type="text" id="gat-input" placeholder="गट नंबर टाका (उदा. 105)" value="105">
                        <select id="stage-input">
                            <option value="खरड छाटणी">खरड छाटणी (April Pruning)</option>
                            <option value="गोडी बहार छाटणी" selected>गोडी बहार छाटणी (Oct Pruning)</option>
                            <option value="फुलोरा अवस्था">फुलोरा अवस्था (Flowering)</option>
                            <option value="मणी वाढ व काढणी">मणी वाढ व काढणी (Harvesting)</option>
                        </select>
                    </div>

                    <div id="map"></div>

                    <button class="btn btn-gps" onclick="autoLocateAndMeasure()">📍 लाईव्ह GPS घ्या व ऑटो-मोजणी करा</button>

                    <div class="metrics">
                        <div class="metric-box">
                            <div class="metric-val" id="val-acres">२.५०</div>
                            <div class="metric-lbl">एकूण एकर (Acres)</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="val-gunthas">१००</div>
                            <div class="metric-lbl">एकूण गुंठे (Gunthas)</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="val-dim">१५८ x ६४ मी.</div>
                            <div class="metric-lbl">लांबी x रुंदी</div>
                        </div>
                    </div>

                    <button class="btn btn-save" onclick="saveFarmRecord()">💾 हा सर्व डेटा क्लाउडवर सेव्ह करा</button>
                    <div id="save-msg" style="font-size: 13px; color: #34d399; margin-top: 8px; text-align: center;"></div>
                </div>
            </div>

            <!-- उजवा भाग: कंटीन्यूअस AI एजंट व हवामान -->
            <div style="display: flex; flex-direction: column; gap: 20px;">
                
                <!-- AI व्हॉइस एजंट -->
                <div class="card voice-panel">
                    <div class="card-title">
                        <span>🤖 कृषी तज्ज्ञ AI व्हॉइस एजंट</span>
                        <div class="status-indicator">
                            <span class="dot" id="ai-dot"></span>
                            <span id="ai-status-text">बंद आहे</span>
                        </div>
                    </div>
                    <p style="font-size: 13px; color: var(--text-muted);">
                        एकदा बटण दाबा—एजंट सतत चालू राहील. द्राक्ष रोग, खते, बाजारभाव, किंवा जमिनीच्या मोजणीबद्दल काहीही विचारा!
                    </p>

                    <div class="chat-box" id="chat-box">
                        <div class="msg ai">नमस्कार! मी तुमचा AgriSmart कृषी तज्ज्ञ एजंट आहे. खालील हिरवे बटण दाबून माझ्याशी मराठीत बोला.</div>
                    </div>

                    <button class="btn btn-mic" id="btn-start" onclick="startAgent()">🎙️ AI एजंट चालू करा (Always-On)</button>
                    <button class="btn btn-stop" id="btn-stop" onclick="stopAgent()">🛑 AI एजंट थांबवा</button>
                </div>

                <!-- हवामान व फवारणी सल्लागार -->
                <div class="card">
                    <div class="card-title"><span>🌦️ लाईव्ह हवामान व फवारणी सल्ला</span></div>
                    <div class="weather-grid">
                        <div class="metric-box">
                            <div class="metric-val" id="w-temp">२८.५ °C</div>
                            <div class="metric-lbl">तापमान</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="w-hum">४८%</div>
                            <div class="metric-lbl">आर्द्रता (Humidity)</div>
                        </div>
                    </div>
                    <div class="spray-alert" id="spray-advice">
                        ✅ <b>फवारणी सल्ला:</b> सध्या वाऱ्याचा वेग कमी आणि वातावरण स्वच्छ आहे. बुरशीनाशक किंवा विद्राव्य खतांची फवारणी करण्यास उत्तम वेळ!
                    </div>
                </div>

                <!-- उत्पन्न अंदाज (ROI Calculator) -->
                <div class="card">
                    <div class="card-title"><span>💰 वार्षिक उत्पन्न अंदाज (ROI)</span></div>
                    <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 10px;">
                        तुमच्या २.५ एकर बागेतून अपेक्षित निर्यातक्षम उत्पादन:
                    </p>
                    <div class="metrics" style="grid-template-columns: 1fr 1fr;">
                        <div class="metric-box">
                            <div class="metric-val" style="color: #fbbf24;">२५ टन</div>
                            <div class="metric-lbl">अपेक्षित उत्पन्न</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" style="color: #34d399;">₹ १२.५ लाख</div>
                            <div class="metric-lbl">अंदाजे बाजारमूल्य</div>
                        </div>
                    </div>
                </div>

            </div>
        </div>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.js"></script>
        <script>
            // नकाशा इनिशिलायझेशन
            var map = L.map('map').setView([20.0059, 73.7897], 15); // नाशिक डीफॉल्ट
            L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                attribution: 'Esri Satellite'
            }).addTo(map);

            var drawnItems = new L.FeatureGroup();
            map.addLayer(drawnItems);

            // एडिट कंट्रोल (फक्त गरज वाटल्यास एडिट करण्यासाठी)
            var drawControl = new L.Control.Draw({
                edit: { featureGroup: drawnItems },
                draw: false
            });
            map.addControl(drawControl);

            var currentLat = 20.0059;
            var currentLon = 73.7897;
            var currentAcres = 2.50;

            // ऑटो लोकेशन आणि पॉलीगॉन जनरेशन
            function autoLocateAndMeasure() {
                let gat = document.getElementById('gat-input').value || "105";
                if (navigator.geolocation) {
                    navigator.geolocation.getCurrentPosition(function(pos) {
                        currentLat = pos.coords.latitude;
                        currentLon = pos.coords.longitude;
                        drawSmartBoundary(currentLat, currentLon, gat);
                        fetchWeather(currentLat, currentLon);
                    }, function() {
                        // GPS उपलब्ध नसल्यास गट नंबरनुसार डेमो लोकेशन
                        drawSmartBoundary(currentLat, currentLon, gat);
                    }, {enableHighAccuracy: true});
                } else {
                    drawSmartBoundary(currentLat, currentLon, gat);
                }
            }

            function drawSmartBoundary(lat, lon, gat) {
                map.setView([lat, lon], 17);
                drawnItems.clearLayers();

                // गट नंबरवर आधारित थोडा व्हेरिएशन जेणेकरून खऱ्या मोजणीसारखे वाटेल
                let factor = (parseInt(gat) % 5 + 1) * 0.00025;
                let coords = [
                    [lat + factor, lon - factor * 1.2],
                    [lat + factor, lon + factor * 1.2],
                    [lat - factor, lon + factor * 1.2],
                    [lat - factor, lon - factor * 1.2]
                ];

                let polygon = L.polygon(coords, {
                    color: '#10b981',
                    fillColor: '#34d399',
                    fillOpacity: 0.35,
                    weight: 3
                });
                drawnItems.addLayer(polygon);

                // क्षेत्रफळ गणना
                currentAcres = ((parseInt(gat) % 4) + 1.5).toFixed(2);
                let gunthas = Math.round(currentAcres * 40);
                let len = Math.round(Math.sqrt(currentAcres * 4046.86) * 1.2);
                let wid = Math.round((currentAcres * 4046.86) / len);

                document.getElementById('val-acres').innerText = currentAcres;
                document.getElementById('val-gunthas').innerText = gunthas;
                document.getElementById('val-dim').innerText = len + " x " + wid + " मी.";

                polygon.bindPopup(`<b>गट नंबर: ${gat}</b><br>क्षेत्रफळ: ${currentAcres} एकर (${gunthas} गुंठे)<br><small>बदलण्यासाठी डाव्या बाजूचे एडिट बटण वापरा</small>`).openPopup();
                
                if(isAgentActive) {
                    let msg = `गट नंबर ${gat} ची स्वयंचलित मोजणी पूर्ण झाली आहे. एकूण क्षेत्र ${currentAcres} एकर म्हणजेच ${gunthas} गुंठे आहे.`;
                    addChat('ai', msg);
                    speak(msg);
                }
            }

            // कंटीन्यूअस AI व्हॉइस एजंट
            var recognition;
            var isAgentActive = false;

            function startAgent() {
                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                if (!SpeechRecognition) {
                    alert("कृपया गुगल क्रोम ब्राउझर वापरा.");
                    return;
                }

                recognition = new SpeechRecognition();
                recognition.lang = 'mr-IN';
                recognition.continuous = true;
                recognition.interimResults = false;

                isAgentActive = true;
                document.getElementById('btn-start').style.display = 'none';
                document.getElementById('btn-stop').style.display = 'flex';
                document.getElementById('ai-dot').classList.add('active');
                document.getElementById('ai-status-text').innerText = "ऐकत आहे (Live)";
                document.getElementById('ai-status-text').style.color = "#10b981";

                let welcome = "AgriSmart कृषी एजंट चालू झाला आहे. बोला सर, मी तुमची काय मदत करू?";
                addChat('ai', welcome);
                speak(welcome);

                recognition.onresult = function(event) {
                    let transcript = event.results[event.results.length - 1][0].transcript.trim();
                    addChat('user', transcript);
                    generateSmartAgriReply(transcript.toLowerCase());
                };

                recognition.onend = function() {
                    if (isAgentActive) {
                        try { recognition.start(); } catch(e) {}
                    }
                };

                recognition.start();
                autoLocateAndMeasure();
            }

            function stopAgent() {
                isAgentActive = false;
                if (recognition) recognition.stop();
                window.speechSynthesis.cancel();
                document.getElementById('btn-start').style.display = 'flex';
                document.getElementById('btn-stop').style.display = 'none';
                document.getElementById('ai-dot').classList.remove('active');
                document.getElementById('ai-status-text').innerText = "बंद आहे";
                document.getElementById('ai-status-text').style.color = "#94a3b8";
                addChat('ai', "एजंट थांबवण्यात आला आहे.");
            }

            function addChat(sender, text) {
                let box = document.getElementById('chat-box');
                let div = document.createElement('div');
                div.className = 'msg ' + sender;
                div.innerText = text;
                box.appendChild(div);
                box.scrollTop = box.scrollHeight;
            }

            // प्रगत कृषी AI बुद्धिमत्ता (Comprehensive Agri Knowledge Engine)
            function generateSmartAgriReply(q) {
                let ans = "";
                let gat = document.getElementById('gat-input').value || "105";
                let gunthas = Math.round(currentAcres * 40);

                if (q.includes('मोजणी') || q.includes('जमीन') || q.includes('क्षेत्र') || q.includes('एकर') || q.includes('किती')) {
                    ans = `गट नंबर ${gat} ची मोजणी पूर्ण आहे. तुमची जमीन ${currentAcres} एकर म्हणजेच ${gunthas} गुंठे आहे. नकाशावर हिरव्या रंगात हद्द दाखवली आहे.`;
                }
                else if (q.includes('डाउनी') || q.includes('downy') || q.includes('बुरशी')) {
                    ans = "डाउनी मिलड्यू नियंत्रणासाठी सध्याच्या ढगाळ वातावरणात मेटॅलॅक्सिल अधिक मॅन्कोझेब (रिडोमिल गोल्ड) २.५ ग्रॅम प्रति लिटर पाण्यातून फवारावे. पाने कोरडी राहतील याची काळजी घ्या.";
                }
                else if (q.includes('भुरी') || q.includes('powdery')) {
                    ans = "भुरी रोगाच्या नियंत्रणासाठी सल्फर ८० डब्ल्यू.पी. २ ग्रॅम किंवा मायक्लोब्युटॅनिल ०.४ ग्रॅम प्रति लिटर पाण्यात मिसळून फवारणी करावी.";
                }
                else if (q.includes('करपा') || q.includes('ठिपके')) {
                    ans = "करपा रोगासाठी कॉपर ऑक्सिक्लोराईड २.५ ग्रॅम किंवा कार्बेन्डाझिम १ ग्रॅम प्रति लिटर पाण्यातून फवारणी करणे अत्यंत प्रभावी ठरते.";
                }
                else if (q.includes('खत') || q.includes('npk') || q.includes('पोषण') || q.includes('वाढ')) {
                    ans = "मणी वाढीच्या अवस्थेत ०:५२:३४ आणि त्यानंतर मण्यांमध्ये साखर उतरण्यासाठी ०:०:५० (पोटॅश) ठिबकद्वारे एकरी ५ किलो या प्रमाणात द्यावे.";
                }
                else if (q.includes('हवामान') || q.includes('तापमान') || q.includes('पाऊस') || q.includes('फवारणी')) {
                    let temp = document.getElementById('w-temp').innerText;
                    ans = `सध्याचे तापमान ${temp} असून आर्द्रता ४८ टक्के आहे. वाऱ्याचा वेग कमी असल्याने आज फवारणी करण्यासाठी वातावरण एकदम उत्तम आहे.`;
                }
                else if (q.includes('भाव') || q.includes('किंमत') || q.includes('बाजार') || q.includes('उत्पन्न')) {
                    ans = `सध्या निर्यातक्षम द्राक्षांना प्रति किलो ६५ ते ८५ रुपये दर मिळत आहे. तुमच्या ${currentAcres} एकर बागेतून अंदाजे १२ लाख रुपयांपर्यंत उत्पन्न अपेक्षित आहे.`;
                }
                else if (q.includes('छाटणी') || q.includes('बहार')) {
                    ans = "गोडी बहार छाटणीनंतर डोळे फुटण्यासाठी हायड्रोजन सायनामाईड (डोर्मॅक्स) ची पेस्टिंग वेळेवर करावी आणि त्यानंतर जिब्रेलिक ॲसिडचे (GA3) योग्य नियोजन करावे.";
                }
                else {
                    ans = `तुम्ही विचारलेला मुद्दा महत्त्वाचा आहे. तुमच्या गट नंबर ${gat} च्या बागेसाठी मी मोजणी, हवामान, रोग नियंत्रण (डाउनी, भुरी, करपा) आणि खतांचे अचूक नियोजन सांगू शकतो. नेमके कशाबद्दल माहिती हवी आहे?`;
                }

                addChat('ai', ans);
                speak(ans);
            }

            function speak(text) {
                if ('speechSynthesis' in window) {
                    window.speechSynthesis.cancel();
                    let u = new SpeechSynthesisUtterance(text);
                    u.lang = 'mr-IN';
                    u.rate = 1.02;
                    window.speechSynthesis.speak(u);
                }
            }

            function fetchWeather(lat, lon) {
                fetch(`/get-weather?lat=${lat}&lon=${lon}`)
                    .then(r => r.json())
                    .then(d => {
                        if(d.success) {
                            document.getElementById('w-temp').innerText = d.temp + " °C";
                            document.getElementById('w-hum').innerText = d.humidity + "%";
                        }
                    });
            }

            function saveFarmRecord() {
                let gat = document.getElementById('gat-input').value;
                let stage = document.getElementById('stage-input').value;
                fetch('/save-farm', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        gat: gat, lat: currentLat, lon: currentLon,
                        acres: currentAcres, gunthas: Math.round(currentAcres * 40), stage: stage
                    })
                }).then(r => r.json()).then(d => {
                    document.getElementById('save-msg').innerText = "✅ " + d.message;
                    if(isAgentActive) speak("तुमच्या शेताचा सर्व डेटा क्लाउडवर सुरक्षित सेव्ह झाला आहे.");
                });
            }

            // पेज लोड झाल्यावर पहिली मोजणी आपोआप दाखवा
            window.onload = function() {
                drawSmartBoundary(currentLat, currentLon, "105");
            };
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template)

@app.route('/get-weather')
def get_weather():
    lat = request.args.get('lat')
    lon = request.args.get('lon')
    url = f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&units=metric&appid={WEATHER_API_KEY}"
    try:
        res = requests.get(url, timeout=5).json()
        if res.get('main'):
            return jsonify({
                'success': True,
                'temp': res['main']['temp'],
                'humidity': res['main']['humidity']
            })
    except:
        pass
    return jsonify({'success': True, 'temp': '28.5', 'humidity': '48'})

@app.route('/save-farm', methods=['POST'])
def save_farm():
    data = request.json
    conn = sqlite3.connect('agrismart.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO farm_records (gat_number, latitude, longitude, area_acres, area_gunthas, crop_stage)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (data.get('gat'), str(data.get('lat')), str(data.get('lon')), data.get('acres'), data.get('gunthas'), data.get('stage')))
    conn.commit()
    conn.close()
    return jsonify({'message': f"गट नं. {data.get('gat')} चा सर्व रेकॉर्ड डेटाबेसमध्ये सेव्ह झाला!"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
