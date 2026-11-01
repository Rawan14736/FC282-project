import tkinter as tk
from tkinter import messagebox

# Creating a popup message
root = tk.Tk()
root.withdraw() # Hiding the main window
messagebox.showinfo("Clipboard guard", "Hello world! The installer worked.")
