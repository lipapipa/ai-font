"""Explicit paste actions for Tk Text and ttk.Entry, including Windows RU layout."""
import tkinter as tk
from tkinter import ttk


def paste(widget, *, session_id=False):
    try:
        text = widget.clipboard_get()
    except tk.TclError:
        widget.bell()
        return "break"
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if session_id:
        text = text.strip()
    if not text:
        return "break"
    widget.focus_set()
    if session_id:
        # The ID is one token. Replace any previous session, including on button clicks.
        widget.delete(0, "end")
        widget.insert(0, text)
        widget.icursor("end")
    else:
        if widget.tag_ranges("sel"):
            widget.mark_set("insert", "sel.first")
            widget.delete("sel.first", "sel.last")
        widget.insert("insert", text)
        widget.see("insert")
    return "break"


def attach(widget, parent, *, session_id=False):
    def insert(event=None):
        return paste(widget, session_id=session_id)

    def key(event):
        if (event.keysym.lower() in ("v", "cyrillic_em", "м") or
                (widget.tk.call("tk", "windowingsystem") == "win32" and event.keycode == 86)):
            return insert()

    menu = tk.Menu(widget, tearoff=False)
    menu.add_command(label="Вставить", accelerator="Ctrl+V", command=insert)
    menu.add_command(label="Копировать", command=lambda: widget.event_generate("<<Copy>>"))
    menu.add_command(label="Вырезать", command=lambda: widget.event_generate("<<Cut>>"))

    def popup(event):
        widget.focus_set()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    widget.bind("<Control-KeyPress>", key)
    widget.bind("<<Paste>>", insert)
    widget.bind("<Shift-Insert>", insert)
    widget.bind("<Button-3>", popup)
    return ttk.Button(parent, text="Вставить", command=insert)
