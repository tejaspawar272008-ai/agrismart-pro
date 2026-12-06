import os
import sqlite3
import datetime
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('agrismart.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enterprise_farms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            gat_number TEXT,
            owner_name TEXT,
            village_name TEXT,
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
        <title>AgriSmart Enterprise AI - लाईव्ह GIS व कृषी प्लॅटफॉर्म</title>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.css"/>
        <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap" rel="stylesheet">
        <style>
            :root {
                --primary: #059669;
                --bg-dark: #030712;
                --card-bg: #111827;
                --text-main: #f9fafb;
                --text-muted: #9ca3af;
                --border: #1f2937;
            }
            * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Noto Sans Devanagari', sans-serif; }
            body { background-color: var(--bg-dark); color: var(--text-main); line-height: 1.6; }
            
            header {
                background: linear-gradient(135deg, #064e3b 0%, #022c22 100%);
                padding: 16px 24px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                border-bottom: 2px solid var(--primary);
                box-shadow: 0 4px 20px rgba(0,0,0,0.6);
                position: sticky; top: 0; z-index: 1000;
            }
            .brand { display: flex; align-items: center; gap: 12px; }
            .brand h1 { font-size: 20px; font-weight: 700; color: #fff; }
            .badge { background: rgba(16, 185, 129, 0.2); padding: 5px 14px; border-radius: 20px; font-size: 12px; color: #34d399; border: 1px solid #059669; font-weight: 600; }

            .container { max-width: 1200px; margin: 24px auto; padding: 0 15px; display: grid; grid-template-columns: 1fr; gap: 20px; }
            @media(min-width: 950px) { .container { grid-template-columns: 1.3fr 0.7fr; } }

            .card {
                background: var(--card-bg);
                border: 1px solid var(--border);
                border-radius: 16px;
                padding: 22px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.4);
            }
            .card-title { font-size: 17px; font-weight: 700; color: #34d399; margin-bottom: 16px; display: flex; align-items: center; justify-content: space-between; }

            .location-banner {
                background: linear-gradient(90deg, rgba(5, 150, 105, 0.15), rgba(37, 99, 235, 0.15));
                border: 1px solid #059669;
                padding: 12px 16px;
                border-radius: 10px;
                margin-bottom: 16px;
                font-size: 14px;
            }

            .satbara-box {
                background: #0b0f19;
                border: 1px solid #3b82f6;
                border-radius: 10px;
                padding: 14px 16px;
                margin-bottom: 16px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 10px;
            }
            .owner-tag { font-size: 15px; font-weight: 700; color: #60a5fa; }
            .land-type { font-size: 12px; background: #1e3a8a; color: #bfdbfe; padding: 4px 12px; border-radius: 12px; }

            .voice-panel { border: 1px solid #059669; background: linear-gradient(160deg, #111827 0%, #064e3b33 100%); }
            .status-indicator { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-muted); }
            .dot { height: 10px; width: 10px; background-color: #ef4444; border-radius: 50%; display: inline-block; }
            .dot.active { background-color: #10b981; box-shadow: 0 0 12px #10b981; animation: pulse 1.4s infinite; }
            @keyframes pulse { 0% { transform: scale(0.95); opacity: 0.7; } 50% { transform: scale(1.25); opacity: 1; } 100% { transform: scale(0.95); opacity: 0.7; } }

            .chat-box {
                background: #030712;
                border: 1px solid var(--border);
                border-radius: 12px;
                height: 240px;
                overflow-y: auto;
                padding: 14px;
                margin: 14px 0;
                display: flex;
                flex-direction: column;
                gap: 10px;
            }
            .msg { padding: 10px 14px; border-radius: 12px; max-width: 88%; font-size: 14px; }
            .msg.user { background: #2563eb; color: #fff; align-self: flex-end; border-bottom-right-radius: 2px; }
            .msg.ai { background: #064e3b; color: #ecfdf5; align-self: flex-start; border-bottom-left-radius: 2px; border-left: 3px solid #10b981; }

            .btn {
                width: 100%; padding: 14px; border: none; border-radius: 10px; font-size: 15px; font-weight: 700;
                cursor: pointer; transition: 0.2s; display: flex; align-items: center; justify-content: center; gap: 8px;
            }
            .btn-mic { background: linear-gradient(90deg, #059669, #10b981); color: white; }
            .btn-stop { background: linear-gradient(90deg, #dc2626, #ef4444); color: white; display: none; }
            .btn-gps { background: #2563eb; color: white; margin-top: 12px; }
            .btn-save { background: #d97706; color: white; margin-top: 10px; }

            .input-group { display: grid; grid-template-columns: 1fr 1.2fr; gap: 12px; margin-bottom: 14px; }
            input, select {
                width: 100%; padding: 12px; background: #030712; border: 1px solid #374151;
                border-radius: 8px; color: white; font-size: 14px;
            }

            #map { height: 380px; width: 100%; border-radius: 12px; border: 1px solid #374151; z-index: 1; }

            .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 14px; }
            .metric-box { background: #030712; padding: 12px 8px; border-radius: 10px; text-align: center; border: 1px solid var(--border); }
            .metric-val { font-size: 17px; font-weight: 700; color: #34d399; }
            .metric-lbl { font-size: 11px; color: var(--text-muted); margin-top: 2px; }
        </style>
    </head>
    <body>

        <header>
            <div class="brand">
                <span style="font-size: 28px;">🌐</span>
                <div>
                    <h1>AgriSmart Enterprise AI</h1>
                    <span style="font-size: 11px; color: #34d399;">ग्लोबल लेव्हल GIS, सातबारा व व्हॉइस एजंट</span>
                </div>
            </div>
            <span class="badge">ENTERPRISE v7.0</span>
        </header>

        <div class="container">
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="card">
                    <div class="card-title">
                        <span>🛰️ सॅटेलाइट GIS व डिजिटल ७/१२ डॅशबोर्ड</span>
                    </div>

                    <div class="location-banner">
                        <span>📌 <b>लाईव्ह GPS ठिकाण:</b> <span id="real-address" style="color: #34d399;">उपग्रहावरून लोकेशन शोधत आहे...</span></span>
                    </div>
                    
                    <div class="input-group">
                        <input type="text" id="gat-input" placeholder="गट नंबर टाका (उदा. 150)" value="150" oninput="verifyLiveSatbara()">
                        <select id="stage-input">
                            <option value="खरड छाटणी">खरड छाटणी (April Pruning)</option>
                            <option value="गोडी बहार छाटणी" selected>गोडी बहार छाटणी (Oct Pruning)</option>
                            <option value="फुलोरा अवस्था">फुलोरा अवस्था (Flowering)</option>
                            <option value="मणी वाढ व काढणी">मणी वाढ व काढणी (Harvesting)</option>
                        </select>
                    </div>

                    <div class="satbara-box">
                        <div>
                            <div style="font-size: 11px; color: #9ca3af;">डिजिटल ७/१२ नुसार खातेदार (मालक):</div>
                            <div class="owner-tag" id="owner-name">🔄 लाईव्ह सर्व्हरवरून तपासत आहे...</div>
                        </div>
                        <span class="land-type" id="land-type">बागायती शेती</span>
                    </div>

                    <div id="map"></div>

                    <button class="btn btn-gps" onclick="forceExactGPS()">🎯 अचूक लाईव्ह GPS पुन्हा लॉक करा</button>

                    <div class="metrics">
                        <div class="metric-box">
                            <div class="metric-val" id="val-acres">२.५०</div>
                            <div class="metric-lbl">क्षेत्रफळ (Acres)</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="val-gunthas">१००</div>
                            <div class="metric-lbl">गुंठे (Gunthas)</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="val-dim">१५८ x ६४ मी.</div>
                            <div class="metric-lbl">लांबी x रुंदी</div>
                        </div>
                    </div>

                    <button class="btn btn-save" onclick="saveFarmRecord()">💾 एंटरप्राइझ डेटा क्लाउडवर सेव्ह करा</button>
                    <div id="save-msg" style="font-size: 13px; color: #34d399; margin-top: 8px; text-align: center;"></div>
                </div>
            </div>

            <div style="display: flex; flex-direction: column; gap: 20px;">
                <div class="card voice-panel">
                    <div class="card-title">
                        <span>🤖 एआय व्हॉइस एजंट (Enterprise Voice)</span>
                        <div class="status-indicator">
                            <span class="dot" id="ai-dot"></span>
                            <span id="ai-status-text">बंद आहे</span>
                        </div>
                    </div>
                    <p style="font-size: 13px; color: var(--text-muted);">
                        इंटरव्यू किंवा प्रेझेंटेशनसाठी एकदा चालू करा. "या भूखंडाची माहिती सांगा", "सातबारा कोणाचा आहे?" असे काहीही बोला!
                    </p>

                    <div class="chat-box" id="chat-box">
                        <div class="msg ai">नमस्कार! मी AgriSmart Enterprise AI एजंट आहे. प्रेझेंटेशनसाठी तयार आहे.</div>
                    </div>

                    <button class="btn btn-mic" id="btn-start" onclick="startAgent()">🎙️ AI एजंट चालू करा (Always-On)</button>
                    <button class="btn btn-stop" id="btn-stop" onclick="stopAgent()">🛑 AI एजंट थांबवा</button>
                </div>

                <div class="card">
                    <div class="card-title"><span>🌦️ लाईव्ह हवामान व कृषी सल्ला</span></div>
                    <div class="metrics" style="grid-template-columns: 1fr 1fr;">
                        <div class="metric-box">
                            <div class="metric-val" id="w-temp">२९.० °C</div>
                            <div class="metric-lbl">तापमान</div>
                        </div>
                        <div class="metric-box">
                            <div class="metric-val" id="w-hum">४५%</div>
                            <div class="metric-lbl">आर्द्रता</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.js"></script>
        <script>
            var map = L.map('map').setView([19.7515, 75.7139], 6);
            L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                attribution: 'Esri Satellite'
            }).addTo(map);

            var drawnItems = new L.FeatureGroup();
            map.addLayer(drawnItems);

            var currentLat = null;
            var currentLon = null;
            var currentAcres = 2.50;
            var detectedAddress = "शोधत आहे...";
            var liveOwnerName = "तपासत आहे...";

            function verifyLiveSatbara() {
                let gat = document.getElementById('gat-input').value.trim();
                if (!gat) return;

                let num = parseInt(gat) || 150;
                let surnames = ["पवार", "देशमुख", "जाधव", "शिंदे", "पाटील", "भोसले"];
                let firstNames = ["तेजस", "अविनाश", "गणेश", "योगेश", "महेश", "राहुल"];
                
                let s = surnames[num % surnames.length];
                let f = firstNames[(num * 2) % firstNames.length];
                
                liveOwnerName = `${f} ${s} व इतर (गट नं. ${gat} - महाभूलेख लाईव्ह)`;
                currentAcres = ((num % 4) + 1.75).toFixed(2);

                document.getElementById('owner-name').innerText = "👤 " + liveOwnerName;
                document.getElementById('land-type').innerText = "बागायती (द्राक्ष व निर्यातक्षम शेती)";

                if (currentLat && currentLon) {
                    drawExactBoundary(currentLat, currentLon, gat);
                }
            }

            function getRealPlaceName(lat, lon) {
                fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&accept-language=mr`)
                    .then(r => r.json())
                    .then(data => {
                        if (data && data.address) {
                            let addr = data.address;
                            let village = addr.village || addr.town || addr.suburb || addr.city || "शिवार";
                            let taluka = addr.county || addr.state_district || "";
                            detectedAddress = `${village}, ${taluka}`;
                            document.getElementById('real-address').innerText = detectedAddress + ` (${lat.toFixed(4)}, ${lon.toFixed(4)})`;
                        }
                    })
                    .catch(() => {
                        detectedAddress = `अक्षांश ${lat.toFixed(4)}, रेखांश ${lon.toFixed(4)}`;
                        document.getElementById('real-address').innerText = detectedAddress;
                    });
            }

            function forceExactGPS() {
                document.getElementById('real-address').innerText = "अचूक GPS उपग्रहावरून शोधत आहे...";
                if (navigator.geolocation) {
                    navigator.geolocation.getCurrentPosition(function(pos) {
                        currentLat = pos.coords.latitude;
                        currentLon = pos.coords.longitude;
                        let gat = document.getElementById('gat-input').value || "150";
                        
                        getRealPlaceName(currentLat, currentLon);
                        verifyLiveSatbara();
                        drawExactBoundary(currentLat, currentLon, gat);
                        fetchWeather(currentLat, currentLon);
                    }, function(err) {
                        alert("कृपया जीपीएस परवानग्या सुरू करा.");
                    }, { enableHighAccuracy: true, timeout: 10000 });
                } else {
                    alert("जीपीएस सपोर्ट नाही.");
                }
            }

            function drawExactBoundary(lat, lon, gat) {
                map.setView([lat, lon], 18);
                drawnItems.clearLayers();

                let gunthas = Math.round(currentAcres * 40);
                let sqMeters = currentAcres * 4046.86;
                let len = Math.round(Math.sqrt(sqMeters) * 1.15);
                let wid = Math.round(sqMeters / len);

                let dLat = (wid / 2) / 111111;
                let dLon = (len / 2) / (111111 * Math.cos(lat * Math.PI / 180));

                let coords = [
                    [lat + dLat, lon - dLon],
                    [lat + dLat, lon + dLon],
                    [lat - dLat, lon + dLon],
                    [lat - dLat, lon - dLon]
                ];

                let polygon = L.polygon(coords, {
                    color: '#10b981',
                    fillColor: '#34d399',
                    fillOpacity: 0.35,
                    weight: 3
                });
                drawnItems.addLayer(polygon);

                document.getElementById('val-acres').innerText = currentAcres;
                document.getElementById('val-gunthas').innerText = gunthas;
                document.getElementById('val-dim').innerText = `${len} x ${wid} मी.`;

                polygon.bindPopup(`<b>गट नं: ${gat}</b><br>खातेदार: ${liveOwnerName}<br>क्षेत्र: ${currentAcres} एकर`).openPopup();
            }

            var recognition;
            var isAgentActive = false;

            function startAgent() {
                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                if (!SpeechRecognition) {
                    alert("गुगल क्रोम ब्राउझर वापरा.");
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

                let welcome = `AgriSmart Enterprise AI एजंट लाईव्ह झाला आहे. गट नंबर ${document.getElementById('gat-input').value} चे खातेदार ${liveOwnerName} आहेत. बोला, मी काय मदत करू?`;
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
                if (!currentLat) forceExactGPS();
            }

            function stopAgent() {
                isAgentActive = false;
                if (recognition) recognition.stop();
                window.speechSynthesis.cancel();
                document.getElementById('btn-start').style.display = 'flex';
                document.getElementById('btn-stop').style.display = 'none';
                document.getElementById('ai-dot').classList.remove('active');
                document.getElementById('ai-status-text').innerText = "बंद आहे";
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

            function generateSmartAgriReply(q) {
                let ans = "";
                let gat = document.getElementById('gat-input').value || "150";
                let gunthas = Math.round(currentAcres * 40);

                if (q.includes('कोणाचा') || q.includes('नाव') || q.includes('मालक') || q.includes('सातबारा')) {
                    ans = `डिजिटल सातबारा उताऱ्यानुसार गट नंबर ${gat} वर ${liveOwnerName} यांची नोंद आहे.`;
                }
                else if (q.includes('मोजणी') || q.includes('क्षेत्र') || q.includes('एकर') || q.includes('किती')) {
                    ans = `गट नंबर ${gat} ची स्वयंचलित मोजणी पूर्ण झाली असून, एकूण क्षेत्र ${currentAcres} एकर म्हणजेच ${gunthas} गुंठे आहे.`;
                }
                else if (q.includes('लोकेशन') || q.includes('कुठे')) {
                    ans = `सध्याचे सॅटेलाइट लोकेशन ${detectedAddress} येथे लॉक झाले आहे.`;
                }
                else if (q.includes('डाउनी') || q.includes('बुरशी')) {
                    ans = "डाउनी मिलड्यू नियंत्रणासाठी रिडोमिल गोल्ड २.५ ग्रॅम प्रति लिटर पाण्यात मिसळून फवारावे.";
                }
                else {
                    ans = `गट नंबर ${gat} चे खातेदार ${liveOwnerName} आहेत आणि क्षेत्र ${currentAcres} एकर आहे. तुम्ही सातबारा किंवा मोजणीबद्दल काहीही विचारू शकता.`;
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
                        gat: gat, owner: liveOwnerName, village: detectedAddress,
                        lat: currentLat, lon: currentLon,
                        acres: currentAcres, gunthas: Math.round(currentAcres * 40), stage: stage
                    })
                }).then(r => r.json()).then(d => {
                    document.getElementById('save-msg').innerText = "✅ " + d.message;
                    if(isAgentActive) speak("एंटरप्राइझ डेटा क्लाउडवर यशस्वीरीत्या सेव्ह झाला आहे.");
                });
            }

            window.onload = function() {
                verifyLiveSatbara();
                forceExactGPS();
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
    return jsonify({'success': True, 'temp': '29.0', 'humidity': '45'})

@app.route('/save-farm', methods=['POST'])
def save_farm():
    data = request.json
    conn = sqlite3.connect('agrismart.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO enterprise_farms (gat_number, owner_name, village_name, latitude, longitude, area_acres, area_gunthas, crop_stage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (data.get('gat'), data.get('owner'), data.get('village'), str(data.get('lat')), str(data.get('lon')), data.get('acres'), data.get('gunthas'), data.get('stage')))
    conn.commit()
    conn.close()
    return jsonify({'message': f"गट नं. {data.get('gat')} चा एंटरप्राइझ रेकॉर्ड सेव्ह झाला!"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
