import ctypes
import json
import re
import sys
import threading
from pathlib import Path
from threading import Event, Lock

import psutil
import pyperclip
import ollama
import pystray
from PIL import Image, ImageDraw
from ctypes import wintypes


# Keep the allowlist beside the script, or beside the packaged .exe.
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
ALLOWLIST_FILE = APP_DIR / "allowlist.json"

_allowlist_lock = Lock()
_allowlisted_apps = set()


def accountNumber(new_board):
    cleaned = new_board.replace(" ", "").replace("-", "")
    if re.fullmatch(r"\d{8,20}", cleaned) or re.fullmatch(
        r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", cleaned
    ):
        return "Looks like an account number"


# Windows clipboard/process attribution APIs.
user32 = ctypes.windll.user32
user32.GetClipboardOwner.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (
    wintypes.HWND,
    ctypes.POINTER(wintypes.DWORD),
)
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

    # Avoid attributing the clipboard change to a process if the clipboard
    # changed again while the owner information was being collected.
    if not sequence or sequence != user32.GetClipboardSequenceNumber():
        return "Unknown"

    return name or "Unknown"


def _normalise_process_name(process_name):
    return Path(str(process_name).strip()).name.casefold()


def load_allowlist():
    """Load trusted executable names from allowlist.json."""
    global _allowlisted_apps

    try:
        with ALLOWLIST_FILE.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            data = []

        cleaned = {
            _normalise_process_name(name)
            for name in data
            if isinstance(name, str) and name.strip()
        }
    except FileNotFoundError:
        cleaned = set()
    except (OSError, json.JSONDecodeError):
        cleaned = set()

    with _allowlist_lock:
        _allowlisted_apps = cleaned


def save_allowlist():
    """Persist the current trusted executable names."""
    with _allowlist_lock:
        names = sorted(_allowlisted_apps)

    temporary_file = ALLOWLIST_FILE.with_suffix(".tmp")
    with temporary_file.open("w", encoding="utf-8") as file:
        json.dump(names, file, indent=4)
    temporary_file.replace(ALLOWLIST_FILE)


def is_allowed(process_name):
    """Return True only when the process name is explicitly trusted."""
    if not process_name or process_name == "Unknown":
        return False

    name = _normalise_process_name(process_name)
    with _allowlist_lock:
        return name in _allowlisted_apps


def show_allowlist_window():
    """Open a small Tkinter window for managing trusted applications."""
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.title("Trusted Applications")
    root.geometry("420x360")
    root.resizable(False, False)

    tk.Label(
        root,
        text="Allowlist – Trusted Applications",
        font=("Segoe UI", 12, "bold"),
    ).pack(pady=(14, 4))

    tk.Label(
        root,
        text="Only add applications you trust. The executable name is used.",
        wraplength=380,
        justify="center",
    ).pack(pady=(0, 10))

    list_frame = tk.Frame(root)
    list_frame.pack(fill="both", expand=True, padx=18)

    scrollbar = tk.Scrollbar(list_frame)
    scrollbar.pack(side="right", fill="y")

    app_list = tk.Listbox(
        list_frame,
        height=9,
        selectmode=tk.SINGLE,
        yscrollcommand=scrollbar.set,
        font=("Segoe UI", 10),
    )
    app_list.pack(side="left", fill="both", expand=True)
    scrollbar.config(command=app_list.yview)

    def refresh_list():
        app_list.delete(0, tk.END)
        with _allowlist_lock:
            names = sorted(_allowlisted_apps)
        for name in names:
            app_list.insert(tk.END, name)

    def add_application():
        selected_path = filedialog.askopenfilename(
            title="Choose a trusted application",
            filetypes=[("Windows applications", "*.exe"), ("All files", "*.*")],
        )
        if not selected_path:
            return

        app_name = Path(selected_path).name
        with _allowlist_lock:
            _allowlisted_apps.add(_normalise_process_name(app_name))

        try:
            save_allowlist()
        except OSError as error:
            messagebox.showerror("Save error", f"Could not save the allowlist:\n{error}")
        refresh_list()

    def remove_application():
        selection = app_list.curselection()
        if not selection:
            messagebox.showinfo("Select an application", "Choose an application to remove.")
            return

        app_name = app_list.get(selection[0])
        with _allowlist_lock:
            _allowlisted_apps.discard(_normalise_process_name(app_name))

        try:
            save_allowlist()
        except OSError as error:
            messagebox.showerror("Save error", f"Could not save the allowlist:\n{error}")
        refresh_list()

    def close_window():
        root.destroy()

    buttons = tk.Frame(root)
    buttons.pack(fill="x", padx=18, pady=12)

    tk.Button(buttons, text="Add application", command=add_application).pack(
        side="left"
    )
    tk.Button(buttons, text="Remove selected", command=remove_application).pack(
        side="left", padx=7
    )
    tk.Button(buttons, text="Close", command=close_window).pack(side="right")

    refresh_list()
    root.mainloop()


