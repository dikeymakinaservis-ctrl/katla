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
- **Çarpışma kontrolü**: ponsan, kalıp, tutucu ve makine çarpışma raporu ve kesit çizimi
- **Büküm sırası optimizasyonu**: skor, dayama hareketi, takım değişimi, süre
- **Maliyet tahmini**: malzeme, makine, işçilik, kurulum, genel gider, kâr; malzeme fiyatı ve yoğunluğu Malzeme veritabanından gelir
- **Simülasyon**: adım adım animasyon, kuvvet ve gerilim; duraklat/devam
- **Şablonlar ve toplu işleme**: hazır şablonlardan proje oluşturma, CSV ile toplu hesap
- **Malzeme veritabanı**: nüans ekleme, düzenleme, silme, fiyat girme ve karşılaştırma; eklenen/düzenlenen malzeme ve fiyat tüm sekmelerde kullanılır
- **ESA S640 çıktısı**: kurulum föyü, büyük puntolu liste, adımlar CSV'si, düz açınım DXF'i ve `OKU-BENI.txt` içeren USB paketi (`ESA föy`)
- **Takım kodu eşlemesi**: Katla kodları (ör. `PR-01`, `PR-D24`) tezgahtaki gerçek ponsan/kalıp numaralarına `~/.katla/tool-map.json` ile eşlenir; ESA föyü, büyük puntolu liste, adımlar CSV'si ve DXF bilgi bloğunda bu numaralar yazılır. Eşlemesi olmayan kod olduğu gibi kalır.
- **Açı öğrenme**: ölçülen büküm açısına göre düzeltme kaydı (`Açı öğren`)
- **DXF ve CNC aktarımı**: etkin parçanın düz açınımı DXF; büküm programı CNC (Trumpf, Bystronic, Amada, Fanuc, LVD, genel)
- Koyu, yoğun "mühendislik" arayüzü; sekmeler `Ctrl+1` … `Ctrl+9`
- Hatalar kullanıcıya Türkçe iletiyle gösterilir ve `~/.katla/katla.log` dosyasına yazılır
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
python tools\make_version_info.py          # sürüm kaynağı: katla\__init__.py
python -m PyInstaller --noconfirm Katla.spec
.\dist\Katla.exe --selftest                # ekransız açılış sınaması (çıkış kodu 0)
```

Sürüm yalnız `katla/__init__.py` içindeki `__version__` satırından gelir.
`main_window.py` ve `tools/version_info.txt` aynı değeri kullanır.

## Ekran görüntüleri

| Profil | Koni açınımı |
|---|---|
| ![Profil](docs/profil.png) | ![Koni](docs/koni.png) |

## Takım kodu eşlemesi

Katla takım kodlarını tezgahtaki gerçek kalıp/ponsan numaralarına eşlemek için
`~/.katla/tool-map.json` dosyasını doldurun (`~` = kullanıcı klasörü,
Windows'ta `C:\Users\<kullanıcı>`):

```json
{
  "PR-01": "P-100",
  "PR-D24": "K-24"
}
```

Sol taraf Katla kodu, sağ taraf tezgahtaki numaradır. Dosya yoksa veya bozuksa
çıktı üretilir ve kodlar olduğu gibi yazılır. Eşlemesi olmayan kod da olduğu
gibi yazılır. Eşleme şuralarda kullanılır: ESA S640 föyü (Ponsan/Kalıp),
büyük puntolu liste, adımlar CSV'si (`Ponsan;...`, `Kalip;...`) ve DXF bilgi
bloğu. Föy ve büyük listede eşlenen takım "tezgah no (Katla kodu)" biçiminde
yazılır (ör. `P-100 (PR-01)`); eşlenmeyen kod yalnız koduyla kalır.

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

`Kaydet` ile yazılan JSON; birim, seçili sekme, büküm/profil/koni girdileri,
seçili ponsan/kalıp/tutucular, çarpışma, optimizasyon, maliyet, simülasyon,
şablon ve malzeme karşılaştırma girdilerini saklar — `Aç` ile geri yüklenir.

## Testler

```powershell
$env:QT_QPA_PLATFORM="offscreen"
python -m unittest discover -s tests -p "test_*.py" -v   # 122 test
```

Testler: çekirdek matematik, profil/takım/makine veritabanı, DXF, ESA föy,
dizgi kuralı, arayüz duman testi (9 sekme, PDF, ESA düğmesi).

CI (`.github/workflows/kontrol.yml`) her push ve PR'da şunları çalıştırır:
- `tools/gizli_tara.py`: izlenen dosyalarda ve commit geçmişinde gizli bilgi taraması
- `tools/ci_check.py`: birim testleri, kısaltma kuralı kontrolü, CADCraft piksel kontrolü (kurulu değilse atlanır)

`main` dalı korumalıdır: `kontrol` işi yeşil olmadan birleştirme yapılmaz.

## Dosya yapısı

```
katla-py/
├─ run.py                 # giriş: python run.py
├─ Katla.pyw              # konsolsuz başlatıcı (çift tıkla)
├─ requirements.txt
├─ .github/workflows/kontrol.yml
├─ katla/
│  ├─ core.py             # malzeme verisi, BA/BD/tonaj, profil, koni (saf fonksiyonlar)
│  ├─ theme.py            # palet + QSS
│  ├─ error_log.py        # kullanıcı hatalarını ~/.katla/katla.log dosyasına yazar
│  ├─ widgets.py          # kart, sayı alanı, sonuç kutusu, uyarı listesi
│  ├─ preview.py          # QPainter çizimleri (kesit, 3B, profil, koni, tezgah)
│  ├─ report.py           # PDF iş emri ve serbest metin PDF (QPdfWriter)
│  ├─ views.py            # 9 sekme: Büküm, Profil, Koni, Çarpışma, Optimizasyon,
│  │                      #   Maliyet, Simülasyon, Şablonlar, Malzemeler
│  ├─ main_window.py      # başlık, sekmeler, birim, kaydet/aç, PDF/ESA/DXF/CNC
│  ├─ machine.py, tooling.py, custom_tool.py   # makine ve takım veritabanı
│  ├─ material_db.py      # malzeme nüansları, fiyat, stok
│  ├─ profiles.py, optimization... (optimizer.py, collision.py, backgauge_crowning.py)
│  ├─ simulation.py, springback.py, cost_estimation.py
│  ├─ esa_export.py       # ESA S640 föy + liste + CSV + DXF paketi, açı öğrenme
│  ├─ dxf_export.py, unfolding.py              # DXF açınım ve DXF'ten büküm algılama
│  ├─ cnc_export.py                            # CNC formatları
│  ├─ jobs.py, bend_sequence.py, templates.py  # iş geçmişi, sıra, şablon/toplu iş
│  ├─ cli.py              # komut satırı arayüzü
│  └─ app.py              # QApplication + uygulama ikonu
├─ tools/
│  ├─ make_icon.py        # build/katla.ico + docs/ikon.png üretir
│  ├─ gizli_tara.py       # gizli bilgi taraması (dosya + commit geçmişi)
│  ├─ ci_check.py, kural_kontrol.py, kontrol_dxf.py, cadcraft_check.py
├─ tests/
│  ├─ test_core.py, test_features.py, test_esa_export.py, test_ui_smoke.py, dxf_check.py
└─ docs/                  # ekran görüntüleri, örnek PDF, analiz.md
```

## Notlar

- Bütün hesaplar **hava büküm** (air bending) içindir; kalıpta ezme
  (bottoming) veya kıvırma farklı tonaj/kurulum gerektirir.
- Yay geri değeri ampirik bir tahmindir; kritik parçalarda ilk parçayı ölçüp
  kalibrasyon yapın.
- Tonaj formülü malzemenin çekme dayanımını (σb) kullanır; Hardox gibi
  yüksek dayanımlı saclarda kalıp ve pres seçimini ayrıca doğrulayın.
