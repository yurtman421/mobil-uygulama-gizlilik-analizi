"""Mobil Uygulama İzin ve Gizlilik Analiz Sistemi - Ortak Çekirdek (Core) Paketi."""

from core.analyzer import (
    HASSAS_IZIN_ANAHTARLARI,
    hassas_kategori_bul,
    hesapla_risk_skoru,
    izinleri_analiz_et,
    kategori_istatistikleri,
    risk_seviyesi_belirle,
    uygulamalari_karsilastir,
)
from core.database import KutuphaneVeritabani
from core.models import ErisimIzni, Kategori, RiskAnalizi, Uygulama
from core.paths import get_app_dir, get_bundle_dir, get_csv_path, get_db_path, get_resource_path
from core.scraper import (
    PlayStoreBaglantiHatasi,
    ScrapeSonucu,
    paket_adi_ayikla,
    uygulama_bilgisi_cek,
)

__all__ = [
    "ErisimIzni",
    "Kategori",
    "RiskAnalizi",
    "Uygulama",
    "KutuphaneVeritabani",
    "PlayStoreBaglantiHatasi",
    "ScrapeSonucu",
    "HASSAS_IZIN_ANAHTARLARI",
    "hassas_kategori_bul",
    "hesapla_risk_skoru",
    "izinleri_analiz_et",
    "kategori_istatistikleri",
    "risk_seviyesi_belirle",
    "uygulamalari_karsilastir",
    "paket_adi_ayikla",
    "uygulama_bilgisi_cek",
    "get_app_dir",
    "get_bundle_dir",
    "get_csv_path",
    "get_db_path",
    "get_resource_path",
]
