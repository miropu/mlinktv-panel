import re
import sqlite3
from flask import Blueprint, jsonify, request, Response, redirect

tvh_bp = Blueprint("tvh_bp", __name__)
DB_PATH = "/opt/iptvpanel/panel.db"


def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _base_url():
    return request.host_url.rstrip("/")


@tvh_bp.route("/api/serverinfo")
def tvh_serverinfo():
    return jsonify({
        "sw_version": "4.3-2180~mLinkTV",
        "api_version": 19,
        "name": "mLinkTV TVHeadend",
        "capabilities": ["caclient", "tvadapters", "satip_server"]
    })


@tvh_bp.route("/api/channeltag/list")
def tvh_channeltag_list():
    conn = _db()
    rows = conn.execute(
        "SELECT DISTINCT grp FROM channels WHERE grp IS NOT NULL AND grp != '' ORDER BY grp"
    ).fetchall()
    conn.close()
    entries = [{"key": r["grp"], "val": r["grp"]} for r in rows]
    return jsonify({"entries": entries})


@tvh_bp.route("/api/channel/grid", methods=["GET", "POST"])
def tvh_channel_grid():
    conn = _db()
    rows = conn.execute(
        "SELECT id, name, grp, url, number, logo FROM channels ORDER BY number, id"
    ).fetchall()
    conn.close()

    base = _base_url()
    entries = []
    for r in rows:
        entries.append({
            "uuid": str(r["id"]),
            "enabled": True,
            "name": r["name"] or f"Channel {r['id']}",
            "number": r["number"] or r["id"],
            "icon": r["logo"] or "",
            "icon_public_url": r["logo"] or "",
            "tags": [r["grp"]] if r["grp"] else [],
            "url": f"{base}/stream/channel/{r['id']}"
        })

    return jsonify({"total": len(entries), "entries": entries})

@tvh_bp.route("/playlist/channels.m3u")
def tvh_playlist_m3u():
    conn = _db()
    rows = conn.execute(
        "SELECT id, name, grp, number, logo FROM channels ORDER BY number, id"
    ).fetchall()
    conn.close()

    base = _base_url()
    lines = ["#EXTM3U"]
    for r in rows:
        name = r["name"] or f"Channel {r['id']}"
        grp = r["grp"] or "TV"
        logo = r["logo"] or ""
        num = r["number"] or r["id"]
        lines.append(
            f'#EXTINF:-1 tvg-id="{r["id"]}" tvg-chno="{num}" tvg-logo="{logo}" group-title="{grp}",{name}'
        )
        lines.append(f"{base}/stream/channel/{r['id']}")

    return Response("\n".join(lines) + "\n", mimetype="audio/x-mpegurl")


@tvh_bp.route("/stream/channel/<int:chan_id>")
def tvh_stream_channel(chan_id):
    conn = _db()
    row = conn.execute("SELECT url FROM channels WHERE id=?", (chan_id,)).fetchone()
    conn.close()
    if not row or not row["url"]:
        return "Channel not found", 404
    return redirect(row["url"], code=302)


@tvh_bp.route("/xmltv/channels")
def tvh_xmltv():
    return redirect("/plex/epg.xml", code=302)


@tvh_bp.route("/comet/poll", methods=["GET", "POST"])
def tvh_comet_poll():
    boxid = request.values.get("boxid", "mlinktv-box-1")
    return jsonify({
        "boxid": boxid,
        "messages": []
    })


@tvh_bp.route("/api/channeltag/grid", methods=["GET", "POST"])
def tvh_channeltag_grid():
    conn = _db()
    rows = conn.execute(
        "SELECT DISTINCT grp FROM channels WHERE grp IS NOT NULL AND grp != '' ORDER BY grp"
    ).fetchall()
    conn.close()
    entries = []
    for idx, r in enumerate(rows, 1):
        entries.append({
            "uuid": r["grp"],
            "enabled": True,
            "index": idx,
            "name": r["grp"],
            "internal": False,
            "private": False,
            "icon": "",
            "titled_icon": False
        })
    return jsonify({"total": len(entries), "entries": entries})


