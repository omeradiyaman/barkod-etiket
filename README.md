# Barkod Etiket (2.9 x 1.4 cm - Code 128)

Windows masaustunde tek basina calisan, sabit olculu barkod etiketi olusturup
yazdiran kucuk bir uygulama.

```
+---------------------------------+
|      Grup No : 132132dfaf       |
|     |||| ||| |||| || ||||||     |   <- Code 128 (icerik: Referans No)
|     RFXD-DSAFDSA-DSAFDSA        |
+---------------------------------+
        29 mm x 14 mm
```

## Ozellikler

- Grup No ve Referans No icin iki giris alani, canli etiket onizlemesi
- Barkod tipi **Code 128** (kendi kodlayicisi; harici barkod kutuphanesi yok)
- Cikti **tam olarak 29 x 14 mm** fiziksel olcude basilir
- Grup No yazisi, barkod yuksekligi, Referans No yazisi ve dikey bosluklar
  icin ayri buyut/kucult kontrolleri (sinirlar icinde)
- Uzun metinler etiketten tasmaz; sigacak sekilde otomatik kucultulur
- Yazici secimi + Windows'un standart yazici ozellikleri penceresi, adet,
  mm cinsinden X/Y kaydirma
- Tarayici/PDF ara katmani yok: dogrudan GDI ile yaziciya cizilir, bu yuzden
  ciktida baslik, tarih, URL veya sayfa kenar boslugu olusmaz
- Barkod cubuklari yazicinin kendi DPI'sinda tam piksel/nokta genisliginde
  cizilir; olcekleme kaynakli bulaniklik olmaz
- Son kullanilan degerler ve ayarlar `%APPDATA%\BarkodEtiket\ayarlar.json`
  dosyasinda saklanir

## Kullanim (hazir exe)

`BarkodEtiket.exe` dosyasini herhangi bir Windows bilgisayara kopyalayip cift
tiklamak yeterlidir. Python veya baska bir kurulum gerekmez.

1. Grup No ve Referans No alanlarini doldurun (onizleme aninda guncellenir).
2. Gerekiyorsa boyut ayarlarini +/- ile degistirin ("Varsayilana don" ile geri alinir).
3. Yaziciyi secin, adet girin ve **Yazdir**'a basin (kisayol: Ctrl+P).

Etiket yazicilarinda (Zebra, TSC, Godex vb.) "Etiket olcusunu yaziciya bildir
(ozel kagit)" secenegi isaretliyse 29 x 14 mm ozel kagit boyutu surucuye
bildirilir. Surucu bunu desteklemezse uygulama yazicinin mevcut kagit ayarini
kullanir ve etiketi sol ust koseye 1:1 olcude basar; hizalama gerekiyorsa
"Kaydirma X/Y (mm)" alanlarini kullanin.

> Not: Cok uzun Referans No girilirse barkod cubuklari yazicinin nokta
> genisliginin altina duser. Uygulama bu durumda uyarir ve onerilen en fazla
> karakter sayisini yazar (203 dpi etiket yazicisinda ~15 karakter,
> 300 dpi'da ~24 karakter).

## Kaynaktan calistirma

```powershell
python -m pip install -r requirements.txt
python app.py
```

## Exe olusturma

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
# cikti: dist\BarkodEtiket.exe  (~18 MB, tek dosya, konsolsuz)
```

Derleme icin sadece Windows + Python 3.12 yeterlidir; olusan exe hedef
bilgisayarda hicbir bagimlilik istemez.

## Testler

```powershell
python -m unittest discover -p "test_*.py"
```

- `test_code128.py`: kodlayiciyi bagimsiz bir cozucu ile dogrular (roundtrip + checksum)
- `test_label.py`: ciktinin fiziksel olcusunu ve icerigin etiket disina tasmadigini dogrular

## Dosyalar

| Dosya | Aciklama |
|-------|----------|
| `app.py` | Tkinter arayuzu (giris alanlari, onizleme, boyut kontrolleri, yazdirma) |
| `label.py` | Etiketin Pillow ile istenen DPI'da 1:1 cizimi |
| `code128.py` | Bagimsiz Code 128 kodlayici (B/C alt kumeleri, checksum) |
| `winprint.py` | WinSpool + GDI yazdirma katmani (ctypes; MFC gerektirmez) |
| `BarkodEtiket.spec`, `build.ps1` | PyInstaller tek dosya derlemesi |
