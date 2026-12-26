"""Mobil Uygulama İzin ve Gizlilik Analiz Sistemi - CustomTkinter Masaüstü Uygulaması."""

from __future__ import annotations

import io
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional
from urllib.request import Request, urlopen

import customtkinter as ctk
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image

from core.analyzer import kategori_istatistikleri, uygulamalari_karsilastir
from core.database import KutuphaneVeritabani
from core.models import Uygulama
from core.scraper import PlayStoreBaglantiHatasi, ScrapeSonucu, uygulama_bilgisi_cek

RISK_RENKLERI = {
    "Düşük": "#16a34a",
    "Orta": "#d97706",
    "Yüksek": "#dc2626",
}


class MobilGizlilikMasaustu(ctk.CTk):
    """3 ekranlı, çok iş parçacıklı CustomTkinter masaüstü uygulaması."""

    def __init__(self, db: Optional[KutuphaneVeritabani] = None) -> None:
        super().__init__()

        self.title("Mobil Uygulama İzin ve Gizlilik Analiz Sistemi")
        self.geometry("1180x740")
        self.minsize(1020, 660)

        self.db = db if db is not None else KutuphaneVeritabani()
        self.son_analiz: Optional[ScrapeSonucu] = None
        self._mevcut_ikon: Optional[ctk.CTkImage] = None
        self._secim_degiskenleri: Dict[str, tk.BooleanVar] = {}
        self._kars_canvas: Optional[FigureCanvasTkAgg] = None
        self._kat_canvas: Optional[FigureCanvasTkAgg] = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._sol_menu_olustur()
        self._icerik_alani_olustur()
        self._ekran_goster("canli")

    # ------------------------------------------------------------------
    # Sol Menü ve Navigasyon
    # ------------------------------------------------------------------
    def _sol_menu_olustur(self) -> None:
        self.sidebar = ctk.CTkFrame(self, width=230, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(6, weight=1)

        baslik = ctk.CTkLabel(
            self.sidebar,
            text="🛡️ Gizlilik Analiz\nSistemi",
            font=ctk.CTkFont(size=20, weight="bold"),
            justify="left",
        )
        baslik.grid(row=0, column=0, padx=20, pady=(24, 6), sticky="w")

        alt_baslik = ctk.CTkLabel(
            self.sidebar,
            text="Play Store & SQLite",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
        )
        alt_baslik.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")

        self.nav_butonlari: Dict[str, ctk.CTkButton] = {}
        menuler = [
            ("canli", "🔍  Canlı Analiz"),
            ("kutuphane", "📚  Kütüphanem"),
            ("karsilastir", "📊  Karşılaştır"),
        ]
        for idx, (anahtar, metin) in enumerate(menuler, start=2):
            btn = ctk.CTkButton(
                self.sidebar,
                text=metin,
                height=42,
                anchor="w",
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="transparent",
                hover_color=("gray80", "gray25"),
                command=lambda k=anahtar: self._ekran_goster(k),
            )
            btn.grid(row=idx, column=0, padx=14, pady=6, sticky="ew")
            self.nav_butonlari[anahtar] = btn

        self.sayac_label = ctk.CTkLabel(
            self.sidebar,
            text=f"Kayıtlı Uygulama: {self.db.kayit_sayisi()}",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.sayac_label.grid(row=7, column=0, padx=20, pady=(8, 4), sticky="w")

        tema_label = ctk.CTkLabel(self.sidebar, text="Görünüm Teması:", font=ctk.CTkFont(size=12))
        tema_label.grid(row=8, column=0, padx=20, pady=(8, 2), sticky="w")

        self.tema_secici = ctk.CTkOptionMenu(
            self.sidebar,
            values=["Koyu", "Açık", "Sistem"],
            command=self._tema_degistir,
        )
        self.tema_secici.set("Koyu")
        self.tema_secici.grid(row=9, column=0, padx=20, pady=(0, 20), sticky="ew")

    def _tema_degistir(self, secim: str) -> None:
        harita = {"Koyu": "Dark", "Açık": "Light", "Sistem": "System"}
        ctk.set_appearance_mode(harita.get(secim, "Dark"))

    def _icerik_alani_olustur(self) -> None:
        self.container = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=18, pady=16)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        self.ekranlar: Dict[str, ctk.CTkFrame] = {
            "canli": self._canli_ekrani_olustur(),
            "kutuphane": self._kutuphane_ekrani_olustur(),
            "karsilastir": self._karsilastir_ekrani_olustur(),
        }

    def _ekran_goster(self, anahtar: str) -> None:
        for k, frame in self.ekranlar.items():
            if k == anahtar:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_forget()

        for k, btn in self.nav_butonlari.items():
            if k == anahtar:
                btn.configure(fg_color=("#2563eb", "#1d4ed8"), text_color="white")
            else:
                btn.configure(fg_color="transparent", text_color=("gray10", "gray90"))

        self._sayaci_guncelle()
        if anahtar == "kutuphane":
            self._kutuphane_yenile()
        elif anahtar == "karsilastir":
            self._karsilastirma_listesini_yenile()
            self._kategori_grafigini_ciz()

    def _sayaci_guncelle(self) -> None:
        self.sayac_label.configure(text=f"Kayıtlı Uygulama: {self.db.kayit_sayisi()}")

    # ------------------------------------------------------------------
    # 1. Ekran: Canlı Uygulama Analizi
    # ------------------------------------------------------------------
    def _canli_ekrani_olustur(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(4, weight=1)

        ctk.CTkLabel(
            frame,
            text="Canlı Google Play Store Uygulama Analizi",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        giris_karti = ctk.CTkFrame(frame)
        giris_karti.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        giris_karti.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(
            giris_karti,
            height=40,
            placeholder_text="Google Play URL'si (https://play.google.com/store/apps/details?id=com.whatsapp) veya paket adı...",
        )
        self.url_entry.grid(row=0, column=0, padx=(14, 10), pady=14, sticky="ew")
        self.url_entry.bind("<Return>", lambda _e: self._canli_analiz_baslat())

        self.analiz_btn = ctk.CTkButton(
            giris_karti,
            text="Analiz Et",
            width=140,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._canli_analiz_baslat,
        )
        self.analiz_btn.grid(row=0, column=1, padx=(0, 14), pady=14)

        ornek_bar = ctk.CTkFrame(giris_karti, fg_color="transparent")
        ornek_bar.grid(row=1, column=0, columnspan=2, padx=14, pady=(0, 10), sticky="w")
        ctk.CTkLabel(ornek_bar, text="Hızlı Örnek:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 8))
        for etiket, pkg in [
            ("WhatsApp", "com.whatsapp"),
            ("Instagram", "com.instagram.android"),
            ("Spotify", "com.spotify.music"),
            ("Brawl Stars", "com.supercell.brawlstars"),
        ]:
            ctk.CTkButton(
                ornek_bar,
                text=etiket,
                width=90,
                height=26,
                fg_color=("gray75", "gray28"),
                command=lambda p=pkg: self._ornek_doldur(p),
            ).pack(side="left", padx=4)

        self.durum_label = ctk.CTkLabel(
            frame,
            text="Analiz için bir Google Play bağlantısı veya paket adı girin.",
            font=ctk.CTkFont(size=13),
            text_color="gray70",
            anchor="w",
        )
        self.durum_label.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        # Özet bilgi kartı
        self.ozet_karti = ctk.CTkFrame(frame)
        self.ozet_karti.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        self.ozet_karti.grid_columnconfigure(1, weight=1)

        self.ikon_label = ctk.CTkLabel(
            self.ozet_karti,
            text="📱",
            width=72,
            height=72,
            corner_radius=12,
            fg_color=("gray82", "gray22"),
            font=ctk.CTkFont(size=32),
        )
        self.ikon_label.grid(row=0, column=0, rowspan=3, padx=16, pady=14)

        self.uyg_ad_label = ctk.CTkLabel(
            self.ozet_karti,
            text="Henüz uygulama analiz edilmedi",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        )
        self.uyg_ad_label.grid(row=0, column=1, sticky="w", padx=6, pady=(14, 2))

        self.uyg_meta_label = ctk.CTkLabel(
            self.ozet_karti,
            text="Geliştirici: - | Kategori: - | Paket: -",
            font=ctk.CTkFont(size=12),
            text_color="gray70",
            anchor="w",
        )
        self.uyg_meta_label.grid(row=1, column=1, sticky="w", padx=6, pady=2)

        self.uyg_metrik_label = ctk.CTkLabel(
            self.ozet_karti,
            text="Toplam İzin: 0 | Hassas İzin: 0 | Konum: - | Mikrofon: - | Kamera: - | Rehber: -",
            font=ctk.CTkFont(size=13),
            anchor="w",
        )
        self.uyg_metrik_label.grid(row=2, column=1, sticky="w", padx=6, pady=(2, 14))

        self.risk_rozet = ctk.CTkLabel(
            self.ozet_karti,
            text="Risk: -",
            width=150,
            height=44,
            corner_radius=10,
            fg_color="gray35",
            text_color="white",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.risk_rozet.grid(row=0, column=2, rowspan=2, padx=16, pady=(14, 4))

        self.kaydet_btn = ctk.CTkButton(
            self.ozet_karti,
            text="💾 Kütüphaneye Kaydet",
            width=160,
            height=34,
            state="disabled",
            command=self._analizi_kaydet,
        )
        self.kaydet_btn.grid(row=2, column=2, padx=16, pady=(2, 14))

        # İzin detay metin kutusu
        self.izin_textbox = ctk.CTkTextbox(frame, font=ctk.CTkFont(family="Consolas", size=12))
        self.izin_textbox.grid(row=4, column=0, sticky="nsew")
        self.izin_textbox.insert("1.0", "Analiz edildiğinde uygulamanın izin listesi burada görüntülenecektir.\n")
        self.izin_textbox.configure(state="disabled")

        return frame

    def _ornek_doldur(self, paket_adi: str) -> None:
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, f"https://play.google.com/store/apps/details?id={paket_adi}&hl=tr")

    def _canli_analiz_baslat(self) -> None:
        girdi = self.url_entry.get().strip()
        if not girdi:
            messagebox.showwarning("Eksik Bilgi", "Lütfen bir Google Play URL'si veya paket adı girin.")
            return

        self.analiz_btn.configure(state="disabled", text="Analiz Ediliyor...")
        self.kaydet_btn.configure(state="disabled")
        self.durum_label.configure(
            text="Google Play Store'dan veriler çekiliyor, lütfen bekleyin...",
            text_color="#60a5fa",
        )

        # Donma engelleme: ağ çağrısı arka plan iş parçacığında yapılır
        thread = threading.Thread(target=self._canli_analiz_worker, args=(girdi,), daemon=True)
        thread.start()

    def _canli_analiz_worker(self, girdi: str) -> None:
        try:
            sonuc = uygulama_bilgisi_cek(girdi, db=self.db)
            pil_img = None
            if sonuc.uygulama.simge_url:
                try:
                    req = Request(sonuc.uygulama.simge_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urlopen(req, timeout=6) as resp:
                        pil_img = Image.open(io.BytesIO(resp.read())).resize((68, 68))
                except Exception:
                    pil_img = None
            self.after(0, lambda: self._canli_analiz_tamamlandi(sonuc, pil_img))
        except (ValueError, PlayStoreBaglantiHatasi) as hata:
            mesaj = str(hata)
            self.after(0, lambda: self._canli_analiz_hatasi(mesaj))
        except Exception as hata:  # pragma: no cover
            mesaj = f"Beklenmeyen bir hata oluştu: {hata}"
            self.after(0, lambda: self._canli_analiz_hatasi(mesaj))

    def _canli_analiz_tamamlandi(self, sonuc: ScrapeSonucu, pil_img: Optional[Image.Image]) -> None:
        self.analiz_btn.configure(state="normal", text="Analiz Et")
        self.son_analiz = sonuc
        u = sonuc.uygulama

        if sonuc.uyari:
            self.durum_label.configure(text=f"Uyarı: {sonuc.uyari}", text_color="#f59e0b")
        else:
            self.durum_label.configure(
                text=f"'{u.uygulama_adi}' başarıyla analiz edildi.", text_color="#22c55e"
            )

        if pil_img is not None:
            self._mevcut_ikon = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(68, 68))
            self.ikon_label.configure(image=self._mevcut_ikon, text="")
        else:
            self._mevcut_ikon = None
            self.ikon_label.configure(image=None, text="📱")

        puan_txt = f"⭐ {u.puan:.2f}" if u.puan is not None else "Puan: -"
        self.uyg_ad_label.configure(text=u.uygulama_adi)
        self.uyg_meta_label.configure(
            text=f"Geliştirici: {u.gelistirici}  |  Kategori: {u.kategori}  |  Paket: {u.paket_adi}  |  {puan_txt}"
        )
        self.uyg_metrik_label.configure(
            text=(
                f"Toplam İzin: {u.toplam_izin_sayisi}  |  Hassas İzin: {u.hassas_izin_sayisi}  |  "
                f"Konum: {'Var' if u.konum else 'Yok'}  |  Mikrofon: {'Var' if u.mikrofon else 'Yok'}  |  "
                f"Kamera: {'Var' if u.kamera else 'Yok'}  |  Rehber: {'Var' if u.rehber else 'Yok'}"
            )
        )

        renk = RISK_RENKLERI.get(u.risk_seviyesi, "#64748b")
        self.risk_rozet.configure(text=f"{u.risk_seviyesi} Risk\n{u.risk_skoru:.1f} / 100", fg_color=renk)
        self.kaydet_btn.configure(state="normal")

        satirlar = [
            f"=== {u.uygulama_adi} ({u.paket_adi}) İZİN RAPORU ===",
            f"Toplam İzin: {u.toplam_izin_sayisi} | Hassas İzin: {u.hassas_izin_sayisi} | Risk: {u.risk_skoru:.1f}/100 ({u.risk_seviyesi})",
            "-" * 78,
        ]
        if not u.izinler:
            satirlar.append("Bu uygulama için izin detayı bulunamadı.")
        else:
            for izin in u.izinler:
                etiket = f"[HASSAS: {izin.hassas_kategori}]" if izin.hassas_mi else "[Standart]"
                satirlar.append(f"{etiket:<22} ({izin.grup}) -> {izin.ad}")

        self.izin_textbox.configure(state="normal")
        self.izin_textbox.delete("1.0", tk.END)
        self.izin_textbox.insert("1.0", "\n".join(satirlar))
        self.izin_textbox.configure(state="disabled")

    def _canli_analiz_hatasi(self, mesaj: str) -> None:
        self.analiz_btn.configure(state="normal", text="Analiz Et")
        self.durum_label.configure(text=f"Hata: {mesaj}", text_color="#ef4444")
        messagebox.showerror("Analiz Hatası", mesaj)

    def _analizi_kaydet(self) -> None:
        if self.son_analiz is None:
            return
        self.db.uygulama_kaydet(self.son_analiz.uygulama)
        self._sayaci_guncelle()
        messagebox.showinfo(
            "Kaydedildi",
            f"'{self.son_analiz.uygulama.uygulama_adi}' SQLite kütüphanesine kaydedildi.",
        )

    # ------------------------------------------------------------------
    # 2. Ekran: Uygulama Kütüphanem
    # ------------------------------------------------------------------
    def _kutuphane_ekrani_olustur(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            frame,
            text="Uygulama Kütüphanem (SQLite)",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        filtre_bar = ctk.CTkFrame(frame)
        filtre_bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        filtre_bar.grid_columnconfigure(0, weight=1)

        self.arama_entry = ctk.CTkEntry(filtre_bar, placeholder_text="Uygulama veya paket adı ara...")
        self.arama_entry.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        self.arama_entry.bind("<KeyRelease>", lambda _e: self._kutuphane_yenile())

        self.kat_filtre = ctk.CTkOptionMenu(
            filtre_bar, values=["Tümü"], width=160, command=lambda _v: self._kutuphane_yenile()
        )
        self.kat_filtre.grid(row=0, column=1, padx=6, pady=10)

        self.risk_filtre = ctk.CTkOptionMenu(
            filtre_bar,
            values=["Tümü", "Yüksek", "Orta", "Düşük"],
            width=120,
            command=lambda _v: self._kutuphane_yenile(),
        )
        self.risk_filtre.grid(row=0, column=2, padx=6, pady=10)

        ctk.CTkButton(
            filtre_bar, text="📥 CSV Aktar", width=110, command=self._csv_disa_aktar
        ).grid(row=0, column=3, padx=6, pady=10)

        ctk.CTkButton(
            filtre_bar,
            text="🗑️ Seçiliyi Sil",
            width=110,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            command=self._secili_kaydi_sil,
        ).grid(row=0, column=4, padx=(6, 10), pady=10)

        # Treeview tablo alanı
        tablo_cerceve = ctk.CTkFrame(frame)
        tablo_cerceve.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        tablo_cerceve.grid_columnconfigure(0, weight=1)
        tablo_cerceve.grid_rowconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Kutuphane.Treeview",
            background="#1f2937",
            foreground="#f9fafb",
            fieldbackground="#1f2937",
            rowheight=28,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Kutuphane.Treeview.Heading",
            background="#111827",
            foreground="#f9fafb",
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Kutuphane.Treeview", background=[("selected", "#2563eb")])

        kolonlar = (
            "uygulama_adi",
            "paket_adi",
            "kategori",
            "toplam_izin",
            "hassas_izin",
            "risk_skoru",
            "risk_seviyesi",
            "kaynak",
        )
        self.tablo = ttk.Treeview(
            tablo_cerceve, columns=kolonlar, show="headings", style="Kutuphane.Treeview"
        )
        basliklar = [
            ("uygulama_adi", "Uygulama", 150),
            ("paket_adi", "Paket Adı", 190),
            ("kategori", "Kategori", 115),
            ("toplam_izin", "Toplam", 68),
            ("hassas_izin", "Hassas", 68),
            ("risk_skoru", "Skor", 72),
            ("risk_seviyesi", "Seviye", 80),
            ("kaynak", "Kaynak", 110),
        ]
        for col, text, width in basliklar:
            self.tablo.heading(col, text=text)
            self.tablo.column(col, width=width, anchor="center" if width < 100 else "w")

        kaydirma = ttk.Scrollbar(tablo_cerceve, orient="vertical", command=self.tablo.yview)
        self.tablo.configure(yscrollcommand=kaydirma.set)
        self.tablo.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        kaydirma.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=6)
        self.tablo.bind("<<TreeviewSelect>>", self._tablo_satir_secildi)

        self.detay_textbox = ctk.CTkTextbox(frame, height=130, font=ctk.CTkFont(family="Consolas", size=12))
        self.detay_textbox.grid(row=3, column=0, sticky="ew")
        self.detay_textbox.insert("1.0", "Detaylarını görmek için tablodan bir uygulama seçin.")
        self.detay_textbox.configure(state="disabled")

        return frame

    def _kutuphane_yenile(self) -> None:
        mevcut_kat = self.kat_filtre.get()
        kategoriler = ["Tümü"] + self.db.kategorileri_getir()
        self.kat_filtre.configure(values=kategoriler)
        if mevcut_kat not in kategoriler:
            self.kat_filtre.set("Tümü")
            mevcut_kat = "Tümü"

        df = self.db.dataframe_getir(
            kategori=mevcut_kat,
            arama=self.arama_entry.get(),
            risk_seviyesi=self.risk_filtre.get(),
        )

        for item in self.tablo.get_children():
            self.tablo.delete(item)

        for _, row in df.iterrows():
            self.tablo.insert(
                "",
                tk.END,
                iid=str(row["paket_adi"]),
                values=(
                    row["uygulama_adi"],
                    row["paket_adi"],
                    row["kategori"],
                    row["toplam_izin_sayisi"],
                    row["hassas_izin_sayisi"],
                    f"{row['risk_skoru']:.1f}",
                    row["risk_seviyesi"],
                    row["kaynak"],
                ),
            )
        self._sayaci_guncelle()

    def _tablo_satir_secildi(self, _event=None) -> None:
        secim = self.tablo.selection()
        if not secim:
            return
        paket = secim[0]
        uyg = self.db.paket_adiyla_getir(paket)
        if uyg is None:
            return

        satirlar = [
            f"{uyg.uygulama_adi} ({uyg.paket_adi}) | Geliştirici: {uyg.gelistirici} | Kategori: {uyg.kategori}",
            f"Risk Skoru: {uyg.risk_skoru:.1f}/100 ({uyg.risk_seviyesi}) | "
            f"Konum: {'Var' if uyg.konum else 'Yok'} | Mikrofon: {'Var' if uyg.mikrofon else 'Yok'} | "
            f"Kamera: {'Var' if uyg.kamera else 'Yok'} | Rehber: {'Var' if uyg.rehber else 'Yok'}",
            "-" * 85,
        ]
        for izin in uyg.izinler[:30]:
            durum = f"HASSAS ({izin.hassas_kategori})" if izin.hassas_mi else "Standart"
            satirlar.append(f"  - [{durum}] {izin.grup}: {izin.ad}")
        if len(uyg.izinler) > 30:
            satirlar.append(f"  ... ve {len(uyg.izinler) - 30} izin daha.")

        self.detay_textbox.configure(state="normal")
        self.detay_textbox.delete("1.0", tk.END)
        self.detay_textbox.insert("1.0", "\n".join(satirlar))
        self.detay_textbox.configure(state="disabled")

    def _secili_kaydi_sil(self) -> None:
        secim = self.tablo.selection()
        if not secim:
            messagebox.showinfo("Seçim Yok", "Silmek için tablodan bir uygulama seçin.")
            return
        paket = secim[0]
        if messagebox.askyesno("Kaydı Sil", f"'{paket}' kütüphaneden silinsin mi?"):
            self.db.uygulama_sil(paket)
            self._kutuphane_yenile()

    def _csv_disa_aktar(self) -> None:
        hedef = filedialog.asksaveasfilename(
            title="Kütüphaneyi CSV Olarak Kaydet",
            defaultextension=".csv",
            filetypes=[("CSV Dosyası", "*.csv")],
            initialfile="mobil_gizlilik_kutuphanesi.csv",
        )
        if not hedef:
            return
        df = self.db.dataframe_getir()
        df.to_csv(hedef, index=False, encoding="utf-8-sig")
        messagebox.showinfo("Başarılı", f"Kütüphane başarıyla kaydedildi:\n{hedef}")

    # ------------------------------------------------------------------
    # 3. Ekran: Karşılaştır & İstatistikler (Gömülü Matplotlib)
    # ------------------------------------------------------------------
    def _karsilastir_ekrani_olustur(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            frame,
            text="Karşılaştır & Kategori İstatistikleri",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        # Sol uygulama seçim paneli
        sol_panel = ctk.CTkFrame(frame, width=250)
        sol_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        sol_panel.grid_rowconfigure(1, weight=1)
        sol_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            sol_panel,
            text="Uygulama Seçin (En az 2):",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=12, pady=(12, 6), sticky="w")

        self.secim_listesi = ctk.CTkScrollableFrame(sol_panel, width=220)
        self.secim_listesi.grid(row=1, column=0, padx=10, pady=6, sticky="nsew")

        ctk.CTkButton(
            sol_panel,
            text="📊 Seçilenleri Karşılaştır",
            height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._secilenleri_karsilastir,
        ).grid(row=2, column=0, padx=12, pady=(8, 12), sticky="ew")

        # Sağ grafik ve özet sekmeleri
        self.grafik_tabview = ctk.CTkTabview(frame)
        self.grafik_tabview.grid(row=1, column=1, sticky="nsew")

        tab_uyg = self.grafik_tabview.add("Uygulama Karşılaştırma")
        tab_uyg.grid_columnconfigure(0, weight=1)
        tab_uyg.grid_rowconfigure(1, weight=1)

        self.kars_ozet_label = ctk.CTkLabel(
            tab_uyg,
            text="Soldan en az 2 uygulama seçip 'Seçilenleri Karşılaştır' butonuna basın.",
            font=ctk.CTkFont(size=13),
            anchor="w",
            justify="left",
        )
        self.kars_ozet_label.grid(row=0, column=0, padx=10, pady=(6, 6), sticky="ew")

        self.kars_grafik_alani = ctk.CTkFrame(tab_uyg)
        self.kars_grafik_alani.grid(row=1, column=0, padx=8, pady=6, sticky="nsew")

        tab_kat = self.grafik_tabview.add("Kategori İstatistikleri")
        tab_kat.grid_columnconfigure(0, weight=1)
        tab_kat.grid_rowconfigure(0, weight=1)

        self.kat_grafik_alani = ctk.CTkFrame(tab_kat)
        self.kat_grafik_alani.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")

        return frame

    def _karsilastirma_listesini_yenile(self) -> None:
        for widget in self.secim_listesi.winfo_children():
            widget.destroy()
        self._secim_degiskenleri.clear()

        df = self.db.dataframe_getir()
        varsayilanlar = {"WhatsApp", "Instagram", "Brawl Stars"}

        for idx, (_, row) in enumerate(df.iterrows()):
            ad = str(row["uygulama_adi"])
            secili_mi = ad in varsayilanlar or (len(df) <= 3 and idx < 2)
            var = tk.BooleanVar(value=secili_mi)
            self._secim_degiskenleri[ad] = var
            cb = ctk.CTkCheckBox(
                self.secim_listesi,
                text=f"{ad} ({row['risk_skoru']:.0f})",
                variable=var,
            )
            cb.pack(anchor="w", padx=6, pady=4)

        if sum(1 for v in self._secim_degiskenleri.values() if v.get()) >= 2:
            self._secilenleri_karsilastir()

    def _secilenleri_karsilastir(self) -> None:
        secilenler = [ad for ad, var in self._secim_degiskenleri.items() if var.get()]
        if len(secilenler) < 2:
            messagebox.showwarning("Yetersiz Seçim", "Karşılaştırma için en az 2 uygulama seçin.")
            return

        df = self.db.dataframe_getir()
        try:
            ozet = uygulamalari_karsilastir(df, secilenler)
        except ValueError as hata:
            messagebox.showwarning("Uyarı", str(hata))
            return

        kars_df = ozet["karsilastirma_df"]
        self.kars_ozet_label.configure(
            text=(
                f"En Riskli: {ozet['en_riskli_uygulama']} ({ozet['en_riskli_skor']:.1f})  |  "
                f"En Güvenli: {ozet['en_guvenli_uygulama']} ({ozet['en_guvenli_skor']:.1f})  |  "
                f"Risk Farkı: {ozet['risk_farki']:.1f}  |  Ort. Risk: {ozet['ortalama_risk_skoru']:.1f}"
            )
        )

        if self._kars_canvas is not None:
            self._kars_canvas.get_tk_widget().destroy()

        fig = Figure(figsize=(8.2, 4.6), dpi=100)
        ax1 = fig.add_subplot(121)
        ax2 = fig.add_subplot(122)

        adlar = kars_df["uygulama_adi"].tolist()
        x = np.arange(len(adlar))
        w = 0.36

        b1 = ax1.bar(x - w / 2, kars_df["toplam_izin_sayisi"], w, label="Toplam İzin", color="#2563eb")
        b2 = ax1.bar(x + w / 2, kars_df["hassas_izin_sayisi"], w, label="Hassas İzin", color="#ef4444")
        ax1.set_title("Toplam vs Hassas İzin", fontsize=10, fontweight="bold")
        ax1.set_xticks(x)
        ax1.set_xticklabels(adlar, rotation=22, ha="right", fontsize=8)
        ax1.legend(frameon=False, fontsize=8)
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        ax1.bar_label(b1, padding=2, fontsize=8)
        ax1.bar_label(b2, padding=2, fontsize=8)

        renkler = [RISK_RENKLERI.get(s, "#64748b") for s in kars_df["risk_seviyesi"]]
        b3 = ax2.bar(x, kars_df["risk_skoru"], width=0.5, color=renkler)
        ax2.set_title("Gizlilik Risk Skoru (0-100)", fontsize=10, fontweight="bold")
        ax2.set_xticks(x)
        ax2.set_xticklabels(adlar, rotation=22, ha="right", fontsize=8)
        ax2.set_ylim(0, 112)
        ax2.grid(axis="y", linestyle="--", alpha=0.35)
        ax2.bar_label(b3, fmt="%.1f", padding=2, fontsize=8)

        fig.tight_layout()

        self._kars_canvas = FigureCanvasTkAgg(fig, master=self.kars_grafik_alani)
        self._kars_canvas.draw()
        self._kars_canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)

    def _kategori_grafigini_ciz(self) -> None:
        df = self.db.dataframe_getir()
        kat_df = kategori_istatistikleri(df)

        if self._kat_canvas is not None:
            self._kat_canvas.get_tk_widget().destroy()
            self._kat_canvas = None

        if kat_df.empty:
            return

        fig = Figure(figsize=(8.2, 4.6), dpi=100)
        ax1 = fig.add_subplot(121)
        ax2 = fig.add_subplot(122)

        kategoriler = kat_df["kategori"].tolist()
        x = np.arange(len(kategoriler))
        w = 0.35

        b1 = ax1.bar(x - w / 2, kat_df["ortalama_toplam_izin"], w, label="Ort. Toplam İzin", color="#3b82f6")
        b2 = ax1.bar(x + w / 2, kat_df["ortalama_hassas_izin"], w, label="Ort. Hassas İzin", color="#f97316")
        ax1.set_title("Kategori Bazlı Ortalama İzinler", fontsize=10, fontweight="bold")
        ax1.set_xticks(x)
        ax1.set_xticklabels(kategoriler, rotation=20, ha="right", fontsize=8)
        ax1.legend(frameon=False, fontsize=8)
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        ax1.bar_label(b1, fmt="%.1f", padding=2, fontsize=8)
        ax1.bar_label(b2, fmt="%.1f", padding=2, fontsize=8)

        b3 = ax2.bar(x, kat_df["ortalama_risk_skoru"], width=0.5, color="#8b5cf6")
        ax2.set_title("Kategori Bazlı Ort. Risk Skoru", fontsize=10, fontweight="bold")
        ax2.set_xticks(x)
        ax2.set_xticklabels(kategoriler, rotation=20, ha="right", fontsize=8)
        ax2.set_ylim(0, 112)
        ax2.grid(axis="y", linestyle="--", alpha=0.35)
        ax2.bar_label(b3, fmt="%.1f", padding=2, fontsize=8)

        fig.tight_layout()

        self._kat_canvas = FigureCanvasTkAgg(fig, master=self.kat_grafik_alani)
        self._kat_canvas.draw()
        self._kat_canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)


def main() -> None:
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    uygulama = MobilGizlilikMasaustu()
    uygulama.mainloop()


if __name__ == "__main__":
    main()
