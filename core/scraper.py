"""Google Play Store URL ayrıştırma ve canlı uygulama/izin verisi çekme modülü."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from core.analyzer import izinleri_analiz_et
from core.database import KutuphaneVeritabani
from core.models import Uygulama

try:
    from google_play_scraper import app as gplay_app
    from google_play_scraper import permissions as gplay_permissions
except ImportError:  # pragma: no cover
    gplay_app = None  # type: ignore[assignment]
    gplay_permissions = None  # type: ignore[assignment]

_PAKET_ADI_DESENI = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$")


class PlayStoreBaglantiHatasi(RuntimeError):
    """Google Play Store bağlantısı veya veri çekme işlemi başarısız olduğunda fırlatılır."""


@dataclass
class ScrapeSonucu:
    """Canlı sorgu (veya önbellek yedek dönüşü) sonucunu taşır."""

    uygulama: Uygulama
    uyari: Optional[str] = None
    onbellekten_mi: bool = False
    ham_izinler: Dict[str, List[str]] = field(default_factory=dict)


def paket_adi_ayikla(girdi: str) -> str:
    """Google Play URL'sinden veya doğrudan girilen paket adından geçerli Android paket adını ayıklar.

    Desteklenen örnekler:
    - https://play.google.com/store/apps/details?id=com.whatsapp&hl=tr
    - play.google.com/store/apps/details?id=com.instagram.android
    - com.whatsapp
    """
    if not isinstance(girdi, str) or not girdi.strip():
        raise ValueError("Lütfen geçerli bir Google Play Store URL'si veya paket adı girin.")

    temiz = girdi.strip()

    url_gibi = (
        "://" in temiz
        or "play.google.com" in temiz.lower()
        or "/" in temiz
        or "?" in temiz
        or "=" in temiz
    )

    if url_gibi:
        parse_hedef = temiz if "://" in temiz else f"https://{temiz}"
        ayristirilmis = urlparse(parse_hedef)
        alan_adi = (ayristirilmis.netloc or "").lower()

        if "play.google.com" not in alan_adi:
            raise ValueError(
                "Geçersiz bağlantı: Yalnızca Google Play Store uygulama bağlantıları "
                "(play.google.com/store/apps/details?id=...) desteklenir."
            )

        parametreler = parse_qs(ayristirilmis.query)
        id_listesi = parametreler.get("id")
        if not id_listesi or not id_listesi[0].strip():
            raise ValueError(
                "Bağlantıda 'id' (paket adı) parametresi bulunamadı. "
                "Örnek: https://play.google.com/store/apps/details?id=com.whatsapp"
            )

        paket_adi = id_listesi[0].strip()
    else:
        paket_adi = temiz

    if not _PAKET_ADI_DESENI.match(paket_adi):
        raise ValueError(
            f"Geçersiz paket adı biçimi: '{paket_adi}'. "
            "Geçerli bir Android paket adı örneği: com.whatsapp"
        )

    return paket_adi


def _kategori_etiketi_duzenle(ham_kategori: Optional[str], genre_id: Optional[str] = None) -> str:
    """Play Store kategorisini okunaklı Türkçe etikete dönüştürür."""
    if genre_id and str(genre_id).upper().startswith("GAME"):
        return "Mobil Oyun"
    if not ham_kategori:
        return "Diğer"
    temiz = str(ham_kategori).strip()
    if temiz.lower() in {"social", "sosyal", "communication", "iletişim", "haberleşme"}:
        return "Sosyal Medya"
    return temiz


def uygulama_bilgisi_cek(
    url_veya_paket: str,
    lang: str = "tr",
    country: str = "tr",
    db: Optional[KutuphaneVeritabani] = None,
) -> ScrapeSonucu:
    """Google Play Store'dan uygulamanın metadata ve izin bilgilerini çeker ve analiz eder.

    Ağ hatası, geçici Play Store kısıtlaması veya boş izin dönüşü durumlarında uygulama çökmez:
    - Uygulama kütüphanede (SQLite) mevcutsa önbellek verisi Türkçe uyarı ile sunulur.
    - Değilse kullanıcı dostu Türkçe mesajlı PlayStoreBaglantiHatasi fırlatılır.
    """
    paket_adi = paket_adi_ayikla(url_veya_paket)

    if gplay_app is None or gplay_permissions is None:
        raise PlayStoreBaglantiHatasi(
            "google-play-scraper kütüphanesi kurulu değil. Lütfen bağımlılıkları yükleyin."
        )

    uyari_mesajlari: List[str] = []

    try:
        uygulama_verisi = gplay_app(paket_adi, lang=lang, country=country)
        if not isinstance(uygulama_verisi, dict) or not uygulama_verisi.get("title"):
            raise PlayStoreBaglantiHatasi("Google Play Store beklenen uygulama detaylarını döndürmedi.")
    except Exception as hata:
        if db is not None:
            onbellek = db.paket_adiyla_getir(paket_adi)
            if onbellek is not None:
                return ScrapeSonucu(
                    uygulama=onbellek,
                    uyari=(
                        f"Google Play Store'a canlı bağlanılamadı ({hata}). "
                        "Kütüphanedeki önbellek (SQLite) kaydı gösteriliyor."
                    ),
                    onbellekten_mi=True,
                )
        raise PlayStoreBaglantiHatasi(
            f"Google Play Store'dan '{paket_adi}' verisi alınamadı. "
            f"İnternet bağlantınızı veya paket adını kontrol edin. (Ayrıntı: {hata})"
        ) from hata

    ham_izinler: Dict[str, List[str]] = {}
    izin_hatasi = False
    try:
        cekilen_izinler = gplay_permissions(paket_adi, lang=lang, country=country)
        if isinstance(cekilen_izinler, dict):
            ham_izinler = cekilen_izinler
        else:
            izin_hatasi = True
    except Exception as hata:
        izin_hatasi = True
        uyari_mesajlari.append(
            f"İzin listesi Google Play Store'dan alınamadı ({hata})."
        )

    izinler, risk_analizi = izinleri_analiz_et(ham_izinler)

    if not izinler:
        onbellek = db.paket_adiyla_getir(paket_adi) if db is not None else None
        if onbellek is not None and onbellek.izinler:
            izinler = onbellek.izinler
            risk_analizi = onbellek.risk_analizi
            uyari_mesajlari.append(
                "Google Play Store canlı izin listesini boş döndürdü; "
                "izin analizi için kütüphanedeki mevcut kayıt kullanıldı."
            )
        elif not izin_hatasi:
            uyari_mesajlari.append(
                "Google Play Store bu uygulama için izin listesi döndürmedi veya geçici kısıtlama uyguladı."
            )

    puan_ham = uygulama_verisi.get("score")
    puan = round(float(puan_ham), 2) if isinstance(puan_ham, (int, float)) else None

    uygulama = Uygulama(
        uygulama_adi=str(uygulama_verisi.get("title", paket_adi)),
        paket_adi=paket_adi,
        kategori=_kategori_etiketi_duzenle(
            uygulama_verisi.get("genre"), uygulama_verisi.get("genreId")
        ),
        gelistirici=str(uygulama_verisi.get("developer") or "Bilinmiyor"),
        puan=puan,
        simge_url=str(uygulama_verisi.get("icon") or ""),
        izinler=izinler,
        risk_analizi=risk_analizi,
        kaynak="Canlı Sorgu",
    )

    uyari = " ".join(uyari_mesajlari) if uyari_mesajlari else None
    return ScrapeSonucu(
        uygulama=uygulama,
        uyari=uyari,
        onbellekten_mi=False,
        ham_izinler=ham_izinler,
    )
