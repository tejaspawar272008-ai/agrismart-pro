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

- {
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
 
