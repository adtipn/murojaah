"""Pure-Python quiz state, chunk/ayah tracking, choice shuffling, and scoring."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from core.constants import (
    CHOICES_COUNT,
    FONT_SIZE_MUSHAF_MAX,
    FONT_SIZE_MUSHAF_MIN,
    THEMES,
)
from data.file_manager import FileManager


def _surah_sort_key(surah_id: str) -> tuple[int, int | str]:
    """Sort numeric surah IDs numerically first, then lexicographically."""
    return (0, int(surah_id)) if surah_id.isdigit() else (1, surah_id)


@dataclass(frozen=True)
class Chunk:
    """A single answerable chunk, aware of which ayah it belongs to."""

    text: str
    ayah: int          # 1-based ayah number
    is_ayah_end: bool  # True if this chunk closes its ayah
    index: int = 0     # 0-based flat chunk index within the surah


class GameEngine:
    """Manages quiz progression, randomized options, stars, and settings."""

    def __init__(self, file_manager: FileManager, rng: random.Random | None = None) -> None:
        self._file_manager = file_manager
        self._rng = rng if rng is not None else random.Random()

        self._surahs: dict[str, dict[str, Any]] = file_manager.load_surat_data()["surat"]
        self._save: dict[str, Any] = file_manager.load_save_data()

        self._current_surah_id: str = sorted(self._surahs, key=_surah_sort_key)[0]
        self._chunks: list[Chunk] = []
        self._current_index = 0
        self._wrong_count = 0
        self._stars_this_round = 0
        self._cached_choices: list[str] | None = None
        self._load_chunks()

    # ------------------------------------------------------------------ helpers
    def _load_chunks(self) -> None:
        ayat = self._surahs[self._current_surah_id]["ayat"]
        chunks: list[Chunk] = []
        idx = 0
        for ai, a in enumerate(ayat):
            for ci, c in enumerate(a):
                chunks.append(
                    Chunk(
                        text=c,
                        ayah=ai + 1,
                        is_ayah_end=(ci == len(a) - 1),
                        index=idx,
                    )
                )
                idx += 1
        self._chunks = chunks

    def _persist(self) -> None:
        self._file_manager.save_data(self._save)

    # ------------------------------------------------------------------ progress
    @property
    def stars(self) -> int:
        return int(self._save["stars"])

    @property
    def completed_surahs(self) -> list[str]:
        return list(self._save["completed_surahs"])

    @property
    def current_surah_id(self) -> str:
        return self._current_surah_id

    @property
    def current_surah_name(self) -> str:
        return str(self._surahs[self._current_surah_id]["nama"])

    @property
    def current_surah_arabic_name(self) -> str:
        return str(self._surahs[self._current_surah_id].get("nama_arab", ""))

    @property
    def shows_ayah_markers(self) -> bool:
        """Legacy flat-chunk data has no known ayah boundaries."""
        return not self._surahs[self._current_surah_id].get("legacy", False)

    @property
    def total_ayat(self) -> int:
        return len(self._surahs[self._current_surah_id]["ayat"])

    @property
    def current_chunks(self) -> list[str]:
        return [c.text for c in self._chunks]

    @property
    def current_index(self) -> int:
        return self._current_index

    @property
    def total_chunks(self) -> int:
        return len(self._chunks)

    @property
    def revealed(self) -> list[Chunk]:
        """Chunks already answered correctly (with ayah metadata)."""
        return self._chunks[: self._current_index]

    @property
    def revealed_chunks(self) -> list[str]:
        return [c.text for c in self.revealed]

    @property
    def last_revealed_ayah_span(self) -> tuple[int, int] | None:
        """Return (start_index, end_index) of the most recently revealed ayah portion."""
        if not self.revealed:
            return None
        target_ayah = self.revealed[-1].ayah
        matching = [c.index for c in self.revealed if c.ayah == target_ayah]
        return (matching[0], matching[-1]) if matching else None

    @property
    def current_ayah(self) -> int:
        """Ayah number of the chunk currently being guessed (or last ayah if done)."""
        if self.is_completed:
            return self.total_ayat
        return self._chunks[self._current_index].ayah

    @property
    def is_completed(self) -> bool:
        return self._current_index >= len(self._chunks)

    @property
    def wrong_count(self) -> int:
        return self._wrong_count

    @property
    def stars_this_round(self) -> int:
        return self._stars_this_round

    def get_surah_list(self) -> list[dict[str, Any]]:
        done = set(self._save["completed_surahs"])
        return [
            {
                "id": sid,
                "nama": str(self._surahs[sid]["nama"]),
                "nama_arab": str(self._surahs[sid].get("nama_arab", "")),
                "ayat_count": len(self._surahs[sid]["ayat"]),
                "chunk_count": sum(len(a) for a in self._surahs[sid]["ayat"]),
                "completed": sid in done,
            }
            for sid in sorted(self._surahs, key=_surah_sort_key)
        ]

    # ------------------------------------------------------------------ settings
    @property
    def theme(self) -> str:
        return str(self._save["settings"]["theme"])

    def set_theme(self, theme: str) -> None:
        if theme not in THEMES:
            raise ValueError(f"Unknown theme: {theme}")
        self._save["settings"]["theme"] = theme
        self._persist()

    def next_theme(self) -> str:
        """Cycle to the next available theme and persist it."""
        names = list(THEMES)
        nxt = names[(names.index(self.theme) + 1) % len(names)]
        self.set_theme(nxt)
        return nxt

    @property
    def font_size(self) -> int:
        return int(self._save["settings"]["font_size"])

    def set_font_size(self, size: int) -> int:
        clamped = max(FONT_SIZE_MUSHAF_MIN, min(FONT_SIZE_MUSHAF_MAX, int(size)))
        self._save["settings"]["font_size"] = clamped
        self._persist()
        return clamped

    @property
    def audio_enabled(self) -> bool:
        return bool(self._save["settings"]["audio_enabled"])

    def set_audio_enabled(self, enabled: bool) -> bool:
        value = bool(enabled)
        self._save["settings"]["audio_enabled"] = value
        self._persist()
        return value

    def toggle_audio(self) -> bool:
        """Toggle voice audio on/off and persist the preference."""
        return self.set_audio_enabled(not self.audio_enabled)

    # ------------------------------------------------------------------ flow
    def select_surah(self, surah_id: str) -> None:
        key = str(surah_id)
        if key not in self._surahs:
            raise ValueError(f"Unknown surah ID: {surah_id}")
        self._current_surah_id = key
        self._load_chunks()
        self.reset_current_surah()

    def reset_current_surah(self) -> None:
        self._current_index = 0
        self._wrong_count = 0
        self._stars_this_round = 0
        self._cached_choices = None

    def get_current_choices(self) -> list[str]:
        """Return 3 randomized unique choices containing the correct next chunk."""
        if self.is_completed:
            return []
        if self._cached_choices is not None:
            return list(self._cached_choices)

        correct = self._chunks[self._current_index].text
        needed = CHOICES_COUNT - 1
        pool = list(dict.fromkeys(c.text for c in self._chunks if c.text != correct))

        if len(pool) >= needed:
            distractors = self._rng.sample(pool, needed)
        else:
            distractors = list(pool)
            used = set(distractors) | {correct}
            fallback: list[str] = []
            for sid in sorted(self._surahs, key=_surah_sort_key):
                if sid == self._current_surah_id:
                    continue
                for ayah in self._surahs[sid]["ayat"]:
                    for text in ayah:
                        if text not in used:
                            used.add(text)
                            fallback.append(text)
            short = needed - len(distractors)
            if fallback and short > 0:
                distractors.extend(self._rng.sample(fallback, min(short, len(fallback))))

        options = [correct, *distractors]
        self._rng.shuffle(options)
        self._cached_choices = options
        return list(options)

    def submit_answer(self, selected: str) -> dict[str, Any]:
        """Evaluate an answer; +1 star if correct, no deduction if wrong."""
        if self.is_completed:
            return {
                "correct": False,
                "stars": self.stars,
                "completed": True,
                "chunk": selected,
                "chunk_index": None,
                "ayah_completed": False,
            }

        target = self._chunks[self._current_index]
        if selected == target.text:
            self._save["stars"] = self.stars + 1
            self._stars_this_round += 1
            self._current_index += 1
            if self.is_completed and self._current_surah_id not in self._save["completed_surahs"]:
                self._save["completed_surahs"].append(self._current_surah_id)
            self._persist()
            self._cached_choices = None
            return {
                "correct": True,
                "stars": self.stars,
                "completed": self.is_completed,
                "chunk": selected,
                "chunk_index": target.index,
                "ayah_completed": target.is_ayah_end,
            }

        self._wrong_count += 1
        return {
            "correct": False,
            "stars": self.stars,
            "completed": False,
            "chunk": selected,
            "chunk_index": target.index,
            "ayah_completed": False,
        }
