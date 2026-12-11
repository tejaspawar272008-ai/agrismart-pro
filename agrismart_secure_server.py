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

  cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_crops (
            crop_id TEXT PRIMARY KEY,
            variety TEXT NOT NULL DEFAULT '',
            start_date TEXT NOT NULL DEFAULT '',
            stage_index INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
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
            padding-bottom: 88px;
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
        body.phone-preview .two-day-grid,
        body.phone-preview .detail-setup-grid,
        body.phone-preview .powder-grid,
        body.phone-preview .records-form-grid {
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
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            flex-wrap: wrap;
        }

        .advice-text {
            font-size: 14px;
            color: var(--text-main);
        }

        .speaker-btn {
            background: #2563eb;
            color: #ffffff;
            border: none;
            border-radius: 10px;
            padding: 7px 13px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }

        .speaker-btn.speaking {
            background: #dc2626;
        }

        .crop-search-bar {
            display: flex;
            gap: 8px;
            margin-bottom: 12px;
            align-items: center;
            flex-wrap: wrap;
        }

        .save-crops-bar {
            background: rgba(22, 163, 74, 0.14);
            border: 1px solid rgba(22, 163, 74, 0.45);
            border-radius: 14px;
            padding: 12px 14px;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            flex-wrap: wrap;
        }

        .crop-section-label {
            font-size: 14px;
            font-weight: 700;
            color: #fde68a;
            margin: 10px 0 8px;
        }

        .crop-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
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

        .detail-hero {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 16px;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            flex-wrap: wrap;
        }

        .detail-hero-left {
            display: flex;
            align-items: center;
            gap: 14px;
        }

        .detail-big-icon {
            width: 64px;
            height: 64px;
            border-radius: 50%;
            background: var(--bg-main);
            border: 2px solid #22c55e;
            display: grid;
            place-items: center;
            font-size: 36px;
            flex-shrink: 0;
        }

        .detail-setup-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin-bottom: 14px;
        }

        .setup-field-box {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 10px 12px;
        }

        .setup-lbl {
            font-size: 12px;
            color: var(--text-muted);
            margin-bottom: 5px;
            display: block;
            font-weight: 600;
        }

        .day-counter-pill {
            background: rgba(234, 179, 8, 0.15);
            border: 1px solid rgba(234, 179, 8, 0.45);
            color: #fde68a;
            font-size: 14px;
            font-weight: 700;
            padding: 6px 12px;
            border-radius: 999px;
        }

        .stage-tabs {
            display: flex;
            gap: 8px;
            overflow-x: auto;
            padding-bottom: 6px;
            margin-bottom: 14px;
        }

        .stage-tab-btn {
            background: var(--bg-soft);
            color: var(--text-main);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 9px 14px;
            font-size: 13px;
            font-weight: 700;
            cursor: pointer;
            white-space: nowrap;
        }

        .stage-tab-btn.active {
            background: rgba(22, 163, 74, 0.25);
            border-color: #22c55e;
            color: #86efac;
        }

        .powder-section-box {
            background: var(--bg-soft);
            border: 1px solid rgba(56, 189, 248, 0.45);
            border-radius: 16px;
            padding: 15px;
            margin-bottom: 14px;
        }

        .powder-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 12px;
            margin-top: 10px;
        }

        .powder-card {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            display: flex;
            flex-direction: column;
            gap: 8px;
            position: relative;
        }

        .powder-card.best-pick {
            border: 2px solid #22c55e;
        }

        .best-ribbon {
            position: absolute;
            top: 10px;
            right: 10px;
            background: rgba(22, 163, 74, 0.24);
            border: 1px solid #22c55e;
            color: #86efac;
            font-size: 11px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 999px;
        }

        .powder-top {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .powder-pack-photo {
            width: 58px;
            height: 68px;
            border-radius: 12px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            font-size: 26px;
            font-weight: 700;
            color: #ffffff;
            flex-shrink: 0;
            border: 1px solid rgba(255, 255, 255, 0.25);
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
        }

        .powder-pack-tag {
            font-size: 9px;
            letter-spacing: 0.4px;
            background: rgba(0, 0, 0, 0.35);
            padding: 1px 5px;
            border-radius: 4px;
            margin-top: 2px;
        }

        .powder-title {
            font-size: 16px;
            font-weight: 700;
            color: #f8fafc;
        }

        .powder-company {
            font-size: 12px;
            color: #7dd3fc;
            font-weight: 600;
        }

        .powder-price-pill {
            display: inline-block;
            background: rgba(234, 179, 8, 0.16);
            border: 1px solid rgba(234, 179, 8, 0.45);
            color: #fde68a;
            font-size: 13px;
            font-weight: 700;
            padding: 3px 10px;
            border-radius: 8px;
            margin-top: 4px;
        }

        .powder-meta-row {
            font-size: 13px;
            color: var(--text-muted);
            background: rgba(255, 255, 255, 0.03);
            padding: 7px 10px;
            border-radius: 8px;
        }

        .powder-meta-row strong {
            color: var(--text-main);
        }

        .powder-advice-line {
            font-size: 13px;
            color: #86efac;
        }

        .guide-section-card {
            background: var(--bg-soft);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 12px;
        }

        .guide-section-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 8px;
            flex-wrap: wrap;
        }

        .guide-section-title {
            font-size: 15px;
            font-weight: 700;
            color: #fde68a;
        }

        .guide-body-text {
            font-size: 14px;
            color: var(--text-main);
            line-height: 1.75;
        }

        .timeline-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-top: 8px;
        }

        .timeline-step {
            background: var(--bg-main);
            border: 1px solid var(--border);
            border-left: 4px solid #22c55e;
            border-radius: 10px;
            padding: 10px 12px;
        }

        .timeline-step-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 4px;
            flex-wrap: wrap;
        }

        .timeline-step-title {
            font-size: 14px;
            font-weight: 700;
            color: #86efac;
        }

        .records-form-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
            gap: 10px;
            margin-bottom: 12px;
        }

        .record-summary-banner {
            background: rgba(22, 163, 74, 0.14);
            border: 1px solid rgba(22, 163, 74, 0.45);
            border-radius: 12px;
            padding: 12px 14px;
            margin-bottom: 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }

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
            padding: 5px 11px;
            display: inline-flex;
            align-items: center;
            gap: 7px;
            flex-shrink: 0;
            cursor: pointer;
        }

        .taskbar-crop-chip.active-crop {
            background: rgba(22, 163, 74, 0.28);
            border-color: #4ade80;
        }

        .taskbar-crop-pic {
            width: 32px;
            height: 32px;
            border-radius: 50%;
            background: var(--bg-main);
            display: grid;
            place-items: center;
            font-size: 19px;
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
                    <span class="quick-desc">छाटणी तारीख, स्टेज, पावडर कंपन्या व बाजारभाव</span>
                </button>

                <button class="quick-btn" id="btn-records" type="button">
                    <span class="quick-icon">📒</span>
                    <span class="quick-name">माझ्या नोंदी</span>
                    <span class="quick-desc">खर्च, फवारणी व कामाची नोंद</span>
                </button>
            </div>
        </section>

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
                <div class="advice-head">
                    <span id="w-season-title">ऋतूनुसार सल्ला</span>
                    <button class="speaker-btn" id="btn-speak-weather" type="button">🔊 ऐका</button>
                </div>
                <div class="advice-text" id="w-season-advice">लाईव्ह लोकेशन आल्यावर या ठिकाणचा सल्ला येथे दिसेल.</div>
            </div>

            <div class="advice-box" style="border-left-color: #38bdf8;">
                <div class="advice-head">
                    <span>शेती कामाचा सल्ला</span>
                    <button class="speaker-btn" id="btn-speak-work" type="button">🔊 ऐका</button>
                </div>
                <div class="advice-text" id="w-work-advice">फवारणी व कामाची स्थिती लोकेशननंतर दिसेल.</div>
            </div>

            <div class="status-msg" id="w-status-msg"></div>
        </section>

        <section class="screen card" id="crop-screen">
            <div class="top-bar-row">
                <h2 class="screen-title">पीक निवडा</h2>
                <button class="back-btn" id="btn-crop-home" type="button">← मुख्य पान</button>
            </div>

            <div class="weather-loc-box">
                <div>
                    <div class="weather-loc-title" id="crop-loc-title">तुमच्या भागातील पिके शोधत आहे...</div>
                    <div class="weather-loc-sub" id="crop-loc-sub">पिकावर दाबून निवडा आणि "पिके सेव्ह करा" दाबा.</div>
                </div>
                <button class="btn btn-blue btn-sm" id="btn-crop-refresh-loc" type="button">📍 माझा भाग</button>
            </div>

            <div class="save-crops-bar">
                <span style="font-size:14px; font-weight:700; color:#86efac;" id="selected-count-label">निवडलेली पिके: ०</span>
                <button class="btn btn-green" id="btn-save-crops" type="button">💾 पिके सेव्ह करा</button>
            </div>

            <div class="crop-search-bar">
                <input type="text" id="crop-search-input" placeholder="पीक शोधा (उदा. द्राक्ष, कोबी, कांदा...)">
            </div>

            <div class="status-msg" id="crop-save-status"></div>

            <div class="crop-section-label">तुमच्या भागातील व सर्व पिके (चित्रावर दाबून निवडा)</div>
            <div class="crop-grid" id="crop-grid"></div>
        </section>

        <section class="screen card" id="crop-detail-screen">
            <div class="top-bar-row">
                <h2 class="screen-title" id="cd-screen-title">पीक व्यवस्थापन</h2>
                <div style="display:flex; gap:8px; flex-wrap:wrap;">
                    <button class="back-btn" id="btn-cd-pick-more" type="button">+ पीक निवडा</button>
                    <button class="back-btn" id="btn-cd-home" type="button">← मुख्य पान</button>
                </div>
            </div>

            <div class="detail-hero">
                <div class="detail-hero-left">
                    <div class="detail-big-icon" id="cd-big-icon">🍇</div>
                    <div>
                        <div style="font-size:20px; font-weight:700; color:#f8fafc;" id="cd-crop-name">द्राक्ष</div>
                        <div style="font-size:13px; color:#86efac; font-weight:600;" id="cd-today-date-line">आजची तारीख: —</div>
                        <div style="font-size:12px; color:var(--text-muted);" id="cd-crop-subtitle">छाटणी/लागवड तारखेनुसार आजची स्टेज व पावडर सल्ला</div>
                    </div>
                </div>
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <span class="day-counter-pill" id="cd-days-badge">आजचा दिवस: दिवस १</span>
                    <button class="speaker-btn" id="btn-speak-crop-all" type="button">🔊 संपूर्ण ऐका</button>
                </div>
            </div>

            <div class="detail-setup-grid">
                <div class="setup-field-box">
                    <label class="setup-lbl" for="cd-start-date">१. छाटणी / लागवड तारीख निवडा</label>
                    <input type="date" id="cd-start-date">
                </div>
                <div class="setup-field-box">
                    <label class="setup-lbl" for="cd-stage-select">२. आजची स्टेज (दिवसानुसार आपोआप)</label>
                    <select id="cd-stage-select"></select>
                </div>
                <div class="setup-field-box">
                    <label class="setup-lbl" for="cd-variety-select">३. जात (व्हरायटी) निवडा</label>
                    <select id="cd-variety-select"></select>
                </div>
            </div>

            <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px;">
                <button class="btn btn-green" id="btn-save-crop-detail" type="button">💾 तारीख व स्टेज सेव्ह करा</button>
                <button class="btn btn-danger btn-sm" id="btn-remove-this-crop" type="button">🗑️ हे पीक काढा</button>
            </div>

            <div class="status-msg" id="cd-save-msg"></div>

            <div class="stage-tabs" id="cd-stage-tabs"></div>

            <div class="powder-section-box">
                <div class="guide-section-head">
                    <span class="guide-section-title" id="cd-powder-section-title">आजच्या स्टेजसाठी पावडर व कंपन्या (फोटो, घटक, बाजारभाव व सल्ला)</span>
                    <button class="speaker-btn" id="btn-speak-powder" type="button">🔊 पावडर सल्ला ऐका</button>
                </div>
                <div style="font-size:13px; color:var(--text-muted);" id="cd-powder-general-note"></div>
                <div class="powder-grid" id="cd-powder-cards"></div>
                <div style="font-size:12px; color:#fde68a; margin-top:10px;">
                    टीप: दाखवलेले दर अंदाजे बाजारभाव आहेत (पॅकिंग व गावानुसार थोडा फरक पडू शकतो). फवारणीपूर्वी कृषी सेवा केंद्राकडून अचूक प्रमाण तपासा.
                </div>
            </div>

            <div class="guide-section-card">
                <div class="guide-section-head">
                    <span class="guide-section-title" id="cd-stage-work-title">सध्याच्या स्टेजमध्ये शेतात काय करावे?</span>
                    <button class="speaker-btn" id="btn-speak-stage-work" type="button">🔊 ऐका</button>
                </div>
                <div class="guide-body-text" id="cd-stage-work-text"></div>
            </div>

            <div class="guide-section-card" style="border-left: 4px solid #22c55e;">
                <div class="guide-section-head">
                    <span class="guide-section-title">दिवस १ पासून काढणीपर्यंत संपूर्ण वेळापत्रक</span>
                    <button class="speaker-btn" id="btn-speak-timeline" type="button">🔊 ऐका</button>
                </div>
                <div class="timeline-list" id="cd-timeline-list"></div>
            </div>
        </section>

        <!-- माझ्या नोंदी स्क्रीन (खर्च व कामाची नोंद) -->
        <section class="screen card" id="records-screen">
            <div class="top-bar-row">
                <h2 class="screen-title">माझ्या नोंदी — खर्च व कामे</h2>
                <button class="back-btn" id="btn-records-home" type="button">← मुख्य पान</button>
            </div>

            <div class="record-summary-banner">
                <div>
                    <div style="font-size:14px; font-weight:700; color:#86efac;">एकूण नोंदवलेला शेती खर्च</div>
                    <div style="font-size:12px; color:var(--text-muted);">पावडर, खत, फवारणी व मजुरीच्या नोंदी</div>
                </div>
                <div style="font-size:22px; font-weight:700; color:#fde68a;" id="rec-total-amount">₹ ०</div>
            </div>

            <div class="records-form-grid">
                <input type="text" id="rec-work-title" placeholder="कामाचे नाव (उदा. कॉपर पावडर फवारणी)">
                <input type="number" id="rec-amount" placeholder="खर्च रक्कम (₹)" min="0">
                <input type="text" id="rec-note" placeholder="टीप (उदा. प्लॉट नं. १ / पंप)">
            </div>

            <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px;">
                <button class="btn btn-green" id="btn-add-record" type="button">➕ नोंद जोडा</button>
                <button class="btn btn-muted btn-sm" id="btn-clear-records" type="button">🗑️ सर्व नोंदी पुसा</button>
            </div>

            <div class="status-msg" id="rec-status-msg"></div>
            <div class="saved-list" id="records-list"></div>
        </section>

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

    <nav class="bottom-taskbar" aria-label="मुख्य व सेव्ह केलेली पिके">
        <div class="taskbar-inner">
            <button class="taskbar-home-btn" id="taskbar-home-btn" type="button">
                <span>🏠</span>
                <span>मुख्य पान</span>
            </button>
            <div class="taskbar-crops-strip" id="taskbar-crops-strip">
                <span class="taskbar-empty-hint">पीक निवडा मधून पिके सेव्ह केल्यावर ती येथे कायम राहतील</span>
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
            let activeSpeakingBtn = null;

            const POWDER_CATALOG = {
                copper_coc: {
                    name: "ब्लिटॉक्स / कॉपर पावडर",
                    company: "टाटा रॅलिस (Tata Rallis) / क्रिस्टल",
                    packColor: "linear-gradient(135deg, #0284c7, #0369a1)",
                    packIcon: "🟦",
                    packCode: "COC 50%",
                    ingredients: "कॉपर ऑक्सिक्लोराईड ५०% WP (Copper Oxychloride)",
                    dosage: "२५ ते ३० ग्रॅम / १५ लिटर पाणी (सकाळी किंवा संध्याकाळी)",
                    price: "₹४२० ते ₹४८० (५०० ग्रॅम)",
                    advice: "छाटणीनंतर कापलेल्या भागातून बुरशी आत जाऊ नये म्हणून ही निळी पावडर अत्यंत खात्रीशीर व स्वस्त आहे.",
                    best: true
                },
                bordeaux_mix: {
                    name: "बोर्डो मिश्रण पावडर",
                    company: "इफको (IFFCO) / स्थानिक प्रमाणित",
                    packColor: "linear-gradient(135deg, #2563eb, #1e40af)",
                    packIcon: "🧪",
                    packCode: "BORDO",
                    ingredients: "कॉपर सल्फेट + चुना (Copper + Lime)",
                    dosage: "५० ते ७५ ग्रॅम / १५ लिटर पाणी (थंड वेळी)",
                    price: "₹२८० ते ₹३५० (१ किलो)",
                    advice: "बागेतील बुरशी व जिवाणूजन्य करपा रोखण्यासाठी पारंपरिक आणि दमदार उपाय.",
                    best: false
                },
                mancozeb_m45: {
                    name: "इंडोफिल एम-४५ (Indofil M-45)",
                    company: "इंडोफिल इंडस्ट्रीज (Indofil)",
                    packColor: "linear-gradient(135deg, #eab308, #ca8a04)",
                    packIcon: "🟨",
                    packCode: "M-45",
                    ingredients: "मॅन्कोझेब ७५% WP (Mancozeb 75%)",
                    dosage: "३० ते ४० ग्रॅम / १५ लिटर पाणी",
                    price: "₹४५० ते ₹५२० (१ किलो)",
                    advice: "डाऊनी मिल्ड्यू आणि करपा रोखण्यासाठी शेतकऱ्यांची सर्वात विश्वासार्ह पिवळी पावडर; सर्व पिकांवर चालते.",
                    best: true
                },
                antracol: {
                    name: "अँट्राकॉल पावडर (Antracol)",
                    company: "बायर (Bayer CropScience)",
                    packColor: "linear-gradient(135deg, #16a34a, #15803d)",
                    packIcon: "🟩",
                    packCode: "70% WP",
                    ingredients: "प्रॉपिनिब ७०% WP + झिंक (Propineb + Zinc)",
                    dosage: "३० ते ३५ ग्रॅम / १५ लिटर पाणी",
                    price: "₹७८० ते ₹८६० (१ किलो)",
                    advice: "करपा नियंत्रणासोबतच पानांना झिंक मिळाल्याने पाने हिरवीगार व जाड होतात; नवीन फुटीसाठी उत्तम.",
                    best: false
                },
                ridomil_gold: {
                    name: "रिडोमिल गोल्ड (Ridomil Gold)",
                    company: "सिंजेंटा (Syngenta)",
                    packColor: "linear-gradient(135deg, #dc2626, #991b1b)",
                    packIcon: "🟥",
                    packCode: "GOLD",
                    ingredients: "मेटॅलॅक्सिल ४% + मॅन्कोझेब ६४% WP",
                    dosage: "२५ ते ३० ग्रॅम / १५ लिटर पाणी",
                    price: "₹९५० ते ₹१,१०० (५०० ग्रॅम)",
                    advice: "ढगाळ वातावरणात डाऊनी मिल्ड्यूचा जोर वाढल्यास आतून व बाहेरून संरक्षण देणारी भारी पावडर.",
                    best: true
                },
                saaf_powder: {
                    name: "साफ पावडर (Saaf)",
                    company: "यूपीएल (UPL Limited)",
                    packColor: "linear-gradient(135deg, #0d9488, #115e59)",
                    packIcon: "💠",
                    packCode: "SAAF",
                    ingredients: "कार्बेन्डाझिम १२% + मॅन्कोझेब ६३% WP",
                    dosage: "२५ ते ३५ ग्रॅम / १५ लिटर पाणी (किंवा १० ग्रॅम/किलो बियाणे)",
                    price: "₹५८० ते ₹६५० (१ किलो)",
                    advice: "बीजप्रक्रिया, रोपांची आळवणी आणि पानांवरील ठिपके व करपा या तिन्ही कामांसाठी एकाच पॅकमध्ये उत्तम पर्याय.",
                    best: true
                },
                sulfur_kumulus: {
                    name: "कुमुलस / सल्फर पावडर",
                    company: "बीएएसएफ (BASF) / महाधन",
                    packColor: "linear-gradient(135deg, #d97706, #b45309)",
                    packIcon: "🟧",
                    packCode: "80% WDG",
                    ingredients: "पाण्यात विरघळणारे गंधक ८०% (Sulphur 80%)",
                    dosage: "३० ते ४० ग्रॅम / १५ लिटर पाणी (कडक उन्हात टाळा)",
                    price: "₹२२० ते ₹२९० (१ किलो)",
                    advice: "भुरी (पावडरी मिल्ड्यू) आणि लाल कोळी रोखण्यासाठी तसेच घडातील व फळातील गोडी वाढवण्यासाठी अत्यंत उपयुक्त.",
                    best: true
                },
                npk_19: {
                    name: "१९:१९:१९ विद्राव्य खत पावडर",
                    company: "महाधन / इफको / कोरोमंडल ग्रोमोर",
                    packColor: "linear-gradient(135deg, #7c3aed, #5b21b6)",
                    packIcon: "🟪",
                    packCode: "19:19:19",
                    ingredients: "नत्र १९% + स्फुरद १९% + पालाश १९%",
                    dosage: "७५ ते १०० ग्रॅम / १५ लिटर पाणी (फवारणी) किंवा १-२ किलो/एकर",
                    price: "₹१४० ते ₹१८० (१ किलो)",
                    advice: "वाढीच्या काळात जोमदार फुटवा व पाने हिरवी राहण्यासाठी पाण्यात विरघळून ठिबक किंवा फवारणीने द्या.",
                    best: false
                },
                potash_0050: {
                    name: "०:०:५० पोटॅश पावडर",
                    company: "महाधन / यारा (Yara) / कोरोमंडल",
                    packColor: "linear-gradient(135deg, #db2777, #9d174d)",
                    packIcon: "🩷",
                    packCode: "0:0:50",
                    ingredients: "पालाश ५०% + गंधक १७.५% (Potassium Sulphate)",
                    dosage: "७५ ते १०० ग्रॅम / १५ लिटर पाणी",
                    price: "₹१६० ते ₹२१० (१ किलो)",
                    advice: "मणी फुगवण, फळांचा आकार मोठा होणे आणि रंग व गोडी उतरण्यासाठी काढणीच्या टप्प्यात सर्वोत्तम.",
                    best: true
                },
                trichoderma_bio: {
                    name: "ट्रायकोडर्मा जैविक पावडर",
                    company: "महात्मा फुले कृषी विद्यापीठ / बायो-कंपनी",
                    packColor: "linear-gradient(135deg, #059669, #065f46)",
                    packIcon: "🌿",
                    packCode: "BIO",
                    ingredients: "ट्रायकोडर्मा व्हिरीडी (Trichoderma Viride)",
                    dosage: "५० ते १०० ग्रॅम / १५ लिटर पाणी किंवा शेणखतात मिसळून",
                    price: "₹१८० ते ₹२५० (१ किलो)",
                    advice: "काढणीच्या काळात किंवा मुळांवरील मर रोग टाळण्यासाठी पूर्णपणे सुरक्षित आणि सेंद्रिय पावडर.",
                    best: true
                }
            };

            const ALL_CROPS = [
                {
                    id: "grapes",
                    name: "द्राक्ष",
                    icon: "🍇",
                    keywords: "द्राक्ष द्राक्षे grapes draksha",
                    regions: ["दिंडोरी", "नाशिक", "निफाड", "सांगली", "तासगाव", "सोलापूर", "पुणे", "बारामती", "इंदापूर"],
                    varieties: ["थॉम्पसन सीडलेस", "सोनाका", "माणिक चमन", "शरद सीडलेस", "नाना पर्पल", "सुधाकर सीडलेस"],
                    stages: [
                        {
                            dayRange: "दिवस १ ते १५",
                            minDay: 1, maxDay: 15,
                            name: "छाटणी व डोळे फुटणे",
                            work: "गोडी बहार किंवा खरड छाटणीनंतर बागेत स्वच्छता करा. काडीवरील डोळे एकसमान फुटण्यासाठी पेस्टिंग व हलके पाणी द्या.",
                            powder: "छाटणीनंतर बुरशीचा शिरकाव रोखण्यासाठी कॉपर पावडर किंवा बोर्डो मिश्रण फवारा.",
                            powders: ["copper_coc", "bordeaux_mix", "npk_19"]
                        },
                        {
                            dayRange: "दिवस १६ ते ३५",
                            minDay: 16, maxDay: 35,
                            name: "फुटवा वाढ व घड निर्मिती",
                            work: "अतिरिक्त कमजोर फुटी काढून मजबूत घड असलेल्या काड्या ठेवा. पोंगा अवस्थेत थ्रिप्स व उडद्या किडीवर लक्ष ठेवा.",
                            powder: "डाऊनी मिल्ड्यू व करपा रोखण्यासाठी इंडोफिल M-45 किंवा अँट्राकॉल पावडर फवारा.",
                            powders: ["mancozeb_m45", "antracol", "npk_19"]
                        },
                        {
                            dayRange: "दिवस ३६ ते ५५",
                            minDay: 36, maxDay: 55,
                            name: "फुलोरा व सेटिंग अवस्था",
                            work: "फुलोरा व सेटिंग काळात बागेत अतिपाणी टाळा; फक्त वाफसा स्थिती ठेवा. घड लांबवण्यासाठी संजीवकांचे नियोजन करा.",
                            powder: "फुलोऱ्यात भुरी व डाऊनी टाळण्यासाठी सल्फर पावडर व रिडोमिल गोल्डचा संतुलित वापर करा.",
                            powders: ["ridomil_gold", "sulfur_kumulus", "saaf_powder"]
                        },
                        {
                            dayRange: "दिवस ५६ ते ९०",
                            minDay: 56, maxDay: 90,
                            name: "मणी वाढ व फुगवण अवस्था",
                            work: "मणी ३ ते ४ मिमी व ६ ते ८ मिमी झाल्यावर घड विरळणी (थिनिंग) करा जेणेकरून मणी एकसमान मोठे होतील.",
                            powder: "भुरी रोगासाठी सल्फर पावडर आणि फुगवणीसाठी ०:०:५० पोटॅश पावडरचा वापर करा.",
                            powders: ["sulfur_kumulus", "potash_0050", "mancozeb_m45"]
                        },
                        {
                            dayRange: "दिवस ९१ ते १२५",
                            minDay: 91, maxDay: 125,
                            name: "गोडी उतरणे व काढणी",
                            work: "मण्यांमध्ये साखर (ब्रिक्स) उतरताना पाणी हळूहळू कमी करा. खराब मणी काढून घड स्वच्छ करा व काढणी करा.",
                            powder: "काढणीपूर्वी १५-२० दिवस रासायनिक पावडर बंद करा; फक्त ट्रायकोडर्मा जैविक पावडर व ०:०:५० वापरा.",
                            powders: ["trichoderma_bio", "potash_0050"]
                        }
                    ]
                },
                {
                    id: "onion",
                    name: "कांदा",
                    icon: "🧅",
                    keywords: "कांदा कांदे onion kanda",
                    regions: ["दिंडोरी", "नाशिक", "निफाड", "चांदवड", "येवला", "अहमदनगर", "पुणे", "सोलापूर"],
                    varieties: ["एन-५३ (लाल)", "भीमा सुपर", "भीमा किरण", "भीमा शक्ती", "पंचगंगा", "फुले समर्थ"],
                    stages: [
                        {
                            dayRange: "दिवस १ ते २०",
                            minDay: 1, maxDay: 20,
                            name: "रोप पुनर्लागवड व मुळे धरणे",
                            work: "गादी वाफ्यावर तयार झालेली ४०-४५ दिवसांची निरोगी रोपे शेतात लावा. लागवडीनंतर लगेच हलके पाणी द्या.",
                            powder: "लागवडीपूर्वी रोपांची मुळे साफ पावडर किंवा ट्रायकोडर्मा द्रावणात बुडवून लावा.",
                            powders: ["saaf_powder", "trichoderma_bio"]
                        },
                        {
                            dayRange: "दिवस २१ ते ५५",
                            minDay: 21, maxDay: 55,
                            name: "पातीची जोमदार वाढ",
                            work: "खुरपणी करून शेत तणमुक्त ठेवा. नियमित ८-१० दिवसांनी पाणी द्या व पातीवर थ्रिप्स तपासा.",
                            powder: "करपा रोखण्यासाठी इंडोफिल M-45 किंवा अँट्राकॉल पावडर व वाढीसाठी १९:१९:१९ द्या.",
                            powders: ["mancozeb_m45", "antracol", "npk_19"]
                        },
                        {
                            dayRange: "दिवस ५६ ते ८५",
                            minDay: 56, maxDay: 85,
                            name: "कांदा पोसणे (गाठा भरणे)",
                            work: "जमिनीत कांद्याचा गाठा फुगताना पाण्याचा ताण पडू देऊ नका आणि तण होऊ देऊ नका.",
                            powder: "जांभळा करपा रोखण्यासाठी कॉपर पावडर व गाठा भरणे यासाठी ०:०:५० पोटॅश पावडर वापरा.",
                            powders: ["copper_coc", "potash_0050", "saaf_powder"]
                        },
                        {
                            dayRange: "दिवस ८६ ते ११०",
                            minDay: 86, maxDay: 110,
                            name: "मान मोडणे व काढणी",
                            work: "५०% कांद्याची मान नैसर्गिकरीत्या पडल्यावर पाणी बंद करा. कांदा काढून ३-४ दिवस सुकवा.",
                            powder: "काढणीपूर्वी १० दिवस रासायनिक पावडर बंद ठेवा व सावलीत कांदा वाळवून साठवा.",
                            powders: ["trichoderma_bio"]
                        }
                    ]
                },
                {
                    id: "tomato",
                    name: "टोमॅटो",
                    icon: "🍅",
                    keywords: "टोमॅटो टमाटर tomato",
                    regions: ["दिंडोरी", "नाशिक", "जुन्नर", "पुणे", "अहमदनगर", "सातारा"],
                    varieties: ["अभिनव", "अर्का रक्षक", "भाग्यश्री", "वैशाली", "धनश्री", "साहो"],
                    stages: [
                        {
                            dayRange: "दिवस १ ते २०",
                            minDay: 1, maxDay: 20,
                            name: "लागवड व मुळे स्थिर होणे",
                            work: "मल्चिंग पेपर व ठिबक सिंचनावर रोपांची लागवड करा. मर रोगापासून बचावासाठी पाण्याचा निचरा नीट ठेवा.",
                            powder: "लागवडीनंतर आळवणीसाठी कॉपर पावडर किंवा ट्रायकोडर्मा पावडर वापरा.",
                            powders: ["copper_coc", "trichoderma_bio", "npk_19"]
                        },
                        {
                            dayRange: "दिवस २१ ते ४५",
                            minDay: 21, maxDay: 45,
                            name: "फांद्या वाढ व आधार (बांधणी)",
                            work: "झाडांना बांबू व तारेचा आधार देऊन बांधणी करा. जमिनीलगतची जुनी पाने काढा.",
                            powder: "लवकर व उशिरा येणाऱ्या करप्यासाठी इंडोफिल M-45 किंवा अँट्राकॉल पावडर फवारा.",
                            powders: ["mancozeb_m45", "antracol", "npk_19"]
                        },
                        {
                            dayRange: "दिवस ४६ ते ७०",
                            minDay: 46, maxDay: 70,
                            name: "फुलोरा व फळधारणा",
                            work: "फुले गळू नयेत म्हणून ठिबकद्वारे संतुलित पाणी द्या.",
                            powder: "करपा व बुरशीसाठी रिडोमिल गोल्ड किंवा साफ पावडर फवारा.",
                            powders: ["ridomil_gold", "saaf_powder", "sulfur_kumulus"]
                        },
                        {
                            dayRange: "दिवस ७१ ते ११५",
                            minDay: 71, maxDay: 115,
                            name: "फळे भरणे व तोडणी",
                            work: "फळांना लाल रंग येण्यास सुरुवात झाल्यावर दर ३-४ दिवसांनी तोडणी करा.",
                            powder: "फळांचा आकार व चमक वाढवण्यासाठी ०:०:५० पोटॅश व सुरक्षित जैविक पावडर वापरा.",
                            powders: ["potash_0050", "trichoderma_bio"]
                        }
                    ]
                }
            ];

            function buildGenericCropStages(cropName) {
                return [
                    {
                        dayRange: "दिवस १ ते २०",
                        minDay: 1, maxDay: 20,
                        name: "पेरणी / लागवड व उगवण",
                        work: cropName + " पिकासाठी जमीन भुसभुशीत करून निरोगी बियाणे किंवा रोपांची लागवड करा. सुरुवातीला हलके व नियमित पाणी द्या.",
                        powder: "बियाणे किंवा रोपांना साफ पावडर किंवा ट्रायकोडर्मा पावडरची बीजप्रक्रिया करा.",
                        powders: ["saaf_powder", "trichoderma_bio", "npk_19"]
                    },
                    {
                        dayRange: "दिवस २१ ते ५०",
                        minDay: 21, maxDay: 50,
                        name: "जोमदार वाढ व मशागत",
                        work: cropName + " पिकातील तण खुरपणी करून काढा. पानांवर रसशोषक कीड किंवा अळीचा प्रादुर्भाव तपासा.",
                        powder: "करपा व बुरशी रोखण्यासाठी इंडोफिल M-45 किंवा अँट्राकॉल पावडर फवारा.",
                        powders: ["mancozeb_m45", "antracol", "npk_19"]
                    },
                    {
                        dayRange: "दिवस ५१ ते ८०",
                        minDay: 51, maxDay: 80,
                        name: "फुलोरा व फळ/दाणे भरणे",
                        work: "फुलोरा व उत्पादनाच्या टप्प्यात शेतात ओलावा टिकवून ठेवा; अतिपाणी किंवा ताण टाळा.",
                        powder: "भुरी व करप्यासाठी सल्फर पावडर किंवा रिडोमिल गोल्ड पावडर वापरा.",
                        powders: ["sulfur_kumulus", "ridomil_gold", "saaf_powder"]
                    },
                    {
                        dayRange: "दिवस ८१ ते ११५",
                        minDay: 81, maxDay: 115,
                        name: "पक्वता व काढणी",
                        work: cropName + " पीक पूर्ण पक्व झाल्यावर योग्य वेळी काढणी व प्रतवारी करा.",
                        powder: "दाणे/फळे चांगली भरण्यासाठी ०:०:५० पोटॅश द्या व काढणीपूर्वी १० दिवस रासायनिक पावडर बंद ठेवा.",
                        powders: ["potash_0050", "trichoderma_bio"]
                    }
                ];
            }

            const EXTRA_CROPS_META = [
                { id: "cabbage", name: "कोबी", icon: "🥬", keywords: "कोबी पत्ता कोबी cabbage kobi", regions: ["दिंडोरी", "नाशिक", "पुणे", "सातारा", "अहमदनगर"], varieties: ["गोल्डन एकर", "प्राईड ऑफ इंडिया", "सेंट", "ग्रीन एक्सप्रेस"] },
                { id: "cauliflower", name: "फ्लॉवर", icon: "🥦", keywords: "फ्लॉवर फुलकोबी cauliflower flower", regions: ["दिंडोरी", "नाशिक", "पुणे", "सातारा", "कोल्हापूर"], varieties: ["स्नोबॉल-१६", "पुसा दिपाली", "गिरिजा", "व्हाईट मार्व्हल"] },
                { id: "sugarcane", name: "ऊस", icon: "🎋", keywords: "ऊस उस sugarcane oos", regions: ["कोल्हापूर", "सांगली", "सातारा", "पुणे", "सोलापूर", "अहमदनगर", "नाशिक", "दिंडोरी"], varieties: ["को-८६०३२", "कोएम-०२६५ (फुले २६५)", "को-९२००५", "व्हीएसआय-८००५"] },
                { id: "soybean", name: "सोयाबीन", icon: "🫘", keywords: "सोयाबीन soybean soyabean", regions: ["लातूर", "नांदेड", "परभणी", "अकोला", "अमरावती", "यवतमाळ", "बुलढाणा", "नाशिक", "दिंडोरी"], varieties: ["जेएस-३३५", "फुले संगम (केडीएस-७२६)", "फुले किमया", "एमएयूएस-१५८"] },
                { id: "wheat", name: "गहू", icon: "🌾", keywords: "गहू गहु wheat gahu", regions: ["नाशिक", "दिंडोरी", "अहमदनगर", "पुणे", "जळगाव", "नागपूर", "अकोला"], varieties: ["त्र्यंबक", "तपोवन", "फुले समाधान", "लोक-१", "एचडी-२१८९"] },
                { id: "gram", name: "हरभरा", icon: "🫛", keywords: "हरभरा चणा gram chana harbhara", regions: ["अहमदनगर", "सोलापूर", "लातूर", "अकोला", "अमरावती", "नाशिक", "दिंडोरी"], varieties: ["विजय", "दिग्विजय", "फुले विक्रम", "जाकी-९२१८"] },
                { id: "maize", name: "मका", icon: "🌽", keywords: "मका मक्का maize corn maka", regions: ["नाशिक", "दिंडोरी", "जळगाव", "औरंगाबाद", "छत्रपती संभाजीनगर", "अहमदनगर"], varieties: ["राजर्षी", "फुले महर्षी", "पायोनियर", "बायो-९६८१"] },
                { id: "cotton", name: "कापूस", icon: "☁️", keywords: "कापूस कापुस cotton kapus", regions: ["जळगाव", "धुळे", "अकोला", "अमरावती", "यवतमाळ", "नागपूर", "वर्धा", "जालना", "परभणी"], varieties: ["अजित-१५५", "राशी-६५९", "ब्रम्हा", "फुले तरंग"] },
                { id: "pomegranate", name: "डाळिंब", icon: "🍎", keywords: "डाळिंब डाळिंबे pomegranate dalimb", regions: ["सोलापूर", "सांगोला", "नाशिक", "अहमदनगर", "पुणे", "सांगली"], varieties: ["भगवा", "सुपर भगवा", "गणेश", "मृदुला"] },
                { id: "banana", name: "केळी", icon: "🍌", keywords: "केळी केळे banana keli", regions: ["जळगाव", "रावेर", "नांदेड", "सोलापूर", "कोल्हापूर"], varieties: ["ग्रँड नैन (G-9)", "श्रीमंती", "बसवराई"] },
                { id: "mango", name: "आंबा", icon: "🥭", keywords: "आंबा आंबे हापूस केशर mango amba", regions: ["रत्नागिरी", "सिंधुदुर्ग", "रायगड", "नाशिक", "औरंगाबाद", "पालघर"], varieties: ["हापूस", "केशर", "पायरी", "रत्ना"] },
                { id: "orange", name: "संत्रा", icon: "🍊", keywords: "संत्रा संत्री मोसंबी orange santra", regions: ["नागपूर", "अमरावती", "वर्धा", "जालना", "औरंगाबाद"], varieties: ["नागपुरी संत्रा", "न्यूसेलर मोसंबी", "फुले मोसंबी"] },
                { id: "chilli", name: "मिरची", icon: "🌶️", keywords: "मिरची मिरच्या chilli mirchi", regions: ["नंदुरबार", "धुळे", "जळगाव", "नाशिक", "दिंडोरी", "कोल्हापूर", "सांगली"], varieties: ["अग्निरेखा", "तेजस्विनी", "पुसा ज्वाला", "संकेश्वरी"] },
                { id: "brinjal", name: "वांगी", icon: "🍆", keywords: "वांगी वांगे brinjal vangi", regions: ["नाशिक", "दिंडोरी", "पुणे", "अहमदनगर", "सोलापूर", "जळगाव"], varieties: ["मांजरी गोटा", "फुले हरित", "कृष्णा", "पंचगंगा"] },
                { id: "potato", name: "बटाटा", icon: "🥔", keywords: "बटाटा बटाटे potato batata", regions: ["पुणे", "आंबेगाव", "खेड", "सातारा", "नाशिक"], varieties: ["कुफरी ज्योती", "कुफरी पुखराज", "कुफरी बहार"] },
                { id: "groundnut", name: "भुईमूग", icon: "🥜", keywords: "भुईमूग शेंगदाणा groundnut bhuimug", regions: ["कोल्हापूर", "सांगली", "सातारा", "धुळे", "जळगाव", "नाशिक", "दिंडोरी"], varieties: ["फुले प्रगती", "टीएजी-२४", "फुले उन्नती"] },
                { id: "turmeric", name: "हळद", icon: "🟡", keywords: "हळद turmeric halad", regions: ["सांगली", "हिंगोली", "नांदेड", "सातारा", "वाशिम"], varieties: ["सेलम", "फुले स्वरूपा", "राजापुरी", "कृष्णा"] },
                { id: "ginger", name: "आले", icon: "🫚", keywords: "आले अद्रक ginger ale", regions: ["सातारा", "औरंगाबाद", "जालना", "पुणे", "नाशिक"], varieties: ["माहीम", "वरदा", "रिओ-डी-जानेरो"] },
                { id: "jowar", name: "ज्वारी", icon: "🌿", keywords: "ज्वारी jowar jwari", regions: ["सोलापूर", "अहमदनगर", "पुणे", "बीड", "उस्मानाबाद", "धाराशिव", "सांगली"], varieties: ["मालदांडी ३५-१", "फुले वसुधा", "फुले रेवती"] },
                { id: "bajra", name: "बाजरी", icon: "🌱", keywords: "बाजरी bajra bajri", regions: ["नाशिक", "दिंडोरी", "अहमदनगर", "धुळे", "जळगाव", "पुणे"], varieties: ["आदिशक्ती", "फुले महाशक्ती", "शांती"] },
                { id: "rice", name: "भात (तांदूळ)", icon: "🍚", keywords: "भात तांदूळ rice bhat", regions: ["ठाणे", "पालघर", "रायगड", "रत्नागिरी", "सिंधुदुर्ग", "कोल्हापूर", "गोंदिया", "भंडारा", "इगतपुरी", "दिंडोरी"], varieties: ["इंद्रायणी", "कोलम", "आंबेमोहोर", "रत्नागिरी-२४"] },
                { id: "watermelon", name: "कलिंगड", icon: "🍉", keywords: "कलिंगड टरबूज watermelon kalingad", regions: ["नाशिक", "अहमदनगर", "सोलापूर", "पुणे", "जळगाव"], varieties: ["शुगर बेबी", "अर्का माणिक", "किरण"] },
                { id: "okra", name: "भेंडी", icon: "🥒", keywords: "भेंडी okra bhendi", regions: ["नाशिक", "दिंडोरी", "पुणे", "ठाणे", "अहमदनगर"], varieties: ["परभणी क्रांती", "अर्का अनामिका", "फुले उत्कर्षा"] }
            ];

            EXTRA_CROPS_META.forEach(item => {
                ALL_CROPS.push({
                    id: item.id,
                    name: item.name,
                    icon: item.icon,
                    keywords: item.keywords,
                    regions: item.regions,
                    varieties: item.varieties,
                    stages: buildGenericCropStages(item.name)
                });
            });

            let savedCropsMap = {};
            let currentDetailCropId = null;
            let currentDetailStageIdx = 0;
            let detectedRegionText = "";
            let farmRecords = [];

            function loadFarmRecords() {
                try {
                    const raw = localStorage.getItem("kisan_farm_records");
                    if (raw) {
                        const parsed = JSON.parse(raw);
                        if (Array.isArray(parsed)) {
                            farmRecords = parsed;
                        }
                    }
                } catch (e) {
                    farmRecords = [];
                }
            }

            function saveFarmRecords() {
                try {
                    localStorage.setItem("kisan_farm_records", JSON.stringify(farmRecords));
                } catch (e) {}
            }

            function renderFarmRecords() {
                const listEl = document.getElementById("records-list");
                const totalEl = document.getElementById("rec-total-amount");
                if (!listEl || !totalEl) return;

                let total = 0;
                listEl.innerHTML = "";

                if (farmRecords.length === 0) {
                    totalEl.innerText = "₹ ०";
                    listEl.innerHTML = "<div style='color:var(--text-muted); font-size:13px;'>अजून कोणतीही खर्च किंवा कामाची नोंद केलेली नाही.</div>";
                    return;
                }

                farmRecords.forEach((rec, idx) => {
                    const amt = Number(rec.amount || 0);
                    total += amt;

                    const row = document.createElement("div");
                    row.className = "saved-item";

                    const left = document.createElement("span");
                    const notePart = rec.note ? " • " + rec.note : "";
                    left.innerHTML = "<strong>" + escapeHtml(rec.title) + "</strong>" +
                        escapeHtml(notePart) + " — <strong>₹ " + amt.toLocaleString("mr-IN") + "</strong>";

                    const delBtn = document.createElement("button");
                    delBtn.type = "button";
                    delBtn.className = "btn btn-danger btn-sm";
                    delBtn.innerText = "काढा";
                    delBtn.addEventListener("click", function () {
                        farmRecords.splice(idx, 1);
                        saveFarmRecords();
                        renderFarmRecords();
                    });

                    row.appendChild(left);
                    row.appendChild(delBtn);
                    listEl.appendChild(row);
                });

                totalEl.innerText = "₹ " + total.toLocaleString("mr-IN");
            }

            function addFarmRecord() {
                const titleInput = document.getElementById("rec-work-title");
                const amtInput = document.getElementById("rec-amount");
                const noteInput = document.getElementById("rec-note");
                const msgEl = document.getElementById("rec-status-msg");

                const title = (titleInput.value || "").trim();
                const amount = Number(amtInput.value || 0);
                const note = (noteInput.value || "").trim();

                if (!title) {
                    msgEl.innerText = "कृपया कामाचे किंवा पावडरचे नाव टाका.";
                    return;
                }

                farmRecords.unshift({
                    title: title,
                    amount: amount >= 0 ? amount : 0,
                    note: note,
                    date: formatMarathiTodayDate()
                });
                saveFarmRecords();
                titleInput.value = "";
                amtInput.value = "";
                noteInput.value = "";
                msgEl.innerText = "नोंद साठवली आहे.";
                renderFarmRecords();
            }

            function openRecordsScreen() {
                currentDetailCropId = null;
                hideAllScreens();
                renderBottomTaskbar();
                document.getElementById("records-screen").classList.add("active");
                document.getElementById("rec-status-msg").innerText = "";
                renderFarmRecords();
            }

            function todayIsoDate() {
                const d = new Date();
                const m = String(d.getMonth() + 1).padStart(2, "0");
                const day = String(d.getDate()).padStart(2, "0");
                return d.getFullYear() + "-" + m + "-" + day;
            }

            function formatMarathiTodayDate() {
                const d = new Date();
                const day = d.getDate();
                const months = ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"];
                return day + " " + months[d.getMonth()] + " " + d.getFullYear();
            }

            function calcDaysElapsed(startDateStr) {
                if (!startDateStr) return 1;
                const start = new Date(startDateStr + "T00:00:00");
                const now = new Date();
                const todayZero = new Date(now.getFullYear(), now.getMonth(), now.getDate());
                const diff = Math.floor((todayZero - start) / (1000 * 60 * 60 * 24)) + 1;
                return diff >= 1 ? diff : 1;
            }

            function getAutoStageIndexForDays(crop, days) {
                if (!crop || !Array.isArray(crop.stages)) return 0;
                for (let i = 0; i < crop.stages.length; i++) {
                    const st = crop.stages[i];
                    if (days >= st.minDay && days <= st.maxDay) {
                        return i;
                    }
                }
                return crop.stages.length - 1;
            }

            async function loadSavedCropsFromServer() {
                try {
                    const rawLocal = localStorage.getItem("kisan_saved_crops_map");
                    if (rawLocal) {
                        const parsed = JSON.parse(rawLocal);
                        if (parsed && typeof parsed === "object") {
                            savedCropsMap = parsed;
                        }
                    }
                } catch (e) {}

                try {
                    const res = await fetch("/api/saved-crops");
                    if (res.ok) {
                        const data = await res.json();
                        const list = data.crops || [];
                        if (list.length > 0) {
                            const freshMap = {};
                            list.forEach(row => {
                                freshMap[row.crop_id] = {
                                    crop_id: row.crop_id,
                                    variety: row.variety || "",
                                    start_date: row.start_date || todayIsoDate(),
                                    stage_index: Number(row.stage_index || 0),
                                    notes: row.notes || ""
                                };
                            });
                            savedCropsMap = freshMap;
                            localStorage.setItem("kisan_saved_crops_map", JSON.stringify(savedCropsMap));
                        }
                    }
                } catch (e) {}

                updateSelectedCountLabel();
                renderBottomTaskbar();
            }

            async function saveCropsToServer() {
                const statusEl = document.getElementById("crop-save-status");
                const items = Object.values(savedCropsMap);
                try {
                    localStorage.setItem("kisan_saved_crops_map", JSON.stringify(savedCropsMap));
                } catch (e) {}

                try {
                    const res = await fetch("/api/saved-crops", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ crops: items })
                    });
                    if (res.ok) {
                        statusEl.innerText = "निवडलेली पिके कायमस्वरूपी सेव्ह झाली! आता बॅक गेल्यासही टास्क बारमध्ये राहतील.";
                    } else {
                        statusEl.innerText = "पिके सेव्ह केली आहेत.";
                    }
                } catch (e) {
                    statusEl.innerText = "पिके सेव्ह केली आहेत.";
                }
                renderBottomTaskbar();
            }

            function updateSelectedCountLabel() {
                const lbl = document.getElementById("selected-count-label");
                if (lbl) {
                    lbl.innerText = "निवडलेली पिके: " + Object.keys(savedCropsMap).length;
                }
            }

            function toggleCropSelection(cropId) {
                const crop = ALL_CROPS.find(c => c.id === cropId);
                if (!crop) return;

                if (savedCropsMap[cropId]) {
                    delete savedCropsMap[cropId];
                } else {
                    savedCropsMap[cropId] = {
                        crop_id: cropId,
                        variety: crop.varieties[0] || "",
                        start_date: todayIsoDate(),
                        stage_index: 0,
                        notes: ""
                    };
                }
                updateSelectedCountLabel();
                renderCropGrid();
                renderBottomTaskbar();
            }

            function renderBottomTaskbar() {
                const strip = document.getElementById("taskbar-crops-strip");
                if (!strip) return;
                strip.innerHTML = "";

                const ids = Object.keys(savedCropsMap);
                if (ids.length === 0) {
                    const hint = document.createElement("span");
                    hint.className = "taskbar-empty-hint";
                    hint.innerText = "पीक निवडा मधून पिके सेव्ह केल्यावर ती येथे कायम राहतील";
                    strip.appendChild(hint);
                    return;
                }

                ids.forEach(id => {
                    const crop = ALL_CROPS.find(c => c.id === id);
                    if (!crop) return;

                    const chip = document.createElement("button");
                    chip.type = "button";
                    chip.className = "taskbar-crop-chip" + (currentDetailCropId === id ? " active-crop" : "");

                    const pic = document.createElement("span");
                    pic.className = "taskbar-crop-pic";
                    pic.innerText = crop.icon;

                    const lbl = document.createElement("span");
                    lbl.className = "taskbar-crop-label";
                    lbl.innerText = crop.name;

                    chip.appendChild(pic);
                    chip.appendChild(lbl);
                    chip.addEventListener("click", function () {
                        openCropDetail(crop.id);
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
                    const aSel = savedCropsMap[a.id] ? 2 : 0;
                    const bSel = savedCropsMap[b.id] ? 2 : 0;
                    const aReg = isRegionalCrop(a, detectedRegionText) ? 1 : 0;
                    const bReg = isRegionalCrop(b, detectedRegionText) ? 1 : 0;
                    return (bSel + bReg) - (aSel + aReg);
                });

                grid.innerHTML = "";
                if (filtered.length === 0) {
                    grid.innerHTML = "<div style='color:var(--text-muted); font-size:14px;'>हे पीक सापडले नाही; दुसरे नाव टाकून पहा.</div>";
                    return;
                }

                filtered.forEach(crop => {
                    const isSel = Boolean(savedCropsMap[crop.id]);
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

            function openCropDetail(cropId) {
                const crop = ALL_CROPS.find(c => c.id === cropId);
                if (!crop) return;

                if (!savedCropsMap[cropId]) {
                    savedCropsMap[cropId] = {
                        crop_id: cropId,
                        variety: crop.varieties[0] || "",
                        start_date: todayIsoDate(),
                        stage_index: 0,
                        notes: ""
                    };
                }

                currentDetailCropId = cropId;
                const record = savedCropsMap[cropId];

                hideAllScreens();
                document.getElementById("crop-detail-screen").classList.add("active");
                renderBottomTaskbar();

                document.getElementById("cd-screen-title").innerText = crop.name + " — स्टेज व पावडर मार्गदर्शन";
                document.getElementById("cd-big-icon").innerText = crop.icon;
                document.getElementById("cd-crop-name").innerText = crop.name;
                document.getElementById("cd-today-date-line").innerText = "आजची तारीख: " + formatMarathiTodayDate();

                const varSel = document.getElementById("cd-variety-select");
                varSel.innerHTML = "";
                crop.varieties.forEach(v => {
                    const opt = document.createElement("option");
                    opt.value = v;
                    opt.innerText = v;
                    if (v === record.variety) opt.selected = true;
                    varSel.appendChild(opt);
                });

                const dateInput = document.getElementById("cd-start-date");
                dateInput.value = record.start_date || todayIsoDate();

                const stageSel = document.getElementById("cd-stage-select");
                stageSel.innerHTML = "";
                crop.stages.forEach((st, idx) => {
                    const opt = document.createElement("option");
                    opt.value = String(idx);
                    opt.innerText = st.dayRange + " : " + st.name;
                    stageSel.appendChild(opt);
                });

                const days = calcDaysElapsed(dateInput.value);
                const autoIdx = getAutoStageIndexForDays(crop, days);
                currentDetailStageIdx = autoIdx;
                stageSel.value = String(currentDetailStageIdx);
                document.getElementById("cd-save-msg").innerText =
                    "तारखेनुसार आजचा दिवस " + days + " आहे; '" + crop.stages[autoIdx].name + "' ही स्टेज निवडली आहे.";

                renderCropDetailStageContent();
                window.scrollTo({ top: 0, behavior: "smooth" });
            }

            function renderPowderCardsForStage(stage) {
                const wrap = document.getElementById("cd-powder-cards");
                if (!wrap) return;
                wrap.innerHTML = "";

                const ids = Array.isArray(stage.powders) && stage.powders.length > 0
                    ? stage.powders
                    : ["mancozeb_m45", "saaf_powder"];

                ids.forEach(pid => {
                    const p = POWDER_CATALOG[pid];
                    if (!p) return;

                    const card = document.createElement("div");
                    card.className = "powder-card" + (p.best ? " best-pick" : "");

                    if (p.best) {
                        const rib = document.createElement("span");
                        rib.className = "best-ribbon";
                        rib.innerText = "खास शिफारस";
                        card.appendChild(rib);
                    }

                    const top = document.createElement("div");
                    top.className = "powder-top";

                    const pack = document.createElement("div");
                    pack.className = "powder-pack-photo";
                    pack.style.background = p.packColor;
                    pack.innerHTML = "<span>" + p.packIcon + "</span><span class='powder-pack-tag'>" + escapeHtml(p.packCode) + "</span>";

                    const info = document.createElement("div");
                    info.innerHTML =
                        "<div class='powder-title'>" + escapeHtml(p.name) + "</div>" +
                        "<div class='powder-company'>कंपनी: " + escapeHtml(p.company) + "</div>" +
                        "<div class='powder-price-pill'>बाजारभाव: " + escapeHtml(p.price) + "</div>";

                    top.appendChild(pack);
                    top.appendChild(info);

                    const ing = document.createElement("div");
                    ing.className = "powder-meta-row";
                    ing.innerHTML = "<strong>घटक (Content):</strong> " + escapeHtml(p.ingredients);

                    const dos = document.createElement("div");
                    dos.className = "powder-meta-row";
                    dos.innerHTML = "<strong>प्रमाण व वेळ:</strong> " + escapeHtml(p.dosage);

                    const adv = document.createElement("div");
                    adv.className = "powder-advice-line";
                    adv.innerHTML = "<strong>सल्ला:</strong> " + escapeHtml(p.advice);

                    const spk = document.createElement("button");
                    spk.type = "button";
                    spk.className = "speaker-btn";
                    spk.style.alignSelf = "flex-start";
                    spk.innerText = "🔊 ही पावडर माहिती ऐका";
                    spk.addEventListener("click", function () {
                        const msg = p.name + ", कंपनी " + p.company + ". यातील घटक " + p.ingredients +
                            ". प्रमाण " + p.dosage + ". अंदाजे बाजारभाव " + p.price + ". सल्ला: " + p.advice;
                        speakMarathiText(msg, spk);
                    });

                    card.appendChild(top);
                    card.appendChild(ing);
                    card.appendChild(dos);
                    card.appendChild(adv);
                    card.appendChild(spk);
                    wrap.appendChild(card);
                });
            }

            function renderCropDetailStageContent() {
                const crop = ALL_CROPS.find(c => c.id === currentDetailCropId);
                if (!crop) return;

                const dateVal = document.getElementById("cd-start-date").value || todayIsoDate();
                const days = calcDaysElapsed(dateVal);
                document.getElementById("cd-days-badge").innerText = "आजचा दिवस: दिवस " + days;

                const tabsWrap = document.getElementById("cd-stage-tabs");
                tabsWrap.innerHTML = "";
                crop.stages.forEach((st, idx) => {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "stage-tab-btn" + (idx === currentDetailStageIdx ? " active" : "");
                    btn.innerText = st.dayRange + " • " + st.name;
                    btn.addEventListener("click", function () {
                        currentDetailStageIdx = idx;
                        document.getElementById("cd-stage-select").value = String(idx);
                        renderCropDetailStageContent();
                    });
                    tabsWrap.appendChild(btn);
                });

                const stage = crop.stages[currentDetailStageIdx] || crop.stages[0];
                document.getElementById("cd-powder-section-title").innerText =
                    "आजची स्टेज (" + stage.name + ") — पावडर व कंपन्या";
                document.getElementById("cd-powder-general-note").innerText = stage.powder;

                renderPowderCardsForStage(stage);

                document.getElementById("cd-stage-work-title").innerText =
                    "सध्याच्या स्टेजमध्ये शेतात काय करावे? (" + stage.dayRange + ")";
                document.getElementById("cd-stage-work-text").innerText = stage.work;

                const tlList = document.getElementById("cd-timeline-list");
                tlList.innerHTML = "";
                crop.stages.forEach((st, idx) => {
                    const box = document.createElement("div");
                    box.className = "timeline-step";

                    const head = document.createElement("div");
                    head.className = "timeline-step-head";

                    const t = document.createElement("span");
                    t.className = "timeline-step-title";
                    t.innerText = "टप्पा " + (idx + 1) + " (" + st.dayRange + "): " + st.name;

                    const spk = document.createElement("button");
                    spk.type = "button";
                    spk.className = "speaker-btn";
                    spk.innerText = "🔊 ऐका";
                    spk.addEventListener("click", function () {
                        const text = crop.name + " पिकाचा टप्पा " + (idx + 1) + ", " + st.dayRange + ", अवस्था " + st.name + ". " + st.work + " पावडर व फवारणी: " + st.powder;
                        speakMarathiText(text, spk);
                    });

                    const desc = document.createElement("div");
                    desc.style.fontSize = "13px";
                    desc.style.color = "var(--text-main)";
                    desc.innerText = st.work + " | फवारणी: " + st.powder;

                    head.appendChild(t);
                    head.appendChild(spk);
                    box.appendChild(head);
                    box.appendChild(desc);
                    tlList.appendChild(box);
                });
            }

            async function saveCurrentCropDetail() {
                if (!currentDetailCropId) return;
                const variety = document.getElementById("cd-variety-select").value;
                const startDate = document.getElementById("cd-start-date").value || todayIsoDate();
                const stageIdx = Number(document.getElementById("cd-stage-select").value || 0);

                savedCropsMap[currentDetailCropId] = {
                    crop_id: currentDetailCropId,
                    variety: variety,
                    start_date: startDate,
                    stage_index: stageIdx,
                    notes: ""
                };

                await saveCropsToServer();
                document.getElementById("cd-save-msg").innerText = "या पिकाची तारीख, स्टेज व जात सेव्ह केली आहे.";
            }

            async function removeCurrentCropFromSaved() {
                if (!currentDetailCropId) return;
                delete savedCropsMap[currentDetailCropId];
                currentDetailCropId = null;
                await saveCropsToServer();
                updateSelectedCountLabel();
                goHome();
            }

            function detectCropRegionByGps() {
                const titleEl = document.getElementById("crop-loc-title");
                const subEl = document.getElementById("crop-loc-sub");

                if (!navigator.geolocation) {
                    titleEl.innerText = "सर्व पिकांची यादी";
                    subEl.innerText = "पिके निवडून 'पिके सेव्ह करा' दाबा.";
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
                                    subEl.innerText = "पिके निवडून 'पिके सेव्ह करा' दाबा; ती कायम टास्क बारमध्ये राहतील.";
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
                        subEl.innerText = "पिके निवडून 'पिके सेव्ह करा' दाबा.";
                        renderCropGrid();
                    },
                    { enableHighAccuracy: true, timeout: 9000, maximumAge: 60000 }
                );
            }

            function stopAllSpeech() {
                if ("speechSynthesis" in window) {
                    window.speechSynthesis.cancel();
                }
                if (activeSpeakingBtn) {
                    activeSpeakingBtn.classList.remove("speaking");
                    activeSpeakingBtn.innerText = activeSpeakingBtn.dataset.origLabel || "🔊 ऐका";
                    activeSpeakingBtn = null;
                }
            }

            function speakMarathiText(text, btnEl) {
                if (!("speechSynthesis" in window)) {
                    return;
                }
                const wasSameBtn = activeSpeakingBtn === btnEl;
                stopAllSpeech();
                if (wasSameBtn) {
                    return;
                }

                if (btnEl) {
                    if (!btnEl.dataset.origLabel) {
                        btnEl.dataset.origLabel = btnEl.innerText;
                    }
                    btnEl.classList.add("speaking");
                    btnEl.innerText = "⏹️ थांबवा";
                    activeSpeakingBtn = btnEl;
                }

                const utter = new SpeechSynthesisUtterance(text);
                utter.lang = "mr-IN";
                utter.rate = 0.92;
                utter.onend = function () {
                    stopAllSpeech();
                };
                utter.onerror = function () {
                    stopAllSpeech();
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
                stopAllSpeech();
                document.getElementById("home-screen").classList.remove("active");
                document.getElementById("weather-screen").classList.remove("active");
                document.getElementById("crop-screen").classList.remove("active");
                document.getElementById("crop-detail-screen").classList.remove("active");
                document.getElementById("records-screen").classList.remove("active");
                document.getElementById("survey-screen").classList.remove("active");
            }

            function goHome() {
                currentDetailCropId = null;
                hideAllScreens();
                renderBottomTaskbar();
                document.getElementById("home-screen").classList.add("active");
                window.scrollTo({ top: 0, behavior: "smooth" });
            }

            function openWeather() {
                currentDetailCropId = null;
                hideAllScreens();
                renderBottomTaskbar();
                document.getElementById("weather-screen").classList.add("active");
                fetchLiveLocationWeather();
            }

            function openCropPicker() {
                currentDetailCropId = null;
                hideAllScreens();
                renderBottomTaskbar();
                document.getElementById("crop-screen").classList.add("active");
                document.getElementById("crop-save-status").innerText = "";
                updateSelectedCountLabel();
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
                            statusEl.innerText = "आजचे हवामान अपडेट केले आहे.";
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
                currentDetailCropId = null;
                hideAllScreens();
                renderBottomTaskbar();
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
                loadFarmRecords();
                loadSavedCropsFromServer();

                document.getElementById("btn-open-survey").addEventListener("click", openLandSurvey);
                document.getElementById("btn-weather").addEventListener("click", openWeather);
                document.getElementById("btn-weather-home").addEventListener("click", goHome);
                document.getElementById("btn-w-refresh").addEventListener("click", fetchLiveLocationWeather);

                document.getElementById("btn-speak-weather").addEventListener("click", function () {
                    const place = document.getElementById("w-place-title").innerText;
                    const temp = document.getElementById("w-temp").innerText;
                    const rain = document.getElementById("w-rain").innerText;
                    const advice = document.getElementById("w-season-advice").innerText;
                    speakMarathiText(place + ". आजचे तापमान " + temp + ", पावसाची शक्यता " + rain + ". " + advice, this);
                });

                document.getElementById("btn-speak-work").addEventListener("click", function () {
                    speakMarathiText(document.getElementById("w-work-advice").innerText, this);
                });

                document.getElementById("btn-crop").addEventListener("click", openCropPicker);
                document.getElementById("btn-crop-home").addEventListener("click", goHome);
                document.getElementById("btn-crop-refresh-loc").addEventListener("click", detectCropRegionByGps);
                document.getElementById("crop-search-input").addEventListener("input", renderCropGrid);
                document.getElementById("btn-save-crops").addEventListener("click", saveCropsToServer);

                document.getElementById("btn-cd-pick-more").addEventListener("click", openCropPicker);
                document.getElementById("btn-cd-home").addEventListener("click", goHome);

                document.getElementById("cd-start-date").addEventListener("change", function () {
                    const crop = ALL_CROPS.find(c => c.id === currentDetailCropId);
                    if (!crop) return;
                    const days = calcDaysElapsed(this.value);
                    currentDetailStageIdx = getAutoStageIndexForDays(crop, days);
                    document.getElementById("cd-stage-select").value = String(currentDetailStageIdx);
                    document.getElementById("cd-save-msg").innerText =
                        "नवीन तारखेनुसार आजचा दिवस " + days + " झाला आहे; '" + crop.stages[currentDetailStageIdx].name + "' ही स्टेज अपडेट केली.";
                    renderCropDetailStageContent();
                });

                document.getElementById("cd-stage-select").addEventListener("change", function () {
                    currentDetailStageIdx = Number(this.value || 0);
                    renderCropDetailStageContent();
                });

                document.getElementById("btn-save-crop-detail").addEventListener("click", saveCurrentCropDetail);
                document.getElementById("btn-remove-this-crop").addEventListener("click", removeCurrentCropFromSaved);

                document.getElementById("btn-speak-stage-work").addEventListener("click", function () {
                    const title = document.getElementById("cd-stage-work-title").innerText;
                    const body = document.getElementById("cd-stage-work-text").innerText;
                    speakMarathiText(title + ". " + body, this);
                });

                document.getElementById("btn-speak-powder").addEventListener("click", function () {
                    const crop = ALL_CROPS.find(c => c.id === currentDetailCropId);
                    if (!crop) return;
                    const stage = crop.stages[currentDetailStageIdx] || crop.stages[0];
                    const pNames = (stage.powders || []).map(pid => {
                        const p = POWDER_CATALOG[pid];
                        return p ? (p.name + ", कंपनी " + p.company + ", प्रमाण " + p.dosage + ", बाजारभाव " + p.price + ". " + p.advice) : "";
                    }).filter(Boolean).join(" ");
                    speakMarathiText(
                        crop.name + " पिकाच्या " + stage.name + " या स्टेजसाठी पावडर व कंपन्यांची माहिती. " +
                        stage.powder + " " + pNames,
                        this
                    );
                });

                document.getElementById("btn-speak-timeline").addEventListener("click", function () {
                    const crop = ALL_CROPS.find(c => c.id === currentDetailCropId);
                    if (!crop) return;
                    const allSteps = crop.stages.map((st, idx) =>
                        "टप्पा " + (idx + 1) + ", " + st.dayRange + ", " + st.name + ". " + st.work + " फवारणी: " + st.powder
                    ).join(" ");
                    speakMarathiText(crop.name + " पिकाचे दिवस एक पासून काढणीपर्यंत संपूर्ण वेळापत्रक. " + allSteps, this);
                });

                document.getElementById("btn-speak-crop-all").addEventListener("click", function () {
                    const crop = ALL_CROPS.find(c => c.id === currentDetailCropId);
                    if (!crop) return;
                    const variety = document.getElementById("cd-variety-select").value;
                    const days = document.getElementById("cd-days-badge").innerText;
                    const stage = crop.stages[currentDetailStageIdx] || crop.stages[0];
                    speakMarathiText(
                        crop.name + " पीक, जात " + variety + ", " + days + ", आजची स्टेज " + stage.name + ". " +
                        stage.work + " पावडर सल्ला: " + stage.powder,
                        this
                    );
                });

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

                document.getElementById("btn-records").addEventListener("click", openRecordsScreen);
                document.getElementById("btn-records-home").addEventListener("click", goHome);
                document.getElementById("btn-add-record").addEventListener("click", addFarmRecord);
                document.getElementById("btn-clear-records").addEventListener("click", function () {
                    farmRecords = [];
                    saveFarmRecords();
                    renderFarmRecords();
                    document.getElementById("rec-status-msg").innerText = "सर्व नोंदी पुसल्या.";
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


@app.route("/api/saved-crops", methods=["GET"])
def get_saved_crops():
  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  cursor = conn.cursor()
  cursor.execute(
      "SELECT crop_id, variety, start_date, stage_index, notes FROM"
      " saved_crops ORDER BY updated_at ASC"
  )
  rows = [dict(r) for r in cursor.fetchall()]
  conn.close()
  return jsonify({"crops": rows})


@app.route("/api/saved-crops", methods=["POST"])
def save_crops():
  payload = request.get_json(silent=True) or {}
  crops = payload.get("crops")
  if not isinstance(crops, list):
    return jsonify({"message": "अवैध यादी."}), 400

  conn = sqlite3.connect(DB_PATH)
  cursor = conn.cursor()
  cursor.execute("DELETE FROM saved_crops")
  for item in crops:
    if not isinstance(item, dict):
      continue
    crop_id = str(item.get("crop_id", "")).strip()[:40]
    if not crop_id:
      continue
    variety = str(item.get("variety", "")).strip()[:80]
    start_date = str(item.get("start_date", "")).strip()[:20]
    try:
      stage_index = int(item.get("stage_index", 0))
    except (TypeError, ValueError):
      stage_index = 0
    notes = str(item.get("notes", "")).strip()[:200]
    cursor.execute(
        """
            INSERT INTO saved_crops (crop_id, variety, start_date, stage_index, notes)
            VALUES (?, ?, ?, ?, ?)
        """,
        (crop_id, variety, start_date, stage_index, notes),
    )
  conn.commit()
  conn.close()
  return jsonify({"message": "पिके कायमस्वरूपी सेव्ह झाली."}), 200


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
  app.run(host="0.0.0.0", port=5000)<div id="kisan-acre-box" style="max-width:1060px;margin:14px auto;padding:14px;background:#152030;border:1px solid rgba(159,176,199,0.2);border-radius:14px;color:#f8fafc;"></div>

<div id="kisan-gemini-dock" style="position:fixed;bottom:56px;left:0;right:0;z-index:1600;background:#101a28;border-top:1px solid rgba(159,176,199,0.25);padding:8px 12px;">
  <div style="max-width:1060px;margin:0 auto;display:flex;flex-direction:column;gap:8px;">
    <div id="kg-reply" style="display:none;background:#1d2b40;padding:10px 12px;border-radius:10px;font-size:13px;line-height:1.5;"></div>
    <div id="kg-preview-row" style="display:none;align-items:center;gap:8px;font-size:12px;color:#86efac;"></div>
    <div style="display:flex;align-items:center;gap:8px;">
      <button id="kg-plus-btn" type="button" title="फोटो निवडा" style="width:38px;height:38px;border-radius:50%;border:1px solid #334155;background:#1d2b40;color:#fff;font-size:20px;cursor:pointer;">+</button>
      <input id="kg-gallery-input" type="file" accept="image/*" style="display:none;">
      <input id="kg-camera-input" type="file" accept="image/*" capture="environment" style="display:none;">
      <input id="kg-text-input" type="text" placeholder="जेमिनाईसारखे विचारा किंवा टाईप करा (उदा. १ एकर द्राक्ष औषध)..." style="flex:1;padding:9px 12px;border-radius:10px;border:1px solid #334155;background:#0c131d;color:#fff;font-size:14px;">
      <button id="kg-mic-btn" type="button" title="बोलून सांगा" style="width:38px;height:38px;border-radius:50%;border:none;background:#2563eb;color:#fff;font-size:16px;cursor:pointer;">🎙️</button>
      <button id="kg-send-btn" type="button" style="padding:9px 14px;border-radius:10px;border:none;background:#16a34a;color:#fff;font-weight:700;cursor:pointer;">पाठवा</button>
    </div>
  </div>
</div>(function () {
  const DOSES = [
    { name: "कॉपर पावडर (COC 50%)", gPer15L: 28, waterPerAcre: 250, tip: "छाटणीनंतर बुरशी व करपा रोखण्यासाठी" },
    { name: "इंडोफिल M-45", gPer15L: 35, waterPerAcre: 275, tip: "डाऊनी मिल्ड्यू व पानावरील करप्यासाठी" },
    { name: "रिडोमिल गोल्ड", gPer15L: 28, waterPerAcre: 250, tip: "ढगाळ वातावरणात डाऊनी नियंत्रणासाठी" },
    { name: "सल्फर पावडर (80% WDG)", gPer15L: 35, waterPerAcre: 250, tip: "भुरी व लाल कोळीसाठी (कडक ऊन टाळा)" },
    { name: "१९:१९:१९ खत पावडर", gPer15L: 90, waterPerAcre: 250, tip: "वाढ व हिरव्या फुटीसाठी" },
    { name: "०:०:५० पोटॅश पावडर", gPer15L: 90, waterPerAcre: 300, tip: "मणी/फळ फुगवण व गोडीसाठी" },
    { name: "ट्रायकोडर्मा (जैविक)", gPer15L: 75, waterPerAcre: 250, tip: "मुळे व काढणीपूर्व सुरक्षित वापरासाठी" }
  ];

  const box = document.getElementById("kisan-acre-box");
  if (box) {
    box.innerHTML = `
      <div style="font-weight:700;color:#86efac;margin-bottom:8px;">१ एकर पाणी व पावडर/औषध माप (उदा. द्राक्ष व सर्व पिके)</div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;margin-bottom:10px;">
        <select id="ka-drug" style="padding:8px;border-radius:8px;background:#0c131d;color:#fff;border:1px solid #334155;">
          ${DOSES.map((d, i) => `<option value="${i}">${d.name}</option>`).join("")}
        </select>
        <input id="ka-acres" type="number" min="0.25" step="0.25" value="1" placeholder="एकर संख्या" style="padding:8px;border-radius:8px;background:#0c131d;color:#fff;border:1px solid #334155;">
      </div>
      <div id="ka-result" style="background:#1d2b40;padding:10px 12px;border-radius:10px;font-size:13px;line-height:1.6;"></div>
    `;

    const calc = () => {
      const d = DOSES[Number(document.getElementById("ka-drug").value || 0)];
      const ac = Math.max(0.1, Number(document.getElementById("ka-acres").value || 1));
      const oneAcreGrams = (d.waterPerAcre / 15) * d.gPer15L;
      const totalWater = Math.round(d.waterPerAcre * ac);
      const totalGrams = Math.round(oneAcreGrams * ac);
      const totalKgText = totalGrams >= 1000 ? ` (${(totalGrams / 1000).toFixed(2)} किलो)` : "";
      document.getElementById("ka-result").innerHTML =
        `<b>१ एकर माप:</b> पाणी <b>${d.waterPerAcre} लिटर</b> • पावडर/औषध <b>${Math.round(oneAcreGrams)} ग्रॅम</b> (${d.gPer15L} ग्रॅम / १५ लि. पंप)<br>` +
        `<b>${ac} एकरसाठी एकूण:</b> पाणी <b>${totalWater} लिटर</b> • एकूण औषध <b>${totalGrams} ग्रॅम${totalKgText}</b> — ${d.tip}`;
    };

    document.getElementById("ka-drug").addEventListener("change", calc);
    document.getElementById("ka-acres").addEventListener("input", calc);
    calc();
  }

  const plusBtn = document.getElementById("kg-plus-btn");
  const galInp = document.getElementById("kg-gallery-input");
  const camInp = document.getElementById("kg-camera-input");
  const prevRow = document.getElementById("kg-preview-row");
  const replyBox = document.getElementById("kg-reply");
  const txtInp = document.getElementById("kg-text-input");
  const micBtn = document.getElementById("kg-mic-btn");
  let attachedPhotoName = "";

  if (plusBtn && galInp && camInp) {
    plusBtn.addEventListener("click", () => {
      const choice = confirm("गॅलरीतून फोटो घ्यायचा असल्यास OK दाबा, किंवा कॅमेऱ्याने फोटो काढण्यासाठी Cancel दाबा.");
      (choice ? galInp : camInp).click();
    });

    const onPhoto = (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      attachedPhotoName = f.name;
      const url = URL.createObjectURL(f);
      prevRow.style.display = "flex";
      prevRow.innerHTML = `<img src="${url}" alt="photo" style="width:42px;height:42px;object-fit:cover;border-radius:8px;"><span>फोटो जोडला: <b>${f.name}</b></span>`;
    };
    galInp.addEventListener("change", onPhoto);
    camInp.addEventListener("change", onPhoto);
  }

  const answerLikeGemini = (q) => {
    const low = (q || "").toLowerCase();
    let ans = "किसान साथीमध्ये मुख्य पान, जमीन मोजणी, हवामान, पीक निवडा, १ एकर पावडर/औषध माप आणि माझ्या नोंदी हे विभाग आहेत.";
    if (low.includes("एकर") || low.includes("पावडर") || low.includes("औषध") || low.includes("द्राक्ष")) {
      ans = "उदा. १ एकर द्राक्षासाठी स्टेजप्रमाणे २००–३५० लिटर पाणी व ३३०–९३० ग्रॅम पावडर/औषध (१५ लि. पंपाला २५–१०० ग्रॅमप्रमाणे) लागते. वरील १ एकर कॅल्क्युलेटरमधून अचूक हिशोब पहा.";
    } else if (low.includes("हवामान") || low.includes("पाऊस")) {
      ans = "हवामान विभागात जाऊन 'माझी जागा' दाबल्यास आजचे व सलग २ दिवसांचे तापमान, पाऊस, वारा आणि फवारणी सल्ला दिसतो.";
    } else if (low.includes("मोजणी") || low.includes("जमीन") || low.includes("गट")) {
      ans = "जमीन मोजणी विभागात जिल्हा, गाव, गट नंबर भरून नकाशावर बिंदू जोडून किंवा 'चालत मोजा' वापरून एकर, गुंठे, हेक्टर व PDF काढता येते.";
    } else if (low.includes("नोंद") || low.includes("खर्च")) {
      ans = "'माझ्या नोंदी' मध्ये फवारणी, पावडर व कामाचा खर्च नोंदवून एकूण खर्च पाहता येतो.";
    }
    if (attachedPhotoName) {
      ans += ` (तुम्ही निवडलेला '${attachedPhotoName}' हा फोटो तपासणीसाठी जोडला आहे—पावडर/पिकाचा स्पष्ट भाग दाखवा.)`;
    }
    replyBox.style.display = "block";
    replyBox.innerText = "🤖 किसान साथी (जेमिनाई मार्गदर्शक): " + ans;
    if ("speechSynthesis" in window) {
      const u = new SpeechSynthesisUtterance(ans);
      u.lang = "mr-IN";
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    }
  };

  document.getElementById("kg-send-btn")?.addEventListener("click", () => {
    const val = txtInp.value.trim();
    if (!val && !attachedPhotoName) return;
    answerLikeGemini(val || "फोटो तपासणी");
    txtInp.value = "";
  });

  txtInp?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      document.getElementById("kg-send-btn").click();
    }
  });

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR && micBtn) {
    const rec = new SR();
    rec.lang = "mr-IN";
    micBtn.addEventListener("click", () => {
      rec.start();
    });
    rec.onresult = (ev) => {
      const spoken = ev.results[0][0].transcript;
      txtInp.value = spoken;
      answerLikeGemini(spoken);
    };
  }
})();
<style>
  @keyframes ksPopOpen {
    0% { opacity: 0; transform: scale(0.92) translateY(8px); }
    100% { opacity: 1; transform: scale(1) translateY(0); }
  }
  @keyframes ksGrapeBurst {
    0% { transform: scale(0.84) rotate(-6deg); filter: brightness(1.2); }
    60% { transform: scale(1.08) rotate(3deg); }
    100% { transform: scale(1) rotate(0deg); filter: brightness(1); }
  }
  .ks-anim-open { animation: ksPopOpen 0.28s cubic-bezier(0.22, 1, 0.36, 1) both; }
  .ks-grape-open { animation: ksGrapeBurst 0.42s cubic-bezier(0.22, 1, 0.36, 1) both; }
  .quick-btn:active, .crop-card:active, .btn:active, .back-btn:active { transform: scale(0.97); }
  #ks-gemini-bar {
    position: fixed; bottom: 56px; left: 0; right: 0; z-index: 1700;
    background: #101a28; border-top: 1px solid rgba(159,176,199,0.28); padding: 8px 12px;
  }
  #ks-gemini-inner { max-width: 1060px; margin: 0 auto; display: flex; flex-direction: column; gap: 6px; }
  #ks-ans-box {
    display: none; background: #1d2b40; border: 1px solid rgba(34,197,94,0.45);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; color: #f8fafc;
  }
  #ks-row { display: flex; align-items: center; gap: 8px; }
  #ks-input {
    flex: 1; padding: 9px 12px; border-radius: 10px; border: 1px solid #334155;
    background: #0c131d; color: #f8fafc; font-size: 14px;
  }
  .ks-round-btn {
    width: 38px; height: 38px; border-radius: 50%; border: none;
    background: #2563eb; color: #fff; font-size: 16px; cursor: pointer; flex-shrink: 0;
  }
  #ks-send {
    padding: 9px 14px; border-radius: 10px; border: none;
    background: #16a34a; color: #fff; font-weight: 700; cursor: pointer; flex-shrink: 0;
  }
