"""Safe JSON CRUD operations and PyInstaller-aware asset path resolution."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from core.constants import (
    DEFAULT_AUDIO_ENABLED,
    DEFAULT_THEME,
    FONT_SIZE_MUSHAF_DEFAULT,
    FONT_SIZE_MUSHAF_MAX,
    FONT_SIZE_MUSHAF_MIN,
    THEMES,
)
from data.templates import get_default_save_data, get_default_surat_data


# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------
def _app_root_dir() -> Path:
    """Return the package root directory when running from source."""
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    """Resolve a read-only bundled resource (works from source and PyInstaller)."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            bundled = Path(meipass).joinpath(*parts)
            if bundled.exists():
                return bundled
        return Path(sys.executable).resolve().parent.joinpath(*parts)
    return _app_root_dir().joinpath(*parts)


def _is_dir_writable(directory: Path) -> bool:
    """Check whether we can create/write files inside the target directory."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe_fd, probe_name = tempfile.mkstemp(prefix=".probe_", dir=str(directory))
        os.close(probe_fd)
        os.unlink(probe_name)
        return True
    except OSError:
        return False


def _resolve_save_path() -> Path:
    """Resolve the writable save_data.json path (never inside sys._MEIPASS)."""
    if getattr(sys, "frozen", False):
        exe_assets = Path(sys.executable).resolve().parent / "assets"
        if _is_dir_writable(exe_assets):
            return exe_assets / "save_data.json"
        return Path.home() / ".murojaah_ceria" / "save_data.json"
    return _app_root_dir() / "assets" / "save_data.json"


def _is_chunk_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(c, str) and c.strip() for c in value)
    )


# ---------------------------------------------------------------------------
# FileManager
# ---------------------------------------------------------------------------
class FileManager:
    """Handles safe atomic JSON reads, writes, and schema validation/repair."""

    def __init__(
        self,
        surat_path: Path | str | None = None,
        save_path: Path | str | None = None,
    ) -> None:
        self.surat_path = (
            Path(surat_path) if surat_path is not None
            else resource_path("assets", "data_surat.json")
        )
        self.save_path = Path(save_path) if save_path is not None else _resolve_save_path()

    # ---------------- low-level ----------------
    @staticmethod
    def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
        """Write JSON atomically using a sibling temp file and os.replace."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_fd, tmp_name = tempfile.mkstemp(
            prefix=f".{path.stem}_", suffix=".tmp", dir=str(path.parent)
        )
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, path)
        except Exception:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # ---------------- surah data ----------------
    @staticmethod
    def _normalize_surat_data(data: Any) -> dict[str, Any] | None:
        """Validate surah data; convert legacy flat `chunks` into `ayat`.

        Returns a normalized dict, or None if the data is unusable.
        """
        if not isinstance(data, dict):
            return None
        surat = data.get("surat")
        if not isinstance(surat, dict) or not surat:
            return None

        normalized: dict[str, Any] = {}
        for sid, entry in surat.items():
            if not isinstance(entry, dict):
                return None
            nama = entry.get("nama")
            if not isinstance(nama, str) or not nama.strip():
                return None

            ayat = entry.get("ayat")
            legacy = False
            if isinstance(ayat, list) and ayat and all(_is_chunk_list(a) for a in ayat):
                ayat_clean = [list(a) for a in ayat]
            elif _is_chunk_list(entry.get("chunks")):
                # Legacy format: no ayah boundaries known.
                ayat_clean = [list(entry["chunks"])]
                legacy = True
            else:
                return None

            raw_juz = entry.get("juz")
            juz_clean: list[int] = []
            if isinstance(raw_juz, list):
                juz_clean = sorted(
                    {int(j) for j in raw_juz if not isinstance(j, bool) and isinstance(j, int) and 1 <= j <= 30}
                )

            normalized[str(sid)] = {
                "nama": nama,
                "nama_arab": str(entry.get("nama_arab", "")),
                "juz": juz_clean,
                "ayat": ayat_clean,
                "legacy": legacy,
            }
        return {"surat": normalized}

    def load_surat_data(self) -> dict[str, Any]:
        """Load surah data, recreating defaults if missing or invalid."""
        if self.surat_path.exists():
            try:
                with self.surat_path.open("r", encoding="utf-8") as handle:
                    normalized = self._normalize_surat_data(json.load(handle))
                if normalized is not None:
                    return normalized
            except (OSError, json.JSONDecodeError, ValueError):
                pass

        default_data = get_default_surat_data()
        try:
            self._atomic_write_json(self.surat_path, default_data)
        except OSError:
            pass  # bundled path may be read-only
        return self._normalize_surat_data(default_data)  # type: ignore[return-value]

    # ---------------- save data ----------------
    @staticmethod
    def _repair_save_data(raw: Any) -> tuple[dict[str, Any], bool]:
        """Normalize/repair save data (and migrate old multi-profile format)."""
        if not isinstance(raw, dict):
            return get_default_save_data(), True

        modified = False

        # Migration from the old multi-profile structure.
        if "players" in raw and "stars" not in raw:
            players = raw.get("players") if isinstance(raw.get("players"), dict) else {}
            last = raw.get("last_active_player")
            source = players.get(last) if isinstance(players.get(last), dict) else {}
            raw = {
                "stars": source.get("stars", 0),
                "completed_surahs": source.get("completed_surahs", []),
            }
            modified = True

        raw_stars = raw.get("stars", 0)
        if isinstance(raw_stars, bool) or not isinstance(raw_stars, int) or raw_stars < 0:
            try:
                stars = 0 if isinstance(raw_stars, bool) else max(0, int(raw_stars))
            except (TypeError, ValueError):
                stars = 0
            modified = True
        else:
            stars = raw_stars

        completed: list[str] = []
        raw_completed = raw.get("completed_surahs", [])
        if not isinstance(raw_completed, list):
            modified = True
            raw_completed = []
        for item in raw_completed:
            item_str = str(item)
            if item_str != item or item_str in completed:
                modified = True
            if item_str not in completed:
                completed.append(item_str)

        raw_progress = raw.get("surah_progress")
        surah_progress: dict[str, int] = {}
        if raw_progress is None:
            if "surah_progress" not in raw:
                modified = True
        elif not isinstance(raw_progress, dict):
            modified = True
        else:
            for sid, chunk_idx in raw_progress.items():
                sid_str = str(sid)
                if sid_str != sid:
                    modified = True
                if isinstance(chunk_idx, bool) or not isinstance(chunk_idx, int) or chunk_idx <= 0:
                    modified = True
                    continue
                surah_progress[sid_str] = chunk_idx

        raw_last_surah = raw.get("last_surah_id")
        if "last_surah_id" not in raw:
            modified = True
        if raw_last_surah is None:
            last_surah_id: str | None = None
        else:
            candidate = str(raw_last_surah)
            if candidate in surah_progress:
                if candidate != raw_last_surah:
                    modified = True
                last_surah_id = candidate
            else:
                last_surah_id = None
                modified = True

        raw_settings = raw.get("settings")
        if not isinstance(raw_settings, dict):
            raw_settings = {}
            modified = True

        theme = raw_settings.get("theme", DEFAULT_THEME)
        if theme not in THEMES:
            theme = DEFAULT_THEME
            modified = True

        font_size = raw_settings.get("font_size", FONT_SIZE_MUSHAF_DEFAULT)
        if isinstance(font_size, bool) or not isinstance(font_size, int):
            font_size = FONT_SIZE_MUSHAF_DEFAULT
            modified = True
        clamped = max(FONT_SIZE_MUSHAF_MIN, min(FONT_SIZE_MUSHAF_MAX, font_size))
        if clamped != font_size:
            modified = True

        audio_enabled = raw_settings.get("audio_enabled", DEFAULT_AUDIO_ENABLED)
        if not isinstance(audio_enabled, bool):
            audio_enabled = DEFAULT_AUDIO_ENABLED
            modified = True
        if "audio_enabled" not in raw_settings:
            modified = True

        repaired = {
            "stars": stars,
            "completed_surahs": completed,
            "surah_progress": surah_progress,
            "last_surah_id": last_surah_id,
            "settings": {
                "theme": theme,
                "font_size": clamped,
                "audio_enabled": audio_enabled,
            },
        }
        return repaired, modified

    def load_save_data(self) -> dict[str, Any]:
        """Load save data, auto-recreating or repairing it if needed."""
        if self.save_path.exists():
            try:
                with self.save_path.open("r", encoding="utf-8") as handle:
                    raw = json.load(handle)
                repaired, modified = self._repair_save_data(raw)
                if modified:
                    self.save_data(repaired)
                return repaired
            except (OSError, json.JSONDecodeError, ValueError):
                pass

        default_save = get_default_save_data()
        self.save_data(default_save)
        return default_save

    def save_data(self, data: dict[str, Any]) -> bool:
        """Persist progression atomically to save_data.json."""
        repaired, _ = self._repair_save_data(data)
        try:
            self._atomic_write_json(self.save_path, repaired)
            return True
        except OSError:
            return False

    # ---------------- convenience CRUD ----------------
    def update_stars(self, stars: int) -> dict[str, Any]:
        data = self.load_save_data()
        data["stars"] = max(0, int(stars))
        self.save_data(data)
        return data

    def add_completed_surah(self, surah_id: str) -> dict[str, Any]:
        data = self.load_save_data()
        if str(surah_id) not in data["completed_surahs"]:
            data["completed_surahs"].append(str(surah_id))
        self.save_data(data)
        return data

    def update_setting(self, key: str, value: Any) -> dict[str, Any]:
        data = self.load_save_data()
        data["settings"][key] = value
        self.save_data(data)
        return self.load_save_data()
