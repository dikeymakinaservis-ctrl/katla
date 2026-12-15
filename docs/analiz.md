# Katla — Kod Analizi ve Eksik Listesi

Tarih: 2026-12-09 · Sürüm: 3.0 (`katla-py/`)
Amaç: Abkant pres sac büküm simülatörü. Kullanıcı, tezgaha gitmeden
açınım → kalıp/tonaj → büküm sırası → çarpışma → simülasyon adımlarını
bilgisayarda görmeli. Kontrol ünitesi: **ESA CNC S640**.

Bu belge yalnızca analizdir; kod değiştirilmedi.

> 2026-12-09 güncellemesi: H1, H2 (import, `_unit`/`_to_mm`, animasyon),
H3, H7 (kuvvet) ve `Field._format` sıfır kırpma hatası düzeltildi.
Üç sekmenin düğmeleri hatasız çalışıyor.

---

## 1. Durum özeti

| Alan | Durum |
|---|---|
| Çekirdek matematik (BA, BD, K, tonaj, koni) | Sağlam. 43 birim testi geçiyor. |
| Büküm / Profil / Koni sekmeleri | Çalışıyor. PDF çıktısı var. |
| Maliyet sekmesi | **Her zaman hata veriyor** (ImportError). |
| Simülasyon sekmesi | **Hiç açılmıyor** (ImportError). Animasyon yok. |
| Çarpışma sekmesi | Rapor üretiyor, ama çizim yok. |
| Optimizasyon sekmesi | Çalışıyor, fakat profil açısı yanlış (50°). |
| Şablonlar / toplu işleme | **Çalışmıyor** (NameError). |
| Malzemeler sekmesi | Tablo var, "Yeni Malzeme Ekle" düğmesi boş. |
| CNC çıktı | 8 format var, **hiçbiri arayüze bağlı değil**, ESA S640 yok. |
| DXF çıktı / DXF açınım / iş geçmişi | Kod var, arayüzde yok (ölü kod). |

---

## 2. Doğrulanmış hatalar (P0 — programı kullanılamaz yapan)

### H1. Maliyet sekmesi her zaman hata verir — **düzeltildi**
`katla/views.py:1422`
```python
from .core import ProfileCalculation   # core'da bu isim yok
```
`ProfileCalculation` sınıfı `profiles.py` içinde. Sonuç: "Hesapla"
düğmesi her basışta `Hata: cannot import name 'ProfileCalculation' from
'katla.core'` yazar. Sekme tamamen işlevsiz.
Çözüm: `from .profiles import ProfileCalculation` (veya satırı sil,
zaten kullanılmıyor).

