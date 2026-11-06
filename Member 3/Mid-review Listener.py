import ctypes
import re
from threading import Event
import pyperclip
import pystray
from PIL import Image, ImageDraw
from ctypes import wintypes
import psutil


def accountNumber(new_board):
    cleaned = new_board.replace(" ", "").replace("-", "")
    if re.fullmatch(r"\d{8,20}", cleaned) or re.fullmatch(
        r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", cleaned
    ):
        return "Looks like an account number"



user32 = ctypes.windll.user32
user32.GetClipboardOwner.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetClipboardSequenceNumber.restype = wintypes.DWORD


def clipboard_owner_name(sequence):
    owner = user32.GetClipboardOwner()
    pid = wintypes.DWORD()
    if not owner or not user32.GetWindowThreadProcessId(owner, ctypes.byref(pid)):
        return "Unknown"
    try:
        name = psutil.Process(pid.value).name()
    except psutil.Error:
        return "Unknown"
    if not sequence or sequence != user32.GetClipboardSequenceNumber():
        return "Unknown"
    return name or "Unknown"


def show_warning(process_name=None):
    message = "Please check the account number before pasting."
    if process_name is not None:
        message += f"\nClipboard owner: {process_name}"
    ctypes.windll.user32.MessageBoxW(
        None,
        message,
        "Clipboard Warning",
        0x30,
    )


def create_icon(stop_requested):
    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((10, 8, 54, 60), radius=7, fill="navy")
    draw.rounded_rectangle((22, 3, 42, 15), radius=4, fill="skyblue")
    draw.line([(20, 35), (28, 43), (44, 25)], fill="white", width=5)

    def exit_app():
        stop_requested.set()

    menu = pystray.Menu(
        pystray.MenuItem("Test warning", lambda: show_warning()),
        pystray.MenuItem("Exit", exit_app),
    )

    return pystray.Icon("clipboard_listener", image, "Clipboard Listener", menu)


def main():
    stop_requested = Event()
    icon = create_icon(stop_requested)
    old_board = None
    icon.run_detached()

    try:
        while not stop_requested.is_set():
            try:
                sequence = user32.GetClipboardSequenceNumber()
                new_board = pyperclip.paste()
            except (pyperclip.PyperclipException, OSError):
                stop_requested.wait(1)
                continue

            if old_board is not None and new_board != old_board:
                print("Clipboard changed")
                result = accountNumber(new_board)
                if result:
                    print(result)
                    show_warning(clipboard_owner_name(sequence))

            old_board = new_board
            stop_requested.wait(1)

    except KeyboardInterrupt:
        pass
    finally:
        icon.stop()
        print("Stopped")


if __name__ == "__main__":
    main()
