"""Offline per-chunk and per-ayah Quran audio playback via PyQt5 QtMultimedia."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from PyQt5.QtCore import QObject, QTimer, QUrl, pyqtSignal

from core.constants import AUDIO_POLL_INTERVAL_MS, DEFAULT_AUDIO_ENABLED
from data.file_manager import resource_path

try:
    from PyQt5.QtMultimedia import QMediaContent, QMediaPlayer
except Exception:  # pragma: no cover - defensive fallback if QtMultimedia missing
    QMediaContent = None  # type: ignore[assignment]
    QMediaPlayer = None  # type: ignore[assignment]


class ChunkAudioPlayer(QObject):
    """Plays exact [start_ms, end_ms] slices from bundled offline surah MP3s.

    Gracefully degrades to a no-op when audio files or QtMultimedia are absent.
    """

    # Emits (is_playing, chunk_range) where chunk_range is (start_idx, end_idx) or None.
    playback_changed = pyqtSignal(bool, object)

    def __init__(
        self,
        audio_dir: Path | str | None = None,
        enabled: bool = DEFAULT_AUDIO_ENABLED,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.audio_dir = (
            Path(audio_dir) if audio_dir is not None else resource_path("assets", "audio")
        )
        self._enabled = bool(enabled)
        self._reciter_name = ""
        self._surahs: dict[str, dict[str, Any]] = {}
        self._load_timings()

        self._loaded_surah_id: str | None = None
        self._media_ready = False
        self._is_playing = False
        self._active_range: tuple[int, int] | None = None
        self._active_start_ms = 0
        self._active_end_ms: int | None = None
        self._seek_settled = False
        self._play_started_at = 0.0
        self._pending_play: tuple[int, int | None, tuple[int, int] | None] | None = None
        self._play_generation = 0

        self._safety_timer = QTimer(self)
        self._safety_timer.setSingleShot(True)
        self._safety_timer.timeout.connect(self._on_safety_timeout)

        self._player: Any = None
        if QMediaPlayer is not None:
            try:
                player = QMediaPlayer(self)
                player.setNotifyInterval(AUDIO_POLL_INTERVAL_MS)
                volume = 0 if os.environ.get("QT_QPA_PLATFORM") == "offscreen" else 100
                player.setVolume(volume)
                player.positionChanged.connect(self._on_position_changed)
                player.mediaStatusChanged.connect(self._on_media_status_changed)
                player.error.connect(self._on_media_error)
                self._player = player
            except Exception:
                self._player = None

    # ------------------------------------------------------------------ metadata
    def _load_timings(self) -> None:
        timings_path = self.audio_dir / "timings.json"
        if not timings_path.exists():
            return
        try:
            raw = json.loads(timings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError):
            return
        if not isinstance(raw, dict):
            return
        self._reciter_name = str(raw.get("reciter_name", ""))
        surahs = raw.get("surahs")
        if isinstance(surahs, dict):
            self._surahs = {str(k): v for k, v in surahs.items() if isinstance(v, dict)}

    @property
    def reciter_name(self) -> str:
        return self._reciter_name

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    @property
    def active_range(self) -> tuple[int, int] | None:
        return self._active_range

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self.stop()

    def get_surah_file(self, surah_id: str) -> Path | None:
        entry = self._surahs.get(str(surah_id))
        if not entry:
            return None
        rel = entry.get("file")
        if not isinstance(rel, str) or not rel:
            return None
        path = self.audio_dir / rel
        return path if path.exists() else None

    def has_surah_audio(self, surah_id: str) -> bool:
        entry = self._surahs.get(str(surah_id))
        if not entry or not entry.get("chunks"):
            return False
        return self.get_surah_file(surah_id) is not None

    def get_chunk_timing(self, surah_id: str, chunk_index: int) -> tuple[int, int] | None:
        entry = self._surahs.get(str(surah_id))
        if not entry:
            return None
        chunks = entry.get("chunks")
        if not isinstance(chunks, list) or not (0 <= chunk_index < len(chunks)):
            return None
        pair = chunks[chunk_index]
        if not isinstance(pair, list) or len(pair) < 2:
            return None
        st, en = int(pair[0]), int(pair[1])
        return (st, en) if en > st >= 0 else None

    def get_range_timing(
        self, surah_id: str, start_chunk: int, end_chunk: int
    ) -> tuple[int, int] | None:
        if start_chunk > end_chunk:
            return None
        first = self.get_chunk_timing(surah_id, start_chunk)
        last = self.get_chunk_timing(surah_id, end_chunk)
        if first is None or last is None:
            return None
        st, en = first[0], last[1]
        return (st, en) if en > st >= 0 else None

    # ------------------------------------------------------------------ playback
    def load_surah(self, surah_id: str) -> bool:
        """Preload a surah's local MP3 so chunk playback starts with minimal latency."""
        sid = str(surah_id)
        if not self.has_surah_audio(sid):
            return False
        if self._player is None or QMediaContent is None:
            return False
        if self._loaded_surah_id == sid:
            return True

        self.stop()
        mp3_path = self.get_surah_file(sid)
        if mp3_path is None:
            return False

        self._loaded_surah_id = sid
        self._media_ready = False
        self._player.setMedia(QMediaContent(QUrl.fromLocalFile(str(mp3_path.resolve()))))
        if QMediaPlayer is not None and self._player.mediaStatus() in (
            QMediaPlayer.LoadedMedia,
            QMediaPlayer.BufferedMedia,
        ):
            self._media_ready = True
        return True

    def play_chunk(self, surah_id: str, chunk_index: int) -> bool:
        """Play the audio slice for a single chunk."""
        timing = self.get_chunk_timing(surah_id, chunk_index)
        if timing is None:
            return False
        return self._start_segment(surah_id, timing[0], timing[1], (chunk_index, chunk_index))

    def play_chunk_range(self, surah_id: str, start_chunk: int, end_chunk: int) -> bool:
        """Play a contiguous range of chunks (e.g., an entire ayah)."""
        timing = self.get_range_timing(surah_id, start_chunk, end_chunk)
        if timing is None:
            return False
        return self._start_segment(surah_id, timing[0], timing[1], (start_chunk, end_chunk))

    def play_surah(self, surah_id: str) -> bool:
        """Play the full surah from start to end."""
        entry = self._surahs.get(str(surah_id))
        if not entry or not entry.get("chunks"):
            return False
        chunks = entry["chunks"]
        duration_ms = int(entry.get("duration_ms") or chunks[-1][1])
        return self._start_segment(surah_id, 0, duration_ms, (0, len(chunks) - 1))

    def _start_segment(
        self,
        surah_id: str,
        start_ms: int,
        end_ms: int | None,
        chunk_range: tuple[int, int] | None,
    ) -> bool:
        if not self._enabled or self._player is None or QMediaPlayer is None:
            return False
        if not self.has_surah_audio(surah_id):
            return False

        sid = str(surah_id)
        if self._loaded_surah_id != sid:
            if not self.load_surah(sid):
                return False

        self._play_generation += 1
        gen = self._play_generation
        self._safety_timer.stop()

        ready_statuses = (
            QMediaPlayer.LoadedMedia,
            QMediaPlayer.BufferedMedia,
            QMediaPlayer.EndOfMedia,
        )
        if self._media_ready or self._player.mediaStatus() in ready_statuses:
            self._media_ready = True
            self._execute_play(start_ms, end_ms, chunk_range, gen)
        else:
            self._pending_play = (start_ms, end_ms, chunk_range)
            self._is_playing = True
            self._active_range = chunk_range
            self.playback_changed.emit(True, chunk_range)
            self._safety_timer.start(2500)
        return True

    def _execute_play(
        self,
        start_ms: int,
        end_ms: int | None,
        chunk_range: tuple[int, int] | None,
        gen: int,
    ) -> None:
        if gen != self._play_generation or self._player is None:
            return
        self._pending_play = None
        self._active_start_ms = max(0, int(start_ms))
        self._active_end_ms = int(end_ms) if end_ms is not None else None
        self._active_range = chunk_range
        self._seek_settled = False
        self._play_started_at = time.perf_counter()
        self._is_playing = True
        self.playback_changed.emit(True, chunk_range)

        self._player.setPosition(self._active_start_ms)
        self._player.play()

        if self._active_end_ms is not None:
            span = max(250, self._active_end_ms - self._active_start_ms)
            self._safety_timer.start(span + 2500)
        else:
            self._safety_timer.stop()

    def stop(self) -> None:
        """Pause active playback immediately (keeps pipeline warm for next chunk)."""
        self._play_generation += 1
        self._safety_timer.stop()
        self._pending_play = None
        self._active_end_ms = None
        self._seek_settled = False
        was_playing = self._is_playing
        self._is_playing = False
        self._active_range = None
        if self._player is not None:
            try:
                self._player.pause()
            except Exception:
                pass
        if was_playing:
            self.playback_changed.emit(False, None)

    def shutdown(self) -> None:
        """Release audio resources when the window closes."""
        self.stop()
        if self._player is not None:
            try:
                self._player.stop()
            except Exception:
                pass

    # ------------------------------------------------------------------ slots
    def _finish_playback(self, gen: int) -> None:
        if gen != self._play_generation:
            return
        self._safety_timer.stop()
        self._pending_play = None
        self._active_end_ms = None
        self._seek_settled = False
        was_playing = self._is_playing
        self._is_playing = False
        self._active_range = None
        if self._player is not None:
            try:
                self._player.pause()
            except Exception:
                pass
        if was_playing:
            self.playback_changed.emit(False, None)

    def _on_safety_timeout(self) -> None:
        self._finish_playback(self._play_generation)

    def _on_position_changed(self, pos: int) -> None:
        if not self._is_playing or self._active_end_ms is None:
            return
        st = self._active_start_ms
        en = self._active_end_ms
        if not self._seek_settled:
            # Ignore stale pre-seek positions (e.g., jumping backward from 5400ms to 0ms).
            if max(0, st - 180) <= pos < en:
                self._seek_settled = True
                return
            elapsed_ms = (time.perf_counter() - self._play_started_at) * 1000.0
            if pos >= en and pos <= en + 450 and elapsed_ms >= max(120.0, (en - st) * 0.55):
                self._seek_settled = True
            else:
                return
        if pos >= en:
            self._finish_playback(self._play_generation)

    def _on_media_status_changed(self, status: int) -> None:
        if QMediaPlayer is None:
            return
        if status in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia):
            self._media_ready = True
            if self._pending_play is not None:
                st, en, cr = self._pending_play
                self._execute_play(st, en, cr, self._play_generation)
        elif status in (QMediaPlayer.EndOfMedia, QMediaPlayer.InvalidMedia):
            if self._is_playing:
                self._finish_playback(self._play_generation)

    def _on_media_error(self, _error: int) -> None:
        if self._is_playing:
            self._finish_playback(self._play_generation)
