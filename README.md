# Mobil Uygulama İzin ve Gizlilik Analiz Sistemi

Android uygulamalarının Google Play Store üzerindeki izin taleplerini canlı olarak sorgulayan, hassas erişimleri (konum, mikrofon, kamera, rehber, depolama, SMS/telefon) sınıflandıran ve **0–100 ölçeğinde Gizlilik Risk Skoru** hesaplayan katmanlı web ve masaüstü analiz platformudur.

Ortak bir Python çekirdeği (`core/`) üzerine kurulu olan sistem; **Streamlit** tabanlı canlı web arayüzü ve **CustomTkinter + PyInstaller** ile paketlenmiş kurulumsuz Windows masaüstü (`.exe`) uygulaması olarak çalışır.

## Proje Bağlantıları

- **Canlı Web Uygulaması (Streamlit):** https://mobil-izin-gizlilik.streamlit.app/ *(Ücretsiz barındırma nedeniyle hareketsizlikte uyku moduna geçebilir; açılış ekranındaki butonla yeniden başlatılabilir.)*
- **Windows Masaüstü Sürüm (`v1.0.0 .exe`):** https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi/releases/tag/v1.0.0
- **Google Colab Analiz ve Test Defteri:** https://colab.research.google.com/drive/1ycNDJpNFHJ4fwcqJ2rQQ0VKfSMKIxRmr?usp=sharing
- **Overleaf IEEE Makalesi (Görüntüleme):** https://www.overleaf.com/project/6b30222c75e6ed117c424632/share#7c330b2d9ebda1feaba9d61fde7c5ac9e124a257f3e09114

## Özellikler

- **Canlı Google Play Store Sorgulama:** Mağaza bağlantısı (URL) veya Android paket adı (örn. `com.spotify.music`) ile güncel izin ve meta veri çekme.
- **Çift Dilli Hassas İzin Tespiti:** Türkçe ve İngilizce izin açıklamalarında 61 anahtar kelimelik otomatik sınıflandırma (6 hassas grup).
- **Gizlilik Risk Skorlaması (0–100):** Temel hassas erişimler (Konum: 15, Mikrofon: 15, Rehber: 13, Kamera: 12), hassas izin yoğunluğu (`min(adet × 4,5; 27)`), toplam izin kapsamı (`min(adet × 1,0; 18)`) ve ek gruplar (Depolama: +2, SMS/Telefon: +4) ile **Düşük** (`< 35`), **Orta** (`35–64,9`) ve **Yüksek** (`>= 65`) risk etiketlemesi.
- **Kalıcı SQLite Kütüphanesi ve Önbellek (Fallback):** `kutuphane.db` içinde 20 başlangıç uygulaması, Upsert mantığıyla kaydetme/güncelleme, silme ve ağ hatasında önbellekten kayıt gösterme.
- **Karşılaştırma ve Görselleştirme:** Seçilen uygulamalar ve kategori ortalamaları için etkileşimli matrisler ile Matplotlib grafikleri.
- **CSV Dışa Aktarma:** Kaydedilen kütüphane verilerini hem web hem masaüstü arayüzünden tek tıkla dışa aktarma.
- **Otomatik Test Altyapısı:** Çekirdek modüller `pytest` ile 16 senaryoda doğrulanmıştır.

## Kullanılan Kütüphaneler

| Kütüphane | Kullanım Amacı | Bulunduğu Dosya |
| --- | --- | --- |
| `streamlit` | Canlı web arayüzü ve etkileşimli bileşenler | `requirements.txt` |
| `pandas` | Veri seti okuma, tablo yönetimi ve kategori istatistikleri | `requirements.txt` |
| `numpy` | Grafik eksenleri ve sayısal dizi hesapları | `requirements.txt` |
| `matplotlib` | Karşılaştırma ve kategori analiz grafikleri | `requirements.txt` |
| `google-play-scraper` | Google Play Store'dan canlı meta veri ve izin çekme | `requirements.txt` |
| `pytest` | Otomatik birim, entegrasyon, kara/beyaz kutu testleri | `requirements.txt` |
| `customtkinter` | Modern masaüstü arayüzü | `requirements-desktop.txt` |
| `pillow` | Masaüstü uygulamasında uygulama simgesi işleme | `requirements-desktop.txt` |
| `pyinstaller` | Tek dosya Windows `.exe` paketleme | `requirements-desktop.txt` |
| `sqlite3` (standart) | Yerel kalıcı veritabanı (`kutuphane.db`) ve önbellek | Python standart kütüphanesi |

## Mimari ve Dosya Yapısı

