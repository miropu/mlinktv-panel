# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# Autorska prava i uvjeti korištenja — mLinkTV
#
# © 2026 Mir0M. Sva prava pridržana.
#
# Ovaj softver (mLinkTV IPTV Panel) i prateća dokumentacija zaštićeni su
# autorskim pravima. Njegovo korištenje podliježe sljedećim uvjetima:
#
# - Isključivo nekomercijalna upotreba: Projekt je namijenjen isključivo za
#   osobnu, edukativnu i nekomercijalnu upotrebu. Komercijalno korištenje,
#   prodaja, iznajmljivanje ili ugrađivanje u plaćene usluge bez izričitog
#   pisanog odobrenja autora je zabranjeno.
# - Zabrana neovlaštene distribucije streamova: Ovaj alat je isključivo
#   softversko sučelje za upravljanje i ne sadrži niti isporučuje bilo kakav
#   medijski sadržaj, IPTV liste ili streamove. Strogo je zabranjeno
#   korištenje ovog softvera za neovlašteno distribuiranje, reemitiranje,
#   dijeljenje ili javno prikazivanje zaštićenih online streamova i sadržaja
#   trećih strana.
# - Odgovornost korisnika: Korisnik je isključivo odgovoran za zakonitost
#   izvora koje povezuje sa sustavom te za poštivanje autorskih prava i
#   važećih propisa u svojoj nadležnosti. Autor ne snosi odgovornost za
#   eventualnu zloupotrebu softvera.
# - Bez jamstva: Softver se ustupa u stanju „kakav jest” (as is), bez ikakvih
#   izričitih ili prešutnih jamstava.
# ---------------------------------------------------------------------------

import subprocess
import sqlite3
from datetime import datetime
from flask import jsonify, Flask, request, redirect, Response, render_template_string, url_for, abort
import requests

app = Flask(__name__)
DB = "/opt/iptvpanel/panel.db"


