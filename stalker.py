import hashlib
import time
from datetime import datetime
from urllib.parse import unquote
from flask import Response, Blueprint, request, jsonify, render_template

stalker_bp = Blueprint("stalker", __name__)
TOKEN_MAC_MAP = {}
IP_MAC_MAP = {}
MAC_LAST_SEEN = {}  # {mac: (ip, timestamp)}

def get_db_fn():
    import app
    return app.get_db()

def get_mac():
    import json
    for key in ("mac", "vmac"):
        val = request.values.get(key, "").strip().upper()
        if val:
            return val
    cookie = request.cookies.get("mac", "")
    if cookie:
        return unquote(cookie).split(",")[0].strip().upper()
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
        return None, "MAC nije poslan."
    now_ts = time.time()
    ip = request.remote_addr
    conn = get_db_fn()
    u = conn.execute("SELECT * FROM users WHERE UPPER(mac)=?", (mac,)).fetchone()
    if not u:
        conn.close()
        return None, "MAC nije autoriziran."
    if u["active"] == 0:
        conn.close()
        return None, "MAC je blokiran ili neaktivan."
    if u["expires"] and u["expires"] != "unlimited" and datetime.now().strftime("%Y-%m-%d") > u["expires"]:
        conn.close()
        return None, "MAC je istekao."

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
        return None, "MAC je automatski blokiran (dupla IP adresa)."

    MAC_LAST_SEEN[mac] = (ip, now_ts)
    conn.execute(
        "UPDATE users SET last_ip=?, last_seen=? WHERE id=?",
        (ip, datetime.now().strftime("%Y-%m-%d %H:%M"), u["id"]),
    )
    conn.commit()
    conn.close()
    return u, None