### H2. Simülasyon sekmesi hiç açılmıyor — **düzeltildi** (`_unit`/`_to_mm`)
**Animasyon düzeltildi (2026-12-09):** kareler artık `QTimer` ile FPS
hızında sırayla oynatılıyor; "Duraklat" zamanlayıcıyı durduruyor. Son
kare `progress = 1.0` olduğu için büküm tam açıya (90°) ulaşıyor.
Doğrulama: 162 kare, 33 ms aralık, son kare 162/162, AÇI 90,0°, %100.
`katla/views.py:1595` — aynı hatalı import.
Import düzeltilse bile iki hata daha var:
1. `SimulationTab` sınıfında `self._unit` ve `_to_mm()` **tanımlı değil**
   (yalnız BendTab, ProfileTab, ConeTab'da var). `start_simulation`
   `self._to_mm()` çağırır → `AttributeError`.
2. `export_frames` masaüstüne sabit yol yazar (`Path.home()/Desktop`);
   dosya seçme penceresi yok, hata yakalanmıyor.

### H3. Toplu işleme çalışmıyor — **düzeltildi**
`TemplatesTab.run_batch` içinde:
- `csv_input.strip()` — değişken adı `self.csv_input` olmalı → `NameError`.
- `QApplication.processEvents()` çağrılır ama `QApplication` bu dosyada
  import edilmemiş → `NameError`.
- CSV'den gelen değerler `str` olarak saklanır; `BatchItem` sayı bekler.
Sonuç: "Toplu İşlemi Başlat" düğmesi her zaman hata verir.

### H4. "Yeni Proje Oluştur" düğmesi boş
`TemplatesTab.new_project_from_template` sadece `print(...)` yapar.
Kullanıcı hiçbir şey görmez; parametre diyaloğu yok.

### H5. "Yeni Malzeme Ekle" düğmesinin işleyicisi yok
`MaterialTab._build` içinde düğme oluşturulur, `clicked` bağlanmaz.
Malzeme veritabanı arayüzden düzenlenemez.

### H6. PDF yalnız 3 sekmede çalışıyor
`MainWindow.export_pdf` etkin sekmenin `export_pdf` metodunu çağırır.
Bu metot yalnız BendTab, ProfileTab, ConeTab'da var. Diğer 6 sekmede
`AttributeError` oluşur ve kullanıcı "PDF oluşturulamadı" uyarısı alır.

---

## 3. Yanlış hesap / yanlış davranış (P1)

### H7. Simülasyon kuvveti milyonlarca kN çıkıyor — **düzeltildi** (2026-12-09)
`katla/simulation.py:92-104`
```python
force_kn = k * sigma_b * (angle/90) * (L/1000) * (1/(v_die/1000)) * 1000
```
- `thickness` ve `radius` parametreleri hiç kullanılmıyor.
- `(1/(v_die/1000))` birimi ters çeviriyor.
- Örnek: 3 mm S235, V=24, 1 m → **≈ 23.300.000 kN**.
  Doğru hava büküm değeri ≈ 213 kN/m (≈ 21,7 t/m).
- Kuvvet ayrıca açıya bağlı görünüyor; hava bükümde kuvvet açıdan
  bağımsız kabul edilir.
Düzeltme: `BendPhysics.calculate_force` artık
`core.tonnage_per_meter(σb, t, V) * L / 1000` kullanır. `run()` malzeme,
kalınlık, V ve büküm boyunu `load_sequence` üzerinden kullanıcı
girdilerinden alır. Doğrulama: S235 / 3 mm / V24 / 1 m → 213,0 kN;
304 / 6 mm / V40 / 2 m → 1533,6 kN.

### H8. Optimizasyon ve çarpışma sekmelerinde açı 50° oluyor — **düzeltildi**
`_update_param_fields` bütün parametreleri `Field(..., 50.0)` ile kurar,
`"angle"` dahil. Varsayılan U profil 50 mm / 50° hesaplanır; ekranda
"Segment 1: 50.0mm, 50.0°" görülür (denendi). Açı alanı `"°"` birimiyle
ve 90° varsayılanıyla ayrı kurulmalı.

### H9. Boş `refresh()` metotları
`CollisionTab.refresh`, `OptimizerTab.refresh`, `CostTab.refresh` → `pass`.
Bu yüzden kalınlık/açı değişince ekran güncellenmez, yalnız düğme ile
hesaplanır. `CostTab` içinde `refresh` iki kez tanımlı (ikincisi ilkini
ezer).

### H10. Çizim ile sayı birbirini tutmuyor
`preview.ProfilePreview` katlanmış profili **keskin köşelerle** çizer;
açınım ise BD (yay) ile hesaplanır. `bend_sequence`, `simulation` ve
`preview` üç ayrı katlama geometrisi kullanır; aynı parça üç yerde farklı
görünür. `BendPreview.paintEvent` içinde `bd_half` kullanılmıyor.

### H11. Backgauge değerleri makineye verilemez
`optimizer.calculate_backgauge_positions` ve
`backgauge_crowning.generate_backgauge_program` her büküm için
`x = kanat_uzunluğu - 10 mm` yazar. Bu değer:
- büküm yönünü (yukarı/aşağı), parçanın çevrilmesini,
- birikmiş düz boy konumunu,
- dayama parmağı geometrisini ve R/Z eksenlerini
dikkate almaz. Ayrıca `crowning` simülasyonda sabit `0.0`'dır.

### H12. Paket düzeyinde isim çakışmaları
`katla/__init__.py`:
- `ToolStyle` hem `machine` hem `tooling`'den geliyor → sonuncusu kazanır,
  `machine.ToolStyle` paket üzerinden erişilemez.
- `BendDirection` hem `cnc_export` hem `unfolding`'den geliyor → aynı sorun.
- `__all__` içinde `quick_bend_cost` iki kez yazılı.
Sonuç: `from katla import ToolStyle` yanlış enum verir; alt modüller
karışabilir. İki dosyada aynı isimli iki farklı enum tanımlı olması da
kavramsal hata.

### H13. Birim ve proje kaydı eksik
`MainWindow._set_unit` yalnız büküm/profil/koni sekmelerine gider;
çarpışma, optimizasyon, maliyet, simülasyon mm'de kalır.
`_state()`/`_restore()` yalnız bu 3 sekmeyi kaydeder: seçilen makine,
ponsan/kalıp/tutucu, profil tipi ve parametreleri, maliyet ve şablon
verileri kaybolur. Otomatik kayıt ve son dosyalar listesi yok.

### H14. CNC çıktısı güvenilir değil
`katla/cnc_export.py`:
- `$DATE=2024-01-01`, `$TIME=12:00:00` sabit.
- `SPEED=10`, `PRESSURE=180` sabit; tonaj hesabından gelmiyor.
- Bystronic `FORCE={angle*2.5}` uydurma değer.
- Amada çıktısında aynı `N` numarası 4 satırda tekrar ediyor.
- Crowning, backgauge Y/R, takım ölçüleri, büküm yönü, parça boyu yok.
- Dosya uzantısı ve kaydetme penceresi yok; hiçbir sekmede "CNC aktar"
  düğmesi yok → modül tamamen erişilemez.

### H15. Ölü kod ve kullanılmayan modüller
Arayüzden erişilemeyen modüller: `dxf_export`, `unfolding` (DXF'ten
büküm algılama!), `jobs` (iş geçmişi), `bend_sequence` (FOLD kartları,
ölçüm ve K öğrenme), `springback` (462 satır, arayüz `core.springback`
kaba formülünü kullanıyor), `custom_tool`, `machine` (makine seçimi
çarpışma/maliyet dışında kullanılmıyor). Bunlar projenin en değerli
parçaları ama kullanıcı göremiyor.

---

## 4. ESA S640 için eksik olan (asıl hedef)

Kontrol ünitesi ESA S640: 15" dokunmatik, 2B grafik, 4 (opsiyon 6) eksen,
otomatik sıra ve kuvvet/crowning hesabı, ofline PC yazılımı, USB/Ethernet
ile program aktarma. Kendi kapalı program formatını kullanır; genel
G-code kabul etmez. Bu nedenle "G-code üret" yaklaşımı bu tezgaha uymaz.

Katla'da eksik olanlar:

1. **ESA S640 çıktı biçimi yok.** — **kısmen yapıldı (2026-12-09):**
   `esa_export.py` artık tek sayfalık operatör kurulum föyü (PDF) ve
   düz açınım (DXF) üretiyor. Başlıktaki **ESA föy** düğmesi ikisini
   birlikte seçilen klasöre yazar. Föyde uyarı var: S640 G-code kabul
   etmez, değerler elle girilir. Eksik kalanlar:
   - operatör kurulum föyü: büküm no, X (dayama), açı, R/Z, ponsan ve
     kalıp kodu, tonaj, crowning, çevirme yönü;
   - makineye elle girilecek değerlerin tek sayfalık, büyük puntolu
     listesi (PDF + CSV); — **yapıldı:** `esa-s640-liste.pdf` (büyük
     puntolu) ve `esa-s640-adimlar.csv`;
   - DXF açınım (zaten `dxf_export` var) — S640 DXF içe alabilir.
2. **Takım kodu eşlemesi.** — **yapıldı (2026-12-15):** Katla kodları
   tezgahtaki gerçek ponsan/kalıp numaralarına `~/.katla/tool-map.json`
   dosyasıyla eşlenir (`katla/tool_map.py`). Eşleme ESA S640 föyünde,
   büyük puntolu listede, adımlar CSV'sinde ve DXF bilgi bloğunda
   kullanılır; eşlemesi olmayan kod olduğu gibi yazılır. Föy ve büyük
   listede eşlenen takım "tezgah no (Katla kodu)" olarak yazılır
   (ör. `P-100 (PR-01)`).
3. **Makine profili yok.** ESA S640 takılı presin gerçek açıklıkları,
   dayama parmakları, R/Z eksenleri, crowning tablosu girilemiyor;
   `MACHINES` listesi örnek/jenerik.
4. **Açı düzeltme öğrenmesi.** — **yapıldı (2026-12-09, temel):**
   Başlıktaki **Açı öğren** düğmesi ölçülen büküm açısını sorar,
   düzeltmeyi (hedef − ölçülen) `~/.katla/esa-angle.json` dosyasına
   malzeme + kalınlık + V anahtarıyla yazar. Sonraki föylerde düzeltme
   "Öğrenilen açı düzeltmesi" satırı olarak ve DXF bilgi bloğunda
   görünür. Büküm başına öğrenme de var (düğme önce büküm numarasını
   sorar); föyde "Düzeltme (°)" kolonunda görünür.
   **Crowning (bomba) ve çevirme yönü:** Katla hesaplamaz; föyde, büyük
   puntolu listede, adımlar CSV'sinde, `OKU-BENI.txt` ve DXF bilgi
   bloğunda "S640 kendi hesaplar" satırı olarak yazılır (fizik varsayımı
   yok).
5. **Aktarım adımı.** — **yapıldı (2026-12-09):** `export_job` seçilen
   klasöre beş dosyalık USB paketi yazar: kurulum föyü, büyük puntolu
   liste, adımlar CSV, düz açınım DXF ve `OKU-BENI.txt`.

---

## 5. Eksik özellikler (hedefe göre, öncelik sırası)

1. Maliyet ve simülasyon sekmelerini çalışır hale getir (H1, H2).
2. Simülasyonu gerçek animasyon yap: `QTimer` ile kare kare oynat,
   duraklat/devam, adım adım, zaman çizelgesi. Şu an tek karede bitiyor.
3. Çarpışma sonucunu **çizimle** göster (ponson/kalıp/tutucu/makine
   siluetleri). Şu an yalnız metin. *(Simülasyon önizlemesi artık kalıp,
   dayama, ponson ve tablayı çiziyor; Eurostamp 2067 kalıbı dört V
   yuvasıyla (50/16/35/22) eklenmiş ve kullanılan yuva işaretli.)*
4. Büküm sırasını operatör diliyle ver: "1) parçayı çevir, kanat A
   dayamaya, 90°" + destek kolu yerleşimi.
5. DXF açınım ve DXF'ten büküm algılamayı arayüze bağla (kod hazır).
6. İş geçmişi / FOLD kartı / ölçüm → K öğrenme döngüsünü arayüze bağla.
7. Projeyi tam kaydet (makine, takım, tüm sekmeler) ve otomatik kayıt.
8. Hata yönetimi: `except Exception: print/traceback` yerine kullanıcıya
   anlaşılır Türkçe mesaj + günlük dosyası (`views.py` içinde en az 5 yer).
9. Testler: `tests/` unittest ile 43 test geçiyor, ancak `requirements.txt`
   yalnız PySide6 içeriyor; çalıştırma komutu README'de yok. Arayüz
   duman testi (`test_ui_smoke.py`) maliyet/simülasyon/şablon
   sekmelerini hiç açmıyor — bu yüzden H1–H3 fark edilmedi.
10. Paketleme: `build/` ve `dist/` eski (2 Aralık). Üç yerde ayrı sürüm
    dizesi (`__init__.py`, `main_window.APP_VERSION`, PyInstaller spec);
    tek kaynaktan okunmalı.
11. Küçük: `core.recommend_die` aralık dışında da "en yakın" V döndürür
    (uyarı yok); `SingleBend` V=0 için özel uyarı vermez;
    `springback` formülü kalınlık ve E kullanmaz.
12. `widgets.Field._format` tam sayıdaki sondaki sıfırları kırpıyordu
    (30 → "3", 1000 → "1"). **Düzeltildi:** kırpma yalnız ondalık
    kısımda yapılıyor.

---

## 6. Önerilen sıra

| Adım | İş | Etki |
|---|---|---|
| 1 | H1–H3 import/NameError düzeltmeleri | 3 sekme açılır |
| 2 | H2 simülasyon animasyonu + doğru kuvvet (H7) | Simülasyon gerçek olur |
| 3 | H8–H11 hesap ve çizim tutarlılığı | Güvenilir sayı |
| 4 | ESA S640 föy + DXF + takım eşleme | Tezgaha aktarılabilir çıktı |
| 5 | Çarpışma çizimi, operatör sırası, DXF/iş geçmişi arayüzü | Asıl ürün değeri |
| 6 | Tam proje kaydı, birim yayma, hata yönetimi, testler | Günlük kullanım |

---

## 7. 2026-12-15 düzeltme turu

Aşağıdaki maddeler bu turda kapatıldı (84 test geçiyor):

- "V kalıbı öner" düğmesi: kaldırılan `die_combo` alanı silindi; düğme V değerini önerip yeniliyor.
- PDF: 9 sekmenin tamamında `export_pdf` var. Çarpışma, Optimizasyon, Maliyet,
  Simülasyon, Şablonlar ve Malzemeler için `report.export_text` eklendi.
- Birim: `_set_unit` artık tüm sekmeleri çağırıyor. Çarpışma, Optimizasyon,
  Maliyet ve Simülasyon için `set_unit` eklendi; hesaplar `_to_mm()` ile mm'ye çevriliyor.
- Proje kaydı: `_state`/`_restore` tüm sekmeleri kapsar (takım kodları, çarpışma,
  optimizasyon, maliyet, simülasyon, şablon seçimi, malzeme karşılaştırma).
- Çarpışma/Optimizasyon/Maliyet `refresh()` artık hesabı yeniler; Maliyet'teki
  çift tanım kaldırıldı.
- "Yeni Proje Oluştur" parametre diyaloğu ile şablonu ilgili sekmeye uygular.
  "Yeni Malzeme Ekle" diyaloğu malzemeyi kaydedip tabloyu tazeler.
- Maliyet: genişlik, ponsan ve kalıp kodu `estimate_total_cost`'a geçiyor; sonuç
  ham liste yerine okunur satırlar.
- Simülasyon: kare kaydı dosya penceresi + bilgi/uyarı iletisi kullanır;
  "Devam Et" düğmesi duraklatılan oynatmayı sürdürür.
- Optimizasyon çıktısı dayama X değerinin ön değer olduğunu, R/Z ve yönü
  ESA S640'ın kendi hesapladığını yazar.
- Paket: `BendDirection` tek tanım (`unfolding`), `ToolStyle` tek kaynak
  (`machine`), `__all__` tekrarları temizlendi.
- DXF ve CNC modülleri başlık düğmeleriyle arayüze bağlandı.
- `traceback.print_exc` ve `print` hata çıktıları kaldırıldı; kullanıcıya ileti gösterilir.
- Toplu işlem ilerleme satırı her parça için bir kez yazılır.
- README, bu belge ve `tools/version_info.txt` güncellendi.
- Test: `test_tabs_switch` 9 sekmeyi gezer; PDF testi tüm sekmeleri sınar.

Arayüzde hâlâ düğmesi olmayan modüller: `unfolding` (DXF'ten büküm algılama),
`jobs` (iş geçmişi görüntüleme; toplu işlem içinde kullanılır), `bend_sequence`,
`springback` (detaylı model), `custom_tool` (özel takım tasarımı).
