"""Windows yazdirma katmani (WinSpool + GDI).

Tarayici veya PDF ara katmani yoktur: etiket, yazicinin kendi DPI'sinda
1:1 fiziksel olcude cizilip dogrudan yaziciya gonderilir. Boylece ciktida
baslik, tarih, URL veya sayfa kenar boslugu olusmaz.

GDI cagrilari ctypes ile yapilir; boylece MFC calisma zamani (win32ui)
gerekmez ve uygulama tasinabilir kalir.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable

from PIL import Image, ImageWin

import win32con
import win32gui
import win32print

MM_PER_INCH = 25.4
DMPAPER_USER = 256

_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


class _DOCINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_int),
        ("lpszDocName", wintypes.LPCWSTR),
        ("lpszOutput", wintypes.LPCWSTR),
        ("lpszDatatype", wintypes.LPCWSTR),
        ("fwType", wintypes.DWORD),
    ]


_gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
_gdi32.GetDeviceCaps.restype = ctypes.c_int
_gdi32.StartDocW.argtypes = [wintypes.HDC, ctypes.POINTER(_DOCINFO)]
_gdi32.StartDocW.restype = ctypes.c_int
_gdi32.StartPage.argtypes = [wintypes.HDC]
_gdi32.StartPage.restype = ctypes.c_int
_gdi32.EndPage.argtypes = [wintypes.HDC]
_gdi32.EndPage.restype = ctypes.c_int
_gdi32.EndDoc.argtypes = [wintypes.HDC]
_gdi32.EndDoc.restype = ctypes.c_int
_gdi32.AbortDoc.argtypes = [wintypes.HDC]
_gdi32.AbortDoc.restype = ctypes.c_int
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.DeleteDC.restype = wintypes.BOOL


@dataclass
class PrintOptions:
    copies: int = 1
    set_custom_paper: bool = True


def list_printers() -> list[str]:
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags, None, 1)]


def default_printer() -> str:
    try:
        return win32print.GetDefaultPrinter()
    except Exception:  # tanimli varsayilan yazici yoksa
        return ""


_user_devmodes: dict[str, object] = {}

# Yazici penceresinden secilen ve oturumlar arasi saklanabilen DEVMODE alanlari.
_PERSISTED_FIELDS: dict[str, int] = {
    name: getattr(win32con, flag)
    for name, flag in (
        ("Orientation", "DM_ORIENTATION"),
        ("PaperSize", "DM_PAPERSIZE"),
        ("PaperWidth", "DM_PAPERWIDTH"),
        ("PaperLength", "DM_PAPERLENGTH"),
        ("Scale", "DM_SCALE"),
        ("Copies", "DM_COPIES"),
        ("DefaultSource", "DM_DEFAULTSOURCE"),
        ("PrintQuality", "DM_PRINTQUALITY"),
        ("YResolution", "DM_YRESOLUTION"),
        ("Color", "DM_COLOR"),
        ("Duplex", "DM_DUPLEX"),
        ("MediaType", "DM_MEDIATYPE"),
    )
    if hasattr(win32con, flag)
}


def _open_printer(printer_name: str):
    """Yaziciyi acar; tam yetki verilmezse okuma yetkisiyle devam eder."""
    try:
        return win32print.OpenPrinter(
            printer_name,
            {"DesiredAccess": win32print.PRINTER_ALL_ACCESS},
        )
    except Exception:
        return win32print.OpenPrinter(printer_name)


def _current_devmode(printer_name: str):
    devmode = _user_devmodes.get(printer_name)
    if devmode is not None:
        return devmode
    handle = _open_printer(printer_name)
    try:
        return win32print.GetPrinter(handle, 2)["pDevMode"]
    finally:
        win32print.ClosePrinter(handle)


def _devmode_copy(printer_name: str):
    """Kullanicinin secimlerini tasiyan, uzerinde oynanabilir yeni DEVMODE.

    Saklanan DEVMODE dogrudan degistirilirse kullanicinin yazici
    penceresindeki secimleri her baskida bozulur; bu yuzden surucuden yeni
    bir tampon alinip kullanici ayarlari onun uzerine islenir.
    """
    handle = _open_printer(printer_name)
    try:
        devmode = win32print.GetPrinter(handle, 2)["pDevMode"]
        user_devmode = _user_devmodes.get(printer_name)
        if devmode is not None and user_devmode is not None:
            win32print.DocumentProperties(
                0, handle, printer_name, devmode, user_devmode,
                win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER,
            )
        return devmode
    finally:
        win32print.ClosePrinter(handle)


def open_printer_settings(printer_name: str, hwnd: int = 0) -> None:
    """Yazicinin standart Windows ozellikler penceresini acar.

    Kullanicinin penceredeki secimleri sonraki yazdirmalarda kullanilmak
    uzere saklanir.
    """
    devmode = _current_devmode(printer_name)
    if devmode is None:
        raise RuntimeError(f"Yazici ayarlari okunamadi: {printer_name}")
    handle = _open_printer(printer_name)
    try:
        result = win32print.DocumentProperties(
            hwnd, handle, printer_name, devmode, devmode,
            win32con.DM_IN_BUFFER
            | win32con.DM_IN_PROMPT
            | win32con.DM_OUT_BUFFER,
        )
    finally:
        win32print.ClosePrinter(handle)
    if result == win32con.IDOK:
        _user_devmodes[printer_name] = devmode


def export_settings(printer_name: str) -> dict[str, int]:
    """Kullanicinin sectigi yazici ayarlarini saklanabilir hale getirir."""
    devmode = _user_devmodes.get(printer_name)
    if devmode is None:
        return {}
    values: dict[str, int] = {}
    for name, flag in _PERSISTED_FIELDS.items():
        if not devmode.Fields & flag:
            continue
        try:
            values[name] = int(getattr(devmode, name))
        except Exception:
            pass
    return values


def restore_settings(printer_name: str, values: dict[str, int]) -> None:
    """Onceki oturumda secilen yazici ayarlarini geri yukler."""
    if not values:
        return
    handle = _open_printer(printer_name)
    try:
        devmode = win32print.GetPrinter(handle, 2)["pDevMode"]
    except Exception:
        return
    finally:
        win32print.ClosePrinter(handle)
    if devmode is None:
        return
    applied = False
    for name, flag in _PERSISTED_FIELDS.items():
        if name not in values:
            continue
        try:
            setattr(devmode, name, int(values[name]))
        except Exception:
            continue
        devmode.Fields |= flag
        applied = True
    if applied:
        _user_devmodes[printer_name] = devmode


def _devmode_for(printer_name: str, width_mm: float, height_mm: float):
    """Yaziciya ozel kagit olcusunu (0.1 mm birimiyle) bildiren DEVMODE.

    Kullanici yazici penceresinden kendi kagit/yon secimini yaptiysa o secim
    korunur; ozel olcu yalnizca kullanici bir sey secmediginde uygulanir.
    """
    devmode = _devmode_copy(printer_name)
    if devmode is None:
        return None
    if printer_name in _user_devmodes:
        return devmode
    devmode.PaperSize = DMPAPER_USER
    devmode.PaperWidth = int(round(width_mm * 10))
    devmode.PaperLength = int(round(height_mm * 10))
    devmode.Fields |= (
        win32con.DM_PAPERSIZE
        | win32con.DM_PAPERWIDTH
        | win32con.DM_PAPERLENGTH
    )
    devmode.Orientation = win32con.DMORIENT_PORTRAIT
    devmode.Fields |= win32con.DM_ORIENTATION
    return devmode


def _create_dc(printer_name: str, width_mm: float, height_mm: float, custom_paper: bool) -> int:
    try:
        devmode = (
            _devmode_for(printer_name, width_mm, height_mm)
            if custom_paper
            else _devmode_copy(printer_name)
        )
        if devmode is not None:
            return win32gui.CreateDC("WINSPOOL", printer_name, devmode)
    except Exception:
        pass  # surucu ozel kagidi reddederse varsayilan ayarla devam et
    return win32gui.CreateDC("WINSPOOL", printer_name, None)


def printer_dpi(printer_name: str) -> tuple[int, int]:
    hdc = win32gui.CreateDC("WINSPOOL", printer_name, None)
    try:
        return (
            _gdi32.GetDeviceCaps(hdc, win32con.LOGPIXELSX),
            _gdi32.GetDeviceCaps(hdc, win32con.LOGPIXELSY),
        )
    finally:
        _gdi32.DeleteDC(hdc)


def print_label(
    printer_name: str,
    render_at_dpi: Callable[[int], Image.Image],
    width_mm: float,
    height_mm: float,
    options: PrintOptions | None = None,
) -> None:
    """Etiketi yazicinin cozunurlugunde olusturup 1:1 olcekte basar."""
    options = options or PrintOptions()
    if not printer_name:
        raise RuntimeError("Yazici secilmedi.")

    hdc = _create_dc(printer_name, width_mm, height_mm, options.set_custom_paper)
    if not hdc:
        raise RuntimeError(f"Yazici acilamadi: {printer_name}")
    try:
        dpi_x = _gdi32.GetDeviceCaps(hdc, win32con.LOGPIXELSX) or 300
        dpi_y = _gdi32.GetDeviceCaps(hdc, win32con.LOGPIXELSY) or dpi_x

        image = render_at_dpi(dpi_x).convert("RGB")
        target_w = max(int(round(width_mm / MM_PER_INCH * dpi_x)), 1)
        target_h = max(int(round(height_mm / MM_PER_INCH * dpi_y)), 1)

        doc = _DOCINFO(
            cbSize=ctypes.sizeof(_DOCINFO),
            lpszDocName="Barkod Etiket",
            lpszOutput=None,
            lpszDatatype=None,
            fwType=0,
        )
        if _gdi32.StartDocW(hdc, ctypes.byref(doc)) <= 0:
            raise RuntimeError("Yazdirma isi baslatilamadi (StartDoc).")
        try:
            dib = ImageWin.Dib(image)
            for _ in range(max(options.copies, 1)):
                if _gdi32.StartPage(hdc) <= 0:
                    raise RuntimeError("Sayfa baslatilamadi (StartPage).")
                dib.draw(hdc, (0, 0, target_w, target_h))
                if _gdi32.EndPage(hdc) <= 0:
                    raise RuntimeError("Sayfa sonlandirilamadi (EndPage).")
        except Exception:
            _gdi32.AbortDoc(hdc)
            raise
        else:
            _gdi32.EndDoc(hdc)
    finally:
        _gdi32.DeleteDC(hdc)
