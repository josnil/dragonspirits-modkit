"""Isolated interpreter probe, also usable without the game installed."""
import sys
if sys.version_info < (3, 10) or sys.version_info.major != 3:
    sys.exit(1)
import ctypes, hashlib, json, subprocess, tempfile, zlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
root = tk.Tk()
root.withdraw()
ttk.Treeview(root)
assert tk.TkVersion >= 8.6
root.destroy()
