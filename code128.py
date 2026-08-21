"""Bagimsiz Code 128 kodlayici.

Harici bagimlilik kullanmaz; verilen metni Code 128 (auto: B/C alt kumeleri)
kurallarina gore modul dizisine ("101100..." seklinde bit dizgisi) cevirir.
"""

from __future__ import annotations

# Code 128 sembol tablosu (deger 0..105 -> 11 modulluk bit dizgisi)
CODES: tuple[str, ...] = (
    "11011001100", "11001101100", "11001100110", "10010011000", "10010001100",
    "10001001100", "10011001000", "10011000100", "10001100100", "11001001000",
    "11001000100", "11000100100", "10110011100", "10011011100", "10011001110",
    "10111001100", "10011101100", "10011100110", "11001110010", "11001011100",
    "11001001110", "11011100100", "11001110100", "11101101110", "11101001100",
    "11100101100", "11100100110", "11101100100", "11100110100", "11100110010",
    "11011011000", "11011000110", "11000110110", "10100011000", "10001011000",
    "10001000110", "10110001000", "10001101000", "10001100010", "11010001000",
    "11000101000", "11000100010", "10110111000", "10110001110", "10001101110",
    "10111011000", "10111000110", "10001110110", "11101110110", "11010001110",
    "11000101110", "11011101000", "11011100010", "11011101110", "11101011000",
    "11101000110", "11100010110", "11101101000", "11101100010", "11100011010",
    "11101111010", "11001000010", "11110001010", "10100110000", "10100001100",
    "10010110000", "10010000110", "10000101100", "10000100110", "10110010000",
    "10110000100", "10011010000", "10011000010", "10000110100", "10000110010",
    "11000010010", "11001010000", "11110111010", "11000010100", "10001111010",
    "10100111100", "10010111100", "10010011110", "10111100100", "10011110100",
    "10011110010", "11110100100", "11110010100", "11110010010", "11011011110",
    "11011110110", "11110110110", "10101111000", "10100011110", "10001011110",
    "10111101000", "10111100010", "11110101000", "11110100010", "10111011110",
    "10111101110", "11101011110", "11110101110", "11010000100", "11010010000",
    "11010011100",
)

STOP = "1100011101011"  # bitis sembolu + sonlandirici cubuk

START_A, START_B, START_C = 103, 104, 105
CODE_A, CODE_B, CODE_C = 101, 100, 99

# Alt kume A ve B icin karakter -> deger donusumu
_SHIFT = 98


class Code128Error(ValueError):
    """Kodlanamayan karakter icin firlatilir."""


def _value_b(ch: str) -> int:
    code = ord(ch)
    if 32 <= code <= 126:
        return code - 32
    raise Code128Error(f"Code 128-B ile kodlanamayan karakter: {ch!r}")


def is_encodable(text: str) -> bool:
    return all(32 <= ord(ch) <= 126 for ch in text)


def _digit_run(text: str, index: int) -> int:
    run = 0
    while index + run < len(text) and text[index + run].isdigit():
        run += 1
    return run


def _use_code_c(text: str, index: int, at_start: bool) -> bool:
    """Code C'ye gecmek kazancli mi? (basta/sonda 4, ortada 6 hane esigi)"""
    run = _digit_run(text, index)
    if run % 2:
        run -= 1
    if run < 2:
        return False
    at_end = index + run >= len(text)
    threshold = 4 if (at_start or at_end) else 6
    return run >= threshold


def encode_values(text: str) -> list[int]:
    """Metni start + veri + checksum + stop oncesi deger listesine cevirir."""
    if not text:
        raise Code128Error("Barkod icerigi bos olamaz")
    if not is_encodable(text):
        raise Code128Error("Sadece ASCII 32-126 karakterleri kodlanabilir")

    values: list[int] = []
    mode: str = ""
    i = 0
    while i < len(text):
        if _use_code_c(text, i, at_start=(i == 0)):
            if mode != "C":
                values.append(START_C if not values else CODE_C)
                mode = "C"
            run = _digit_run(text, i)
            if run % 2:
                run -= 1
            for j in range(i, i + run, 2):
                values.append(int(text[j:j + 2]))
            i += run
        else:
            if mode != "B":
                values.append(START_B if not values else CODE_B)
                mode = "B"
            values.append(_value_b(text[i]))
            i += 1
    return values


def checksum(values: list[int]) -> int:
    total = values[0]
    for pos, value in enumerate(values[1:], start=1):
        total += pos * value
    return total % 103


def encode(text: str) -> str:
    """Metni bit dizgisine cevirir ('1' = siyah modul, '0' = beyaz modul)."""
    values = encode_values(text)
    values.append(checksum(values))
    return "".join(CODES[value] for value in values) + STOP


def modules(text: str) -> list[tuple[int, int]]:
    """Bit dizgisini (baslangic_modulu, genislik) seklinde siyah cubuklara ceviri."""
    bits = encode(text)
    bars: list[tuple[int, int]] = []
    start = 0
    while start < len(bits):
        if bits[start] == "1":
            end = start
            while end < len(bits) and bits[end] == "1":
                end += 1
            bars.append((start, end - start))
            start = end
        else:
            start += 1
    return bars