@tvh_bp.route("/api/dvr/autorec/grid", methods=["GET", "POST"])
@tvh_bp.route("/api/dvr/entry/grid_removed", methods=["GET", "POST"])
@tvh_bp.route("/api/status/subscriptions", methods=["GET", "POST"])
@tvh_bp.route("/api/status/inputs", methods=["GET", "POST"])
@tvh_bp.route("/api/mpegts/mux/grid", methods=["GET", "POST"])
@tvh_bp.route("/api/mpegts/service/grid", methods=["GET", "POST"])
@tvh_bp.route("/api/access/entry/grid", methods=["GET", "POST"])
@tvh_bp.route("/api/mpegts/network/grid", methods=["GET", "POST"])
def tvh_empty_grid():
    return jsonify({"total": 0, "entries": []})


@tvh_bp.route("/api/channel/list", methods=["GET", "POST"])
def tvh_channel_list():
    conn = _db()
    rows = conn.execute(
        "SELECT id, name FROM channels ORDER BY number, id"
    ).fetchall()
    conn.close()
    entries = [{"key": str(r["id"]), "val": r["name"] or f"Channel {r['id']}"} for r in rows]
    return jsonify({"entries": entries})


# --- EPG XMLTV -> TVHeadend JSON cache ---
import time as _tvh_time
import urllib.request as _tvh_urllib
import xml.etree.ElementTree as _tvh_ET
from datetime import datetime as _tvh_dt, timezone as _tvh_tz, timedelta as _tvh_td

_TVH_EPG_CACHE = {"ts": 0.0, "events": []}
_TVH_EPG_TTL = 600  # 10 minuta


def _parse_xmltv_ts(val):
    if not val:
        return None
    parts = val.strip().split()
    dt_part = parts[0]
    try:
        dt = _tvh_dt.strptime(dt_part[:14], "%Y%m%d%H%M%S")
    except Exception:
        return None
    if len(parts) > 1 and len(parts[1]) == 5 and parts[1][0] in "+-":
        sign = 1 if parts[1][0] == "+" else -1
        hh = int(parts[1][1:3])
        mm = int(parts[1][3:5])
        tz = _tvh_tz(_tvh_td(hours=sign * hh, minutes=sign * mm))
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.replace(tzinfo=_tvh_tz.utc)
    return int(dt.timestamp())


def _load_tvh_epg_events():
    now = _tvh_time.time()
    if _TVH_EPG_CACHE["events"] and (now - _TVH_EPG_CACHE["ts"]) < _TVH_EPG_TTL:
        return _TVH_EPG_CACHE["events"]

    # Mapiranje kanala iz baze
    conn = _db()
    rows = conn.execute("SELECT id, name, number FROM channels").fetchall()
    conn.close()
    ch_by_id = {str(r["id"]): (str(r["id"]), r["name"] or "", r["number"] or 0) for r in rows}
    ch_by_name = {(r["name"] or "").strip().lower(): (str(r["id"]), r["name"] or "", r["number"] or 0) for r in rows}

    events = []
    try:
        with _tvh_urllib.urlopen("http://127.0.0.1:8000/plex/epg.xml", timeout=20) as resp:
            xml_bytes = resp.read()
        root = _tvh_ET.fromstring(xml_bytes)

        # Izgradi mapu xmltv channel_id -> (uuid, name, number)
        xml_ch_map = {}
        for ch in root.findall("channel"):
            cid = ch.attrib.get("id", "")
            disp = (ch.findtext("display-name") or "").strip()
            if cid in ch_by_id:
                xml_ch_map[cid] = ch_by_id[cid]
            elif disp.lower() in ch_by_name:
                xml_ch_map[cid] = ch_by_name[disp.lower()]
            else:
                xml_ch_map[cid] = (cid, disp or cid, 0)

        cutoff = int(now) - 3600  # zadrži od zadnjeg sata nadalje
        eid = 1
        for prog in root.findall("programme"):
            start = _parse_xmltv_ts(prog.attrib.get("start"))
            stop = _parse_xmltv_ts(prog.attrib.get("stop"))
            if not start or not stop or stop < cutoff:
                continue
            cid = prog.attrib.get("channel", "")
            uuid, ch_name, ch_num = xml_ch_map.get(cid, ch_by_id.get(cid, (cid, cid, 0)))
            title = (prog.findtext("title") or "").strip()
            desc = (prog.findtext("desc") or "").strip()
            events.append({
                "eventId": eid,
                "channelUuid": uuid,
                "channelName": ch_name,
                "channelNumber": ch_num,
                "title": title,
                "description": desc,
                "start": start,
                "stop": stop,
                "dvrState": ""
            })
            eid += 1

        events.sort(key=lambda e: (e["start"], e["channelNumber"]))
    except Exception as e:
        print("TVH EPG parse error:", e)

    _TVH_EPG_CACHE["ts"] = now
    _TVH_EPG_CACHE["events"] = events
    return events


