"""Mobil Uygulama İzin ve Gizlilik Analiz Sistemi - Streamlit Web Uygulaması."""

from __future__ import annotations

from typing import List, Optional

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from core.analyzer import kategori_istatistikleri, uygulamalari_karsilastir
from core.database import KutuphaneVeritabani
from core.models import Uygulama
from core.scraper import PlayStoreBaglantiHatasi, ScrapeSonucu, uygulama_bilgisi_cek

matplotlib.use("Agg")

RISK_RENKLERI = {
    "Düşük": "#16a34a",
    "Orta": "#d97706",
    "Yüksek": "#dc2626",
}

ORNEK_UYGULAMALAR = {
    "WhatsApp": "https://play.google.com/store/apps/details?id=com.whatsapp&hl=tr",
    "Instagram": "https://play.google.com/store/apps/details?id=com.instagram.android&hl=tr",
    "Spotify": "https://play.google.com/store/apps/details?id=com.spotify.music&hl=tr",
    "Brawl Stars": "https://play.google.com/store/apps/details?id=com.supercell.brawlstars&hl=tr",
}


def _veritabani_getir() -> KutuphaneVeritabani:
    """Streamlit oturumu için SQLite veritabanı yöneticisini döndürür."""
    if "db" not in st.session_state:
        st.session_state["db"] = KutuphaneVeritabani()
    return st.session_state["db"]


def _risk_rozeti_html(risk_skoru: float, risk_seviyesi: str) -> str:
    renk = RISK_RENKLERI.get(risk_seviyesi, "#64748b")
    return (
        f'<div style="display:inline-flex;align-items:center;gap:10px;'
        f'padding:8px 16px;border-radius:10px;background:{renk}18;'
        f'border:1px solid {renk};color:{renk};font-weight:700;font-size:1.05rem;">'
        f'<span>Gizlilik Riski: {risk_seviyesi}</span>'
        f'<span style="background:{renk};color:#ffffff;padding:2px 10px;'
        f'border-radius:999px;font-size:0.95rem;">{risk_skoru:.1f} / 100</span>'
        f"</div>"
    )


