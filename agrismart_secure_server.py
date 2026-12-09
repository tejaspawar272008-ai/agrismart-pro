import json
import os
import sqlite3
from flask import Flask, jsonify, request, session

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "kisan-sathi-2027-secret-key"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "agrismart_front.db")


def init_db():
  conn = sqlite3.connect(DB_PATH)
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS land_surveys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            district_name TEXT NOT NULL DEFAULT '',
            taluka_name TEXT NOT NULL DEFAULT '',
            village_name TEXT NOT NULL DEFAULT '',
            gat_number TEXT NOT NULL,
            owner_name TEXT NOT NULL DEFAULT '',
            tenure_type TEXT NOT NULL DEFAULT '',
            satbara_area_text TEXT NOT NULL DEFAULT '',
            crop_note TEXT NOT NULL DEFAULT '',
            place_name TEXT NOT NULL,
            area_sq_m REAL NOT NULL,
            perimeter_m REAL NOT NULL,
            area_acres REAL NOT NULL,
            area_gunthas REAL NOT NULL,
            points_json TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
  cursor.execute("PRAGMA table_info(land_surveys)")
  cols = [r[1] for r in cursor.fetchall()]
  add_cols = {
      "district_name": "TEXT NOT NULL DEFAULT ''",
      "taluka_name": "TEXT NOT NULL DEFAULT ''",
      "village_name": "TEXT NOT NULL DEFAULT ''",
      "owner_name": "TEXT NOT NULL DEFAULT ''",
      "tenure_type": "TEXT NOT NULL DEFAULT ''",
      "satbara_area_text": "TEXT NOT NULL DEFAULT ''",
      "crop_note": "TEXT NOT NULL DEFAULT ''",
  }
  for col_name, col_def in add_cols.items():
    if col_name not in cols:
      cursor.execute(
          f"ALTER TABLE land_surveys ADD COLUMN {col_name} {col_def}"
      )
  conn.commit()
  conn.close()


init_db()


@app.after_request
def add_security_headers(response):
  response.headers["X-Content-Type-Options"] = "nosniff"
  response.headers["X-Frame-Options"] = "SAMEORIGIN"
  response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
  return response


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="mr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>किसान साथी</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-main: #0c131d;
            --bg-card: #152030;
            --bg-soft: #1d2b40;
            --text-main: #f8fafc;
            --text-muted: #9fb0c7;
            --accent: #16a34a;
            --accent-hover: #15803d;
            --danger: #dc2626;
            --border: rgba(159, 176, 199, 0.16);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: 'Noto Sans Devanagari', sans-serif;
        }

        body {
            background: linear-gradient(180deg, #0b111a 0%, var(--bg-main) 100%);
            color: var(--text-main);
            min-height: 100vh;
            line-height: 1.65;
            padding-bottom: 84px;
        }

        .header {
            background: rgba(21, 32, 48, 0.96);
            border-bottom: 1px solid var(--border);
            padding: 14px 20px;
            position: sticky;
            top: 0;
            z-index: 1000;
        }

        .header-inner {
            max-width: 1060px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
        }

        .brand {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .logo {
            width: 42px;
            height: 42px;
            border-radius: 12px;
            background: rgba(22, 163, 74, 0.18);
            border: 1px solid rgba(22, 163, 74, 0.45);
            display: grid;
            place-items: center;
            font-size: 20px;
        }

        .brand-title {
            font-size: 19px;
            font-weight: 700;
        }

        .brand-sub {
            font-size: 12px;
            color: var(--text-muted);
        }

        .header-actions {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .pill-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 999px;
            padding: 6px 14px;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
        }

        .pill-btn.active {
            background: rgba(22, 163, 74, 0.22);
            border-color: rgba(22, 163, 74, 0.75);
            color: #86efac;
        }

        .hidden-auth {
            display: none !important;
        }

        .tag {
            font-size: 12px;
            font-weight: 600;
            color: #fde68a;
            background: rgba(234, 179, 8, 0.12);
            border: 1px solid rgba(234, 179, 8, 0.35);
            padding: 6px 12px;
            border-radius: 999px;
        }

        .wrap {
            max-width: 1060px;
            margin: 24px auto;
            padding: 0 18px 30px;
            transition: max-width 0.25s ease;
        }

        body.phone-preview .wrap {
            max-width: 420px;
        }

        body.phone-preview .quick-grid,
        body.phone-preview .area-grid,
        body.phone-preview .analysis-grid,
        body.phone-preview .satbara-grid,
        body.phone-preview .weather-grid,
        body.phone-preview .two-day-grid {
            grid-template-columns: 1fr;
        }

        body.phone-preview .crop-grid {
            grid-template-columns: repeat(2, 1fr);
        }

        .card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
        }

        .welcome-title {
            font-size: 23px;
            font-weight: 700;
            margin-bottom: 4px;
        }

        .respect-line {
            color: #86efac;
            font-size: 14px;
            font-weight: 600;
            margin-bottom: 14px;
        }

        .quick-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 14px;
        }

        .quick-btn {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 16px;
            color: var(--text-main);
            text-align: left;
            cursor: pointer;
            transition: border-color 0.2s ease, transform 0.2s ease, background 0.2s ease;
        }

        .quick-btn:hover {
            border-color: rgba(22, 163, 74, 0.85);
            background: rgba(22, 163, 74, 0.14);
            transform: translateY(-2px);
        }

        .quick-icon {
            font-size: 24px;
            display: block;
            margin-bottom: 8px;
        }

        .quick-name {
            font-size: 16px;
            font-weight: 700;
            display: block;
            margin-bottom: 4px;
        }

        .quick-desc {
            font-size: 13px;
            color: var(--text-muted);
            display: block;
        }

        .screen {
            display: none;
        }

        .screen.active {
            display: block;
        }

        .top-bar-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 14px;
            flex-wrap: wrap;
        }

        .screen-title {
            font-size: 20px;
            font-weight: 700;
            color: #86efac;
        }

        .back-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 8px 14px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
        }

        .weather-loc-box {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .weather-loc-title {
            font-size: 16px;
            font-weight: 700;
            color: #f8fafc;
        }

        .weather-loc-sub {
            font-size: 13px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        .season-pill {
            background: rgba(56, 189, 248, 0.14);
            border: 1px solid rgba(56, 189, 248, 0.45);
            color: #7dd3fc;
            font-size: 13px;
            font-weight: 700;
            padding: 6px 12px;
            border-radius: 999px;
        }

        .weather-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px;
            margin-bottom: 14px;
        }

        .weather-card {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            text-align: center;
        }

        .weather-lbl {
            font-size: 13px;
            color: var(--text-muted);
        }

        .weather-val {
            font-size: 22px;
            font-weight: 700;
            color: #86efac;
            margin-top: 4px;
        }

        .weather-note {
            font-size: 12px;
            color: var(--text-muted);
            margin-top: 4px;
        }

        .two-day-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 12px;
            margin-bottom: 14px;
        }

        .day-card {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
        }

        .day-title {
            font-size: 15px;
            font-weight: 700;
            color: #fde68a;
            margin-bottom: 6px;
        }

        .day-main {
            font-size: 17px;
            font-weight: 700;
            color: #86efac;
            margin-bottom: 4px;
        }

        .day-sub {
            font-size: 13px;
            color: var(--text-muted);
        }

        .advice-box {
            background: var(--bg-soft);
            border-left: 4px solid #22c55e;
            border-radius: 12px;
            padding: 14px;
            margin-bottom: 12px;
        }

        .advice-head {
            font-size: 15px;
            font-weight: 700;
            color: #fde68a;
            margin-bottom: 6px;
        }

        .advice-text {
            font-size: 14px;
            color: var(--text-main);
        }

        .speak-bar {
            margin-top: 12px;
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .mic-listen-btn {
            background: #2563eb;
            color: #ffffff;
            border: none;
            border-radius: 12px;
            padding: 12px 18px;
            font-size: 15px;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }

        .mic-listen-btn.speaking {
            background: #dc2626;
        }

        /* पीक निवडा स्क्रीन */
        .crop-search-bar {
            display: flex;
            gap: 8px;
            margin-bottom: 14px;
            align-items: center;
        }

        .mic-search-btn {
            background: #d97706;
            color: #fff;
            border: none;
            border-radius: 10px;
            padding: 11px 14px;
            font-size: 15px;
            font-weight: 700;
            cursor: pointer;
            white-space: nowrap;
        }

        .mic-search-btn.listening {
            background: #dc2626;
        }

        .crop-section-label {
            font-size: 14px;
            font-weight: 700;
            color: #fde68a;
            margin: 10px 0 8px;
        }

        .crop-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(128px, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }

        .crop-card {
            background: var(--bg-soft);
            border: 2px solid var(--border);
            border-radius: 14px;
            padding: 12px 8px;
            text-align: center;
            cursor: pointer;
            position: relative;
            transition: transform 0.15s ease, border-color 0.15s ease, background 0.15s ease;
        }

        .crop-card:hover {
            transform: translateY(-2px);
            border-color: rgba(34, 197, 94, 0.7);
        }

        .crop-card.selected {
            border-color: #22c55e;
            background: rgba(22, 163, 74, 0.22);
        }

        .crop-corner-badge {
            position: absolute;
            top: 6px;
            right: 6px;
            width: 24px;
            height: 24px;
            border-radius: 50%;
            background: rgba(12, 19, 29, 0.85);
            border: 1px solid var(--border);
            display: grid;
            place-items: center;
            font-size: 13px;
        }

        .crop-photo-circle {
            width: 58px;
            height: 58px;
            margin: 0 auto 8px;
            border-radius: 50%;
            background: var(--bg-main);
            border: 1px solid var(--border);
            display: grid;
            place-items: center;
            font-size: 32px;
        }

        .crop-name {
            font-size: 15px;
            font-weight: 700;
            color: var(--text-main);
        }

        .crop-tag {
            font-size: 11px;
            color: #86efac;
            margin-top: 2px;
        }

        /* खालचा टास्क बार (Bottom Taskbar) */
        .bottom-taskbar {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: rgba(15, 23, 36, 0.98);
            border-top: 1px solid rgba(159, 176, 199, 0.24);
            padding: 8px 14px;
            z-index: 1500;
            box-shadow: 0 -6px 20px rgba(0, 0, 0, 0.45);
        }

        .taskbar-inner {
            max-width: 1060px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            gap: 10px;
            overflow-x: auto;
        }

        .taskbar-home-btn {
            background: var(--accent);
            color: #ffffff;
            border: none;
            border-radius: 12px;
            padding: 8px 14px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
        }

        .taskbar-crops-strip {
            display: flex;
            align-items: center;
            gap: 8px;
            overflow-x: auto;
            padding-bottom: 2px;
        }

        .taskbar-crop-chip {
            background: var(--bg-soft);
            border: 1px solid rgba(34, 197, 94, 0.6);
            border-radius: 12px;
            padding: 5px 10px;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
            cursor: pointer;
        }

        .taskbar-crop-pic {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background: var(--bg-main);
            display: grid;
            place-items: center;
            font-size: 18px;
        }

        .taskbar-crop-label {
            font-size: 13px;
            font-weight: 700;
            color: #f8fafc;
        }

        .taskbar-empty-hint {
            font-size: 12px;
            color: var(--text-muted);
        }

        /* जमीन मोजणी */
        .satbara-card {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 12px;
        }

        .satbara-head {
            font-size: 15px;
            font-weight: 700;
            color: #fde68a;
            margin-bottom: 10px;
        }

        .satbara-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
            gap: 10px;
            margin-bottom: 10px;
        }

        .gat-lookup-row {
            display: flex;
            gap: 8px;
        }

        .area-picker-box {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 10px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .unit-toggle-group {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 6px;
        }

        .unit-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 7px 10px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
        }

        .unit-btn.active {
            background: rgba(22, 163, 74, 0.25);
            border-color: #22c55e;
            color: #86efac;
        }

        .area-value-row {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
        }

        .search-row {
            display: flex;
            gap: 8px;
            margin-bottom: 12px;
        }

        input, select {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 11px 12px;
            color: var(--text-main);
            font-size: 15px;
            width: 100%;
        }

        .owner-banner {
            background: var(--bg-main);
            border-left: 4px solid var(--accent);
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 14px;
            color: var(--text-muted);
        }

        .owner-banner strong {
            color: #86efac;
        }

        .action-bar {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
            gap: 10px;
            margin-bottom: 14px;
        }

        .btn {
            border: none;
            border-radius: 10px;
            padding: 11px 14px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
        }

        .btn-sm {
            padding: 6px 10px;
            font-size: 12px;
            border-radius: 8px;
        }

        .btn-green {
            background: var(--accent);
            color: #fff;
        }

        .btn-green:hover {
            background: var(--accent-hover);
        }

        .btn-blue {
            background: #2563eb;
            color: #fff;
        }

        .btn-amber {
            background: #d97706;
            color: #fff;
        }

        .btn-danger {
            background: var(--danger);
            color: #fff;
        }

        .btn-muted {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
        }

        #map {
            width: 100%;
            height: 360px;
            border-radius: 14px;
            border: 1px solid var(--border);
            z-index: 1;
        }

        .place-line {
            margin-top: 10px;
            font-size: 13px;
            color: var(--text-muted);
        }

        .area-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
            margin-top: 14px;
        }

        @media (max-width: 720px) {
            .area-grid {
                grid-template-columns: repeat(2, 1fr);
            }
        }

        .area-box {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 12px;
            text-align: center;
        }

        .area-val {
            font-size: 19px;
            font-weight: 700;
            color: #86efac;
        }

        .area-lbl {
            font-size: 13px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        .analysis-panel {
            margin-top: 16px;
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
        }

        .analysis-title {
            font-size: 15px;
            font-weight: 700;
            color: #fde68a;
            margin-bottom: 10px;
        }

        .analysis-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 10px;
        }

        .analysis-item {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 12px;
            font-size: 13px;
            color: var(--text-muted);
        }

        .analysis-item strong {
            display: block;
            color: var(--text-main);
            font-size: 14px;
            margin-top: 2px;
        }

        .sides-box {
            margin-top: 10px;
            font-size: 13px;
            color: var(--text-muted);
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 12px;
        }

        .bottom-actions {
            margin-top: 14px;
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }

        .status-msg {
            margin-top: 10px;
            font-size: 13px;
            color: #86efac;
            min-height: 18px;
        }

        .saved-list {
            margin-top: 16px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        .saved-item {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 13px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

        .saved-actions {
            display: flex;
            gap: 6px;
        }

        .modal-backdrop {
            display: none;
            position: fixed;
            inset: 0;
            background: rgba(0, 0, 0, 0.72);
            z-index: 2000;
            align-items: center;
            justify-content: center;
            padding: 16px;
        }

        .modal-backdrop.open {
            display: flex;
        }

        .modal-card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 20px;
            width: 100%;
            max-width: 380px;
        }

        .modal-card h3 {
            font-size: 18px;
            margin-bottom: 10px;
            color: #86efac;
        }

        .modal-card p {
            font-size: 13px;
            color: var(--text-muted);
            margin-bottom: 12px;
        }

        .modal-actions {
            display: flex;
            gap: 10px;
            margin-top: 14px;
        }

        @media print {
            body {
                background: #ffffff !important;
                color: #111827 !important;
                padding-bottom: 0 !important;
            }
            .header, .back-btn, .search-row, .action-bar, .bottom-actions, .saved-actions, #btn-lookup-gat, .bottom-taskbar {
                display: none !important;
            }
            .card, .satbara-card, .analysis-panel, .area-box, .analysis-item, .sides-box, .owner-banner, .saved-item {
                background: #ffffff !important;
                color: #111827 !important;
                border-color: #d1d5db !important;
                box-shadow: none !important;
            }
            .screen-title, .satbara-head, .analysis-title, .area-val, .owner-banner strong {
                color: #111827 !important;
            }
        }
    </style>