@tvh_bp.route("/api/epg/events/grid", methods=["GET", "POST"])
def tvh_epg_events_grid():
    events = _load_tvh_epg_events()
    ch_filter = (request.values.get("channel") or "").strip()
    if ch_filter:
        events = [e for e in events if e["channelUuid"] == ch_filter or e["channelName"].lower() == ch_filter.lower()]

    try:
        start = max(0, int(request.values.get("start", 0)))
    except ValueError:
        start = 0
    try:
        limit = max(1, int(request.values.get("limit", 50)))
    except ValueError:
        limit = 50

    total = len(events)
    sliced = events[start:start + limit]
    return jsonify({"totalCount": total, "entries": sliced})


# --- Pure-Python MPEG-TS DVR Recording Engine (no ffmpeg) ---
import os as _dvr_os
import threading as _dvr_threading
from flask import send_file as _dvr_send_file

_DVR_DIR = "/opt/iptvpanel/recordings"
_DVR_ACTIVE = {}
_DVR_LOCK = _dvr_threading.Lock()
_DVR_WORKER_STARTED = False


def _init_dvr_storage():
    _dvr_os.makedirs(_DVR_DIR, exist_ok=True)
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dvr_recordings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT,
            channel_name TEXT,
            title TEXT,
            description TEXT DEFAULT '',
            start_ts INTEGER,
            stop_ts INTEGER,
            status TEXT DEFAULT 'scheduled',
            file_path TEXT DEFAULT '',
            size_bytes INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


def _dvr_record_worker(rec_id, stream_url, output_path, stop_ts, stop_flag):
    try:
        req = _tvh_urllib.Request(stream_url, headers={"User-Agent": "mLinkTV-DVR/1.0"})
        total_bytes = 0
        with _tvh_urllib.urlopen(req, timeout=15) as resp, open(output_path, "wb") as out:
            while _tvh_time.time() < stop_ts and not stop_flag.is_set():
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                total_bytes += len(chunk)
        status = "finished" if total_bytes > 0 else "failed"
    except Exception as e:
        print(f"DVR record error (id={rec_id}):", e)
        total_bytes = _dvr_os.path.getsize(output_path) if _dvr_os.path.exists(output_path) else 0
        status = "finished" if (stop_flag.is_set() and total_bytes > 0) else "failed"

    conn = _db()
    conn.execute(
        "UPDATE dvr_recordings SET status=?, size_bytes=? WHERE id=?",
        (status, total_bytes, rec_id),
    )
    conn.commit()
    conn.close()
    with _DVR_LOCK:
        _DVR_ACTIVE.pop(rec_id, None)


