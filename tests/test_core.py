"""Ortak çekirdek (core/) modülleri için çevrimdışı PyTest birim ve entegrasyon testleri."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from core.analyzer import (
    hesapla_risk_skoru,
    izinleri_analiz_et,
    kategori_istatistikleri,
    uygulamalari_karsilastir,
)
from core.database import KutuphaneVeritabani
from core.models import ErisimIzni, Kategori, RiskAnalizi, Uygulama
from core.paths import get_bundle_dir, get_db_path
from core.scraper import PlayStoreBaglantiHatasi, paket_adi_ayikla, uygulama_bilgisi_cek


# ----------------------------------------------------------------------
# 1. Geçerli Google Play URL'sinden paket adı ayıklama
# ----------------------------------------------------------------------
def test_gecerli_play_store_url_ayiklama():
    url = "https://play.google.com/store/apps/details?id=com.whatsapp&hl=tr&gl=TR"
    assert paket_adi_ayikla(url) == "com.whatsapp"

    url_semasiz = "play.google.com/store/apps/details?id=org.telegram.messenger&hl=en"
    assert paket_adi_ayikla(url_semasiz) == "org.telegram.messenger"


# ----------------------------------------------------------------------
# 2. Doğrudan paket adı girişini doğrulama
# ----------------------------------------------------------------------
def test_dogrudan_paket_adi_dogrulama():
    assert paket_adi_ayikla("com.instagram.android") == "com.instagram.android"
    assert paket_adi_ayikla("  com.supercell.brawlstars  ") == "com.supercell.brawlstars"


# ----------------------------------------------------------------------
# 3. Geçersiz veya boş URL verildiğinde hata fırlatma
# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "gecersiz_girdi",
    [
        "",
        "   ",
        "https://www.google.com/search?q=whatsapp",
        "https://play.google.com/store/apps/details?hl=tr",
        "https://play.google.com/store/apps/details?id=gecersizpaket",
        "tekparca",
        "123.456",
    ],
)
def test_gecersiz_url_veya_paket_hata_firlatir(gecersiz_girdi: str):
    with pytest.raises(ValueError):
        paket_adi_ayikla(gecersiz_girdi)


# ----------------------------------------------------------------------
# 4. Türkçe ve İngilizce izin metinlerinden hassas izin tespiti
# ----------------------------------------------------------------------
def test_turkce_ve_ingilizce_hassas_izin_tespiti():
    karisik_izinler = {
        "Yer": ["tam konum (GPS ve ağ tabanlı)"],
        "Microphone": ["record audio"],
        "Kamera": ["fotoğraf ve video çek"],
        "Contacts": ["read your contacts"],
        "Depolama": ["USB belleğinizin içeriğini okuma"],
        "Phone": ["read phone status and identity"],
        "Diğer": ["tam ağ erişimi", "titreşimi kontrol et"],
    }

    izin_listesi, analiz = izinleri_analiz_et(karisik_izinler)

    assert len(izin_listesi) == 8
    assert analiz.toplam_izin_sayisi == 8
    assert analiz.hassas_izin_sayisi == 6
    assert analiz.konum == 1
    assert analiz.mikrofon == 1
    assert analiz.kamera == 1
    assert analiz.rehber == 1
    assert analiz.depolama == 1
    assert analiz.sms_telefon == 1


# ----------------------------------------------------------------------
# 5. Gizlilik Risk Skoru ve seviyesi (Düşük / Orta / Yüksek) doğruluğu
# ----------------------------------------------------------------------
def test_gizlilik_risk_skoru_ve_seviyeleri():
    dusuk_skor, dusuk_seviye = hesapla_risk_skoru(
        toplam_izin_sayisi=4, hassas_izin_sayisi=1, konum=0, mikrofon=0, kamera=0, rehber=0
    )
    assert 0.0 <= dusuk_skor < 35.0
    assert dusuk_seviye == "Düşük"

    orta_skor, orta_seviye = hesapla_risk_skoru(
        toplam_izin_sayisi=9, hassas_izin_sayisi=3, konum=0, mikrofon=1, kamera=1, rehber=0
    )
    assert 35.0 <= orta_skor < 65.0
    assert orta_seviye == "Orta"

    yuksek_skor, yuksek_seviye = hesapla_risk_skoru(
        toplam_izin_sayisi=16, hassas_izin_sayisi=7, konum=1, mikrofon=1, kamera=1, rehber=1
    )
    assert 65.0 <= yuksek_skor <= 100.0
    assert yuksek_seviye == "Yüksek"

    sifir_skor, sifir_seviye = hesapla_risk_skoru(0, 0)
    assert sifir_skor == 0.0
    assert sifir_seviye == "Düşük"


# ----------------------------------------------------------------------
# 6. SQLite kütüphaneye yeni uygulama ekleme, okuma ve CSV seeding (CRUD)
# ----------------------------------------------------------------------
def test_sqlite_seeding_ve_crud(tmp_path: Path):
    db_file = tmp_path / "test_kutuphane.db"
    db = KutuphaneVeritabani(db_path=db_file, seed_from_csv=True)

    # Başlangıçta CSV'deki 20 uygulama otomatik yüklenmiş olmalı
    assert db.kayit_sayisi() == 20

    yeni_izinler = [
        ErisimIzni(ad="tam konum (GPS)", grup="Konum", hassas_mi=True, hassas_kategori="Konum"),
        ErisimIzni(ad="tam ağ erişimi", grup="Diğer", hassas_mi=False),
    ]
    skor, seviye = hesapla_risk_skoru(2, 1, konum=1)
    yeni_uyg = Uygulama(
        uygulama_adi="Test Harita",
        paket_adi="com.ornek.testharita",
        kategori="Haritalar",
        gelistirici="Örnek Yazılım",
        puan=4.5,
        izinler=yeni_izinler,
        risk_analizi=RiskAnalizi(
            toplam_izin_sayisi=2,
            hassas_izin_sayisi=1,
            konum=1,
            mikrofon=0,
            kamera=0,
            rehber=0,
            risk_skoru=skor,
            risk_seviyesi=seviye,
        ),
        kaynak="Canlı Sorgu",
    )

    kayit_id = db.uygulama_kaydet(yeni_uyg)
    assert kayit_id > 0
    assert db.kayit_sayisi() == 21

    okunan = db.paket_adiyla_getir("com.ornek.testharita")
    assert okunan is not None
    assert okunan.uygulama_adi == "Test Harita"
    assert okunan.konum == 1
    assert len(okunan.izinler) == 2

    # Silme kontrolü
    assert db.uygulama_sil("com.ornek.testharita") is True
    assert db.paket_adiyla_getir("com.ornek.testharita") is None
    assert db.kayit_sayisi() == 20


# ----------------------------------------------------------------------
# 7. Mükerrer kayıt (aynı paket_adi) durumunda güncelleme (upsert)
# ----------------------------------------------------------------------
def test_sqlite_mukerrer_kayit_upsert(tmp_path: Path):
    db = KutuphaneVeritabani(db_path=tmp_path / "upsert.db", seed_from_csv=False)

    ilk = Uygulama(
        uygulama_adi="Örnek Uygulama v1",
        paket_adi="com.ornek.uygulama",
        kategori="Araçlar",
        risk_analizi=RiskAnalizi(
            toplam_izin_sayisi=3,
            hassas_izin_sayisi=0,
            konum=0,
            mikrofon=0,
            kamera=0,
            rehber=0,
            risk_skoru=3.0,
            risk_seviyesi="Düşük",
        ),
    )
    db.uygulama_kaydet(ilk)
    assert db.kayit_sayisi() == 1

    guncel = Uygulama(
        uygulama_adi="Örnek Uygulama v2",
        paket_adi="com.ornek.uygulama",
        kategori="Sosyal Medya",
        risk_analizi=RiskAnalizi(
            toplam_izin_sayisi=12,
            hassas_izin_sayisi=5,
            konum=1,
            mikrofon=1,
            kamera=1,
            rehber=1,
            risk_skoru=89.5,
            risk_seviyesi="Yüksek",
        ),
    )
    db.uygulama_kaydet(guncel)

    assert db.kayit_sayisi() == 1
    kayit = db.paket_adiyla_getir("com.ornek.uygulama")
    assert kayit is not None
    assert kayit.uygulama_adi == "Örnek Uygulama v2"
    assert kayit.risk_skoru == 89.5
    assert kayit.risk_seviyesi == "Yüksek"


# ----------------------------------------------------------------------
# 8. İki uygulama ve kategori bazlı ortalama karşılaştırma hesapları
# ----------------------------------------------------------------------
def test_uygulama_ve_kategori_karsilastirma(tmp_path: Path):
    db = KutuphaneVeritabani(db_path=tmp_path / "kars.db", seed_from_csv=True)
    df = db.dataframe_getir()

    kars = uygulamalari_karsilastir(df, ["WhatsApp", "Subway Surfers"])
    assert kars["en_riskli_uygulama"] == "WhatsApp"
    assert kars["en_guvenli_uygulama"] == "Subway Surfers"
    assert kars["risk_farki"] > 50.0
    assert len(kars["karsilastirma_df"]) == 2

    kat_df = kategori_istatistikleri(df)
    assert set(kat_df["kategori"]) == {"Sosyal Medya", "Mobil Oyun"}
    sosyal = kat_df.loc[kat_df["kategori"] == "Sosyal Medya"].iloc[0]
    oyun = kat_df.loc[kat_df["kategori"] == "Mobil Oyun"].iloc[0]

    # Sosyal Medya uygulamaları ortalama izin ve riskte Mobil Oyunlardan belirgin yüksek olmalı
    assert sosyal["ortalama_toplam_izin"] == pytest.approx(13.3, abs=0.05)
    assert oyun["ortalama_toplam_izin"] == pytest.approx(6.1, abs=0.05)
    assert sosyal["ortalama_risk_skoru"] > oyun["ortalama_risk_skoru"]


# ----------------------------------------------------------------------
# 9. Canlı Play Store bağlantısı başarısız olduğunda hata yakalama ve önbellek
# ----------------------------------------------------------------------
def test_canli_baglanti_hatasi_ve_onbellek_yedegi(tmp_path: Path):
    with patch("core.scraper.gplay_app", side_effect=ConnectionError("Ağ bağlantısı yok")):
        # Veritabanı verilmediğinde anlamlı Türkçe PlayStoreBaglantiHatasi fırlatılmalı
        with pytest.raises(PlayStoreBaglantiHatasi) as exc_info:
            uygulama_bilgisi_cek("com.whatsapp")
        assert "com.whatsapp" in str(exc_info.value)

        # Veritabanında kayıtlı uygulama varsa çökmeden önbellekten dönmeli
        db = KutuphaneVeritabani(db_path=tmp_path / "cache.db", seed_from_csv=True)
        sonuc = uygulama_bilgisi_cek("com.whatsapp", db=db)
        assert sonuc.onbellekten_mi is True
        assert sonuc.uygulama.paket_adi == "com.whatsapp"
        assert sonuc.uyari is not None


# ----------------------------------------------------------------------
# 10. Başarılı canlı sorgu (mock) + Kategori modeli ve PyInstaller yolları
# ----------------------------------------------------------------------
def test_canli_sorgu_basarili_mock_ve_yardimci_moduller(tmp_path: Path):
    sahte_app = {
        "title": "Demo Mesajlaşma",
        "developer": "Demo Corp",
        "genre": "Sosyal",
        "genreId": "SOCIAL",
        "score": 4.6,
        "icon": "https://example.com/icon.png",
    }
    sahte_izinler = {
        "Konum": ["yaklaşık konum (ağ tabanlı)"],
        "Mikrofon": ["ses kaydet"],
        "Diğer": ["tam ağ erişimi"],
    }

    with (
        patch("core.scraper.gplay_app", return_value=sahte_app),
        patch("core.scraper.gplay_permissions", return_value=sahte_izinler),
    ):
        sonuc = uygulama_bilgisi_cek("https://play.google.com/store/apps/details?id=com.demo.chat&hl=tr")

    assert sonuc.onbellekten_mi is False
    assert sonuc.uyari is None
    assert sonuc.uygulama.uygulama_adi == "Demo Mesajlaşma"
    assert sonuc.uygulama.kategori == "Sosyal Medya"
    assert sonuc.uygulama.konum == 1
    assert sonuc.uygulama.mikrofon == 1
    assert sonuc.uygulama.kamera == 0

    kat = Kategori(ad="Sosyal Medya")
    kat.uygulama_ekle(sonuc.uygulama)
    assert kat.uygulama_sayisi == 1
    assert kat.ortalama_toplam_izin() == 3.0

    # PyInstaller _MEIPASS yol çözümleme kontrolü
    with patch("sys.frozen", True, create=True), patch("sys._MEIPASS", str(tmp_path), create=True):
        assert get_bundle_dir() == tmp_path
    assert get_db_path(tmp_path / "ozel.db") == tmp_path / "ozel.db"
