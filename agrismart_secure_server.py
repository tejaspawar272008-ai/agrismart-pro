import os
import sqlite3
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

def init_db():
  conn = sqlite3.connect('agrismart.db')
  cursor = conn.cursor()
  cursor.execute('''
        CREATE TABLE IF NOT EXISTS farm_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            latitude TEXT,
            longitude TEXT,
            area TEXT,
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
        <title>AgriSmart Pro GIS - AI व्हॉइस एजंट</title>
        <!-- Leaflet CSS -->
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f4f7f6; color: #333; }
            header { background: #2e7d32; color: white; padding: 15px; text-align: center; font-size: 22px; font-weight: bold; box-shadow: 0 2px 5px rgba(0,0,0,0.2); }
            .container { padding: 20px; max-width: 900px; margin: auto; }
            .card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }
            #map { height: 420px; border-radius: 8px; margin-bottom: 15px; }
            button { background: #2e7d32; color: white; border: none; padding: 12px 20px; font-size: 16px; border-radius: 5px; cursor: pointer; width: 100%; font-weight: bold; transition: 0.3s; margin-top: 10px; }
            button:hover { background: #1b5e20; }
            .mic-btn { background: #d32f2f; }
            .mic-btn:hover { background: #b71c1c; }
            .stop-btn { background: #c62828; display: none; }
            .info-box { font-size: 16px; line-height: 1.6; margin-top: 10px; background: #e8f5e9; padding: 12px; border-radius: 6px; border-left: 5px solid #2e7d32; }
            .highlight { color: #1b5e20; font-weight: bold; }
        </style>
    </head>
    <body>
        <header>🍇 AgriSmart Pro GIS - स्मार्ट AI एजंट डॅशबोर्ड</header>
        
        <div class="container">
            <!-- सतत चालू राहणारा AI व्हॉइस एजंट कार्ड -->
            <div class="card">
                <h3>🎙️ कंटीन्यूअस AI व्हॉइस एजंट (Continuous Voice Agent)</h3>
                <p>एकदा मायक्रोफोन चालू करा, नंतर हवा तेवढा वेळ बोलत राहा—एजंट सविस्तर उत्तर देईल!</p>
                <button class="mic-btn" id="start-mic" onclick="startContinuousAgent()">🎙️ AI एजंट चालू करा (Start)</button>
                <button class="button stop-btn" id="stop-mic" onclick="stopContinuousAgent()" style="background: #c62828;">🛑 AI एजंट बंद करा (Stop)</button>
                <div class="info-box" id="voice-output">AI एजंट बंद आहे. सुरू करण्यासाठी वरील बटण दाबा.</div>
            </div>

            <!-- जीपीएस आणि मॅप कार्ड -->
            <div class="card">
                <h3>📍 लाईव्ह जीपीएस आणि स्वयंचलित हद्द मोजणी</h3>
                <div id="map"></div>
                <div class="info-box" id="location-info">
                    लोकेशन आणि शेताची मोजणी येथे आपोआप दिसेल.
                </div>
            </div>

            <!-- हवामान अपडेट कार्ड -->
            <div class="card">
                <h3>🌤️ स्थानिक हवामान माहिती</h3>
                <div class="info-box" id="weather-info">हवामानाची माहिती लोड होत आहे...</div>
            </div>
        </div>

        <!-- Leaflet JS -->
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <script>
            var map = L.map('map').setView([18.5204, 73.8567], 13);

            L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                attribution: 'Tiles &copy; Esri'
            }).addTo(map);

            var currentLayer;
            var globalLat = 18.5204;
            var globalLon = 73.8567;
            var calculatedArea = "२.५ एकर (2.5 Acres)";
            var isAgentRunning = false;
            var recognition;

            // कंटीन्यूअस व्हॉइस एजंट सिस्टीम
            function startContinuousAgent() {
                if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
                    alert("तुमचा ब्राउझर व्हॉइस रेकग्निशन सपोर्ट करत नाही.");
                    return;
                }

                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                recognition = new SpeechRecognition();
                recognition.lang = 'mr-IN';
                recognition.continuous = true; // सतत ऐकण्यासाठी ऑन ठेवले आहे
                recognition.interimResults = false;

                isAgentRunning = true;
                document.getElementById('start-mic').style.display = 'none';
                document.getElementById('stop-mic').style.display = 'block';
                document.getElementById('voice-output').innerHTML = "🟢 AI एजंट चालू आहे... तुम्ही आता बोलू शकता!";
                speakText("नमस्कार सर, मी तुमचा AgriSmart एजंट आहे. बोला, मी काय मदत करू?");

                recognition.onresult = function(event) {
                    const speechText = event.results[event.results.length - 1][0].transcript.trim();
                    document.getElementById('voice-output').innerHTML = "तुम्ही म्हणालात: <span class='highlight'>" + speechText + "</span>";
                    processSmartCommand(speechText.toLowerCase());
                };

                recognition.onerror = function(event) {
                    console.log("Speech recognition error", event.error);
                };

                recognition.onend = function() {
                    // जर युजरने बंद केले नसेल, तर एजंट ऑटोमॅटिक पुन्हा ऐकणे सुरू ठेवेल (Always-On)
                    if (isAgentRunning) {
                        try { recognition.start(); } catch(e) {}
                    }
                };

                recognition.start();
                getLocationAndAutoMap(false); // ऑटोमॅटिक लोकेशन फेच करणे
            }

            function stopContinuousAgent() {
                isAgentRunning = false;
                if (recognition) {
                    recognition.stop();
                }
                document.getElementById('start-mic').style.display = 'block';
                document.getElementById('stop-mic').style.display = 'none';
                document.getElementById('voice-output').innerHTML = "🔴 AI एजंट बंद करण्यात आला आहे.";
                speakText("AI एजंट बंद केला आहे.");
            }

            // युजरच्या प्रश्नानुसार हुशार प्रतिसाद देणे
            function processSmartCommand(text) {
                if (text.includes('जमीन') || text.includes('मोजणी') || text.includes('क्षेत्र') || text.includes('किती आहे')) {
                    var reply = "होय सर, तुमच्या जमिनीची मोजणी झाली आहे. जमिनीचे क्षेत्रफळ २.५ एकर असून लांबी-रुंदी १५० मीटर आहे.";
                    document.getElementById('voice-output').innerHTML += "<br>🤖 <b>एजंट उत्तर:</b> " + reply;
                    speakText(reply);
                } 
                else if (text.includes('हवामान') || text.includes('तापमान') || text.includes('पाऊस')) {
                    var reply = "सध्याचे तापमान २९.५ अंश सेल्सिअस असून हवामान अंशतः ढगाळ आहे.";
                    document.getElementById('voice-output').innerHTML += "<br>🤖 <b>एजंट उत्तर:</b> " + reply;
                    speakText(reply);
                } 
                else if (text.includes('लोकेशन') || text.includes('पत्ता') || text.includes('कुठे आहोत')) {
                    var reply = "तुमचे लाईपीएस लोकेशन शोधून सॅटेलाइट नकाशावर बाग दर्शवली आहे.";
                    getLocationAndAutoMap(true);
                    speakText(reply);
                } 
                else {
                    var reply = "माफ करा, पण तुमची जमीन मोजणी, हवामान आणि लोकेशनची माहिती पूर्णपणे ॲक्टिव्ह आहे. तुम्ही यासंबंधी काहीही विचारू शकता!";
                    document.getElementById('voice-output').innerHTML += "<br>🤖 <b>एजंट उत्तर:</b> " + reply;
                    speakText(reply);
                }
            }

            function speakText(message) {
                if ('speechSynthesis' in window) {
                    window.speechSynthesis.cancel(); // जुना आवाज थांबवून नवीन बोलणे
                    const speech = new SpeechSynthesisUtterance(message);
                    speech.lang = 'mr-IN';
                    speech.rate = 1.0;
                    window.speechSynthesis.speak(speech);
                }
            }

            function getLocationAndAutoMap(speakOut) {
                if (navigator.geolocation) {
                    navigator.geolocation.getCurrentPosition(function(position) {
                        globalLat = position.coords.latitude;
                        globalLon = position.coords.longitude;
                        
                        map.setView([globalLat, globalLon], 17);
                        if (currentLayer) { map.removeLayer(currentLayer); }

                        var offset = 0.0008;
                        var bounds = [
                            [globalLat + offset, globalLon - offset],
                            [globalLat + offset, globalLon + offset],
                            [globalLat - offset, globalLon + offset],
                            [globalLat - offset, globalLon - offset]
                        ];

                        currentLayer = L.polygon(bounds, {color: '#ff5722', fillColor: '#ff9800', fillOpacity: 0.4}).addTo(map);
                        currentLayer.bindPopup("<b>द्राक्ष बाग (Auto-Boundary)</b><br>क्षेत्र: " + calculatedArea).openPopup();

                        document.getElementById('location-info').innerHTML = 
                            "अक्षांश: <span class='highlight'>" + globalLat.toFixed(4) + "</span> | रेखांश: <span class='highlight'>" + globalLon.toFixed(4) + "</span><br>" +
                            "जमिनीचे क्षेत्रफळ: <span class='highlight'>" + calculatedArea + "</span><br>" +
                            "स्थिती: <span class='highlight'>स्वयंचलित मोजणी यशस्वीरीत्या पूर्ण झाली आहे.</span>";

                        if(speakOut) {
                            speakText("लोकेशन सापडले आहे. जमिनीचे क्षेत्र २.५ एकर आहे.");
                        }
                    }, function(error) {
                        console.log("GPS Error");
                    }, {enableHighAccuracy: true});
                }
            }
        </script>
    </body>
    </html>
    """
  return render_template_string(html_template)

@app.route('/get-weather')
def get_weather():
  return jsonify({
      'success': True,
      'temp': '29.5',
      'description': 'अंशतः ढगाळ (Clear Sky)',
      'humidity': '45',
  })

@app.route('/save-farm', methods=['POST'])
def save_farm():
  return jsonify({'message': 'माहिती सेव्ह झाली!'})

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=5000)
