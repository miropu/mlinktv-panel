import sqlite3
import hashlib
import time
from flask import Blueprint, jsonify, request, redirect

mag_bp = Blueprint("mag_bp", __name__)
DB_PATH = "/opt/iptvpanel/panel.db"


def _get_mac():
    mac = request.cookies.get("mac") or request.args.get("mac") or ""
    return mac.strip().upper().replace("%3A", ":")


def _get_user_by_mac(mac):
    if not mac:
        return None
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM users WHERE UPPER(mac) = ? LIMIT 1",
        (mac.upper(),)
    ).fetchone()
    conn.close()
    return row


@mag_bp.route("/c/")
@mag_bp.route("/c")
def mag_portal_redirect():
    return redirect("/server/load.php?type=stb&action=handshake")


@mag_bp.route("/portal.php", methods=["GET", "POST"])
@mag_bp.route("/server/load.php", methods=["GET", "POST"])
def mag_api():
    req_type = request.values.get("type", "")
    action = request.values.get("action", "")
    mac = _get_mac()

    if req_type == "stb" and action == "handshake":
        token = hashlib.md5(f"{mac}{time.time()}".encode()).hexdigest().upper()
        return jsonify({
            "js": {
                "token": token,
                "random": "123456"
            }
        })

    if req_type == "stb" and action == "get_profile":
        user = _get_user_by_mac(mac)
        if not user:
            return jsonify({"js": {"id": 0, "status": 1, "msg": "MAC nije autoriziran"}})
        return jsonify({
            "js": {
                "id": user["id"],
                "name": user["username"] if "username" in user.keys() else mac,
                "mac": mac,
                "status": 0,
                "blocked": "0",
                "default_timezone": "Europe/Zagreb",
                "default_locale": "hr_HR.utf8"
            }
        })

    if req_type == "itv" and action == "get_genres":
        conn = sqlite3.connect(DB_PATH)
        rows = conn.execute(
            "SELECT DISTINCT grp FROM channels WHERE COALESCE(enabled,1)=1 AND grp IS NOT NULL AND grp != '' ORDER BY grp"
        ).fetchall()
        conn.close()
        genres = [{"id": "*", "title": "All", "alias": "all"}]
        for idx, r in enumerate(rows, start=1):
            genres.append({"id": str(idx), "title": r[0], "alias": r[0].lower().replace(" ", "_")})
        return jsonify({"js": genres})

    if req_type == "itv" and action in ("get_ordered_list", "get_all_channels"):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, name, grp, url, backup_url, use_backup, logo, number "
            "FROM channels WHERE COALESCE(enabled,1)=1 ORDER BY number, id"
        ).fetchall()
        conn.close()

        data = []
        for idx, r in enumerate(rows, start=1):
            ch_url = (r["backup_url"] if (r["use_backup"] and r["backup_url"]) else r["url"]) or ""
            data.append({
                "id": str(r["id"]),
                "name": r["name"] or f"Channel {idx}",
                "number": str(r["number"] or idx),
                "tv_genre_id": "1",
                "cmd": f"ffrt {ch_url}",
                "logo": r["logo"] or "",
                "status": 1
            })
        return jsonify({
            "js": {
                "total_items": len(data),
                "max_page_items": len(data) if data else 14,
                "selected_item": 0,
                "data": data
            }
        })

    if req_type == "itv" and action == "create_link":
        cmd = request.values.get("cmd", "")
        url = cmd.replace("ffrt ", "").strip()
        return jsonify({"js": {"id": 1, "cmd": f"ffrt {url}"}})

    if req_type == "watchdog" and action == "get_events":
        return jsonify({"js": {"data": {"msgs": 0, "additional_services_on": "1"}}})

    return jsonify({"js": []})
