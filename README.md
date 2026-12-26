# Mobil Uygulama İzin ve Gizlilik Analiz Sistemi

Popüler mobil uygulamaların ve Google Play Store'da yer alan herhangi bir Android uygulamasının talep ettiği sistem izinlerini analiz eden, **0–100 arası Gizlilik Risk Skoru** hesaplayan, verileri kalıcı **SQLite** kütüphanesinde saklayan ve karşılaştırmalı görselleştirmeler sunan akademik yazılım mühendisliği ve veri analizi projesidir.

Sistem, tek bir ortak Python çekirdeği (`core/`) üzerinden hem **Web Uygulaması (Streamlit)** hem de **Windows Masaüstü Uygulaması (CustomTkinter → PyInstaller `.exe`)** olarak çalışır ve **PyTest** ile otomatik olarak test edilir.

---

## Klasör ve Dosya Mimarisi

```text
mobil-uygulama-gizlilik-analizi/
├── core/
│   ├── __init__.py          # Ortak çekirdek paket dışa aktarımları
│   ├── paths.py             # Normal çalışma ve PyInstaller (--onefile / sys._MEIPASS) yol yönetimi
│   ├── models.py            # UML uyumlu OOP veri sınıfları (ErisimIzni, Uygulama, Kategori, RiskAnalizi)
│   ├── scraper.py           # Google Play URL ayrıştırma ve canlı veri/izin çekme + önbellek yedeği
│   ├── analyzer.py          # TR/EN hassas izin tespiti, 0-100 risk skoru ve karşılaştırma istatistikleri
│   └── database.py          # SQLite (kutuphane.db) yönetimi ve CSV başlangıç aktarımı (seeding)
├── data/
│   └── mobil_uygulama_izinleri.csv  # 20 popüler uygulama (10 Sosyal Medya, 10 Mobil Oyun)
├── tests/
│   └── test_core.py         # Çevrimdışı çalışan 10 bağımsız PyTest birim & entegrasyon testi
├── web_app.py               # 3 sekmeli Streamlit Web Uygulaması
├── desktop_app.py           # 3 ekranlı, çok iş parçacıklı CustomTkinter Masaüstü Uygulaması
├── requirements.txt         # Web / Core / Test / Streamlit Cloud uyumlu bağımlılıklar
├── requirements-desktop.txt # Masaüstü + PyInstaller paketleme bağımlılıkları
├── build_exe.bat            # Windows'ta tek tıkla MobilGizlilikAnaliz.exe derleme betiği
└── mobil_uygulama_izinleri.csv
```

---

## Temel Özellikler

1. **Canlı Google Play Store Analizi (`core/scraper.py`)**
   - Tam Google Play URL'si (`https://play.google.com/store/apps/details?id=com.whatsapp&hl=tr`) veya doğrudan paket adı (`com.whatsapp`) kabul eder.
   - Uygulamanın adı, geliştiricisi, kategorisi, puanı, simgesi ve izin listesini canlı çeker.
   - Ağ hatası veya geçici Play Store kısıtlaması yaşandığında çökmez; kullanıcıya Türkçe uyarı gösterir ve uygulama kütüphanedeyse SQLite önbelleğinden sunar.
2. **Hassas İzin Tespiti ve Gizlilik Risk Skoru (`core/analyzer.py`)**
   - Türkçe ve İngilizce izin metinlerini tarayarak **Konum, Mikrofon, Kamera, Rehber, Depolama ve SMS/Telefon** erişimlerini tespit eder.
   - 0–100 arası risk skoru ve seviye üretir:
     - **0 – 34.9:** `Düşük`
     - **35.0 – 64.9:** `Orta`
     - **65.0 – 100.0:** `Yüksek`
3. **Kalıcı SQLite Kütüphanesi (`core/database.py`)**
   - İlk açılışta `mobil_uygulama_izinleri.csv` içindeki 20 popüler uygulamayı otomatik olarak `kutuphane.db` veritabanına aktarır.
   - Mükerrer kayıtları `paket_adi` benzersiz anahtarıyla güvenli biçimde günceller (*upsert*), filtreleme/arama/silme ve CSV dışa aktarımını destekler.
4. **Çift Arayüz Desteği**
   - **Web Uygulaması (`web_app.py`):** Streamlit ile 3 ekranlı modern web arayüzü. `requirements.txt` dosyasında masaüstü paketleri bulunmadığı için Streamlit Community Cloud (Linux) üzerinde sorunsuz dağıtılır.
   - **Masaüstü Uygulaması (`desktop_app.py`):** CustomTkinter ile koyu/açık/sistem temalı arayüz, donmayı engelleyen arka plan `threading.Thread` sorgusu ve pencere içine gömülü `Matplotlib` (`FigureCanvasTkAgg`) grafikleri.

---

## Kurulum

### 1. Yalnızca Web / Çekirdek / Test Kurulumu
```bash
pip install -r requirements.txt
```

### 2. Masaüstü Uygulaması ve `.exe` Derleme Kurulumu (Windows)
```bash
pip install -r requirements-desktop.txt
```

---

## Çalıştırma Talimatları

### Web Uygulamasını Başlatma (Streamlit)
```bash
streamlit run web_app.py
```

### Masaüstü Uygulamasını Başlatma (CustomTkinter)
```bash
python desktop_app.py
```

### Tek Tıkla Windows `.exe` Oluşturma
Proje klasöründe `build_exe.bat` dosyasına çift tıklayın veya terminalden çalıştırın:
```bat
build_exe.bat
```
Derleme tamamlandığında çalıştırılabilir dosya `dist\MobilGizlilikAnaliz.exe` konumunda oluşturulur. Veritabanı (`kutuphane.db`) ilk çalıştırmada `.exe` dosyasının bulunduğu klasörde otomatik olarak oluşturulur.

### Otomatik Testleri Çalıştırma (PyTest)
Testler internet bağlantısına ihtiyaç duymadan (`unittest.mock` ve `tmp_path` ile) çalışır:
```bash
pytest -v
```
