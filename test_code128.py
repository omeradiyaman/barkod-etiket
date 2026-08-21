"""code128 kodlayicisinin dogrulugunu kod cozerek test eder.

Calistirmak icin: python -m unittest test_code128
"""

from __future__ import annotations

import random
import string
import unittest

import code128

_VALUE_OF_PATTERN = {pattern: value for value, pattern in enumerate(code128.CODES)}


def decode(bits: str) -> str:
    """Bit dizgisini cozup metni dondurur (checksum'u da dogrular)."""
    if not bits.endswith(code128.STOP):
        raise ValueError("Stop sembolu yok")
    body = bits[: -len(code128.STOP)]
    if len(body) % 11:
        raise ValueError("Gecersiz uzunluk")
    values = [_VALUE_OF_PATTERN[body[i:i + 11]] for i in range(0, len(body), 11)]
    data, check = values[:-1], values[-1]
    if code128.checksum(data) != check:
        raise ValueError("Checksum hatali")

    start = data[0]
    if start not in (code128.START_A, code128.START_B, code128.START_C):
        raise ValueError("Gecersiz start sembolu")
    mode = {code128.START_B: "B", code128.START_C: "C"}[start]
    out: list[str] = []
    for value in data[1:]:
        if mode == "C":
            if value == code128.CODE_B:
                mode = "B"
                continue
            out.append(f"{value:02d}")
        else:
            if value == code128.CODE_C:
                mode = "C"
                continue
            out.append(chr(value + 32))
    return "".join(out)


class Code128Test(unittest.TestCase):
    def test_roundtrip_random(self) -> None:
        rng = random.Random(1234)
        alphabet = string.ascii_uppercase + string.ascii_lowercase + string.digits + "-_ ./"
        for _ in range(2000):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 30)))
            self.assertEqual(decode(code128.encode(text)), text)

    def test_roundtrip_digits(self) -> None:
        for text in ["1", "12", "123", "1234", "123456789", "0" * 21, "132132dfaf"]:
            self.assertEqual(decode(code128.encode(text)), text)

    def test_known_pattern(self) -> None:
        # "A" -> START_B (104) + 'A' (33) + checksum + stop
        expected = (
            code128.CODES[104] + code128.CODES[33]
            + code128.CODES[(104 + 33) % 103] + code128.STOP
        )
        self.assertEqual(code128.encode("A"), expected)

    def test_rejects_empty_and_non_ascii(self) -> None:
        with self.assertRaises(code128.Code128Error):
            code128.encode("")
        with self.assertRaises(code128.Code128Error):
            code128.encode("Ölçü")

    def test_modules(self) -> None:
        bars = code128.modules("RFXD-1234")
        bits = code128.encode("RFXD-1234")
        rebuilt = ["0"] * len(bits)
        for start, width in bars:
            for i in range(start, start + width):
                rebuilt[i] = "1"
        self.assertEqual("".join(rebuilt), bits)


if __name__ == "__main__":
    unittest.main()
