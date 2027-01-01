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


def test_bundled_full_quran_dataset_integrity(tmp_path: Path) -> None:
    bundled_surat = APP_DIR / "assets" / "data_surat.json"
    fm = FileManager(surat_path=bundled_surat, save_path=tmp_path / "save.json")
    engine = GameEngine(fm, rng=random.Random(123))

    surah_list = engine.get_surah_list()
    expected_ids = [str(n) for n in range(1, 115)]
    assert [s["id"] for s in surah_list] == expected_ids
    assert sum(s["ayat_count"] for s in surah_list) == 6236

    covered_juz: set[int] = set()
    for item in surah_list:
        sid = item["id"]
        assert item["juz"], f"Missing Juz metadata for surah {sid}"
        covered_juz.update(item["juz"])
        engine.select_surah(sid)
        assert engine.shows_ayah_markers is True
        if sid != "1":
            assert not engine.current_chunks[0].startswith("بِسْمِ")
        for chunk in engine.current_chunks:
            # Exclude standalone waqf/rub-el-hizb marks (e.g. ۛ, ۖ, ۞, ۩) when counting words;
            # Imlaei tokens like "يَا قَوْمِ" count as 1 Quranic word in Uthmani/timings.
            words = [w for w in chunk.split() if any("\u0621" <= ch <= "\u064a" for ch in w)]
            assert 1 <= len(words) <= 5
        choices = engine.get_current_choices()
        assert len(choices) == 3 and len(set(choices)) == 3

    assert covered_juz == set(range(1, 31))
    baqarah = next(s for s in surah_list if s["id"] == "2")
    assert baqarah["juz"] == [1, 2, 3]


def test_surah_picker_compact_search_and_filter(qapp: QApplication, tmp_path: Path) -> None:
    bundled_surat = APP_DIR / "assets" / "data_surat.json"
    save_path = tmp_path / "save.json"
    save_path.write_text(json.dumps({"stars": 13, "completed_surahs": ["1", "112"]}), encoding="utf-8")
    engine = GameEngine(FileManager(surat_path=bundled_surat, save_path=save_path))
    window = MainWindow(engine)
    window.show()
    qapp.processEvents()

    assert window.pick_grid.count() == 114
    first_card = window.pick_grid.itemAt(0).widget()
    assert first_card is not None and first_card.height() <= 120
    assert "2 / 114" in window.pick_subtitle.text()

    # Filter pills
    window.filter_buttons["done"].click()
    assert window.pick_grid.count() == 2
    window.filter_buttons["todo"].click()
    assert window.pick_grid.count() == 112
    window.filter_buttons["all"].click()
    assert window.pick_grid.count() == 114

    # Juz filter dropdown (1..30)
    assert window.juz_filter.count() == 31  # Semua Juz + Juz 1..30
    window.juz_filter.setCurrentIndex(1)  # Juz 1: Al-Fatihah + Al-Baqarah
    assert window.pick_grid.count() == 2
    assert window.pick_grid.itemAt(0).widget().surah_id == "1"
    assert window.pick_grid.itemAt(1).widget().surah_id == "2"

    window.juz_filter.setCurrentIndex(30)  # Juz 30: 37 surahs (78..114)
    assert window.pick_grid.count() == 37
    window.juz_filter.setCurrentIndex(0)  # Semua Juz
    assert window.pick_grid.count() == 114

    # Live search by name and number
    window.search_input.setText("duha")
    assert window.pick_grid.count() == 1
    assert window.pick_grid.itemAt(0).widget().surah_id == "93"

    window.search_input.setText("baqarah")
    assert window.pick_grid.count() == 1
    assert window.pick_grid.itemAt(0).widget().surah_id == "2"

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

    def play_wrong_sound(self) -> bool:
        if not self.enabled:
            return False
        self.calls.append(("wrong_sfx", None))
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
    bundled_ids = {"1"} | {str(n) for n in range(78, 115)}
    engine = GameEngine(FileManager(surat_path=bundled_surat, save_path=tmp_path / "save.json"))
    player = ChunkAudioPlayer(
        audio_dir=bundled_audio, cache_dir=tmp_path / "audio_cache", enabled=True
    )

    assert player.reciter_name != ""
    total_checked = 0
    for item in engine.get_surah_list():
        sid = item["id"]
        engine.select_surah(sid)
        assert player.has_surah_audio(sid), f"Missing audio metadata/timings for surah {sid}"
        if sid in bundled_ids:
            mp3 = player.get_surah_file(sid)
            assert mp3 is not None and mp3.stat().st_size > 10_000
        else:
            url = player.get_surah_audio_url(sid)
            assert url is not None and url.startswith("https://")

        prev_start = -1
        for ci in range(engine.total_chunks):
            timing = player.get_chunk_timing(sid, ci)
            assert timing is not None, f"Missing timing for surah {sid} chunk {ci}"
            st, en = timing
            assert 0 <= st < en, f"Invalid timing [{st}, {en}] for surah {sid} chunk {ci}"
            assert st >= prev_start, f"Non-monotonic start for surah {sid} chunk {ci}"
            prev_start = st
            total_checked += 1

    assert total_checked == 33772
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


