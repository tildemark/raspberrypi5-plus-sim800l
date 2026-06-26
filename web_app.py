"""
web_app.py
─────────────────────────────────────────────────────────
Flask Web Dashboard for SIM800L on Raspberry Pi 5
Run: python3 web_app.py
Open: http://<pi-ip>:5000
"""

from flask import Flask, render_template, request, jsonify
from sim800l_lib import SIM800L, SIM800LConfig
import threading
import time

app = Flask(__name__)

# Global GSM instance (single connection)
_gsm: SIM800L = None
_gsm_lock = threading.Lock()
_status_cache = {}
_status_ts = 0


def get_gsm() -> SIM800L:
    global _gsm
    return _gsm


# ── Routes ────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/connect", methods=["POST"])
def api_connect():
    global _gsm
    data = request.json or {}
    port = data.get("port", "/dev/serial0")
    baudrate = int(data.get("baudrate", 115200))

    with _gsm_lock:
        if _gsm and _gsm.is_connected():
            _gsm.disconnect()
        config = SIM800LConfig(port=port, baudrate=baudrate)
        _gsm = SIM800L(config)
        success = _gsm.connect()

    return jsonify({"success": success, "message": "Connected!" if success else "Failed to connect."})


@app.route("/api/disconnect", methods=["POST"])
def api_disconnect():
    global _gsm
    with _gsm_lock:
        if _gsm:
            _gsm.disconnect()
            _gsm = None
    return jsonify({"success": True})


@app.route("/api/status")
def api_status():
    global _status_cache, _status_ts
    gsm = get_gsm()
    if not gsm or not gsm.is_connected():
        return jsonify({"error": "Not connected"}), 400

    # Cache status for 5 seconds
    now = time.time()
    if now - _status_ts < 5 and _status_cache:
        return jsonify(_status_cache)

    with _gsm_lock:
        status = gsm.full_status()

    _status_cache = status
    _status_ts = now
    return jsonify(status)


@app.route("/api/signal")
def api_signal():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    with _gsm_lock:
        return jsonify(gsm.get_signal_quality())


@app.route("/api/sms/send", methods=["POST"])
def api_sms_send():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    data = request.json or {}
    number = data.get("number", "").strip()
    message = data.get("message", "").strip()
    if not number or not message:
        return jsonify({"error": "number and message required"}), 400
    with _gsm_lock:
        success = gsm.send_sms(number, message)
    return jsonify({"success": success})


@app.route("/api/sms/list")
def api_sms_list():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    with _gsm_lock:
        messages = gsm.list_sms("ALL")
    return jsonify({"messages": messages})


@app.route("/api/sms/delete/<int:idx>", methods=["DELETE"])
def api_sms_delete(idx):
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    with _gsm_lock:
        success = gsm.delete_sms(idx)
    return jsonify({"success": success})


@app.route("/api/call/dial", methods=["POST"])
def api_call_dial():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    number = (request.json or {}).get("number", "").strip()
    with _gsm_lock:
        success = gsm.dial(number)
    return jsonify({"success": success})


@app.route("/api/call/hangup", methods=["POST"])
def api_call_hangup():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    with _gsm_lock:
        success = gsm.hangup()
    return jsonify({"success": success})


@app.route("/api/ussd", methods=["POST"])
def api_ussd():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    code = (request.json or {}).get("code", "").strip()
    with _gsm_lock:
        result = gsm.send_ussd(code)
    return jsonify({"response": result})


@app.route("/api/at", methods=["POST"])
def api_at():
    gsm = get_gsm()
    if not gsm:
        return jsonify({"error": "Not connected"}), 400
    data = request.json or {}
    command = data.get("command", "").strip()
    delay = float(data.get("delay", 1.0))
    with _gsm_lock:
        response = gsm.raw_command(command, delay=delay)
    return jsonify({"response": response})


if __name__ == "__main__":
    print("🌐 SIM800L Web Dashboard starting...")
    print("   Open http://localhost:5000 in your browser")
    app.run(host="0.0.0.0", port=5000, debug=False)