</style>

<div id="ks-gemini-bar">
  <div id="ks-gemini-inner">
    <div id="ks-ans-box">
      <div id="ks-ans-text"></div>
      <div style="margin-top:6px;display:flex;align-items:center;gap:8px;">
        <button id="ks-reply-mic" class="ks-round-btn" type="button" title="उत्तर ऐका किंवा पुन्हा बोला">🎙️</button>
        <span style="font-size:12px;color:#86efac;">उत्तर आले • माईक दाबून ऐका किंवा बोला</span>
      </div>
    </div>
    <div id="ks-row">
      <input id="ks-input" type="text" placeholder="काहीही विचारा किंवा सापडायचे ते सांगा (उदा. द्राक्ष, पावडर, हवामान, मोजणी)...">
      <button id="ks-main-mic" class="ks-round-btn" type="button" title="बोलून सांगा">🎙️</button>
      <button id="ks-send" type="button">पाठवा</button>
    </div>
  </div>
</div>

<script>
(function () {
  const APP_KNOWLEDGE = [
    { keys: ["द्राक्ष", "grape", "छाटणी", "घड", "मणी"], reply: "द्राक्ष: 'पीक निवडा' मध्ये द्राक्ष निवडा, छाटणीची तारीख टाका. तिथे आपोआप स्टेज, पावडर (कॉपर, इंडोफिल M-45, रिडोमिल गोल्ड, सल्फर, ०:०:५० पोटॅश), कंपनी, घटक व बाजारभाव मिळतो." },
    { keys: ["पावडर", "औषध", "कंपनी", "फवारणी", "बाजारभाव", "मोजणी", "माप", "एकर"], reply: "पावडर व माप: निवडलेल्या पिकाच्या स्टेजमध्ये पावडरचे फोटो, कंपन्या, घटक, प्रमाण व बाजारभाव आहेत. १ एकरला साधारण २००–३५० लि. पाणी व पंपानुसार पावडर लागते." },
    { keys: ["हवामान", "पाऊस", "तापमान", "वारा", "ऋतू"], reply: "हवामान: मुख्य पानावरील 'हवामान' वर क्लिक करा आणि 'माझी जागा' दाबा. आजचे व सलग २ दिवसांचे तापमान, पाऊस, वारा व फवारणी सल्ला मिळेल." },
    { keys: ["जमीन", "मोजणी", "गट", "सातबारा", "नकाशा", "pdf", "चालत"], reply: "जमीन मोजणी: मुख्य पानावरील 'जमीन मोजणी' मध्ये जिल्हा, गाव, गट नंबर भरून नकाशावर बिंदू जोडा किंवा 'चालत मोजा' वापरून एकर, गुंठे, हेक्टर व PDF काढा." },
    { keys: ["नोंद", "नोंदी", "खर्च", "कामे"], reply: "माझ्या नोंदी: मुख्य पानावरील 'माझ्या नोंदी' मध्ये पावडर, फवारणी व कामाचा खर्च नोंदवता येतो आणि एकूण खर्च दिसतो." }
  ];

  function activateAnimations() {
    document.addEventListener("click", function (e) {
      const target = e.target.closest(".quick-btn, .crop-card, .taskbar-crop-chip, .btn, .back-btn");
      if (!target) return;
      const isGrape = target.id === "btn-grapes" || (target.textContent || "").includes("द्राक्ष");
      target.classList.remove("ks-grape-open", "ks-anim-open");
      void target.offsetWidth;
      target.classList.add(isGrape ? "ks-grape-open" : "ks-anim-open");

      setTimeout(function () {
        document.querySelectorAll(".screen.active, #crop-detail-screen.active").forEach(function (sec) {
          sec.classList.remove("ks-grape-open", "ks-anim-open");
          void sec.offsetWidth;
          sec.classList.add(isGrape ? "ks-grape-open" : "ks-anim-open");
        });
      }, 60);
    });
  }

  function speakText(txt) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(txt);
    u.lang = "mr-IN";
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  }

  function answerQuestion(q) {
    const low = (q || "").toLowerCase().trim();
    const ansBox = document.getElementById("ks-ans-box");
    const ansText = document.getElementById("ks-ans-text");
    if (!ansBox || !ansText) return;

    let found = "किसान साथीमध्ये 'जमीन मोजणी', 'हवामान', 'पीक निवडा' (स्टेज व पावडर कंपन्या/बाजारभाव) आणि 'माझ्या नोंदी' हे सर्व विभाग आहेत. काय सापडायचे आहे ते सांगा.";
    for (let i = 0; i < APP_KNOWLEDGE.length; i++) {
      if (APP_KNOWLEDGE[i].keys.some(k => low.includes(k))) {
        found = APP_KNOWLEDGE[i].reply;
        break;
      }
    }
    ansText.innerText = found;
    ansBox.style.display = "block";
    speakText(found);
  }

  function setupAssistant() {
    const inp = document.getElementById("ks-input");
    const sendBtn = document.getElementById("ks-send");
    const mainMic = document.getElementById("ks-main-mic");
    const replyMic = document.getElementById("ks-reply-mic");

    if (sendBtn && inp) {
      sendBtn.addEventListener("click", function () {
        const val = inp.value.trim();
        if (!val) return;
        answerQuestion(val);
        inp.value = "";
      });
      inp.addEventListener("keydown", function (e) {
        if (e.key === "Enter") {
          e.preventDefault();
          sendBtn.click();
        }
      });
    }

    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SR && mainMic) {
      const rec = new SR();
      rec.lang = "mr-IN";
      mainMic.addEventListener("click", function () {
        rec.start();
      });
      rec.onresult = function (ev) {
        const spoken = ev.results[0][0].transcript;
        if (inp) inp.value = spoken;
        answerQuestion(spoken);
      };
    }

    if (replyMic) {
      replyMic.addEventListener("click", function () {
        const currentReply = document.getElementById("ks-ans-text")?.innerText || "";
        if (currentReply) speakText(currentReply);
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      activateAnimations();
      setupAssistant();
    });
  } else {
    activateAnimations();
    setupAssistant();
  }
})();
</script>