</head>
<body>
    <header class="header">
        <div class="header-inner">
            <div class="brand">
                <div class="logo">🌾</div>
                <div>
                    <div class="brand-title">किसान साथी</div>
                    <div class="brand-sub">शेतकऱ्यांसाठी मुख्य डॅशबोर्ड</div>
                </div>
            </div>
            <div class="header-actions">
                <button class="pill-btn hidden-auth" id="phone-toggle" type="button">फोन व्ह्यू</button>
                <button class="pill-btn" id="auth-btn" type="button">साइन इन</button>
                <div class="tag" id="auth-badge">अतिथी मोड</div>
            </div>
        </div>
    </header>

    <main class="wrap">
        <!-- मुख्य पान -->
        <section class="screen active card" id="home-screen">
            <h1 class="welcome-title">नमस्कार शेतकरी</h1>
            <div class="respect-line">अन्नदात्याच्या कष्टाला मनापासून सलाम.</div>

            <div class="quick-grid">
                <button class="quick-btn" id="btn-open-survey" type="button">
                    <span class="quick-icon">📐</span>
                    <span class="quick-name">जमीन मोजणी</span>
                    <span class="quick-desc">जिल्हा, गाव, गट नोंद, नकाशा व PDF</span>
                </button>

                <button class="quick-btn" id="btn-weather" type="button">
                    <span class="quick-icon">🌦️</span>
                    <span class="quick-name">हवामान</span>
                    <span class="quick-desc">आजचे लोकेशन, ऋतू व सल्ला ऐका</span>
                </button>

                <button class="quick-btn" id="btn-crop" type="button">
                    <span class="quick-icon">🌱</span>
                    <span class="quick-name">पीक निवडा</span>
                    <span class="quick-desc">तुमच्या भागातील पिके चित्रासह निवडा</span>
                </button>

                <button class="quick-btn" id="btn-records" type="button">
                    <span class="quick-icon">📒</span>
                    <span class="quick-name">माझ्या नोंदी</span>
                    <span class="quick-desc">खर्च व कामाची माहिती</span>
                </button>
            </div>
        </section>

        <!-- हवामान स्क्रीन -->
        <section class="screen card" id="weather-screen">
            <div class="top-bar-row">
                <h2 class="screen-title">हवामान</h2>
                <button class="back-btn" id="btn-weather-home" type="button">← मुख्य पान</button>
            </div>

            <div class="weather-loc-box">
                <div>
                    <div class="weather-loc-title" id="w-place-title">सध्याच्या लोकेशनचे आजचे हवामान शोधत आहे...</div>
                    <div class="weather-loc-sub" id="w-coords-sub">लोकेशन परवानगी तपासात आहे.</div>
                </div>
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <span class="season-pill" id="w-season-badge">ऋतू तपासत आहे</span>
                    <button class="btn btn-blue btn-sm" id="btn-w-refresh" type="button">📍 माझी जागा</button>
                </div>
            </div>

            <div class="weather-grid">
                <div class="weather-card">
                    <div class="weather-lbl">आजचे तापमान</div>
                    <div class="weather-val" id="w-temp">—</div>
                    <div class="weather-note" id="w-sky">—</div>
                </div>
                <div class="weather-card">
                    <div class="weather-lbl">आज पावसाची शक्यता</div>
                    <div class="weather-val" id="w-rain">—</div>
                    <div class="weather-note" id="w-precip">—</div>
                </div>
                <div class="weather-card">
                    <div class="weather-lbl">आर्द्रता (दमटपणा)</div>
                    <div class="weather-val" id="w-humidity">—</div>
                    <div class="weather-note">हवेतील ओलावा</div>
                </div>
                <div class="weather-card">
                    <div class="weather-lbl">वाऱ्याचा वेग</div>
                    <div class="weather-val" id="w-wind">—</div>
                    <div class="weather-note">सध्याचा वारा</div>
                </div>
            </div>

            <div class="two-day-grid">
                <div class="day-card">
                    <div class="day-title">दिवस १ — आजची स्थिती</div>
                    <div class="day-main" id="d1-summary">—</div>
                    <div class="day-sub" id="d1-detail">आजचे तापमान व पाऊस स्थिती येथे दिसेल.</div>
                </div>
                <div class="day-card">
                    <div class="day-title">दिवस २ — सलग पुढचा दिवस (२ दिवसांची नोंद)</div>
                    <div class="day-main" id="d2-summary">—</div>
                    <div class="day-sub" id="d2-detail">या जागेची सलग दोन दिवसांची तुलना येथे दिसेल.</div>
                </div>
            </div>

            <div class="advice-box">
                <div class="advice-head" id="w-season-title">ऋतूनुसार सल्ला</div>
                <div class="advice-text" id="w-season-advice">लाईव्ह लोकेशन आल्यावर या ठिकाणचा सल्ला येथे दिसेल.</div>
            </div>

            <div class="advice-box" style="border-left-color: #38bdf8;">
                <div class="advice-head">शेती कामाचा सल्ला</div>
                <div class="advice-text" id="w-work-advice">फवारणी व कामाची स्थिती लोकेशननंतर दिसेल.</div>
            </div>

            <div class="speak-bar">
                <button class="mic-listen-btn" id="btn-speak-weather" type="button">
                    <span>🎤🔊</span>
                    <span id="speak-weather-label">सल्ला वाचून ऐका</span>
                </button>
                <span style="font-size:13px; color:var(--text-muted);">वाचता येत नसल्यास हे बटण दाबून सल्ला ऐका.</span>
            </div>

            <div class="status-msg" id="w-status-msg"></div>
        </section>

        <!-- पीक निवडा स्क्रीन -->
        <section class="screen card" id="crop-screen">
            <div class="top-bar-row">
                <h2 class="screen-title">पीक निवडा</h2>
                <button class="back-btn" id="btn-crop-home" type="button">← मुख्य पान</button>
            </div>

            <div class="weather-loc-box">
                <div>
                    <div class="weather-loc-title" id="crop-loc-title">तुमच्या भागातील पिके शोधत आहे...</div>
                    <div class="weather-loc-sub" id="crop-loc-sub">GPS लोकेशननुसार तुमच्या परिसरात होणारी पिके वर दिसतील.</div>
                </div>
                <button class="btn btn-blue btn-sm" id="btn-crop-refresh-loc" type="button">📍 माझा भाग</button>
            </div>

            <div class="crop-search-bar">
                <input type="text" id="crop-search-input" placeholder="पीक शोधा (उदा. द्राक्ष, कोबी, कांदा...)">
                <button class="mic-search-btn" id="btn-crop-voice-search" type="button">🎤 बोला</button>
            </div>

            <div class="status-msg" id="crop-voice-status"></div>

            <div class="crop-section-label" id="crop-grid-heading">तुमच्या भागातील व सर्व पिके (चित्रावर दाबून निवडा)</div>
            <div class="crop-grid" id="crop-grid"></div>
        </section>

        <!-- जमीन मोजणी स्क्रीन -->
        <section class="screen card" id="survey-screen">
            <div class="top-bar-row">
                <h2 class="screen-title">सोपी जमीन मोजणी व नोंद</h2>
                <button class="back-btn" id="btn-go-home" type="button">← मुख्य पान</button>
            </div>

            <div class="satbara-card">
                <div class="satbara-head">१. जिल्हा, गाव व गट माहिती (स्व-नोंद)</div>
                <div class="satbara-grid">
                    <input type="text" id="district-name" placeholder="जिल्हा">
                    <input type="text" id="taluka-name" placeholder="तालुका">
                    <input type="text" id="village-name" placeholder="गाव">
                    <div class="gat-lookup-row">
                        <input type="text" id="gat-number" placeholder="गट / सर्वे नंबर">
                        <button class="btn btn-blue" id="btn-lookup-gat" type="button">शोधा</button>
                    </div>
                </div>

                <div class="satbara-grid">
                    <input type="text" id="owner-name" placeholder="नोंदीतील नाव">

                    <select id="tenure-type">
                        <option value="भोगवटादार वर्ग-१">भोगवटादार वर्ग-१</option>
                        <option value="भोगवटादार वर्ग-२">भोगवटादार वर्ग-२</option>
                        <option value="इतर नोंद">इतर नोंद</option>
                    </select>

                    <div class="area-picker-box">
                        <div class="unit-toggle-group">
                            <button type="button" class="unit-btn active" id="unit-acre-btn" data-unit="एकर">एकर</button>
                            <button type="button" class="unit-btn" id="unit-bigha-btn" data-unit="बिघा">बिघा</button>
                        </div>
                        <div class="area-value-row">
                            <select id="area-preset-select">
                                <option value="">प्रमाण निवडा</option>
                                <option value="1">१</option>
                                <option value="2">२</option>
                                <option value="3">३</option>
                                <option value="4">४</option>
                                <option value="5">५</option>
                                <option value="6">६</option>
                            </select>
                            <input type="text" id="satbara-area-text" placeholder="नोंदीतील क्षेत्र">
                        </div>
                    </div>

                    <input type="text" id="crop-note" placeholder="पीक / शिवार">
                </div>

                <div class="owner-banner" id="gat-owner-banner">
                    जिल्हा, तालुका, गाव व गट नंबर भरून नकाशावर जमीन मोजा.
                </div>
            </div>

            <div class="search-row">
                <input type="text" id="search-place-input" placeholder="नकाशावर गाव किंवा भाग शोधा">
                <button class="btn btn-muted" id="btn-search-place" type="button">🔍 शोधा</button>
            </div>

            <div class="action-bar">
                <button class="btn btn-blue" id="btn-locate" type="button">📍 माझी जागा</button>
                <button class="btn btn-amber" id="btn-auto-walk" type="button">🚶 चालत मोजा</button>
                <button class="btn btn-green" id="btn-add-center" type="button">➕ बिंदू जोडा</button>
                <button class="btn btn-muted" id="btn-undo" type="button">↩️ मागील बिंदू</button>
                <button class="btn btn-muted" id="btn-clear" type="button">🗑️ पुसा</button>
            </div>

            <div id="map"></div>
            <div class="place-line" id="gps-status">
                नकाशावर क्लिक करा किंवा "चालत मोजा" दाबून शेताच्या कडेने फिरा.
            </div>

            <div class="area-grid">
                <div class="area-box">
                    <div class="area-val" id="out-acres">0.00</div>
                    <div class="area-lbl">एकर</div>
                </div>
                <div class="area-box">
                    <div class="area-val" id="out-gunthas">0.0</div>
                    <div class="area-lbl">गुंठे</div>
                </div>
                <div class="area-box">
                    <div class="area-val" id="out-hectares">0.00</div>
                    <div class="area-lbl">हेक्टर</div>
                </div>
                <div class="area-box">
                    <div class="area-val" id="out-sqm">0</div>
                    <div class="area-lbl">चौ. मीटर</div>
                </div>
            </div>

            <div class="analysis-panel">
                <div class="analysis-title">मोजणीचा ताळेबंद (स्व-मोजणी माहिती)</div>
                <div class="analysis-grid">
                    <div class="analysis-item">
                        गट व नाव नोंद
                        <strong id="ana-owner">—</strong>
                    </div>
                    <div class="analysis-item">
                        जिल्हा / गाव
                        <strong id="ana-location">—</strong>
                    </div>
                    <div class="analysis-item">
                        बिंदू व परिमिती
                        <strong id="ana-points">० बिंदू • ० मी.</strong>
                    </div>
                    <div class="analysis-item">
                        आकार व नोंदी
                        <strong id="ana-shape">— • ० नोंदी</strong>
                    </div>
                </div>
                <div class="sides-box" id="ana-sides">
                    बाजूंचे अंतर: बिंदू जोडल्यावर प्रत्येक बाजूची लांबी येथे दिसेल.
                </div>
            </div>

            <div class="bottom-actions">
                <button class="btn btn-green" id="btn-save-survey" type="button">💾 नोंद साठवा</button>
                <button class="btn btn-blue" id="btn-export-pdf" type="button">📄 मोजणी PDF काढा</button>
            </div>

            <div class="status-msg" id="survey-msg"></div>
            <div class="saved-list" id="saved-surveys"></div>
        </section>
    </main>

    <!-- खालचा टास्क बार -->
    <nav class="bottom-taskbar" aria-label="मुख्य व निवडलेली पिके">
        <div class="taskbar-inner">
            <button class="taskbar-home-btn" id="taskbar-home-btn" type="button">
                <span>🏠</span>
                <span>मुख्य पान</span>
            </button>
            <div class="taskbar-crops-strip" id="taskbar-crops-strip">
                <span class="taskbar-empty-hint">निवडलेली पिके येथे चित्रासह दिसतील</span>
            </div>
        </div>
    </nav>

    <div class="modal-backdrop" id="auth-modal">
        <div class="modal-card">
            <h3>साइन इन</h3>
            <p>साइन इन केल्यानंतर फोन व्ह्यू पर्याय दिसेल.</p>
            <input type="text" id="username-input" placeholder="नाव टाका">
            <div class="modal-actions">
                <button class="btn btn-green" id="btn-confirm-login" type="button">साइन इन</button>
                <button class="btn btn-muted" id="btn-cancel-login" type="button">रद्द करा</button>
            </div>
        </div>
    </div>

    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script>
        (function () {
            let map = null;
            let points = [];
            let markersLayer = null;
            let polygonLayer = null;
            let currentCenter = [19.7515, 75.7139];
            let isSignedIn = false;
            let cachedSurveys = [];
            let watchId = null;
            let isAutoWalking = false;
            let selectedAreaUnit = "एकर";
            let isSpeakingWeather = false;

            const ALL_CROPS = [
                { id: "grapes", name: "द्राक्ष", icon: "🍇", keywords: "द्राक्ष द्राक्षे grapes draksha", regions: ["दिंडोरी", "नाशिक", "निफाड", "सांगली", "तासगाव", "सोलापूर", "पुणे", "बारामती", "इंदापूर"] },
                { id: "onion", name: "कांदा", icon: "🧅", keywords: "कांदा कांदे onion kanda", regions: ["दिंडोरी", "नाशिक", "निफाड", "चांदवड", "येवला", "अहमदनगर", "पुणे", "सोलापूर"] },
                { id: "tomato", name: "टोमॅटो", icon: "🍅", keywords: "टोमॅटो टमाटर tomato", regions: ["दिंडोरी", "नाशिक", "जुन्नर", "पुणे", "अहमदनगर", "सातारा"] },
                { id: "cabbage", name: "कोबी", icon: "🥬", keywords: "कोबी पत्ता कोबी cabbage kobi", regions: ["दिंडोरी", "नाशिक", "पुणे", "सातारा", "अहमदनगर"] },
                { id: "cauliflower", name: "फ्लॉवर", icon: "🥦", keywords: "फ्लॉवर फुलकोबी cauliflower flower", regions: ["दिंडोरी", "नाशिक", "पुणे", "सातारा", "कोल्हापूर"] },
                { id: "sugarcane", name: "ऊस", icon: "🎋", keywords: "ऊस उस sugarcane oos", regions: ["कोल्हापूर", "सांगली", "सातारा", "पुणे", "सोलापूर", "अहमदनगर", "नाशिक", "दिंडोरी"] },
                { id: "soybean", name: "सोयाबीन", icon: "🫘", keywords: "सोयाबीन soybean soyabean", regions: ["लातूर", "नांदेड", "परभणी", "अकोला", "अमरावती", "यवतमाळ", "बुलढाणा", "नाशिक", "दिंडोरी"] },
                { id: "wheat", name: "गहू", icon: "🌾", keywords: "गहू गहु wheat gahu", regions: ["नाशिक", "दिंडोरी", "अहमदनगर", "पुणे", "जळगाव", "नागपूर", "अकोला"] },
                { id: "gram", name: "हरभरा", icon: "🫛", keywords: "हरभरा चणा gram chana harbhara", regions: ["अहमदनगर", "सोलापूर", "लातूर", "अकोला", "अमरावती", "नाशिक", "दिंडोरी"] },
                { id: "maize", name: "मका", icon: "🌽", keywords: "मका मक्का maize corn maka", regions: ["नाशिक", "दिंडोरी", "जळगाव", "औरंगाबाद", "छत्रपती संभाजीनगर", "अहमदनगर"] },
                { id: "cotton", name: "कापूस", icon: "☁️", keywords: "कापूस कापुस cotton kapus", regions: ["जळगाव", "धुळे", "अकोला", "अमरावती", "यवतमाळ", "नागपूर", "वर्धा", "जालना", "परभणी"] },
                { id: "pomegranate", name: "डाळिंब", icon: "🍎", keywords: "डाळिंब डाळिंबे pomegranate dalimb", regions: ["सोलापूर", "सांगोला", "नाशिक", "अहमदनगर", "पुणे", "सांगली"] },
                { id: "banana", name: "केळी", icon: "🍌", keywords: "केळी केळे banana keli", regions: ["जळगाव", "रावेर", "नांदेड", "सोलापूर", "कोल्हापूर"] },
                { id: "mango", name: "आंबा", icon: "🥭", keywords: "आंबा आंबे हापूस केशर mango amba", regions: ["रत्नागिरी", "सिंधुदुर्ग", "रायगड", "नाशिक", "औरंगाबाद", "पालघर"] },
                { id: "orange", name: "संत्रा", icon: "🍊", keywords: "संत्रा संत्री मोसंबी orange santra", regions: ["नागपूर", "अमरावती", "वर्धा", "जालना", "औरंगाबाद"] },
                { id: "chilli", name: "मिरची", icon: "🌶️", keywords: "मिरची मिरच्या chilli mirchi", regions: ["नंदुरबार", "धुळे", "जळगाव", "नाशिक", "दिंडोरी", "कोल्हापूर", "सांगली"] },
                { id: "brinjal", name: "वांगी", icon: "🍆", keywords: "वांगी वांगे brinjal vangi", regions: ["नाशिक", "दिंडोरी", "पुणे", "अहमदनगर", "सोलापूर", "जळगाव"] },
                { id: "potato", name: "बटाटा", icon: "🥔", keywords: "बटाटा बटाटे potato batata", regions: ["पुणे", "आंबेगाव", "खेड", "सातारा", "नाशिक"] },
                { id: "groundnut", name: "भुईमूग", icon: "🥜", keywords: "भुईमूग शेंगदाणा groundnut bhuimug", regions: ["कोल्हापूर", "सांगली", "सातारा", "धुळे", "जळगाव", "नाशिक", "दिंडोरी"] },
                { id: "turmeric", name: "हळद", icon: "🟡", keywords: "हळद turmeric halad", regions: ["सांगली", "हिंगोली", "नांदेड", "सातारा", "वाशिम"] },
                { id: "ginger", name: "आले", icon: "🫚", keywords: "आले अद्रक ginger ale", regions: ["सातारा", "औरंगाबाद", "जालना", "पुणे", "नाशिक"] },
                { id: "jowar", name: "ज्वारी", icon: "🌿", keywords: "ज्वारी jowar jwari", regions: ["सोलापूर", "अहमदनगर", "पुणे", "बीड", "उस्मानाबाद", "धाराशिव", "सांगली"] },
                { id: "bajra", name: "बाजरी", icon: "🌱", keywords: "बाजरी bajra bajri", regions: ["नाशिक", "दिंडोरी", "अहमदनगर", "धुळे", "जळगाव", "पुणे"] },
                { id: "rice", name: "भात (तांदूळ)", icon: "🍚", keywords: "भात तांदूळ rice bhat", regions: ["ठाणे", "पालघर", "रायगड", "रत्नागिरी", "सिंधुदुर्ग", "कोल्हापूर", "गोंदिया", "भंडारा", "इगतपुरी", "दिंडोरी"] },
                { id: "watermelon", name: "कलिंगड", icon: "🍉", keywords: "कलिंगड टरबूज watermelon kalingad", regions: ["नाशिक", "अहमदनगर", "सोलापूर", "पुणे", "जळगाव"] },
                { id: "okra", name: "भेंडी", icon: "🥒", keywords: "भेंडी okra bhendi", regions: ["नाशिक", "दिंडोरी", "पुणे", "ठाणे", "अहमदनगर"] }
            ];

            let selectedCropIds = [];
            let detectedRegionText = "";

            function loadSavedCrops() {
                try {
                    const raw = localStorage.getItem("kisan_selected_crops");
                    if (raw) {
                        const arr = JSON.parse(raw);
                        if (Array.isArray(arr)) {
                            selectedCropIds = arr;
                        }
                    }
                } catch (e) {}
                renderBottomTaskbar();
            }

            function persistSelectedCrops() {
                try {
                    localStorage.setItem("kisan_selected_crops", JSON.stringify(selectedCropIds));
                } catch (e) {}
            }

            function toggleCropSelection(cropId) {
                const idx = selectedCropIds.indexOf(cropId);
                if (idx >= 0) {
                    selectedCropIds.splice(idx, 1);
                } else {
                    selectedCropIds.push(cropId);
                }
                persistSelectedCrops();
                renderCropGrid();
                renderBottomTaskbar();
            }

            function renderBottomTaskbar() {
                const strip = document.getElementById("taskbar-crops-strip");
                if (!strip) return;
                strip.innerHTML = "";

                if (selectedCropIds.length === 0) {
                    const hint = document.createElement("span");
                    hint.className = "taskbar-empty-hint";
                    hint.innerText = "निवडलेली पिके येथे चित्रासह दिसतील";
                    strip.appendChild(hint);
                    return;
                }

                selectedCropIds.forEach(id => {
                    const crop = ALL_CROPS.find(c => c.id === id);
                    if (!crop) return;

                    const chip = document.createElement("button");
                    chip.type = "button";
                    chip.className = "taskbar-crop-chip";
                    chip.title = crop.name + " (काढण्यासाठी दाबा)";

                    const pic = document.createElement("span");
                    pic.className = "taskbar-crop-pic";
                    pic.innerText = crop.icon;

                    const lbl = document.createElement("span");
                    lbl.className = "taskbar-crop-label";
                    lbl.innerText = crop.name;

                    chip.appendChild(pic);
                    chip.appendChild(lbl);
                    chip.addEventListener("click", function () {
                        openCropPicker();
                    });
                    strip.appendChild(chip);
                });
            }

            function isRegionalCrop(crop, regionStr) {
                if (!regionStr) return false;
                const low = regionStr.toLowerCase();
                return crop.regions.some(r => low.includes(r.toLowerCase()));
            }

            function renderCropGrid() {
                const grid = document.getElementById("crop-grid");
                if (!grid) return;
                const q = (document.getElementById("crop-search-input").value || "").trim().toLowerCase();

                let filtered = ALL_CROPS.filter(c => {
                    if (!q) return true;
                    return c.name.toLowerCase().includes(q) || c.keywords.toLowerCase().includes(q);
                });

                filtered.sort((a, b) => {
                    const aReg = isRegionalCrop(a, detectedRegionText) ? 1 : 0;
                    const bReg = isRegionalCrop(b, detectedRegionText) ? 1 : 0;
                    return bReg - aReg;
                });

                grid.innerHTML = "";
                if (filtered.length === 0) {
                    grid.innerHTML = "<div style='color:var(--text-muted); font-size:14px;'>हे पीक सापडले नाही; दुसरे नाव टाकून पहा.</div>";
                    return;
                }

                filtered.forEach(crop => {
                    const isSel = selectedCropIds.includes(crop.id);
                    const isLocal = isRegionalCrop(crop, detectedRegionText);

                    const card = document.createElement("div");
                    card.className = "crop-card" + (isSel ? " selected" : "");

                    const corner = document.createElement("div");
                    corner.className = "crop-corner-badge";
                    corner.innerText = isSel ? "✅" : crop.icon;

                    const photo = document.createElement("div");
                    photo.className = "crop-photo-circle";
                    photo.innerText = crop.icon;

                    const nameEl = document.createElement("div");
                    nameEl.className = "crop-name";
                    nameEl.innerText = crop.name;

                    card.appendChild(corner);
                    card.appendChild(photo);
                    card.appendChild(nameEl);

                    if (isLocal) {
                        const tag = document.createElement("div");
                        tag.className = "crop-tag";
                        tag.innerText = "तुमच्या भागातील";
                        card.appendChild(tag);
                    }

                    card.addEventListener("click", function () {
                        toggleCropSelection(crop.id);
                    });

                    grid.appendChild(card);
                });
            }

            function detectCropRegionByGps() {
                const titleEl = document.getElementById("crop-loc-title");
                const subEl = document.getElementById("crop-loc-sub");

                if (!navigator.geolocation) {
                    titleEl.innerText = "सर्व पिकांची यादी";
                    subEl.innerText = "खालील चित्रांवरून तुमच्या शेतातील पीक निवडा.";
                    renderCropGrid();
                    return;
                }

                titleEl.innerText = "तुमच्या भागाचे लोकेशन घेत आहे...";
                navigator.geolocation.getCurrentPosition(
                    async function (pos) {
                        const lat = pos.coords.latitude;
                        const lng = pos.coords.longitude;
                        try {
                            const geoUrl = "https://nominatim.openstreetmap.org/reverse?format=json&lat=" + lat + "&lon=" + lng + "&accept-language=mr";
                            const res = await fetch(geoUrl);
                            if (res.ok) {
                                const data = await res.json();
                                const addr = data.address || {};
                                const v = addr.village || addr.town || addr.suburb || addr.city || "";
                                const t = addr.county || "";
                                const d = addr.state_district || "";
                                detectedRegionText = [v, t, d].filter(Boolean).join(", ");
                                if (detectedRegionText) {
                                    titleEl.innerText = "तुमचा भाग: " + detectedRegionText;
                                    subEl.innerText = "या परिसरात होणारी प्रमुख पिके वर दाखवली आहेत.";
                                } else {
                                    titleEl.innerText = "तुमच्या परिसरातील पिके";
                                }
                            }
                        } catch (e) {
                            titleEl.innerText = "सर्व पिकांची यादी";
                        }
                        renderCropGrid();
                    },
                    function () {
                        titleEl.innerText = "सर्व पिकांची यादी";
                        subEl.innerText = "खालील चित्रांवरून तुमच्या शेतातील पीक निवडा.";
                        renderCropGrid();
                    },
                    { enableHighAccuracy: true, timeout: 9000, maximumAge: 60000 }
                );
            }

            function startCropVoiceSearch() {
                const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
                const statusEl = document.getElementById("crop-voice-status");
                const btn = document.getElementById("btn-crop-voice-search");

                if (!SpeechRec) {
                    statusEl.innerText = "या ब्राउझरमध्ये बोलून शोधण्याची सुविधा नाही; वर नाव टाईप करा.";
                    return;
                }

                const recognition = new SpeechRec();
                recognition.lang = "mr-IN";
                recognition.interimResults = false;
                recognition.maxAlternatives = 1;

                btn.classList.add("listening");
                btn.innerText = "🎙️ ऐकत आहे...";
                statusEl.innerText = "पिकाचे नाव बोला (उदा. द्राक्ष, कांदा, कोबी)...";

                recognition.onresult = function (event) {
                    const spoken = (event.results[0][0].transcript || "").trim();
                    document.getElementById("crop-search-input").value = spoken;
                    statusEl.innerText = "ऐकलेले नाव: " + spoken;
                    renderCropGrid();
                };

                recognition.onerror = function () {
                    statusEl.innerText = "आवाज स्पष्ट ऐकू आला नाही; पुन्हा प्रयत्न करा.";
                };

                recognition.onend = function () {
                    btn.classList.remove("listening");
                    btn.innerText = "🎤 बोला";
                };

                recognition.start();
            }

            function stopWeatherSpeech() {
                if ("speechSynthesis" in window) {
                    window.speechSynthesis.cancel();
                }
                isSpeakingWeather = false;
                const btn = document.getElementById("btn-speak-weather");
                const lbl = document.getElementById("speak-weather-label");
                if (btn) btn.classList.remove("speaking");
                if (lbl) lbl.innerText = "सल्ला वाचून ऐका";
            }

            function toggleSpeakWeatherAdvice() {
                const statusEl = document.getElementById("w-status-msg");
                if (!("speechSynthesis" in window)) {
                    statusEl.innerText = "या डिव्हाइसवर आवाज वाचून दाखवण्याची सुविधा उपलब्ध नाही.";
                    return;
                }

                if (isSpeakingWeather) {
                    stopWeatherSpeech();
                    return;
                }

                const place = document.getElementById("w-place-title").innerText;
                const temp = document.getElementById("w-temp").innerText;
                const sky = document.getElementById("w-sky").innerText;
                const rain = document.getElementById("w-rain").innerText;
                const seasonAdvice = document.getElementById("w-season-advice").innerText;
                const workAdvice = document.getElementById("w-work-advice").innerText;

                const fullText =
                    place + " येथील आजचे हवामान. " +
                    "तापमान " + temp + ", वातावरण " + sky + ". " +
                    "पावसाची शक्यता " + rain + ". " +
                    seasonAdvice + " " +
                    workAdvice;

                window.speechSynthesis.cancel();
                const utter = new SpeechSynthesisUtterance(fullText);
                utter.lang = "mr-IN";
                utter.rate = 0.92;

                isSpeakingWeather = true;
                document.getElementById("btn-speak-weather").classList.add("speaking");
                document.getElementById("speak-weather-label").innerText = "थांबवा";

                utter.onend = function () {
                    stopWeatherSpeech();
                };
                utter.onerror = function () {
                    stopWeatherSpeech();
                    statusEl.innerText = "आवाज सुरू करताना अडचण आली.";
                };

                window.speechSynthesis.speak(utter);
            }

            function escapeHtml(str) {
                return String(str)
                    .replace(/&/g, "&amp;")
                    .replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;")
                    .replace(/"/g, "&quot;");
            }

            function getCurrentSeasonInfo() {
                const month = new Date().getMonth() + 1;
                if (month >= 6 && month <= 10) {
                    return {
                        name: "पावसाळा (मॉन्सून)",
                        badge: "ऋतू: पावसाळा",
                        advice: "पावसाळी हंगामात शेतात पाण्याचा निचरा मोकळा ठेवा आणि पिकांची नियमित पाहणी करा."
                    };
                }
                if (month >= 3 && month <= 5) {
                    return {
                        name: "उन्हाळा",
                        badge: "ऋतू: उन्हाळा",
                        advice: "उन्हाळ्यात दुपारचे कडक ऊन टाळून सकाळी किंवा संध्याकाळीच पाणी व मशागतीची कामे करा."
                    };
                }
                return {
                    name: "हिवाळा",
                    badge: "ऋतू: हिवाळा",
                    advice: "हिवाळ्यात सकाळी थंडी व दव राहते; पिकांच्या मुळाशी आवश्यक तेवढाच ओलावा ठेवा."
                };
            }

            function weatherCodeToMarathi(code) {
                if (code === 0) return "स्वच्छ आकाश";
                if (code === 1 || code === 2) return "आंशिक ढगाळ";
                if (code === 3) return "ढगाळ वातावरण";
                if (code === 45 || code === 48) return "धुके / दव";
                if (code >= 51 && code <= 67) return "रिमझिम / पाऊस";
                if (code >= 71 && code <= 77) return "थंड हवामान";
                if (code >= 80 && code <= 82) return "पावसाच्या सरी";
                if (code >= 95) return "विजांचा कडकडाट व पाऊस";
                return "सर्वसाधारण हवामान";
            }

            function hideAllScreens() {
                stopAutoWalk();
                stopWeatherSpeech();
                document.getElementById("home-screen").classList.remove("active");
                document.getElementById("weather-screen").classList.remove("active");
                document.getElementById("crop-screen").classList.remove("active");
                document.getElementById("survey-screen").classList.remove("active");
            }

            function goHome() {
                hideAllScreens();
                document.getElementById("home-screen").classList.add("active");
                window.scrollTo({ top: 0, behavior: "smooth" });
            }

            function openWeather() {
                hideAllScreens();
                document.getElementById("weather-screen").classList.add("active");
                fetchLiveLocationWeather();
            }

            function openCropPicker() {
                hideAllScreens();
                document.getElementById("crop-screen").classList.add("active");
                renderCropGrid();
                detectCropRegionByGps();
            }

            function fetchLiveLocationWeather() {
                const season = getCurrentSeasonInfo();
                document.getElementById("w-season-badge").innerText = season.badge;
                document.getElementById("w-season-title").innerText = "ऋतूनुसार सल्ला (" + season.name + ")";
                document.getElementById("w-season-advice").innerText = season.advice;

                const titleEl = document.getElementById("w-place-title");
                const subEl = document.getElementById("w-coords-sub");
                const statusEl = document.getElementById("w-status-msg");

                if (!navigator.geolocation) {
                    titleEl.innerText = "लोकेशन उपलब्ध नाही";
                    subEl.innerText = "या डिव्हाइसवर GPS लोकेशन समर्थित नाही.";
                    statusEl.innerText = "";
                    return;
                }

                titleEl.innerText = "लाईव्ह लोकेशन घेत आहे...";
                subEl.innerText = "कृपया लोकेशन परवानगी (Allow) द्या.";
                statusEl.innerText = "";

                navigator.geolocation.getCurrentPosition(
                    async function (pos) {
                        const lat = pos.coords.latitude;
                        const lng = pos.coords.longitude;
                        subEl.innerText = "सध्याचे लोकेशन: " + lat.toFixed(5) + ", " + lng.toFixed(5);

                        let placeLabel = "सध्याची जागा";
                        try {
                            const geoUrl = "https://nominatim.openstreetmap.org/reverse?format=json&lat=" + lat + "&lon=" + lng + "&accept-language=mr";
                            const geoRes = await fetch(geoUrl);
                            if (geoRes.ok) {
                                const geoData = await geoRes.json();
                                const addr = geoData.address || {};
                                const v = addr.village || addr.town || addr.suburb || addr.city || "";
                                const t = addr.county || "";
                                const d = addr.state_district || "";
                                const parts = [v, t, d].filter(Boolean);
                                if (parts.length > 0) {
                                    placeLabel = parts.join(", ");
                                    detectedRegionText = placeLabel;
                                }
                            }
                        } catch (e) {}

                        titleEl.innerText = placeLabel;

                        try {
                            const wUrl = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lng +
                                "&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m" +
                                "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code" +
                                "&forecast_days=2&timezone=auto";
                            const wRes = await fetch(wUrl);
                            if (!wRes.ok) {
                                throw new Error("weather fetch failed");
                            }
                            const wData = await wRes.json();
                            const cur = wData.current || {};
                            const daily = wData.daily || {};

                            const dMax = Array.isArray(daily.temperature_2m_max) ? daily.temperature_2m_max : [];
                            const dMin = Array.isArray(daily.temperature_2m_min) ? daily.temperature_2m_min : [];
                            const dRain = Array.isArray(daily.precipitation_probability_max) ? daily.precipitation_probability_max : [];
                            const dCode = Array.isArray(daily.weather_code) ? daily.weather_code : [];

                            const tempNow = typeof cur.temperature_2m === "number" ? cur.temperature_2m.toFixed(1) + "°C" : "—";
                            const hum = typeof cur.relative_humidity_2m === "number" ? cur.relative_humidity_2m + "%" : "—";
                            const wind = typeof cur.wind_speed_10m === "number" ? cur.wind_speed_10m.toFixed(1) + " किमी/ता" : "—";
                            const precip = typeof cur.precipitation === "number" ? "सध्याचा पाऊस: " + cur.precipitation + " मिमी" : "पावसाची नोंद नाही";
                            const todayRainProb = typeof dRain[0] === "number" ? dRain[0] + "%" : "—";
                            const skyText = weatherCodeToMarathi(cur.weather_code);

                            document.getElementById("w-temp").innerText = tempNow;
                            document.getElementById("w-sky").innerText = skyText;
                            document.getElementById("w-rain").innerText = todayRainProb;
                            document.getElementById("w-precip").innerText = precip;
                            document.getElementById("w-humidity").innerText = hum;
                            document.getElementById("w-wind").innerText = wind;

                            const day1Max = typeof dMax[0] === "number" ? dMax[0].toFixed(1) + "°C" : "—";
                            const day1Min = typeof dMin[0] === "number" ? dMin[0].toFixed(1) + "°C" : "—";
                            const day1Sky = weatherCodeToMarathi(dCode[0]);
                            document.getElementById("d1-summary").innerText = "सध्या " + tempNow + " • " + day1Sky;
                            document.getElementById("d1-detail").innerText =
                                "आजचे किमान " + day1Min + " ते कमाल " + day1Max + " • पावसाची शक्यता " + todayRainProb;

                            const day2Max = typeof dMax[1] === "number" ? dMax[1].toFixed(1) + "°C" : "—";
                            const day2Min = typeof dMin[1] === "number" ? dMin[1].toFixed(1) + "°C" : "—";
                            const day2Rain = typeof dRain[1] === "number" ? dRain[1] + "%" : "—";
                            const day2Sky = weatherCodeToMarathi(dCode[1]);
                            document.getElementById("d2-summary").innerText = day2Min + " – " + day2Max + " • " + day2Sky;
                            document.getElementById("d2-detail").innerText =
                                "सलग दुसऱ्या दिवसाची स्थिती • पावसाची शक्यता " + day2Rain;

                            const windNum = typeof cur.wind_speed_10m === "number" ? cur.wind_speed_10m : 0;
                            const rainNum = typeof dRain[0] === "number" ? dRain[0] : 0;
                            if (rainNum >= 50 || windNum >= 25) {
                                document.getElementById("w-work-advice").innerText =
                                    "आज पावसाची शक्यता किंवा वाऱ्याचा वेग जास्त आहे; फवारणी टाळा आणि पिकांचे संरक्षण करा.";
                            } else {
                                document.getElementById("w-work-advice").innerText =
                                    "आज या लोकेशनवर वारा व पावसाची स्थिती कामासाठी अनुकूल आहे; गरजेनुसार शेतीची कामे करा.";
                            }
                            statusEl.innerText = "आजचे हवामान अपडेट केले आहे. ऐकण्यासाठी खालील बटण दाबा.";
                        } catch (e) {
                            statusEl.innerText = "हवामानाची माहिती आणता आली नाही; इंटरनेट तपासा.";
                        }
                    },
                    function () {
                        titleEl.innerText = "लोकेशन मिळाले नाही";
                        subEl.innerText = "फोनचे GPS/लोकेशन चालू करून परवानगी द्या.";
                        statusEl.innerText = "";
                    },
                    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
                );
            }

            function setAreaUnit(unit) {
                selectedAreaUnit = unit === "बिघा" ? "बिघा" : "एकर";
                document.getElementById("unit-acre-btn").classList.toggle("active", selectedAreaUnit === "एकर");
                document.getElementById("unit-bigha-btn").classList.toggle("active", selectedAreaUnit === "बिघा");

                const preset = document.getElementById("area-preset-select").value.trim();
                const currentText = document.getElementById("satbara-area-text").value.trim();
                if (preset) {
                    document.getElementById("satbara-area-text").value = preset + " " + selectedAreaUnit;
                } else if (currentText) {
                    const numMatch = currentText.match(/[\d.]+/);
                    if (numMatch) {
                        document.getElementById("satbara-area-text").value = numMatch[0] + " " + selectedAreaUnit;
                    }
                }
                refreshSatbaraDisplay();
            }

            function onPresetAreaChange() {
                const preset = document.getElementById("area-preset-select").value.trim();
                if (preset) {
                    document.getElementById("satbara-area-text").value = preset + " " + selectedAreaUnit;
                }
                refreshSatbaraDisplay();
            }

            function getCombinedPlaceText() {
                const d = document.getElementById("district-name").value.trim();
                const t = document.getElementById("taluka-name").value.trim();
                const v = document.getElementById("village-name").value.trim();
                const crop = document.getElementById("crop-note").value.trim();
                return [v, t, d, crop].filter(Boolean).join(", ");
            }

            function refreshSatbaraDisplay() {
                const d = document.getElementById("district-name").value.trim();
                const t = document.getElementById("taluka-name").value.trim();
                const v = document.getElementById("village-name").value.trim();
                const gat = document.getElementById("gat-number").value.trim();
                const owner = document.getElementById("owner-name").value.trim();
                const tenure = document.getElementById("tenure-type").value.trim();
                const satArea = document.getElementById("satbara-area-text").value.trim();

                const gatLabel = gat ? "गट/सर्वे " + gat : "गट नोंद नाही";
                const ownerLabel = owner ? owner : "नाव नोंद नाही";
                const locText = [v, t, d].filter(Boolean).join(" • ") || "गाव/तालुका नोंद नाही";
                const extra = [tenure, satArea ? "नोंद क्षेत्र: " + satArea : ""].filter(Boolean).join(" • ");

                document.getElementById("gat-owner-banner").innerHTML =
                    "<strong>" + escapeHtml(gatLabel) + "</strong> • <strong>" + escapeHtml(ownerLabel) + "</strong> • " +
                    escapeHtml(locText) + (extra ? " • " + escapeHtml(extra) : "");

                document.getElementById("ana-owner").innerText =
                    gat ? gatLabel + " (" + ownerLabel + ")" : ownerLabel;

                document.getElementById("ana-location").innerText = locText;
            }

            function lookupGatInMap() {
                const gat = document.getElementById("gat-number").value.trim();
                if (!gat) {
                    refreshSatbaraDisplay();
                    document.getElementById("survey-msg").innerText = "कृपया गट किंवा सर्वे नंबर टाका.";
                    return;
                }

                const matched = cachedSurveys.find(
                    s => String(s.gat_number || "").trim().toLowerCase() === gat.toLowerCase()
                );

                if (matched) {
                    if (matched.district_name && !document.getElementById("district-name").value.trim()) {
                        document.getElementById("district-name").value = matched.district_name;
                    }
                    if (matched.taluka_name && !document.getElementById("taluka-name").value.trim()) {
                        document.getElementById("taluka-name").value = matched.taluka_name;
                    }
                    if (matched.village_name && !document.getElementById("village-name").value.trim()) {
                        document.getElementById("village-name").value = matched.village_name;
                    }
                    if (matched.owner_name && matched.owner_name !== "—" && !document.getElementById("owner-name").value.trim()) {
                        document.getElementById("owner-name").value = matched.owner_name;
                    }
                    if (matched.tenure_type && !document.getElementById("tenure-type").value.trim()) {
                        document.getElementById("tenure-type").value = matched.tenure_type;
                    }
                    if (matched.satbara_area_text && !document.getElementById("satbara-area-text").value.trim()) {
                        document.getElementById("satbara-area-text").value = matched.satbara_area_text;
                    }
                    if (matched.crop_note && !document.getElementById("crop-note").value.trim()) {
                        document.getElementById("crop-note").value = matched.crop_note;
                    }

                    let parsedPts = [];
                    try {
                        parsedPts = JSON.parse(matched.points_json || "[]");
                    } catch (e) {}
                    if (Array.isArray(parsedPts) && parsedPts.length >= 3) {
                        points = parsedPts;
                        redrawPolygonAndCalculate();
                        if (map && polygonLayer) {
                            map.fitBounds(polygonLayer.getBounds(), { padding: [24, 24] });
                        }
                    }
                    document.getElementById("survey-msg").innerText = "साठवलेल्या नोंदीवरून माहिती दाखवली आहे.";
                } else {
                    const q = [
                        document.getElementById("village-name").value.trim(),
                        document.getElementById("taluka-name").value.trim(),
                        document.getElementById("district-name").value.trim()
                    ].filter(Boolean).join(" ");
                    if (q && !document.getElementById("search-place-input").value.trim()) {
                        document.getElementById("search-place-input").value = q;
                        searchPlace();
                    }
                    document.getElementById("survey-msg").innerText = "गट माहिती भरली आहे; नकाशावर बिंदू जोडून मोजणी करा.";
                }
                refreshSatbaraDisplay();
            }

            function applyAuthState(userName) {
                isSignedIn = Boolean(userName);
                const phoneBtn = document.getElementById("phone-toggle");
                const authBtn = document.getElementById("auth-btn");
                const authBadge = document.getElementById("auth-badge");

                if (isSignedIn) {
                    phoneBtn.classList.remove("hidden-auth");
                    authBtn.innerText = "लॉगआउट";
                    authBadge.innerText = "साइन इन: " + userName;
                } else {
                    phoneBtn.classList.add("hidden-auth");
                    phoneBtn.classList.remove("active");
                    document.body.classList.remove("phone-preview");
                    authBtn.innerText = "साइन इन";
                    authBadge.innerText = "अतिथी मोड";
                    if (map) {
                        setTimeout(() => map.invalidateSize(), 200);
                    }
                }
            }

            async function checkSession() {
                try {
                    const res = await fetch("/api/session");
                    const data = await res.json();
                    applyAuthState(data.signed_in ? data.username : "");
                } catch (e) {
                    applyAuthState("");
                }
            }

            function openAuthModal() {
                if (isSignedIn) {
                    fetch("/api/logout", { method: "POST" }).then(() => applyAuthState(""));
                    return;
                }
                document.getElementById("auth-modal").classList.add("open");
                document.getElementById("username-input").focus();
            }

            function closeAuthModal() {
                document.getElementById("auth-modal").classList.remove("open");
            }

            async function submitLogin() {
                const name = document.getElementById("username-input").value.trim();
                if (!name) return;
                const res = await fetch("/api/login", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ username: name })
                });
                if (res.ok) {
                    const data = await res.json();
                    applyAuthState(data.username);
                    document.getElementById("username-input").value = "";
                    closeAuthModal();
                }
            }

            function togglePhonePreview() {
                if (!isSignedIn) return;
                document.body.classList.toggle("phone-preview");
                document.getElementById("phone-toggle").classList.toggle("active");
                if (map) {
                    setTimeout(() => map.invalidateSize(), 260);
                }
            }

            function stopAutoWalk() {
                isAutoWalking = false;
                if (watchId !== null && navigator.geolocation) {
                    navigator.geolocation.clearWatch(watchId);
                    watchId = null;
                }
                const btn = document.getElementById("btn-auto-walk");
                if (btn) {
                    btn.innerText = "🚶 चालत मोजा";
                }
            }

            function toggleAutoWalk() {
                const statusEl = document.getElementById("gps-status");
                const btn = document.getElementById("btn-auto-walk");

                if (isAutoWalking) {
                    stopAutoWalk();
                    statusEl.innerText = "चालत मोजणी थांबवली.";
                    return;
                }

                if (!navigator.geolocation) {
                    statusEl.innerText = "या डिव्हाइसवर GPS उपलब्ध नाही.";
                    return;
                }

                isAutoWalking = true;
                btn.innerText = "⏹️ थांबवा";
                statusEl.innerText = "चालत मोजणी सुरू: शेताच्या कडेने चालताना बिंदू आपोआप जोडले जातील...";

                watchId = navigator.geolocation.watchPosition(
                    function (pos) {
                        const pt = [pos.coords.latitude, pos.coords.longitude];
                        currentCenter = pt;
                        if (map) {
                            map.setView(pt, Math.max(map.getZoom(), 18));
                        }
                        if (points.length === 0) {
                            addPoint(pt[0], pt[1]);
                        } else {
                            const last = points[points.length - 1];
                            if (haversineMeters(last, pt) >= 4.0) {
                                addPoint(pt[0], pt[1]);
                            }
                        }
                    },
                    function () {
                        statusEl.innerText = "GPS लोकेशन मिळण्यात अडचण; नकाशावर बिंदू जोडा.";
                        stopAutoWalk();
                    },
                    { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
                );
            }

            function openLandSurvey() {
                hideAllScreens();
                document.getElementById("survey-screen").classList.add("active");

                if (!map && typeof L !== "undefined") {
                    map = L.map("map").setView(currentCenter, 15);
                    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
                        attribution: "Tiles &copy; Esri"
                    }).addTo(map);

                    markersLayer = L.layerGroup().addTo(map);
                    map.on("click", function (e) {
                        addPoint(e.latlng.lat, e.latlng.lng);
                    });
                }

                if (map) {
                    setTimeout(() => map.invalidateSize(), 160);
                }
                refreshSatbaraDisplay();
                locateMe();
                loadSavedSurveys();
            }

            async function searchPlace() {
                const q = document.getElementById("search-place-input").value.trim();
                const statusEl = document.getElementById("gps-status");
                if (!q) return;
                statusEl.innerText = "ठिकाण शोधत आहे...";
                try {
                    const url = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + encodeURIComponent(q);
                    const res = await fetch(url);
                    const list = await res.json();
                    if (Array.isArray(list) && list.length > 0) {
                        const lat = parseFloat(list[0].lat);
                        const lon = parseFloat(list[0].lon);
                        currentCenter = [lat, lon];
                        if (map) {
                            map.setView(currentCenter, 17);
                        }
                        if (!document.getElementById("village-name").value.trim()) {
                            document.getElementById("village-name").value = q;
                        }
                        statusEl.innerText = q + " (" + lat.toFixed(5) + ", " + lon.toFixed(5) + ")";
                        refreshSatbaraDisplay();
                    } else {
                        statusEl.innerText = "ठिकाण सापडले नाही.";
                    }
                } catch (e) {
                    statusEl.innerText = "शोधताना अडचण आली.";
                }
            }

            function locateMe() {
                const statusEl = document.getElementById("gps-status");
                if (!navigator.geolocation) {
                    statusEl.innerText = "नकाशावर बिंदू जोडून मोजणी सुरू करा.";
                    return;
                }
                statusEl.innerText = "लोकेशन घेत आहे...";
                navigator.geolocation.getCurrentPosition(
                    function (pos) {
                        const lat = pos.coords.latitude;
                        const lng = pos.coords.longitude;
                        currentCenter = [lat, lng];
                        if (map) {
                            map.setView(currentCenter, 18);
                        }
                        fetchPlaceName(lat, lng);
                    },
                    function () {
                        statusEl.innerText = "नकाशावर क्लिक करून बिंदू जोडा.";
                    },
                    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
                );
            }

            async function fetchPlaceName(lat, lng) {
                const statusEl = document.getElementById("gps-status");
                try {
                    const url = "https://nominatim.openstreetmap.org/reverse?format=json&lat=" + lat + "&lon=" + lng + "&accept-language=mr";
                    const res = await fetch(url);
                    const data = await res.json();
                    const addr = data.address || {};
                    const village = addr.village || addr.town || addr.suburb || addr.city || "";
                    const taluka = addr.county || "";
                    const district = addr.state_district || "";

                    if (village && !document.getElementById("village-name").value.trim()) {
                        document.getElementById("village-name").value = village;
                    }
                    if (taluka && !document.getElementById("taluka-name").value.trim()) {
                        document.getElementById("taluka-name").value = taluka;
                    }
                    if (district && !document.getElementById("district-name").value.trim()) {
                        document.getElementById("district-name").value = district;
                    }

                    const label = [village, taluka, district].filter(Boolean).join(", ");
                    statusEl.innerText = (label ? label + " • " : "") + "(" + lat.toFixed(5) + ", " + lng.toFixed(5) + ")";
                    refreshSatbaraDisplay();
                } catch (e) {
                    statusEl.innerText = "(" + lat.toFixed(5) + ", " + lng.toFixed(5) + ")";
                }
            }

            function addCurrentCenterPoint() {
                if (!map) return;
                const c = map.getCenter();
                addPoint(c.lat, c.lng);
            }

            function addPoint(lat, lng) {
                points.push([lat, lng]);
                redrawPolygonAndCalculate();
            }

            function undoPoint() {
                points.pop();
                redrawPolygonAndCalculate();
            }

            function clearPoints() {
                points = [];
                redrawPolygonAndCalculate();
            }

            function haversineMeters(p1, p2) {
                const R = 6371000.0;
                const dLat = (p2[0] - p1[0]) * Math.PI / 180;
                const dLon = (p2[1] - p1[1]) * Math.PI / 180;
                const lat1 = p1[0] * Math.PI / 180;
                const lat2 = p2[0] * Math.PI / 180;
                const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
                return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
            }

            function getSideLengths(coords) {
                const sides = [];
                if (coords.length < 2) return sides;
                for (let i = 0; i < coords.length - 1; i++) {
                    sides.push({
                        label: (i + 1) + "→" + (i + 2),
                        meters: haversineMeters(coords[i], coords[i + 1])
                    });
                }
                if (coords.length >= 3) {
                    sides.push({
                        label: coords.length + "→1",
                        meters: haversineMeters(coords[coords.length - 1], coords[0])
                    });
                }
                return sides;
            }

            function computePerimeterMeters(coords) {
                return getSideLengths(coords).reduce((sum, s) => sum + s.meters, 0);
            }

            function computePolygonAreaSqMeters(coords) {
                if (coords.length < 3) return 0;
                const earthRadius = 6378137.0;
                let total = 0;
                const n = coords.length;
                for (let i = 0; i < n; i++) {
                    const [lat1, lon1] = coords[i];
                    const [lat2, lon2] = coords[(i + 1) % n];
                    const p1 = lon1 * Math.PI / 180;
                    const p2 = lon2 * Math.PI / 180;
                    const t1 = lat1 * Math.PI / 180;
                    const t2 = lat2 * Math.PI / 180;
                    total += (p2 - p1) * (2 + Math.sin(t1) + Math.sin(t2));
                }
                return Math.abs(total * earthRadius * earthRadius / 2.0);
            }

            function redrawPolygonAndCalculate() {
                const gat = document.getElementById("gat-number").value.trim();
                const owner = document.getElementById("owner-name").value.trim();
                const tagPrefix = gat ? "गट " + gat + (owner ? " • " + owner : "") : (owner || "");

                if (map && markersLayer) {
                    markersLayer.clearLayers();
                    if (polygonLayer) {
                        map.removeLayer(polygonLayer);
                        polygonLayer = null;
                    }
                    points.forEach((pt, idx) => {
                        L.circleMarker(pt, {
                            radius: 6,
                            color: "#ffffff",
                            weight: 2,
                            fillColor: "#16a34a",
                            fillOpacity: 1
                        }).bindTooltip("बिंदू " + (idx + 1)).addTo(markersLayer);
                    });
                    if (points.length >= 3) {
                        polygonLayer = L.polygon(points, {
                            color: "#22c55e",
                            weight: 3,
                            fillColor: "#16a34a",
                            fillOpacity: 0.32
                        });
                        if (tagPrefix) {
                            polygonLayer.bindPopup(escapeHtml(tagPrefix));
                        }
                        polygonLayer.addTo(map);
                    }
                }

                const sqMeters = computePolygonAreaSqMeters(points);
                const sides = getSideLengths(points);
                const perimeter = sides.reduce((sum, s) => sum + s.meters, 0);
                const acres = sqMeters / 4046.8564224;
                const gunthas = acres * 40.0;
                const hectares = sqMeters / 10000.0;

                document.getElementById("out-sqm").innerText = Math.round(sqMeters).toLocaleString("mr-IN");
                document.getElementById("out-acres").innerText = acres.toFixed(2);
                document.getElementById("out-gunthas").innerText = gunthas.toFixed(1);
                document.getElementById("out-hectares").innerText = hectares.toFixed(2);

                document.getElementById("ana-points").innerText = points.length + " बिंदू • " + Math.round(perimeter) + " मी.";

                let shapeText = "—";
                if (points.length === 3) {
                    shapeText = "त्रिकोणी";
                } else if (points.length === 4) {
                    shapeText = "चौकोनी";
                } else if (points.length > 4) {
                    shapeText = points.length + " कोन";
                }
                document.getElementById("ana-shape").innerText = shapeText + " • " + cachedSurveys.length + " नोंदी";

                const sidesBox = document.getElementById("ana-sides");
                if (sides.length === 0) {
                    sidesBox.innerText = "बाजूंचे अंतर: बिंदू जोडल्यावर प्रत्येक बाजूची लांबी येथे दिसेल.";
                } else {
                    sidesBox.innerText = "बाजूंचे अंतर: " + sides.map(s => s.label + " (" + Math.round(s.meters) + " मी.)").join(" • ");
                }
                refreshSatbaraDisplay();
            }

            function exportPdfReport() {
                const sqMeters = computePolygonAreaSqMeters(points);
                if (points.length < 3 || sqMeters <= 0) {
                    document.getElementById("survey-msg").innerText = "PDF साठी नकाशावर किमान ३ बिंदू जोडून क्षेत्रफळ मोजा.";
                    return;
                }
                window.print();
            }

            async function saveSurvey() {
                const district = document.getElementById("district-name").value.trim();
                const taluka = document.getElementById("taluka-name").value.trim();
                const village = document.getElementById("village-name").value.trim();
                const gat = document.getElementById("gat-number").value.trim() || "—";
                const owner = document.getElementById("owner-name").value.trim() || "—";
                const tenure = document.getElementById("tenure-type").value.trim();
                const satArea = document.getElementById("satbara-area-text").value.trim();
                const crop = document.getElementById("crop-note").value.trim();
                const place = getCombinedPlaceText() || "—";
                const sqMeters = computePolygonAreaSqMeters(points);
                const perimeter = computePerimeterMeters(points);

                if (points.length < 3 || sqMeters <= 0) {
                    document.getElementById("survey-msg").innerText = "किमान ३ बिंदू जोडा.";
                    return;
                }

                const acres = Number((sqMeters / 4046.8564224).toFixed(2));
                const gunthas = Number((acres * 40.0).toFixed(1));

                const res = await fetch("/api/surveys", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        district_name: district,
                        taluka_name: taluka,
                        village_name: village,
                        gat_number: gat,
                        owner_name: owner,
                        tenure_type: tenure,
                        satbara_area_text: satArea,
                        crop_note: crop,
                        place_name: place,
                        area_sq_m: Number(sqMeters.toFixed(2)),
                        perimeter_m: Number(perimeter.toFixed(2)),
                        area_acres: acres,
                        area_gunthas: gunthas,
                        points: points
                    })
                });

                const data = await res.json();
                document.getElementById("survey-msg").innerText = data.message || "नोंद साठवली.";
                loadSavedSurveys();
            }

            function viewSurveyOnMap(item, parsedPts) {
                if (!Array.isArray(parsedPts) || parsedPts.length < 3) return;
                points = parsedPts;
                document.getElementById("district-name").value = item.district_name || "";
                document.getElementById("taluka-name").value = item.taluka_name || "";
                document.getElementById("village-name").value = item.village_name || "";
                document.getElementById("gat-number").value = item.gat_number === "—" ? "" : item.gat_number;
                document.getElementById("owner-name").value = item.owner_name === "—" ? "" : item.owner_name;
                document.getElementById("tenure-type").value = item.tenure_type || "भोगवटादार वर्ग-१";
                document.getElementById("satbara-area-text").value = item.satbara_area_text || "";
                document.getElementById("crop-note").value = item.crop_note || "";
                redrawPolygonAndCalculate();
                if (map && polygonLayer) {
                    map.fitBounds(polygonLayer.getBounds(), { padding: [24, 24] });
                }
                document.getElementById("survey-msg").innerText = "नोंद नकाशावर दाखवली आहे.";
            }

            async function deleteSurvey(id) {
                const res = await fetch("/api/surveys/" + id, { method: "DELETE" });
                if (res.ok) {
                    document.getElementById("survey-msg").innerText = "नोंद काढून टाकली.";
                    loadSavedSurveys();
                }
            }

            async function loadSavedSurveys() {
                try {
                    const res = await fetch("/api/surveys");
                    const data = await res.json();
                    const surveys = data.surveys || [];
                    cachedSurveys = surveys;

                    const container = document.getElementById("saved-surveys");
                    container.innerHTML = "";
                    surveys.forEach(item => {
                        let parsedPts = [];
                        try {
                            parsedPts = JSON.parse(item.points_json || "[]");
                        } catch (e) {}

                        const ownerText = item.owner_name && item.owner_name !== "—" ? " • " + item.owner_name : "";
                        const areaText = item.satbara_area_text ? " • नोंद: " + item.satbara_area_text : "";
                        const el = document.createElement("div");
                        el.className = "saved-item";

                        const infoSpan = document.createElement("span");
                        infoSpan.innerHTML = "<strong>" + escapeHtml(item.gat_number) + "</strong>" + escapeHtml(ownerText) +
                            escapeHtml(areaText) + " — <strong>" + escapeHtml(item.area_acres) + " एकर</strong> (" + escapeHtml(item.area_gunthas) + " गुंठे)";

                        const actionsDiv = document.createElement("div");
                        actionsDiv.className = "saved-actions";

                        const viewBtn = document.createElement("button");
                        viewBtn.type = "button";
                        viewBtn.className = "btn btn-blue btn-sm";
                        viewBtn.innerText = "नकाशावर पहा";
                        viewBtn.addEventListener("click", function () {
                            viewSurveyOnMap(item, parsedPts);
                        });

                        const delBtn = document.createElement("button");
                        delBtn.type = "button";
                        delBtn.className = "btn btn-danger btn-sm";
                        delBtn.innerText = "काढा";
                        delBtn.addEventListener("click", function () {
                            deleteSurvey(item.id);
                        });

                        actionsDiv.appendChild(viewBtn);
                        actionsDiv.appendChild(delBtn);
                        el.appendChild(infoSpan);
                        el.appendChild(actionsDiv);
                        container.appendChild(el);
                    });
                    redrawPolygonAndCalculate();
                } catch (e) {}
            }

            document.addEventListener("DOMContentLoaded", function () {
                loadSavedCrops();

                document.getElementById("btn-open-survey").addEventListener("click", openLandSurvey);
                document.getElementById("btn-weather").addEventListener("click", openWeather);
                document.getElementById("btn-weather-home").addEventListener("click", goHome);
                document.getElementById("btn-w-refresh").addEventListener("click", fetchLiveLocationWeather);
                document.getElementById("btn-speak-weather").addEventListener("click", toggleSpeakWeatherAdvice);

                document.getElementById("btn-crop").addEventListener("click", openCropPicker);
                document.getElementById("btn-crop-home").addEventListener("click", goHome);
                document.getElementById("btn-crop-refresh-loc").addEventListener("click", detectCropRegionByGps);
                document.getElementById("crop-search-input").addEventListener("input", renderCropGrid);
                document.getElementById("btn-crop-voice-search").addEventListener("click", startCropVoiceSearch);

                document.getElementById("taskbar-home-btn").addEventListener("click", goHome);

                document.getElementById("btn-go-home").addEventListener("click", goHome);
                document.getElementById("phone-toggle").addEventListener("click", togglePhonePreview);
                document.getElementById("auth-btn").addEventListener("click", openAuthModal);
                document.getElementById("btn-confirm-login").addEventListener("click", submitLogin);
                document.getElementById("btn-cancel-login").addEventListener("click", closeAuthModal);

                document.getElementById("unit-acre-btn").addEventListener("click", function () {
                    setAreaUnit("एकर");
                });
                document.getElementById("unit-bigha-btn").addEventListener("click", function () {
                    setAreaUnit("बिघा");
                });
                document.getElementById("area-preset-select").addEventListener("change", onPresetAreaChange);

                ["district-name", "taluka-name", "village-name", "gat-number", "owner-name", "tenure-type", "satbara-area-text", "crop-note"].forEach(id => {
                    document.getElementById(id).addEventListener("input", refreshSatbaraDisplay);
                    document.getElementById(id).addEventListener("change", refreshSatbaraDisplay);
                });
                document.getElementById("btn-lookup-gat").addEventListener("click", lookupGatInMap);

                document.getElementById("btn-search-place").addEventListener("click", searchPlace);
                document.getElementById("btn-locate").addEventListener("click", locateMe);
                document.getElementById("btn-auto-walk").addEventListener("click", toggleAutoWalk);
                document.getElementById("btn-add-center").addEventListener("click", addCurrentCenterPoint);
                document.getElementById("btn-undo").addEventListener("click", undoPoint);
                document.getElementById("btn-clear").addEventListener("click", clearPoints);
                document.getElementById("btn-save-survey").addEventListener("click", saveSurvey);
                document.getElementById("btn-export-pdf").addEventListener("click", exportPdfReport);

                document.getElementById("btn-records").addEventListener("click", function () {
                    alert("माझ्या नोंदी विभाग पुढील टप्प्यात जोडला जाईल.");
                });

                checkSession();
            });
        })();
    </script>
