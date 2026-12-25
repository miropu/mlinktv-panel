import hashlib
import time
from datetime import datetime
from urllib.parse import unquote
from flask import Blueprint, request, jsonify, render_template

stalker_bp = Blueprint("stalker", __name__)
TOKEN_MAC_MAP = {}
IP_MAC_MAP = {}
MAC_LAST_SEEN = {}  # {mac: (ip, timestamp)}

def get_db_fn():
    import app
    return app.get_db()

def get_mac():
    import json
    cookie = request.cookies.get("mac", "")
    if cookie:
        return unquote(cookie).split(",")[0].strip().upper()
    for key in ("mac", "vmac"):
        val = request.values.get(key, "").strip().upper()
        if val:
            return val
    metrics = request.values.get("metrics", "")
    if metrics:
        try:
            m = json.loads(metrics)
            if m.get("mac"):
                return str(m["mac"]).strip().upper()
        except Exception:
            pass
    auth = request.headers.get("Authorization", "")
    token = request.values.get("token", "")
    if auth.startswith("Bearer "):
        token = auth[7:].strip()
    if token and token in TOKEN_MAC_MAP:
        return TOKEN_MAC_MAP[token]
    if request.remote_addr in IP_MAC_MAP:
        return IP_MAC_MAP[request.remote_addr]
    return ""

def get_user_by_mac(mac):
    if not mac:
        return None
    now_ts = time.time()
    ip = request.remote_addr
    conn = get_db_fn()
    u = conn.execute("SELECT * FROM users WHERE UPPER(mac)=?", (mac,)).fetchone()
    if not u or u["active"] == 0:
        conn.close()
        return None
    if u["expires"] and u["expires"] != "unlimited" and datetime.now().strftime("%Y-%m-%d") > u["expires"]:
        conn.close()
        return None

    # Provjera duple MAC adrese s dvije različite IP adrese unutar 30 sekundi
    prev = MAC_LAST_SEEN.get(mac)
    if prev and prev[0] != ip and (now_ts - prev[1]) < 30:
        print(f"AUTO_BAN_MAC: mac={mac} user={u['username']} ip1={prev[0]} ip2={ip}", flush=True)
        conn.execute("UPDATE users SET active=0, last_ip=?, last_seen=? WHERE id=?", (ip, datetime.now().strftime("%Y-%m-%d %H:%M"), u["id"]))
        conn.commit()
        conn.close()
        MAC_LAST_SEEN.pop(mac, None)
        for t in [k for k, v in list(TOKEN_MAC_MAP.items()) if v == mac]:
            TOKEN_MAC_MAP.pop(t, None)
        for k_ip in [k for k, v in list(IP_MAC_MAP.items()) if v == mac]:
            IP_MAC_MAP.pop(k_ip, None)
        return None

    MAC_LAST_SEEN[mac] = (ip, now_ts)
    conn.execute(
        "UPDATE users SET last_ip=?, last_seen=? WHERE id=?",
        (ip, datetime.now().strftime("%Y-%m-%d %H:%M"), u["id"]),
    )
    conn.commit()
    conn.close()
    return u

@stalker_bp.route("/stalker_portal/c/")
@stalker_bp.route("/stalker_portal/c")
@stalker_bp.route("/c/")
@stalker_bp.route("/c")
def stalker_root():
    return render_template("stalker_theme.html", base=request.host_url.rstrip("/"))

