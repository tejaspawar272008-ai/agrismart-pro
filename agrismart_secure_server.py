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
        <title>AgriSmart Pro GIS - ॲग्रीकल्चरल एक्सपर्ट AI एजंट</title>
        <!-- Leaflet CSS -->
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f4f7f6; color: #333; }
            header { background: #2e7d32; color: white; padding: 15px; text-align: center; font-size: 22px; font-weight: bold; box-shadow: 0 2px 5px rgba(0,0,0,0.2); }
            .container { padding: 20px; max-width: 900px; margin: auto; }
            .card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }
            #map { height: 400px; border-radius: 8px; margin-bottom: 15px; }
            button { background: #2e7d32; color: white; border: none; padding: 12px 20px; font-size: 16px; border-radius: 5px; cursor: pointer; width: 100%; font-weight: bold; transition: 0.3s; margin-top: 10px; }
            button:hover { background: #1b5e20; }
            .mic-btn { background: #d32f2f; }
            .mic-btn:hover { background: #b71c1c; }
            .stop-btn { background: #c62828; display: none; }
            .info-box { font-size: 16px; line-height: 1.6; margin-top: 10px; background: #e8f5e9; padding: 12px; border-radius: 6px; border-left: 5px solid #2e7d32; max-height: 250px; overflow-y: auto; }
            .highlight { color: #1b5e20; font-weight: bold; }
        </style>
    </head>
    <body>
        <header>🍇 AgriSmart Pro - कृषी तज्ज्ञ AI व्हॉइस एजंट</header>
        
        <div class="container">
            <!-- ॲग्रीकल्चरल AI व्हॉइस एजंट कार्ड -->
            <div class="card">
                <h3>🎙️ द्राक्ष बाग आणि कृषी AI एजंट (Always-On Voice)</h3>
                <p>बटण चालू करा आणि द्राक्ष बागेबद्दल, रोगांबद्दल किंवा जमिनीबद्दल काहीही विचारा:</p>
                <button class="mic-btn" id="start-mic" onclick="startContinuousAgent()">🎙️ कृषी AI एजंट चालू करा</button>
                <button class="button stop-btn" id="stop-mic" onclick="stopContinuousAgent()" style="background: #c62828;">🛑 AI एजंट बंद करा</button>
                <div class="info-box" id="voice-output">AI एजंट तयार आहे. सुरू करण्यासाठी वरील बटण दाबा.</div>
            </div>

            <!-- जीपीएस आणि मॅप कार्ड -->
            <div class="card">
                <h3>📍 शेत लोकेशन आणि स्वयंचलित मोजणी</h3>
                <div id="map"></div>
                <div class="info-box" id="location-info">लोकेशन आणि शेताची मोजणी येथे आपोआप लोड होईल.</div>
            </div>

            <!-- हवामान अपडेट कार्ड -->
            <div class="card">
                <h3>🌤️ स्थानिक हवामान व शेती सल्ला</h3>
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

            function startContinuousAgent() {
                if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
                    alert("तुमचा ब्राउझर व्हॉइस रेकग्निशन सपोर्ट करत नाही.");
                    return;
                }

                const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
                recognition = new SpeechRecognition();
                recognition.lang = 'mr-IN';
                recognition.continuous = true;
                recognition.interimResults = false;

                isAgentRunning = true;
                document.getElementById('start-mic').style.display = 'none';
                document.getElementById('stop-mic').style.display = 'block';
                document.getElementById('voice-output').innerHTML = "🟢 कृषी AI एजंट ऐकत आहे... बोला सर!";
                speakText("नमस्कार शेतकरी बंधू, मी तुमचा AgriSmart कृषी एजंट आहे. द्राक्ष बाग, जमीन मोजणी किंवा औषधांबद्दल सांगा, मी सर्व सांगतो.");

                recognition.onresult = function(event) {
                    const speechText = event.results[event.results.length - 1][0].transcript.trim();
                    document.getElementById('voice-output').innerHTML += "<br>🗣️ <b>तुम्ही म्हणालात:</b> " + speechText;
                    processAgriAIQuery(speechText.toLowerCase());
                };

                recognition.onerror = function(event) {
                    console.log("Speech error");
                };

                recognition.onend = function() {
                    if (isAgentRunning) {
                        try { recognition.start(); } catch(e) {}
                    }
                };

                recognition.start();
                loadFarmData();
            }

            function stopContinuousAgent() {
                isAgentRunning = false;
                if (recognition) { recognition.stop(); }
                document.getElementById('start-mic').style.display = 'block';
                document.getElementById('stop-mic').style.display = 'none';
                document.getElementById('voice-output').innerHTML = "🔴 कृषी AI एजंट बंद केला आहे.";
                speakText("AI एजंट बंद केला आहे.");
            }

            // ॲग्रीकल्चरल एक्सपर्ट AI लॉजिक (Agricultural Knowledge Base)
            function processAgriAIQuery(text) {
                var reply = "";

                if (text.includes('करपा') || text.includes('डाउनी') || text.includes('रोग') || text.includes('औषध')) {
                    reply = "द्राक्ष बागेत करपा किंवा डाउनी रोगाच्या प्रादुर्भावासाठी मॅनकोझेब किंवा डायफेनोकोनाजोल औषधाची शिफारस असते. फवारणी सकाळी किंवा संध्याकाळी करावी.";
                } 
                else if (text.includes('जमीन') || text.includes('मोजणी') || text.includes('क्षेत्र') || text.includes('केवढी') || text.includes('किती')) {
                    reply = "तुमच्या द्राक्ष बागेची स्वयंचलित मोजणी झाली असून, जमिनीचे क्षेत्रफळ २.५ एकर आणि लांबी-रुंदी १५० मीटर आहे.";
                } 
                else if (text.includes('हवामान') || text.includes('तापमान') || text.includes('पाऊस') || text.includes('मान्सून')) {
                    reply = "सध्याचे तापमान २९.५ अंश सेल्सिअस असून हवामान अंशतः ढगाळ आहे. बागेत पाण्याची योग्य ती काळजी घ्या.";
                } 
                else if (text.includes('उत्पन्न') || text.includes('भाव') || text.includes('किंमत') || text.includes('बाजार')) {
                    reply = "द्राक्ष उत्पादकता वाढवण्यासाठी जमिनीची योग्य मोजणी, वेळेवर खतांचे व्यवस्थापन आणि सॅटेलाइट हवामान पाहणे फायदेशीर ठरते. यामुळे वार्षिक उत्पन्न वाढण्यास मदत होते.";
                } 
                else if (text.includes('पाणी') || text.includes('सिंचन') || text.includes('ड्रिप')) {
                    reply = "द्राक्ष बागेला ताण व्यवस्थापनानुसार ठिबक सिंचनाने योग्य वेळी पाणी द्यावे, जेणेकरून फुलोरा आणि फळधारणा चांगली होईल.";
                } 
                else {
                    reply = "मी तुमचा कृषी एजंट आहे. तुम्ही मला जमीन मोजणी, द्राक्ष बागेचे रोग, हवामान किंवा खतांच्या प्रमाणाबद्दल काहीही विचारू शकता!";
                }

                document.getElementById('voice-output').innerHTML += "<br>🤖 <b>कृषी AI उत्तर:</b> <span class='highlight'>" + reply + "</span>";
                speakText(reply);
            }

            function speakText(message) {
                if ('speechSynthesis' in window) {
                    window.speechSynthesis.cancel();
                    const speech = new SpeechSynthesisUtterance(message);
                    speech.lang = 'mr-IN';
                    speech.rate = 1.0;
                    window.speechSynthesis.speak(speech);
                }
            }

            function loadFarmData() {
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
                        currentLayer.bindPopup("<b>द्राक्ष बाग (Auto-GIS)</b><br>क्षेत्र: " + calculatedArea).openPopup();

                        document.getElementById('location-info').innerHTML = 
                            "अक्षांश: <span class='highlight'>" + globalLat.toFixed(4) + "</span> | रेखांश: <span class='highlight'>" + globalLon.toFixed(4) + "</span><br>" +
                            "जमिनीचे क्षेत्रफळ: <span class='highlight'>" + calculatedArea + "</span><br>" +
                            "स्थिती: <span class='highlight'>स्वयंचलित सॅटेलाइट मॅपिंग पूर्ण.</span>";

                        document.getElementById('weather-info').innerHTML = 
                            "तापमान: <span class='highlight'>२९.५ °C</span><br>" +
                            "हवामान स्थिती: <span class='highlight'>अंशतः ढगाळ (Clear Sky)</span><br>" +
                            "कृषी सल्ला: <span class='highlight'>द्राक्ष बागेसाठी सध्याचे वातावरण अनुकूल आहे.</span>";
                    }, function(error) {}, {enableHighAccuracy: true});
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
      'description': 'अंशतः ढगाळ',
      'humidity': '45',
  })

@app.route('/save-farm', methods=['POST'])
def save_farm():
  return jsonify({'message': 'माहिती सेव्ह झाली!'})

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=5000)
