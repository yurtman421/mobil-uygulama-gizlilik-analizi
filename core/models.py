"""UML Sınıf Diyagramı ile uyumlu OOP veri modelleri."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class ErisimIzni:
    """Bir mobil uygulamanın talep ettiği tekil sistem erişim iznini temsil eder."""

    ad: str
    grup: str = "Diğer"
    hassas_mi: bool = False
    hassas_kategori: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ad": self.ad,
            "grup": self.grup,
            "hassas_mi": self.hassas_mi,
            "hassas_kategori": self.hassas_kategori,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ErisimIzni":
        return cls(
            ad=str(data.get("ad", "")),
            grup=str(data.get("grup", "Diğer")),
            hassas_mi=bool(data.get("hassas_mi", False)),
            hassas_kategori=data.get("hassas_kategori"),
        )


@dataclass
class RiskAnalizi:
    """Bir uygulamanın izinlerine dayalı gizlilik risk değerlendirme sonucunu temsil eder."""

    toplam_izin_sayisi: int
    hassas_izin_sayisi: int
    konum: int
    mikrofon: int
    kamera: int
    rehber: int
    risk_skoru: float
    risk_seviyesi: str
    depolama: int = 0
    sms_telefon: int = 0
    hassas_izinler: List[ErisimIzni] = field(default_factory=list)
    aciklama: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "toplam_izin_sayisi": self.toplam_izin_sayisi,
            "hassas_izin_sayisi": self.hassas_izin_sayisi,
            "konum": self.konum,
            "mikrofon": self.mikrofon,
            "kamera": self.kamera,
            "rehber": self.rehber,
            "depolama": self.depolama,
            "sms_telefon": self.sms_telefon,
            "risk_skoru": self.risk_skoru,
            "risk_seviyesi": self.risk_seviyesi,
            "aciklama": self.aciklama,
        }


@dataclass
class Uygulama:
    """Analiz edilen veya kütüphanede saklanan mobil uygulamayı temsil eder."""

    uygulama_adi: str
    paket_adi: str
    kategori: str = "Diğer"
    gelistirici: str = "Bilinmiyor"
    puan: Optional[float] = None
    simge_url: str = ""
    izinler: List[ErisimIzni] = field(default_factory=list)
    risk_analizi: Optional[RiskAnalizi] = None
    kaynak: str = "Canlı Sorgu"
    eklenme_tarihi: str = field(
        default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    id: Optional[int] = None

    @property
    def toplam_izin_sayisi(self) -> int:
        if self.risk_analizi is not None:
            return self.risk_analizi.toplam_izin_sayisi
        return len(self.izinler)

    @property
    def hassas_izin_sayisi(self) -> int:
        if self.risk_analizi is not None:
            return self.risk_analizi.hassas_izin_sayisi
        return sum(1 for izin in self.izinler if izin.hassas_mi)

    @property
    def konum(self) -> int:
        return self.risk_analizi.konum if self.risk_analizi is not None else 0

    @property
    def mikrofon(self) -> int:
        return self.risk_analizi.mikrofon if self.risk_analizi is not None else 0

    @property
    def kamera(self) -> int:
        return self.risk_analizi.kamera if self.risk_analizi is not None else 0

    @property
    def rehber(self) -> int:
        return self.risk_analizi.rehber if self.risk_analizi is not None else 0

    @property
    def risk_skoru(self) -> float:
        return self.risk_analizi.risk_skoru if self.risk_analizi is not None else 0.0

    @property
    def risk_seviyesi(self) -> str:
        return self.risk_analizi.risk_seviyesi if self.risk_analizi is not None else "Düşük"

    def izinler_json(self) -> str:
        return json.dumps([izin.to_dict() for izin in self.izinler], ensure_ascii=False)

    def to_db_record(self) -> Dict[str, Any]:
        return {
            "paket_adi": self.paket_adi,
            "uygulama_adi": self.uygulama_adi,
            "gelistirici": self.gelistirici,
            "kategori": self.kategori,
            "puan": self.puan,
            "simge_url": self.simge_url,
            "toplam_izin_sayisi": self.toplam_izin_sayisi,
            "hassas_izin_sayisi": self.hassas_izin_sayisi,
            "konum": self.konum,
            "mikrofon": self.mikrofon,
            "kamera": self.kamera,
            "rehber": self.rehber,
            "risk_skoru": self.risk_skoru,
            "risk_seviyesi": self.risk_seviyesi,
            "izin_detaylari_json": self.izinler_json(),
            "kaynak": self.kaynak,
            "eklenme_tarihi": self.eklenme_tarihi,
        }


@dataclass
class Kategori:
    """Benzer mobil uygulamaları gruplayan ve toplu metrikler üreten kategori sınıfı."""

    ad: str
    aciklama: str = ""
    uygulamalar: List[Uygulama] = field(default_factory=list)

    def uygulama_ekle(self, uygulama: Uygulama) -> None:
        self.uygulamalar.append(uygulama)

    @property
    def uygulama_sayisi(self) -> int:
        return len(self.uygulamalar)

    def ortalama_toplam_izin(self) -> float:
        if not self.uygulamalar:
            return 0.0
        return round(
            sum(u.toplam_izin_sayisi for u in self.uygulamalar) / len(self.uygulamalar), 2
        )

    def ortalama_hassas_izin(self) -> float:
        if not self.uygulamalar:
            return 0.0
        return round(
            sum(u.hassas_izin_sayisi for u in self.uygulamalar) / len(self.uygulamalar), 2
        )

    def ortalama_risk_skoru(self) -> float:
        if not self.uygulamalar:
            return 0.0
        return round(
            sum(u.risk_skoru for u in self.uygulamalar) / len(self.uygulamalar), 2
        )

    def ozet_sozluk(self) -> Dict[str, Any]:
        return {
            "kategori": self.ad,
            "uygulama_sayisi": self.uygulama_sayisi,
            "ortalama_toplam_izin": self.ortalama_toplam_izin(),
            "ortalama_hassas_izin": self.ortalama_hassas_izin(),
            "ortalama_risk_skoru": self.ortalama_risk_skoru(),
        }
