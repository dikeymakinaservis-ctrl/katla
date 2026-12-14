# Katla (Python)

**Abkant pres açınım ve büküm hesaplayıcı.** Mağaza'daki *BENDIQ* uygulamasını
örnek alan, PySide6 ile yazılmış bağımsız bir uygulama: büküm payı, düz boy
açınımı, kalıp seçimi, tonaj, çoklu bükümlü profil ve kesik koni açınımı —
tamamı çevrimdışı, tek bir Python projesi.

![Büküm sekmesi](docs/bukum.png)

## Özellikler

### Büküm
- Malzeme kütüphanesi (S235, S355, galvaniz, 304/316 paslanmaz, 5754/6061
  alüminyum, bakır, pirinç, Hardox) — her biri σb, σy, E ve K düzeltmesiyle
- **K faktörü** R/t oranından tablo enterpolasyonuyla (± malzeme düzeltmesi)
- **Büküm payı (BA)**, **kesinti (BD)**, **açınım (düz boy)**
- **Tonaj**: hava büküm formülüyle kN/m ve t/m, büküm boyuna göre toplam
- **En küçük kenar**, hava bükümde oluşan **en küçük iç yarıçap**, tahmini
  **yay geri** açısı
- V kalıp önerisi (6t–10t aralığı, standart V serisi) ve otomatik "V kalıbı öner"
- Anlık **kesit + açınım** çizimi, ölçü okları ve açı etiketi
- **2B / 3B** görünüm: izometrik katı model, fare ile döndürme
- Kural dışı girdilerde Türkçe uyarı listesi

![3B görünüm](docs/ucboyut.png)

### Profil (çoklu büküm)
- Kenar kenar giriş: uzunluk + ardından gelen büküm açısı, kenar ekle/sil
- **Toplam açınım**, büküm sayısı, toplam kesinti
- Katlanmış profilin köşe noktalarıyla birlikte çizimi ve düz açınım şeridi
- İş emrinde **büküm sırası tablosu** (kenar, açı, kesinti, açınım konumu)

### Koni açınımı
- Kesik koni: D1, D2, yükseklik, kalınlık (nötr çap düzeltmesi), parça sayısı
- **Açınım açısı**, büyük/küçük yay yarıçapı, hat uzunluğu, kiriş boyları
- Açınım dilimi ve ön görünüş çizimi

### Genel
- **PDF iş emri** (`Ctrl+P`): A4, antetli, ölçü çizimli, kontroller + notlar +
  imza alanları; etkin sekmeye göre büküm / profil / koni raporu
- **mm ↔ inç** birim değiştirme (girdiler ve tüm sonuçlar dönüşür)
- Projeyi **JSON** olarak kaydet/aç (`Ctrl+S`, `Ctrl+O`)
- Koyu, yoğun "mühendislik" arayüzü; sekmeler `Ctrl+1/2/3`
- Aynı hesap motoru **komut satırından** da kullanılabilir

## Kurulum ve çalıştırma

```powershell
pip install -r requirements.txt   # PySide6
python run.py                     # konsollu
```

veya **`Katla.pyw`** dosyasına çift tıklayın (konsol penceresi açılmaz).

Hazır tek dosyalık sürüm: **`dist\Katla.exe`** (PyInstaller ile paketlenmiş,
Python kurulu olmayan makinede de çalışır).

Windows'ta `python` PATH'te değilse tam yol kullanın
(`C:\Users\<kullanıcı>\AppData\Local\Programs\Python\Python3xx\python.exe`).

Tekrar paketlemek için:

```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name Katla --icon build\katla.ico run.py
```

## Ekran görüntüleri

| Profil | Koni açınımı |
|---|---|
| ![Profil](docs/profil.png) | ![Koni](docs/koni.png) |

## PDF iş emri

`PDF` düğmesi (veya `Ctrl+P`) etkin sekmeyi A4 iş emrine dönüştürür:
antet, tarih, ölçü çizimi, sonuç tablosu, uyarılar, notlar ve imza alanları.