def _hassas_rozetleri_goster(uygulama: Uygulama) -> None:
    kolonlar = st.columns(4)
    bayraklar = [
        ("Konum", uygulama.konum),
        ("Mikrofon", uygulama.mikrofon),
        ("Kamera", uygulama.kamera),
        ("Rehber", uygulama.rehber),
    ]
    for col, (etiket, deger) in zip(kolonlar, bayraklar):
        durum_metni = "Erişim Var" if deger else "Erişim Yok"
        renk = "#dc2626" if deger else "#16a34a"
        ikon = "🔴" if deger else "🟢"
        col.markdown(
            f'<div style="padding:10px 12px;border-radius:10px;border:1px solid {renk}55;'
            f'background:{renk}12;text-align:center;">'
            f'<div style="font-size:0.85rem;opacity:0.85;">{etiket}</div>'
            f'<div style="font-weight:700;color:{renk};margin-top:4px;">{ikon} {durum_metni}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )


def _izin_tablosu_goster(uygulama: Uygulama, sadece_hassas: bool = False) -> None:
    izinler = uygulama.izinler
    if sadece_hassas:
        izinler = [i for i in izinler if i.hassas_mi]

    if not izinler:
        st.info("Gösterilecek izin kaydı bulunamadı.")
        return

    tablo = pd.DataFrame(
        [
            {
                "İzin Grubu": i.grup,
                "İzin Açıklaması": i.ad,
                "Hassas mı?": "Evet" if i.hassas_mi else "Hayır",
                "Hassas Kategori": i.hassas_kategori or "-",
            }
            for i in izinler
        ]
    )
    st.dataframe(tablo, use_container_width=True, hide_index=True)


def _karsilastirma_grafigi_olustur(kars_df: pd.DataFrame) -> plt.Figure:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    fig.patch.set_facecolor("white")

    uygulamalar = kars_df["uygulama_adi"].tolist()
    x = np.arange(len(uygulamalar))
    genislik = 0.36

    b1 = ax1.bar(
        x - genislik / 2,
        kars_df["toplam_izin_sayisi"],
        genislik,
        label="Toplam İzin",
        color="#2563eb",
    )
    b2 = ax1.bar(
        x + genislik / 2,
        kars_df["hassas_izin_sayisi"],
        genislik,
        label="Hassas İzin",
        color="#ef4444",
    )
    ax1.set_title("Toplam vs Hassas İzin Sayısı", fontsize=11, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(uygulamalar, rotation=20, ha="right", fontsize=9)
    ax1.set_ylabel("İzin Adedi")
    ax1.legend(frameon=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.bar_label(b1, padding=2, fontsize=8)
    ax1.bar_label(b2, padding=2, fontsize=8)

    skorlar = kars_df["risk_skoru"].tolist()
    renkler = [RISK_RENKLERI.get(sev, "#64748b") for sev in kars_df["risk_seviyesi"]]
    b3 = ax2.bar(x, skorlar, width=0.52, color=renkler)
    ax2.set_title("Gizlilik Risk Skoru (0 - 100)", fontsize=11, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(uygulamalar, rotation=20, ha="right", fontsize=9)
    ax2.set_ylabel("Risk Skoru")
    ax2.set_ylim(0, 112)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.bar_label(b3, fmt="%.1f", padding=2, fontsize=8)

    fig.tight_layout()
    return fig


def _kategori_grafigi_olustur(kat_df: pd.DataFrame) -> plt.Figure:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    fig.patch.set_facecolor("white")

    kategoriler = kat_df["kategori"].tolist()
    x = np.arange(len(kategoriler))
    genislik = 0.35

    b1 = ax1.bar(
        x - genislik / 2,
        kat_df["ortalama_toplam_izin"],
        genislik,
        label="Ort. Toplam İzin",
        color="#3b82f6",
    )
    b2 = ax1.bar(
        x + genislik / 2,
        kat_df["ortalama_hassas_izin"],
        genislik,
        label="Ort. Hassas İzin",
        color="#f97316",
    )
    ax1.set_title("Kategorilere Göre Ortalama İzin Sayısı", fontsize=11, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(kategoriler, rotation=18, ha="right", fontsize=9)
    ax1.set_ylabel("Ortalama İzin")
    ax1.legend(frameon=False)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.bar_label(b1, fmt="%.1f", padding=2, fontsize=8)
    ax1.bar_label(b2, fmt="%.1f", padding=2, fontsize=8)

    b3 = ax2.bar(x, kat_df["ortalama_risk_skoru"], width=0.5, color="#8b5cf6")
    ax2.set_title("Kategorilere Göre Ortalama Gizlilik Risk Skoru", fontsize=11, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(kategoriler, rotation=18, ha="right", fontsize=9)
    ax2.set_ylabel("Ortalama Risk Skoru (0-100)")
    ax2.set_ylim(0, 112)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.bar_label(b3, fmt="%.1f", padding=2, fontsize=8)

    fig.tight_layout()
    return fig


def _sekme_canli_analiz(db: KutuphaneVeritabani) -> None:
    st.subheader("Google Play Store Canlı Uygulama Analizi")
    st.caption(
        "Bir Google Play Store bağlantısı veya Android paket adı girerek "
        "uygulamanın güncel izinlerini ve gizlilik risk skorunu analiz edin."
    )

    if "girdi_url" not in st.session_state:
        st.session_state["girdi_url"] = ""

    st.markdown("**Hızlı Örnekler:**")
    ornek_kolonlar = st.columns(len(ORNEK_UYGULAMALAR))
    for col, (etiket, link) in zip(ornek_kolonlar, ORNEK_UYGULAMALAR.items()):
        if col.button(etiket, use_container_width=True, key=f"ornek_{etiket}"):
            st.session_state["girdi_url"] = link

    with st.form("canli_analiz_formu", clear_on_submit=False):
        url_girdisi = st.text_input(
            "Google Play URL'si veya Paket Adı",
            value=st.session_state["girdi_url"],
            placeholder="https://play.google.com/store/apps/details?id=com.whatsapp&hl=tr veya com.whatsapp",
        )
        analiz_basildi = st.form_submit_button("Analiz Et", type="primary", use_container_width=True)

    if analiz_basildi:
        st.session_state["girdi_url"] = url_girdisi
        with st.spinner("Google Play Store verileri çekiliyor ve izinler analiz ediliyor..."):
            try:
                sonuc = uygulama_bilgisi_cek(url_girdisi, db=db)
                st.session_state["son_analiz"] = sonuc
                st.session_state["son_hata"] = None
            except (ValueError, PlayStoreBaglantiHatasi) as hata:
                st.session_state["son_analiz"] = None
                st.session_state["son_hata"] = str(hata)

    if st.session_state.get("son_hata"):
        st.error(st.session_state["son_hata"])

    sonuc: Optional[ScrapeSonucu] = st.session_state.get("son_analiz")
    if sonuc is None:
        return

    uygulama = sonuc.uygulama
    if sonuc.uyari:
        st.warning(sonuc.uyari)

    st.divider()
    sol, sag = st.columns([1, 5])
    with sol:
        if uygulama.simge_url:
            st.image(uygulama.simge_url, width=84)
        else:
            st.markdown(
                '<div style="width:84px;height:84px;border-radius:16px;background:#1e293b;'
                'color:#e2e8f0;display:flex;align-items:center;justify-content:center;'
                'font-size:2rem;font-weight:700;">📱</div>',
                unsafe_allow_html=True,
            )

    with sag:
        st.markdown(f"### {uygulama.uygulama_adi}")
        puan_metni = f"⭐ {uygulama.puan:.2f}" if uygulama.puan is not None else "⭐ Puan bilgisi yok"
        st.caption(
            f"**Geliştirici:** {uygulama.gelistirici}  |  "
            f"**Kategori:** {uygulama.kategori}  |  "
            f"**Paket:** `{uygulama.paket_adi}`  |  {puan_metni}"
        )
        st.markdown(_risk_rozeti_html(uygulama.risk_skoru, uygulama.risk_seviyesi), unsafe_allow_html=True)

    st.progress(min(1.0, max(0.0, uygulama.risk_skoru / 100.0)))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Toplam İzin", uygulama.toplam_izin_sayisi)
    m2.metric("Hassas İzin", uygulama.hassas_izin_sayisi)
    m3.metric("Gizlilik Risk Skoru", f"{uygulama.risk_skoru:.1f} / 100")
    m4.metric("Risk Seviyesi", uygulama.risk_seviyesi)

    st.markdown("#### Kritik Hassas Erişim Durumu")
    _hassas_rozetleri_goster(uygulama)

    st.markdown("#### Talep Edilen İzinler")
    sadece_hassas = st.checkbox("Yalnızca hassas izinleri göster", value=False, key="canli_sadece_hassas")
    _izin_tablosu_goster(uygulama, sadece_hassas=sadece_hassas)

    st.divider()
    if st.button("💾 Kütüphaneye Kaydet", type="primary", use_container_width=True, key="kaydet_btn"):
        db.uygulama_kaydet(uygulama)
        st.success(f"'{uygulama.uygulama_adi}' ({uygulama.paket_adi}) SQLite kütüphanesine kaydedildi.")


def _sekme_kutuphane(db: KutuphaneVeritabani) -> None:
    st.subheader("Uygulama Kütüphanem (SQLite)")

    tum_df = db.dataframe_getir()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Kayıtlı Uygulama", len(tum_df))
    k2.metric(
        "Ortalama Risk Skoru",
        f"{tum_df['risk_skoru'].mean():.1f}" if not tum_df.empty else "0.0",
    )
    k3.metric(
        "Yüksek Riskli",
        int((tum_df["risk_seviyesi"] == "Yüksek").sum()) if not tum_df.empty else 0,
    )
    k4.metric(
        "Ortalama Hassas İzin",
        f"{tum_df['hassas_izin_sayisi'].mean():.1f}" if not tum_df.empty else "0.0",
    )

    f1, f2, f3 = st.columns([2, 1.3, 1.3])
    arama = f1.text_input("Uygulama, paket adı veya geliştirici ara", placeholder="Örn: WhatsApp, Roblox...")
    kategoriler = ["Tümü"] + db.kategorileri_getir()
    secili_kategori = f2.selectbox("Kategori Filtresi", kategoriler)
    secili_risk = f3.selectbox("Risk Seviyesi", ["Tümü", "Yüksek", "Orta", "Düşük"])

    df = db.dataframe_getir(
        kategori=secili_kategori,
        arama=arama,
        risk_seviyesi=secili_risk,
    )

    if df.empty:
        st.info("Seçilen filtrelere uygun uygulama bulunamadı.")
        return

    gorunum_df = df[
        [
            "uygulama_adi",
            "paket_adi",
            "kategori",
            "toplam_izin_sayisi",
            "hassas_izin_sayisi",
            "risk_skoru",
            "risk_seviyesi",
            "konum",
            "mikrofon",
            "kamera",
            "rehber",
            "kaynak",
        ]
    ].rename(
        columns={
            "uygulama_adi": "Uygulama",
            "paket_adi": "Paket Adı",
            "kategori": "Kategori",
            "toplam_izin_sayisi": "Toplam İzin",
            "hassas_izin_sayisi": "Hassas İzin",
            "risk_skoru": "Risk Skoru",
            "risk_seviyesi": "Risk Seviyesi",
            "konum": "Konum",
            "mikrofon": "Mikrofon",
            "kamera": "Kamera",
            "rehber": "Rehber",
            "kaynak": "Kaynak",
        }
    )

    st.dataframe(gorunum_df, use_container_width=True, hide_index=True)

    csv_verisi = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 Güncel Kütüphaneyi CSV Olarak İndir",
        data=csv_verisi,
        file_name="mobil_gizlilik_kutuphanesi.csv",
        mime="text/csv",
    )

    st.divider()
    st.markdown("#### Tekil Uygulama Detayı & Kayıt Yönetimi")
    secenekler = {
        f"{satir['uygulama_adi']} ({satir['paket_adi']})": str(satir["paket_adi"])
        for _, satir in df.iterrows()
    }
    secilen_etiket = st.selectbox("Detayını görmek istediğiniz uygulamayı seçin", list(secenekler.keys()))
    secilen_paket = secenekler[secilen_etiket]
    detay_uyg = db.paket_adiyla_getir(secilen_paket)

    if detay_uyg is not None:
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(f"**{detay_uyg.uygulama_adi}** — {detay_uyg.gelistirici} (`{detay_uyg.kategori}`)")
            st.markdown(
                _risk_rozeti_html(detay_uyg.risk_skoru, detay_uyg.risk_seviyesi),
                unsafe_allow_html=True,
            )
            st.caption(f"Kaynak: {detay_uyg.kaynak} | Eklenme Tarihi: {detay_uyg.eklenme_tarihi}")
        with c2:
            if st.button("🗑️ Kaydı Sil", type="secondary", use_container_width=True):
                db.uygulama_sil(detay_uyg.paket_adi)
                st.success(f"'{detay_uyg.uygulama_adi}' kütüphaneden silindi.")
                st.rerun()

        _hassas_rozetleri_goster(detay_uyg)
        with st.expander(f"Kayıtlı İzin Detayları ({len(detay_uyg.izinler)} kayıt)"):
            _izin_tablosu_goster(detay_uyg)


def _sekme_karsilastir(db: KutuphaneVeritabani) -> None:
    st.subheader("Uygulama Karşılaştırma ve Kategori İstatistikleri")
    df = db.dataframe_getir()

    if df.empty:
        st.info("Karşılaştırma yapabilmek için kütüphanede en az 2 uygulama bulunmalıdır.")
        return

    tum_adlar: List[str] = df["uygulama_adi"].tolist()
    varsayilan = [ad for ad in ("WhatsApp", "Instagram", "Brawl Stars") if ad in tum_adlar]
    if len(varsayilan) < 2:
        varsayilan = tum_adlar[: min(3, len(tum_adlar))]

    secilenler = st.multiselect(
        "Karşılaştırılacak uygulamaları seçin (en az 2 uygulama)",
        options=tum_adlar,
        default=varsayilan,
    )

    if len(secilenler) >= 2:
        ozet = uygulamalari_karsilastir(df, secilenler)
        kars_df = ozet["karsilastirma_df"]

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("En Yüksek Risk", ozet["en_riskli_uygulama"], f"{ozet['en_riskli_skor']:.1f}")
        s2.metric("En Düşük Risk", ozet["en_guvenli_uygulama"], f"{ozet['en_guvenli_skor']:.1f}")
        s3.metric("Risk Farkı", f"{ozet['risk_farki']:.1f} puan")
        s4.metric("Seçilen Ort. Risk", f"{ozet['ortalama_risk_skoru']:.1f}")

        matris_gorunum = kars_df.copy()
        for col in ("konum", "mikrofon", "kamera", "rehber"):
            matris_gorunum[col] = matris_gorunum[col].map(lambda v: "✅ Var" if v else "❌ Yok")

        matris_gorunum = matris_gorunum.rename(
            columns={
                "uygulama_adi": "Uygulama",
                "kategori": "Kategori",
                "toplam_izin_sayisi": "Toplam İzin",
                "hassas_izin_sayisi": "Hassas İzin",
                "risk_skoru": "Risk Skoru",
                "risk_seviyesi": "Risk Seviyesi",
                "konum": "Konum",
                "mikrofon": "Mikrofon",
                "kamera": "Kamera",
                "rehber": "Rehber",
            }
        )
        st.markdown("#### Hassas İzin Karşılaştırma Matrisi")
        st.dataframe(matris_gorunum, use_container_width=True, hide_index=True)

        fig_kars = _karsilastirma_grafigi_olustur(kars_df)
        st.pyplot(fig_kars)
        plt.close(fig_kars)
    else:
        st.warning("Yan yana karşılaştırma için lütfen en az 2 uygulama seçin.")

    st.divider()
    st.markdown("#### Kategori Bazlı Ortalama İzin ve Risk İstatistikleri")
    kat_df = kategori_istatistikleri(df)
    if not kat_df.empty:
        st.dataframe(
            kat_df.rename(
                columns={
                    "kategori": "Kategori",
                    "uygulama_sayisi": "Uygulama Sayısı",
                    "ortalama_toplam_izin": "Ort. Toplam İzin",
                    "ortalama_hassas_izin": "Ort. Hassas İzin",
                    "ortalama_risk_skoru": "Ort. Risk Skoru",
                    "konum_yuzde": "Konum (%)",
                    "mikrofon_yuzde": "Mikrofon (%)",
                    "kamera_yuzde": "Kamera (%)",
                    "rehber_yuzde": "Rehber (%)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
        fig_kat = _kategori_grafigi_olustur(kat_df)
        st.pyplot(fig_kat)
        plt.close(fig_kat)


def main() -> None:
    st.set_page_config(
        page_title="Mobil Uygulama İzin ve Gizlilik Analiz Sistemi",
        page_icon="🛡️",
        layout="wide",
    )

    st.title("🛡️ Mobil Uygulama İzin ve Gizlilik Analiz Sistemi")
    st.caption(
        "Google Play Store canlı izin analizi, kalıcı SQLite kütüphanesi ve "
        "kategori/uygulama bazlı gizlilik risk karşılaştırma platformu"
    )

    db = _veritabani_getir()

    with st.sidebar:
        st.header("Navigasyon")
        secili_sayfa = st.radio(
            "Ekran Seçin",
            [
                "🔍 Canlı Uygulama Analizi",
                "📚 Uygulama Kütüphanem",
                "📊 Karşılaştır & İstatistikler",
            ],
            label_visibility="collapsed",
        )
        st.divider()
        st.metric("Kütüphanedeki Uygulamalar", db.kayit_sayisi())
        st.caption("Ortak Çekirdek: `core/` | Veritabanı: `kutuphane.db`")

    if secili_sayfa == "🔍 Canlı Uygulama Analizi":
        _sekme_canli_analiz(db)
    elif secili_sayfa == "📚 Uygulama Kütüphanem":
        _sekme_kutuphane(db)
    else:
        _sekme_karsilastir(db)


if __name__ == "__main__":
    main()
