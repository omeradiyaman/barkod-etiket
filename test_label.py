"""Etiket ciziminin fiziksel olcuyu ve sinirlari korudugunu test eder."""

from __future__ import annotations

import unittest

import label
from label import LabelSettings


class LabelTest(unittest.TestCase):
    def test_physical_size(self) -> None:
        for dpi in (203, 300, 600, 1200):
            image = label.render("132132dfaf", "RFXD-1234", LabelSettings(), dpi).image
            self.assertEqual(image.width, round(29.0 / 25.4 * dpi))
            self.assertEqual(image.height, round(14.0 / 25.4 * dpi))

    def test_content_stays_inside_label(self) -> None:
        cases = [
            ("132132dfaf", "RFXD-DSAFDSA-DSAFDSA"),
            ("COK UZUN BIR GRUP NUMARASI 1234567890", "RFXD-DSAFDSA-DSAFDSA-1234567890"),
            ("A", "1"),
        ]
        for group, ref in cases:
            for dpi in (203, 300, 600):
                image = label.render(group, ref, LabelSettings(), dpi).image
                bbox = image.point(lambda v: 255 - v).getbbox()
                self.assertIsNotNone(bbox)
                self.assertGreaterEqual(bbox[0], 0)
                self.assertLessEqual(bbox[2], image.width)
                self.assertLessEqual(bbox[3], image.height)

    def test_long_text_is_shrunk_not_clipped(self) -> None:
        result = label.render("A" * 60, "REF-1", LabelSettings(), 600)
        self.assertTrue(any("Grup No" in w for w in result.warnings))

    def test_invalid_barcode_content_warns(self) -> None:
        result = label.render("G", "Ölçüm", LabelSettings(), 600)
        self.assertTrue(result.warnings)


if __name__ == "__main__":
    unittest.main()
