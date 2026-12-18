"""Basit, yumuşak tooltip bileşeni (CTk'de yerleşik yok)."""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk


class Tooltip:
    """Bir widget'ın üzerine gelince küçük bir açıklama balonu gösterir."""

    _open: "Tooltip | None" = None

    def __init__(self, widget, text: str, delay: int = 450,
                 bg="#232834", fg="#e6e9f0", wrap: int = 260):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.bg = bg
        self.fg = fg
        self.wrap = wrap
        self._after = None
        self._tip = None
        self._bind_all(widget)

    def _bind_all(self, widget, depth=0):
        """Enter/Leave bağla; bazı CTk bileşenleri (SegmentedButton) bind
        desteklemez, o durumda alt bileşenlere bağlan."""
        try:
            widget.bind("<Enter>", self._schedule, add="+")
            widget.bind("<Leave>", self._hide, add="+")
            widget.bind("<ButtonPress>", self._hide, add="+")
        except (NotImplementedError, Exception):
            if depth < 2:
                for ch in widget.winfo_children():
                    self._bind_all(ch, depth + 1)

    def _schedule(self, _=None):
        self._cancel()
        self._after = self.widget.after(self.delay, self._show)

    def _show(self):
        if self._tip or not self.text:
            return
        if Tooltip._open is not None:
            Tooltip._open._hide()
        Tooltip._open = self
        try:
            x = self.widget.winfo_rootx() + 16
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        except Exception:
            return
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x}+{y}")
        self._tip.configure(bg=self.bg)
        frame = tk.Frame(self._tip, bg=self.bg, highlightthickness=1,
                         highlightbackground="#323948")
        frame.pack()
        lbl = ctk.CTkLabel(frame, text=self.text, text_color=self.fg,
                           fg_color=self.bg, justify="left", wraplength=self.wrap,
                           font=ctk.CTkFont(size=11))
        lbl.pack(padx=10, pady=6)

    def _hide(self, _=None):
        self._cancel()
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None
        if Tooltip._open is self:
            Tooltip._open = None

    def _cancel(self):
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except Exception:
                pass
            self._after = None


def add_tip(widget, text: str, **kw) -> Tooltip:
    return Tooltip(widget, text, **kw)