![Örnek iş emri](docs/pdf-ornek.png)

Hazır örnek: [`docs/ornek-is-emri.pdf`](docs/ornek-is-emri.pdf)

## Komut satırı

```powershell
# tekli büküm
python -m katla.cli bend --t 3 --v 24 --r 3 --aci 90 --a 50 --b 50

# kesik koni
python -m katla.cli cone --d1 300 --d2 150 --y 200 --t 1.5

# kalınlık / V / tonaj tablosu
python -m katla.cli tablo --malzeme "Paslanmaz 304"

python -m katla.cli malzemeler
```

Örnek çıktı:

```
K faktörü        : 0,380
Büküm payı (BA)  : 6,50 mm
Kesinti (BD)     : 5,50 mm
Açınım (düz boy) : 94,50 mm
Tonaj            : 21,7 t/m
```

## Kullanılan formüller

| Büyüklük | Formül |
|---|---|
| Büküm payı | `BA = θ(rad) · (R + K·t)` |
| Kalıp teması (OSSB) | `OSSB = (R + t) · tan(θ/2)` |
| Kesinti | `BD = 2·OSSB − BA` |
| Düz boy | `L = A + B − BD` |
| Tonaj (hava büküm) | `F[kN/m] = 1.42 · σb · t² / V` |
| En küçük kenar | `b_min = V/2 + t` |
| En küçük iç R | `r_min ≈ 0.16 · V` |
| Koni açınım açısı | `α = 360 · (D1 − D2) / (2 · L_hat)` |

`K` faktörü R/t oranına göre 0,33–0,50 arasında enterpole edilir; paslanmazda
+0,02, alüminyum/bakırda −0,01…−0,02 düzeltme uygulanır.

## Proje dosyası

`Kaydet` ile yazılan JSON; malzeme, kalıp, kenarlar, koni ölçüleri ve birim
bilgisini saklar — başka bir makinede `Aç` ile geri yüklenir.

## Testler

```powershell
python -m unittest tests.test_core -v          # saf matematik (14 test)
$env:QT_QPA_PLATFORM="offscreen"
python -m unittest tests.test_ui_smoke -v      # arayüz + PDF testleri (6 test)
```

Son çalıştırmada 20 testin tamamı geçti (bilinen referans: 3 mm S235, V=24 →
~21,7 t/m).

## Dosya yapısı

```
katla-py/
├─ run.py                 # giriş: python run.py
├─ Katla.pyw              # konsolsuz başlatıcı (çift tıkla)
├─ requirements.txt
├─ katla/
│  ├─ core.py             # malzeme verisi, BA/BD/tonaj, profil, koni (saf fonksiyonlar)
│  ├─ theme.py            # palet + QSS
│  ├─ widgets.py          # kart, sayı alanı, sonuç kutusu, uyarı listesi
│  ├─ preview.py          # QPainter çizimleri (kesit, 3B, profil, koni)
│  ├─ report.py           # PDF iş emri (QPdfWriter)
│  ├─ views.py            # Büküm / Profil / Koni sekmeleri
│  ├─ main_window.py      # başlık, sekmeler, birim, kaydet/aç
│  ├─ cli.py              # komut satırı arayüzü
│  └─ app.py              # QApplication + uygulama ikonu
├─ tools/
│  └─ make_icon.py        # build/katla.ico + docs/ikon.png üretir
├─ tests/
│  ├─ test_core.py
│  └─ test_ui_smoke.py
└─ docs/                  # ekran görüntüleri, örnek PDF
```

## Notlar

- Bütün hesaplar **hava büküm** (air bending) içindir; kalıpta ezme
  (bottoming) veya kıvırma farklı tonaj/kurulum gerektirir.
- Yay geri değeri ampirik bir tahmindir; kritik parçalarda ilk parçayı ölçüp
  kalibrasyon yapın.
- Tonaj formülü malzemenin çekme dayanımını (σb) kullanır; Hardox gibi
  yüksek dayanımlı saclarda kalıp ve pres seçimini ayrıca doğrulayın.