def get_next_channel_number(conn):
    used = {r["number"] for r in conn.execute("SELECT number FROM channels WHERE number IS NOT NULL AND number > 0").fetchall()}
    n = 1
    while n in used:
        n += 1
    return n

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY, value TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        active INTEGER DEFAULT 1,
        expires TEXT,
        last_ip TEXT,
        last_seen TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS channels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        grp TEXT,
        url TEXT,
        backup_url TEXT,
        logo TEXT,
        tvg_id TEXT,
        use_backup INTEGER DEFAULT 0
    ,
        number INTEGER DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS vod (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        grp TEXT,
        url TEXT,
        poster TEXT
    )""")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('epg_url', '')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('auto_logout_minutes', '10')")
    c.execute("INSERT OR IGNORE INTO users (username, password, active, expires) VALUES ('test', '1234', 1, '2027-12-31')")
    try:
        conn.execute("ALTER TABLE users ADD COLUMN allowed_groups TEXT DEFAULT ''")
    except Exception:
        pass
    
    try:
        conn.execute("ALTER TABLE channels ADD COLUMN number INTEGER DEFAULT 0")
    except Exception:
        pass

    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            sort_order INTEGER DEFAULT 0
        )
    """)

    
    conn.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY, value TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        active INTEGER DEFAULT 1,
        expires TEXT,
        last_ip TEXT,
        last_seen TEXT
    , mac TEXT DEFAULT '', packages TEXT DEFAULT 'ALL,VOD', allowed_categories TEXT DEFAULT '*', allow_radio INTEGER DEFAULT 1, allow_vod INTEGER DEFAULT 1, allowed_groups TEXT DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS channels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        grp TEXT,
        url TEXT,
        backup_url TEXT,
        logo TEXT,
        tvg_id TEXT,
        use_backup INTEGER DEFAULT 0
    , number INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS vod (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        grp TEXT,
        url TEXT,
        poster TEXT
    , overview TEXT DEFAULT '', director TEXT DEFAULT '', year TEXT DEFAULT '', cast TEXT DEFAULT '', duration TEXT DEFAULT '', age_rating TEXT DEFAULT '')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS packages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    groups_csv TEXT DEFAULT '',
    include_vod INTEGER DEFAULT 0
)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    sort_order INTEGER DEFAULT 0
)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS radio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    number INTEGER DEFAULT 0,
    url TEXT NOT NULL
)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'admin',
    created_by INTEGER,
    active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS license (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        status TEXT NOT NULL DEFAULT 'demo',
        license_key TEXT DEFAULT '',
        demo_started TEXT,
        expires_at TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS license_keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key_code TEXT UNIQUE NOT NULL,
        duration TEXT NOT NULL,      -- '30d', '1y', '3y', '5y', 'unlimited'
        days INTEGER NOT NULL,       -- 30, 365, 1095, 1825, 0 (za unlimited)
        used INTEGER DEFAULT 0,      -- 0 = slobodan, 1 = iskorišten
        used_by TEXT DEFAULT '',
        used_at TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    , machine_id TEXT DEFAULT '', hostname TEXT DEFAULT '', client_ip TEXT DEFAULT '')""")

    conn.commit()
    conn.close()

def check_user(username, password):
    conn = get_db()
    u = conn.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password)).fetchone()
    if not u or u["active"] == 0:
        conn.close()
        return None
    if u["expires"] and u["expires"] != "unlimited" and datetime.now().strftime("%Y-%m-%d") > u["expires"]:
        conn.close()
        return None
    conn.execute("UPDATE users SET last_ip=?, last_seen=? WHERE id=?",
                 (request.remote_addr, datetime.now().strftime("%Y-%m-%d %H:%M"), u["id"]))
    conn.commit()
    conn.close()
    return u

def pick_working_url(primary, backup, force_backup=0):
    if force_backup and backup:
        return backup
    if not backup:
        return primary
    try:
        r = requests.head(primary, timeout=2, allow_redirects=True)
        if r.status_code < 400:
            return primary
    except Exception:
        pass
    return backup

# ---------------- JAVNE RUTE (M3U + 302 REDIRECT) ----------------

@app.route("/playlist.m3u")
def playlist():
    user = request.args.get("user", "")
    pw = request.args.get("pass", "")
    if not check_user(user, pw):
        abort(403, "Pristup odbijen ili je račun istekao.")

    conn = get_db()
    row_e1 = conn.execute("SELECT value FROM settings WHERE key='epg_url'").fetchone()
    row_e2 = conn.execute("SELECT value FROM settings WHERE key='epg_url_2'").fetchone()
    row_e3 = conn.execute("SELECT value FROM settings WHERE key='epg_url_3'").fetchone()
    epg = row_e1["value"] if row_e1 else ""
    epg_2 = row_e2["value"] if row_e2 else ""
    epg_3 = row_e3["value"] if row_e3 else ""
    tk = conn.execute("SELECT value FROM settings WHERE key='tmdb_api_key'").fetchone()
    tmdb_key = tk["value"] if tk else ""
    channels = conn.execute("SELECT * FROM channels WHERE enabled=1 OR enabled IS NULL ORDER BY CAST(number AS INTEGER) ASC, grp, name").fetchall()
    next_channel_num = get_next_channel_number(conn)
    vods = conn.execute("SELECT * FROM vod ORDER BY grp, title").fetchall()
    conn.close()

    base = request.host_url.rstrip("/")
    header = f'#EXTM3U x-tvg-url="{epg}"' if epg else "#EXTM3U"
    lines = [header]

    for ch in channels:
        lines.append(
            f'#EXTINF:-1 tvg-chno="{ch["number"] or 0}" tvg-id="{ch["tvg_id"] or ""}" tvg-logo="{ch["logo"] or ""}" group-title="{ch["grp"] or "Live TV"}",{ch["number"]}. {ch["name"]}'
        )
        lines.append(f"{base}/live/{ch['id']}?user={user}&pass={pw}")

    for v in vods:
        lines.append(
            f'#EXTINF:-1 tvg-logo="{v["poster"] or ""}" group-title="VOD - {v["grp"] or "Filmovi"}",{v["title"]}'
        )
        lines.append(f"{base}/vod/{v['id']}?user={user}&pass={pw}")

    return Response("\n".join(lines), mimetype="audio/x-mpegurl")

@app.route("/live/<int:cid>")
def live_redirect(cid):
    user = request.args.get("user", "")
    pw = request.args.get("pass", "")
    if not check_user(user, pw):
        abort(403, "Pristup odbijen.")
    conn = get_db()
    ch = conn.execute("SELECT * FROM channels WHERE id=?", (cid,)).fetchone()
    if not ch:
        conn.close()
        abort(404, "Kanal nije pronađen.")
    from datetime import datetime
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    ch_name = ch["name"] if ch and "name" in ch.keys() else ""
    conn.execute("UPDATE users SET last_seen=?, last_ip=?, last_channel=? WHERE username=?", (now_str, client_ip, ch_name, user))
    conn.commit()
    conn.close()
    target = pick_working_url(ch["url"], ch["backup_url"], ch["use_backup"])
    return redirect(target, code=302)

@app.route("/vod/<int:vid>")
def vod_redirect(vid):
    user = request.args.get("user", "")
    pw = request.args.get("pass", "")
    if not check_user(user, pw):
        abort(403, "Pristup odbijen.")
    conn = get_db()
    v = conn.execute("SELECT * FROM vod WHERE id=?", (vid,)).fetchone()
    conn.close()
    if not v:
        abort(404, "Film nije pronađen.")
    return redirect(v["url"], code=302)

# ---------------- HTML PREDLOŠCI ----------------

TEMPLATE = """
<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<title>mLinkTV</title>
<style>
  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    background: #eef1f5;
    color: #1f2937;
    margin: 0;
    padding: 64px 24px 24px 244px;
    min-height: 100vh;
  }
  /* Gornja tamnoplava traka (Ministra topbar) */
  body > div:first-of-type {
    position: fixed;
    top: 0; left: 0; right: 0;
    height: 52px;
    background: linear-gradient(90deg, #1d2b64 0%, #3a2b7a 65%, #5b2373 100%);
    color: #fff;
    padding: 0 20px;
    margin: 0 !important;
    z-index: 1000;
    box-shadow: 0 2px 6px rgba(0,0,0,0.18);
  }
  body > div:first-of-type h1,
  body > div:first-of-type a { color: #fff; }
  h1, h2 { color: #1d2b64; }
  h2 { margin-top: 0; font-size: 18px; border-bottom: 1px solid #e5e7eb; padding-bottom: 10px; margin-bottom: 16px; }

  /* Lijevi bočni izbornik (Ministra sidebar) */
  .tabs {
    position: fixed;
    top: 52px; left: 0; bottom: 0;
    width: 220px;
    background: #f8f9fb;
    border-right: 1px solid #d1d5db;
    padding: 12px 0;
    margin: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
    overflow-y: auto;
    z-index: 900;
  }
  .tab-btn, #online-nav-btn {
    width: 100% !important;
    text-align: left !important;
    background: transparent !important;
    color: #374151 !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 12px 18px !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    cursor: pointer;
    text-decoration: none;
    display: flex;
    align-items: center;
    gap: 8px;
    transition: background 0.15s;
  }
  .tab-btn:hover, #online-nav-btn:hover { background: #e5e7eb !important; color: #111827 !important; }
  .tab-btn.active {
    background: #ffd22b !important;
    color: #111827 !important;
    font-weight: 700 !important;
    border-left: 4px solid #e0a800 !important;
  }
  #online-nav-btn {
    margin-top: 8px;
    border-top: 1px solid #e5e7eb !important;
    color: #15803d !important;
    font-weight: 600 !important;
  }

  /* Bijele kartice */
  select, input[type="number"] { width:100%; box-sizing:border-box; padding:8px; margin-top:4px; border-radius:4px; border:1px solid #cbd5e1; background:#ffffff !important; color:#0f172a !important; }
  .card {
    background: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 6px;
    padding: 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    margin-bottom: 20px;
  }

  /* Forma i gumbi */
  input[type="text"], input[type="password"], input[type="date"], input[type="url"], input:not([type="checkbox"]):not([type="radio"]), select, textarea {
    background: #ffffff;
    color: #111827;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    padding: 8px 10px;
    font-size: 13px;
  }
  input:focus, select:focus, textarea:focus { outline: none; border-color: #2563eb; box-shadow: 0 0 0 2px rgba(37,99,235,0.15); }
  button, .btn {
    border-radius: 4px;
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    border: none;
    text-decoration: none;
    display: inline-block;
  }
  button[type="submit"], .btn-orange { background: #1d2b64; color: #fff; }
  button[type="submit"]:hover { background: #2c3e66; }
  .btn-blue { background: #2563eb; color: #fff; }
  .btn-red { background: #dc2626; color: #fff; }
  .btn-green { background: #16a34a; color: #fff; }
  .btn-gray { background: #64748b; color: #fff; }

  /* Tablice (Ministra stil) */
  table { width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }
  th {
    background: #f1f5f9;
    color: #475569;
    font-weight: 600;
    text-align: left;
    padding: 10px 12px;
    border-bottom: 2px solid #cbd5e1;
    white-space: nowrap;
  }
  td {
    padding: 10px 12px;
    border-bottom: 1px solid #e5e7eb;
    vertical-align: middle;
    color: #1f2937;
  }
  tr:hover td { background: #f8fafc; }
  img.logo { height: 28px; vertical-align: middle; border-radius: 3px; background: #f1f5f9; padding: 2px; }
  code { background: #f1f5f9; padding: 3px 6px; border-radius: 4px; color: #0369a1; font-size: 12px; }
  .footer { text-align: center; color: #64748b; font-size: 12px; margin-top: 24px; }

  /* Tamni div unutar forme za grupe -> prilagodi svijetloj temi */
  div[style*="background:#0f172a"] {
    background: #f8fafc !important;
    border-color: #cbd5e1 !important;
    color: #334155 !important;
  }
  .search-bar {
    width: 280px;
    max-width: 100%;
    padding: 8px 12px;
    margin: 6px 0 8px 0;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    font-size: 13px;
  }

  /* Ministra klizni prekidač (Status toggle) */
  .m-toggle {
    display: inline-block;
    width: 42px;
    height: 22px;
    border-radius: 999px;
    background: #cbd5e1;
    position: relative;
    vertical-align: middle;
    transition: background 0.2s ease;
    margin-right: 6px;
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.15);
  }
  .m-toggle.on {
    background: #67b168;
  }
  .m-toggle::after {
    content: "";
    position: absolute;
    top: 2px;
    left: 2px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #ffffff;
    box-shadow: 0 1px 3px rgba(0,0,0,0.25);
    transition: transform 0.2s ease;
  }
  .m-toggle.on::after {
    transform: translateX(20px);
  }

  .tab-content { display: none; }
  .tab-content.active { display: block; }

  /* Ministra layout & paleta */
  body { background: #f4f5f7 !important; color: #2b2f38 !important; }
  body > div:first-of-type {
    background: #252c61 !important;
    border-bottom: none !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16) !important;
  }
  /* Diskretniji gumbi u gornjoj traci */
  body > div:first-of-type a,
  body > div:first-of-type button {
    background: transparent !important;
    border: 1px solid rgba(255, 255, 255, 0.22) !important;
    color: #ffffff !important;
    border-radius: 4px !important;
    padding: 5px 11px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    box-shadow: none !important;
  }
  body > div:first-of-type a:hover,
  body > div:first-of-type button:hover {
    background: rgba(255, 255, 255, 0.12) !important;
  }
  /* Zaobljeni Ministra aktivni tab u sidebaru */
  .tabs {
    background: #f1f3f6 !important;
    border-right: 1px solid #dcdfe6 !important;
    padding: 12px 0 !important;
  }
  .tab-btn, #online-nav-btn {
    width: calc(100% - 16px) !important;
    margin: 2px 8px !important;
    border-radius: 6px !important;
    border-left: none !important;
    padding: 11px 14px !important;
    color: #2b2f38 !important;
  }
  .tab-btn:hover, #online-nav-btn:hover {
    background: #e4e7ec !important;
  }
  .tab-btn.active {
    background: #ffd22b !important;
    color: #1f2937 !important;
    font-weight: 600 !important;
    border-left: none !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08) !important;
  }
  /* Urednije forme i input polja */
  form {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  input[type="text"], input[type="number"], input[type="password"], input[type="url"], select {
    border: 1px solid #d1d5db !important;
    border-radius: 4px !important;
    padding: 7px 10px !important;
    background: #ffffff !important;
    color: #1f2937 !important;
    font-size: 13px !important;
    max-width: 100%;
  }
  input:focus, select:focus {
    outline: none !important;
    border-color: #4a4e91 !important;
    box-shadow: 0 0 0 2px rgba(74, 78, 145, 0.14) !important;
  }
  /* Mirnija Ministra paleta za gumbe */
  button[type="submit"], .btn-primary {
    background: #4a4e91 !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 4px !important;
    padding: 7px 15px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
  }
  button[type="submit"]:hover, .btn-primary:hover {
    background: #3a3e78 !important;
  }
  /* Čišća tablica */
  table {
    border: 1px solid #e2e6ed !important;
    border-radius: 4px !important;
    overflow: hidden;
  }
  th {
    background: #f8f9fb !important;
    color: #4b5563 !important;
    font-weight: 600 !important;
    font-size: 12px !important;
    border-bottom: 1px solid #dcdfe6 !important;
  }
  td {
    border-bottom: 1px solid #eef0f3 !important;
  }

  /* Kompaktna Ministra tablica (Akcije u jednom redu) */
  td:last-child {
    white-space: nowrap !important;
    text-align: right !important;
  }
  td:last-child form,
  td:last-child > div {
    display: inline-flex !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 6px !important;
    margin: 0 !important;
    vertical-align: middle !important;
  }
  td:last-child button,
  td:last-child a {
    padding: 5px 10px !important;
    font-size: 12px !important;
    margin: 0 !important;
  }
  /* Ograniči visinu ćelija s dugačkim M3U/Portal linkovima */
  td a[href*="playlist.m3u"],
  td a[href*="stalker_portal"] {
    font-size: 11.5px !important;
    word-break: break-all;
  }
  td {
    padding: 8px 10px !important;
    font-size: 13px !important;
  }
</style>
</head>
<body>
<div style="display:flex; justify-content:space-between; align-items:center; margin:0 0 18px 0;">
  <h1 style="display:flex; align-items:center; gap:10px; margin:0; font-size:22px; font-weight:700; color:#ffffff; letter-spacing:0.3px;"><span style="display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; background:#facc15; color:#0f172a; border-radius:7px; font-weight:800; font-size:19px;">M</span><span>mLinkTV</span></h1>
  <div style="display:flex; align-items:center; gap:8px;">
    <span style="color:#94a3b8; font-size:13px;">👤 {{ session.get('admin_user', '') }}</span>
    <a href="/admin/account" style="padding:7px 12px; background:#334155; color:#f8fafc; border-radius:6px; text-decoration:none; font-size:13px; font-weight:600;">🔐 Račun / Licenca</a>
    {% if session.get("admin_role") == "superadmin" %}<a href="/admin/installations" style="padding:7px 12px; background:#ea580c; color:#f8fafc; border-radius:6px; text-decoration:none; font-size:13px; font-weight:600;">📡 Instalacije (Licence)</a>{% endif %}
    <a href="/logout" style="padding:7px 14px; background:#dc2626; color:#fff; border-radius:6px; text-decoration:none; font-size:13px; font-weight:bold;">🚪 Odjava</a>
  </div>
</div>
<div class="tabs">
  <button class="tab-btn" data-tab="users" onclick="openTab('users')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg> Korisnici</button>
  <button class="tab-btn" data-tab="live" onclick="openTab('live')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg> TV Kanali ({{ channels|length }})</button>
  <button class="tab-btn" data-tab="vod" onclick="openTab('vod')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><path d="M18 10.48V6c0-1.1-.9-2-2-2H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2v-4.48l4 3.98v-11l-4 3.98z"/></svg> Videoteka ({{ vods|length }})</button>
  <button class="tab-btn" data-tab="radio" onclick="openTab('radio')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/></svg> Radio ({{ radios|length }})</button>
  <button class="tab-btn" data-tab="plex" onclick="openTab('plex')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="15" rx="2" ry="2"></rect><polyline points="17 2 12 7 7 2"></polyline></svg> Plex DVR</button>
  <button class="tab-btn" data-tab="tvh" onclick="openTab('tvh')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg> TVHeadend</button>
  <button class="tab-btn" data-tab="settings" onclick="openTab('settings')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg> Postavke (EPG / TMDB)</button>
  <button class="tab-btn" data-tab="update" onclick="openTab('update')"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg> Nadogradnja sustava <span id="update-badge" style="display:none;background:#f97316;color:#fff;font-size:11px;font-weight:700;padding:1px 7px;border-radius:10px;margin-left:auto;"></span></button>
  <a href="/admin/online" id="online-nav-btn" style="background:#16a34a;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:bold;font-size:14px;display:inline-flex;align-items:center;gap:6px;"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="6"/></svg> Online (<span id="online-cnt">...</span>)</a>
    {% if session.get("admin_role") == "superadmin" %}
    <a href="/admin/messages" class="nav-item" style="display:flex;align-items:center;justify-content:space-between;text-decoration:none;padding:10px 14px;margin-top:4px;border-radius:6px;color:#334155;font-weight:500;">
        <span>📩 Komunikacija klijenata</span>
        {% if unread_msg_count and unread_msg_count > 0 %}
        <span style="background:#ef4444;color:#fff;font-size:11px;font-weight:bold;padding:2px 7px;border-radius:10px;">{{ unread_msg_count }}</span>
        {% endif %}
    </a>
    {% endif %}
</div>
<div id="tab-plex" class="tab-content card">
  <h2><svg style="width:20px;height:20px;vertical-align:-4px;margin-right:6px;color:#2563eb;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="15" rx="2" ry="2"></rect><polyline points="17 2 12 7 7 2"></polyline></svg> Plex DVR / HDHomeRun integracija</h2>
  <p style="color:#475569;margin-top:4px;">Upiši donje adrese u Plex Media Server (<b>Postavke &rarr; Live TV &amp; DVR &rarr; Set Up Plex DVR</b>) kako bi učitao TV kanale i EPG vodič.</p>

  <div style="display:grid;gap:14px;max-width:720px;margin:18px 0;">
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
      <label style="display:block;font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:6px;">DVR Tuner adresa (Enter address manually)</label>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="plex-dvr-url" readonly value="{{ request.host_url.rstrip('/') }}/plex" style="flex:1;font-family:monospace;background:#fff;">
        <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('plex-dvr-url').value);this.textContent='Kopirano!';setTimeout(()=>this.textContent='Kopiraj',1500);">Kopiraj</button>
      </div>
    </div>

    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
      <label style="display:block;font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:6px;">XMLTV EPG adresa (Have an XMLTV guide on your server?)</label>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="plex-epg-url" readonly value="{{ request.host_url.rstrip('/') }}/plex/epg.xml" style="flex:1;font-family:monospace;background:#fff;">
        <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('plex-epg-url').value);this.textContent='Kopirano!';setTimeout(()=>this.textContent='Kopiraj',1500);">Kopiraj</button>
      </div>
    </div>
  </div>

  <div style="margin:18px 0;">
    <h3 style="font-size:14px;color:#334155;margin-bottom:8px;">Brza provjera ruta</h3>
    <div style="display:flex;flex-wrap:wrap;gap:8px;">
      <a href="/plex/discover.json" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">discover.json</a>
      <a href="/plex/lineup_status.json" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">lineup_status.json</a>
      <a href="/plex/lineup.json" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">lineup.json</a>
      <a href="/plex/device.xml" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">device.xml</a>
      <a href="/plex/epg.xml" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">epg.xml</a>
    </div>
  </div>

  <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:14px;max-width:720px;font-size:13px;color:#92400e;">
    <b>Upute za spajanje u Plexu:</b>
    <ol style="margin:6px 0 0 18px;padding:0;line-height:1.6;">
      <li>Otvori Plex Web &rarr; <b>Settings</b> &rarr; <b>Live TV &amp; DVR</b> &rarr; <b>Set Up Plex DVR</b>.</li>
      <li>Klikni <b>Don't see your HDHomeRun device? Enter its network address manually</b> i zalijepi <b>DVR Tuner adresu</b>.</li>
      <li>Na koraku za TV vodič klikni <b>Have an XMLTV guide on your server?</b> i zalijepi <b>XMLTV EPG adresu</b>.</li>
      <li>Uskladi kanale i klikni <b>Continue</b>.</li>
    </ol>
  </div>
</div>
<div id="tab-tvh" class="tab-content card">
  <h2><svg style="width:20px;height:20px;vertical-align:-4px;margin-right:6px;color:#2563eb;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/></svg> TVHeadend integracija</h2>
  <p style="color:#475569;margin-top:4px;">Upiši donje adrese u TVHeadend klijentsku aplikaciju (npr. <b>Kodi TVHeadend PVR</b>, <b>TVHClient</b>) kako bi učitao TV kanale i EPG vodič.</p>

  <div style="display:grid;gap:14px;max-width:720px;margin:18px 0;">
    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
      <label style="display:block;font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:6px;">TVHeadend Server adresa</label>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="tvh-server-url" readonly value="{{ request.host_url.rstrip('/') }}" style="flex:1;font-family:monospace;background:#fff;">
        <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('tvh-server-url').value);this.textContent='Kopirano!';setTimeout(()=>this.textContent='Kopiraj',1500);">Kopiraj</button>
      </div>
    </div>

    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
      <label style="display:block;font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:6px;">M3U Playlista (TVHeadend format)</label>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="tvh-m3u-url" readonly value="{{ request.host_url.rstrip('/') }}/playlist/channels.m3u" style="flex:1;font-family:monospace;background:#fff;">
        <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('tvh-m3u-url').value);this.textContent='Kopirano!';setTimeout(()=>this.textContent='Kopiraj',1500);">Kopiraj</button>
      </div>
    </div>

    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;">
      <label style="display:block;font-size:12px;font-weight:700;color:#475569;text-transform:uppercase;margin-bottom:6px;">XMLTV EPG adresa</label>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="tvh-epg-url" readonly value="{{ request.host_url.rstrip('/') }}/xmltv/channels" style="flex:1;font-family:monospace;background:#fff;">
        <button type="button" onclick="navigator.clipboard.writeText(document.getElementById('tvh-epg-url').value);this.textContent='Kopirano!';setTimeout(()=>this.textContent='Kopiraj',1500);">Kopiraj</button>
      </div>
    </div>
  </div>

  <div style="margin:18px 0;">
    <div style="margin-top:20px;margin-bottom:20px;padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
        <h3 style="font-size:14px;color:#0f172a;margin:0;">Snimanje (DVR) — disk i putanja</h3>
        <button type="button" onclick="loadDvrDisks()" style="padding:6px 10px;border:1px solid #cbd5e1;background:#fff;border-radius:6px;cursor:pointer;font-size:12px;">Osvježi diskove</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
        <select id="dvrDiskSelect" onchange="if(this.value){document.getElementById('dvrPathInput').value=this.value;}" style="flex:1;min-width:220px;padding:8px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;">
          <option value="">Učitavam diskove...</option>
        </select>
        <input id="dvrPathInput" type="text" placeholder="/mnt/usb/recordings" style="flex:1;min-width:220px;padding:8px;border:1px solid #cbd5e1;border-radius:6px;" />
        <button type="button" onclick="saveDvrPath()" style="padding:8px 14px;border:none;background:#0f172a;color:#fff;border-radius:6px;cursor:pointer;font-weight:600;">Spremi putanju</button>
      </div>
      <div id="dvrDiskStatus" style="font-size:12px;color:#475569;"></div>
    </div>
    <script>
      async function loadDvrDisks() {
        const sel = document.getElementById("dvrDiskSelect");
        const inp = document.getElementById("dvrPathInput");
        const st = document.getElementById("dvrDiskStatus");
        if (!sel || !inp || !st) return;
        st.textContent = "Provjeravam diskove...";
        try {
          const r = await fetch("/api/dvr/disks");
          const data = await r.json();
          sel.innerHTML = "";
          const disks = data.disks || [];
          if (disks.length === 0) {
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "Nema pronađenih diskova";
            sel.appendChild(opt);
          } else {
            for (const d of disks) {
              const opt = document.createElement("option");
              opt.value = d.path;
              const space = (d.free_gb !== null && d.total_gb !== null)
                ? ` — slobodno ${d.free_gb} / ${d.total_gb} GB`
                : "";
              opt.textContent = `${d.label}${space} (${d.path})`;
              if (d.path === data.current_path) opt.selected = true;
              sel.appendChild(opt);
            }
          }
          if (data.current_path) inp.value = data.current_path;
          const active = disks.find(d => d.path === data.current_path);
          if (active) {
            st.style.color = "#15803d";
            st.textContent = `Aktivna putanja: ${data.current_path} (slobodno ${active.free_gb} / ${active.total_gb} GB)`;
          } else {
            st.style.color = "#b45309";
            st.textContent = `Aktivna putanja: ${data.current_path || "-"} (disk nije među trenutno montiranim USB/lokalnim diskovima)`;
          }
        } catch (e) {
          st.style.color = "#b91c1c";
          st.textContent = "Greška pri učitavanju diskova: " + e;
        }
      }

      async function saveDvrPath() {
        const inp = document.getElementById("dvrPathInput");
        const st = document.getElementById("dvrDiskStatus");
        const newPath = (inp.value || "").trim();
        if (!newPath) return;
        st.style.color = "#475569";
        st.textContent = "Spremam putanju...";
        try {
          const r = await fetch("/api/dvr/path", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({path: newPath})
          });
          const data = await r.json();
          if (!r.ok || !data.ok) {
            st.style.color = "#b91c1c";
            st.textContent = "Greška: " + (data.error || "Neuspješno spremanje");
            return;
          }
          st.style.color = "#15803d";
          st.textContent = `Spremljeno: ${data.path} (slobodno ${data.free_gb} / ${data.total_gb} GB)`;
          loadDvrDisks();
        } catch (e) {
          st.style.color = "#b91c1c";
          st.textContent = "Greška pri spremanju: " + e;
        }
      }

      if (document.getElementById("dvrDiskSelect")) {
        loadDvrDisks();
      }
    </script>

    <h3 style="font-size:14px;color:#334155;margin-bottom:8px;">Brza provjera API ruta</h3>
    <div style="display:flex;flex-wrap:wrap;gap:8px;">
      <a href="/api/serverinfo" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">/api/serverinfo</a>
      <a href="/api/channeltag/list" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">/api/channeltag/list</a>
      <a href="/api/channel/grid" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">/api/channel/grid</a>
      <a href="/playlist/channels.m3u" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">channels.m3u</a>
      <a href="/xmltv/channels" target="_blank" style="background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:6px 12px;border-radius:6px;text-decoration:none;font-size:13px;font-weight:600;">xmltv/channels</a>
    </div>
  </div>
</div>
<div id="tab-users" class="tab-content card">
  <h2><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg> Korisnici</h2>
  <form method="post" action="/admin/user/add">
    <input name="username" placeholder="Korisničko ime (prazno za STB)">
    <input name="password" placeholder="Lozinka (prazno za STB)">
    <input name="mac" placeholder="MAC (npr. 00:1A:79:12:34:56)">
    <input type="date" name="expires" value="2027-12-31" required>
    <div style="width:100%; margin:10px 0; padding:10px; background:#eef1f5; border:1px solid #334155; border-radius:6px; display:flex; flex-wrap:wrap; gap:12px; align-items:center;">
      <span style="color:#94a3b8; font-size:13px; font-weight:bold;">Dozvoljene grupe:</span>
      <button type="button" onclick="toggleAddCats(true)" style="padding:3px 8px; font-size:12px; background:#334155; color:#fff; border:none; border-radius:4px; cursor:pointer;">Sve</button>
      <button type="button" onclick="toggleAddCats(false)" style="padding:3px 8px; font-size:12px; background:#475569; color:#fff; border:none; border-radius:4px; cursor:pointer;">Ništa</button>
      {% for cat in categories %}
      <label style="cursor:pointer; font-size:13px; display:flex; align-items:center; gap:4px;">
        <input type="checkbox" class="add-cat-cb" name="allowed_categories" value="{{ cat.name }}" checked> {{ cat.name }}
      </label>
      {% endfor %}
      <span style="color:#475569;">|</span>
      <label style="cursor:pointer; font-size:13px; display:flex; align-items:center; gap:4px;">
        <input type="checkbox" name="allow_radio" value="1" checked> Radio
      </label>
      <label style="cursor:pointer; font-size:13px; display:flex; align-items:center; gap:4px;">
        <input type="checkbox" name="allow_vod" value="1" checked> VOD
      </label>
    </div>
    <script>
    function toggleAddCats(state) {
      document.querySelectorAll('.add-cat-cb').forEach(function(cb) { cb.checked = state; });
    }
    </script>
    <button type="submit">Dodaj korisnika</button>
  </form>
  <table>
    <tr><th>Korisnik</th><th>Lozinka</th><th>MAC</th><th>Ističe</th><th>Status</th><th>Zadnji IP</th><th>M3U / Portal Link</th><th>Akcije</th></tr>
    {% for u in users %}
    <tr>
      <td><b>{{ u.username }}</b></td><td>{{ u.password }}</td><td><code>{{ u.mac or "-" }}</code></td><td>{{ u.expires }}</td>
      <td>{% if u.active %}<span style="color:#4ade80;">● AKTIVAN</span>{% else %}<span style="color:#f87171;">● BLOKIRAN</span>{% endif %}</td>
      <td>{{ u.last_ip or '-' }} <small>{{ u.last_seen or '' }}</small></td>
      <td><code>{{ base }}/playlist.m3u?user={{ u.username }}&pass={{ u.password }}</code><br><small style="color:#334155;font-weight:600;">Portal: <code>{{ base }}/stalker_portal/c/</code></small></td>
      <td>
        <a class="m-toggle {% if u.active %}on{% endif %}" href="/admin/user/toggle/{{ u.id }}" title="{% if u.active %}Aktivan (klikni za blokadu){% else %}Blokiran (klikni za aktivaciju){% endif %}"></a>
        <a class="btn btn-blue" href="/admin/user/edit/{{ u.id }}">Uredi</a>
        <a class="btn btn-gray" href="/admin/user/del/{{ u.id }}">Obriši</a>
      </td>
    </tr>
    {% endfor %}
  </table>
</div>
<div id="tab-live" class="tab-content card">
  <h2><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg> TV Kanali (Live TV)</h2>
  <form method="post" action="/admin/channel/add">
    <input name="number" type="number" placeholder="Br." style="width:70px;" value="{{ next_channel_num }}">
    <input name="name" placeholder="Ime kanala" required>
    <select name="grp" style="padding:8px; border-radius:6px; border:1px solid #334155; background:#eef1f5; color:#f8fafc;">
      {% for cat in categories %}
      <option value="{{ cat.name }}">{{ cat.name }}</option>
      {% endfor %}
    </select>
    <input name="url" placeholder="Glavni izvor (URL)" required style="width:28%;">
    <input name="backup_url" placeholder="Backup izvor (URL)" style="width:28%;">
    <input name="logo" placeholder="Logo URL">
    <input name="tvg_id" placeholder="EPG tvg-id">
    <select name="catchup_type" style="max-width:140px;">
      <option value="">Catch-up: Nema</option>
      <option value="default">default</option>
      <option value="flussonic">flussonic</option>
      <option value="xc">xc</option>
      <option value="append">append</option>
    </select>
    <input name="catchup_days" type="number" min="0" max="30" value="0" placeholder="Dana" style="max-width:75px;">
    <input name="catchup_source" placeholder="Catch-up URL (opcionalno)">
    <button type="submit">Dodaj kanal</button>
  </form>
  <table>
    <tr><th>Br.</th><th>Logo</th><th>Ime</th><th>Grupa</th><th>EPG ID</th><th>Aktivni izvor</th><th>Akcije</th></tr>
    {% for ch in channels %}
    <tr>
      <td>{{ ch.number }}</td>
      <td>{% if ch.logo %}<img class="logo" src="{{ ch.logo }}">{% endif %}</td>
      <td><b>{{ ch.name }}</b>{% if ch.catchup_days and ch.catchup_days > 0 %} <span style="display:inline-block;margin-left:6px;padding:1px 6px;font-size:11px;font-weight:600;border-radius:4px;background:#dbeafe;color:#1d4ed8;">Catch-up {{ ch.catchup_days }}d</span>{% endif %}</td><td>{{ ch.grp }}</td><td>{{ ch.tvg_id or '-' }}</td>
      <td>{% if ch.use_backup %}<span style="color:#facc15;">BACKUP</span>{% else %}<span style="color:#4ade80;">GLAVNI</span>{% endif %}{% if ch.backup_url %}<br><small>(ima backup)</small>{% endif %}</td>
      <td>
        {% if ch.backup_url %}<a class="btn btn-gray" href="/admin/channel/backup/{{ ch.id }}">Prebaci izvor</a>{% endif %}
        <a class="btn btn-blue" href="/admin/channel/edit/{{ ch.id }}">Uredi</a><a class="m-toggle {% if ch.enabled is none or ch.enabled == 1 %}on{% endif %}" href="/admin/channel/toggle/{{ ch.id }}" title="{% if ch.enabled is none or ch.enabled == 1 %}Aktivan (klikni za gašenje){% else %}Ugašen (klikni za paljenje){% endif %}" style="margin-left:4px;"></a>
        <a class="btn btn-red" href="/admin/channel/del/{{ ch.id }}">Obriši</a>
      </td>
    </tr>
    {% endfor %}
  </table>
</div>
<div id="tab-vod" class="tab-content card">
  <h2><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><path d="M18 10.48V6c0-1.1-.9-2-2-2H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2v-4.48l4 3.98v-11l-4 3.98z"/></svg> Videoteka (VOD)</h2>
  <form method="post" action="/admin/vod/add">
    <input id="vod_title" name="title" placeholder="Naziv filma" required>
    <button type="button" onclick="fetchTMDB()" style="background:#0ea5e9;">🔍 Povuci s TMDB</button>
    <input id="vod_grp" name="grp" placeholder="Kategorija" value="Filmovi">
    <input name="url" placeholder="URL videa (.mp4/.mkv/.m3u8)" required style="width:30%;">
    <input id="vod_poster" name="poster" placeholder="Poster / Logo URL">
    <input id="vod_overview" name="overview" placeholder="Opis filma" style="width:45%;">
    <button type="submit">Dodaj film</button>
  </form>
  <table>
    <tr><th>Poster</th><th>Naziv</th><th>Kategorija</th><th>Uzrast</th><th>Akcije</th></tr>
    {% for v in vods %}
    <tr>
      <td>{% if v.poster %}<img class="logo" src="{{ v.poster }}">{% endif %}</td>
      <td><b>{{ v.title }}</b></td><td>{{ v.grp }}</td><td>{% if v.age_rating %}<span style="background:#334155;color:#f8fafc;padding:2px 8px;border-radius:4px;font-size:12px;">{{ v.age_rating }}</span>{% else %}-{% endif %}</td>
      <td><a class="btn btn-blue" href="/admin/vod/edit/{{ v.id }}">Uredi</a> <a class="btn btn-red" href="/admin/vod/del/{{ v.id }}">Obriši</a></td>
    </tr>
    {% endfor %}
  </table>
</div>
<div id="tab-radio" class="tab-content card">
  <h2><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/></svg> Radio kanali</h2>
  <form method="post" action="/admin/radio/add" style="margin-bottom:14px;">
    <input name="number" value="{{ next_channel_num }}" type="number" placeholder="Br." style="width:70px;">
    <input name="name" placeholder="Naziv radio postaje" required>
    <input name="url" placeholder="Stream URL (http://...)" style="width:45%;" required>
    <button type="submit">Dodaj radio</button>
  </form>
  <table>
    <tr><th>Br.</th><th>Naziv</th><th>Stream URL</th><th>Akcije</th></tr>
    {% for r in radios %}
    <tr>
      <td>{{ r.number }}</td>
      <td>{{ r.name }}</td>
      <td style="font-size:12px;color:#94a3b8;">{{ r.url }}</td>
      <td><a href="/admin/radio/del/{{ r.id }}" class="btn btn-del" onclick="return confirm('Obrisati?')">Obriši</a></td>
    </tr>
    {% endfor %}
  </table>
</div>
<div id="tab-update" class="tab-content card">
<div class="card" style="margin-top:20px; border-left:4px solid #ffd22b;">
  <h3 style="margin-top:0;">Nadogradnja sustava</h3>
  <p style="font-size:13px;color:#555;margin:6px 0 12px 0;">
    Povlači najnoviju verziju koda. Baza podataka i korisnici ostaju netaknuti.
  </p>
  <div id="update-status" style="margin-bottom:10px;font-size:13px;font-weight:bold;color:#334155;"></div>
  <button type="button" class="btn btn-primary" onclick="checkPanelUpdate()">Provjeri update</button>
  <button type="button" id="btn-do-update" class="btn btn-green" style="display:none;margin-left:8px;background:#16a34a;color:#fff;border:none;padding:6px 12px;border-radius:4px;cursor:pointer;" onclick="runPanelUpdate()">Nadogradi sada</button>
</div>
<script>
function checkPanelUpdate(silent) {
  var st = document.getElementById('update-status');
  var btn = document.getElementById('btn-do-update');
  var badge = document.getElementById('update-badge');
  if (!silent && st) st.textContent = 'Provjeravam ...';
  fetch('/admin/update/check')
    .then(r => r.json())
    .then(d => {
      if (!d.ok) {
        if (!silent && st) {
          st.style.color = '#dc2626';
          st.textContent = 'Greška: ' + d.error;
        }
        return;
      }
      if (d.update_available && d.behind > 0) {
        if (badge) {
          badge.textContent = d.behind;
          badge.style.display = 'inline-block';
        }
        if (st) {
          st.style.color = '#e0a800';
          st.textContent = 'Dostupna je nova verzija! (lokalno: ' + d.local + ' → novo: ' + d.remote + ', +' + d.behind + ' izmjena)';
        }
        if (btn) btn.style.display = 'inline-block';
      } else {
        if (badge) badge.style.display = 'none';
        if (st) {
          st.style.color = '#16a34a';
          st.textContent = 'Panel je ažuran (verzija: ' + d.local + ').';
        }
        if (btn) btn.style.display = 'none';
      }
    })
    .catch(e => {
      if (!silent && st) {
        st.style.color = '#dc2626';
        st.textContent = 'Greška u vezi: ' + e;
      }
    });
}
function runPanelUpdate() {
  if (!confirm('Želiš li nadograditi panel i restartati servis? Baza ostaje netaknuta.')) return;
  var st = document.getElementById('update-status');
  var btn = document.getElementById('btn-do-update');
  btn.disabled = true;
  st.style.color = '#2563eb';
  st.textContent = 'Preuzimam nadogradnju i restartam panel...';
  fetch('/admin/update/run', { method: 'POST' })
    .then(r => r.json())
    .then(d => {
      if (!d.ok) {
        st.style.color = '#dc2626';
        st.textContent = 'Greška: ' + d.error;
        btn.disabled = false;
        return;
      }
      st.style.color = '#16a34a';
      st.textContent = d.message;
      setTimeout(() => location.reload(), 4500);
    })
    .catch(e => {
      st.style.color = '#16a34a';
      st.textContent = 'Restart u tijeku, osvježavam stranicu...';
      setTimeout(() => location.reload(), 4500);
    });
}
document.addEventListener('DOMContentLoaded', function() {
  checkPanelUpdate(true);
  setInterval(function() { checkPanelUpdate(true); }, 15 * 60 * 1000);
});
</script>
</div>
<div id="tab-settings" class="tab-content card">


  <h2>💾 Sigurnosna kopija baze (Backup &amp; Restore)</h2>
  <div style="display:flex;flex-direction:column;gap:14px;margin-top:12px;">
    <div>
      <p style="margin:0 0 8px 0;font-size:14px;">Preuzmite kompletnu trenutnu bazu podataka (<code>panel.db</code>) na računalo:</p>
      <a href="/admin/backup/download" style="display:inline-block;background:#3b4b8b;color:#fff;padding:9px 18px;border-radius:6px;text-decoration:none;font-weight:600;">⬇ Preuzmi backup baze (.db)</a>
    </div>
    <form method="post" action="/admin/backup/restore" enctype="multipart/form-data"
          onsubmit="return confirm('Jeste li sigurni? Trenutna baza će biti zamijenjena učitanom datotekom (stara će biti spremljena kao .bak).');">
      <p style="margin:0 0 8px 0;font-size:14px;">Učitajte spremljenu <code>.db</code> datoteku i nastavite raditi:</p>
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
        <input type="file" id="backup_file" name="backup_file" accept=".db" required style="display:none;" onchange="document.getElementById('backup_file_name').textContent = this.files.length ? this.files[0].name : (localStorage.getItem('lang') === 'en' ? 'No file chosen' : 'Nije odabrana datoteka');">
        <label for="backup_file" style="background:#e2e8f0;color:#1e293b;padding:8px 14px;border-radius:6px;cursor:pointer;font-size:13px;font-weight:600;border:1px solid #cbd5e1;">Odaberi datoteku</label>
        <span id="backup_file_name" style="font-size:13px;color:#64748b;">Nije odabrana datoteka</span>
        <button type="submit" style="background:#3b4b8b;color:#fff;padding:9px 18px;border:none;border-radius:6px;cursor:pointer;font-weight:600;">⬆ Vrati backup (.db)</button>
      </div>
    </form>
  </div>
  <hr style="border:0;border-top:1px solid #cbd5e1;margin:20px 0;">
  <h2><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg> Postavke (EPG &amp; TMDB)</h2>
  <form method="post" action="/admin/epg" style="margin:0 0 14px 0 !important;padding:0 !important;display:flex;flex-direction:column;gap:12px;max-width:780px;width:100%;text-align:left !important;align-items:flex-start !important;">
    <div>
      <label style="font-size:13px;font-weight:600;color:#475569;display:block;margin-bottom:4px;">EPG Link 1 (primarni)</label>
      <input type="text" name="epg_url" value="{{ epg_url }}" placeholder="https://epgshare01.online/epgshare01/epg_ripper_HR1.txt" style="width:100% !important;min-width:650px !important;max-width:780px !important;padding:8px 12px;box-sizing:border-box;display:block;text-align:left;">
    </div>
    <div>
      <label style="font-size:13px;font-weight:600;color:#475569;display:block;margin-bottom:4px;">EPG Link 2 (sekundarni)</label>
      <input type="text" name="epg_url_2" value="{{ epg_url_2 }}" placeholder="https://tvoj-epg-2.com/guide.xml" style="width:100% !important;min-width:650px !important;max-width:780px !important;padding:8px 12px;box-sizing:border-box;display:block;text-align:left;">
    </div>
    <div style="margin-top:14px;">
      <label style="display:block;font-weight:bold;margin-bottom:6px;">Automatska odjava nakon neaktivnosti (minute)</label>
      <input type="number" name="auto_logout_minutes" min="0" max="1440" value="{{ auto_logout_minutes }}" style="width:140px;padding:8px 12px;box-sizing:border-box;">
      <small style="display:block;color:#64748b;margin-top:4px;">0 = isključeno. Zadano: 10 minuta.</small>
    </div>
    <div style="margin-top:4px;">
      <button type="submit">Spremi EPG linkove</button>
    </div>
  </form>
  <hr style="border:0;border-top:1px solid #334155;margin:20px 0;">
  <h2>📂 Grupe / Kategorije</h2>
  <form method="post" action="/admin/category/add" style="margin-bottom:14px;">
    <input type="text" name="name" placeholder="Nova kategorija (npr. HR, RS, Sport)" required>
    <button type="submit">Dodaj kategoriju</button>
  </form>
  <table>
    <tr><th>ID</th><th>Naziv kategorije</th><th>Akcije</th></tr>
    {% for cat in categories %}
    <tr>
      <td>{{ cat.id }}</td>
      <td>{{ cat.name }}</td>
      <td><a href="/admin/category/del/{{ cat.id }}" class="btn btn-del" onclick="return confirm('Obrisati kategoriju?')">Obriši</a></td>
    </tr>
    {% endfor %}
  </table>
  <hr style="border:0;border-top:1px solid #334155;margin:20px 0;">
  <form method="post" action="/admin/tmdb/save">
    <input type="text" name="tmdb_api_key" value="{{ tmdb_api_key }}" placeholder="TMDB API ključ (v3 auth)" style="width:65%;">
    <button type="submit" style="background:#0ea5e9;">Spremi TMDB ključ</button>
  </form>
    </form>
  </div>
</div>
<div class="footer">&copy; 2026 mLinkTV &bull; Sva prava pridržana &bull; Miro
  <div style="margin-top:20px; padding:16px; border:1px solid #334155; border-radius:10px; background:#0f172a;">
    <h3 style="margin:0 0 12px 0; font-size:16px;">Upravljanje sustavom</h3>
    <div style="display:flex; gap:12px; flex-wrap:wrap;">
      <button type="button" onclick="restartPanel()" style="background:#f59e0b; color:#fff; border:none; padding:10px 16px; border-radius:8px; cursor:pointer; font-weight:600;">
        &#8635; Reboot panela
      </button>
      <button type="button" onclick="rebootServer()" style="background:#dc2626; color:#fff; border:none; padding:10px 16px; border-radius:8px; cursor:pointer; font-weight:600;">
        &#9211; Reboot servera
      </button>
    </div>
    <p id="system-action-status" style="margin:10px 0 0 0; font-size:13px; color:#94a3b8;"></p>
  </div>
</div>
<script>

async function restartPanel() {
  if (!confirm("Sigurno želiš restartirati iptvpanel servis?")) return;
  const el = document.getElementById("system-action-status");
  el.textContent = "Šaljem naredbu za restart panela...";
  try {
    const r = await fetch("/admin/restart_panel", { method: "POST" });
    const d = await r.json();
    el.textContent = d.message || d.error || "Restart pokrenut.";
    if (d.ok) setTimeout(() => location.reload(), 5000);
  } catch (e) {
    el.textContent = "Panel se ponovno pokreće, osvježavam...";
    setTimeout(() => location.reload(), 5000);
  }
}

async function rebootServer() {
  if (!confirm("Sigurno želiš rebootati cijeli server? Svi servisi će biti nakratko nedostupni.")) return;
  const el = document.getElementById("system-action-status");
  el.textContent = "Šaljem naredbu za reboot servera...";
  try {
    const r = await fetch("/admin/reboot_server", { method: "POST" });
    const d = await r.json();
    el.textContent = d.message || d.error || "Reboot pokrenut.";
  } catch (e) {
    el.textContent = "Server se ponovno pokreće. Pričekaj 30-60 sekundi pa osvježi stranicu.";
  }
}

document.addEventListener("DOMContentLoaded", function() {
  document.querySelectorAll(".tab-content table").forEach(function(tbl) {
    var inp = document.createElement("input");
    inp.type = "text";
    inp.className = "search-bar";
    inp.placeholder = "🔍 Pretraži u tablici (ime, MAC, IP, kategorija)...";
    inp.addEventListener("keyup", function() {
      var q = this.value.toLowerCase();
      tbl.querySelectorAll("tr").forEach(function(tr, idx) {
        if (idx === 0) return;
        tr.style.display = tr.innerText.toLowerCase().includes(q) ? "" : "none";
      });
    });
    tbl.parentNode.insertBefore(inp, tbl);
  });
});
</script>

<script>
async function refreshOnlineBadge() {
  try {
    const r = await fetch("/admin/api/online");
    const d = await r.json();
    const el = document.getElementById("online-cnt");
    if (el) el.textContent = d.count;
  } catch (e) {}
}
refreshOnlineBadge();
setInterval(refreshOnlineBadge, 5000);
</script>

<script>
function openTab(n){
  window.scrollTo(0, 0);document.querySelectorAll('.tab-content,.tab-btn').forEach(e=>e.classList.remove('active'));document.getElementById('tab-'+n).classList.add('active');document.querySelector('.tab-btn[data-tab="'+n+'"]').classList.add('active');localStorage.setItem('mlinktv_tab',n);}
async function fetchTMDB(){const q=document.getElementById('vod_title').value.trim();if(!q){alert('Upiši naziv filma prvo!');return;}const r=await fetch('/admin/tmdb/search?q='+encodeURIComponent(q));const d=await r.json();if(d.error){alert(d.error);return;}document.getElementById('vod_title').value=d.title||q;document.getElementById('vod_grp').value=d.grp||'Filmovi';document.getElementById('vod_poster').value=d.poster||'';document.getElementById('vod_overview').value=d.overview||'';}
const st=localStorage.getItem('mlinktv_tab')||'users';openTab(document.getElementById('tab-'+st)?st:'users');
</script>
<script>
(function(){
  const mins = parseInt("{{ auto_logout_minutes|default(10) }}", 10);
  if (!mins || mins <= 0) return;
  const limitMs = mins * 60 * 1000;
  let timer;
  function resetTimer() {
    clearTimeout(timer);
    timer = setTimeout(() => { window.location.href = "/logout"; }, limitMs);
  }
  ["mousemove", "mousedown", "keydown", "scroll", "touchstart", "click"].forEach(ev => {
    document.addEventListener(ev, resetTimer, { passive: true });
  });
  resetTimer();
})();
</script>
</body></html>
"""

EDIT_CHANNEL_TEMPLATE = """
<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<title>Uredi kanal - mLinkTV</title>
<style>
  body { font-family: Arial, sans-serif; background:#eef1f5; color:#1f2937; margin:0; padding:20px; }
  h1 { color:#f97316; }
  .card { background:#ffffff;border:1px solid #e2e8f0;color:#0f172a; padding:20px; border-radius:8px; max-width:600px; }
  label { display:block; margin-top:12px; font-size:13px; color:#334155;font-weight:600; }
  input[type="text"] { width:100%; box-sizing:border-box; padding:8px; margin-top:4px; border-radius:4px; border:1px solid #cbd5e1; background:#ffffff !important; color:#0f172a !important; }
  button, .btn { display:inline-block; margin-top:16px; padding:8px 14px; border:none; border-radius:4px; cursor:pointer; text-decoration:none; font-size:14px; color:#fff; background:#f97316; }
  .btn-gray { background:#64748b; margin-left:8px; }
</style>
</head>
<body>
<h1 style="color:#0f172a;">✏️ Uredi kanal: {{ ch.name }}</h1>
<div class="card">
  <form method="post" action="/admin/channel/edit/{{ ch.id }}">
    <label>Broj kanala</label>
<input type="number" name="number" value="{{ ch.number }}" min="1" required>
<label>Ime kanala</label>
    <input type="text" name="name" value="{{ ch.name }}" required>

    <label>Grupa / Kategorija</label>
    <select name="grp" style="width:100%; padding:8px; border-radius:6px; border:1px solid #334155; background:#eef1f5; color:#f8fafc;">
      {% for cat in categories %}
      <option value="{{ cat.name }}" {% if ch.grp == cat.name %}selected{% endif %}>{{ cat.name }}</option>
      {% endfor %}
    </select>

    <label>Glavni izvor (URL)</label>
    <input type="text" name="url" value="{{ ch.url }}" required>

    <label>Backup izvor (URL)</label>
    <input type="text" name="backup_url" value="{{ ch.backup_url or '' }}">

    <label>Logo URL</label>
    <div style="display:flex;gap:8px;align-items:center;">
      <input id="edit_logo_url" type="text" name="logo" value="{{ ch.logo or '' }}" oninput="updateLogoPreview()" style="flex:1;">
      <button type="button" onclick="openLogoPicker()" style="background:#4a4e91;margin:0;white-space:nowrap;">🖼️ Odaberi logo</button>
    </div>
    <img id="logo_preview" src="{{ ch.logo or '' }}" style="margin-top:8px;max-height:52px;max-width:140px;object-fit:contain;border:1px solid #cbd5e1;border-radius:4px;padding:4px;{% if not ch.logo %}display:none;{% endif %}">

    <label>EPG tvg-id</label>
    <input type="text" name="tvg_id" list="epg_channels_list" value="{{ ch.tvg_id or '' }}" placeholder="Odaberi ili upiši EPG kanal...">
    <datalist id="epg_channels_list">{% for ep in epg_channels %}<option value="{{ ep.id }}">{{ ep.name }}</option>{% endfor %}</datalist>

    <label style="margin-top:14px; color:#1f2937;">
      <input type="checkbox" name="use_backup" value="1" {% if ch.use_backup %}checked{% endif %}>
      Koristi BACKUP izvor umjesto glavnog
    </label>

    <div style="margin-top:16px; padding:12px; border:1px solid #cbd5e1; border-radius:6px; background:#f8fafc;">
      <strong style="display:block; margin-bottom:8px; color:#1f2937;">Gledanje unazad (Catch-up)</strong>
      <label style="margin-top:6px;">Tip catch-upa</label>
      <select name="catchup_type">
        <option value="" {% if not ch.catchup_type %}selected{% endif %}>Onemogućeno (nema)</option>
        <option value="default" {% if ch.catchup_type == 'default' %}selected{% endif %}>default</option>
        <option value="flussonic" {% if ch.catchup_type == 'flussonic' %}selected{% endif %}>flussonic</option>
        <option value="xc" {% if ch.catchup_type == 'xc' %}selected{% endif %}>xc</option>
        <option value="append" {% if ch.catchup_type == 'append' %}selected{% endif %}>append</option>
      </select>
      <label style="margin-top:10px;">Broj dana unazad</label>
      <input type="number" name="catchup_days" min="0" max="30" value="{{ ch.catchup_days or 0 }}">
      <label style="margin-top:10px;">Catch-up Source URL (opcionalno)</label>
      <input type="text" name="catchup_source" value="{{ ch.catchup_source or '' }}" placeholder="https://...">
    </div>

    <button type="submit">Spremi promjene</button>
    <a class="btn btn-gray" href="/admin">Odustani</a>
  </form>
</div>
<div style="text-align:center; color:#6b7280; font-size:12px; margin-top:25px;">&copy; 2026 mLinkTV &bull; Sva prava pridržana &bull; Miro</div>
<div id="logo-modal" style="display:none;position:fixed;inset:0;background:rgba(15,23,42,.55);z-index:9999;align-items:center;justify-content:center;padding:20px;">
  <div style="background:#fff;width:100%;max-width:780px;max-height:85vh;border-radius:8px;display:flex;flex-direction:column;overflow:hidden;">
    <div style="background:#252c61;color:#fff;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;">
      <strong>Odaberi logo</strong>
      <button type="button" onclick="document.getElementById('logo-modal').style.display='none'" style="margin:0;padding:4px 10px;background:#4a4e91;color:#fff;">✕</button>
    </div>
    <input id="logo-search" type="text" placeholder="Traži logo..." oninput="filterLogos()" style="margin:12px 16px;padding:8px;border:1px solid #cbd5e1;border-radius:4px;">
    <div id="logo-grid" style="padding:12px 16px;overflow-y:auto;display:grid;grid-template-columns:repeat(auto-fill,minmax(100px,1fr));gap:10px;background:#f4f5f7;"></div>
  </div>
</div>
<script>
let allLogos=[];
function updateLogoPreview(){
  const u=document.getElementById('edit_logo_url').value.trim(),i=document.getElementById('logo_preview');
  if(u){i.src=u;i.style.display='inline-block';}else{i.style.display='none';}
}
async function openLogoPicker(){
  document.getElementById('logo-modal').style.display='flex';
  if(!allLogos.length){const r=await fetch('/admin/api/logos');allLogos=(await r.json()).logos||[];}
  renderLogos(allLogos);
}
function filterLogos(){
  const q=document.getElementById('logo-search').value.toLowerCase().trim();
  renderLogos(q?allLogos.filter(l=>l.name.toLowerCase().includes(q)):allLogos);
}
function renderLogos(list){
  const g=document.getElementById('logo-grid');
  g.innerHTML=list.length?list.map(l=>`<div onclick="selectLogo('${l.url}')" style="background:#fff;border:1px solid #cbd5e1;border-radius:6px;padding:8px;cursor:pointer;text-align:center;"><img src="${l.url}" loading="lazy" style="height:40px;max-width:100%;object-fit:contain;"><div style="font-size:10px;word-break:break-all;margin-top:4px;">${l.name.replace(/\\.[^.]+$/,'')}</div></div>`).join(''):'<div style="grid-column:1/-1;text-align:center;color:#64748b;">Nema logotipa.</div>';
}
function selectLogo(u){
  document.getElementById('edit_logo_url').value=u;
  updateLogoPreview();
  document.getElementById('logo-modal').style.display='none';
}
</script>
</body>
</html>
"""

EDIT_USER_TEMPLATE = """
<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<title>Uredi korisnika - mLinkTV</title>
<style>
  body { font-family: Arial, sans-serif; background:#eef1f5; color:#1f2937; margin:0; padding:20px; }
  h1 { color:#f97316; }
  .card { background:#ffffff;border:1px solid #e2e8f0;color:#0f172a; padding:20px; border-radius:8px; max-width:500px; }
  label { display:block; margin-top:12px; font-size:13px; color:#334155;font-weight:600; }
  input[type="text"], input[type="date"] { width:100%; box-sizing:border-box; padding:8px; margin-top:4px; border-radius:4px; border:1px solid #cbd5e1; background:#ffffff !important; color:#0f172a !important; }
  button, .btn { display:inline-block; margin-top:16px; padding:8px 14px; border:none; border-radius:4px; cursor:pointer; text-decoration:none; font-size:14px; color:#fff; background:#f97316; }
  .btn-gray { background:#64748b; margin-left:8px; }
</style>
</head>
<body>
<h1>✏️ Uredi korisnika: {{ u.username }}</h1>
<div class="card">
  <form method="post" action="/admin/user/edit/{{ u.id }}">
    <label>Korisničko ime</label>
    <input type="text" name="username" value="{{ u.username }}" required>

    <label>Lozinka</label>
    <input type="text" name="password" value="{{ u.password }}" required>

    <label>MAC adresa (Stalker Portal)</label>
    <input type="text" name="mac" value="{{ u.mac or '' }}" placeholder="00:1A:79:12:34:56">

    <label>Datum isteka</label>
    <input type="date" name="expires" value="{{ '' if u.expires == 'unlimited' else u.expires }}">

    <label style="margin-top:8px; color:#38bdf8;">
      <input type="checkbox" name="unlimited" value="1" {% if u.expires == 'unlimited' %}checked{% endif %}>
      Unlimited (bez isteka)
    </label>

    <label style="margin-top:14px; color:#1f2937;">
      <input type="checkbox" name="active" value="1" {% if u.active %}checked{% endif %}>
      Račun je aktivan (dozvoljen pristup)
    </label>

    
<div style="margin:14px 0; padding:12px; background:#eef1f5; border:1px solid #334155; border-radius:6px;">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
    <label style="margin:0; font-weight:bold;">Dozvoljene kategorije (prazno = sve)</label>
    <span style="font-size:12px;">
      <a href="#" onclick="document.querySelectorAll('.u-cat-cb').forEach(el=>el.checked=true); return false;" style="color:#38bdf8; margin-right:8px;">Sve</a>
      <a href="#" onclick="document.querySelectorAll('.u-cat-cb').forEach(el=>el.checked=false); return false;" style="color:#f87171;">Nijedna</a>
    </span>
  </div>
  <div style="display:flex; flex-wrap:wrap; gap:10px;">
    {% for cat in categories %}
    <label style="display:flex; align-items:center; gap:5px; margin:0; font-weight:normal; cursor:pointer;">
      <input type="checkbox" class="u-cat-cb" name="allowed_groups" value="{{ cat.name }}"
             {% if cat.name in user_allowed_groups %}checked{% endif %} style="width:auto; margin:0;">
      {{ cat.name }}
    </label>
    {% endfor %}
  </div>

</div>

<button type="submit">Spremi promjene</button>
    <a class="btn btn-gray" href="/admin">Odustani</a>
  </form>
</div>
<div style="text-align:center; color:#6b7280; font-size:12px; margin-top:25px;">mLinkTV </body>bull; Kreirao Miro</div></body>
</html>
"""

EDIT_VOD_TEMPLATE = """
<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<title>Uredi film - mLinkTV</title>
<style>
  body { font-family: Arial, sans-serif; background:#eef1f5; color:#1f2937; margin:0; padding:20px; }
  h1 { color:#f97316; }
  .card { background:#ffffff;border:1px solid #e2e8f0;color:#0f172a; padding:20px; border-radius:8px; max-width:600px; }
  label { display:block; margin-top:12px; font-size:13px; color:#334155;font-weight:600; }
  input[type="text"] { width:100%; box-sizing:border-box; padding:8px; margin-top:4px; border-radius:4px; border:1px solid #cbd5e1; background:#ffffff !important; color:#0f172a !important; }
  button, .btn { display:inline-block; margin-top:16px; padding:8px 14px; border:none; border-radius:4px; cursor:pointer; text-decoration:none; font-size:14px; color:#fff; background:#f97316; }
  .btn-gray { background:#64748b; margin-left:8px; }
</style>
</head>
<body>
<h1>✏️ Uredi film: {{ v.title }}</h1>
<div class="card">
  <form method="post" action="/admin/vod/edit/{{ v.id }}">
    <label>Naziv filma</label>
    <div style="display:flex; gap:8px; align-items:center;">
      <input id="edit_title" type="text" name="title" value="{{ v.title }}" required style="flex:1;">
      <button type="button" onclick="fetchTMDBEdit()" style="background:#0ea5e9; margin:0; white-space:nowrap;">🔍 Povuci s TMDB</button>
    </div>

    <label>Kategorija</label>
    <input type="text" name="grp" value="{{ v.grp or 'Filmovi' }}">

    <label>URL videa (.mp4/.mkv/.m3u8)</label>
    <input type="text" name="url" value="{{ v.url }}" required>

    <label>Poster / Logo URL</label>
    <input id="edit_poster" type="text" name="poster" value="{{ v.poster or '' }}">

    <label>Kratki opis filma (TMDB)</label>
    <textarea id="edit_overview" name="overview" rows="4" style="width:100%; padding:8px; margin:3px 0 12px 0; border-radius:4px; border:1px solid #cbd5e1; background:#ffffff !important; color:#0f172a !important; box-sizing:border-box;">{{ v.overview or '' }}</textarea>

    <label>Redatelj</label>
<input type="text" name="director" value="{{ v.director or '' }}">
<label>Godina</label>
<input type="text" name="year" value="{{ v.year or '' }}" placeholder="npr. 2024">
<label>Glumci</label>
<input type="text" name="cast" value="{{ v.cast or '' }}" placeholder="npr. Glumac 1, Glumac 2">
<label>Trajanje</label>
<input type="text" name="duration" value="{{ v.duration or '' }}" placeholder="npr. 120 min">
<label>Uzrast / Dobna oznaka</label>
<select name="age_rating" style="width:100%;padding:10px;border-radius:6px;background:#eef1f5;color:#f8fafc;border:1px solid #334155;margin-bottom:12px;">
  <option value="" {% if not v.age_rating %}selected{% endif %}>-- Nije odabrano --</option>
  <option value="Svi uzrasti" {% if v.age_rating == 'Svi uzrasti' %}selected{% endif %}>Svi uzrasti</option>
  <option value="Za djecu" {% if v.age_rating == 'Za djecu' %}selected{% endif %}>Za djecu</option>
  <option value="7+" {% if v.age_rating == '7+' %}selected{% endif %}>7+</option>
  <option value="12+" {% if v.age_rating == '12+' %}selected{% endif %}>12+</option>
  <option value="15+" {% if v.age_rating == '15+' %}selected{% endif %}>15+</option>
  <option value="18+" {% if v.age_rating == '18+' %}selected{% endif %}>18+</option>
</select>
<button type="submit">Spremi promjene</button>
    <a class="btn btn-gray" href="/admin">Odustani</a>
  </form>
</div>
<div style="text-align:center; color:#6b7280; font-size:12px; margin-top:25px;">mLinkTV <script>
async function fetchTMDBEdit() {
  const titleEl = document.getElementById('edit_title') || document.querySelector('input[name="title"]');
  const q = titleEl ? titleEl.value.trim() : '';
  if (!q) { alert('Upiši naziv filma prvo!'); return; }
  try {
    const r = await fetch('/admin/tmdb/search?q=' + encodeURIComponent(q));
    const d = await r.json();
    if (d.error) { alert(d.error); return; }

    const setField = (selectors, val) => {
      for (const sel of selectors) {
        const el = document.querySelector(sel);
        if (el) { el.value = val || ''; return; }
      }
    };

    setField(['#edit_title', 'input[name="title"]'], d.title || q);
    setField(['#edit_grp', 'input[name="grp"]'], d.grp || 'Filmovi');
    setField(['#edit_poster', 'input[name="poster"]'], d.poster);
    setField(['#edit_overview', 'textarea[name="overview"]', 'input[name="overview"]'], d.overview);
    setField(['#edit_director', 'input[name="director"]'], d.director);
    setField(['#edit_year', 'input[name="year"]'], d.year);
    setField(['#edit_cast', 'input[name="cast"]', 'input[name="actors"]', 'textarea[name="cast"]'], d.actors);
    setField(['#edit_duration', 'input[name="duration"]'], d.duration);

    const ageEl = document.querySelector('select[name="age_rating"], input[name="age_rating"]');
    if (ageEl && d.age_rating) {
      const raw = String(d.age_rating).toUpperCase().trim();
      let mapped = '';
      if (['G', 'U', '0', 'ALL', 'TP', 'AL'].includes(raw)) mapped = 'Svi uzrasti';
      else if (['PG', '6', '7', '7+'].includes(raw)) mapped = '7+';
      else if (['PG-13', '12', '12A', '12+', '13'].includes(raw)) mapped = '12+';
      else if (['15', '15+', '16', '16+'].includes(raw)) mapped = '15+';
      else if (['R', 'NC-17', '18', '18+'].includes(raw)) mapped = '18+';
      else mapped = d.age_rating;
      ageEl.value = mapped;
    }
  } catch (e) {
    alert('Greška pri dohvatu s TMDB: ' + e);
  }
}
</script>
</body>bull; Kreirao Miro</div></body>
</html>
"""

# ---------------- ADMIN RUTE ----------------

@app.route("/")
@app.route("/admin")
def admin():
    conn = get_db()
    row_e1 = conn.execute("SELECT value FROM settings WHERE key='epg_url'").fetchone()
    row_e2 = conn.execute("SELECT value FROM settings WHERE key='epg_url_2'").fetchone()
    row_e3 = conn.execute("SELECT value FROM settings WHERE key='epg_url_3'").fetchone()
    row_al = conn.execute("SELECT value FROM settings WHERE key='auto_logout_minutes'").fetchone()
    auto_logout_minutes = row_al[0] if row_al and row_al[0] is not None else "10"
    epg = row_e1["value"] if row_e1 else ""
    epg_2 = row_e2["value"] if row_e2 else ""
    epg_3 = row_e3["value"] if row_e3 else ""
    tk = conn.execute("SELECT value FROM settings WHERE key='tmdb_api_key'").fetchone()
    tmdb_key = tk["value"] if tk else ""
    users = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    channels = conn.execute("SELECT * FROM channels ORDER BY number ASC, grp, name").fetchall()
    next_channel_num = get_next_channel_number(conn)
    vods = conn.execute("SELECT * FROM vod ORDER BY grp, title").fetchall()
    categories = conn.execute("SELECT * FROM categories ORDER BY sort_order ASC, name ASC").fetchall()
    radios = conn.execute("SELECT * FROM radio ORDER BY number ASC, id ASC").fetchall()
    conn.close()
    return render_template_string(TEMPLATE, epg_url=epg, epg_url_2=epg_2, epg_url_3=epg_3, auto_logout_minutes=auto_logout_minutes, tmdb_api_key=tmdb_key, users=users, channels=channels, next_channel_num=next_channel_num, vods=vods, categories=categories, radios=radios, base=request.host_url.rstrip("/"))


@app.route("/admin/category/add", methods=["POST"])
def category_add():
    name = request.form.get("name", "").strip()
    if name:
        conn = sqlite3.connect("/opt/iptvpanel/panel.db")
        conn.execute("INSERT OR IGNORE INTO categories (name, sort_order) VALUES (?, 0)", (name,))
        conn.commit()
        conn.close()
    return redirect("/admin")

@app.route("/admin/category/del/<int:cat_id>")
def category_del(cat_id):
    conn = sqlite3.connect("/opt/iptvpanel/panel.db")
    conn.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
    conn.commit()
    conn.close()
    return redirect("/admin")


@app.route("/admin/radio/add", methods=["POST"])
def radio_add():
    name = request.form.get("name", "").strip()
    url = request.form.get("url", "").strip()
    number = request.form.get("number", "0").strip() or "0"
    if name and url:
        conn = get_db()
        conn.execute("INSERT INTO radio (name, number, url) VALUES (?, ?, ?)", (name, int(number), url))
        conn.commit()
        conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/radio/del/<int:rid>")
def radio_del(rid):
    conn = get_db()
    conn.execute("DELETE FROM radio WHERE id = ?", (rid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/epg", methods=["POST"])
def save_epg():
    conn = get_db()
    conn.execute("UPDATE settings SET value=? WHERE key='epg_url'", (request.form.get("epg_url", ""),))
    conn.commit()
    conn.close()
    
    u2 = (request.form.get("epg_url_2") or "").strip()
    u3 = (request.form.get("epg_url_3") or "").strip()
    c_epg = get_db()
    c_epg.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('epg_url_2', ?)", (u2,))
    c_epg.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('epg_url_3', ?)", (u3,))
    al_val = (request.form.get("auto_logout_minutes") or "10").strip()
    if not al_val.isdigit():
        al_val = "10"
    c_epg.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('auto_logout_minutes', ?)", (al_val,))
    c_epg.commit()
    c_epg.close()
    return redirect(url_for("admin"))

# Korisnici
@app.route("/admin/user/add", methods=["POST"])
def add_user():
    conn = get_db()
    cats = request.form.getlist("allowed_categories")
    allowed_cats = ",".join(cats) if cats else "*"
    allow_radio = 1 if request.form.get("allow_radio") == "1" else 0
    allow_vod = 1 if request.form.get("allow_vod") == "1" else 0
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    mac = request.form.get("mac", "").strip().upper()
    if not username and not mac:
        conn.close()
        return redirect(url_for("admin"))
    if not username and mac:
        clean_mac = mac.replace(":", "").replace("-", "")
        username = f"STB_{clean_mac[-6:]}" if len(clean_mac) >= 6 else f"STB_{clean_mac}"
    if not password:
        clean_mac = mac.replace(":", "").replace("-", "")
        password = clean_mac[-6:] if len(clean_mac) >= 6 else "stb123"
    conn.execute("INSERT OR REPLACE INTO users (username, password, expires, mac, active, allowed_categories, allow_radio, allow_vod) VALUES (?, ?, ?, ?, 1, ?, ?, ?)",
                 (username, password, request.form["expires"], mac, allowed_cats, allow_radio, allow_vod))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/user/edit/<int:uid>", methods=["GET", "POST"])
def edit_user(uid):
    conn = get_db()
    if request.method == "POST":
        active = 1 if request.form.get("active") == "1" else 0
        cats = request.form.getlist("allowed_categories") or request.form.getlist("allowed_groups")
        allowed_cats = ",".join(cats) if cats else ""
        allow_radio = 1 if request.form.get("allow_radio") == "1" else 0
        allow_vod = 1 if request.form.get("allow_vod") == "1" else 0
        expires = "unlimited" if request.form.get("unlimited") == "1" else request.form.get("expires", "2027-12-31")
        mac = request.form.get("mac", "").strip().upper()
        conn.execute(
            "UPDATE users SET username=?, password=?, expires=?, mac=?, active=?, allowed_categories=?, allow_radio=?, allow_vod=? WHERE id=?",
            (request.form["username"], request.form["password"], expires, mac, active, allowed_cats, allow_radio, allow_vod, uid)
        )
        conn.commit()
        conn.close()
        return redirect(url_for("admin"))
    u = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    categories = conn.execute("SELECT * FROM categories ORDER BY sort_order ASC, name ASC").fetchall()
    conn.close()
    if not u:
        abort(404, "Korisnik nije pronađen.")
    raw_cats = (u["allowed_categories"] or "") if "allowed_categories" in u.keys() else ""
    user_allowed_groups = [x.strip() for x in raw_cats.split(",") if x.strip()]
    return render_template_string(
        EDIT_USER_TEMPLATE,
        u=u,
        categories=categories,
        user_allowed_groups=user_allowed_groups,
    )

@app.route("/admin/user/toggle/<int:uid>")
def toggle_user(uid):
    conn = get_db()
    conn.execute("UPDATE users SET active = 1 - active WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/user/del/<int:uid>")
def del_user(uid):
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

# Kanali
@app.route("/admin/channel/add", methods=["POST"])
def add_channel():
    conn = get_db()
    raw_num = (request.form.get("number") or "").strip()
    num = int(raw_num) if raw_num.isdigit() and int(raw_num) > 0 else get_next_channel_number(conn)
    conn.execute("INSERT INTO channels (number, name, grp, url, backup_url, logo, tvg_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (num, request.form["name"], request.form["grp"], request.form["url"],
                  request.form.get("backup_url", ""), request.form.get("logo", ""), request.form.get("tvg_id", "")))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/channel/edit/<int:cid>", methods=["GET", "POST"])
def edit_channel(cid):
    conn = get_db()
    if request.method == "POST":
        use_backup = 1 if request.form.get("use_backup") == "1" else 0
        conn.execute("""
            UPDATE channels
            SET number=?, name=?, grp=?, url=?, backup_url=?, logo=?, tvg_id=?, use_backup=?
            WHERE id=?
        """, (
            int(request.form.get("number") or 0),
            request.form["name"],
            request.form["grp"],
            request.form["url"],
            request.form.get("backup_url", ""),
            request.form.get("logo", ""),
            request.form.get("tvg_id", ""),
            use_backup,
            cid
        ))
        conn.commit()
        conn.close()
        return redirect(url_for("admin"))
    ch = conn.execute("SELECT * FROM channels WHERE id=?", (cid,)).fetchone()
    categories = conn.execute("SELECT * FROM categories ORDER BY sort_order ASC, name ASC").fetchall()
    conn.close()
    if not ch:
        abort(404, "Kanal nije pronađen.")
    return render_template_string(EDIT_CHANNEL_TEMPLATE, ch=ch, epg_channels=get_epg_channel_ids(), categories=categories)

@app.route("/admin/channel/backup/<int:cid>")
def toggle_backup(cid):
    conn = get_db()
    conn.execute("UPDATE channels SET use_backup = 1 - use_backup WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))


@app.route("/admin/channel/toggle/<int:cid>")
def toggle_channel(cid):
    conn = get_db()
    ch = conn.execute("SELECT enabled FROM channels WHERE id=?", (cid,)).fetchone()
    if ch is not None:
        new_val = 0 if (ch["enabled"] is None or ch["enabled"] == 1) else 1
        conn.execute("UPDATE channels SET enabled=? WHERE id=?", (new_val, cid))
        conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/channel/del/<int:cid>")
def del_channel(cid):
    conn = get_db()
    conn.execute("DELETE FROM channels WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

# Videoteka (VOD)
@app.route("/admin/vod/add", methods=["POST"])
def add_vod():
    conn = get_db()
    conn.execute("INSERT INTO vod (title, grp, url, poster, overview, director, year, cast, duration, age_rating) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (request.form["title"], request.form["grp"], request.form["url"], request.form.get("poster", ""), request.form.get("overview", ""),
                  request.form.get("director", ""), request.form.get("year", ""), request.form.get("cast", ""), request.form.get("duration", ""), request.form.get("age_rating", "")))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/vod/edit/<int:vid>", methods=["GET", "POST"])
def edit_vod(vid):
    conn = get_db()
    if request.method == "POST":
        conn.execute("UPDATE vod SET title=?, grp=?, url=?, poster=?, overview=?, director=?, year=?, cast=?, duration=?, age_rating=? WHERE id=?",
                     (request.form["title"], request.form["grp"], request.form["url"], request.form.get("poster", ""), request.form.get("overview", ""),
                      request.form.get("director", ""), request.form.get("year", ""), request.form.get("cast", ""), request.form.get("duration", ""), request.form.get("age_rating", ""), vid))
        conn.commit()
        conn.close()
        return redirect(url_for("admin"))
    v = conn.execute("SELECT * FROM vod WHERE id=?", (vid,)).fetchone()
    conn.close()
    if not v:
        abort(404, "Film nije pronađen.")
    return render_template_string(EDIT_VOD_TEMPLATE, v=v)

@app.route("/admin/vod/del/<int:vid>")
def del_vod(vid):
    conn = get_db()
    conn.execute("DELETE FROM vod WHERE id=?", (vid,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))



@app.route("/admin/api/logos")
def api_logos():
    import os
    d = "/opt/iptvpanel/static/logos"
    os.makedirs(d, exist_ok=True)
    files = sorted([f for f in os.listdir(d) if f.lower().endswith((".png",".jpg",".jpeg",".webp",".svg"))])
    return jsonify({"logos": [{"name": f, "url": f"/static/logos/{f}"} for f in files]})

@app.route("/admin/tmdb/search")
def tmdb_search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Upiši naziv filma."}), 400
    conn = get_db()
    row = conn.execute("SELECT value FROM settings WHERE key='tmdb_api_key'").fetchone()
    conn.close()
    api_key = row["value"].strip() if row and row["value"] else ""
    if not api_key:
        return jsonify({"error": "Prvo unesi TMDB API ključ u postavkama iznad."}), 400

    try:
        # Prvo traži na hrvatskom, zatim fallback na engleski
        r = requests.get(
            "https://api.themoviedb.org/3/search/movie",
            params={"api_key": api_key, "query": query, "language": "hr-HR"},
            timeout=5
        )
        data = r.json()
        results = data.get("results", [])
        if not results:
            return jsonify({"error": "Film nije pronađen na TMDB."}), 404
        m = results[0]
        overview = m.get("overview", "")
        if not overview:
            r_en = requests.get(
                f"https://api.themoviedb.org/3/movie/{m['id']}",
                params={"api_key": api_key, "language": "en-US"},
                timeout=5
            )
            overview = r_en.json().get("overview", "")

        poster = f"https://image.tmdb.org/t/p/w500{m['poster_path']}" if m.get("poster_path") else ""
        # Dohvati prvi žanr kao kategoriju
        genre = "Filmovi"
        if m.get("genre_ids"):
            g_map = {
                28: "Akcija", 12: "Avantura", 16: "Animirani", 35: "Komedija",
                80: "Krimi", 99: "Dokumentarni", 18: "Drama", 10751: "Obiteljski",
                14: "Fantastika", 36: "Povijesni", 27: "Horor", 10402: "Glazbeni",
                9648: "Misterija", 10749: "Romantika", 878: "Sci-Fi",
                10770: "TV film", 53: "Triler", 10752: "Ratni", 37: "Vestern"
            }
            genre = g_map.get(m["genre_ids"][0], "Filmovi")

        # Dohvati detalje filma (trajanje, redatelj, glumci, dobna oznaka)
        director = ""
        actors = ""
        duration = ""
        age_rating = ""
        year = (m.get("release_date") or "")[:4]

        try:
            r_det = requests.get(
                f"https://api.themoviedb.org/3/movie/{m['id']}",
                params={
                    "api_key": api_key,
                    "language": "hr-HR",
                    "append_to_response": "credits,release_dates"
                },
                timeout=6
            )
            det = r_det.json()
            if det.get("runtime"):
                duration = f"{det['runtime']} min"
            if not year and det.get("release_date"):
                year = det["release_date"][:4]
            if not overview and det.get("overview"):
                overview = det["overview"]

            credits = det.get("credits", {})
            crew = credits.get("crew", [])
            cast = credits.get("cast", [])
            dirs = [person["name"] for person in crew if person.get("job") == "Director"]
            director = ", ".join(dirs[:2])
            actors = ", ".join([person["name"] for person in cast[:6]])

            rd_list = det.get("release_dates", {}).get("results", [])
            for cc in ("HR", "US", "GB", "DE"):
                for item in rd_list:
                    if item.get("iso_3166_1") == cc:
                        for rd in item.get("release_dates", []):
                            cert = (rd.get("certification") or "").strip()
                            if cert:
                                age_rating = cert
                                break
                    if age_rating:
                        break
                if age_rating:
                    break
        except Exception:
            pass

        return jsonify({
            "title": m.get("title", query),
            "poster": poster,
            "grp": genre,
            "overview": overview,
            "director": director,
            "year": year,
            "actors": actors,
            "duration": duration,
            "age_rating": age_rating
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/admin/tmdb/save", methods=["POST"])
def save_tmdb_key():
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('tmdb_api_key', ?)",
                 (request.form.get("tmdb_api_key", "").strip(),))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

from stalker import stalker_bp
app.register_blueprint(stalker_bp)

from flask import session
from auth_license import auth_bp, get_license_info
app.secret_key = app.secret_key or "mlinktv-session-secret-change-me"
app.register_blueprint(auth_bp)

@app.before_request
def require_admin_login():
    path = request.path
    if path.startswith("/admin") or path == "/":
        if path in ("/admin/account", "/admin/account/password", "/admin/license/activate", "/admin/admins/add") or path.startswith("/admin/admins/del/"):
            if "admin_id" not in session:
                return redirect("/login")
            return None
        if "admin_id" not in session:
            return redirect("/login")
        lic = get_license_info()
        if not lic["valid"] and session.get("admin_role") != "superadmin":
            session.clear()
            return redirect("/login")
        if not lic["valid"] and session.get("admin_role") == "superadmin":
            return redirect("/admin/account")


@app.route("/admin/api/online")
def admin_api_online():
    from datetime import datetime, timedelta
    conn = get_db()
    cutoff = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
    rows = conn.execute(
        "SELECT id, username, mac, last_ip, last_seen, last_channel, active FROM users WHERE last_seen >= ? ORDER BY last_seen DESC",
        (cutoff,)
    ).fetchall()
    conn.close()
    data = [dict(r) for r in rows]
    return {"count": len(data), "users": data}

@app.route("/admin/online")
def admin_online_page():
    return """<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<title>Online korisnici • mLinkTV</title>
<style>
  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    background: #f4f5f7;
    color: #2b2f38;
    margin: 0;
    padding: 0 24px 32px;
    font-size: 14px;
  }
  .top {
    background: #252c61;
    color: #ffffff;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 0 -24px 22px;
    padding: 14px 24px;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }
  .top h2 {
    margin: 0 0 6px 0;
    font-size: 19px;
    font-weight: 600;
    color: #ffffff;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .top h2 svg { color: #ffd22b; }
  .badge {
    background: #4a4e91;
    color: #ffffff;
    padding: 6px 14px;
    border-radius: 4px;
    font-size: 13px;
    font-weight: 600;
    border: 1px solid rgba(255, 255, 255, 0.18);
  }
  a.back {
    display: inline-block;
    color: rgba(255, 255, 255, 0.88);
    text-decoration: none;
    font-size: 13px;
    font-weight: 500;
    border: 1px solid rgba(255, 255, 255, 0.25);
    padding: 4px 10px;
    border-radius: 4px;
  }
  a.back:hover { background: rgba(255, 255, 255, 0.12); color: #ffffff; }
  table {
    width: 100%;
    border-collapse: collapse;
    background: #ffffff;
    border: 1px solid #e2e6ed;
    border-radius: 6px;
    overflow: hidden;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  }
  th, td {
    padding: 11px 14px;
    text-align: left;
    border-bottom: 1px solid #eef0f3;
  }
  th {
    background: #f8f9fb;
    color: #4b5563;
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    border-bottom: 1px solid #dcdfe6;
  }
  tr:hover td { background: #fafbfc; }
</style>
</head>
<body>
  <div class="top">
    <div>
      <h2 style="margin:0 0 4px 0;"><svg style="width:18px;height:18px;min-width:18px;flex-shrink:0;vertical-align:middle;" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="6"/></svg> Online korisnici (zadnjih 5 min)</h2>
      <a class="back" href="/admin">&larr; Natrag na Admin Panel</a>
    </div>
    <div id="cnt" class="badge">Učitavanje...</div>
  </div>
  <table>
    <thead>
      <tr><th>Korisnik</th><th>MAC adresa</th><th>Zadnji IP</th><th>Zadnji put viđen</th><th>Status</th></tr>
    </thead>
    <tbody id="rows"></tbody>
  </table>
<script>
async function loadOnline() {
  const res = await fetch("/admin/api/online");
  const data = await res.json();
  document.getElementById("cnt").textContent = data.count + " online";
  const tb = document.getElementById("rows");
  if (!data.users.length) {
    tb.innerHTML = '<tr><td colspan="5" style="color:#94a3b8;">Trenutno nema aktivnih korisnika u zadnjih 5 minuta.</td></tr>';
    return;
  }
  tb.innerHTML = data.users.map(u =>
    `<tr>
      <td><b>${u.username}</b></td>
      <td>${u.mac || "-"}</td>
      <td>${u.last_ip || "-"}</td>
      <td>${u.last_seen || "-"}</td>
      <td><b style="color:#2563eb;">${u.last_channel || "-"}</b></td>
      <td style="color:${u.active ? '#4ade80' : '#f87171'}; font-weight:bold;">${u.active ? 'AKTIVAN' : 'BANIRAN'}</td>
    </tr>`
  ).join("");
}
loadOnline();
setInterval(loadOnline, 5000);
</script>
</body>
</html>"""



@app.route("/admin/update/check")
def check_update():
    try:
        subprocess.run(["git", "-C", "/opt/iptvpanel", "fetch", "origin", "main"], check=True, timeout=20, capture_output=True)
        local_hash = subprocess.check_output(["git", "-C", "/opt/iptvpanel", "rev-parse", "--short", "HEAD"], text=True).strip()
        remote_hash = subprocess.check_output(["git", "-C", "/opt/iptvpanel", "rev-parse", "--short", "origin/main"], text=True).strip()
        behind = subprocess.check_output(["git", "-C", "/opt/iptvpanel", "rev-list", "--count", "HEAD..origin/main"], text=True).strip()
        return {
            "ok": True,
            "local": local_hash,
            "remote": remote_hash,
            "update_available": int(behind) > 0,
            "behind": int(behind)
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}, 500

@app.route("/admin/update/run", methods=["POST"])
def run_update():
    try:
        subprocess.run(["git", "-C", "/opt/iptvpanel", "fetch", "origin", "main"], check=True, timeout=30, capture_output=True)
        subprocess.run(["git", "-C", "/opt/iptvpanel", "reset", "--hard", "origin/main"], check=True, timeout=30, capture_output=True)
        check = subprocess.run(["python3", "-m", "py_compile", "/opt/iptvpanel/app.py"], capture_output=True, text=True)
        if check.returncode != 0:
            return {"ok": False, "error": "Greška u sintaksi: " + check.stderr}, 500
        # Restart servisa s malim kašnjenjem da preglednik dobije odgovor
        subprocess.Popen(["bash", "-c", "sleep 2 && systemctl restart iptvpanel"])
        return {"ok": True, "message": "Panel je nadograđen! Servis se restarta za 2 sekunde..."}
    except Exception as e:
        return {"ok": False, "error": str(e)}, 500


@app.context_processor
def inject_unread_messages():
    cnt = 0
    if session.get("admin_role") == "superadmin":
        try:
            conn_m = sqlite3.connect("/opt/iptvpanel/panel.db")
            row_m = conn_m.execute("SELECT COUNT(*) FROM license_requests WHERE COALESCE(is_read, 0) = 0").fetchone()
            cnt = row_m[0] if row_m else 0
            conn_m.close()
        except Exception:
            cnt = 0
    return dict(unread_msg_count=cnt)


from plex_hdhr import plex_bp
from tvh_sim import tvh_bp
app.register_blueprint(plex_bp)
app.register_blueprint(tvh_bp)


from mag_portal import mag_bp
app.register_blueprint(mag_bp)


def get_epg_channel_ids():
    import gzip, json, os, time, urllib.request, xml.etree.ElementTree as ET
    cf = "/tmp/epg_channels_cache.json"
    if os.path.exists(cf) and time.time() - os.path.getmtime(cf) < 1800:
        try:
            d = json.load(open(cf, encoding="utf-8"))
            if d:
                return d
        except Exception:
            pass
    urls = []
    try:
        conn = get_db()
        for k in ("epg_url", "epg_url_2", "epg_url_3"):
            row = conn.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
            if row and row["value"] and row["value"].strip():
                urls.append(row["value"].strip())
        conn.close()
    except Exception as e:
        print("[EPG] DB greška:", e, flush=True)

    seen, res = set(), []
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=20).read()
            if u.lower().endswith(".gz") or raw[:2] == bytes([31, 139]):
                raw = gzip.decompress(raw)
            cnt = 0
            for ch in ET.fromstring(raw).findall("channel"):
                cid = (ch.get("id") or "").strip()
                if cid and cid not in seen:
                    seen.add(cid)
                    dn = ch.find("display-name")
                    res.append({"id": cid, "name": dn.text.strip() if dn is not None and dn.text else cid})
                    cnt += 1
            print(f"[EPG] Učitano {cnt} kanala iz {u}", flush=True)
        except Exception as e:
            print(f"[EPG] Greška pri učitavanju {u}: {e}", flush=True)

    res.sort(key=lambda x: x["name"].lower())
    if res:
        try:
            json.dump(res, open(cf, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass
    return res


@app.after_request
def inject_i18n_script(response):
    try:
        if response.content_type and "text/html" in response.content_type:
            html = response.get_data(as_text=True)
            if "/static/i18n.js" not in html and "</body>" in html:
                html = html.replace("</body>", '<script src="/static/i18n.js?v=15"></script></body>', 1)
                response.set_data(html)
    except Exception:
        pass
    return response

@app.route("/admin/backup/download", methods=["GET"])
def backup_download():
    import os, sqlite3
    from datetime import datetime
    from flask import send_file, request, redirect, flash
    db_path = "/opt/iptvpanel/panel.db"
    if not os.path.exists(db_path):
        flash("Baza podataka nije pronađena.", "danger")
        return redirect(request.referrer or "/")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_backup = f"/tmp/panel_backup_{ts}.db"
    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(tmp_backup)
    src.backup(dst)
    dst.close()
    src.close()
    return send_file(tmp_backup, as_attachment=True, download_name=f"mlinktv_backup_{ts}.db", mimetype="application/x-sqlite3")


@app.route("/admin/backup/restore", methods=["POST"])
def backup_restore():
    import os, shutil, sqlite3
    from datetime import datetime
    from flask import request, redirect, flash
    db_path = "/opt/iptvpanel/panel.db"
    file = request.files.get("backup_file")
    if not file or not file.filename.endswith(".db"):
        flash("Odaberite ispravnu .db datoteku sigurnosne kopije.", "danger")
        return redirect(request.referrer or "/")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_upload = f"/tmp/panel_upload_{ts}.db"
    file.save(tmp_upload)
    try:
        conn = sqlite3.connect(tmp_upload)
        check = conn.execute("PRAGMA integrity_check;").fetchone()
        conn.close()
        if not check or check[0] != "ok":
            raise ValueError("Neispravan integritet baze.")
    except Exception:
        if os.path.exists(tmp_upload):
            os.remove(tmp_upload)
        flash("Učitana datoteka nije valjana SQLite baza podataka.", "danger")
        return redirect(request.referrer or "/")
    shutil.copy2(db_path, f"{db_path}.before_restore_{ts}.bak")
    shutil.move(tmp_upload, db_path)
    flash("Sigurnosna kopija je uspješno vraćena! Osvježite stranicu.", "success")
    return redirect(request.referrer or "/")



@app.route("/admin/restart_panel", methods=["POST"])
def admin_restart_panel():
    import subprocess, threading, time
    if not session.get("logged_in") and not session.get("admin"):
        return jsonify({"ok": False, "error": "Unauthorized"}), 401

    def _restart():
        time.sleep(1)
        subprocess.Popen(["systemctl", "restart", "iptvpanel"])

    threading.Thread(target=_restart, daemon=True).start()
    return jsonify({"ok": True, "message": "Panel se ponovno pokreće..."})

@app.route("/admin/reboot_server", methods=["POST"])
def admin_reboot_server():
    import subprocess, threading, time
    if not session.get("logged_in") and not session.get("admin"):
        return jsonify({"ok": False, "error": "Unauthorized"}), 401

    def _reboot():
        time.sleep(1)
        subprocess.Popen(["/sbin/reboot"])

    threading.Thread(target=_reboot, daemon=True).start()
    return jsonify({"ok": True, "message": "Server se ponovno pokreće..."})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000, threaded=True)