</body>
</html>
"""


@app.route("/")
def index():
  return HTML_PAGE


@app.route("/api/session", methods=["GET"])
def get_session():
  username = session.get("username")
  return jsonify({"signed_in": bool(username), "username": username or ""})


@app.route("/api/login", methods=["POST"])
def login():
  payload = request.get_json(silent=True) or {}
  username = str(payload.get("username", "")).strip()[:40]
  if not username:
    return jsonify({"message": "नाव आवश्यक आहे."}), 400
  session["username"] = username
  return jsonify({"signed_in": True, "username": username})


@app.route("/api/logout", methods=["POST"])
def logout():
  session.pop("username", None)
  return jsonify({"signed_in": False})


@app.route("/api/surveys", methods=["GET"])
def get_surveys():
  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  cursor = conn.cursor()
  cursor.execute(
      "SELECT id, district_name, taluka_name, village_name, gat_number,"
      " owner_name, tenure_type, satbara_area_text, crop_note, place_name,"
      " area_sq_m, perimeter_m, area_acres, area_gunthas, points_json,"
      " created_at FROM land_surveys ORDER BY id DESC LIMIT 15"
  )
  rows = [dict(r) for r in cursor.fetchall()]
  conn.close()
  return jsonify({"surveys": rows})


@app.route("/api/surveys", methods=["POST"])
def create_survey():
  payload = request.get_json(silent=True) or {}
  district_name = str(payload.get("district_name", "")).strip()[:60]
  taluka_name = str(payload.get("taluka_name", "")).strip()[:60]
  village_name = str(payload.get("village_name", "")).strip()[:60]
  gat_number = str(payload.get("gat_number", "")).strip()[:40] or "—"
  owner_name = str(payload.get("owner_name", "")).strip()[:80] or "—"
  tenure_type = str(payload.get("tenure_type", "")).strip()[:50]
  satbara_area_text = str(payload.get("satbara_area_text", "")).strip()[:60]
  crop_note = str(payload.get("crop_note", "")).strip()[:80]
  place_name = str(payload.get("place_name", "")).strip()[:120] or "—"
  points = payload.get("points")

  if not isinstance(points, list) or len(points) < 3:
    return jsonify({"message": "किमान ३ बिंदू आवश्यक आहेत."}), 400

  try:
    area_sq_m = float(payload.get("area_sq_m", 0))
    perimeter_m = float(payload.get("perimeter_m", 0))
    area_acres = float(payload.get("area_acres", 0))
    area_gunthas = float(payload.get("area_gunthas", 0))
  except (TypeError, ValueError):
    return jsonify({"message": "माहिती अवैध आहे."}), 400

  if area_sq_m <= 0:
    return jsonify({"message": "क्षेत्रफळ शून्यापेक्षा जास्त असावे."}), 400

  conn = sqlite3.connect(DB_PATH)
  cursor = conn.cursor()
  cursor.execute(
      """
        INSERT INTO land_surveys (
            district_name, taluka_name, village_name, gat_number,
            owner_name, tenure_type, satbara_area_text, crop_note,
            place_name, area_sq_m, perimeter_m, area_acres,
            area_gunthas, points_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
      (
          district_name,
          taluka_name,
          village_name,
          gat_number,
          owner_name,
          tenure_type,
          satbara_area_text,
          crop_note,
          place_name,
          area_sq_m,
          perimeter_m,
          area_acres,
          area_gunthas,
          json.dumps(points),
      ),
  )
  conn.commit()
  conn.close()

  return jsonify({"message": "नोंद साठवली."}), 201


@app.route("/api/surveys/<int:survey_id>", methods=["DELETE"])
def delete_survey(survey_id):
  conn = sqlite3.connect(DB_PATH)
  cursor = conn.cursor()
  cursor.execute("DELETE FROM land_surveys WHERE id = ?", (survey_id,))
  conn.commit()
  conn.close()
  return jsonify({"message": "नोंद काढून टाकली."}), 200


if __name__ == "__main__":
  app.run(host="0.0.0.0", port=5000)
