"""Barkod Etiket - 2.9 x 1.4 cm Code 128 etiket yazdirma uygulamasi.

Calistirma:  python app.py
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk

from PIL import ImageTk

import label as label_mod
from label import LabelSettings

try:
    import winprint
except ImportError:  # Windows disi ortamda arayuz yine de acilabilsin
    winprint = None  # type: ignore[assignment]

APP_NAME = "Barkod Etiket"
PREVIEW_SCALE = 14  # onizlemede 1 mm = 14 ekran pikseli
PREVIEW_DPI = int(round(PREVIEW_SCALE * label_mod.MM_PER_INCH))

BG = "#f4f6fa"
CARD = "#ffffff"
ACCENT = "#2563eb"
TEXT = "#111827"
MUTED = "#6b7280"


@dataclass
class Adjust:
    """Bir ayar alani icin buyut/kucult sinirlari."""

    field: str
    caption: str
    step: float
    minimum: float
    maximum: float
    unit: str = "mm"


ADJUSTMENTS = (
    Adjust("group_text_mm", "Grup No yazi boyutu", 0.1, 1.2, 4.0),
    Adjust("barcode_height_mm", "Barkod yuksekligi", 0.2, 2.0, 9.0),
    Adjust("ref_text_mm", "Referans No yazi boyutu", 0.1, 1.2, 4.0),
    Adjust("gap_top_mm", "Ust bosluk", 0.1, 0.0, 2.0),
    Adjust("gap_bottom_mm", "Alt bosluk", 0.1, 0.0, 2.0),
)


def settings_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "BarkodEtiket")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "ayarlar.json")


def load_state() -> dict:
    try:
        with open(settings_path(), "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    try:
        with open(settings_path(), "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
    except OSError:
        pass


class BarkodApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.configure(bg=BG)
        self.resizable(False, False)

        state = load_state()
        self.settings = LabelSettings.from_dict(state.get("etiket", {}))
        self.copies = tk.IntVar(value=int(state.get("adet", 1)))
        self.custom_paper = tk.BooleanVar(value=bool(state.get("ozel_kagit", True)))
        self.offset_x = tk.DoubleVar(value=float(state.get("kaydir_x_mm", 0.0)))
        self.offset_y = tk.DoubleVar(value=float(state.get("kaydir_y_mm", 0.0)))
        self.group_var = tk.StringVar(value=state.get("grup_no", "132132dfaf"))
        self.ref_var = tk.StringVar(value=state.get("referans_no", "RFXD-DSAFDSA-DSAFDSA"))
        self.printer_var = tk.StringVar()
        self.status_var = tk.StringVar(value="")

        self._build_styles()
        self._build_ui()
        self._load_printers(state.get("yazici", ""))

        self.group_var.trace_add("write", lambda *_: self.refresh_preview())
        self.ref_var.trace_add("write", lambda *_: self.refresh_preview())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.refresh_preview()

    # ------------------------------------------------------------------ UI
    def _build_styles(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        base_font = ("Segoe UI", 9)
        style.configure(".", background=BG, foreground=TEXT, font=base_font)
        style.configure("Card.TFrame", background=CARD, relief="flat")
        style.configure("Card.TLabel", background=CARD, foreground=TEXT)
        style.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 8))
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Segoe UI Semibold", 13))
        style.configure("Sub.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 8))
        style.configure("Field.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 8))
        style.configure("Value.TLabel", background=CARD, foreground=TEXT, font=("Consolas", 9))
        style.configure("Accent.TButton", font=("Segoe UI Semibold", 10), padding=(10, 7))
        style.configure("Tiny.TButton", width=3, padding=(0, 0))
        style.configure("TCheckbutton", background=CARD)

    def _card(self, parent: tk.Widget, **grid) -> ttk.Frame:
        frame = ttk.Frame(parent, style="Card.TFrame", padding=10)
        frame.grid(sticky="nsew", **grid)
        return frame

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.grid(row=0, column=0, sticky="nsew")
        root.configure(style="TFrame")

        ttk.Label(root, text="Barkod Etiket", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(root, text="Code 128  |  2.9 x 1.4 cm", style="Sub.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )

        # --- sol sutun: girisler + boyut kontrolleri
        left = ttk.Frame(root)
        left.grid(row=2, column=0, sticky="nsew", padx=(0, 12))

        inputs = self._card(left, row=0, column=0)
        ttk.Label(inputs, text="GRUP NO", style="Field.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Entry(inputs, textvariable=self.group_var, width=30).grid(
            row=1, column=0, sticky="ew", pady=(2, 8)
        )
        ttk.Label(inputs, text="REFERANS NO (barkod icerigi)", style="Field.TLabel").grid(
            row=2, column=0, sticky="w"
        )
        ttk.Entry(inputs, textvariable=self.ref_var, width=30).grid(
            row=3, column=0, sticky="ew", pady=(2, 0)
        )
        inputs.columnconfigure(0, weight=1)

        controls = self._card(left, row=1, column=0, pady=(10, 0))
        ttk.Label(controls, text="BOYUT AYARLARI", style="Field.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        self.value_labels: dict[str, ttk.Label] = {}
        for row, adjust in enumerate(ADJUSTMENTS, start=1):
            ttk.Label(controls, text=adjust.caption, style="Card.TLabel").grid(
                row=row, column=0, sticky="w", pady=1
            )
            value = ttk.Label(controls, text="", style="Value.TLabel", width=7, anchor="e")
            value.grid(row=row, column=1, padx=(8, 6))
            self.value_labels[adjust.field] = value
            ttk.Button(
                controls, text="\u2212", style="Tiny.TButton",
                command=lambda a=adjust: self._bump(a, -1),
            ).grid(row=row, column=2)
            ttk.Button(
                controls, text="+", style="Tiny.TButton",
                command=lambda a=adjust: self._bump(a, +1),
            ).grid(row=row, column=3, padx=(2, 0))
        ttk.Button(controls, text="Varsayilana don", command=self._reset).grid(
            row=len(ADJUSTMENTS) + 1, column=0, columnspan=4, sticky="ew", pady=(8, 0)
        )
        controls.columnconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)

        # --- sag sutun: onizleme + yazdirma
        right = ttk.Frame(root)
        right.grid(row=2, column=1, sticky="nsew")

        preview_card = self._card(right, row=0, column=0)
        ttk.Label(preview_card, text="ONIZLEME (gercek olcu 29 x 14 mm)", style="Field.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        canvas_w = int(label_mod.LABEL_WIDTH_MM * PREVIEW_SCALE)
        canvas_h = int(label_mod.LABEL_HEIGHT_MM * PREVIEW_SCALE)
        self.canvas = tk.Canvas(
            preview_card, width=canvas_w, height=canvas_h,
            bg="white", highlightthickness=1, highlightbackground="#d1d5db",
        )
        self.canvas.grid(row=1, column=0, pady=(6, 4))
        self.warning_label = ttk.Label(
            preview_card, textvariable=self.status_var, style="Muted.TLabel",
            wraplength=canvas_w, justify="left",
        )
        self.warning_label.grid(row=2, column=0, sticky="w")

        print_card = self._card(right, row=1, column=0, pady=(10, 0))
        ttk.Label(print_card, text="YAZICI", style="Field.TLabel").grid(row=0, column=0, sticky="w")
        self.printer_box = ttk.Combobox(
            print_card, textvariable=self.printer_var, state="readonly", width=32
        )
        self.printer_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 6))
        ttk.Button(print_card, text="Yazici ayarlari", command=self._printer_settings).grid(
            row=2, column=0, sticky="w"
        )
        adet = ttk.Frame(print_card, style="Card.TFrame")
        adet.grid(row=2, column=1, sticky="e")
        ttk.Label(adet, text="Adet", style="Card.TLabel").pack(side="left", padx=(0, 4))
        ttk.Spinbox(adet, from_=1, to=99, width=4, textvariable=self.copies).pack(side="left")
        ttk.Checkbutton(
            print_card, text="Etiket olcusunu yaziciya bildir (ozel kagit)",
            variable=self.custom_paper,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        nudge = ttk.Frame(print_card, style="Card.TFrame")
        nudge.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(nudge, text="Kaydirma X/Y (mm)", style="Card.TLabel").pack(side="left")
        ttk.Spinbox(nudge, from_=-10, to=10, increment=0.5, width=5,
                    textvariable=self.offset_x).pack(side="left", padx=(6, 3))
        ttk.Spinbox(nudge, from_=-10, to=10, increment=0.5, width=5,
                    textvariable=self.offset_y).pack(side="left")

        ttk.Button(print_card, text="Yazdir", style="Accent.TButton", command=self.print_label).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0)
        )
        print_card.columnconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        self.bind("<Control-p>", lambda _e: self.print_label())
        self.bind("<Return>", lambda _e: self.print_label())

    # ------------------------------------------------------------- davranis
    def _load_printers(self, preferred: str) -> None:
        if winprint is None:
            self.printer_box.configure(values=[], state="disabled")
            return
        printers = winprint.list_printers()
        self.printer_box.configure(values=printers)
        chosen = preferred if preferred in printers else winprint.default_printer()
        if chosen not in printers and printers:
            chosen = printers[0]
        self.printer_var.set(chosen or "")
        self._refresh_printer_dpi()
        self.printer_box.bind("<<ComboboxSelected>>", lambda _e: self._on_printer_change())

    def _on_printer_change(self) -> None:
        self._refresh_printer_dpi()
        self.refresh_preview()

    def _refresh_printer_dpi(self) -> None:
        """Uyarilari gercek yazici cozunurluguyle hesaplayabilmek icin DPI'yi al."""
        self.printer_dpi = 0
        if winprint is None or not self.printer_var.get():
            return
        try:
            self.printer_dpi = winprint.printer_dpi(self.printer_var.get())[0]
        except Exception:
            self.printer_dpi = 0

    def _bump(self, adjust: Adjust, direction: int) -> None:
        current = float(getattr(self.settings, adjust.field))
        new_value = round(current + direction * adjust.step, 2)
        new_value = min(max(new_value, adjust.minimum), adjust.maximum)
        setattr(self.settings, adjust.field, new_value)
        self.refresh_preview()

    def _reset(self) -> None:
        self.settings = LabelSettings()
        self.refresh_preview()

    def _printer_settings(self) -> None:
        if winprint is None or not self.printer_var.get():
            return
        try:
            winprint.open_printer_settings(self.printer_var.get(), self.winfo_id())
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Yazici ayarlari acilamadi:\n{exc}")

    def refresh_preview(self) -> None:
        for adjust in ADJUSTMENTS:
            value = getattr(self.settings, adjust.field)
            self.value_labels[adjust.field].configure(text=f"{value:.1f} {adjust.unit}")

        result = label_mod.render(
            self.group_var.get(), self.ref_var.get(), self.settings, PREVIEW_DPI
        )
        self._photo = ImageTk.PhotoImage(result.image)
        self.canvas.configure(width=result.image.width, height=result.image.height)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)

        warnings = list(result.warnings)
        dpi = getattr(self, "printer_dpi", 0)
        if dpi:
            printed = label_mod.render(
                self.group_var.get(), self.ref_var.get(), self.settings, dpi
            )
            for text in printed.warnings:
                if text not in warnings:
                    warnings.append(text)
        self.status_var.set(" ".join(warnings))

    def print_label(self) -> None:
        if winprint is None:
            messagebox.showerror(APP_NAME, "Yazdirma yalnizca Windows uzerinde calisir.")
            return
        if not self.ref_var.get().strip():
            messagebox.showwarning(APP_NAME, "Referans No bos olamaz.")
            return
        printer = self.printer_var.get()
        if not printer:
            messagebox.showwarning(APP_NAME, "Once bir yazici secin.")
            return

        def render_at(dpi: int):
            return label_mod.render(
                self.group_var.get(), self.ref_var.get(), self.settings, dpi
            ).image

        try:
            winprint.print_label(
                printer,
                render_at,
                self.settings.width_mm,
                self.settings.height_mm,
                winprint.PrintOptions(
                    copies=max(1, int(self.copies.get() or 1)),
                    offset_x_mm=float(self.offset_x.get() or 0),
                    offset_y_mm=float(self.offset_y.get() or 0),
                    set_custom_paper=bool(self.custom_paper.get()),
                ),
            )
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Yazdirma basarisiz:\n{exc}")
            return
        self.status_var.set(f"Yazdirma gonderildi: {printer}")

    def _on_close(self) -> None:
        save_state(
            {
                "etiket": self.settings.as_dict(),
                "grup_no": self.group_var.get(),
                "referans_no": self.ref_var.get(),
                "yazici": self.printer_var.get(),
                "adet": int(self.copies.get() or 1),
                "ozel_kagit": bool(self.custom_paper.get()),
                "kaydir_x_mm": float(self.offset_x.get() or 0),
                "kaydir_y_mm": float(self.offset_y.get() or 0),
            }
        )
        self.destroy()


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    BarkodApp().mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
