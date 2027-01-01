"""Pure-Python quiz state, chunk/ayah tracking, choice shuffling, and scoring."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Callable

from core.constants import (
    CHOICES_COUNT,
    FONT_SIZE_MUSHAF_MAX,
    FONT_SIZE_MUSHAF_MIN,
    RATE_LIMIT_COOLDOWN_MS,
    RATE_LIMIT_MAX_ATTEMPTS,
    RATE_LIMIT_MAX_COOLDOWN_MS,
    RATE_LIMIT_STEP_MS,
    RATE_LIMIT_WINDOW_MS,
    RATE_LIMIT_WRONG_THRESHOLD,
    THEMES,
    WRONG_DISABLE_MS,
)
from data.file_manager import FileManager


def _surah_sort_key(surah_id: str) -> tuple[int, int | str]:
    """Sort numeric surah IDs numerically first, then lexicographically."""
    return (0, int(surah_id)) if surah_id.isdigit() else (1, surah_id)


def format_juz_label(juz_list: list[int]) -> str:
    """Format a surah's Juz list, e.g. [1] -> 'Juz 1', [1, 2, 3] -> 'Juz 1–3'."""
    if not juz_list:
        return ""
    if len(juz_list) == 1:
        return f"Juz {juz_list[0]}"
    return f"Juz {juz_list[0]}–{juz_list[-1]}"


@dataclass(frozen=True)
class Chunk:
    """A single answerable chunk, aware of which ayah it belongs to."""

    text: str
    ayah: int          # 1-based ayah number
    is_ayah_end: bool  # True if this chunk closes its ayah
    index: int = 0     # 0-based flat chunk index within the surah


