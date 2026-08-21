---
name: barkod-etiket-testing
description: How to run and verify the Barkod Etiket Tkinter/Code128 label app on Windows (GUI launch, file-backed test printer, printer-properties dialog, PDF size + barcode verification, settings reset).
---

# Barkod Etiket (Tkinter label app) - testing guide

Repo layout: sources live at the repo root (`app.py`, `label.py`, `winprint.py`, `code128.py`,
`test_*.py`). An older copy may still exist under `envanter-takip-2\barkod_etiket` - do not test that one.

## Running the app
- Use the full CPython install, not the embedded one: `C:\Python312\python.exe`.
  An embedded Python (e.g. `C:\devin\python`) usually lacks tkinter/pip and cannot run the GUI.
- From source: `C:\Python312\python.exe app.py` (run from the repo root).
- Built exe: `dist\BarkodEtiket.exe` (double-click via Explorer to prove the "user double-clicks the
  exe" path). Rebuild with `C:\Python312\python.exe -m PyInstaller --noconfirm --clean BarkodEtiket.spec`.
- Unit tests: `C:\Python312\python.exe -m unittest discover -p "test_*.py"` (9 tests).

## Printing without a physical printer
Printing goes through WinSpool+GDI directly (`winprint.py`), so you need a real printer object.
A file-backed "Microsoft Print to PDF" printer works and gives an inspectable artifact:

```powershell
sc.exe config Spooler start= auto; sc.exe start Spooler   # spooler is often stopped after reboot
Add-PrinterPort -Name "C:\Users\Administrator\testout.pdf"
Add-Printer -Name TestPDF -DriverName "Microsoft Print to PDF" -PortName "C:\Users\Administrator\testout.pdf"
```
Delete the output file before each print test; the driver writes asynchronously, so wait ~3-4 s
after clicking "Yazdir" before inspecting it. The PDF *page* stays Letter-sized (the MS PDF driver
ignores the custom DEVMODE paper) and the label is drawn top-left; what matters is the drawing size.

## Verifying the printed output objectively
The label drawing size is in the page content stream as a `cm` matrix; PDF user units here are
scaled by 0.75, so `109.6 x 52.96` -> `82.2 x 39.72 pt` -> **29.0 x 14.0 mm**.
The label bitmap is embedded as a DCTDecode (JPEG) XObject and can be decoded back to text:

- Extract the JPEG, pick the image row with the MOST black/white transitions (that is the barcode
  band; picking the row with the most black pixels wrongly selects a text row), run-length it,
  divide by the narrowest run to get module widths, then feed the bit string to `decode()` in
  `test_code128.py`. This proves the *printed* barcode is Code 128 with content == Referans No,
  not just that the encoder unit tests pass.
- Page count in the PDF should equal the "Adet" spinbox value.
- Keep such a helper script outside the repo (e.g. `C:\Users\Administrator\verify_tools.py`).

## "Yazici ayarlari" (printer properties) button
`winprint.open_printer_settings` calls `win32print.DocumentProperties`. Passing
`pDevModeOutput=None` raises `(87, 'DocumentProperties', 'Parametre hatali')` and the app shows a
"Yazici ayarlari acilamadi" messagebox - so error 87 is the regression signature to watch for.
The working form opens the printer with `PRINTER_ALL_ACCESS` (falling back to plain OpenPrinter),
passes a real DEVMODE from `GetPrinter(handle, 2)["pDevMode"]` as BOTH input and output buffer with
`DM_IN_BUFFER | DM_IN_PROMPT | DM_OUT_BUFFER`, and stores the DEVMODE on `IDOK`.
Test both a normal driver ("Microsoft Print to PDF") and the file-backed TestPDF, and exercise both
OK and Cancel. Verify persistence by reopening the dialog and checking the field you changed.
`_devmode_for()` must never mutate the stored DEVMODE: it works on a fresh buffer from
`_devmode_copy()` (driver DEVMODE + user's settings merged in via `DM_IN_BUFFER|DM_OUT_BUFFER`),
otherwise a print silently resets the user's dialog choices (orientation reverting to Portrait was
the symptom). Selections are also persisted across restarts: `export_settings()` writes the DEVMODE
fields into `ayarlar.json` under `yazici_ayarlari.<printer>` (e.g. `Orientation: 2` = Landscape) and
`restore_settings()` reapplies them when the printer is selected, so restart-persistence can be
cross-checked from the JSON instead of only from the dialog. When a user selection exists,
`_devmode_for()` returns it untouched (no `DMPAPER_USER`/portrait forcing); the custom 29x14 paper
path only runs on a clean state, so delete `ayarlar.json` to test it.

## App state
Settings/last values live in `%APPDATA%\BarkodEtiket\ayarlar.json`
(keys: `etiket`, `grup_no`, `referans_no`, `yazici`, `adet`, `ozel_kagit`, `yazici_ayarlari`).
Delete the file for a clean-start test - but close any running instance FIRST, because the app
rewrites the file in `WM_DELETE_WINDOW` on exit.

## GUI automation gotchas
- The window is `resizable(False, False)` and re-lays out when the preview canvas changes size, so
  widget coordinates SHIFT after typing long text. Re-screenshot before every click on the
  right-hand (printer/Adet/Yazdir) card.
- The Adet spinbox rarely accepts triple-click+type (focus stays in the entry above); click its
  up/down arrows instead.
- Size limits (app.py ADJUSTMENTS): group/ref text 1.2-4.0 mm, barcode height 2.0-9.0 mm,
  gaps 0.0-2.0 mm - test clamping by over-clicking +/- ~20 times.
- On a 1280x720 display the window can open partly under the taskbar; drag the title bar upward first.
- A transient repaint artifact of the lower printer card has been seen after big re-layouts; it
  clears on the next interaction.

## Devin Secrets Needed
None.
