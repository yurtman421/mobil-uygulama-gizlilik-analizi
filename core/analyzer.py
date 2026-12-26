"""Hassas izin tespiti, Gizlilik Risk Skoru hesaplama, karşılaştırma ve istatistik modülü."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

import pandas as pd

from core.models import ErisimIzni, RiskAnalizi

# Türkçe ve İngilizce hassas izin anahtar kelimeleri
HASSAS_IZIN_ANAHTARLARI: Dict[str, Tuple[str, ...]] = {
    "Konum": (
        "konum",
        "gps",
        "location",
        "coarse_location",
        "fine_location",
        "coğrafi",
        "cografi",
    ),
    "Mikrofon": (
        "mikrofon",
        "ses kaydet",
        "ses kaydı",
        "ses kaydi",
        "microphone",
        "record audio",
        "record_audio",
        "audio",
        "voice",
    ),
    "Kamera": (
        "kamera",
        "fotoğraf ve video çek",
        "fotograf ve video cek",
        "fotoğraf çek",
        "fotograf cek",
        "video çek",
        "video cek",
        "camera",
        "take pictures",
        "record video",
    ),
    "Rehber": (
        "rehber",
        "kişiler",
        "kisiler",
        "kişilerinizi",
        "kisilerinizi",
        "kişileri oku",
        "kişileri değiştir",
        "contacts",
        "read_contacts",
        "write_contacts",
        "address book",
    ),
    "Depolama": (
        "depolama",
        "fotoğraflar",
        "fotograflar",
        "medya",
        "dosyalar",
        "usb belleğ",
        "usb belleg",
        "harici depolama",
        "storage",
        "photos",
        "media",
        "external_storage",
    ),
    "SMS/Telefon": (
        "sms",
        "kısa mesaj",
        "kisa mesaj",
        "telefon",
        "arama kaydı",
        "arama kaydi",
        "çağrı",
        "cagri",
        "phone",
        "call_phone",
        "read_phone_state",
        "call log",
    ),
}

TR_LOWER_MAP = str.maketrans(
    {
        "İ": "i",
        "I": "ı",
        "Ş": "ş",
        "Ğ": "ğ",
        "Ü": "ü",
        "Ö": "ö",
        "Ç": "ç",
    }
)


def metni_normallestir(metin: str) -> str:
    """Türkçe karakter duyarlı küçük harfe çevirme işlemi yapar."""
    return metin.translate(TR_LOWER_MAP).lower().strip()


def hassas_kategori_bul(izin_metni: str, grup_adi: str = "") -> Optional[str]:
    """Verilen izin metni ve grup adını tarayarak hassas izin kategorisini döndürür."""
    birlesik = f"{metni_normallestir(grup_adi)} {metni_normallestir(izin_metni)}".strip()
    if not birlesik:
        return None

    for kategori, anahtarlar in HASSAS_IZIN_ANAHTARLARI.items():
        for anahtar in anahtarlar:
            if anahtar in birlesik:
                return kategori
    return None


def risk_seviyesi_belirle(risk_skoru: float) -> str:
    """0-100 arası risk skorunu Düşük / Orta / Yüksek seviyesine dönüştürür."""
    if risk_skoru >= 65.0:
        return "Yüksek"
    if risk_skoru >= 35.0:
        return "Orta"
    return "Düşük"


def hesapla_risk_skoru(
    toplam_izin_sayisi: int,
    hassas_izin_sayisi: int,
    konum: int = 0,
    mikrofon: int = 0,
    kamera: int = 0,
    rehber: int = 0,
    depolama: int = 0,
    sms_telefon: int = 0,
) -> Tuple[float, str]:
    """İzin metriklerinden 0-100 arası Gizlilik Risk Skoru ve risk seviyesi hesaplar.

    Ağırlıklandırma:
    - Temel hassas erişimler (Konum: 15, Mikrofon: 15, Rehber: 13, Kamera: 12 -> maks. 55)
    - Hassas izin yoğunluğu (adet * 4.5 -> maks. 27)
    - Toplam izin kapsamı (adet * 1.0 -> maks. 18)
    - Ek hassas gruplar (Depolama: +2, SMS/Telefon: +4; toplam skor 100 ile sınırlandırılır)
    """
    toplam = max(0, int(toplam_izin_sayisi))
    hassas = max(0, int(hassas_izin_sayisi))
    if toplam == 0 and hassas == 0 and not any((konum, mikrofon, kamera, rehber, depolama, sms_telefon)):
        return 0.0, "Düşük"

    temel_puan = (
        (15.0 if konum else 0.0)
        + (15.0 if mikrofon else 0.0)
        + (12.0 if kamera else 0.0)
        + (13.0 if rehber else 0.0)
    )
    hassas_puan = min(hassas * 4.5, 27.0)
    toplam_puan = min(toplam * 1.0, 18.0)
    ek_puan = (2.0 if depolama else 0.0) + (4.0 if sms_telefon else 0.0)

    skor = round(min(100.0, max(0.0, temel_puan + hassas_puan + toplam_puan + ek_puan)), 1)
    return skor, risk_seviyesi_belirle(skor)


def _izinleri_listeye_donustur(
    izin_verisi: Union[Dict[str, List[str]], Iterable[Union[str, ErisimIzni, Dict[str, Any]]], None]
) -> List[ErisimIzni]:
    """Farklı formatlardaki izin koleksiyonlarını standart ErisimIzni listesine dönüştürür."""
    if not izin_verisi:
        return []

    sonuc: List[ErisimIzni] = []
    gorulenler = set()

    def _ekle(ad: str, grup: str) -> None:
        temiz_ad = str(ad).strip()
        temiz_grup = str(grup).strip() or "Diğer"
        if not temiz_ad:
            return
        anahtar = (metni_normallestir(temiz_grup), metni_normallestir(temiz_ad))
        if anahtar in gorulenler:
            return
        gorulenler.add(anahtar)
        hassas_kat = hassas_kategori_bul(temiz_ad, temiz_grup)
        sonuc.append(
            ErisimIzni(
                ad=temiz_ad,
                grup=temiz_grup,
                hassas_mi=hassas_kat is not None,
                hassas_kategori=hassas_kat,
            )
        )

    if isinstance(izin_verisi, dict):
        for grup, maddeler in izin_verisi.items():
            if isinstance(maddeler, str):
                _ekle(maddeler, grup)
            elif isinstance(maddeler, Iterable):
                for madde in maddeler:
                    _ekle(str(madde), grup)
        return sonuc

    for oge in izin_verisi:
        if isinstance(oge, ErisimIzni):
            _ekle(oge.ad, oge.grup)
        elif isinstance(oge, dict):
            _ekle(str(oge.get("ad", "")), str(oge.get("grup", "Diğer")))
        else:
            _ekle(str(oge), "Genel")
    return sonuc


def izinleri_analiz_et(
    izin_verisi: Union[Dict[str, List[str]], Iterable[Union[str, ErisimIzni, Dict[str, Any]]], None]
) -> Tuple[List[ErisimIzni], RiskAnalizi]:
    """İzin listesini tarar, hassas izinleri belirler ve RiskAnalizi nesnesi üretir."""
    izinler = _izinleri_listeye_donustur(izin_verisi)
    hassas_izinler = [izin for izin in izinler if izin.hassas_mi]
    kategoriler = {izin.hassas_kategori for izin in hassas_izinler if izin.hassas_kategori}

    konum = 1 if "Konum" in kategoriler else 0
    mikrofon = 1 if "Mikrofon" in kategoriler else 0
    kamera = 1 if "Kamera" in kategoriler else 0
    rehber = 1 if "Rehber" in kategoriler else 0
    depolama = 1 if "Depolama" in kategoriler else 0
    sms_telefon = 1 if "SMS/Telefon" in kategoriler else 0

    toplam_izin = len(izinler)
    hassas_sayisi = len(hassas_izinler)

    risk_skoru, risk_seviyesi = hesapla_risk_skoru(
        toplam_izin_sayisi=toplam_izin,
        hassas_izin_sayisi=hassas_sayisi,
        konum=konum,
        mikrofon=mikrofon,
        kamera=kamera,
        rehber=rehber,
        depolama=depolama,
        sms_telefon=sms_telefon,
    )

    if toplam_izin == 0:
        aciklama = "İzin verisi alınamadı veya uygulama ek izin talep etmiyor."
    elif risk_seviyesi == "Yüksek":
        aciklama = "Uygulama çok sayıda kritik hassas veriye erişim talep ediyor."
    elif risk_seviyesi == "Orta":
        aciklama = "Uygulama belirli hassas izinlere erişiyor; izin ayarlarını gözden geçirmeniz önerilir."
    else:
        aciklama = "Uygulamanın gizlilik riski düşük düzeydedir."

    analiz = RiskAnalizi(
        toplam_izin_sayisi=toplam_izin,
        hassas_izin_sayisi=hassas_sayisi,
        konum=konum,
        mikrofon=mikrofon,
        kamera=kamera,
        rehber=rehber,
        depolama=depolama,
        sms_telefon=sms_telefon,
        risk_skoru=risk_skoru,
        risk_seviyesi=risk_seviyesi,
        hassas_izinler=hassas_izinler,
        aciklama=aciklama,
    )
    return izinler, analiz


def kategori_istatistikleri(df: pd.DataFrame) -> pd.DataFrame:
    """Kütüphanedeki uygulamaların kategori bazlı izin ve risk ortalamalarını hesaplar."""
    kolonlar = [
        "kategori",
        "uygulama_sayisi",
        "ortalama_toplam_izin",
        "ortalama_hassas_izin",
        "ortalama_risk_skoru",
        "konum_yuzde",
        "mikrofon_yuzde",
        "kamera_yuzde",
        "rehber_yuzde",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=kolonlar)

    gruplu = (
        df.groupby("kategori", as_index=False)
        .agg(
            uygulama_sayisi=("uygulama_adi", "count"),
            ortalama_toplam_izin=("toplam_izin_sayisi", "mean"),
            ortalama_hassas_izin=("hassas_izin_sayisi", "mean"),
            ortalama_risk_skoru=("risk_skoru", "mean"),
            konum_yuzde=("konum", lambda s: round(float(s.mean()) * 100, 1)),
            mikrofon_yuzde=("mikrofon", lambda s: round(float(s.mean()) * 100, 1)),
            kamera_yuzde=("kamera", lambda s: round(float(s.mean()) * 100, 1)),
            rehber_yuzde=("rehber", lambda s: round(float(s.mean()) * 100, 1)),
        )
        .sort_values("ortalama_risk_skoru", ascending=False)
        .reset_index(drop=True)
    )

    for col in ("ortalama_toplam_izin", "ortalama_hassas_izin", "ortalama_risk_skoru"):
        gruplu[col] = gruplu[col].round(2)

    return gruplu


def uygulamalari_karsilastir(
    df: pd.DataFrame, secilen_uygulamalar: List[str]
) -> Dict[str, Any]:
    """Seçilen 2 veya daha fazla uygulamanın yan yana gizlilik karşılaştırma özetini üretir."""
    if df is None or df.empty:
        raise ValueError("Karşılaştırma için kütüphanede kayıtlı uygulama bulunamadı.")
    if not secilen_uygulamalar or len(secilen_uygulamalar) < 2:
        raise ValueError("Karşılaştırma yapabilmek için en az 2 uygulama seçmelisiniz.")

    filtre = df["uygulama_adi"].isin(secilen_uygulamalar) | df["paket_adi"].isin(secilen_uygulamalar)
    alt_df = df.loc[filtre].copy()

    if len(alt_df) < 2:
        raise ValueError("Seçilen uygulamalardan en az 2 tanesi kütüphanede bulunamadı.")

    alt_df = alt_df.sort_values("risk_skoru", ascending=False).reset_index(drop=True)
    en_riskli = alt_df.iloc[0]
    en_guvenli = alt_df.iloc[-1]

    matris = alt_df[
        [
            "uygulama_adi",
            "kategori",
            "toplam_izin_sayisi",
            "hassas_izin_sayisi",
            "risk_skoru",
            "risk_seviyesi",
            "konum",
            "mikrofon",
            "kamera",
            "rehber",
        ]
    ].copy()

    return {
        "karsilastirma_df": matris,
        "en_riskli_uygulama": str(en_riskli["uygulama_adi"]),
        "en_riskli_skor": float(en_riskli["risk_skoru"]),
        "en_guvenli_uygulama": str(en_guvenli["uygulama_adi"]),
        "en_guvenli_skor": float(en_guvenli["risk_skoru"]),
        "ortalama_toplam_izin": round(float(alt_df["toplam_izin_sayisi"].mean()), 2),
        "ortalama_hassas_izin": round(float(alt_df["hassas_izin_sayisi"].mean()), 2),
        "ortalama_risk_skoru": round(float(alt_df["risk_skoru"].mean()), 2),
        "risk_farki": round(float(en_riskli["risk_skoru"] - en_guvenli["risk_skoru"]), 1),
    }
