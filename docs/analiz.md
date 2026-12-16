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

Aşağıdaki maddeler bu turda kapatıldı (o tarihte 84 test geçiyordu; güncel
sayı §12'de):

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

---

## 8. 2026-12-16 yeniden denetim

89 birim/duman testi geçiyor, ancak aşağıdaki hatalar testlerde yakalanmıyor.
Hepsi ekransız sınama betiğiyle tek tek doğrulandı; kod değiştirilmedi.

### P0 — özellik var görünüyor, iş yapmıyor

1. **Toplu işlem çıktı üretmiyor.** `BatchProcessor._generate_outputs`
   içindeki `pdf`, `dxf`, `cnc` dalları yalnız `pass`. `run_batch` her parça
   için "hazır" yazıyor ve durum `done` oluyor; klasörde yalnız
   `batch_report.json` var (tek parçalı sınamada doğrulandı: `dosyalar:
   ['probe\batch_report.json']`). İşler `JobStore`'a da kaydedilmiyor.
   Ayrıca CSV örnek metni `kalınlik=3` gibi Türkçe anahtar kullanıyor;
   şablon parametreleri `thickness`, `material` gibi İngilizce adlarla
   aranıyor, yani bu değerler sessizce yok sayılıyor. Şablon listesindeki
   "Toplu Isleme (Batch)" seçilirse `JobType("batch")` hata verir.
2. **Maliyet sekmesi girdileri toplamı değiştirmiyor.** `Genel toplam`
   büküm 3 → 9, kurulum 30 → 120 dk, hurda %5 → %50 değişimlerinde aynı
   kaldı (10.421,43 TL). Nedenleri: profil hep 1 bükümlü
   `corner_bend_l` ile kuruluyor (`bend_count` yalnız bölmede kullanılıyor);
   `estimate_machine_time` kurulumu sabit 30 dk alıyor; kurulum maliyeti
   sabit 350 TL; `estimate_total_cost` aldığı `scrap_rate` parametresini
   hiç kullanmıyor (hurda iki yerde sabit %5). Ayrıca malzeme uzunluğu
   `leg_a = uzunluk`, `leg_b = uzunluk/2` alınarak üretiliyor; 2000 mm sac
   için açınım ≈ 2994 mm çıkıyor, malzeme maliyeti ~%50 fazla. Kg başına
   kutucuğu yoğunluğu hep 7850 alıyor (alüminyum/paslanmaz yanlış).
3. **Maliyet kutucukları üst üste biniyor.** `t_handling` ve `t_overhead`
   aynı ızgara hücresine (1, 2) eklenmiş; ekranda geometrileri aynı
   `(1012, 77, 166, 56)` — biri diğerinin üstünü kapatıyor.
4. **Malzeme karşılaştırması 1000 kat yanlış.**
   `MaterialDatabase.material_cost_comparison` ağırlığı
   `hacim * (yoğunluk / 1000)` ile hesaplıyor; 3 mm 1000×1000 S235 için
   23,55 kg yerine 0,02355 kg, maliyet 2.001,75 TL yerine 2,00 TL
   buluyor. Listede seçilebilen 1.4401, 6061 ve CU-ETP için fiyat kaydı
   yok; sonuç sessizce boş dönüyor. Eklenen yeni malzemenin de fiyatı
   olmadığı için karşılaştırmada hiç görünmüyor.
5. **İnç modunda ESA föyü yanlış değer yazıyor.** `MainWindow._esa_job`
   alanları `_to_mm()` ile çevirmeden kullanıyor. 3 mm / 50 mm / V24 iken
   inç moduna geçilince ESA işi kalınlık 0,1181 mm, kanat 1,9685 mm, V
   0,9449 mm oluyor; föy, liste, CSV ve DXF yanlış birime göre dolar.
6. **Koni ve diğer sekmelerde ESA/DXF/CNC yanlış parçayı alıyor.**
   `_esa_job` ve `_etkin_parca` yalnız sekme 1 (Profil) ile sekmeyi ayırıyor;
   diğer her sekmede Büküm sekmesinin değerleri kullanılıyor. Koni
   sekmesinde ESA föyü "Tek büküm" üretiyor, DXF/CNC de Büküm sekmesinin
   parçasını veriyor (sınamada Koni ve Büküm kenar listeleri aynı çıktı).
   Profil sekmesinde ponsan/kalıp da Büküm sekmesinden alınıyor.
7. **Optimizasyon hedefi hiçbir şeyi değiştirmiyor.** `min_collisions`,
   `min_cycle_time`, `min_bg_moves` seçimlerinde çıktı birebir aynı
   (sınamada doğrulandı). `_evaluate_order` çarpışma cezasını sabit 0
   bırakıyor, `config.goal` hiç kullanılmıyor, tüm permütasyonlar
   denenmiyor (yalnız 5 sezgisel sıra), takım değişimi sabit 0.
8. **Simülasyon "Hız Çarpanı" ters çalışıyor.** Hız 1 / 2 / 4 iken kare
   sayısı 162 / 325 / 651, oynatma süresi 5,4 / 10,8 / 21,7 sn oluyor;
   büyük çarpan animasyonu hızlandırmıyor, uzatıyor. `_generate_sheet_polygon`
   ayrıca yarıçap/kalınlığı kullanıcıdan değil sabit `3.0 + 1.5`'ten alıyor.

### P1 — eksik / kısmen çalışan

- **Çarpışma raporu**: her büküm adımında parçanın tamamı için aynı poligon
  kullanılıyor; aynı çakışma her bükümde tekrar listeleniyor (varsayılan
  U profil: 5 hata, 6 uyarı, çoğu tekrar). Backgauge konumları hiç
  verilmiyor, bu yüzden dayama çarpışması hep boş. Profil tipi, parametre,
  ponsan/kalıp/makine değişince `refresh` bağlı değil; yalnız düğme ya da
  kalınlık/V/R/malzeme değişimi yeniliyor. Çizim yok, yalnız metin var.
- **Birim yayılımı**: `MaterialTab` ve `TemplatesTab` içinde `set_unit` yok.
  İnç modunda malzeme karşılaştırma alanları 3,0 mm olarak kalıyor ve
  hesap mm'ye çevrilmiyor. Ayrıca şablon diyalogundaki mm değerleri inç
  modunda doğrudan alanlara yazılıyor (25,4 kat hata).
- **Kaydet/Aç**: malzeme karşılaştırmasındaki seçili nüanslar, toplu işlem
  CSV metni ve günlüğü kaydedilmiyor (`state materials` yalnız ölçüleri
  içeriyor).
- **Profil sekmesi CNC**: ponsan/kalıp kodları Büküm sekmesinden alınıyor;
  Büküm sekmesinde seçim yoksa CNC çıktısında `PUNCH`/`DIE` satırı olmuyor.
- **Malzeme sekmesi**: yalnız malzeme eklenebiliyor; düzenleme/silme ve
  fiyat ekleme yok. Fiyatsız yeni malzeme tabloda "—" ve karşılaştırmada
  görünmüyor.
- **Belge**: README ve bu belgenin §7 başlığı 84 test diyor; güncel sayı 89.

---

## 9. 2026-12-16 P0 düzeltmeleri

§8'deki P0 maddeleri düzeltildi; 102 test geçiyor (`test_p0_fixes.py` yeni).

- **Toplu işlem**: PDF, DXF ve CNC çıktıları gerçekten yazılıyor; işler
  `JobStore`'a kaydediliyor. CSV'de Türkçe parametre adları (`kalınlık`,
  `malzeme`, `kalıp` vb.) şablon alanlarına çevriliyor. Eksik parametreler
  şablonun varsayılanını alıyor. "Toplu Isleme (Batch)" şablonu artık hata
  vermiyor, `legs_csv` ilk kanat çiftini kullanıyor.
- **Maliyet**: Büküm sayısı, kurulum süresi ve hurda oranı toplamı gerçekten
  değiştiriyor; malzeme uzunluğu sac uzunluğu olarak alınıyor. Nakliye ve
  genel gider kutucukları artık üst üste binmiyor. Kg başına fiyat malzeme
  yoğunluğunu kullanıyor.
- **Malzeme karşılaştırması**: Ağırlık `hacim × yoğunluk` olarak hesaplanıyor
  (1000 kat hata giderildi). 1.4401, 6061 ve CU-ETP için örnek fiyatlar eklendi;
  fiyatı olmayan yeni malzemeler varsayılan fiyatla karşılaştırmada görünüyor.
- **Birim / inç**: Malzeme sekmesi birim değişimine katılıyor; şablon
  değerleri inç modunda çevriliyor; ESA işi alanları mm'ye çeviriyor.
- **Koni çıktıları**: Koni sekmesinde DXF gerçek koni açınımını (sektör)
  yazıyor. CNC ve ESA föyü koni için büküm dosyası üretmiyor, açıklayıcı
  ileti gösteriyor.
- **Optimizasyon**: Tüm sıralamalar deneniyor (sınır `max_permutations`),
  gerçek çarpışma raporu ve takım değişimi hesaplanıyor, hedef ağırlıkları
  (`min_collisions`, `min_bg_moves`, `min_tool_changes`, `min_cycle_time`)
  uygulanıyor. `ProfileCalculation.params` artık kalınlık/yarıçap/V/malzeme
  değerlerini içeriyor.
- **Simülasyon**: Hız çarpanı kare sayısını azaltarak oynatmayı kısaltıyor;
  sac profili seçilen yarıçap ve kalınlığı kullanıyor.

---

## 10. 2026-12-16 P1 düzeltmeleri

§8'deki P1 maddeleri düzeltildi; 107 test geçiyor (`test_p1_fixes.py` yeni).

- **Çarpışma raporu**: Aynı çarpışma türü ve açıklaması artık raporda bir kez
  görünüyor. Parça profili bir kez üretiliyor. Dayama (backgauge) X konumları
  verilmediyse her bükümün kanat boyuna göre hesaplanıp kontrol ediliyor.
  Profil tipi, parametreler, ponsan/kalıp, tutucu ve makine değişince rapor
  kendiliğinden tazeleniyor.
- **Birim desteği**: `TemplatesTab` birim değişimine katılıyor. Şablon
  diyalogları inç modunda mm alanlarını `(in)` başlığı ve inç değeriyle
  gösteriyor; onayda değer mm'ye çevrilip sekmeye yazılıyor.
- **Kaydet/Aç**: Malzeme karşılaştırmasındaki seçili nuanslar, şablon
  sekmesindeki toplu işlem şablonu, CSV girdisi ve işlem günlüğü ile profil
  sekmesinin ponsan/kalıp seçimi proje dosyasında saklanıyor.
- **Profil CNC takımları**: Profil sekmesine kendi ponsan ve kalıp seçimi
  eklendi. CNC ve ESA çıktıları profil sekmesinde seçili takımları kullanıyor;
  şablon uygulaması da bu takımları yazıyor.

---

## 11. 2026-12-16 kalan P1 düzeltmeleri

§8'de kalan iki P1 maddesi düzeltildi; 110 test geçiyor.

- **Malzeme düzenleme, silme ve fiyat**: Malzeme sekmesine Düzenle, Sil ve
  Fiyat Gir düğmeleri eklendi. Malzeme özellikleri güncellenebiliyor, malzeme
  silinebiliyor (bağlı fiyat kayıtları da siliniyor) ve TL/kg fiyatı
  yazılabiliyor. Yeni malzeme ve fiyat karşılaştırma listesinde hemen görünüyor.
  Veritabanı kaydı kategori/tür/birim enum değerlerini geri yükleyerek kalıcı
  oluyor.
- **Çarpışma raporu çizimi**: Çarpışma sekmesine kesit çizimi eklendi. Parça
  profili, ponsan, kalıp, tutucu, dayama parmakları, makine boğazı ve çarpışma
  işaretleri çiziliyor. Hata ve uyarı sayıları çizimde görünüyor.

---

## 12. 2026-12-16 kalan P2 düzeltmeleri

P2 maddeleri önem sırasına göre düzeltildi (o turda 118 test geçiyordu;
güncel sayı §13'te). `test_p2_fixes.py` yeni.

- **Belge / ekran taşmaları**: İstatistik kutucukları dar pencerede başlığı
  satıra kırıyor ve değer yazı boyutunu kutuya sığacak şekilde küçültüyor.
  Birim yazıları (`adet`, `kare/sn`) ve Müşteri/üzun başlıklar artık kırpılmıyor.
  Sekme düğmeleri ve üst başlık 1180 px en küçük pencerede sığıyor; uzun
  başlık ve ipucu metinleri `...` ile kısalıyor. README ve analiz belgesindeki
  test sayıları güncellendi.
- **Hata yönetimi**: `katla/error_log.py` eklendi. Arayüzdeki hatalar Türkçe
  iletiyle gösteriliyor ve `~/.katla/katla.log` dosyasına zaman damgası ve iz
  yığınıyla yazılıyor; yakalanmayan hatalar için genel hata yakalayıcı eklendi.
- **Kalan hesap eksikleri**: `recommend_die` 6t–10t aralığında standart V
  yoksa uyarı veriyor ve sıfır kalınlıkta boş liste dönüyor; `SingleBend`
  V=0 için açık uyarı veriyor; `springback` artık elastisite modülü ve büküm
  açısına göre de değişiyor. Arayüz ve komut satırı uyarıları gösteriyor.

---

## 13. 2026-12-16 malzeme veritabanı ile hesap motoru birleştirildi

122 test geçiyor (`test_material_unified.py` yeni).

- **Tek malzeme kaynağı**: `core.MATERIALS` artık Malzeme veritabanından
  türeyen salt okunur bir görünüm. Malzeme sekmesinde eklenen nüans kod
  adıyla tüm sekmelerin malzeme listesine gelir. Düzenlenen çekme/akma
  dayanımı, elastisite modülü ve yoğunluk büküm, profil, çarpışma,
  optimizasyon, maliyet ve animasyon hesaplarına geçer. Silinen nüans
  listelerden çıkar.
- **Fiyat tek kaynağı**: Maliyet sekmesi ve `estimate_material_cost` kg
  fiyatını Malzeme veritabanındaki fiyat kaydından okur; Malzeme sekmesinde
  girilen yeni fiyat maliyet hesabını hemen değiştirir. Yoğunluk da aynı
  kaynaktan gelir.
- **Anlık tazeleme**: Malzeme sekmesi değişiklikten sonra tüm sekmelerin
  malzeme listesini ve hesaplarını tazeler. Şablon diyalogları ve doğrulama
  yeni malzemeleri kabul eder. Kaydet/aç geri yüklemesi güncel listeyi kullanır.
- **K atlama katsayısı**: Nüans kaydına `k_offset` alanı eklendi; eski
  veritabanı dosyalarında kategoriye göre doldurulur.
