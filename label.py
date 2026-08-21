"""2.9 x 1.4 cm barkod etiketinin cizimi (Pillow ile, istenen DPI'da).

Etiket duzeni:
    ust    : "Grup No : <deger>"
    orta   : Code 128 barkod (icerik = Referans No)
    alt    : "<Referans No>"
"""

from __future__ import annotations

import os
from dataclasses import dataclass, asdict, field

from PIL import Image, ImageDraw, ImageFont

import code128

MM_PER_INCH = 25.4

LABEL_WIDTH_MM = 29.0
LABEL_HEIGHT_MM = 14.0

_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
)


@dataclass
class LabelSettings:
    """Etiket olcu ayarlari (tumu milimetre cinsinden)."""

    width_mm: float = LABEL_WIDTH_MM
    height_mm: float = LABEL_HEIGHT_MM
    margin_mm: float = 0.5
    quiet_zone_mm: float = 1.0
    group_text_mm: float = 2.4
    ref_text_mm: float = 2.4
    barcode_height_mm: float = 5.6
    gap_top_mm: float = 0.4
    gap_bottom_mm: float = 0.4
    group_prefix: str = "Grup No : "
    show_ref_text: bool = True

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "LabelSettings":
        allowed = {f for f in cls().as_dict()}
        return cls(**{k: v for k, v in data.items() if k in allowed})


@dataclass
class RenderResult:
    image: Image.Image
    warnings: list[str] = field(default_factory=list)
    module_px: int = 0


def _load_font(size_px: int) -> ImageFont.FreeTypeFont:
    size_px = max(size_px, 1)
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size_px)
            except OSError:
                continue
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size_px)
    except OSError:
        return ImageFont.load_default()


def _text_size(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int]:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left, bottom - top


def _fit_font(draw: ImageDraw.ImageDraw, text: str, target_px: int, max_width: int):
    """Metni max_width'e sigdiran en buyuk (target_px'i asmayan) fontu dondurur.

    Ikinci deger, kucultmenin belirgin oldugunu (istenen boyutun %85'inin
    altina inildigini) bildirir.
    """
    target = max(int(target_px), 4)
    size = target
    while size > 4:
        font = _load_font(size)
        width, _ = _text_size(draw, text, font)
        if width <= max_width:
            return font, size < target * 0.85
        size -= 1
    return _load_font(4), True


def render(group_no: str, ref_no: str, settings: LabelSettings, dpi: int) -> RenderResult:
    """Etiketi verilen DPI'da 1:1 fiziksel olcude cizer."""
    warnings: list[str] = []
    px = dpi / MM_PER_INCH

    width = max(int(round(settings.width_mm * px)), 8)
    height = max(int(round(settings.height_mm * px)), 8)
    margin = int(round(settings.margin_mm * px))
    usable_width = max(width - 2 * margin, 1)

    image = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(image)

    group_text = f"{settings.group_prefix}{group_no}".strip()
    ref_text = ref_no.strip()

    group_font, group_shrunk = _fit_font(
        draw, group_text or " ", int(round(settings.group_text_mm * px)), usable_width
    )
    if group_shrunk:
        warnings.append("Grup No sigmasi icin otomatik kucultuldu.")

    ref_font = None
    ref_h = 0
    if settings.show_ref_text and ref_text:
        ref_font, ref_shrunk = _fit_font(
            draw, ref_text, int(round(settings.ref_text_mm * px)), usable_width
        )
        if ref_shrunk:
            warnings.append("Referans No sigmasi icin otomatik kucultuldu.")
        _, ref_h = _text_size(draw, ref_text, ref_font)

    group_h = _text_size(draw, group_text, group_font)[1] if group_text else 0

    # --- barkod modulleri ---
    bars: list[tuple[int, int]] = []
    total_modules = 0
    module_px = 0
    if ref_text:
        try:
            bars = code128.modules(ref_text)
            total_modules = len(code128.encode(ref_text))
        except code128.Code128Error as exc:
            warnings.append(str(exc))
            bars = []

    quiet_px = int(round(settings.quiet_zone_mm * px))
    bar_area = max(width - 2 * quiet_px, 1)
    module_width = 0.0
    if total_modules:
        module_px = bar_area // total_modules
        module_width = float(module_px)
        if module_px < 1:
            # Cozunurluk yetmiyor: etiketi tasirmamak icin kesirli modul genisligi
            module_width = width / total_modules
            max_chars = max(int((bar_area - 13) / 11) - 3, 1)
            warnings.append(
                f"Referans No cok uzun: bu cozunurlukte barkod okunamayabilir "
                f"(onerilen en fazla {max_chars} karakter)."
            )
        elif bar_area - total_modules * module_px < quiet_px:
            warnings.append(
                "Sessiz alan (quiet zone) daraldi: okunabilirlik icin daha kisa "
                "Referans No onerilir."
            )

    barcode_h = int(round(settings.barcode_height_mm * px))
    gap_top = int(round(settings.gap_top_mm * px))
    gap_bottom = int(round(settings.gap_bottom_mm * px))

    content_h = group_h + gap_top + barcode_h + gap_bottom + ref_h
    available = height - 2 * margin
    if content_h > available:
        # once barkod yuksekligini kis, gerekirse bosluklari sifirla
        fazla = content_h - available
        kisilti = min(fazla, max(barcode_h - int(round(1.5 * px)), 0))
        barcode_h -= kisilti
        fazla -= kisilti
        if fazla > 0:
            azalt = min(fazla, gap_top + gap_bottom)
            gap_top = max(gap_top - azalt // 2, 0)
            gap_bottom = max(gap_bottom - (azalt - azalt // 2), 0)
        warnings.append("Icerik etikete sigsin diye barkod yuksekligi kucultuldu.")
        content_h = group_h + gap_top + barcode_h + gap_bottom + ref_h

    y = margin + max((available - content_h) // 2, 0)

    if group_text:
        text_w = _text_size(draw, group_text, group_font)[0]
        bbox = draw.textbbox((0, 0), group_text, font=group_font)
        draw.text(((width - text_w) // 2 - bbox[0], y - bbox[1]), group_text, font=group_font, fill=0)
        y += group_h
    y += gap_top

    if bars and module_width:
        barcode_w = total_modules * module_width
        x0 = (width - barcode_w) / 2
        for start, module_count in bars:
            x_start = int(round(x0 + start * module_width))
            x_end = int(round(x0 + (start + module_count) * module_width)) - 1
            draw.rectangle([x_start, y, max(x_end, x_start), y + barcode_h - 1], fill=0)
    y += barcode_h + gap_bottom

    if ref_font is not None and ref_text:
        text_w = _text_size(draw, ref_text, ref_font)[0]
        bbox = draw.textbbox((0, 0), ref_text, font=ref_font)
        draw.text(((width - text_w) // 2 - bbox[0], y - bbox[1]), ref_text, font=ref_font, fill=0)

    return RenderResult(image=image, warnings=warnings, module_px=module_px)
