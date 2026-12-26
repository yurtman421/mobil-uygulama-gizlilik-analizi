"""SQLite tabanlı kalıcı uygulama kütüphanesi (kutuphane.db) yönetim modülü."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import pandas as pd

from core.analyzer import hesapla_risk_skoru
from core.models import ErisimIzni, RiskAnalizi, Uygulama
from core.paths import get_csv_path, get_db_path

# Başlangıç CSV'sindeki 20 popüler uygulama için gerçek Google Play paket adları ve geliştiriciler
BILINEN_UYGULAMA_BILGILERI: Dict[str, Tuple[str, str]] = {
    "Instagram": ("com.instagram.android", "Instagram"),
    "WhatsApp": ("com.whatsapp", "WhatsApp LLC"),
    "TikTok": ("com.zhiliaoapp.musically", "TikTok Pte. Ltd."),
    "X (Twitter)": ("com.twitter.android", "X Corp."),
    "Facebook": ("com.facebook.katana", "Meta Platforms, Inc."),
    "Snapchat": ("com.snapchat.android", "Snap Inc"),
    "Telegram": ("org.telegram.messenger", "Telegram FZ-LLC"),
    "LinkedIn": ("com.linkedin.android", "LinkedIn"),
    "Pinterest": ("com.pinterest", "Pinterest"),
    "Discord": ("com.discord", "Discord Inc."),
    "Subway Surfers": ("com.kiloo.subwaysurf", "SYBO Games"),
    "PUBG Mobile": ("com.tencent.ig", "Level Infinite"),
    "Candy Crush Saga": ("com.king.candycrushsaga", "King"),
    "Roblox": ("com.roblox.client", "Roblox Corporation"),
    "Brawl Stars": ("com.supercell.brawlstars", "Supercell"),
    "Clash Royale": ("com.supercell.clashroyale", "Supercell"),
    "Royal Match": ("com.dreamgames.royalmatch", "Dream Games, Ltd."),
    "8 Ball Pool": ("com.miniclip.eightballpool", "Miniclip.com"),
    "Among Us": ("com.innersloth.spacemafia", "Innersloth LLC"),
    "Genshin Impact": ("com.miHoYo.GenshinImpact", "COGNOSPHERE PTE. LTD."),
}


def _slug_paket_adi(uygulama_adi: str) -> str:
    temiz = re.sub(r"[^a-z0-9]+", "", uygulama_adi.lower())
    return f"csv.app.{temiz or 'bilinmeyen'}"


def _csv_satirindan_izinler_olustur(
    konum: int, mikrofon: int, kamera: int, rehber: int, hassas_sayisi: int, toplam_sayisi: int
) -> List[ErisimIzni]:
    """CSV başlangıç verisi için özet izin kayıtları üretir."""
    izinler: List[ErisimIzni] = []
    if konum:
        izinler.append(
            ErisimIzni(ad="Konum erişimi (GPS / ağ tabanlı)", grup="Konum", hassas_mi=True, hassas_kategori="Konum")
        )
    if mikrofon:
        izinler.append(
            ErisimIzni(ad="Ses kaydetme / Mikrofon erişimi", grup="Mikrofon", hassas_mi=True, hassas_kategori="Mikrofon")
        )
    if kamera:
        izinler.append(
            ErisimIzni(ad="Fotoğraf ve video çekme", grup="Kamera", hassas_mi=True, hassas_kategori="Kamera")
        )
    if rehber:
        izinler.append(
            ErisimIzni(ad="Kişileri okuma / Rehber erişimi", grup="Kişiler", hassas_mi=True, hassas_kategori="Rehber")
        )

    kalan_hassas = max(0, int(hassas_sayisi) - len(izinler))
    for i in range(kalan_hassas):
        izinler.append(
            ErisimIzni(
                ad=f"Diğer hassas sistem/medya izni #{i + 1}",
                grup="Depolama / Telefon",
                hassas_mi=True,
                hassas_kategori="Depolama",
            )
        )

    kalan_standart = max(0, int(toplam_sayisi) - len(izinler))
    for i in range(kalan_standart):
        izinler.append(
            ErisimIzni(
                ad=f"Standart ağ / bildirim / sistem izni #{i + 1}",
                grup="Diğer",
                hassas_mi=False,
                hassas_kategori=None,
            )
        )
    return izinler


class KutuphaneVeritabani:
    """SQLite tabanlı kalıcı mobil uygulama gizlilik kütüphanesi."""

    def __init__(
        self,
        db_path: Optional[Union[str, Path]] = None,
        csv_path: Optional[Union[str, Path]] = None,
        seed_from_csv: bool = True,
    ) -> None:
        self.db_path = get_db_path(db_path)
        self.csv_path = get_csv_path(csv_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._tablolari_olustur()
        if seed_from_csv:
            self.baslangic_verisini_yukle(zorla=False)

    def _baglan(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _tablolari_olustur(self) -> None:
        with self._baglan() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS uygulamalar (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    paket_adi TEXT UNIQUE NOT NULL,
                    uygulama_adi TEXT NOT NULL,
                    gelistirici TEXT NOT NULL DEFAULT 'Bilinmiyor',
                    kategori TEXT NOT NULL DEFAULT 'Diğer',
                    puan REAL,
                    simge_url TEXT NOT NULL DEFAULT '',
                    toplam_izin_sayisi INTEGER NOT NULL DEFAULT 0,
                    hassas_izin_sayisi INTEGER NOT NULL DEFAULT 0,
                    konum INTEGER NOT NULL DEFAULT 0,
                    mikrofon INTEGER NOT NULL DEFAULT 0,
                    kamera INTEGER NOT NULL DEFAULT 0,
                    rehber INTEGER NOT NULL DEFAULT 0,
                    risk_skoru REAL NOT NULL DEFAULT 0.0,
                    risk_seviyesi TEXT NOT NULL DEFAULT 'Düşük',
                    izin_detaylari_json TEXT NOT NULL DEFAULT '[]',
                    kaynak TEXT NOT NULL DEFAULT 'Canlı Sorgu',
                    eklenme_tarihi TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sistem_durumu (
                    anahtar TEXT PRIMARY KEY,
                    deger TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def baslangic_verisini_yukle(self, zorla: bool = False) -> int:
        """İlk açılışta mobil_uygulama_izinleri.csv dosyasındaki 20 uygulamayı içe aktarır."""
        with self._baglan() as conn:
            if not zorla:
                durum = conn.execute(
                    "SELECT deger FROM sistem_durumu WHERE anahtar = 'csv_yuklendi'"
                ).fetchone()
                mevcut_sayi = conn.execute("SELECT COUNT(*) FROM uygulamalar").fetchone()[0]
                if durum is not None or mevcut_sayi > 0:
                    return 0

        if not self.csv_path.exists():
            return 0

        df = pd.read_csv(self.csv_path)
        eklenen = 0
        simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for _, satir in df.iterrows():
            ad = str(satir["uygulama_adi"]).strip()
            kategori = str(satir["kategori"]).strip()
            toplam = int(satir["toplam_izin_sayisi"])
            hassas = int(satir["hassas_izin_sayisi"])
            konum = int(satir["konum"])
            mikrofon = int(satir["mikrofon"])
            kamera = int(satir["kamera"])
            rehber = int(satir["rehber"])

            paket_adi, gelistirici = BILINEN_UYGULAMA_BILGILERI.get(
                ad, (_slug_paket_adi(ad), "Bilinmiyor")
            )
            risk_skoru, risk_seviyesi = hesapla_risk_skoru(
                toplam_izin_sayisi=toplam,
                hassas_izin_sayisi=hassas,
                konum=konum,
                mikrofon=mikrofon,
                kamera=kamera,
                rehber=rehber,
            )
            izinler = _csv_satirindan_izinler_olustur(
                konum=konum,
                mikrofon=mikrofon,
                kamera=kamera,
                rehber=rehber,
                hassas_sayisi=hassas,
                toplam_sayisi=toplam,
            )
            analiz = RiskAnalizi(
                toplam_izin_sayisi=toplam,
                hassas_izin_sayisi=hassas,
                konum=konum,
                mikrofon=mikrofon,
                kamera=kamera,
                rehber=rehber,
                risk_skoru=risk_skoru,
                risk_seviyesi=risk_seviyesi,
                hassas_izinler=[i for i in izinler if i.hassas_mi],
            )
            uygulama = Uygulama(
                uygulama_adi=ad,
                paket_adi=paket_adi,
                kategori=kategori,
                gelistirici=gelistirici,
                izinler=izinler,
                risk_analizi=analiz,
                kaynak="CSV Başlangıç",
                eklenme_tarihi=simdi,
            )
            self.uygulama_kaydet(uygulama)
            eklenen += 1

        with self._baglan() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO sistem_durumu (anahtar, deger) VALUES ('csv_yuklendi', '1')"
            )
            conn.commit()

        return eklenen

    @staticmethod
    def _satirdan_uygulamaya(row: sqlite3.Row) -> Uygulama:
        try:
            ham_izinler = json.loads(row["izin_detaylari_json"] or "[]")
        except (ValueError, TypeError):
            ham_izinler = []
        izinler = [ErisimIzni.from_dict(item) for item in ham_izinler if isinstance(item, dict)]

        analiz = RiskAnalizi(
            toplam_izin_sayisi=int(row["toplam_izin_sayisi"]),
            hassas_izin_sayisi=int(row["hassas_izin_sayisi"]),
            konum=int(row["konum"]),
            mikrofon=int(row["mikrofon"]),
            kamera=int(row["kamera"]),
            rehber=int(row["rehber"]),
            risk_skoru=float(row["risk_skoru"]),
            risk_seviyesi=str(row["risk_seviyesi"]),
            hassas_izinler=[i for i in izinler if i.hassas_mi],
        )
        return Uygulama(
            id=int(row["id"]),
            paket_adi=str(row["paket_adi"]),
            uygulama_adi=str(row["uygulama_adi"]),
            gelistirici=str(row["gelistirici"]),
            kategori=str(row["kategori"]),
            puan=float(row["puan"]) if row["puan"] is not None else None,
            simge_url=str(row["simge_url"] or ""),
            izinler=izinler,
            risk_analizi=analiz,
            kaynak=str(row["kaynak"]),
            eklenme_tarihi=str(row["eklenme_tarihi"]),
        )

    def uygulama_kaydet(self, uygulama: Uygulama) -> int:
        """Uygulamayı kütüphaneye ekler; aynı paket adı varsa mevcut kaydı günceller (upsert)."""
        kayit = uygulama.to_db_record()
        with self._baglan() as conn:
            conn.execute(
                """
                INSERT INTO uygulamalar (
                    paket_adi, uygulama_adi, gelistirici, kategori, puan, simge_url,
                    toplam_izin_sayisi, hassas_izin_sayisi, konum, mikrofon, kamera, rehber,
                    risk_skoru, risk_seviyesi, izin_detaylari_json, kaynak, eklenme_tarihi
                ) VALUES (
                    :paket_adi, :uygulama_adi, :gelistirici, :kategori, :puan, :simge_url,
                    :toplam_izin_sayisi, :hassas_izin_sayisi, :konum, :mikrofon, :kamera, :rehber,
                    :risk_skoru, :risk_seviyesi, :izin_detaylari_json, :kaynak, :eklenme_tarihi
                )
                ON CONFLICT(paket_adi) DO UPDATE SET
                    uygulama_adi = excluded.uygulama_adi,
                    gelistirici = excluded.gelistirici,
                    kategori = excluded.kategori,
                    puan = COALESCE(excluded.puan, uygulamalar.puan),
                    simge_url = CASE
                        WHEN excluded.simge_url != '' THEN excluded.simge_url
                        ELSE uygulamalar.simge_url
                    END,
                    toplam_izin_sayisi = excluded.toplam_izin_sayisi,
                    hassas_izin_sayisi = excluded.hassas_izin_sayisi,
                    konum = excluded.konum,
                    mikrofon = excluded.mikrofon,
                    kamera = excluded.kamera,
                    rehber = excluded.rehber,
                    risk_skoru = excluded.risk_skoru,
                    risk_seviyesi = excluded.risk_seviyesi,
                    izin_detaylari_json = excluded.izin_detaylari_json,
                    kaynak = excluded.kaynak,
                    eklenme_tarihi = excluded.eklenme_tarihi
                """,
                kayit,
            )
            conn.commit()
            row = conn.execute(
                "SELECT id FROM uygulamalar WHERE paket_adi = ?", (uygulama.paket_adi,)
            ).fetchone()
            kayit_id = int(row["id"])
            uygulama.id = kayit_id
            return kayit_id

    def paket_adiyla_getir(self, paket_adi: str) -> Optional[Uygulama]:
        """Verilen paket adına ait uygulamayı döndürür."""
        with self._baglan() as conn:
            row = conn.execute(
                "SELECT * FROM uygulamalar WHERE paket_adi = ?", (paket_adi.strip(),)
            ).fetchone()
            return self._satirdan_uygulamaya(row) if row is not None else None

    def uygulama_adiyla_getir(self, uygulama_adi: str) -> Optional[Uygulama]:
        """Verilen uygulama adına ait ilk kaydı döndürür."""
        with self._baglan() as conn:
            row = conn.execute(
                "SELECT * FROM uygulamalar WHERE LOWER(uygulama_adi) = LOWER(?)",
                (uygulama_adi.strip(),),
            ).fetchone()
            return self._satirdan_uygulamaya(row) if row is not None else None

    def uygulama_sil(self, paket_adi: str) -> bool:
        """Paket adına göre uygulamayı kütüphaneden siler."""
        with self._baglan() as conn:
            cur = conn.execute(
                "DELETE FROM uygulamalar WHERE paket_adi = ?", (paket_adi.strip(),)
            )
            conn.commit()
            return cur.rowcount > 0

    def id_ile_sil(self, kayit_id: int) -> bool:
        """Kayıt kimliğine (id) göre uygulamayı kütüphaneden siler."""
        with self._baglan() as conn:
            cur = conn.execute("DELETE FROM uygulamalar WHERE id = ?", (int(kayit_id),))
            conn.commit()
            return cur.rowcount > 0

    def kategorileri_getir(self) -> List[str]:
        """Kütüphanede kayıtlı benzersiz kategorileri alfabetik olarak döndürür."""
        with self._baglan() as conn:
            rows = conn.execute(
                "SELECT DISTINCT kategori FROM uygulamalar ORDER BY kategori ASC"
            ).fetchall()
            return [str(r["kategori"]) for r in rows]

    def kayit_sayisi(self) -> int:
        """Kütüphanedeki toplam uygulama sayısını döndürür."""
        with self._baglan() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM uygulamalar").fetchone()[0])

    def uygulamalari_listele(
        self,
        kategori: Optional[str] = None,
        arama: Optional[str] = None,
        risk_seviyesi: Optional[str] = None,
    ) -> List[Uygulama]:
        """Kütüphanedeki uygulamaları isteğe bağlı kategori, arama ve risk filtresiyle döndürür."""
        sorgu = "SELECT * FROM uygulamalar WHERE 1=1"
        parametreler: List[str] = []

        if kategori and kategori != "Tümü":
            sorgu += " AND kategori = ?"
            parametreler.append(kategori)

        if risk_seviyesi and risk_seviyesi != "Tümü":
            sorgu += " AND risk_seviyesi = ?"
            parametreler.append(risk_seviyesi)

        if arama and arama.strip():
            sorgu += " AND (LOWER(uygulama_adi) LIKE ? OR LOWER(paket_adi) LIKE ? OR LOWER(gelistirici) LIKE ?)"
            desen = f"%{arama.strip().lower()}%"
            parametreler.extend([desen, desen, desen])

        sorgu += " ORDER BY risk_skoru DESC, uygulama_adi ASC"

        with self._baglan() as conn:
            rows = conn.execute(sorgu, parametreler).fetchall()
            return [self._satirdan_uygulamaya(row) for row in rows]

    def dataframe_getir(
        self,
        kategori: Optional[str] = None,
        arama: Optional[str] = None,
        risk_seviyesi: Optional[str] = None,
    ) -> pd.DataFrame:
        """Kütüphanedeki uygulamaları Pandas DataFrame olarak döndürür."""
        uygulamalar = self.uygulamalari_listele(
            kategori=kategori, arama=arama, risk_seviyesi=risk_seviyesi
        )
        kolonlar = [
            "id",
            "paket_adi",
            "uygulama_adi",
            "gelistirici",
            "kategori",
            "puan",
            "simge_url",
            "toplam_izin_sayisi",
            "hassas_izin_sayisi",
            "konum",
            "mikrofon",
            "kamera",
            "rehber",
            "risk_skoru",
            "risk_seviyesi",
            "kaynak",
            "eklenme_tarihi",
        ]
        if not uygulamalar:
            return pd.DataFrame(columns=kolonlar)

        satirlar = []
        for u in uygulamalar:
            satirlar.append(
                {
                    "id": u.id,
                    "paket_adi": u.paket_adi,
                    "uygulama_adi": u.uygulama_adi,
                    "gelistirici": u.gelistirici,
                    "kategori": u.kategori,
                    "puan": u.puan,
                    "simge_url": u.simge_url,
                    "toplam_izin_sayisi": u.toplam_izin_sayisi,
                    "hassas_izin_sayisi": u.hassas_izin_sayisi,
                    "konum": u.konum,
                    "mikrofon": u.mikrofon,
                    "kamera": u.kamera,
                    "rehber": u.rehber,
                    "risk_skoru": u.risk_skoru,
                    "risk_seviyesi": u.risk_seviyesi,
                    "kaynak": u.kaynak,
                    "eklenme_tarihi": u.eklenme_tarihi,
                }
            )
        return pd.DataFrame(satirlar, columns=kolonlar)