def open_allowlist_window():
    # Run Tkinter separately so the clipboard-monitoring loop stays responsive.
    threading.Thread(target=show_allowlist_window, daemon=True).start()


def show_warning(process_name=None, copied_text=""):
    print("Generating AI warning, please wait...")

    if not process_name:
        process_name = "Unknown Process"

    # Optimized prompt for extreme speed
    prompt = f"Write a 2-sentence security warning for a user. The program '{process_name}' changed their clipboard to '{copied_text}'. Tell them what it is (IBAN/Account) and warn them not to paste it."

    try:
        response = ollama.chat(
            model='llama3',
            messages=[{'role': 'user', 'content': prompt}],
            keep_alive='1h',
            options={'num_predict': 50}  # Limit to ~50 words for speed
        )
        ai_message = response['message']['content']
    except Exception as e:
        ai_message = f"Warning: {process_name} changed the clipboard. Could not connect to AI. Please check the number before pasting."
        print(f"AI Error: {e}")

    # Tkinter popup to force it to the front
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    root.update()
    messagebox.showwarning("ClipGuard AI Warning", ai_message, parent=root)
    root.destroy()


def create_icon(stop_requested):
    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((10, 8, 54, 60), radius=7, fill="navy")
    draw.rounded_rectangle((22, 3, 42, 15), radius=4, fill="skyblue")
    draw.line([(20, 35), (28, 43), (44, 25)], fill="white", width=5)

    def exit_app(icon, item):
        # The main loop notices this event and performs the actual shutdown.
        stop_requested.set()

    menu = pystray.Menu(
        pystray.MenuItem(
            "Test warning",
            lambda icon, item: threading.Thread(
                target=show_warning,
                daemon=True
            ).start()
        ),
        pystray.MenuItem("Manage allowlist", lambda icon, item: open_allowlist_window()),
        pystray.MenuItem("Exit", exit_app),
    )

    return pystray.Icon("clipboard_listener", image, "Clipboard Listener", menu)


def main():
    print("--- APP STARTING ---")
    stop_requested = Event()

    # 1. Load allowlist first
    load_allowlist()

    # 2. Create the icon
    icon = create_icon(stop_requested)

    # 3. Start the AI background keeper
    def keep_ai_awake():
        print("Warming up AI...")
        import time
        while not stop_requested.is_set():
            try:
                ollama.chat(model='llama3', messages=[{'role': 'user', 'content': 'hi'}], keep_alive='1h')
                print("AI is ready!")
            except Exception as e:
                print(f"AI Warmup Error: {e}")
                # If it fails, wait 10 seconds before trying again
            time.sleep(10)

    import threading
    threading.Thread(target=keep_ai_awake, daemon=True).start()

    # 4. Start the tray icon
    print("Starting Tray Icon...")
    icon.run_detached()
    print("Tray Icon is running.")

    old_board = None
    last_warning_time = 0

    try:
        while not stop_requested.is_set():
            try:
                sequence = user32.GetClipboardSequenceNumber()
                new_board = pyperclip.paste()
            except (pyperclip.PyperclipException, OSError):
                stop_requested.wait(1)
                continue

            if new_board and old_board is not None and new_board != old_board:
                print("Clipboard changed")
                result = accountNumber(new_board)

                if result:
                    print(result)
                    process_name = clipboard_owner_name(sequence)

                    if is_allowed(process_name):
                        print(f"Trusted application: {process_name} – warning skipped")
                    else:
                        import time
                        current_time = time.time()

                        if current_time - last_warning_time > 30:
                            show_warning(process_name, new_board)
                            last_warning_time = current_time
                        else:
                            print("Cooldown active: Skipping duplicate warning.")

            if new_board:
                old_board = new_board

            stop_requested.wait(1)

    except KeyboardInterrupt:
        pass
    finally:
        stop_requested.set()
        icon.stop()
        print("Stopped")


if __name__ == "__main__":
    main()