def _dvr_scheduler_loop():
    while True:
        try:
            now = int(_tvh_time.time())
            conn = _db()
            due = conn.execute(
                "SELECT * FROM dvr_recordings WHERE status='scheduled' AND start_ts <= ? AND stop_ts > ?",
                (now + 2, now),
            ).fetchall()
            for row in due:
                rec_id = row["id"]
                with _DVR_LOCK:
                    if rec_id in _DVR_ACTIVE:
                        continue
                ch = conn.execute("SELECT url, name FROM channels WHERE id=?", (row["channel_id"],)).fetchone()
                if not ch or not ch["url"]:
                    conn.execute("UPDATE dvr_recordings SET status='failed' WHERE id=?", (rec_id,))
                    conn.commit()
                    continue
                safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", (row["title"] or row["channel_name"] or "rec"))[:40]
                rec_dir = _get_dvr_dir()
                _dvr_os.makedirs(rec_dir, exist_ok=True)
                file_path = _dvr_os.path.join(rec_dir, f"{rec_id}_{safe_name}.ts")
                conn.execute(
                    "UPDATE dvr_recordings SET status='recording', file_path=? WHERE id=?",
                    (file_path, rec_id),
                )
                conn.commit()
                stop_flag = _dvr_threading.Event()
                with _DVR_LOCK:
                    _DVR_ACTIVE[rec_id] = stop_flag
                t = _dvr_threading.Thread(
                    target=_dvr_record_worker,
                    args=(rec_id, ch["url"], file_path, row["stop_ts"], stop_flag),
                    daemon=True,
                )
                t.start()
            conn.close()
        except Exception as e:
            print("DVR scheduler error:", e)
        _tvh_time.sleep(5)


def _ensure_dvr_started():
    global _DVR_WORKER_STARTED
    if _DVR_WORKER_STARTED:
        return
    _DVR_WORKER_STARTED = True
    _init_dvr_storage()
    t = _dvr_threading.Thread(target=_dvr_scheduler_loop, daemon=True)
    t.start()


def _dvr_row_to_tvh(r):
    rec_id = r["id"]
    size = r["size_bytes"] or 0
    if r["file_path"] and _dvr_os.path.exists(r["file_path"]):
        size = _dvr_os.path.getsize(r["file_path"])
    state = r["status"] or "scheduled"
    sched_state = state if state in ("scheduled", "recording") else ("completed" if state == "finished" else "missed")
    return {
        "uuid": str(rec_id),
        "enabled": True,
        "start": r["start_ts"],
        "start_real": r["start_ts"],
        "stop": r["stop_ts"],
        "stop_real": r["stop_ts"],
        "duration": max(0, (r["stop_ts"] or 0) - (r["start_ts"] or 0)),
        "channel": str(r["channel_id"] or ""),
        "channelname": r["channel_name"] or "",
        "disp_title": r["title"] or "",
        "disp_description": r["description"] or "",
        "title": {"hr": r["title"] or ""},
        "description": {"hr": r["description"] or ""},
        "filename": r["file_path"] or "",
        "filesize": size,
        "status": state,
        "sched_status": sched_state,
        "url": f"dvrfile/{rec_id}",
    }


def _dvr_grid_response(statuses):
    _ensure_dvr_started()
    placeholders = ",".join("?" for _ in statuses)
    conn = _db()
    rows = conn.execute(
        f"SELECT * FROM dvr_recordings WHERE status IN ({placeholders}) ORDER BY start_ts DESC",
        tuple(statuses),
    ).fetchall()
    conn.close()
    entries = [_dvr_row_to_tvh(r) for r in rows]
    return jsonify({"total": len(entries), "entries": entries})


@tvh_bp.route("/api/dvr/entry/grid_upcoming", methods=["GET", "POST"])
def tvh_dvr_upcoming():
    return _dvr_grid_response(["scheduled", "recording"])


@tvh_bp.route("/api/dvr/entry/grid_finished", methods=["GET", "POST"])
def tvh_dvr_finished():
    return _dvr_grid_response(["finished"])


@tvh_bp.route("/api/dvr/entry/grid_failed", methods=["GET", "POST"])
def tvh_dvr_failed():
    return _dvr_grid_response(["failed", "cancelled"])