```text
mobil-uygulama-gizlilik-analizi/
├── core/
│   ├── __init__.py        # Paket dışa aktarım arayüzü
│   ├── models.py          # Uygulama, ErisimIzni, RiskAnalizi ve Kategori modelleri
│   ├── scraper.py         # URL/paket adı doğrulama, ScrapeSonucu ve PlayStoreBaglantiHatasi
│   ├── analyzer.py        # TR/EN hassas izin tespiti, risk skoru ve karşılaştırma
│   ├── database.py        # SQLite (kutuphane.db) KutuphaneVeritabani sınıfı (seeding, CRUD, Upsert)
│   └── paths.py           # Kaynak kod ve .exe için dinamik dosya yolu yönetimi
├── data/
│   └── mobil_uygulama_izinleri.csv   # 20 uygulamalık başlangıç veri seti (10 Sosyal Medya, 10 Mobil Oyun)
├── ornek_ciktilar/        # Grafik, web, masaüstü ve pytest örnek çıktıları
├── tests/
│   └── test_core.py       # 16 otomatik birim, entegrasyon, kara kutu ve beyaz kutu testi
├── web_app.py             # Streamlit web arayüzü (fonksiyon tabanlı)
├── desktop_app.py         # CustomTkinter masaüstü arayüzü (MobilGizlilikMasaustu sınıfı)
├── build_exe.bat          # Windows .exe otomatik PyInstaller derleme betiği
├── requirements.txt       # Web / ortak çekirdek bağımlılıkları
└── requirements-desktop.txt # Masaüstü ve PyInstaller bağımlılıkları
```

## Başlangıç Veri Seti Bulguları (n = 20)

| Ölçüt | Sosyal Medya (n = 10) | Mobil Oyun (n = 10) | Oran / Fark |
| --- | :---: | :---: | :---: |
| Ort. Toplam İzin | 13,3 | 6,1 | 2,18 kat |
| Ort. Hassas İzin | 5,3 | 1,5 | 3,53 kat |
| Ort. Risk Skoru | 86,75 | 18,55 | +68,20 puan |
| Hassas / Toplam Payı | %39,8 | %24,6 | +15,2 puan |
| Konum İzni Oranı | %80 | %0 | +80 puan |
| Mikrofon İzni Oranı | %90 | %30 | +60 puan |
| Kamera İzni Oranı | %100 | %10 | +90 puan |
| Rehber İzni Oranı | %100 | %0 | +100 puan |

Canlı doğrulama örnekleri:
- **Spotify (`com.spotify.music`):** 31 toplam izin, 11 hassas izin — **100,0 / 100 (Yüksek Risk)**
- **Subway Surfers (`com.kiloo.subwaysurf`):** 6 toplam izin, 0 hassas izin — **6,0 / 100 (Düşük Risk)**

## Örnek Çıktılar

### Kategori Bazlı Analiz Grafikleri (Google Colab, n = 20)
![Kategori Analiz Grafikleri](ornek_ciktilar/kategori_analiz_grafikleri.png)

### Canlı Web Arayüzü — Spotify Analizi (Streamlit)
![Web Canlı Analiz](ornek_ciktilar/web_canli_analiz.png)

### Web Arayüzü — WhatsApp ve Instagram Karşılaştırması
![Web Karşılaştırma](ornek_ciktilar/web_karsilastirma.png)

### Masaüstü Uygulama — Subway Surfers Analizi (.exe)
![Masaüstü Uygulama](ornek_ciktilar/masaustu_uygulama.png)

### PyTest Doğrulama Çıktısı (16/16 PASSED)
![PyTest Sonucu](ornek_ciktilar/pytest_sonucu.png)

## Kurulum ve Çalıştırma

### 1. Kurulumsuz Masaüstü Sürüm (Windows)
[Releases sayfasından](https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi/releases/tag/v1.0.0) `MobilGizlilikAnaliz.exe` (~84 MB) dosyasını indirip doğrudan çalıştırabilirsiniz.

### 2. Kaynak Koddan Çalıştırma
```bash
git clone https://github.com/yurtman421/mobil-uygulama-gizlilik-analizi.git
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
Doğrulama sonuçları:
- **Windows (Python 3.14.7, pytest-9.2.0):** `16 passed in 2.94s`
- **Google Colab Linux (Python 3.13.18, pytest-9.2.0):** `16 passed in 1.73s`

## Akademik Bilgi

- **Yazar:** Yusuf Yurtman (`361526024`)
- **Kurum:** Marmara Üniversitesi — Bilgisayar Programcılığı (Uzaktan Eğitim)
- **Ders:** Araştırma Yöntem ve Teknikleri
- **İletişim:** yusufyurtman@marun.edu.tr | yusufyurtman6@gmail.com