# --------------------------------------------------------------------------- resume murojaah
def test_engine_resume_murojaah_persistence_and_repair(tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    engine = GameEngine(fm, rng=random.Random(11))
    assert engine.get_resume_info() is None

    # Play first 3 chunks of Al-Fatihah (completes ayah 1, stops at ayah 2 chunk 0).
    assert engine.select_surah("1") is False
    for idx in range(3):
        res = engine.submit_answer(engine.current_chunks[idx])
        assert res["correct"] is True

    assert engine.current_index == 3 and engine.current_ayah == 2

    # Simulate closing and reopening the app with a fresh GameEngine instance.
    reopened = GameEngine(fm, rng=random.Random(11))
    info = reopened.get_resume_info()
    assert info is not None
    assert info["surah_id"] == "1"
    assert info["chunk_index"] == 3
    assert info["current_ayah"] == 2
    assert info["total_ayat"] == 7

    surah_item = next(s for s in reopened.get_surah_list() if s["id"] == "1")
    assert surah_item["progress_chunks"] == 3
    assert surah_item["progress_ayah"] == 2

    # Selecting the surah resumes from chunk 3 (ayah 2) with ayah 1 already revealed.
    assert reopened.select_surah("1") is True
    assert reopened.current_index == 3
    assert reopened.current_ayah == 2
    assert len(reopened.revealed) == 3

    # Completing the rest of the surah clears its saved progress.
    for idx in range(3, reopened.total_chunks):
        assert reopened.submit_answer(reopened.current_chunks[idx])["correct"] is True
    assert reopened.is_completed is True
    assert reopened.get_resume_info() is None
    assert reopened.get_saved_progress("1") == 0
    saved = fm.load_save_data()
    assert saved["surah_progress"] == {}
    assert saved["last_surah_id"] is None

    # Repair drops invalid progress entries and dangling last_surah_id.
    fm.save_path.write_text(
        json.dumps({
            "stars": 3,
            "completed_surahs": [],
            "surah_progress": {"1": -2, "112": 2, "bad": "oops", "bool": True},
            "last_surah_id": "999",
        }),
        encoding="utf-8",
    )
    repaired = fm.load_save_data()
    assert repaired["surah_progress"] == {"112": 2}
    assert repaired["last_surah_id"] is None
    fallback_engine = GameEngine(fm)
    fallback_info = fallback_engine.get_resume_info()
    assert fallback_info is not None and fallback_info["surah_id"] == "112"


def test_main_window_resume_banner_and_restart(qapp: QApplication, tmp_path: Path) -> None:
    fm = _fm(tmp_path)
    engine1 = GameEngine(fm, rng=random.Random(5))
    win1 = MainWindow(engine1)
    win1.show()
    qapp.processEvents()
    assert not win1.resume_banner.isVisible()

    # Play 2 chunks of Al-Ikhlas (completes ayah 1, stops at ayah 2), then close window.
    win1.start_surah("112")
    for idx in range(2):
        expected = engine1.current_chunks[idx]
        btn = next(b for b in win1.choice_buttons if b.text() == expected)
        btn.click()
        qapp.processEvents()
        _wait_ms(450)
    win1.close()

    # Reopen window with fresh engine: resume banner should be visible for Al-Ikhlas Ayat 2.
    engine2 = GameEngine(fm, rng=random.Random(5))
    win2 = MainWindow(engine2)
    win2.show()
    qapp.processEvents()
    assert win2.resume_banner.isVisible()
    assert "Al-Ikhlas" in win2.resume_surah_label.text()
    assert "Ayat 2 / 4" in win2.resume_meta_label.text()

    # Clicking "Lanjutkan" resumes directly at Ayat 2 with Ayat 1 already displayed.
    win2.resume_continue_button.click()
    qapp.processEvents()
    assert win2.pages.currentIndex() == PAGE_PLAY
    assert engine2.current_surah_id == "112"
    assert engine2.current_index == 2
    assert engine2.current_ayah == 2
    assert "\uFD3F١\uFD3E" in win2.mushaf_display.toPlainText()
    assert "Melanjutkan dari Ayat 2" in win2.hint_label.text()

    # Go back to picker and click "Mulai Ulang" -> restarts from chunk 0 (Ayat 1).
    win2._go_to_picker()
    qapp.processEvents()
    assert win2.resume_banner.isVisible()
    win2.resume_restart_button.click()
    qapp.processEvents()
    assert win2.pages.currentIndex() == PAGE_PLAY
    assert engine2.current_index == 0
    assert engine2.current_ayah == 1
    assert engine2.get_resume_info() is None
    win2.close()


# --------------------------------------------------------------------------- rate limiter & buzzer
def test_engine_rate_limiter_escalates_and_resets(tmp_path: Path) -> None:
    from core.constants import (
        RATE_LIMIT_COOLDOWN_MS,
        RATE_LIMIT_MAX_COOLDOWN_MS,
        RATE_LIMIT_STEP_MS,
        WRONG_DISABLE_MS,
    )

    now = [1000.0]
    fm = _fm(tmp_path)
    engine = GameEngine(fm, rng=random.Random(9), clock_ms=lambda: now[0])
    engine.select_surah("112")

    choices = engine.get_current_choices()
    expected = engine.current_chunks[0]
    wrongs = [c for c in choices if c != expected]

    # 1st wrong tap: brief anti-mash cooldown, not yet escalated
    r1 = engine.submit_answer(wrongs[0])
    assert r1["correct"] is False
    assert r1["wrong_streak"] == 1
    assert r1["rate_limited"] is False
    assert r1["cooldown_ms"] == WRONG_DISABLE_MS

    # 2nd consecutive wrong tap on same chunk: triggers rate limiter
    now[0] += 600.0
    r2 = engine.submit_answer(wrongs[1])
    assert r2["correct"] is False
    assert r2["wrong_streak"] == 2
    assert r2["rate_limited"] is True
    assert r2["cooldown_ms"] == RATE_LIMIT_COOLDOWN_MS

    # 3rd consecutive wrong tap: escalates cooldown
    now[0] += 600.0
    r3 = engine.submit_answer(wrongs[0])
    assert r3["rate_limited"] is True
    assert r3["cooldown_ms"] == min(
        RATE_LIMIT_MAX_COOLDOWN_MS, RATE_LIMIT_COOLDOWN_MS + RATE_LIMIT_STEP_MS
    )

    # Correct answer resets wrong_streak
    rc = engine.submit_answer(expected)
    assert rc["correct"] is True
    assert rc["wrong_streak"] == 0
    assert rc["rate_limited"] is False
    assert engine.wrong_streak == 0

    # After window expires, a single wrong tap on the next chunk is not rate-limited
    now[0] += 10_000.0
    next_choices = engine.get_current_choices()
    next_expected = engine.current_chunks[1]
    next_wrong = next(c for c in next_choices if c != next_expected)
    r4 = engine.submit_answer(next_wrong)
    assert r4["rate_limited"] is False
    assert r4["cooldown_ms"] == WRONG_DISABLE_MS


def test_ui_rate_limiter_locks_all_buttons_and_plays_wrong_sound(
    qapp: QApplication, tmp_path: Path
) -> None:
    fm = _fm(tmp_path)
    engine = GameEngine(fm, rng=random.Random(19))
    spy = _FakeAudioPlayer(enabled=True)
    window = MainWindow(engine, audio_player=spy)
    window.show()
    qapp.processEvents()

    window.start_surah("112")
    qapp.processEvents()

    expected = engine.current_chunks[0]
    wrong_btns = [b for b in window.choice_buttons if b.text() != expected]
    correct_btn = next(b for b in window.choice_buttons if b.text() == expected)

    # 1st wrong click: plays wrong SFX and locks ALL choice buttons to prevent mashing
    spy.calls.clear()
    wrong_btns[0].click()
    qapp.processEvents()
    assert ("wrong_sfx", None) in spy.calls
    assert wrong_btns[0].property("answerState") == "wrong"
    assert not wrong_btns[0].isEnabled()
    assert not wrong_btns[1].isEnabled()
    assert wrong_btns[1].property("answerState") == "cooldown"
    assert not correct_btn.isEnabled()

    # After 500ms anti-mash lock expires, buttons re-enable
    _wait_ms(580)
    assert all(b.isEnabled() for b in window.choice_buttons)

    # 2nd consecutive wrong click triggers rate-limit cooldown + countdown hint + wrong SFX
    spy.calls.clear()
    wrong_btns[1].click()
    qapp.processEvents()
    assert ("wrong_sfx", None) in spy.calls
    assert all(not b.isEnabled() for b in window.choice_buttons)
    assert window.hint_label.property("hintState") == "rateLimited"
    assert "Tunggu" in window.hint_label.text()

    # Muting silences wrong SFX
    window.audio_toggle_button.click()
    window._cancel_pending_transitions()
    spy.calls.clear()
    wrong_btns[0].click()
    qapp.processEvents()
    assert not any(kind == "wrong_sfx" for kind, _ in spy.calls)
    window.close()


def test_chunk_audio_player_wrong_sound_synthesis(qapp: QApplication, tmp_path: Path) -> None:
    from core.audio_player import _synthesize_wrong_wav_bytes

    wav_bytes = _synthesize_wrong_wav_bytes()
    assert wav_bytes[:4] == b"RIFF" and b"WAVE" in wav_bytes[:16]
    assert len(wav_bytes) > 10_000

    player = ChunkAudioPlayer(audio_dir=tmp_path / "no_audio", enabled=False)
    assert player.play_wrong_sound() is False
    player.set_enabled(True)
    # Must not crash in offscreen mode
    player.play_wrong_sound()
    player.shutdown()
