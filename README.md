# Link Budget & LoRa Bant Genişliği Hesaplayıcı

RF/telsiz sistem mühendisleri için Python + Tkinter ile yazılmış, **iki sekmeli**
masaüstü hesap aracı. Harici bağımlılık gerektirmez (sadece standart kütüphane).

## Sekmeler

### 1) Link Budget
Genel amaçlı RF link budget hesabı (LoRa, ISM band, Wi-Fi, mikrodalga link vb. için kullanılabilir):

- **FSPL** (Free Space Path Loss): `32.44 + 20·log10(d_km) + 20·log10(f_MHz)`
- **EIRP** = Ptx − TX kablo kaybı + TX anten kazancı
- **RSL** (Received Signal Level) = EIRP − Toplam Yol Kaybı + RX anten kazancı − RX kablo kaybı
- **Link Margin** = RSL − RX Hassasiyeti − İstenen Fade Margin
- Durum değerlendirmesi: Güçlü / Yeterli / Sınırda / Başarısız
- "LoRa hassasiyetini buraya aktar" butonuyla 2. sekmede hesaplanan RX
  hassasiyeti otomatik olarak bu sekmeye aktarılabilir.

### 2) LoRa / SF Bant Genişliği Analizi
Spreading Factor (SF6–SF12), bant genişliği (7.8 kHz – 500 kHz), coding rate
ve payload byte sayısına göre:

- **Time on Air (ToA)** — Semtech AN1200.13 resmi formülüyle (preamble + payload sembol sayısı dahil)
- **Sembol süresi / sembol hızı / bit hızı**
- **Low Data Rate Optimization (DE)** otomatik eşik kontrolü (Ts ≥ 16 ms)
- **Tahmini RX hassasiyeti**: `-174 dBm/Hz + 10·log10(BW) + NF + SNR_gerekli(SF)`
- **Duty-cycle kapasitesi**: EU868 %1 / %0.1 / %10 gibi bölgesel kısıtlara göre
  saatte gönderilebilecek max paket sayısı ve paketler arası minimum süre

## Dosya yapısı

```
link_budget_calculator.py   # Tkinter GUI (2 sekme)
rf_engine.py                 # Saf hesap fonksiyonları (GUI'den bağımsız)
test_rf_engine.py            # Bağımsız doğrulama testleri (bilinen referans değerlerle)
requirements.txt             # Sadece exe paketleme için (pyinstaller)
build_exe.bat                # Windows'ta .exe üretmek için tek tık betiği
```

Hesap motorunun (`rf_engine.py`) GUI'den ayrı tutulmasının sebebi: formülleri
bağımsız test edebilmek ve aynı motoru başka bir arayüzde (CLI, web, vb.)
yeniden kullanabilmek.

## Çalıştırma (kaynak koddan)

```bash
python3 link_budget_calculator.py
```

Windows'ta Python kurulu değilse [python.org](https://python.org)'dan
kurup "Add Python to PATH" seçeneğini işaretlemeniz yeterli — ek bir
kütüphane kurmanıza gerek yok (tkinter Python ile birlikte gelir).

## Testleri çalıştırma

```bash
python3 test_rf_engine.py
```

Testler, SF7/BW125/20 byte paket için ToA = 56.576 ms gibi yaygın olarak
bilinen LoRa referans değerleriyle karşılaştırma yapar.

## .exe üretme (Windows)

PyInstaller **çapraz derleme yapmaz** — yani Linux/Mac üzerinde Windows
.exe üretilemez. `.exe` üretmek için gerçek bir Windows makinesi veya VM
üzerinde şu adımları izleyin:

```powershell
pip install -r requirements.txt
pyinstaller --onefile --windowed --name "LinkBudgetCalculator" link_budget_calculator.py
```

veya doğrudan repodaki `build_exe.bat` dosyasına çift tıklayın. Üretilen
dosya `dist\LinkBudgetCalculator.exe` altında olacaktır.

> Not: `--windowed` bayrağı konsol penceresini gizler (GUI uygulaması
> olduğu için). Konsol çıktısını da görmek isterseniz bu bayrağı kaldırın.

## Mühendislik notları / varsayımlar

- FSPL modeli düz arazi/LOS (line-of-sight) varsayar; NLOS, difraksiyon,
  bina penetrasyonu gibi kayıplar **"Ek Kayıplar"** alanına elle girilmelidir.
- LoRa SNR eşik tablosu SX127x ailesi datasheet değerlerine dayanır ve
  BW'den bağımsız yaklaşık kabul edilir — saha koşullarında ölçümle
  doğrulanmalıdır.
- Gürültü rakamı (NF) varsayılan 6 dB'dir; kullandığınız alıcı chip'inin
  datasheet değeriyle güncelleyin (SX1276 tipik NF ≈ 6 dB).
- Duty-cycle bölgesel değerleri bilgilendirme amaçlıdır; ETSI EN 300 220
  veya bulunduğunuz bölgenin güncel regülasyonunu esas alın.

## Lisans

MIT — dilediğiniz gibi kullanın, değiştirin, dağıtın.
