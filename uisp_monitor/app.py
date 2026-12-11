import os
import json
import time
import threading
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_from_directory
from unifi_api import UISPController

app = Flask(__name__, static_folder="static", template_folder="templates")

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "uisp_config.json")
POLL_INTERVAL = 30

controller = None
devices = []
alerts = []
prev_status = {}
monitoring = False
monitor_thread = None


def load_config():
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_config(host, token):
    with open(CONFIG_FILE, "w") as f:
        json.dump({"host": host, "token": token}, f)


def format_uptime(seconds):
    if not seconds or seconds < 0:
        return "-"
    seconds = int(seconds)
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    mins = (seconds % 3600) // 60
    if days > 0:
        return f"{days}d {hours}h"
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m"


def parse_device(d):
    ident = d.get("identification", {})
    overview = d.get("overview", {})
    mac = ident.get("mac", "")
    name = ident.get("name", ident.get("hostname", mac or "Unknown"))
    model = ident.get("model", ident.get("modelName", "-"))
    status = overview.get("status", "unknown")
    ip = ident.get("ip", "-")
    freq = overview.get("frequency", "")
    signal = overview.get("signal", "")
    uptime = overview.get("uptime", 0)
    clients = overview.get("numberOfClients", "-")
    device_id = ident.get("id", "")

    return {
        "id": device_id,
        "mac": mac,
        "name": name,
        "model": model,
        "status": "online" if status == "active" else "offline" if status in ("disconnected", "inactive") else status,
        "statusRaw": status,
        "ip": ip,
        "frequency": f"{freq} MHz" if freq else "-",
        "signal": f"{signal} dBm" if signal else "-",
        "signalRaw": signal if signal else None,
        "uptime": format_uptime(uptime),
        "clients": str(clients),
        "firmware": ident.get("firmwareVersion", "-"),
        "noiseFloor": overview.get("noiseFloor", "-"),
        "txRate": overview.get("transmitRate", "-"),
        "rxRate": overview.get("receiveRate", "-"),
        "channelWidth": overview.get("channelWidth", "-"),
        "distance": overview.get("distance", "-"),
        "cpu": overview.get("cpu", "-"),
        "ram": overview.get("ram", "-"),
        "txPower": overview.get("transmitPower", "-"),
    }


def check_status_changes(new_devices):
    global prev_status, alerts
    for d in new_devices:
        mac = d["mac"]
        status = d["statusRaw"]
        name = d["name"]
        prev = prev_status.get(mac)

        if prev is not None and prev != status:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if status == "active":
                alerts.insert(0, {"time": ts, "message": f"{name} came ONLINE", "type": "green"})
            elif prev == "active":
                alerts.insert(0, {"time": ts, "message": f"{name} went OFFLINE", "type": "red"})
            else:
                alerts.insert(0, {"time": ts, "message": f"{name}: {prev} -> {status}", "type": "orange"})

        prev_status[mac] = status

    if len(alerts) > 200:
        alerts[:] = alerts[:200]


def poll_loop():
    global devices, monitoring
    while monitoring:
        if controller and controller.connected:
            raw, err = controller.get_devices()
            if not err and raw:
                parsed = [parse_device(d) for d in raw]
                check_status_changes(parsed)
                devices = parsed
        time.sleep(POLL_INTERVAL)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/manifest.json")
def manifest():
    return send_from_directory("static", "manifest.json")


@app.route("/sw.js")
def service_worker():
    return send_from_directory("static", "sw.js")


@app.route("/api/connect", methods=["POST"])
def api_connect():
    global controller, devices, monitoring, monitor_thread
    data = request.json
    host = data.get("host", "").strip()
    token = data.get("token", "").strip()

    if not host or not token:
        return jsonify({"ok": False, "message": "Host and token required"})

    controller = UISPController(host, token)
    ok, msg = controller.test_connection()

    if ok:
        save_config(host, token)
        raw, err = controller.get_devices()
        if not err and raw:
            parsed = [parse_device(d) for d in raw]
            check_status_changes(parsed)
            devices = parsed

        if not monitoring:
            monitoring = True
            monitor_thread = threading.Thread(target=poll_loop, daemon=True)
            monitor_thread.start()

        return jsonify({"ok": True, "message": msg, "devices": devices})

    return jsonify({"ok": False, "message": msg})


@app.route("/api/disconnect", methods=["POST"])
def api_disconnect():
    global controller, monitoring, devices
    monitoring = False
    if controller:
        controller.connected = False
    controller = None
    devices = []
    return jsonify({"ok": True})


@app.route("/api/config")
def api_config():
    cfg = load_config()
    return jsonify(cfg)


@app.route("/api/devices")
def api_devices():
    online = sum(1 for d in devices if d["status"] == "online")
    return jsonify({
        "devices": devices,
        "total": len(devices),
        "online": online,
        "offline": len(devices) - online,
        "connected": controller is not None and controller.connected,
        "lastRefresh": datetime.now().strftime("%H:%M:%S"),
    })


@app.route("/api/alerts")
def api_alerts():
    return jsonify({"alerts": alerts})


@app.route("/api/alerts/clear", methods=["POST"])
def api_clear_alerts():
    alerts.clear()
    return jsonify({"ok": True})


@app.route("/api/reboot", methods=["POST"])
def api_reboot():
    if not controller or not controller.connected:
        return jsonify({"ok": False, "message": "Not connected"})

    data = request.json
    device_id = data.get("id", "")
    name = data.get("name", "device")

    if not device_id:
        return jsonify({"ok": False, "message": "No device ID"})

    ok, msg = controller.restart_device(device_id)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if ok:
        alerts.insert(0, {"time": ts, "message": f"Reboot sent to {name}", "type": "orange"})
    else:
        alerts.insert(0, {"time": ts, "message": f"Reboot FAILED for {name}: {msg}", "type": "red"})

    return jsonify({"ok": ok, "message": msg})


if __name__ == "__main__":
    cfg = load_config()
    if cfg.get("host") and cfg.get("token"):
        controller = UISPController(cfg["host"], cfg["token"])
        ok, msg = controller.test_connection()
        if ok:
            raw, err = controller.get_devices()
            if not err and raw:
                devices = [parse_device(d) for d in raw]
                for d in devices:
                    prev_status[d["mac"]] = d["statusRaw"]
            monitoring = True
            monitor_thread = threading.Thread(target=poll_loop, daemon=True)
            monitor_thread.start()
            print(f"Auto-connected: {msg}")

    app.run(host="0.0.0.0", port=5000, debug=False)
