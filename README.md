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
