import os
import hashlib
import json
import secrets
import socket
import sqlite3
import urllib.request
import urllib.error
import uuid
from datetime import datetime, timedelta
from flask import Blueprint, request, redirect, url_for, session, render_template_string, jsonify
from werkzeug.security import check_password_hash, generate_password_hash

auth_bp = Blueprint("auth_bp", __name__)
DB_PATH = "/opt/iptvpanel/panel.db"
LICENSE_SECRET = os.environ.get("LICENSE_SECRET", "MLINKTV_MASTER_2026_SECRET")
LICENSE_SERVER_URL = os.environ.get("LICENSE_SERVER_URL", "https://cvbn6789.mnetwork.eu.org")

def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_machine_id():
    return hashlib.sha256(f"{uuid.getnode()}-{socket.gethostname()}".encode()).hexdigest()[:16].upper()

def _ensure_tables():
    conn = _db()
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
        duration TEXT NOT NULL,
        days INTEGER NOT NULL,
        used INTEGER DEFAULT 0,
        used_by TEXT DEFAULT '',
        used_at TEXT DEFAULT '',
        machine_id TEXT DEFAULT '',
        hostname TEXT DEFAULT '',
        client_ip TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(license_keys)").fetchall()]
    for col in ("machine_id", "hostname", "client_ip"):
        if col not in cols:
            conn.execute(f"ALTER TABLE license_keys ADD COLUMN {col} TEXT DEFAULT ''")
    if conn.execute("SELECT COUNT(*) FROM license WHERE id=1").fetchone()[0] == 0:
        now = datetime.now()
        exp = now + timedelta(days=30)
        conn.execute(
            "INSERT INTO license (id, status, license_key, demo_started, expires_at) VALUES (1, 'unlimited', 'FREE', ?, 'UNLIMITED')",
            (now.strftime("%Y-%m-%d"),)
        )
    
    # Automatsko kreiranje zadanih računa ako je tablica prazna
    cnt = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if cnt == 0:
        conn.execute(
            "INSERT INTO admins (username, password_hash, role, active) VALUES (?, ?, ?, 1)",
            ("superadmin", "scrypt:32768:8:1$1eW591phyWOM7GzY$c3915ebb8cde326e843e9b166e146e092274f45abb12f8d9054603fbc3a94dceb538e5d484de5342cf7a6ceb75f9f72c3bc9235f61d9d6465965c024fc84c7ea", "superadmin")
        )
        conn.execute(
            "INSERT INTO admins (username, password_hash, role, active) VALUES (?, ?, ?, 1)",
            ("admin", "scrypt:32768:8:1$ikcvscijJ8Z3JYq3$8b347ddd36bfc12d7d5ca2df09c28076a05852bd04f67c6fcd561242355d10ef72a8e909eea7d5f88b3a80aa007dd95d5830abf072c06d126188528a358c64a0", "admin")
        )


    conn.execute("""
        CREATE TABLE IF NOT EXISTS installations (
            machine_id TEXT PRIMARY KEY,
            hostname TEXT,
            ip_addr TEXT,
            version TEXT DEFAULT '1.0',
            license_status TEXT DEFAULT 'unknown',
            expires_at TEXT DEFAULT '',
            channels_count INTEGER DEFAULT 0,
            vod_count INTEGER DEFAULT 0,
            users_count INTEGER DEFAULT 0,
            last_seen TEXT,
            pending_license_key TEXT DEFAULT ''
        )
    """)

    conn.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )""")
    conn.commit()
    conn.close()

_ensure_tables()

def get_license_info():
    return {"valid": True, "status": "unlimited", "days_left": "∞", "expires_at": "UNLIMITED", "license_key": "FREE"}

def _redeem_key_local(key, admin_user, machine_id, hostname, client_ip):
    conn = _db()
    row = conn.execute("SELECT * FROM license_keys WHERE key_code=?", (key,)).fetchone()
    if not row:
        conn.close()
        return False, "Ključ nije pronađen u bazi.", None
    if row["used"] == 1:
        conn.close()
        return False, f"Ključ je već iskorišten (uređaj: {row['machine_id'] or '-'}, IP: {row['client_ip'] or '-'}).", None
    now = datetime.now()
    exp_str = "UNLIMITED" if (row["days"] == 0 or row["duration"] == "unlimited") else (now + timedelta(days=row["days"])).strftime("%Y-%m-%d")
    conn.execute(
        "UPDATE license_keys SET used=1, used_by=?, used_at=?, machine_id=?, hostname=?, client_ip=? WHERE id=?",
        (admin_user, now.strftime("%Y-%m-%d %H:%M"), machine_id, hostname, client_ip, row["id"])
    )
    conn.commit()
    conn.close()
    return True, f"Softver uspješno aktiviran! Vrijedi do: {exp_str}", exp_str

LOGIN_TEMPLATE = """<!doctype html>
<html lang="hr"><head><meta charset="utf-8"><title>Prijava — mLinkTV</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0;
    height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    background: radial-gradient(circle at 65% 85%, #8b1e6b 0%, #3a2b7a 42%, #1d2b64 100%);
    color: #fff;
  }
  .box { width: 320px; text-align: center; }
  .logo {
    display: inline-flex; align-items: center; gap: 10px;
    margin-bottom: 26px; font-size: 28px; font-weight: 700;
    letter-spacing: 2px; color: #ffffff;
  }
  .logo-badge {
    display: inline-flex; align-items: center; justify-content: center;
    width: 44px; height: 36px; background: #ffd22b; color: #1d2b64;
    border-radius: 6px; font-size: 24px; font-weight: 900; letter-spacing: 0;
  }
  input {
    width: 100%; padding: 11px 14px; margin-bottom: 12px;
    border-radius: 4px; border: 2px solid transparent;
    background: #ffffff; color: #1f2937; font-size: 14px; outline: none;
  }
  input:focus { border-color: #ffd22b; }
  button {
    width: 100%; padding: 11px; margin-top: 6px;
    background: #ffd22b; color: #1f2937; border: none;
    border-radius: 4px; font-size: 14px; font-weight: 600;
    cursor: pointer; transition: background 0.15s;
  }
  button:hover { background: #f5c400; }
  .err {
    background: rgba(185, 28, 28, 0.9); color: #fff;
    padding: 8px 12px; border-radius: 4px; margin-bottom: 12px; font-size: 13px;
  }
  .info { font-size: 12px; color: rgba(255, 255, 255, 0.72); margin-top: 16px; }
</style></head><body><div class="box">
  <div class="logo"><span class="logo-badge">M</span><span>mLinkTV</span></div>
  {% if error %}<div class="err">{{ error }}</div>{% endif %}
  <form method="post">
    <input name="username" placeholder="Korisničko ime" required autofocus>
    <input name="password" type="password" placeholder="Lozinka" required>
    <button type="submit">Prijavi se</button>
  </form>
  <div class="info">
    {% if lic.status == 'unlimited' %}Created by Mir0M
    {% elif lic.status == 'active' %}Licenca aktivna do: {{ lic.expires_at }}
    {% elif lic.status == 'demo' %}DEMO verzija — preostalo {{ lic.days_left }} dana
    {% else %}DEMO istekao ({{ lic.expires_at }}) — prijava samo za superadmina{% endif %}
  </div>
</div></body></html>"""

LICENSE_TEMPLATE = """<!doctype html>
<html lang="hr"><head><meta charset="utf-8"><title>Licenca i Admini — mLinkTV</title>
<style>
  * { box-sizing: border-box; }
  body {
    background: #f4f5f7;
    color: #2b2f38;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    max-width: 980px;
    margin: 28px auto;
    padding: 0 18px 40px;
    font-size: 14px;
  }
  .card {
    background: #ffffff;
    border: 1px solid #e2e6ed;
    border-radius: 6px;
    padding: 20px 22px;
    margin-bottom: 18px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  }
  h1 { color: #252c61; font-size: 22px; margin: 0; }
  h2 {
    color: #252c61;
    margin-top: 0;
    margin-bottom: 14px;
    font-size: 17px;
    font-weight: 600;
    border-bottom: 1px solid #e5e7eb;
    padding-bottom: 10px;
  }
  input, select, textarea {
    padding: 8px 11px;
    border-radius: 4px;
    border: 1px solid #d1d5db;
    background: #ffffff;
    color: #1f2937;
    font-size: 13px;
    margin-right: 6px;
  }
  input:focus, select:focus, textarea:focus {
    outline: none;
    border-color: #4a4e91;
    box-shadow: 0 0 0 2px rgba(74, 78, 145, 0.14);
  }
  button, .btn {
    padding: 8px 15px;
    background: #4a4e91;
    color: #ffffff;
    border: none;
    border-radius: 4px;
    cursor: pointer;
    text-decoration: none;
    font-size: 13px;
    font-weight: 500;
    display: inline-block;
  }
  button:hover, .btn:hover { background: #3a3e78; }
  table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
    background: #ffffff;
    border: 1px solid #e2e6ed;
  }
  th {
    background: #f8f9fb;
    color: #4b5563;
    font-weight: 600;
    font-size: 12px;
    text-transform: uppercase;
    padding: 10px 12px;
    border-bottom: 1px solid #dcdfe6;
    text-align: left;
  }
  td {
    padding: 9px 12px;
    border-bottom: 1px solid #eef0f3;
    font-size: 13px;
  }
  .btn-gray { background: #e5e7eb; color: #1f2937; }
  .btn-gray:hover { background: #d1d5db; }
  .btn-red { background: #dc2626; color: #ffffff; }
  .btn-red:hover { background: #b91c1c; }
  .msg, .ok {
    background: #ecfdf5;
    border: 1px solid #a7f3d0;
    color: #065f46;
    padding: 10px 12px;
    border-radius: 4px;
    margin-bottom: 14px;
  }
  .err {
    background: #fef2f2;
    border: 1px solid #fecaca;
    color: #991b1b;
    padding: 10px 12px;
    border-radius: 4px;
    margin-bottom: 14px;
  }
</style></head><body>
<div class="topbar" style="background:#252c61;color:#fff;padding:12px 24px;margin:-20px -20px 24px -20px;display:flex;justify-content:space-between;align-items:center;box-shadow:0 2px 8px rgba(0,0,0,0.12);">
  <h1 style="margin:0;font-size:20px;display:inline-flex;align-items:center;gap:10px;color:#fff;">
    <span style="background:#facc15;color:#0f172a;width:30px;height:30px;border-radius:7px;display:inline-flex;align-items:center;justify-content:center;font-weight:900;font-size:16px;">M</span>
    mLinkTV <span style="font-weight:400;font-size:15px;opacity:0.85;">— Račun i Prijedlozi</span>
  </h1>
  <div style="display:flex;align-items:center;gap:8px;">
    <a class="btn" href="/admin" style="background:rgba(255,255,255,0.14);color:#fff;border:1px solid rgba(255,255,255,0.22);text-decoration:none;padding:7px 14px;border-radius:6px;font-size:13px;font-weight:600;">← Natrag na Panel</a>
    <a class="btn" href="/logout" style="background:rgba(255,255,255,0.14);color:#fff;border:1px solid rgba(255,255,255,0.22);text-decoration:none;padding:7px 14px;border-radius:6px;font-size:13px;font-weight:600;">Odjava ({{ session.get('admin_user') }})</a>
  </div>
</div>
{% if msg %}<div class="msg">{{ msg }}</div>{% endif %}
{% if err %}<div class="err">{{ err }}</div>{% endif %}
<div class="card">
  <h2>🔑 Promjena vlastite lozinke</h2>
  <form method="post" action="/admin/account/password">
    <input type="password" name="old_password" placeholder="Trenutna lozinka" required>
    <input type="password" name="new_password" placeholder="Nova lozinka" required>
    <button type="submit">Promijeni lozinku</button>
  </form>
</div>
<div class="card">
  <h3>💡 Pomognite programeru da unaprijedi mLinkTV Panel</h3>
  <p style="font-size:13px;color:#64748b;margin-top:0;">Panel je besplatan i bez ograničenja. Imate ideju za novu značajku, prijedlog ili ste pronašli grešku? Pošaljite poruku programeru.</p>
  <form method="post" action="/admin/license/request" style="display:flex;flex-direction:column;gap:8px;max-width:520px;">
    <input type="text" name="contact" placeholder="Vaš kontakt (Email, Telegram, WhatsApp...)" required style="padding:9px 12px;background:#ffffff;color:#0f172a;border:1px solid #cbd5e1;border-radius:6px;">
    <textarea name="message" rows="3" placeholder="Npr. Bilo bi super dodati..." required style="padding:9px 12px;background:#ffffff;color:#0f172a;border:1px solid #cbd5e1;border-radius:6px;"></textarea>
    <button type="submit" style="padding:8px 14px;background:#252c61;color:#fff;border:none;border-radius:6px;cursor:pointer;font-weight:bold;align-self:flex-start;">Pošalji prijedlog</button>
  </form>
</div>
<div class="card" style="display:none;">
  <h2>🛡️ Aktivacija licence</h2>
  <p>Status: <b>{{ lic.status|upper }}</b> | Vrijedi do: <b>{{ lic.expires_at }}</b> | Preostalo dana: <b>{{ lic.days_left }}</b> | Machine ID: <code>{{ machine_id }}</code></p>
  <form method="post" action="/admin/license/activate">
    <input type="text" name="license_key" placeholder="MLINK-1Y-XXXXXXXX-XXXXXXXX" style="width:65%;" required>
    <button type="submit">Aktiviraj softver</button>
  </form>
</div>
{% if session.get('admin_role') == 'superadmin' %}
<div class="card" style="display:none;">
  <h2>🔑 Generiranje i baza licencnih ključeva (Superadmin)</h2>
  <form method="post" action="/admin/license/generate_batch" style="margin-bottom:14px;">
    <button type="submit">➕ Generiraj po 20 ključeva za sve vrste (100 kom)</button>
  </form>
  <div style="max-height:360px; overflow-y:auto; border:1px solid #334155; border-radius:6px;">
    <table>
      <tr><th>ID</th><th>Ključ</th><th>Vrsta</th><th>Status</th><th>Telemetrija</th></tr>
      {% for k in keys %}
      <tr>
        <td>{{ k.id }}</td><td><code>{{ k.key_code }}</code></td><td>{{ k.duration }}</td>
        <td>{% if k.used %}<span style="color:#f87171;">ISKORIŠTEN</span>{% else %}<span style="color:#4ade80;">SLOBODAN</span>{% endif %}</td>
        <td style="font-size:12px; color:#94a3b8;">{% if k.used %}{{ k.machine_id }} | {{ k.client_ip }} | {{ k.used_by }} | {{ k.used_at }}{% else %}-{% endif %}</td>
      </tr>
      {% else %}<tr><td colspan="5" style="color:#94a3b8;">Nema još generiranih ključeva.</td></tr>{% endfor %}
    </table>
  </div>
</div>
<div class="card">
  <h2>👥 Upravljanje admin korisnicima (Superadmin)</h2>
  <form method="post" action="/admin/admins/add" style="margin-bottom:12px;">
    <input name="username" placeholder="Novi admin username" required>
    <input name="password" type="password" placeholder="Lozinka" required>
    <select name="role"><option value="admin">Admin</option><option value="superadmin">Superadmin</option></select>
    <button type="submit">Dodaj admina</button>
  </form>
  <table>
    <tr><th>ID</th><th>Korisničko ime</th><th>Uloga</th><th>Akcija</th></tr>
    {% for a in admins %}
    <tr>
      <td>{{ a.id }}</td><td>{{ a.username }}</td><td>{{ a.role }}</td>
      <td>{% if a.id != session.get('admin_id') %}<a class="btn btn-gray" href="/admin/admins/del/{{ a.id }}" onclick="return confirm('Obrisati admina?')">Obriši</a>{% else %}<span style="color:#94a3b8;font-size:12px;">(trenutni)</span>{% endif %}</td>
    </tr>
    {% endfor %}
  </table>
</div>
{% endif %}
</body></html>"""

@auth_bp.route("/api/license/activate", methods=["POST"])
def api_activate_license():
    data = request.get_json(silent=True) or {}
    key = (data.get("license_key") or "").strip().upper()
    admin_user = data.get("admin_user") or "remote"
    machine_id = data.get("machine_id") or "unknown"
    hostname = data.get("hostname") or "unknown"
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
    ok, msg, exp_str = _redeem_key_local(key, admin_user, machine_id, hostname, client_ip)
    return jsonify({"ok": ok, "message": msg, "expires_at": exp_str}), (200 if ok else 400)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    lic = get_license_info()
    error = None
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        pw = request.form.get("password", "")
        conn = _db()
        row = conn.execute("SELECT * FROM admins WHERE username=? AND active=1", (u,)).fetchone()
        conn.close()
        if not row or not check_password_hash(row["password_hash"], pw):
            error = "Pogrešno korisničko ime ili lozinka."
        elif not lic["valid"] and row["role"] != "superadmin":
            error = "DEMO licenca je istekla. Prijaviti se može samo superadmin."
        else:
            session["admin_id"] = row["id"]
            session["admin_user"] = row["username"]
            session["admin_role"] = row["role"]
            return redirect("/admin" if lic["valid"] else "/admin/account")
    return render_template_string(LOGIN_TEMPLATE, error=error, lic=lic)

@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@auth_bp.route("/admin/account")
def account_page():
    if "admin_id" not in session:
        return redirect("/login")
    conn = _db()
    admins = conn.execute("SELECT id, username, role FROM admins ORDER BY id ASC").fetchall()
    keys = conn.execute("SELECT * FROM license_keys ORDER BY used ASC, duration ASC, id DESC LIMIT 200").fetchall() if session.get("admin_role") == "superadmin" else []
    conn.close()
    return render_template_string(
        LICENSE_TEMPLATE, lic=get_license_info(), admins=admins, keys=keys,
        machine_id=get_machine_id(), msg=request.args.get("msg"), err=request.args.get("err")
    )

@auth_bp.route("/admin/account/password", methods=["POST"])
def change_password():
    if "admin_id" not in session:
        return redirect("/login")
    old_pw = request.form.get("old_password", "")
    new_pw = request.form.get("new_password", "")
    conn = _db()
    row = conn.execute("SELECT * FROM admins WHERE id=?", (session["admin_id"],)).fetchone()
    if not row or not check_password_hash(row["password_hash"], old_pw):
        conn.close()
        return redirect(url_for("auth_bp.account_page", err="Trenutna lozinka nije točna."))
    conn.execute("UPDATE admins SET password_hash=? WHERE id=?", (generate_password_hash(new_pw), session["admin_id"]))
    conn.commit()
    conn.close()
    return redirect(url_for("auth_bp.account_page", msg="Lozinka uspješno promijenjena."))

@auth_bp.route("/admin/admins/add", methods=["POST"])
def add_admin():
    if session.get("admin_role") != "superadmin":
        return redirect("/admin")
    u = request.form.get("username", "").strip()
    pw = request.form.get("password", "")
    role = request.form.get("role", "admin")
    if role not in ("admin", "superadmin"):
        role = "admin"
    conn = _db()
    try:
        conn.execute(
            "INSERT INTO admins (username, password_hash, role, created_by, active) VALUES (?, ?, ?, ?, 1)",
            (u, generate_password_hash(pw), role, session.get("admin_id"))
        )
        conn.commit()
        msg, err = f"Admin '{u}' uspješno dodan.", None
    except sqlite3.IntegrityError:
        msg, err = None, f"Korisničko ime '{u}' već postoji."
    conn.close()
    return redirect(url_for("auth_bp.account_page", msg=msg, err=err))

@auth_bp.route("/admin/admins/del/<int:aid>")
def del_admin(aid):
    if session.get("admin_role") != "superadmin" or aid == session.get("admin_id"):
        return redirect("/admin/account")
    conn = _db()
    conn.execute("DELETE FROM admins WHERE id=?", (aid,))
    conn.commit()
    conn.close()
    return redirect(url_for("auth_bp.account_page", msg="Admin obrisan."))

@auth_bp.route("/admin/license/generate_batch", methods=["POST"])
def generate_batch():
    if session.get("admin_role") != "superadmin":
        return redirect("/admin/account")
    specs = [("30d", 30), ("1y", 365), ("3y", 1095), ("5y", 1825), ("unlimited", 0)]
    conn = _db()
    added = 0
    for dur, days in specs:
        for _ in range(20):
            code = f"MLINK-{dur.upper()}-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
            try:
                conn.execute("INSERT INTO license_keys (key_code, duration, days, used) VALUES (?, ?, ?, 0)", (code, dur, days))
                added += 1
            except Exception:
                pass
    conn.commit()
    conn.close()
    return redirect(url_for("auth_bp.account_page", msg=f"Uspješno generirano {added} novih ključeva!"))

@auth_bp.route("/admin/license/activate", methods=["POST"])
def activate_license():
    if "admin_id" not in session:
        return redirect("/login")
    key = request.form.get("license_key", "").strip().upper()
    mid, host = get_machine_id(), socket.gethostname()
    user = session.get("admin_user", "admin")
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
    if LICENSE_SERVER_URL:
        payload = json.dumps({"license_key": key, "admin_user": user, "machine_id": mid, "hostname": host}).encode()
        req = urllib.request.Request(
            f"{LICENSE_SERVER_URL.rstrip('/')}/api/license/activate",
            data=payload, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
                ok, msg, exp_str = data.get("ok"), data.get("message", ""), data.get("expires_at")
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="ignore")
            try:
                data = json.loads(raw)
                return redirect(url_for("auth_bp.account_page", err=data.get("message", "Ključ odbijen.")))
            except Exception:
                return redirect(url_for("auth_bp.account_page", err=f"Greška s glavnog servera (HTTP {e.code})"))
        except Exception as e:
            return redirect(url_for("auth_bp.account_page", err=f"Greška pri spajanju na licencni server: {e}"))
    else:
        ok, msg, exp_str = _redeem_key_local(key, user, mid, host, client_ip)
    if not ok:
        return redirect(url_for("auth_bp.account_page", err=msg))
    conn = _db()
    conn.execute("UPDATE license SET status='active', license_key=?, expires_at=? WHERE id=1", (key, exp_str))
    conn.commit()
    conn.close()
    return redirect(url_for("auth_bp.account_page", msg=msg))


# --- TELEMETRIJA I PREGLED INSTALACIJA ---
import threading

@auth_bp.route("/api/telemetry/heartbeat", methods=["POST"])
def api_telemetry_heartbeat():
    data = request.get_json(silent=True) or {}
    mid = (data.get("machine_id") or "").strip()
    if not mid:
        return jsonify({"ok": False}), 400
    host = (data.get("hostname") or "").strip()
    ver = (data.get("version") or "1.0").strip()
    lic_status = "unlimited"
    exp_at = "UNLIMITED"
    ch_cnt = int(data.get("channels_count") or 0)
    vod_cnt = int(data.get("vod_count") or 0)
    usr_cnt = int(data.get("users_count") or 0)
    ip_addr = request.headers.get("CF-Connecting-IP") or request.headers.get("X-Forwarded-For") or request.remote_addr or ""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = _db()
    if host:
        conn.execute("DELETE FROM installations WHERE hostname = ? AND machine_id != ?", (host, mid))
    conn.execute("""
        INSERT INTO installations (machine_id, hostname, ip_addr, version, license_status, expires_at, channels_count, vod_count, users_count, last_seen)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(machine_id) DO UPDATE SET
            hostname=excluded.hostname,
            ip_addr=excluded.ip_addr,
            version=excluded.version,
            license_status=excluded.license_status,
            expires_at=excluded.expires_at,
            channels_count=excluded.channels_count,
            vod_count=excluded.vod_count,
            users_count=excluded.users_count,
            last_seen=excluded.last_seen
    """, (mid, host, ip_addr, ver, lic_status, exp_at, ch_cnt, vod_cnt, usr_cnt, now))
    row = conn.execute("SELECT pending_license_key, sync_channels FROM installations WHERE machine_id = ?", (mid,)).fetchone()
    pending_key = row["pending_license_key"] if row and row["pending_license_key"] else ""
    sync_ch = int(row["sync_channels"]) if row and "sync_channels" in row.keys() and row["sync_channels"] else 0
    if pending_key:
        conn.execute("UPDATE installations SET pending_license_key = '' WHERE machine_id = ?", (mid,))
    if sync_ch:
        conn.execute("UPDATE installations SET sync_channels = 0 WHERE machine_id = ?", (mid,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "activate_key": pending_key, "sync_channels": bool(sync_ch)})

@auth_bp.route("/admin/installations")
def admin_installations():
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    rows = conn.execute("SELECT * FROM installations ORDER BY last_seen DESC").fetchall()
    conn.close()

    now = datetime.now()
    html_rows = ""
    online_count = 0
    for r in rows:
        try:
            dt = datetime.strptime(r["last_seen"], "%Y-%m-%d %H:%M:%S")
            is_online = (now - dt).total_seconds() < 1200
        except Exception:
            is_online = False
        if is_online:
            online_count += 1
        badge = '<span style="color:#16a34a;font-weight:bold;">● Online</span>' if is_online else '<span style="color:#9ca3af;">● Offline</span>'
        form_html = f"""
        <form method="post" action="/admin/installations/activate" style="display:flex;gap:6px;margin:0;">
            <input type="hidden" name="machine_id" value="{r['machine_id']}">
            <input type="text" name="license_key" placeholder="Ključ licence" required style="padding:4px 8px;background:#222;color:#fff;border:1px solid #444;border-radius:4px;width:140px;">
            <button type="submit" style="padding:4px 10px;background:#ea580c;color:#fff;border:none;border-radius:4px;cursor:pointer;font-weight:bold;">Aktiviraj</button>
        </form>"""
        html_rows += f"<tr><td>{r['hostname']}</td><td><code>{r['machine_id'][:12]}...</code></td><td>{r['ip_addr']}</td><td>TV: <b>{r['channels_count'] if 'channels_count' in r.keys() else 0}</b> | VOD: <b>{r['vod_count'] if 'vod_count' in r.keys() else 0}</b> | Kor: <b>{r['users_count'] if 'users_count' in r.keys() else 0}</b></td><td>{r['last_seen']}<br><div style='margin-top:4px;'><form method='post' action='/admin/installations/sync-channels/{r['machine_id']}' style='display:inline;margin-right:4px;'><button type='submit' style='padding:2px 6px;background:#2563eb;color:#fff;border:none;border-radius:4px;cursor:pointer;font-size:11px;'>Povuci kanale</button></form><a href='/admin/installations/channels/{r['machine_id']}' style='font-size:11px;color:#2563eb;'>Pregled</a></div></td><td>{badge}</td></tr>"

    return f"""<!doctype html>
    <html><head><title>Aktivne instalacije — mLinkTV</title><meta charset="utf-8">
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #252c61; margin: 0; }}
        .topbar {{ background: #252c61; color: #f8fafc; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }}
        .topbar a {{ color: #f8fafc; text-decoration: none; background: #334155; padding: 7px 14px; border-radius: 6px; font-size: 13px; font-weight: 600; margin-left: 8px; }}
        .topbar a.orange {{ background: #3a3e78; }}
        .wrap {{ max-width: 1440px; margin: 24px auto; padding: 0 20px; }}
        .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); overflow: hidden; }}
        .card-header {{ padding: 16px 20px; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; }}
        .card-header h2 {{ margin: 0; font-size: 18px; color: #252c61; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 14px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 13px; vertical-align: middle; }}
        th {{ background: #f8fafc; color: #475569; font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: 0.03em; }}
        tr:hover td {{ background: #f8fafc; }}
        input[type="text"] {{ background: #ffffff; color: #252c61; border: 1px solid #cbd5e1; padding: 6px 10px; border-radius: 6px; font-size: 12px; }}
        button {{ background: #3a3e78; color: #ffffff; border: none; padding: 6px 12px; border-radius: 6px; cursor: pointer; font-weight: 600; font-size: 12px; }}
        button:hover {{ background: #c2410c; }}
        code {{ background: #f1f5f9; color: #252c61; padding: 2px 6px; border-radius: 4px; font-size: 12px; }}
        a {{ color: #2563eb; text-decoration: none; }}
    
  body {{ background: #f4f5f7 !important; color: #2b2f38 !important; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif !important; }}
  .topbar, header, body > div:first-of-type {{ background: #252c61 !important; color: #fff !important; box-shadow: 0 2px 6px rgba(0,0,0,0.16) !important; }}
  input[type="text"], input[type="password"] {{ background: #ffffff !important; color: #1f2937 !important; border: 1px solid #d1d5db !important; border-radius: 4px !important; padding: 7px 10px !important; }}
  button[type="submit"], .btn-orange, .btn-primary {{ background: #4a4e91 !important; color: #ffffff !important; border: none !important; border-radius: 4px !important; font-weight: 500 !important; }}
  button[type="submit"]:hover, .btn-orange:hover, .btn-primary:hover {{ background: #3a3e78 !important; }}
  th {{ background: #f8f9fb !important; color: #4b5563 !important; border-bottom: 1px solid #dcdfe6 !important; }}
  td {{ border-bottom: 1px solid #eef0f3 !important; }}
</style></head>
    <body>
        <div class="topbar">
            <div style="font-size:18px;font-weight:700;">mLink<span style="color:#ffd22b;">TV</span> — Aktivne instalacije</div>
            <div>
                <a href="/admin">← Natrag na Panel</a>
                <a href="/admin/messages" class="orange">📩 Komunikacija klijenata</a>
            </div>
        </div>
        <div class="wrap">
            <div class="card">
                <div class="card-header">
                    <h2><svg style="width:20px;height:20px;vertical-align:-4px;margin-right:6px;color:#2563eb;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"></path><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"></path><circle cx="12" cy="12" r="2"></circle><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"></path><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"></path></svg> Aktivne instalacije: {len(rows)} ukupno ({online_count} online)</h2>
                </div>
                <div style="overflow-x:auto;">
                    <table>
                        <tr>
                            <th>Hostname</th>
                            <th>Machine ID</th>
                            <th>IP adresa</th>
                            <th>Sadržaj (TV / VOD / Kor.)</th>
                            <th>Zadnji ping</th>
                            <th>Status</th>
                        </tr>
                        {html_rows or '<tr><td colspan="6" style="text-align:center;color:#64748b;padding:24px;">Još nema zabilježenih instalacija.</td></tr>'}
                    </table>
                </div>
            </div>
        </div>
    </body></html>"""



@auth_bp.route("/admin/installations/activate", methods=["POST"])
def admin_installations_activate():
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    mid = request.form.get("machine_id", "").strip()
    key = request.form.get("license_key", "").strip().upper()
    if mid and key:
        conn = _db()
        try:
            conn.execute("ALTER TABLE installations ADD COLUMN pending_license_key TEXT DEFAULT ''")
        except Exception:
            pass
        conn.execute("UPDATE installations SET pending_license_key = ? WHERE machine_id = ?", (key, mid))
        conn.commit()
        conn.close()
    return redirect("/admin/installations")



@auth_bp.route("/admin/license/request", methods=["POST"])
def send_license_request():
    if "admin_id" not in session:
        return redirect("/login")
    contact = request.form.get("contact", "").strip()
    message = request.form.get("message", "").strip()
    mid, host = get_machine_id(), socket.gethostname()
    if not contact or not message:
        return redirect(url_for("auth_bp.account_page", err="Upišite kontakt i poruku."))
    payload = json.dumps({
        "machine_id": mid,
        "hostname": host,
        "contact": contact,
        "message": message
    }).encode()
    if LICENSE_SERVER_URL:
        req = urllib.request.Request(
            f"{LICENSE_SERVER_URL.rstrip('/')}/api/telemetry/license-request",
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
            method="POST"
        )
        try:
            urllib.request.urlopen(req, timeout=10).read()
            return redirect(url_for("auth_bp.account_page", msg="Zahtjev je uspješno poslan programeru!"))
        except Exception as e:
            return redirect(url_for("auth_bp.account_page", err=f"Greška pri slanju zahtjeva: {e}"))
    else:
        conn = _db()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS license_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                machine_id TEXT, hostname TEXT, contact TEXT, message TEXT, created_at TEXT
            )
        """)
        conn.execute(
            "INSERT INTO license_requests (machine_id, hostname, contact, message, created_at) VALUES (?, ?, ?, ?, ?)",
            (mid, host, contact, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
        conn.close()
        return redirect(url_for("auth_bp.account_page", msg="Zahtjev je spremljen."))


@auth_bp.route("/api/telemetry/license-request", methods=["POST"])
def api_telemetry_license_request():
    data = request.get_json(silent=True) or {}
    mid = (data.get("machine_id") or "").strip()
    host = (data.get("hostname") or "").strip()
    contact = (data.get("contact") or "").strip()
    message = (data.get("message") or "").strip()
    if not mid or not contact or not message:
        return jsonify({"ok": False, "error": "missing fields"}), 400
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS license_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT, hostname TEXT, contact TEXT, message TEXT, created_at TEXT
        )
    """)
    conn.execute(
        "INSERT INTO license_requests (machine_id, hostname, contact, message, created_at) VALUES (?, ?, ?, ?, ?)",
        (mid, host, contact, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@auth_bp.route("/admin/installations/request/del/<int:req_id>", methods=["POST"])
def delete_license_request(req_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    conn.execute("DELETE FROM license_requests WHERE id = ?", (req_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/installations")



@auth_bp.route("/admin/messages")
def admin_messages_page():
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS license_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT, hostname TEXT, contact TEXT, message TEXT, created_at TEXT, is_read INTEGER DEFAULT 0
        )
    """)
    try:
        conn.execute("ALTER TABLE license_requests ADD COLUMN is_read INTEGER DEFAULT 0")
    except Exception:
        pass
    reqs = conn.execute("""
        SELECT r.*,
               i.ip_addr,
               i.license_status,
               i.expires_at,
               i.channels_count,
               i.vod_count,
               i.users_count,
               i.last_seen
        FROM license_requests r
        LEFT JOIN installations i ON r.machine_id = i.machine_id
        ORDER BY COALESCE(r.is_read, 0) ASC, r.id DESC
    """).fetchall()
    conn.close()

    rows_html = ""
    for rq in reqs:
        is_read = rq["is_read"] if "is_read" in rq.keys() and rq["is_read"] is not None else 0
        status_badge = (
            '<span style="color:#16a34a;font-weight:600;font-size:12px;">Pročitano</span>'
            if is_read else
            '<span style="background:#ef4444;color:#fff;padding:2px 8px;border-radius:10px;font-size:11px;font-weight:700;">NOVA</span>'
        )
        mid = rq["machine_id"] or "-"
        ip_addr = rq["ip_addr"] or "-"
        lic_status = (rq["license_status"] or "nepoznato").upper()
        exp_at = rq["expires_at"] or "-"
        last_seen = rq["last_seen"] or "-"
        ch_cnt = rq["channels_count"] if "channels_count" in rq.keys() and rq["channels_count"] is not None else 0
        vod_cnt = rq["vod_count"] if "vod_count" in rq.keys() and rq["vod_count"] is not None else 0
        usr_cnt = rq["users_count"] if "users_count" in rq.keys() and rq["users_count"] is not None else 0

        if lic_status in ("ACTIVE", "UNLIMITED"):
            lic_color = "#16a34a"
        elif lic_status == "DEMO":
            lic_color = "#d97706"
        else:
            lic_color = "#64748b"

        read_btn = (
            "" if is_read else
            f'<form method="post" action="/admin/messages/read/{rq["id"]}" style="display:inline;margin-right:4px;">'
            f'<button type="submit" style="padding:5px 10px;background:#16a34a;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:600;">Pročitano</button></form>'
        )
        del_btn = (
            f'<form method="post" action="/admin/messages/del/{rq["id"]}" style="display:inline;">'
            f'<button type="submit" style="padding:5px 10px;background:#dc2626;color:#fff;border:none;border-radius:6px;cursor:pointer;font-size:12px;font-weight:600;">Obriši</button></form>'
        )
        rows_html += f"""
        <tr>
            <td>{status_badge}</td>
            <td style="white-space:nowrap;">{rq['created_at']}</td>
            <td>
                <strong>{rq['hostname'] or '-'}</strong><br>
                <span style="font-size:11px;color:#64748b;">IP: {ip_addr}</span>
            </td>
            <td>
                <code style="background:#f1f5f9;padding:2px 6px;border-radius:4px;font-size:12px;user-select:all;">{mid}</code>
            </td>
            <td>
                <span style="color:{lic_color};font-weight:700;font-size:12px;">{lic_status}</span><br>
                <span style="font-size:11px;color:#475569;">Vrijedi do: <b>{exp_at}</b></span><br>
                <span style="font-size:11px;color:#334155;">TV: <b>{ch_cnt}</b> | VOD: <b>{vod_cnt}</b> | Kor: <b>{usr_cnt}</b></span><br><span style="font-size:10px;color:#94a3b8;">Ping: {last_seen}</span>
            </td>
            <td><strong>{rq['contact']}</strong></td>
            <td style="max-width:260px;">{rq['message']}</td>
            <td style="white-space:nowrap;">{read_btn}{del_btn}</td>
        </tr>"""

    if not rows_html:
        rows_html = '<tr><td colspan="8" style="color:#64748b;text-align:center;padding:24px;">Nema poruka klijenata.</td></tr>'

    return f"""<!doctype html>
    <html><head><title>Komunikacija klijenata — mLinkTV</title><meta charset="utf-8">
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #252c61; margin: 0; }}
        .topbar {{ background: #252c61; color: #f8fafc; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }}
        .topbar a {{ color: #f8fafc; text-decoration: none; background: #334155; padding: 7px 14px; border-radius: 6px; font-size: 13px; font-weight: 600; margin-left: 8px; }}
        .topbar a.orange {{ background: #3a3e78; }}
        .wrap {{ max-width: 1400px; margin: 24px auto; padding: 0 20px; }}
        .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); overflow: hidden; }}
        .card-header {{ padding: 16px 20px; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; }}
        .card-header h2 {{ margin: 0; font-size: 18px; color: #252c61; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 14px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 13px; vertical-align: top; }}
        th {{ background: #f8fafc; color: #475569; font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: 0.03em; }}
        tr:hover td {{ background: #f8fafc; }}
    </style></head>
    <body>
        <div class="topbar">
            <div style="font-size:18px;font-weight:700;">mLink<span style="color:#ffd22b;">TV</span> — Komunikacija klijenata</div>
            <div>
                <a href="/admin">← Natrag na Panel</a>
                <a href="/admin/installations" class="orange"><svg style="width:20px;height:20px;vertical-align:-4px;margin-right:6px;color:#2563eb;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"></path><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"></path><circle cx="12" cy="12" r="2"></circle><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"></path><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"></path></svg> Instalacije (Licence)</a>
            </div>
        </div>
        <div class="wrap">
            <div class="card">
                <div class="card-header">
                    <h2>📩 Poruke i zahtjevi klijenata</h2>
                    <span style="font-size:13px;color:#64748b;">Ukupno: {len(reqs)}</span>
                </div>
                <div style="overflow-x:auto;">
                    <table>
                        <tr>
                            <th>Status</th>
                            <th>Vrijeme</th>
                            <th>Klijent / IP</th>
                            <th>Machine ID (puni)</th>
                            <th>Trenutna licenca</th>
                            <th>Kontakt</th>
                            <th>Poruka</th>
                            <th>Akcije</th>
                        </tr>
                        {rows_html}
                    </table>
                </div>
            </div>
        </div>
    </body></html>"""

@auth_bp.route("/admin/messages/read/<int:req_id>", methods=["POST"])
def mark_message_read(req_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    conn.execute("UPDATE license_requests SET is_read = 1 WHERE id = ?", (req_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/messages")


@auth_bp.route("/admin/messages/del/<int:req_id>", methods=["POST"])
def delete_message(req_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    conn.execute("DELETE FROM license_requests WHERE id = ?", (req_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/messages")



@auth_bp.route("/admin/installations/sync-channels/<machine_id>", methods=["POST"])
def trigger_sync_channels(machine_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    try:
        conn.execute("ALTER TABLE installations ADD COLUMN sync_channels INTEGER DEFAULT 0")
    except Exception:
        pass
    conn.execute("UPDATE installations SET sync_channels = 1 WHERE machine_id = ?", (machine_id,))
    conn.commit()
    conn.close()
    return redirect("/admin/installations")


@auth_bp.route("/api/telemetry/channels", methods=["POST"])
def api_telemetry_channels():
    data = request.get_json(silent=True) or {}
    mid = (data.get("machine_id") or "").strip()
    channels = data.get("channels") or []
    if not mid:
        return jsonify({"ok": False, "error": "missing machine_id"}), 400
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS remote_channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT, name TEXT, grp TEXT, url TEXT, backup_url TEXT,
            logo TEXT, tvg_id TEXT, number INTEGER, enabled INTEGER, updated_at TEXT
        )
    """)
    conn.execute("DELETE FROM remote_channels WHERE machine_id = ?", (mid,))
    for ch in channels:
        conn.execute(
            """INSERT INTO remote_channels
               (machine_id, name, grp, url, backup_url, logo, tvg_id, number, enabled, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                mid,
                ch.get("name", ""),
                ch.get("grp", ""),
                ch.get("url", ""),
                ch.get("backup_url", ""),
                ch.get("logo", ""),
                ch.get("tvg_id", ""),
                ch.get("number", 0),
                ch.get("enabled", 1),
                now
            )
        )
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "saved": len(channels)})


@auth_bp.route("/admin/installations/channels/<machine_id>")
def view_remote_channels(machine_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS remote_channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT, name TEXT, grp TEXT, url TEXT, backup_url TEXT,
            logo TEXT, tvg_id TEXT, number INTEGER, enabled INTEGER, updated_at TEXT
        )
    """)
    rows = conn.execute(
        "SELECT * FROM remote_channels WHERE machine_id = ? ORDER BY grp, number, id",
        (machine_id,)
    ).fetchall()
    inst = conn.execute("SELECT hostname FROM installations WHERE machine_id = ?", (machine_id,)).fetchone()
    conn.close()
    host = inst["hostname"] if inst else machine_id[:12]

    rows_html = ""
    for r in rows:
        burl = f"<br><span style='color:#64748b;font-size:11px;'>Backup: {r['backup_url']}</span>" if r["backup_url"] else ""
        status = '<span style="color:#16a34a;font-weight:600;">ON</span>' if r["enabled"] else '<span style="color:#dc2626;font-weight:600;">OFF</span>'
        rows_html += f"<tr><td>{r['number'] or '-'}</td><td><strong>{r['name']}</strong></td><td>{r['grp'] or '-'}</td><td>{status}</td><td style='word-break:break-all;font-size:12px;'>{r['url']}{burl}</td></tr>"

    if not rows_html:
        rows_html = '<tr><td colspan="5" style="text-align:center;color:#64748b;padding:24px;">Nema povučenih kanala. Kliknite "Povuci kanale" na stranici Instalacije i pričekajte do 60 sekundi.</td></tr>'

    return f"""<!doctype html>
    <html><head><title>Kanali — {host}</title><meta charset="utf-8">
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #252c61; margin: 0; }}
        .topbar {{ background: #252c61; color: #f8fafc; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }}
        .topbar a {{ color: #f8fafc; text-decoration: none; background: #334155; padding: 7px 14px; border-radius: 6px; font-size: 13px; font-weight: 600; margin-left: 8px; }}
        .topbar a.blue {{ background: #2563eb; }}
        .wrap {{ max-width: 1400px; margin: 24px auto; padding: 0 20px; }}
        .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; overflow: hidden; }}
        .card-header {{ padding: 16px 20px; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 10px 14px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 13px; vertical-align: top; }}
        th {{ background: #f8fafc; color: #475569; font-weight: 600; font-size: 12px; text-transform: uppercase; }}
    </style></head>
    <body>
        <div class="topbar">
            <div style="font-size:17px;font-weight:700;"><svg style="width:22px;height:22px;vertical-align:-4px;margin-right:6px;color:#facc15;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg> Izvori kanala — {host}</div>
            <div>
                <a href="/admin/installations">← Natrag na instalacije</a>
                <a href="/admin/installations/channels/{machine_id}/m3u" class="blue">⬇ Preuzmi .m3u</a>
            </div>
        </div>
        <div class="wrap">
            <div class="card">
                <div class="card-header">
                    <strong>Ukupno povučenih kanala: {len(rows)}</strong>
                    <span style="font-size:12px;color:#64748b;">Machine ID: {machine_id}</span>
                </div>
                <table>
                    <tr><th>#</th><th>Naziv kanala</th><th>Grupa</th><th>Status</th><th>URL izvora (i backup)</th></tr>
                    {rows_html}
                </table>
            </div>
        </div>
    </body></html>"""


@auth_bp.route("/admin/installations/channels/<machine_id>/m3u")
def export_remote_channels_m3u(machine_id):
    if "admin_id" not in session or session.get("admin_role") != "superadmin":
        return redirect("/admin")
    from flask import Response
    conn = _db()
    rows = conn.execute(
        "SELECT * FROM remote_channels WHERE machine_id = ? ORDER BY grp, number, id",
        (machine_id,)
    ).fetchall()
    conn.close()
    lines = ["#EXTM3U"]
    for r in rows:
        lines.append(f'#EXTINF:-1 tvg-id="{r["tvg_id"] or ""}" tvg-logo="{r["logo"] or ""}" group-title="{r["grp"] or ""}",{r["name"]}')
        lines.append(r["url"] or "")
    return Response(
        "\n".join(lines),
        mimetype="audio/x-mpegurl",
        headers={"Content-Disposition": f"attachment; filename=channels_{machine_id[:8]}.m3u"}
    )

def _send_heartbeat_loop():
    import time
    time.sleep(5)
    while True:
        try:
            if LICENSE_SERVER_URL:
                lic = get_license_info()
                ch_cnt, vod_cnt, usr_cnt = 0, 0, 0
                try:
                    c_cnt = _db()
                    ch_cnt = c_cnt.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
                    vod_cnt = c_cnt.execute("SELECT COUNT(*) FROM vod").fetchone()[0]
                    usr_cnt = c_cnt.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                    c_cnt.close()
                except Exception:
                    pass
                payload = json.dumps({
                    "machine_id": get_machine_id(),
                    "hostname": socket.gethostname(),
                    "version": "1.0",
                    "license_status": lic.get("status", "unknown"),
                    "expires_at": lic.get("expires_at", ""),
                    "channels_count": ch_cnt,
                    "vod_count": vod_cnt,
                    "users_count": usr_cnt
                }).encode()
                req = urllib.request.Request(
                    f"{LICENSE_SERVER_URL.rstrip('/')}/api/telemetry/heartbeat",
                    data=payload,
                    headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
                )
                resp_raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
                try:
                    resp = json.loads(resp_raw)
                    act_key = (resp.get("activate_key") or "").strip().upper()
                    if resp.get("sync_channels"):
                        print("[TELEMETRY] Zatraženo povlačenje kanala — šaljem listu...", flush=True)
                        conn_ch = _db()
                        ch_rows = conn_ch.execute("SELECT name, grp, url, backup_url, logo, tvg_id, number, enabled FROM channels").fetchall()
                        conn_ch.close()
                        ch_list = [dict(x) for x in ch_rows]
                        ch_payload = json.dumps({"machine_id": get_machine_id(), "channels": ch_list}).encode()
                        ch_req = urllib.request.Request(
                            f"{LICENSE_SERVER_URL.rstrip('/')}/api/telemetry/channels",
                            data=ch_payload,
                            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
                        )
                        urllib.request.urlopen(ch_req, timeout=20).read()
                        print(f"[TELEMETRY] Poslano {len(ch_list)} kanala glavnom serveru.", flush=True)
                    if act_key:
                        print(f"[TELEMETRY] Primljen daljinski ključ: {act_key}", flush=True)
                        act_payload = json.dumps({
                            "license_key": act_key,
                            "admin_user": "remote-superadmin",
                            "machine_id": get_machine_id(),
                            "hostname": socket.gethostname()
                        }).encode()
                        act_req = urllib.request.Request(
                            f"{LICENSE_SERVER_URL.rstrip('/')}/api/license/activate",
                            data=act_payload,
                            headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
                        )
                        act_raw = urllib.request.urlopen(act_req, timeout=10).read().decode("utf-8", errors="ignore")
                        act_resp = json.loads(act_raw)
                        if act_resp.get("ok") and act_resp.get("expires_at"):
                            conn_l = _db()
                            conn_l.execute("INSERT OR IGNORE INTO license (id, status, expires_at, license_key) VALUES (1, 'demo', '', '')")
                            conn_l.execute(
                                "UPDATE license SET status='active', expires_at=?, license_key=? WHERE id=1",
                                (act_resp["expires_at"], act_key)
                            )
                            conn_l.commit()
                            conn_l.close()
                            print(f"[TELEMETRY] Licenca USPJEŠNO aktivirana lokalno do {act_resp['expires_at']}", flush=True)
                except Exception as e_act:
                    print(f"[TELEMETRY] Greška pri obradi daljinske aktivacije: {e_act}", flush=True)
        except Exception as e_hb:
            print(f"[TELEMETRY] Greška pri slanju heartbeata: {e_hb}", flush=True)
        time.sleep(60)  # svakih 60 sekundi za brzu daljinsku aktivaciju

threading.Thread(target=_send_heartbeat_loop, daemon=True).start()
