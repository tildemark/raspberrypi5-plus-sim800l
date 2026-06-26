"""
sim800l_lib.py
─────────────────────────────────────────────────────────
SIM800L Driver Library for Raspberry Pi 5
Handles serial communication, AT commands, SMS, and calls.
"""

import serial
import time
import re
import threading
from dataclasses import dataclass, field
from typing import Optional, Callable


@dataclass
class SIM800LConfig:
    port: str = "/dev/serial0"
    baudrate: int = 115200
    timeout: float = 1.0
    default_delay: float = 0.5


@dataclass
class ModuleStatus:
    connected: bool = False
    sim_ready: bool = False
    network_registered: bool = False
    signal_quality: int = 0
    operator: str = ""
    battery_voltage: float = 0.0
    battery_percent: int = 0
    last_error: str = ""


class SIM800L:
    """
    Driver class for SIM800L GSM module.
    Communicates over UART serial using AT commands.
    """

    def __init__(self, config: Optional[SIM800LConfig] = None):
        self.config = config or SIM800LConfig()
        self._ser: Optional[serial.Serial] = None
        self._lock = threading.Lock()
        self._incoming_sms_callback: Optional[Callable] = None
        self._monitor_thread: Optional[threading.Thread] = None
        self._monitoring = False

    # ─────────────────────────────────────────────
    # Connection Management
    # ─────────────────────────────────────────────

    def connect(self) -> bool:
        """Open serial connection to the SIM800L module."""
        try:
            self._ser = serial.Serial(
                port=self.config.port,
                baudrate=self.config.baudrate,
                timeout=self.config.timeout,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
            )
            time.sleep(1)
            # Auto-detect baud rate by sending AT
            response = self.send_command("AT", delay=1.0)
            if "OK" in response:
                return True
            # Try 9600 baud
            self._ser.baudrate = 9600
            response = self.send_command("AT", delay=1.0)
            return "OK" in response
        except serial.SerialException as e:
            self._last_error = str(e)
            return False

    def disconnect(self):
        """Close the serial connection."""
        self._monitoring = False
        if self._ser and self._ser.is_open:
            self._ser.close()

    def is_connected(self) -> bool:
        return self._ser is not None and self._ser.is_open

    # ─────────────────────────────────────────────
    # Core AT Command Interface
    # ─────────────────────────────────────────────

    def send_command(self, command: str, delay: float = None, wait_for: str = None) -> str:
        """
        Send an AT command and return the response.
        
        Args:
            command: AT command string (e.g. "AT+CSQ")
            delay: Seconds to wait before reading response
            wait_for: Optional string to wait for in response
        Returns:
            Raw response string from module
        """
        if not self.is_connected():
            return "ERROR: Not connected"

        delay = delay or self.config.default_delay

        with self._lock:
            try:
                self._ser.reset_input_buffer()
                self._ser.write((command + "\r\n").encode("utf-8"))
                time.sleep(delay)

                if wait_for:
                    deadline = time.time() + 10
                    buffer = ""
                    while time.time() < deadline:
                        chunk = self._ser.read_all().decode("utf-8", errors="replace")
                        buffer += chunk
                        if wait_for in buffer:
                            break
                        time.sleep(0.1)
                    return buffer.strip()

                return self._ser.read_all().decode("utf-8", errors="replace").strip()
            except Exception as e:
                return f"ERROR: {e}"

    def raw_command(self, command: str, delay: float = 1.0) -> str:
        """Alias for send_command — used for custom AT commands from UI."""
        return self.send_command(command, delay=delay)

    # ─────────────────────────────────────────────
    # Module Status
    # ─────────────────────────────────────────────

    def ping(self) -> bool:
        """Returns True if module responds to AT."""
        return "OK" in self.send_command("AT")

    def get_signal_quality(self) -> dict:
        """
        Returns signal quality info.
        CSQ value: 0–31 (99 = unknown), dBm approximate
        """
        response = self.send_command("AT+CSQ")
        match = re.search(r"\+CSQ:\s*(\d+),(\d+)", response)
        if match:
            rssi = int(match.group(1))
            ber = int(match.group(2))
            dbm = -113 + (rssi * 2) if rssi < 99 else None
            return {
                "rssi": rssi,
                "ber": ber,
                "dbm": dbm,
                "level": self._signal_label(rssi),
                "raw": response
            }
        return {"rssi": -1, "level": "Unknown", "raw": response}

    def _signal_label(self, rssi: int) -> str:
        if rssi == 99:
            return "Unknown"
        elif rssi >= 20:
            return "Excellent"
        elif rssi >= 15:
            return "Good"
        elif rssi >= 10:
            return "Fair"
        elif rssi >= 5:
            return "Poor"
        else:
            return "Very Poor"

    def get_network_status(self) -> dict:
        """Check network registration status."""
        response = self.send_command("AT+CREG?")
        match = re.search(r"\+CREG:\s*(\d+),(\d+)", response)
        status_map = {
            "0": "Not registered",
            "1": "Registered (Home)",
            "2": "Searching...",
            "3": "Registration denied",
            "5": "Registered (Roaming)",
        }
        if match:
            stat = match.group(2)
            return {
                "registered": stat in ("1", "5"),
                "status": status_map.get(stat, f"Unknown ({stat})"),
                "raw": response
            }
        return {"registered": False, "status": "Unknown", "raw": response}

    def get_operator(self) -> str:
        """Get current operator name."""
        response = self.send_command("AT+COPS?")
        match = re.search(r'\+COPS:.*?"(.+?)"', response)
        return match.group(1) if match else "Unknown"

    def get_sim_status(self) -> str:
        """Check SIM card status."""
        response = self.send_command("AT+CPIN?")
        if "+CPIN: READY" in response:
            return "Ready"
        elif "+CPIN: SIM PIN" in response:
            return "PIN Required"
        elif "+CPIN: SIM PUK" in response:
            return "PUK Required"
        return f"Unknown: {response}"

    def get_battery(self) -> dict:
        """Get battery charge level and voltage."""
        response = self.send_command("AT+CBC")
        match = re.search(r"\+CBC:\s*(\d+),(\d+),(\d+)", response)
        if match:
            charge_status = int(match.group(1))
            percent = int(match.group(2))
            millivolts = int(match.group(3))
            return {
                "status": charge_status,
                "percent": percent,
                "voltage_mv": millivolts,
                "voltage_v": millivolts / 1000.0,
                "raw": response
            }
        return {"percent": -1, "voltage_v": -1, "raw": response}

    def get_firmware_info(self) -> str:
        """Get module firmware revision."""
        return self.send_command("ATI")

    def get_imei(self) -> str:
        """Get the module IMEI number."""
        return self.send_command("AT+GSN")

    def full_status(self) -> dict:
        """Run a full diagnostic and return all status info."""
        return {
            "ping": self.ping(),
            "sim": self.get_sim_status(),
            "network": self.get_network_status(),
            "signal": self.get_signal_quality(),
            "operator": self.get_operator(),
            "battery": self.get_battery(),
            "imei": self.get_imei(),
        }

    # ─────────────────────────────────────────────
    # SMS Functions
    # ─────────────────────────────────────────────

    def set_sms_text_mode(self) -> bool:
        """Set SMS format to text mode."""
        return "OK" in self.send_command("AT+CMGF=1")

    def send_sms(self, number: str, message: str) -> bool:
        """
        Send an SMS message.
        
        Args:
            number: Recipient phone number (e.g. "+639171234567")
            message: SMS text content (max 160 chars for standard SMS)
        Returns:
            True if sent successfully
        """
        if not self.set_sms_text_mode():
            return False

        self.send_command(f'AT+CMGS="{number}"', delay=1.0)
        # Send message body followed by Ctrl+Z (0x1A) to send
        response = self.send_command(message + "\x1A", delay=5.0, wait_for="+CMGS:")
        return "+CMGS:" in response

    def list_sms(self, status: str = "ALL") -> list:
        """
        List SMS messages from SIM.
        
        Args:
            status: ALL, REC UNREAD, REC READ, STO UNSENT, STO SENT
        """
        self.set_sms_text_mode()
        response = self.send_command(f'AT+CMGL="{status}"', delay=2.0)
        messages = []
        lines = response.split("\r\n")
        i = 0
        while i < len(lines):
            match = re.match(r'\+CMGL:\s*(\d+),"([^"]+)","([^"]*)".*?"([^"]*)"', lines[i])
            if match:
                msg = {
                    "index": int(match.group(1)),
                    "status": match.group(2),
                    "sender": match.group(3),
                    "timestamp": match.group(4),
                    "body": lines[i + 1].strip() if i + 1 < len(lines) else ""
                }
                messages.append(msg)
                i += 2
            else:
                i += 1
        return messages

    def delete_sms(self, index: int) -> bool:
        """Delete SMS by index."""
        return "OK" in self.send_command(f"AT+CMGD={index}")

    # ─────────────────────────────────────────────
    # Call Functions
    # ─────────────────────────────────────────────

    def dial(self, number: str) -> bool:
        """Make a voice call."""
        response = self.send_command(f"ATD{number};", delay=3.0)
        return "OK" in response or "CONNECT" in response

    def hangup(self) -> bool:
        """Hang up the current call."""
        return "OK" in self.send_command("ATH")

    def answer(self) -> bool:
        """Answer an incoming call."""
        return "OK" in self.send_command("ATA")

    # ─────────────────────────────────────────────
    # USSD
    # ─────────────────────────────────────────────

    def send_ussd(self, code: str) -> str:
        """
        Send a USSD code (e.g. balance check).
        
        Args:
            code: USSD string (e.g. "*143#")
        """
        response = self.send_command(f'AT+CUSD=1,"{code}",15', delay=5.0, wait_for="+CUSD:")
        match = re.search(r'\+CUSD:\s*\d+,"([^"]+)"', response)
        return match.group(1) if match else response
