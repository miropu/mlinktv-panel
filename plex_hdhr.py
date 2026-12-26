import sqlite3
import socket
from flask import Blueprint, jsonify, request, Response

plex_bp = Blueprint("plex_bp", __name__)

DB_PATH = "/opt/iptvpanel/panel.db"
DEVICE_ID = "MLINKTV01"
TUNER_COUNT = 4  # broj istovremenih streamova koje Plex vidi


def _base_url():
    return request.host_url.rstrip("/")


@plex_bp.route("/plex/discover.json")
def plex_discover():
    base = _base_url()
    return jsonify({
        "FriendlyName": "mLinkTV HDHomeRun",
        "Manufacturer": "Silicondust",
        "ModelNumber": "HDHR4-2US",
        "FirmwareName": "hdhomerun4_atsc",
        "TunerCount": TUNER_COUNT,
        "FirmwareVersion": "20200225",
        "DeviceID": DEVICE_ID,
        "DeviceAuth": "mlinktv",
        "BaseURL": f"{base}/plex",
        "LineupURL": f"{base}/plex/lineup.json"
    })


@plex_bp.route("/plex/lineup_status.json")
def plex_lineup_status():
    return jsonify({
        "ScanInProgress": 0,
        "ScanPossible": 1,
        "Source": "Cable",
        "SourceList": ["Cable"]
    })


@plex_bp.route("/plex/lineup.json")
def plex_lineup():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, name, grp, url, backup_url, use_backup, number, enabled "
        "FROM channels WHERE COALESCE(enabled, 1) = 1 ORDER BY number, id"
    ).fetchall()
    conn.close()

    lineup = []
    for idx, r in enumerate(rows, start=1):
        ch_num = str(r["number"] if r["number"] else idx)
        stream_url = (r["backup_url"] if (r["use_backup"] and r["backup_url"]) else r["url"]) or ""
        if not stream_url:
            continue
        lineup.append({
            "GuideNumber": ch_num,
            "GuideName": r["name"] or f"Channel {ch_num}",
            "URL": stream_url
        })
    return jsonify(lineup)


@plex_bp.route("/plex/device.xml")
def plex_device_xml():
    base = _base_url()
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<root xmlns="urn:schemas-upnp-org:device-1-0">
    <specVersion>
        <major>1</major>
        <minor>0</minor>
    </specVersion>
    <URLBase>{base}/plex</URLBase>
    <device>
        <deviceType>urn:schemas-upnp-org:device:MediaServer:1</deviceType>
        <friendlyName>mLinkTV HDHomeRun</friendlyName>
        <manufacturer>Silicondust</manufacturer>
        <modelName>HDHR4-2US</modelName>
        <modelNumber>HDHR4-2US</modelNumber>
        <serialNumber>{DEVICE_ID}</serialNumber>
        <UDN>uuid:{DEVICE_ID}</UDN>
    </device>
</root>"""
    return Response(xml, mimetype="application/xml")

@plex_bp.route("/plex/epg.xml")
def plex_epg():
    import gzip, os, sqlite3, time, urllib.request, xml.etree.ElementTree as ET
    from flask import Response

    db_path = "/opt/iptvpanel/panel.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # 1. Dohvati samo tvg_id kanala koje korisnik stvarno ima u panelu
    rows = conn.execute("SELECT tvg_id FROM channels WHERE tvg_id IS NOT NULL AND TRIM(tvg_id) != ''").fetchall()
    wanted_ids = {r["tvg_id"].strip() for r in rows}

    # 2. Dohvati EPG URL-ove
    urls = []
    for k in ("epg_url", "epg_url_2", "epg_url_3"):
        r = conn.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        if r and r["value"] and r["value"].strip():
            urls.append(r["value"].strip())
    conn.close()

    # 3. Kratki cache (15 min) na disku da Plex odmah dobije odgovor
    cache_file = "/tmp/plex_epg_filtered.xml"
    if os.path.exists(cache_file) and time.time() - os.path.getmtime(cache_file) < 900:
        return Response(open(cache_file, "rb").read(), mimetype="application/xml")

    out_root = ET.Element("tv")
    seen_ch = set()

    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=25).read()
            if u.lower().endswith(".gz") or raw[:2] == bytes([31, 139]):
                raw = gzip.decompress(raw)
            root = ET.fromstring(raw)

            for ch in root.findall("channel"):
                cid = (ch.get("id") or "").strip()
                if (not wanted_ids or cid in wanted_ids) and cid not in seen_ch:
                    for icon in ch.findall("icon"):
                        src = icon.get("src") or ""
                        if "https://www.a1.hr/rasporedhttps://" in src:
                            icon.set("src", src.replace("https://www.a1.hr/raspored", ""))
                    out_root.append(ch)
                    seen_ch.add(cid)

            for prog in root.findall("programme"):
                cid = (prog.get("channel") or "").strip()
                if not wanted_ids or cid in wanted_ids:
                    for icon in prog.findall("icon"):
                        src = icon.get("src") or ""
                        if "http://epg.bnet.hr/images/https://" in src:
                            icon.set("src", src.replace("http://epg.bnet.hr/images/", ""))
                    out_root.append(prog)
        except Exception as e:
            print(f"[PLEX EPG] Greška za {u}: {e}", flush=True)

    xml_bytes = ET.tostring(out_root, encoding="utf-8", xml_declaration=True)
    try:
        open(cache_file, "wb").write(xml_bytes)
    except Exception:
        pass
    return Response(xml_bytes, mimetype="application/xml")
