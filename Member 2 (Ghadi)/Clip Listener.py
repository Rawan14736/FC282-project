import pyperclip
import time
import re

def accountNumber (new_board):
    cleaned = new_board.replace(" ", "").replace("-", "")
    if re.fullmatch(r"\d{8,20}", cleaned) or re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", cleaned):
        return "Looks like an account number"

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
        time.sleep(1)

    except KeyboardInterrupt:
        print("Stopped")
        break
        