class GameEngine:
    """Manages quiz progression, randomized options, stars, and settings."""

    def __init__(
        self,
        file_manager: FileManager,
        rng: random.Random | None = None,
        clock_ms: Callable[[], float] | None = None,
    ) -> None:
        self._file_manager = file_manager
        self._rng = rng if rng is not None else random.Random()
        self._clock_ms = clock_ms if clock_ms is not None else (lambda: time.monotonic() * 1000.0)

        self._surahs: dict[str, dict[str, Any]] = file_manager.load_surat_data()["surat"]
        self._save: dict[str, Any] = file_manager.load_save_data()

        self._current_surah_id: str = sorted(self._surahs, key=_surah_sort_key)[0]
        self._chunks: list[Chunk] = []
        self._current_index = 0
        self._wrong_count = 0
        self._wrong_streak = 0
        self._recent_wrong_times: list[float] = []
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
    def current_surah_juz(self) -> list[int]:
        return list(self._surahs[self._current_surah_id].get("juz", []))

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
    def wrong_streak(self) -> int:
        return self._wrong_streak

    @property
    def stars_this_round(self) -> int:
        return self._stars_this_round

    def _surah_total_chunks(self, surah_id: str) -> int:
        return sum(len(a) for a in self._surahs[surah_id]["ayat"])

    def _ayah_for_chunk_index(self, surah_id: str, chunk_index: int) -> int:
        """Return the 1-based ayah number containing `chunk_index`."""
        ayat = self._surahs[surah_id]["ayat"]
        running = 0
        for ai, ayah in enumerate(ayat):
            running += len(ayah)
            if chunk_index < running:
                return ai + 1
        return len(ayat)

    def _pick_fallback_last_surah(self) -> str | None:
        progress = self._save.get("surah_progress", {})
        for sid in progress:
            if self.get_saved_progress(sid) > 0:
                return sid
        return None

    def get_saved_progress(self, surah_id: str) -> int:
        """Return valid saved chunk index (>0 and <total_chunks) for a surah, else 0."""
        key = str(surah_id)
        if key not in self._surahs:
            return 0
        raw = self._save.get("surah_progress", {}).get(key, 0)
        if isinstance(raw, bool) or not isinstance(raw, int):
            return 0
        total = self._surah_total_chunks(key)
        if 0 < raw < total:
            return raw
        return 0

    def get_resume_info(self) -> dict[str, Any] | None:
        """Return metadata for the most recent in-progress surah, or None."""
        sid = self._save.get("last_surah_id")
        if not sid or self.get_saved_progress(sid) <= 0:
            sid = self._pick_fallback_last_surah()
        if not sid:
            return None
        chunk_idx = self.get_saved_progress(sid)
        if chunk_idx <= 0:
            return None
        entry = self._surahs[sid]
        return {
            "surah_id": sid,
            "nama": str(entry["nama"]),
            "nama_arab": str(entry.get("nama_arab", "")),
            "chunk_index": chunk_idx,
            "total_chunks": self._surah_total_chunks(sid),
            "current_ayah": self._ayah_for_chunk_index(sid, chunk_idx),
            "total_ayat": len(entry["ayat"]),
        }

    def clear_surah_progress(self, surah_id: str) -> None:
        """Clear saved mid-surah progress for `surah_id` and persist."""
        key = str(surah_id)
        progress = self._save.setdefault("surah_progress", {})
        changed = False
        if key in progress:
            del progress[key]
            changed = True
        if self._save.get("last_surah_id") == key:
            self._save["last_surah_id"] = self._pick_fallback_last_surah()
            changed = True
        if changed:
            self._persist()

    def get_surah_list(self) -> list[dict[str, Any]]:
        done = set(self._save["completed_surahs"])
        result: list[dict[str, Any]] = []
        for sid in sorted(self._surahs, key=_surah_sort_key):
            prog_chunks = self.get_saved_progress(sid)
            result.append(
                {
                    "id": sid,
                    "nama": str(self._surahs[sid]["nama"]),
                    "nama_arab": str(self._surahs[sid].get("nama_arab", "")),
                    "juz": list(self._surahs[sid].get("juz", [])),
                    "ayat_count": len(self._surahs[sid]["ayat"]),
                    "chunk_count": self._surah_total_chunks(sid),
                    "completed": sid in done,
                    "progress_chunks": prog_chunks,
                    "progress_ayah": (
                        self._ayah_for_chunk_index(sid, prog_chunks) if prog_chunks > 0 else 0
                    ),
                }
            )
        return result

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
    def select_surah(self, surah_id: str, *, resume: bool = True) -> bool:
        """Select a surah; resumes from saved progress when `resume=True`.

        Returns True if resumed mid-surah (current_index > 0), False if starting fresh.
        """
        key = str(surah_id)
        if key not in self._surahs:
            raise ValueError(f"Unknown surah ID: {surah_id}")
        self._current_surah_id = key
        self._load_chunks()
        self.reset_current_surah()

        if not resume:
            self.clear_surah_progress(key)
            return False

        saved_idx = self.get_saved_progress(key)
        if saved_idx > 0:
            self._current_index = saved_idx
            if self._save.get("last_surah_id") != key:
                self._save["last_surah_id"] = key
                self._persist()
            return True
        return False

    def reset_current_surah(self) -> None:
        self._current_index = 0
        self._wrong_count = 0
        self._wrong_streak = 0
        self._recent_wrong_times.clear()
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
        """Evaluate an answer; +1 star if correct, rate-limited cooldown if wrong."""
        if self.is_completed:
            return {
                "correct": False,
                "stars": self.stars,
                "completed": True,
                "chunk": selected,
                "chunk_index": None,
                "ayah_completed": False,
                "wrong_streak": self._wrong_streak,
                "rate_limited": False,
                "cooldown_ms": 0,
            }

        target = self._chunks[self._current_index]
        if selected == target.text:
            self._save["stars"] = self.stars + 1
            self._stars_this_round += 1
            self._current_index += 1
            self._wrong_streak = 0
            progress = self._save.setdefault("surah_progress", {})
            if self.is_completed:
                if self._current_surah_id not in self._save["completed_surahs"]:
                    self._save["completed_surahs"].append(self._current_surah_id)
                progress.pop(self._current_surah_id, None)
                if self._save.get("last_surah_id") == self._current_surah_id:
                    self._save["last_surah_id"] = self._pick_fallback_last_surah()
            else:
                progress[self._current_surah_id] = self._current_index
                self._save["last_surah_id"] = self._current_surah_id
            self._persist()
            self._cached_choices = None
            return {
                "correct": True,
                "stars": self.stars,
                "completed": self.is_completed,
                "chunk": selected,
                "chunk_index": target.index,
                "ayah_completed": target.is_ayah_end,
                "wrong_streak": 0,
                "rate_limited": False,
                "cooldown_ms": 0,
            }

        self._wrong_count += 1
        self._wrong_streak += 1
        now = float(self._clock_ms())
        cutoff = now - RATE_LIMIT_WINDOW_MS
        self._recent_wrong_times = [t for t in self._recent_wrong_times if t >= cutoff]
        self._recent_wrong_times.append(now)

        rate_limited = (
            self._wrong_streak >= RATE_LIMIT_WRONG_THRESHOLD
            or len(self._recent_wrong_times) >= RATE_LIMIT_MAX_ATTEMPTS
        )
        if rate_limited:
            extra = max(
                0,
                self._wrong_streak - RATE_LIMIT_WRONG_THRESHOLD,
                len(self._recent_wrong_times) - RATE_LIMIT_MAX_ATTEMPTS,
            )
            cooldown_ms = min(
                RATE_LIMIT_MAX_COOLDOWN_MS,
                RATE_LIMIT_COOLDOWN_MS + extra * RATE_LIMIT_STEP_MS,
            )
        else:
            cooldown_ms = WRONG_DISABLE_MS

        return {
            "correct": False,
            "stars": self.stars,
            "completed": False,
            "chunk": selected,
            "chunk_index": target.index,
            "ayah_completed": False,
            "wrong_streak": self._wrong_streak,
            "rate_limited": rate_limited,
            "cooldown_ms": cooldown_ms,
        }
