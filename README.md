# 📡 Raspberry Pi 5 + SIM800L GSM Tester

A complete toolkit for interfacing a **Raspberry Pi 5** with a **SIM800L** GSM module — includes wiring guide, setup scripts, and an interactive terminal/web test app.

---

## ⚠️ Hardware Requirements

### What You Need

| Item | Notes |
|---|---|
| Raspberry Pi 5 | Any RAM variant |
| SIM800L Module | GSM/GPRS 2G only |
| DC-DC Buck Converter | Set to **4.0–4.2V** output |
| External 5V 2A+ Power Supply | Powers the buck converter |
| 1000µF Electrolytic Capacitor | Smooths current spikes (optional but recommended) |
| GSM Antenna | **Always attach before powering on!** |
| Active 2G SIM card | Verify your carrier still supports 2G GSM |
| Jumper wires (female-to-female) | For GPIO connections |

### ⚡ Critical Power Warning
> **NEVER** power the SIM800L from the Pi's 3.3V or 5V pins.
> The SIM800L needs **3.7V–4.2V** and can spike up to **2A** during calls/SMS.
> Doing this can damage your Pi or cause random reboots.

---

## 🔌 Wiring Diagram

```
Raspberry Pi 5                SIM800L
─────────────                ────────
Pin 8  (GPIO14 / TXD)  ───►  RXD
Pin 10 (GPIO15 / RXD)  ◄───  TXD
Pin 6  (GND)           ───►  GND
                              VCC ◄─── Buck Converter OUT+ (~4.0V)
                              GND ◄─── Buck Converter OUT- (also connect to Pi GND)

External PSU 5V 2A+ ───► Buck Converter IN
```

> **Logic Level Note:** Pi 5 GPIO is 3.3V — SIM800L TX/RX is also 3.3V compatible, so a level shifter is usually not needed. But if you experience noise, add one.

---

## 🛠️ Raspberry Pi Setup

### 1. Enable Serial Port (UART)

```bash
sudo raspi-config
# Interface Options → Serial Port
# Login shell via serial: NO
# Serial port hardware: YES
sudo reboot
```

### 2. Check UART device

```bash
ls -la /dev/serial*
# Should see: /dev/serial0 → ttyAMA0
```

### 3. Install Dependencies

```bash
sudo apt update
sudo apt install python3-pip python3-venv -y
cd /home/pi/raspberrypi5-plus-sim800l
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 🚀 Running the App

### Terminal Mode (CLI)
```bash
python3 sim800l_tester.py
```

### Web Dashboard Mode
```bash
python3 web_app.py
# Open browser: http://<pi-ip>:5000
```

---

## 📋 AT Command Reference

| Command | Description |
|---|---|
| `AT` | Basic ping — should reply `OK` |
| `AT+CSQ` | Signal quality (0–31, higher = better) |
| `AT+CREG?` | Network registration status |
| `AT+COPS?` | Current operator name |
| `AT+CMGF=1` | Set SMS to text mode |
| `AT+CMGS="<number>"` | Send SMS |
| `ATD<number>;` | Make a voice call |
| `ATH` | Hang up |
| `AT+CPIN?` | SIM card status |
| `AT+CBC` | Battery/voltage level |
| `AT+SAPBR` | GPRS/HTTP bearer setup |

---

## 📁 Project Structure

```
raspberrypi5-plus-sim800l/
├── README.md
├── requirements.txt
├── sim800l_tester.py      # CLI interactive tester
├── sim800l_lib.py         # SIM800L driver library
├── web_app.py             # Flask web dashboard
└── templates/
    └── index.html         # Web UI
```
