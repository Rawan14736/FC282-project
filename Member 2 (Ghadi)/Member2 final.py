import pyperclip
import time
import re

def accountNumber(text):
    text = text.strip()
    cleaned = text.replace(" ", "").replace("-", "")


    if re.fullmatch(r"0x[a-fA-F0-9]{40}", text):
        return "Looks like a wallet address"

    if re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", cleaned):
        return "Looks like an IBAN account number"

    if re.fullmatch(r"\d+([ -]\d+)*", text):
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return None
        if re.fullmatch(r"\d{8,20}", cleaned) and len(set(cleaned)) > 2:
            return "Looks like an account number"

    return None

old_board = pyperclip.paste()

while True:
    try:
        new_board = pyperclip.paste()
        if new_board != old_board:
            print("Clipboard changed")
            result = accountNumber(new_board)
            if result:
                print(result)
            old_board = new_board
        time.sleep(0.2)

    except KeyboardInterrupt:
        print("Stopped")
        break