@tvh_bp.route("/api/dvr/entry/create", methods=["GET", "POST"])
def tvh_dvr_create():
    import json as _json
    _ensure_dvr_started()
    data = {}
    if request.values.get("conf"):
        try:
            data = _json.loads(request.values.get("conf"))
        except Exception:
            data = {}
    else:
        data = dict(request.values)

    now = int(_tvh_time.time())
    ch_id = str(data.get("channel") or data.get("channelUuid") or "")
    start_ts = int(data.get("start") or now)
    stop_ts = int(data.get("stop") or (start_ts + 3600))
    title = data.get("title") or data.get("disp_title") or "Snimka"
    if isinstance(title, dict):
        title = next(iter(title.values()), "Snimka")
    desc = data.get("description") or data.get("disp_description") or ""
    if isinstance(desc, dict):
        desc = next(iter(desc.values()), "")

    conn = _db()
    ch = conn.execute("SELECT name FROM channels WHERE id=?", (ch_id,)).fetchone()
    ch_name = ch["name"] if ch else ch_id
    cur = conn.execute(
        "INSERT INTO dvr_recordings (channel_id, channel_name, title, description, start_ts, stop_ts, status) VALUES (?, ?, ?, ?, ?, ?, 'scheduled')",
        (ch_id, ch_name, str(title), str(desc), start_ts, stop_ts),
    )
    rec_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"uuid": str(rec_id)})


@tvh_bp.route("/api/dvr/entry/create_by_event", methods=["GET", "POST"])
def tvh_dvr_create_by_event():
    _ensure_dvr_started()
    event_id = request.values.get("event_id")
    events = _load_tvh_epg_events()
    ev = next((e for e in events if str(e["eventId"]) == str(event_id)), None)
    if not ev:
        return jsonify({"error": "Event not found"}), 404
    conn = _db()
    cur = conn.execute(
        "INSERT INTO dvr_recordings (channel_id, channel_name, title, description, start_ts, stop_ts, status) VALUES (?, ?, ?, ?, ?, ?, 'scheduled')",
        (ev["channelUuid"], ev["channelName"], ev["title"], ev["description"], ev["start"], ev["stop"]),
    )
    rec_id = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"uuid": str(rec_id)})


@tvh_bp.route("/api/dvr/entry/cancel", methods=["GET", "POST"])
@tvh_bp.route("/api/dvr/entry/stop", methods=["GET", "POST"])
def tvh_dvr_cancel():
    _ensure_dvr_started()
    uuid = str(request.values.get("uuid") or "")
    if uuid.isdigit():
        rec_id = int(uuid)
        with _DVR_LOCK:
            flag = _DVR_ACTIVE.get(rec_id)
            if flag:
                flag.set()
        conn = _db()
        conn.execute("UPDATE dvr_recordings SET status='cancelled' WHERE id=? AND status IN ('scheduled','recording')", (rec_id,))
        conn.commit()
        conn.close()
    return jsonify({"status": "ok"})


@tvh_bp.route("/api/dvr/entry/remove", methods=["GET", "POST"])
def tvh_dvr_remove():
    _ensure_dvr_started()
    uuid = str(request.values.get("uuid") or "")
    if uuid.isdigit():
        rec_id = int(uuid)
        with _DVR_LOCK:
            flag = _DVR_ACTIVE.get(rec_id)
            if flag:
                flag.set()
        conn = _db()
        row = conn.execute("SELECT file_path FROM dvr_recordings WHERE id=?", (rec_id,)).fetchone()
        if row and row["file_path"] and _dvr_os.path.exists(row["file_path"]):
            try:
                _dvr_os.remove(row["file_path"])
            except Exception:
                pass
        conn.execute("DELETE FROM dvr_recordings WHERE id=?", (rec_id,))
        conn.commit()
        conn.close()
    return jsonify({"status": "ok"})


@tvh_bp.route("/dvrfile/<int:rec_id>")
def tvh_dvr_file(rec_id):
    _ensure_dvr_started()
    conn = _db()
    row = conn.execute("SELECT file_path FROM dvr_recordings WHERE id=?", (rec_id,)).fetchone()
    conn.close()
    if not row or not row["file_path"] or not _dvr_os.path.exists(row["file_path"]):
        return "Recording not found", 404
    return _dvr_send_file(row["file_path"], mimetype="video/mp2t", as_attachment=False)


