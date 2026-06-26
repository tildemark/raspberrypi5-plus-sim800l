"""
sim800l_tester.py
─────────────────────────────────────────────────────────
Interactive CLI tester for SIM800L on Raspberry Pi 5.
Run with: python3 sim800l_tester.py
"""

import os
import sys
import time
from sim800l_lib import SIM800L, SIM800LConfig

# ── ANSI Colors ──────────────────────────────────────────
RESET   = "\033[0m"
BOLD    = "\033[1m"
GREEN   = "\033[92m"
YELLOW  = "\033[93m"
RED     = "\033[91m"
CYAN    = "\033[96m"
MAGENTA = "\033[95m"
DIM     = "\033[2m"


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def banner():
    print(f"""
{CYAN}{BOLD}
╔══════════════════════════════════════════════════════╗
║      📡  SIM800L GSM Module Tester  v1.0             ║
║          Raspberry Pi 5 Edition                      ║
╚══════════════════════════════════════════════════════╝
{RESET}""")


def color_signal(rssi: int) -> str:
    if rssi >= 20:
        return f"{GREEN}●{RESET}"
    elif rssi >= 10:
        return f"{YELLOW}●{RESET}"
    else:
        return f"{RED}●{RESET}"


def print_status(gsm: SIM800L):
    print(f"\n{CYAN}── Module Status ──────────────────────────────{RESET}")
    
    ping = gsm.ping()
    print(f"  Module Ping   : {GREEN}OK{RESET}" if ping else f"  Module Ping   : {RED}FAIL{RESET}")

    sim = gsm.get_sim_status()
    sim_color = GREEN if sim == "Ready" else RED
    print(f"  SIM Card      : {sim_color}{sim}{RESET}")

    net = gsm.get_network_status()
    net_color = GREEN if net["registered"] else RED
    print(f"  Network       : {net_color}{net['status']}{RESET}")

    op = gsm.get_operator()
    print(f"  Operator      : {MAGENTA}{op}{RESET}")

    sig = gsm.get_signal_quality()
    rssi = sig.get("rssi", 0)
    dbm = sig.get("dbm")
    level = sig.get("level", "?")
    dbm_str = f"({dbm} dBm)" if dbm else ""
    print(f"  Signal        : {color_signal(rssi)} RSSI={rssi} {dbm_str} → {level}")

    batt = gsm.get_battery()
    if batt.get("voltage_v", -1) > 0:
        pct = batt.get("percent", 0)
        volt = batt.get("voltage_v", 0)
        print(f"  Battery       : {YELLOW}{pct}% ({volt:.2f}V){RESET}")

    print()


def menu():
    print(f"""
{BOLD}Choose an option:{RESET}
  {CYAN}1{RESET} — Full status check
  {CYAN}2{RESET} — Check signal quality
  {CYAN}3{RESET} — Send SMS
  {CYAN}4{RESET} — List received SMS
  {CYAN}5{RESET} — Delete SMS
  {CYAN}6{RESET} — Make a voice call
  {CYAN}7{RESET} — Hang up call
  {CYAN}8{RESET} — Send USSD code
  {CYAN}9{RESET} — Get IMEI
  {CYAN}10{RESET} — Raw AT command
  {CYAN}0{RESET} — Exit
""")