@stalker_bp.route("/portal.php", methods=["GET", "POST"])
@stalker_bp.route("/c/portal.php", methods=["GET", "POST"])
@stalker_bp.route("/server/load.php", methods=["GET", "POST"])
@stalker_bp.route("/c/server/load.php", methods=["GET", "POST"])
@stalker_bp.route("/stalker_portal/server/load.php", methods=["GET", "POST"])
@stalker_bp.route("/stalker_portal/c/server/load.php", methods=["GET", "POST"])
def stalker_api():
    typ = request.values.get("type", "")
    action = request.values.get("action", "")
    mac = get_mac()
    print(f"DEBUG_STALKER: ip={request.remote_addr} type={typ} action={action} mac={mac} cookie_mac={request.cookies.get('mac')}", flush=True)

    # 1. Handshake (ne traži još aktivnog korisnika)
    if typ == "stb" and action == "handshake":
        token = hashlib.md5(f"{mac}{time.time()}".encode()).hexdigest().upper()
        if mac:
            TOKEN_MAC_MAP[token] = mac
            IP_MAC_MAP[request.remote_addr] = mac
        resp = jsonify({"js": {"token": token, "not_valid": 0}})
        if mac:
            resp.set_cookie("mac", mac, max_age=86400 * 30, path="/")
        return resp

    # Provjera korisnika po MAC adresi
    u = get_user_by_mac(mac)
    if not u:
        return jsonify({"js": {"status": 0, "msg": "MAC nije autoriziran ili je istekao."}})

    base = request.host_url.rstrip("/")

    # 2. Profil i osnovne postavke
    if typ == "stb" and action == "get_profile":
        return jsonify({"js": {
            "id": u["id"], "name": u["username"], "mac": mac,
            "status": 0, "blocked": 0, "expire_billing_date": u["expires"]
        }})

    if typ == "radio":
        import sqlite3
        conn = sqlite3.connect("/opt/iptvpanel/panel.db")
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT id, name, number, url FROM radio ORDER BY number ASC, id ASC").fetchall()
        conn.close()
        radios = [
            {"id": str(r["id"]), "name": r["name"], "number": str(r["number"]), "cmd": r["url"], "status": 1, "volume_correction": 0}
            for r in rows
        ]
        if action in ("get_ordered_list", "get_all_channels"):
            return jsonify({"js": {"data": radios, "max_page_items": len(radios), "total_items": len(radios)}})
        if action == "create_link":
            cmd = request.values.get("cmd", "")
            return jsonify({"js": {"cmd": cmd}})
        return jsonify({"js": {"data": radios}})

    if typ == "stb" and action == "get_locales":
        return jsonify({"js": {"default_locale": "en_GB.utf8", "allowed_locales": ["en_GB.utf8", "hr_HR.utf8"]}})

    if typ == "stb" and action == "get_modules":
        u = get_user_by_mac(mac) if mac else None
        u_dict = dict(u) if u else {}
        mods = ["tv", "settings"]
        if u_dict.get("allow_vod", 1):
            mods.append("vclub")
        if u_dict.get("allow_radio", 1):
            mods.append("radio")
        return jsonify({"js": {
            "all_modules": mods,
            "switchable_modules": [],
            "disabled_modules": [],
            "restricted_modules": []
        }})

    if typ == "itv" and action == "get_epg_info":
        return jsonify({"js": {"data": {}}})

    if typ == "stb" and action in ("get_localization", "get_main_info"):
        return jsonify({"js": {"status": 1}})

    # 3. Live TV kategorije (žanrovi)
    if typ == "itv" and action == "get_genres":
        conn = get_db_fn()
        rows = conn.execute("SELECT DISTINCT grp FROM channels ORDER BY grp").fetchall()
        conn.close()
        data = [{"id": "*", "title": "All", "alias": "all"}]
        for i, r in enumerate(rows, 1):
            g = r["grp"] or "Opće"
            data.append({"id": g, "title": g, "alias": g.lower()})
        return jsonify({"js": data})

    # 4. Live TV kanali
    if typ == "itv" and action in ("get_all_channels", "get_ordered_list"):
        genre = request.values.get("genre", "*")
        conn = get_db_fn()
        if genre and genre != "*":
            chs = conn.execute("SELECT * FROM channels WHERE grp=? AND (enabled=1 OR enabled IS NULL) ORDER BY CAST(number AS INTEGER) ASC, name", (genre,)).fetchall()
        else:
            chs = conn.execute("SELECT * FROM channels WHERE enabled=1 OR enabled IS NULL ORDER BY CAST(number AS INTEGER) ASC, grp, name").fetchall()
        conn.close()
        data = []
        for idx, ch in enumerate(chs, 1):
            stream = f"{base}/live/{ch['id']}?user={u['username']}&pass={u['password']}"
            data.append({
                "id": str(ch["id"]),
                "name": ch["name"],
                "number": str(ch["number"] if ch["number"] else idx),
                "tv_genre_id": ch["grp"] or "Opće",
                "cmd": f"ffrt {stream}",
                "logo": ch["logo"] or "",
                "xmltv_id": ch["tvg_id"] or ""
            })
        return jsonify({"js": {"total_items": len(data), "max_page_items": len(data) or 14, "data": data}})

    # 5. Kreiranje linka za reprodukciju (Live i VOD)
    if action == "create_link":
        cmd = request.values.get("cmd", "")
        if cmd.startswith("ffrt "):
            cmd = cmd[5:].strip()
        return jsonify({"js": {"id": "", "cmd": f"ffrt {cmd}", "streamer_id": 0}})

    # 6. Videoteka (VOD) kategorije
    if typ == "vod" and action == "get_categories":
        conn = get_db_fn()
        rows = conn.execute("SELECT DISTINCT grp FROM vod ORDER BY grp").fetchall()
        conn.close()
        data = [{"id": "*", "title": "All", "alias": "all"}]
        for r in rows:
            g = r["grp"] or "Filmovi"
            data.append({"id": g, "title": g, "alias": g.lower()})
        return jsonify({"js": data})

    # 7. Videoteka (VOD) popis filmova
    if typ == "vod" and action == "get_ordered_list":
        cat = request.values.get("category", "*")
        conn = get_db_fn()
        if cat and cat != "*":
            vods = conn.execute("SELECT * FROM vod WHERE grp=? ORDER BY title", (cat,)).fetchall()
        else:
            vods = conn.execute("SELECT * FROM vod ORDER BY grp, title").fetchall()
        conn.close()
        data = []
        for v in vods:
            stream = f"{base}/vod/{v['id']}?user={u['username']}&pass={u['password']}"
            data.append({
                "id": str(v["id"]),
                "name": v["title"],
                "description": v["overview"] if "overview" in v.keys() else "",
                "screenshot_uri": v["poster"] or "",
                "cmd": f"ffrt {stream}"
            })
        return jsonify({"js": {"total_items": len(data), "max_page_items": len(data) or 14, "data": data}})

    return jsonify({"js": []})
