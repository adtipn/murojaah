"""Automated unit and offscreen PyQt5 UI tests for Murojaah Ceria."""

from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_DIR = Path(__file__).resolve().parent.parent / "murojaah_app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from PyQt5.QtCore import QEventLoop, QObject, Qt, QTimer, pyqtSignal  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from core.audio_player import ChunkAudioPlayer  # noqa: E402
from core.constants import (  # noqa: E402
    AUDIO_OFF_LABEL,
    AUDIO_ON_LABEL,
    CHOICE_FONT_RATIO,
    CHOOSE_OTHER_SURAH_LABEL,
    COMPLETION_MESSAGE,
    FONT_SIZE_MUSHAF_DEFAULT,
    FONT_SIZE_STEP,
)
from core.game_engine import GameEngine  # noqa: E402
from data.file_manager import FileManager  # noqa: E402
from ui.custom_widgets import arabic_font_family, load_bundled_fonts  # noqa: E402
from ui.main_window import PAGE_DONE, PAGE_PICK, PAGE_PLAY, MainWindow  # noqa: E402


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    load_bundled_fonts()
    return app


def _wait_ms(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()


def _fm(tmp_path: Path) -> FileManager:
    return FileManager(surat_path=tmp_path / "data_surat.json", save_path=tmp_path / "save_data.json")


# --------------------------------------------------------------------------- data
def test_auto_recreates_missing_and_corrupt_json(tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    surat = fm.load_surat_data()
    save = fm.load_save_data()
    assert fm.surat_path.exists() and fm.save_path.exists()
    assert len(surat["surat"]["1"]["ayat"]) == 7
    assert save["stars"] == 0 and save["settings"]["font_size"] == FONT_SIZE_MUSHAF_DEFAULT

    fm.surat_path.write_text("{corrupt", encoding="utf-8")
    fm.save_path.write_text("not json", encoding="utf-8")
    assert len(fm.load_surat_data()["surat"]["112"]["ayat"]) == 4
    assert fm.load_save_data()["completed_surahs"] == []


def test_migrates_old_multi_profile_save(tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    fm.save_path.write_text(json.dumps({
        "players": {"Abang": {"stars": 5, "completed_surahs": ["1"]}},
        "last_active_player": "Abang",
    }), encoding="utf-8")
    save = fm.load_save_data()
    assert save["stars"] == 5 and save["completed_surahs"] == ["1"]
    assert "players" not in json.loads(fm.save_path.read_text(encoding="utf-8"))


def test_legacy_flat_chunks_still_load(tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    fm.surat_path.write_text(json.dumps(
        {"surat": {"1": {"nama": "X", "chunks": ["a", "b", "c", "d"]}}}), encoding="utf-8")
    engine = GameEngine(fm)
    assert engine.total_chunks == 4
    assert engine.shows_ayah_markers is False


# --------------------------------------------------------------------------- engine
def test_engine_ayah_tracking_scoring_and_settings(tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    engine = GameEngine(fm, rng=random.Random(42))
    engine.select_surah("1")
    assert engine.total_ayat == 7 and engine.total_chunks == 20

    for idx in range(engine.total_chunks):
        choices = engine.get_current_choices()
        expected = engine.current_chunks[idx]
        assert len(choices) == 3 and len(set(choices)) == 3 and expected in choices

        wrong = next(c for c in choices if c != expected)
        before = engine.stars
        assert engine.submit_answer(wrong)["correct"] is False
        assert engine.stars == before and engine.current_index == idx
        assert engine.submit_answer(expected)["correct"] is True
        assert engine.stars == before + 1

        if idx == 2:  # after بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ
            assert engine.revealed[-1].is_ayah_end and engine.revealed[-1].ayah == 1
            assert engine.current_ayah == 2

    assert engine.is_completed and engine.completed_surahs == ["1"]
    assert engine.wrong_count == 20 and engine.stars_this_round == 20

    assert engine.next_theme() == "langit"
    assert engine.set_font_size(999) == 44
    assert engine.audio_enabled is True
    assert engine.toggle_audio() is False
    saved = fm.load_save_data()
    assert saved["settings"] == {"theme": "langit", "font_size": 44, "audio_enabled": False}
    assert saved["stars"] == 20
    assert engine.toggle_audio() is True


# --------------------------------------------------------------------------- UI
def test_main_window_flow(qapp: QApplication, tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    fm.save_path.write_text(json.dumps({"stars": 5, "completed_surahs": ["1"]}), encoding="utf-8")
    engine = GameEngine(fm, rng=random.Random(7))
    window = MainWindow(engine)
    window.show()
    qapp.processEvents()

    assert arabic_font_family() == "Amiri"
    assert window.pages.currentIndex() == PAGE_PICK
    assert window.star_badge.text() == "⭐ 5"
    assert window.pick_grid.count() == 4

    # Theme toggle restyles and persists.
    window.theme_button.click()
    assert "Langit" in window.theme_button.text()
    assert fm.load_save_data()["settings"]["theme"] == "langit"

    window.start_surah("112")
    qapp.processEvents()
    assert window.pages.currentIndex() == PAGE_PLAY
    assert window.mushaf_display.layoutDirection() == Qt.RightToLeft
    assert window.mushaf_display.font().pixelSize() == FONT_SIZE_MUSHAF_DEFAULT
    choice_px = round(FONT_SIZE_MUSHAF_DEFAULT * CHOICE_FONT_RATIO)
    for btn in window.choice_buttons:
        assert btn.layoutDirection() == Qt.RightToLeft
        assert btn.font().pixelSize() == choice_px

    # Font size A+ persists and resizes.
    window.font_plus.click()
    assert window.mushaf_display.font().pixelSize() == FONT_SIZE_MUSHAF_DEFAULT + FONT_SIZE_STEP
    assert fm.load_save_data()["settings"]["font_size"] == FONT_SIZE_MUSHAF_DEFAULT + FONT_SIZE_STEP

    # Wrong answer: red, disabled 500ms, no star loss.
    first = engine.current_chunks[0]
    wrong_btn = next(b for b in window.choice_buttons if b.text() != first)
    wrong_btn.click()
    qapp.processEvents()
    assert wrong_btn.property("answerState") == "wrong" and not wrong_btn.isEnabled()
    assert window.star_badge.text() == "⭐ 5"
    _wait_ms(580)
    assert wrong_btn.isEnabled() and wrong_btn.property("answerState") == "default"

    # Play through Al-Ikhlas; check ayah markers appear.
    for idx, expected in enumerate(engine.current_chunks):
        btn = next(b for b in window.choice_buttons if b.text() == expected)
        btn.click()
        qapp.processEvents()
        assert btn.property("answerState") == "correct"
        assert window.star_badge.text() == f"⭐ {5 + idx + 1}"
        _wait_ms(450)
        if idx == 1:  # end of ayah 1 (قُلْ هُوَ اللَّهُ أَحَدٌ)
            assert "\uFD3F١\uFD3E" in window.mushaf_display.toPlainText()

    assert window.pages.currentIndex() == PAGE_DONE
    assert window.completion_title_label.text() == COMPLETION_MESSAGE
    assert window.choose_surah_button.text() == CHOOSE_OTHER_SURAH_LABEL
    assert window.stat_stars_label.text() == "+8 ⭐"
    assert window.stat_wrong_label.text() == "1"
    assert "112" in fm.load_save_data()["completed_surahs"]

    window.choose_surah_button.click()
    assert window.pages.currentIndex() == PAGE_PICK
    window.close()


def test_bundled_juz30_dataset_integrity(tmp_path: Path) -> None:
    bundled_surat = APP_DIR / "assets" / "data_surat.json"
    fm = FileManager(surat_path=bundled_surat, save_path=tmp_path / "save.json")
    engine = GameEngine(fm, rng=random.Random(123))

    surah_list = engine.get_surah_list()
    expected_ids = ["1"] + [str(n) for n in range(78, 115)]
    assert [s["id"] for s in surah_list] == expected_ids
    assert sum(s["ayat_count"] for s in surah_list) == 571

    for item in surah_list:
        sid = item["id"]
        engine.select_surah(sid)
        assert engine.shows_ayah_markers is True
        if sid != "1":
            assert not engine.current_chunks[0].startswith("بِسْمِ")
        for chunk in engine.current_chunks:
            assert 1 <= len(chunk.split()) <= 3
        choices = engine.get_current_choices()
        assert len(choices) == 3 and len(set(choices)) == 3


def test_surah_picker_compact_search_and_filter(qapp: QApplication, tmp_path: Path) -> None:
    bundled_surat = APP_DIR / "assets" / "data_surat.json"
    save_path = tmp_path / "save.json"
    save_path.write_text(json.dumps({"stars": 13, "completed_surahs": ["1", "112"]}), encoding="utf-8")
    engine = GameEngine(FileManager(surat_path=bundled_surat, save_path=save_path))
    window = MainWindow(engine)
    window.show()
    qapp.processEvents()

    assert window.pick_grid.count() == 38
    first_card = window.pick_grid.itemAt(0).widget()
    assert first_card is not None and first_card.height() <= 120
    assert "2 / 38" in window.pick_subtitle.text()

    # Filter pills
    window.filter_buttons["done"].click()
    assert window.pick_grid.count() == 2
    window.filter_buttons["todo"].click()
    assert window.pick_grid.count() == 36
    window.filter_buttons["all"].click()
    assert window.pick_grid.count() == 38

    # Live search by name and number
    window.search_input.setText("duha")
    assert window.pick_grid.count() == 1
    assert window.pick_grid.itemAt(0).widget().surah_id == "93"

    window.search_input.setText("108")
    assert window.pick_grid.count() == 1
    assert window.pick_grid.itemAt(0).widget().surah_id == "108"

    window.search_input.setText("xyznotfound")
    assert window.pick_grid.count() == 1  # empty-state label

    window.close()


# --------------------------------------------------------------------------- audio
class _FakeAudioPlayer(QObject):
    """Lightweight spy audio player for deterministic UI voice interaction tests."""

    playback_changed = pyqtSignal(bool, object)

    def __init__(self, enabled: bool = True) -> None:
        super().__init__()
        self.enabled = enabled
        self.is_playing = False
        self.loaded: list[str] = []
        self.calls: list[tuple[str, object]] = []

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        if not self.enabled:
            self.stop()

    def has_surah_audio(self, _surah_id: str) -> bool:
        return True

    def load_surah(self, surah_id: str) -> bool:
        self.loaded.append(str(surah_id))
        return True

    def play_chunk(self, surah_id: str, chunk_index: int) -> bool:
        if not self.enabled:
            return False
        self.calls.append(("chunk", (str(surah_id), chunk_index)))
        self.is_playing = True
        self.playback_changed.emit(True, (chunk_index, chunk_index))
        return True

    def play_chunk_range(self, surah_id: str, start_chunk: int, end_chunk: int) -> bool:
        if not self.enabled:
            return False
        self.calls.append(("range", (str(surah_id), start_chunk, end_chunk)))
        self.is_playing = True
        self.playback_changed.emit(True, (start_chunk, end_chunk))
        return True

    def play_surah(self, surah_id: str) -> bool:
        if not self.enabled:
            return False
        self.calls.append(("surah", str(surah_id)))
        self.is_playing = True
        self.playback_changed.emit(True, (0, 7))
        return True

    def stop(self) -> None:
        was = self.is_playing
        self.is_playing = False
        self.calls.append(("stop", None))
        if was:
            self.playback_changed.emit(False, None)

    def shutdown(self) -> None:
        self.stop()


def test_bundled_offline_audio_and_timings_integrity(qapp: QApplication, tmp_path: Path) -> None:
    bundled_surat = APP_DIR / "assets" / "data_surat.json"
    bundled_audio = APP_DIR / "assets" / "audio"
    engine = GameEngine(FileManager(surat_path=bundled_surat, save_path=tmp_path / "save.json"))
    player = ChunkAudioPlayer(audio_dir=bundled_audio, enabled=True)

    assert player.reciter_name != ""
    total_checked = 0
    for item in engine.get_surah_list():
        sid = item["id"]
        engine.select_surah(sid)
        assert player.has_surah_audio(sid), f"Missing offline MP3/timings for surah {sid}"
        mp3 = player.get_surah_file(sid)
        assert mp3 is not None and mp3.stat().st_size > 10_000

        prev_start = -1
        for ci in range(engine.total_chunks):
            timing = player.get_chunk_timing(sid, ci)
            assert timing is not None, f"Missing timing for surah {sid} chunk {ci}"
            st, en = timing
            assert 0 <= st < en, f"Invalid timing [{st}, {en}] for surah {sid} chunk {ci}"
            assert st >= prev_start, f"Non-monotonic start for surah {sid} chunk {ci}"
            prev_start = st
            total_checked += 1

    assert total_checked == 1298
    player.shutdown()


def test_chunk_audio_player_graceful_when_missing(qapp: QApplication, tmp_path: Path) -> None:
    player = ChunkAudioPlayer(audio_dir=tmp_path / "nonexistent_audio", enabled=True)
    assert player.has_surah_audio("1") is False
    assert player.get_chunk_timing("1", 0) is None
    assert player.play_chunk("1", 0) is False
    assert player.play_chunk_range("1", 0, 1) is False
    assert player.play_surah("1") is False
    player.shutdown()


def test_ui_voice_per_chunk_and_controls(qapp: QApplication, tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    engine = GameEngine(fm, rng=random.Random(11))
    spy = _FakeAudioPlayer(enabled=True)
    window = MainWindow(engine, audio_player=spy)
    window.show()
    qapp.processEvents()

    assert window.audio_toggle_button.text() == AUDIO_ON_LABEL
    window.start_surah("112")
    qapp.processEvents()
    assert "112" in spy.loaded
    assert window.listen_button.isEnabled()
    assert window.hint_audio_button.isEnabled()

    # Audio hint plays the current target chunk (index 0).
    window.hint_audio_button.click()
    assert ("chunk", ("112", 0)) in spy.calls

    # Answering chunk 0 correctly immediately plays chunk 0 voice.
    spy.calls.clear()
    first_chunk = engine.current_chunks[0]
    correct_btn = next(b for b in window.choice_buttons if b.text() == first_chunk)
    correct_btn.click()
    qapp.processEvents()
    assert ("chunk", ("112", 0)) in spy.calls
    _wait_ms(450)

    # Clicking "Dengar" replays the revealed span of the current ayah (0..0).
    spy.calls.clear()
    window.listen_button.click()
    assert ("range", ("112", 0, 0)) in spy.calls

    # Clicking a revealed chunk in MushafDisplay replays that chunk.
    spy.calls.clear()
    window.mushaf_display.chunk_clicked.emit(0)
    assert ("chunk", ("112", 0)) in spy.calls

    # Muting toggles label, persists setting, disables play buttons, and silences playback.
    window.audio_toggle_button.click()
    assert window.audio_toggle_button.text() == AUDIO_OFF_LABEL
    assert fm.load_save_data()["settings"]["audio_enabled"] is False
    assert not window.listen_button.isEnabled()
    assert not window.hint_audio_button.isEnabled()

    spy.calls.clear()
    second_chunk = engine.current_chunks[1]
    correct_btn2 = next(b for b in window.choice_buttons if b.text() == second_chunk)
    correct_btn2.click()
    qapp.processEvents()
    assert not any(kind == "chunk" for kind, _ in spy.calls)
    _wait_ms(450)

    # Unmuting re-enables audio controls.
    window.audio_toggle_button.click()
    assert window.audio_toggle_button.text() == AUDIO_ON_LABEL
    assert fm.load_save_data()["settings"]["audio_enabled"] is True
    assert window.listen_button.isEnabled()
    assert window.hint_audio_button.isEnabled()

    window.close()