def _get_dvr_dir():
    conn = _db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dvr_settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    row = conn.execute("SELECT value FROM dvr_settings WHERE key='record_dir'").fetchone()
    conn.close()
    d = (row["value"].strip() if row and row["value"] else "") or _DVR_DIR
    return d


@tvh_bp.route("/api/dvr/path", methods=["GET", "POST"])
def tvh_dvr_path():
    import shutil as _shutil
    _ensure_dvr_started()
    if request.method == "POST":
        new_path = (request.values.get("path") or (request.get_json(silent=True) or {}).get("path") or "").strip()
        if not new_path.startswith("/"):
            return jsonify({"ok": False, "error": "Putanja mora počinjati s / (npr. /mnt/usb/recordings)"}), 400
        try:
            _dvr_os.makedirs(new_path, exist_ok=True)
            test_file = _dvr_os.path.join(new_path, ".write_test")
            with open(test_file, "w") as f:
                f.write("ok")
            _dvr_os.remove(test_file)
        except Exception as e:
            return jsonify({"ok": False, "error": f"Ne mogu pisati u mapu: {e}"}), 400

        conn = _db()
        conn.execute(
            "INSERT INTO dvr_settings (key, value) VALUES ('record_dir', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (new_path,),
        )
        conn.commit()
        conn.close()

    cur_dir = _get_dvr_dir()
    free_gb = None
    total_gb = None
    if _dvr_os.path.exists(cur_dir):
        usage = _shutil.disk_usage(cur_dir)
        free_gb = round(usage.free / (1024 ** 3), 2)
        total_gb = round(usage.total / (1024 ** 3), 2)

    return jsonify({
        "ok": True,
        "path": cur_dir,
        "free_gb": free_gb,
        "total_gb": total_gb,
    })


@tvh_bp.route("/api/dvr/disks", methods=["GET"])
def tvh_dvr_disks():
    import json as _json
    import shutil as _shutil
    import subprocess as _subprocess

    results = []
    seen = set()

    def _add_candidate(label, path_val, kind="usb"):
        path_val = path_val.rstrip("/")
        if not path_val or path_val in seen:
            return
        seen.add(path_val)
        free_gb = total_gb = None
        if _dvr_os.path.exists(path_val):
            try:
                usage = _shutil.disk_usage(path_val)
                free_gb = round(usage.free / (1024 ** 3), 2)
                total_gb = round(usage.total / (1024 ** 3), 2)
            except Exception:
                pass
        results.append({
            "label": label,
            "path": path_val,
            "kind": kind,
            "free_gb": free_gb,
            "total_gb": total_gb,
        })

    # 1. Lokalna zadana mapa
    _add_candidate("Lokalni disk (default)", _DVR_DIR, kind="local")

    # 2. Autoprepoznavanje montiranih USB / vanjskih diskova preko lsblk
    try:
        out = _subprocess.check_output(
            ["lsblk", "-J", "-o", "NAME,LABEL,SIZE,MOUNTPOINT,TRAN,RM,HOTPLUG"],
            text=True,
            timeout=5,
        )
        data = _json.loads(out)

        def _walk(nodes, parent_tran="", parent_rm=False):
            for n in nodes:
                tran = (n.get("tran") or parent_tran or "").lower()
                rm = bool(n.get("rm") or n.get("hotplug") or parent_rm)
                mp = n.get("mountpoint") or ""
                if mp and mp not in ("/", "/boot", "/boot/firmware", "/boot/efi"):
                    is_usb = (tran == "usb") or rm or mp.startswith(("/media/", "/mnt/"))
                    if is_usb:
                        lbl = n.get("label") or n.get("name") or "USB Disk"
                        sz = n.get("size") or ""
                        rec_path = _dvr_os.path.join(mp, "recordings")
                        _add_candidate(f"{lbl} ({sz})", rec_path, kind="usb")
                if n.get("children"):
                    _walk(n["children"], tran, rm)

        _walk(data.get("blockdevices", []))
    except Exception as e:
        print("DVR disk detect error:", e)

    return jsonify({
        "ok": True,
        "current_path": _get_dvr_dir(),
        "disks": results,
    })