@stalker_bp.route("/stalker_portal/c/")
@stalker_bp.route("/stalker_portal/c")
@stalker_bp.route("/c/")
@stalker_bp.route("/c")
def stalker_root():
    ua = (request.headers.get("User-Agent") or "").lower()
    if not any(k in ua for k in ("mag", "qtwebkit", "stb", "infomir", "ministra", "smarttv")):
        return render_template("ministra_outdated.html")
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
    u, mac_err = get_user_by_mac(mac)
    if not u:
        return jsonify({"js": {"status": 0, "msg": mac_err}})

    base = request.host_url.rstrip("/")

    # 2. Profil i osnovne postavke
    if typ == "stb" and action == "get_profile":
        return jsonify({"js": {
            "id": u["id"],
            "name": u["username"],
            "sname": "",
            "pass": "",
            "parent_password": "0000",
            "bright": 200,
            "contrast": 127,
            "saturation": 127,
            "aspect": 16,
            "video_out": "hdmi",
            "volume": 100,
            "playback_buffer_bytes": 0,
            "playback_buffer_size": 0,
            "audio_out": 1,
            "mac": mac,
            "ip": request.remote_addr or "",
            "ls": str(u["id"]),
            "version": "ImageDescription: 0.2.18-r23-pub-250",
            "lang": "en",
            "locale": "en_GB.utf8",
            "city_id": 0,
            "status": 0,
            "blocked": 0,
            "hd": 1,
            "main_notify": 1,
            "fav_itv_on": 0,
            "now_playing_start": "",
            "now_playing_type": 0,
            "now_playing_content": "",
            "additional_services_on": 1,
            "time_last_play_tv": 0,
            "time_last_play_video": 0,
            "operator_id": 0,
            "storage_name": "",
            "hd_content": 1,
            "image_version": "218",
            "last_change_status": "",
            "last_start": "",
            "last_active": "",
            "keep_alive": "",
            "playback_limit": 0,
            "screensaver_delay": 10,
            "phone": u["username"],
            "fname": u["username"],
            "login": u["username"],
            "password": "",
            "expire_billing_date": u["expires"],
            "reseller_id": 0,
            "account_balance": 0,
            "client_type": "STB",
            "hw_version": "1.14-BD-00",
            "default_locale": "en_GB.utf8",
            "allowed_stb_types": ["MAG200", "MAG245", "MAG245D", "MAG250", "MAG254", "MAG255", "MAG256", "MAG257", "MAG260", "MAG270", "MAG275", "MAG322", "MAG324", "MAG351", "MAG352"],
            "allowed_stb_types_for_local_recording": ["MAG250", "MAG254"],
            "stb_type": "MAG250",
            "show_after_loading": "main_menu",
            "play_in_preview_by_ok": 1,
            "timeslot_ratio": 1,
            "timeslot": 120,
            "kinopoisk_rating": 1,
            "enable_tariff_plans": 0,
            "strict_stb_type_check": 0,
            "cas_type": 0,
            "cas_params": "",
            "cas_web_params": "",
            "cas_additional_params": "",
            "cas_hw_descrambling": 0,
            "cas_ini_file": "",
            "logs_upload_url": "",
            "enable_buffering_indication": 1,
            "default_timezone": "Europe/Zagreb",
            "default_led_level": 10,
            "standby_led_level": 1,
            "show_tv_channel_logo": 1,
            "show_tv_only_hd_filter_option": 0,
            "tv_archive_continued": 1,
            "theme": "emerald",
            "template": "emerald",
            "update_url": "",
            "test_download_url": "",
            "tariff_plan_id": 1,
            "tariff_expired_date": u["expires"],
            "tariff_id_instead_expired": 0,
            "account_page_by_password": 0,
            "deny_720p_gmode_on_mag200": 1,
            "enable_arrow_keys_setpos": 0,
            "show_purchased_timeshift": 0,
            "timezone_diff": 0,
            "enable_connection_problem_indication": 1,
            "invert_channel_switch_direction": 0,
            "play_in_preview_only_by_ok": 0,
            "enable_stream_error_logging": 0,
            "always_enabled_subtitles": 0,
            "enable_service_button": 1,
            "enable_setting_access_by_pass": 0,
            "show_tv_channel_number": 1,
            "show_version_in_main_menu": 0,
            "enable_stream_losses_logging": 0,
            "external_payment_page_url": "",
            "max_local_recordings": 10,
            "tv_channel_default_aspect": "fit",
            "default_units": "metric",
            "tv_quality": "high",
            "tv_quality_filter": "",
            "is_moderator": False,
            "timeshift_enabled": 0,
            "pvr_enabled": 0,
            "watchdog_timeout": 120,
            "storages": {}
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

    if typ == "stb" and action == "get_localization":
        return jsonify({"js": {
            "tv": "TV",
            "vclub": "Video club",
            "radio": "Radio",
            "settings": "Settings",
            "epg": "EPG",
            "loading": "Loading...",
            "channels": "Channels",
            "genres": "Genres",
            "all": "All",
            "ok": "OK",
            "cancel": "Cancel",
            "back": "Back",
            "exit": "Exit",
            "save": "Save"
        }})

    if typ == "stb" and action == "get_modules":
        u_dict = dict(u) if u else {}
        mods = ["tv", "vclub", "radio", "settings"]
        return jsonify({"js": {
            "all_modules": mods,
            "switchable_modules": [],
            "disabled_modules": [],
            "restricted_modules": []
        }})

    if typ == "itv" and action == "get_epg_info":
        import os, urllib.request, xml.etree.ElementTree as ET
        from datetime import datetime, timezone, timedelta

        cache_file = "/tmp/plex_epg_filtered.xml"
        data = {}
        if not os.path.exists(cache_file):
            try:
                urllib.request.urlopen("http://127.0.0.1:8000/plex/epg.xml", timeout=30).read()
            except Exception as e:
                print("[STALKER EPG] Ne mogu generirati cache:", e, flush=True)
                return jsonify({"js": {"data": data}})

        conn = get_db_fn()
        rows = conn.execute("SELECT id, tvg_id FROM channels WHERE tvg_id IS NOT NULL AND TRIM(tvg_id) != ''").fetchall()
        conn.close()
        tvg_to_ids = {}
        for r in rows:
            tid = r["tvg_id"].strip()
            tvg_to_ids.setdefault(tid, []).append(str(r["id"]))

        now_ts = int(time.time())
        try:
            period_h = int(request.values.get("period", 5))
        except Exception:
            period_h = 5
        end_ts = now_ts + period_h * 3600

        def parse_xmltv_time(s):
            if not s:
                return 0
            try:
                parts = s.strip().split()
                dt = datetime.strptime(parts[0], "%Y%m%d%H%M%S")
                if len(parts) > 1 and len(parts[1]) == 5 and parts[1][0] in "+-":
                    sign = 1 if parts[1][0] == "+" else -1
                    tz = timezone(timedelta(hours=sign * int(parts[1][1:3]), minutes=sign * int(parts[1][3:5])))
                    dt = dt.replace(tzinfo=tz)
                return int(dt.timestamp())
            except Exception:
                return 0

        try:
            root = ET.parse(cache_file).getroot()
            for prog in root.findall("programme"):
                tid = (prog.get("channel") or "").strip()
                if tid not in tvg_to_ids:
                    continue
                t_start = parse_xmltv_time(prog.get("start"))
                t_stop = parse_xmltv_time(prog.get("stop"))
                if t_stop < now_ts - 3600 or t_start > end_ts:
                    continue
                title_el = prog.find("title")
                desc_el = prog.find("desc")
                name = (title_el.text or "").strip() if title_el is not None else ""
                descr = (desc_el.text or "").strip() if desc_el is not None else ""
                item = {
                    "id": str(t_start),
                    "ch_id": "",
                    "time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t_start)),
                    "time_to": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t_stop)),
                    "duration": max(0, t_stop - t_start),
                    "name": name,
                    "descr": descr,
                    "start_timestamp": t_start,
                    "stop_timestamp": t_stop,
                }
                for cid in tvg_to_ids[tid]:
                    it = dict(item)
                    it["ch_id"] = cid
                    data.setdefault(cid, []).append(it)
        except Exception as e:
            print("[STALKER EPG] Greška:", e, flush=True)

        return jsonify({"js": {"data": data}})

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
        epg_logos = {}
        try:
            import os, xml.etree.ElementTree as ET
            epg_path = "/tmp/plex_epg_filtered.xml"
            if os.path.exists(epg_path):
                tree = ET.parse(epg_path)
                root = tree.getroot()
                for c_el in root.findall("channel"):
                    cid = (c_el.attrib.get("id") or "").strip()
                    ic = c_el.find("icon")
                    src = (ic.attrib.get("src") or "").strip() if ic is not None else ""
                    if cid and src:
                        epg_logos[cid] = src
        except Exception as e:
            print(f"EPG logo parse error: {e}", flush=True)

        data = []
        for idx, ch in enumerate(chs, 1):
            stream = f"{base}/live/{ch['id']}?user={u['username']}&pass={u['password']}"
            logo_val = (ch["logo"] or "").strip()
            tvg_id = (ch["tvg_id"] or "").strip()
            if not logo_val and tvg_id and tvg_id in epg_logos:
                logo_val = epg_logos[tvg_id]
            if logo_val.startswith("/"):
                logo_val = f"{base}{logo_val}"
            if logo_val:
                import urllib.parse
                logo_val = logo_val.replace(" ", "%20")
                logo_val = f"{base}/stalker_logo?url={urllib.parse.quote(logo_val, safe='')}"
            data.append({
                "id": str(ch["id"]),
                "name": ch["name"],
                "number": str(ch["number"] if ch["number"] else idx),
                "tv_genre_id": ch["grp"] or "Opće",
                "cmd": f"ffrt {stream}",
                "logo": logo_val,
                "xmltv_id": tvg_id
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


@stalker_bp.route("/stalker_logo")
def stalker_logo_proxy():
    import urllib.request
    from io import BytesIO
    from flask import send_file, request
    url = (request.args.get("url") or "").strip()
    if not url:
        return "", 404
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = resp.read()
        from PIL import Image
        im = Image.open(BytesIO(data)).convert("RGBA")
        im.thumbnail((64, 36))
        out = BytesIO()
        im.save(out, format="PNG")
        out.seek(0)
        return send_file(out, mimetype="image/png", max_age=86400)
    except Exception:
        return "", 404

@stalker_bp.route("/version.js")
@stalker_bp.route("/c/version.js")
@stalker_bp.route("/stalker_portal/c/version.js")
@stalker_bp.route("/stalker_portal/c/c/version.js")
@stalker_bp.route("/c/stalker_portal/c/version.js")
def stalker_version_js():
    return Response("var ver = '5.6.10';\n", mimetype="application/javascript")

@stalker_bp.route("/auth/token", methods=["POST", "GET"])
@stalker_bp.route("/c/auth/token", methods=["POST", "GET"])
@stalker_bp.route("/stalker_portal/auth/token", methods=["POST", "GET"])
@stalker_bp.route("/stalker_portal/c/auth/token", methods=["POST", "GET"])
def stalker_auth_token():
    import secrets
    data = request.get_json(silent=True) or {}
    form = request.form.to_dict() if request.form else {}
    args = request.args.to_dict() if request.args else {}
    username = (form.get("username") or data.get("username") or args.get("username") or "").strip()
    password = (form.get("password") or data.get("password") or args.get("password") or "").strip()
    print(f"DEBUG_AUTH_TOKEN: user={username} grant={form.get('grant_type')} client={form.get('client_type')}", flush=True)
    token = secrets.token_hex(16).lower()
    refresh = secrets.token_hex(16).lower()
    return jsonify({
        "token_type": "Bearer",
        "access_token": token,
        "refresh_token": refresh,
        "expires_in": 86400,
        "user_id": "1",
        "status": "OK",
        "results": {
            "token_type": "Bearer",
            "access_token": token,
            "refresh_token": refresh,
            "expires_in": 86400,
            "user_id": "1"
        }
    })
