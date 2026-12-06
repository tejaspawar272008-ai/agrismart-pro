# 🍇 AgriSmart Pro GIS - Automated Agricultural Mapping System

## 🚀 Overview
AgriSmart Pro GIS is an advanced, cloud-based automated mapping application engineered specifically for vineyards and modern agriculture. It allows farmers to fetch real-time mobile GPS coordinates, calculate precise field boundaries, and visualize geospatial data instantly through a secure web interface without needing complex browser flags or manual workarounds.

---

### 💡 Why I Built This (Problem & Solution):
* **The Technical Challenge:** While developing the application locally, mobile browser security protocols and local HTTP environments restricted secure geolocation tracking and GPS permissions.
* **The Engineering Solution:** I designed a robust cloud-ready architecture using Python and Flask, integrated a Gunicorn production WSGI server, and successfully deployed the application on Render with full HTTPS security to ensure seamless, real-time GPS tracking on any mobile device.

---

### 🛠️ Tech Stack & Architecture:
* **Core Language:** Python 3
* **Web Framework:** Flask
* **Production Server:** Gunicorn
* **Cloud Deployment & Security:** Render (HTTPS Secured)
* **Version Control:** Git & GitHub

---

### 🔄 System Workflow:
1. **Secure Access:** The user opens the universal HTTPS live link on their mobile device.
2. **GPS Synchronization:** The application securely requests and fetches high-precision geospatial coordinates from the device hardware.
3. **Backend Processing & Rendering:** The Python backend processes the spatial data to map property boundaries and compute accurate acreage/area calculations instantly.

---

### 🌐 Live Application Demo:
You can test the live running application here: [AgriSmart Pro Live Link](https://agrismart-pro-d8x0.onrender.com)
