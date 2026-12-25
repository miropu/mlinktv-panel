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
