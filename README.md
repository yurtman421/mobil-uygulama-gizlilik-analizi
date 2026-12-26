# Mobil Uygulama İzin ve Gizlilik Analiz Sistemi

Android uygulamalarının Google Play Store üzerindeki izin taleplerini canlı olarak sorgulayan, hassas erişimleri (konum, mikrofon, kamera, rehber, SMS/telefon, depolama) sınıflandıran ve **0–100 ölçeğinde Gizlilik Risk Skoru** hesaplayan katmanlı web ve masaüstü analiz platformudur.

Ortak bir Python çekirdeği (`core/`) üzerine kurulu olan sistem; **Streamlit** tabanlı canlı web arayüzü ve **CustomTkinter + PyInstaller** ile paketlenmiş kurulumsuz Windows masaüstü (`.exe`) uygulaması olarak çalışır.

## Proje Bağlantıları

- **Canlı Web Uygulaması (Streamlit):** https://mobil-izin-gizlilik.streamlit.app/
- **Windows Masaüstü Sürüm (`v1.0.0 .exe`):** https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi/releases/tag/v1.0.0
- **Google Colab Analiz ve Test Defteri:** https://colab.research.google.com/drive/1ycNDJpNFHJ4fwcqJ2rQQ0VKfSMKIxRmr?usp=sharing
- **Overleaf IEEE Makalesi (Görüntüleme):** https://www.overleaf.com/project/6b30222c75e6ed117c424632/share#7c330b2d9ebda1feaba9d61fde7c5ac9e124a257f3e09114

## Özellikler

- **Canlı Google Play Store Sorgulama:** Mağaza bağlantısı (URL) veya Android paket adı (örn. `com.spotify.music`) ile güncel izin ve meta veri çekme.
- **Çift Dilli Hassas İzin Tespiti:** Türkçe ve İngilizce izin açıklamalarında anahtar kelime tabanlı otomatik sınıflandırma.
- **Gizlilik Risk Skorlaması:** 0–100 arası normalize edilmiş skor ve **Düşük / Orta / Yüksek** risk seviyesi etiketlemesi.
- **Kalıcı SQLite Kütüphanesi ve Önbellek (Fallback):** `kutuphane.db` içinde 20 başlangıç uygulaması, Upsert mantığıyla kaydetme/güncelleme, silme ve ağ hatasında önbellekten kayıt gösterme.
- **Karşılaştırma ve Görselleştirme:** Seçilen uygulamalar ve kategori ortalamaları için etkileşimli matrisler ile Matplotlib grafikleri.
- **CSV Dışa Aktarma:** Kaydedilen kütüphane verilerini tek tıkla dışa aktarma.
- **Otomatik Test Altyapısı:** Çekirdek modüllerin tamamı `pytest` ile doğrulanmıştır.

## Mimari ve Dosya Yapısı

```text
mobil-uygulama-gizlilik-analizi/
├── core/
│   ├── models.py          # Uygulama ve ErisimIzni veri modelleri
│   ├── scraper.py         # URL/paket adı doğrulama ve google-play-scraper sorgusu
│   ├── analyzer.py        # TR/EN hassas izin tespiti, risk skoru ve karşılaştırma
│   ├── database.py        # SQLite (kutuphane.db) seeding, CRUD ve Upsert işlemleri
│   └── paths.py           # Kaynak kod ve .exe için dinamik dosya yolu yönetimi
├── data/
│   └── mobil_uygulama_izinleri.csv   # 20 uygulamalik baslangic veri seti (10 Sosyal Medya, 10 Mobil Oyun)
├── tests/
│   └── test_core.py       # 16 otomatik birim ve entegrasyon testi
├── web_app.py             # Streamlit web arayüzü
├── desktop_app.py         # CustomTkinter masaüstü arayüzü
├── requirements.txt       # Web / ortak çekirdek bağımlılıkları
└── requirements-desktop.txt # Masaüstü ve PyInstaller bağımlılıkları
```

## Başlangıç Veri Seti Bulguları (n = 20)

| Ölçüt | Sosyal Medya (n = 10) | Mobil Oyun (n = 10) | Oran / Fark |
| --- | :---: | :---: | :---: |
| Ort. Toplam İzin | 13,3 | 6,1 | 2,18 kat |
| Ort. Hassas İzin | 5,3 | 1,5 | 3,53 kat |
| Hassas / Toplam Payı | %39,8 | %24,6 | +15,2 puan |
| Konum İzni Oranı | %80 | %0 | +80 puan |
| Mikrofon İzni Oranı | %90 | %30 | +60 puan |
| Kamera İzni Oranı | %100 | %10 | +90 puan |
| Rehber İzni Oranı | %100 | %0 | +100 puan |

Canlı doğrulama örnekleri:
- **Spotify (`com.spotify.music`):** 31 toplam izin, 11 hassas izin — **100,0 / 100 (Yüksek Risk)**
- **Subway Surfers (`com.kiloo.subwaysurf`):** 6 toplam izin, 0 hassas izin — **6,0 / 100 (Düşük Risk)**

## Kurulum ve Çalıştırma

### 1. Kurulumsuz Masaüstü Sürüm (Windows)
[Releases sayfasından](https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi/releases/tag/v1.0.0) `MobilGizlilikAnaliz.exe` (84 MB) dosyasını indirip doğrudan çalıştırabilirsiniz.

### 2. Kaynak Koddan Çalıştırma
```bash
git clone [https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi.git](https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi.git)
cd mobil-uygulama-gizlilik-analizi
pip install -r requirements.txt

# Web arayüzü
streamlit run web_app.py

# Masaüstü arayüzü (ek bağımlılıklarla)
pip install -r requirements-desktop.txt
python desktop_app.py
```

### 3. Otomatik Testleri Çalıştırma (PyTest)
```bash
python -m pytest -v
```
Son doğrulama çıktısı: **16 passed in 2.94s** (Python 3.14.7, pytest-9.2.0).

## Akademik Bilgi

- **Yazar:** Yusuf Yurtman
- **Kurum:** Marmara Üniversitesi — Bilgisayar Programcılığı (Uzaktan Eğitim)
- **Ders:** Araştırma Yöntem ve Teknikleri
- **İletişim:** yusufyurtman6@gmail.com