def run_tester():
    clear()
    banner()

    # ── Configuration ─────────────────────────────────────
    print(f"{YELLOW}Serial port configuration:{RESET}")
    port = input(f"  Serial port [{DIM}/dev/serial0{RESET}]: ").strip() or "/dev/serial0"
    baud_input = input(f"  Baud rate   [{DIM}115200{RESET}]: ").strip()
    baudrate = int(baud_input) if baud_input.isdigit() else 115200

    config = SIM800LConfig(port=port, baudrate=baudrate)
    gsm = SIM800L(config)

    print(f"\n{YELLOW}Connecting to {port} @ {baudrate}...{RESET}")
    if not gsm.connect():
        print(f"{RED}✗ Failed to connect. Check wiring and port.{RESET}")
        sys.exit(1)

    print(f"{GREEN}✓ Connected!{RESET}")
    print_status(gsm)

    # ── Main Loop ─────────────────────────────────────────
    while True:
        menu()
        choice = input(f"{BOLD}→ {RESET}").strip()

        if choice == "0":
            print(f"\n{DIM}Disconnecting...{RESET}")
            gsm.disconnect()
            print(f"{GREEN}Goodbye!{RESET}\n")
            break

        elif choice == "1":
            print_status(gsm)

        elif choice == "2":
            sig = gsm.get_signal_quality()
            print(f"\n{CYAN}Signal Quality:{RESET}")
            print(f"  RSSI  : {sig.get('rssi')} / 31")
            print(f"  Level : {sig.get('level')}")
            dbm = sig.get('dbm')
            if dbm:
                print(f"  dBm   : {dbm} dBm")
            print(f"  Raw   : {DIM}{sig.get('raw')}{RESET}\n")

        elif choice == "3":
            number = input("  Recipient number (e.g. +639171234567): ").strip()
            message = input("  Message text: ").strip()
            if number and message:
                print(f"\n{YELLOW}Sending...{RESET}")
                success = gsm.send_sms(number, message)
                if success:
                    print(f"{GREEN}✓ SMS sent successfully!{RESET}")
                else:
                    print(f"{RED}✗ Failed to send SMS.{RESET}")
            else:
                print(f"{RED}Number and message cannot be empty.{RESET}")

        elif choice == "4":
            print(f"\n{YELLOW}Reading SMS inbox...{RESET}")
            messages = gsm.list_sms("ALL")
            if messages:
                for msg in messages:
                    print(f"\n  {CYAN}[#{msg['index']}]{RESET} {msg['status']} from {MAGENTA}{msg['sender']}{RESET}")
                    print(f"  Time   : {DIM}{msg['timestamp']}{RESET}")
                    print(f"  Body   : {msg['body']}")
            else:
                print(f"  {DIM}No messages found.{RESET}")
            print()

        elif choice == "5":
            idx_input = input("  Delete SMS index (number): ").strip()
            if idx_input.isdigit():
                if gsm.delete_sms(int(idx_input)):
                    print(f"{GREEN}✓ SMS #{idx_input} deleted.{RESET}")
                else:
                    print(f"{RED}✗ Failed to delete.{RESET}")

        elif choice == "6":
            number = input("  Number to call (e.g. +639171234567): ").strip()
            if number:
                print(f"\n{YELLOW}Dialing {number}...{RESET}")
                if gsm.dial(number):
                    print(f"{GREEN}✓ Call initiated. Use option 7 to hang up.{RESET}")
                else:
                    print(f"{RED}✗ Call failed.{RESET}")

        elif choice == "7":
            if gsm.hangup():
                print(f"{GREEN}✓ Call ended.{RESET}")
            else:
                print(f"{RED}✗ Hangup command failed.{RESET}")

        elif choice == "8":
            code = input("  USSD code (e.g. *143#): ").strip()
            if code:
                print(f"\n{YELLOW}Sending USSD...{RESET}")
                result = gsm.send_ussd(code)
                print(f"  Response: {MAGENTA}{result}{RESET}\n")

        elif choice == "9":
            imei = gsm.get_imei()
            print(f"\n  IMEI: {CYAN}{imei}{RESET}\n")

        elif choice == "10":
            cmd = input("  Enter raw AT command: ").strip()
            if cmd:
                delay_input = input(f"  Wait seconds [{DIM}1.0{RESET}]: ").strip()
                delay = float(delay_input) if delay_input else 1.0
                print(f"\n{YELLOW}Sending: {cmd}{RESET}")
                response = gsm.raw_command(cmd, delay=delay)
                print(f"{DIM}Response:{RESET}\n{response}\n")
        else:
            print(f"{RED}Invalid option.{RESET}")


if __name__ == "__main__":
    try:
        run_tester()
    except KeyboardInterrupt:
        print(f"\n\n{YELLOW}Interrupted.{RESET}\n")
