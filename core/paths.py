"""Hem normal Python çalışmasında hem PyInstaller --onefile .exe içinde dosya yolu yönetimi."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Union


def is_frozen() -> bool:
    """Uygulamanın PyInstaller ile paketlenmiş çalıştırılabilir dosya (.exe) olup olmadığını döndürür."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_bundle_dir() -> Path:
    """Salt-okunur paketlenmiş kaynakların (CSV, asset vb.) bulunduğu kök dizini döndürür."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_app_dir() -> Path:
    """Yazılabilir uygulama dizinini döndürür (.exe yanındaki klasör veya proje kök dizini)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_path(relative_path: Union[str, Path]) -> Path:
    """Paketlenmiş bir kaynağın tam yolunu döndürür."""
    return get_bundle_dir() / Path(relative_path)


def get_csv_path(custom_path: Optional[Union[str, Path]] = None) -> Path:
    """Başlangıç veri seti (mobil_uygulama_izinleri.csv) için mevcut en uygun dosya yolunu bulur."""
    if custom_path is not None:
        return Path(custom_path)

    candidates = [
        get_bundle_dir() / "data" / "mobil_uygulama_izinleri.csv",
        get_bundle_dir() / "mobil_uygulama_izinleri.csv",
        get_app_dir() / "data" / "mobil_uygulama_izinleri.csv",
        get_app_dir() / "mobil_uygulama_izinleri.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


def get_db_path(custom_path: Optional[Union[str, Path]] = None) -> Path:
    """Yazılabilir SQLite veritabanı (kutuphane.db) dosya yolunu döndürür."""
    if custom_path is not None:
        return Path(custom_path)
    return get_app_dir() / "kutuphane.db"
