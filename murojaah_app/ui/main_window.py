"""Main PyQt5 window: header, surah picker, play board, and completion screen."""

from __future__ import annotations

import math
import time

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.audio_player import ChunkAudioPlayer
from core.constants import (
    APP_SUBTITLE,
    APP_TITLE,
    AUDIO_OFF_LABEL,
    AUDIO_ON_LABEL,
    CHOICE_FONT_RATIO,
    CHOICES_COUNT,
    CHOOSE_OTHER_SURAH_LABEL,
    COMPLETION_MESSAGE,
    CORRECT_PAUSE_MS,
    FONT_SIZE_MUSHAF_MAX,
    FONT_SIZE_MUSHAF_MIN,
    FONT_SIZE_STEP,
    HINT_AUDIO_LABEL,
    LISTEN_AYAH_LABEL,
    LISTEN_SURAH_LABEL,
    REPEAT_LABEL,
    RESTART_SURAH_LABEL,
    RESUME_LABEL,
    STOP_AUDIO_LABEL,
    THEMES,
    WINDOW_DEFAULT_HEIGHT,
    WINDOW_DEFAULT_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
    WRONG_DISABLE_MS,
)
from core.game_engine import GameEngine, format_juz_label
from ui.custom_widgets import (
    AnimatedChoiceButton,
    MushafDisplay,
    StarBadge,
    SurahCard,
    load_bundled_fonts,
    resolve_arabic_font,
)
from ui.styles import build_stylesheet, get_theme

PAGE_PICK, PAGE_PLAY, PAGE_DONE = 0, 1, 2
HINT_DEFAULT = "Pilih lanjutan ayat yang benar 👇"
HINT_CORRECT = "MasyaAllah, benar! ✨"
HINT_WRONG = "Coba lagi ya, kamu pasti bisa! 💪"
HINT_RATE_LIMITED = "Pelan-pelan ya, baca dulu 📖 Tunggu {seconds} detik..."
HINT_AUDIO_PLAYING = "Dengarkan baik-baik lalu pilih tulisannya 🎧"


class MainWindow(QMainWindow):
    """Primary desktop window coordinating all pages."""

    def __init__(
        self,
        engine: GameEngine,
        audio_player: ChunkAudioPlayer | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        load_bundled_fonts()
        self.engine = engine
        self.audio_player = (
            audio_player
            if audio_player is not None
            else ChunkAudioPlayer(enabled=engine.audio_enabled, parent=self)
        )
        self.audio_player.set_enabled(engine.audio_enabled)
        self.audio_player.playback_changed.connect(self._on_playback_changed)

        self._is_transitioning = False
        self._pick_filter = "all"
        self._pick_juz: int | None = None
        self._pick_columns = 5
        self._resume_surah_id: str | None = None
        self._playing_chunk_range: tuple[int, int] | None = None
        self._is_playing_full_surah = False

        self._next_turn_timer = QTimer(self)
        self._next_turn_timer.setSingleShot(True)
        self._next_turn_timer.timeout.connect(self._finish_correct_transition)

        self._hint_timer = QTimer(self)
        self._hint_timer.setSingleShot(True)
        self._hint_timer.timeout.connect(self._reset_hint_label)

        self._cooldown_deadline = 0.0
        self._cooldown_timer = QTimer(self)
        self._cooldown_timer.setInterval(200)
        self._cooldown_timer.timeout.connect(self._on_cooldown_tick)

        self.setWindowTitle(APP_TITLE)
        self.resize(WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT)
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)

        self._build_ui()
        self._apply_theme()
        self._apply_font_size()
        self._sync_audio_controls()
        self._rebuild_surah_grid()
        self.pages.setCurrentIndex(PAGE_PICK)

    # ================================================================= build
    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("CentralWidget")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        self.pages = QStackedWidget(central)
        self.pages.addWidget(self._build_pick_page())
        self.pages.addWidget(self._build_play_page())
        self.pages.addWidget(self._build_done_page())
        root.addWidget(self.pages, stretch=1)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("HeaderBar")
        lay = QHBoxLayout(header)
        lay.setContentsMargins(22, 12, 22, 12)
        lay.setSpacing(12)

        logo = QLabel("📖")
        logo.setObjectName("LogoBadge")
        logo.setFixedSize(44, 44)
        logo.setAlignment(Qt.AlignCenter)
        lay.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(APP_TITLE)
        title.setObjectName("AppTitle")
        subtitle = QLabel(APP_SUBTITLE)
        subtitle.setObjectName("AppSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        lay.addLayout(titles)
        lay.addStretch(1)

        self.audio_toggle_button = QPushButton()
        self.audio_toggle_button.setObjectName("AudioToggleButton")
        self.audio_toggle_button.setCursor(Qt.PointingHandCursor)
        self.audio_toggle_button.setToolTip("Aktifkan / matikan suara bacaan")
        self.audio_toggle_button.clicked.connect(self._on_audio_toggle_clicked)
        lay.addWidget(self.audio_toggle_button)

        self.theme_button = QPushButton()
        self.theme_button.setObjectName("ThemeButton")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.setToolTip("Ganti tema warna")
        self.theme_button.clicked.connect(self._on_theme_clicked)
        lay.addWidget(self.theme_button)

        self.star_badge = StarBadge(self.engine.stars)
        lay.addWidget(self.star_badge)
        return header

    def _build_pick_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("Page")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Mau murojaah surat apa hari ini?")
        title.setObjectName("PageTitle")
        self.pick_subtitle = QLabel()
        self.pick_subtitle.setObjectName("PageSubtitle")
        titles.addWidget(title)
        titles.addWidget(self.pick_subtitle)
        top.addLayout(titles)
        top.addStretch(1)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("🔍 Cari surat atau nomor...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self._rebuild_surah_grid)
        top.addWidget(self.search_input, alignment=Qt.AlignVCenter)

        self.juz_filter = QComboBox()
        self.juz_filter.setObjectName("JuzFilter")
        self.juz_filter.setCursor(Qt.PointingHandCursor)
        self.juz_filter.setToolTip("Saring surat berdasarkan Juz 1–30")
        self.juz_filter.addItem("Semua Juz", None)
        for juz_num in range(1, 31):
            self.juz_filter.addItem(f"Juz {juz_num}", juz_num)
        self.juz_filter.currentIndexChanged.connect(self._on_juz_filter_changed)
        top.addWidget(self.juz_filter, alignment=Qt.AlignVCenter)

        self._filter_group = QButtonGroup(self)
        self._filter_group.setExclusive(True)
        self.filter_buttons: dict[str, QPushButton] = {}
        for key, label in (("all", "Semua"), ("todo", "Belum"), ("done", "Selesai")):
            btn = QPushButton(label)
            btn.setObjectName("FilterPill")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            if key == "all":
                btn.setChecked(True)
            btn.clicked.connect(lambda _c=False, k=key: self._set_pick_filter(k))
            self._filter_group.addButton(btn)
            self.filter_buttons[key] = btn
            top.addWidget(btn, alignment=Qt.AlignVCenter)
        lay.addLayout(top)

        # --- Resume banner (shown only when a surah is in progress)
        self.resume_banner = QFrame()
        self.resume_banner.setObjectName("ResumeBanner")
        rb_lay = QHBoxLayout(self.resume_banner)
        rb_lay.setContentsMargins(16, 12, 16, 12)
        rb_lay.setSpacing(12)

        rb_info = QVBoxLayout()
        rb_info.setSpacing(2)
        rb_kicker = QLabel("📖 Lanjutkan Murojaah")
        rb_kicker.setObjectName("ResumeKicker")
        self.resume_surah_label = QLabel()
        self.resume_surah_label.setObjectName("ResumeSurahTitle")
        self.resume_meta_label = QLabel()
        self.resume_meta_label.setObjectName("ResumeMeta")
        rb_info.addWidget(rb_kicker)
        rb_info.addWidget(self.resume_surah_label)
        rb_info.addWidget(self.resume_meta_label)
        rb_lay.addLayout(rb_info, stretch=1)

        self.resume_restart_button = QPushButton(RESTART_SURAH_LABEL)
        self.resume_restart_button.setObjectName("SecondaryButton")
        self.resume_restart_button.setCursor(Qt.PointingHandCursor)
        self.resume_restart_button.setToolTip("Mulai ulang surat ini dari ayat 1")
        self.resume_restart_button.clicked.connect(self._on_resume_restart_clicked)
        rb_lay.addWidget(self.resume_restart_button, alignment=Qt.AlignVCenter)

        self.resume_continue_button = QPushButton(RESUME_LABEL)
        self.resume_continue_button.setObjectName("PrimaryButton")
        self.resume_continue_button.setCursor(Qt.PointingHandCursor)
        self.resume_continue_button.setToolTip("Lanjutkan murojaah dari ayat terakhir")
        self.resume_continue_button.clicked.connect(self._on_resume_continue_clicked)
        rb_lay.addWidget(self.resume_continue_button, alignment=Qt.AlignVCenter)

        self.resume_banner.setVisible(False)
        lay.addWidget(self.resume_banner)

        self.pick_scroll = QScrollArea()
        self.pick_scroll.setWidgetResizable(True)
        self.pick_scroll.setFrameShape(QFrame.NoFrame)
        grid_host = QWidget()
        grid_host.setObjectName("PickGrid")
        self.pick_grid = QGridLayout(grid_host)
        self.pick_grid.setContentsMargins(2, 2, 6, 8)
        self.pick_grid.setHorizontalSpacing(12)
        self.pick_grid.setVerticalSpacing(12)
        self.pick_scroll.setWidget(grid_host)
        lay.addWidget(self.pick_scroll, stretch=1)
        return page

    def _build_play_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("Page")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 22)
        lay.setSpacing(14)

        # --- top row: back | surah info + progress | font controls
        top = QHBoxLayout()
        top.setSpacing(14)

        back = QPushButton("← Surat")
        back.setObjectName("BackButton")
        back.setCursor(Qt.PointingHandCursor)
        back.clicked.connect(self._go_to_picker)
        top.addWidget(back, alignment=Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(6)
        name_row = QHBoxLayout()
        name_row.setSpacing(10)
        self.surah_title_label = QLabel()
        self.surah_title_label.setObjectName("SurahTitle")
        self.surah_arabic_label = QLabel()
        self.surah_arabic_label.setObjectName("SurahArabicTitle")
        self.surah_arabic_label.setFont(resolve_arabic_font(28))
        self.surah_tag_label = QLabel()
        self.surah_tag_label.setObjectName("SurahTag")
        self.surah_tag_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        name_row.addWidget(self.surah_title_label, alignment=Qt.AlignVCenter)
        name_row.addWidget(self.surah_arabic_label, alignment=Qt.AlignVCenter)
        name_row.addWidget(self.surah_tag_label, alignment=Qt.AlignVCenter)
        name_row.addStretch(1)
        info.addLayout(name_row)

        prog_row = QHBoxLayout()
        prog_row.setSpacing(12)
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("SurahProgress")
        self.progress_bar.setTextVisible(False)
        self.ayah_info_label = QLabel()
        self.ayah_info_label.setObjectName("AyahInfo")
        prog_row.addWidget(self.progress_bar, stretch=1)
        prog_row.addWidget(self.ayah_info_label)
        info.addLayout(prog_row)
        top.addLayout(info, stretch=1)

        self.listen_button = QPushButton(LISTEN_AYAH_LABEL)
        self.listen_button.setObjectName("AudioButton")
        self.listen_button.setCursor(Qt.PointingHandCursor)
        self.listen_button.setToolTip("Dengar ulang ayat yang sedang dibaca")
        self.listen_button.clicked.connect(self._on_listen_clicked)
        top.addWidget(self.listen_button, alignment=Qt.AlignTop)

        self.hint_audio_button = QPushButton(HINT_AUDIO_LABEL)
        self.hint_audio_button.setObjectName("AudioHintButton")
        self.hint_audio_button.setCursor(Qt.PointingHandCursor)
        self.hint_audio_button.setToolTip("Dengar suara potongan berikutnya sebagai petunjuk")
        self.hint_audio_button.clicked.connect(self._on_hint_audio_clicked)
        top.addWidget(self.hint_audio_button, alignment=Qt.AlignTop)

        self.font_minus = QPushButton("A−")
        self.font_minus.setObjectName("FontButton")
        self.font_minus.setToolTip("Perkecil tulisan")
        self.font_plus = QPushButton("A+")
        self.font_plus.setObjectName("FontButton")
        self.font_plus.setToolTip("Perbesar tulisan")
        for btn, step in ((self.font_minus, -FONT_SIZE_STEP), (self.font_plus, FONT_SIZE_STEP)):
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, s=step: self._change_font_size(s))
            top.addWidget(btn, alignment=Qt.AlignTop)
        lay.addLayout(top)

        # --- Mushaf paper (double frame)
        paper = QFrame()
        paper.setObjectName("MushafPaper")
        paper_lay = QVBoxLayout(paper)
        paper_lay.setContentsMargins(7, 7, 7, 7)
        inner = QFrame()
        inner.setObjectName("MushafInner")
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(18, 10, 18, 10)
        self.mushaf_display = MushafDisplay()
        self.mushaf_display.chunk_clicked.connect(self._on_mushaf_chunk_clicked)
        inner_lay.addWidget(self.mushaf_display)
        paper_lay.addWidget(inner)
        lay.addWidget(paper, stretch=1)

        # --- hint + choices
        self.hint_label = QLabel(HINT_DEFAULT)
        self.hint_label.setObjectName("HintLabel")
        self.hint_label.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.hint_label)

        row = QWidget()
        row.setObjectName("ChoicesRow")
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(0, 0, 0, 0)
        row_lay.setSpacing(16)
        self.choice_buttons: list[AnimatedChoiceButton] = []
        for _ in range(CHOICES_COUNT):
            btn = AnimatedChoiceButton(parent=row)
            btn.clicked.connect(lambda _c=False, b=btn: self._on_choice_clicked(b))
            self.choice_buttons.append(btn)
            row_lay.addWidget(btn)
        lay.addWidget(row)
        return page

    def _build_done_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("Page")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(28, 28, 28, 28)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("DoneCard")
        card.setMaximumWidth(620)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(36, 30, 36, 30)
        lay.setSpacing(8)

        emoji = QLabel("🎉🌟🎉")
        emoji.setObjectName("DoneEmoji")
        emoji.setAlignment(Qt.AlignCenter)
        self.completion_title_label = QLabel(COMPLETION_MESSAGE)
        self.completion_title_label.setObjectName("DoneTitle")
        self.completion_title_label.setAlignment(Qt.AlignCenter)
        self.completion_subtitle_label = QLabel()
        self.completion_subtitle_label.setObjectName("DoneSubtitle")
        self.completion_subtitle_label.setAlignment(Qt.AlignCenter)
        self.completion_subtitle_label.setWordWrap(True)
        lay.addWidget(emoji)
        lay.addWidget(self.completion_title_label)
        lay.addWidget(self.completion_subtitle_label)
        lay.addSpacing(10)

        stats = QHBoxLayout()
        stats.setSpacing(18)
        stats.addStretch(1)
        self.stat_stars_label = self._stat_box(stats, "StatStars", "bintang didapat")
        self.stat_wrong_label = self._stat_box(stats, "StatWrong", "kali salah")
        stats.addStretch(1)
        lay.addLayout(stats)
        lay.addSpacing(14)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        buttons.addStretch(1)
        self.listen_surah_button = QPushButton(LISTEN_SURAH_LABEL)
        self.listen_surah_button.setObjectName("SecondaryButton")
        self.listen_surah_button.setCursor(Qt.PointingHandCursor)
        self.listen_surah_button.setToolTip("Dengar bacaan surat secara utuh")
        self.listen_surah_button.clicked.connect(self._on_listen_surah_clicked)
        self.repeat_button = QPushButton(REPEAT_LABEL)
        self.repeat_button.setObjectName("SecondaryButton")
        self.repeat_button.setCursor(Qt.PointingHandCursor)
        self.repeat_button.clicked.connect(self._on_repeat)
        self.choose_surah_button = QPushButton(CHOOSE_OTHER_SURAH_LABEL)
        self.choose_surah_button.setObjectName("PrimaryButton")
        self.choose_surah_button.setCursor(Qt.PointingHandCursor)
        self.choose_surah_button.clicked.connect(self._go_to_picker)
        buttons.addWidget(self.listen_surah_button)
        buttons.addWidget(self.repeat_button)
        buttons.addWidget(self.choose_surah_button)
        buttons.addStretch(1)
        lay.addLayout(buttons)

        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch(1)
        return page

    @staticmethod
    def _stat_box(parent_layout: QHBoxLayout, value_name: str, caption: str) -> QLabel:
        box = QFrame()
        box.setObjectName("StatBox")
        box.setMinimumWidth(140)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(0)
        value = QLabel("0")
        value.setObjectName(value_name)
        value.setAlignment(Qt.AlignCenter)
        cap = QLabel(caption)
        cap.setObjectName("StatCaption")
        cap.setAlignment(Qt.AlignCenter)
        lay.addWidget(value)
        lay.addWidget(cap)
        parent_layout.addWidget(box)
        return value

    # ================================================================= theme / font
    @property
    def theme(self) -> dict:
        return get_theme(self.engine.theme)

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(self.engine.theme))
        label = THEMES[self.engine.theme]["label"].replace("&", "&&")
        self.theme_button.setText(f"🎨 {label}")
        self._sync_audio_controls()
        if self.pages.currentIndex() == PAGE_PLAY:
            self._render_mushaf(scroll_to_bottom=False)

    def _on_theme_clicked(self) -> None:
        self.engine.next_theme()
        self._apply_theme()

    def _apply_font_size(self) -> None:
        size = self.engine.font_size
        self.mushaf_display.set_pixel_size(size)
        choice_px = round(size * CHOICE_FONT_RATIO)
        for btn in self.choice_buttons:
            btn.set_arabic_pixel_size(choice_px)
        self.font_minus.setEnabled(size > FONT_SIZE_MUSHAF_MIN)
        self.font_plus.setEnabled(size < FONT_SIZE_MUSHAF_MAX)
        self._render_mushaf()

    def _change_font_size(self, step: int) -> None:
        self.engine.set_font_size(self.engine.font_size + step)
        self._apply_font_size()

    # ================================================================= audio
    @staticmethod
    def _repolish(widget: QWidget) -> None:
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)
        widget.update()

    def _can_play_current_surah(self) -> bool:
        return self.engine.audio_enabled and self.audio_player.has_surah_audio(
            self.engine.current_surah_id
        )

    def _sync_audio_controls(self) -> None:
        audio_on = self.engine.audio_enabled
        self.audio_toggle_button.setText(AUDIO_ON_LABEL if audio_on else AUDIO_OFF_LABEL)
        self.audio_toggle_button.setProperty("audioOn", "true" if audio_on else "false")
        self._repolish(self.audio_toggle_button)

        can_play = self._can_play_current_surah()
        self.listen_button.setEnabled(can_play)
        self.listen_button.setProperty(
            "playing", "true" if (can_play and self.audio_player.is_playing) else "false"
        )
        self._repolish(self.listen_button)

        self.hint_audio_button.setEnabled(can_play and not self.engine.is_completed)
        self.mushaf_display.setToolTip(
            "Klik potongan ayat untuk mendengarkan ulang suaranya" if can_play else ""
        )

        self.listen_surah_button.setEnabled(can_play)
        self.listen_surah_button.setText(
            STOP_AUDIO_LABEL
            if (self._is_playing_full_surah and self.audio_player.is_playing)
            else LISTEN_SURAH_LABEL
        )

    def _on_audio_toggle_clicked(self) -> None:
        enabled = self.engine.toggle_audio()
        self.audio_player.set_enabled(enabled)
        self._sync_audio_controls()
        if self.pages.currentIndex() == PAGE_PLAY:
            self._render_mushaf(scroll_to_bottom=False)

    def _on_listen_clicked(self) -> None:
        if not self._can_play_current_surah():
            return
        self._is_playing_full_surah = False
        sid = self.engine.current_surah_id
        span = self.engine.last_revealed_ayah_span
        if span is not None:
            self.audio_player.play_chunk_range(sid, span[0], span[1])
        else:
            self.audio_player.play_chunk(sid, 0)

    def _on_hint_audio_clicked(self) -> None:
        if not self._can_play_current_surah() or self.engine.is_completed:
            return
        self._is_playing_full_surah = False
        played = self.audio_player.play_chunk(
            self.engine.current_surah_id, self.engine.current_index
        )
        if played:
            self.hint_label.setText(HINT_AUDIO_PLAYING)
            self._hint_timer.start(2200)

    def _on_mushaf_chunk_clicked(self, chunk_index: int) -> None:
        if not self._can_play_current_surah():
            return
        self._is_playing_full_surah = False
        self.audio_player.play_chunk(self.engine.current_surah_id, chunk_index)

    def _on_listen_surah_clicked(self) -> None:
        if not self._can_play_current_surah():
            return
        if self._is_playing_full_surah and self.audio_player.is_playing:
            self.audio_player.stop()
            return
        self._is_playing_full_surah = True
        self.audio_player.play_surah(self.engine.current_surah_id)

    def _on_playback_changed(self, is_playing: bool, chunk_range: object) -> None:
        self._playing_chunk_range = chunk_range if is_playing else None
        if not is_playing:
            self._is_playing_full_surah = False
        self._sync_audio_controls()
        if self.pages.currentIndex() == PAGE_PLAY:
            self._render_mushaf(scroll_to_bottom=False)

    # ================================================================= navigation
    def _compute_pick_columns(self) -> int:
        available = max(WINDOW_MIN_WIDTH, self.width()) - 64
        return max(3, min(6, available // 172))

    def _set_pick_filter(self, filter_key: str) -> None:
        self._pick_filter = filter_key
        self._rebuild_surah_grid()

    def _on_juz_filter_changed(self, _index: int) -> None:
        data = self.juz_filter.currentData()
        self._pick_juz = int(data) if isinstance(data, int) else None
        self._rebuild_surah_grid()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        if hasattr(self, "pick_grid") and self.pages.currentIndex() == PAGE_PICK:
            cols = self._compute_pick_columns()
            if cols != self._pick_columns:
                self._rebuild_surah_grid()

    def _update_resume_banner(self) -> None:
        info = self.engine.get_resume_info()
        if info is None:
            self._resume_surah_id = None
            self.resume_banner.setVisible(False)
            return

        self._resume_surah_id = info["surah_id"]
        arabic = f" · {info['nama_arab']}" if info["nama_arab"] else ""
        self.resume_surah_label.setText(f"Surat {info['surah_id']}: {info['nama']}{arabic}")
        self.resume_meta_label.setText(
            f"Terakhir di Ayat {info['current_ayah']} / {info['total_ayat']}  ·  "
            f"{info['chunk_index']}/{info['total_chunks']} potongan"
        )
        self.resume_banner.setVisible(True)

    def _on_resume_continue_clicked(self) -> None:
        if self._resume_surah_id is not None:
            self.start_surah(self._resume_surah_id, resume=True)

    def _on_resume_restart_clicked(self) -> None:
        if self._resume_surah_id is not None:
            self.start_surah(self._resume_surah_id, resume=False)

    def _rebuild_surah_grid(self) -> None:
        self._update_resume_banner()
        while self.pick_grid.count():
            item = self.pick_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for r in range(self.pick_grid.rowCount()):
            self.pick_grid.setRowStretch(r, 0)
        for c in range(max(self.pick_grid.columnCount(), 6)):
            self.pick_grid.setColumnStretch(c, 0)

        all_surahs = self.engine.get_surah_list()
        done_count = sum(1 for s in all_surahs if s["completed"])
        self.pick_subtitle.setText(
            f"{done_count} / {len(all_surahs)} surat selesai 🌟 · "
            "Klik kartu surat untuk mulai murojaah"
        )

        query = self.search_input.text().strip().lower()
        filtered = []
        for s in all_surahs:
            if self._pick_juz is not None and self._pick_juz not in s.get("juz", []):
                continue
            if self._pick_filter == "done" and not s["completed"]:
                continue
            if self._pick_filter == "todo" and s["completed"]:
                continue
            if query:
                juz_tokens = " ".join(f"juz {j}" for j in s.get("juz", []))
                haystack = f"{s['id']} {s['nama']} {s['nama_arab']} {juz_tokens}".lower()
                if query not in haystack:
                    continue
            filtered.append(s)

        columns = self._compute_pick_columns()
        self._pick_columns = columns
        for c in range(columns):
            self.pick_grid.setColumnStretch(c, 1)

        if not filtered:
            empty = QLabel("Surat tidak ditemukan. Coba kata kunci lain ya.")
            empty.setObjectName("EmptySearchLabel")
            empty.setAlignment(Qt.AlignCenter)
            self.pick_grid.addWidget(empty, 0, 0, 1, columns)
            self.pick_grid.setRowStretch(1, 1)
            return

        for i, surah in enumerate(filtered):
            card = SurahCard(surah)
            card.clicked.connect(lambda _c=False, sid=card.surah_id: self.start_surah(sid))
            self.pick_grid.addWidget(card, i // columns, i % columns)

        last_row = (len(filtered) - 1) // columns + 1
        self.pick_grid.setRowStretch(last_row, 1)

    def _go_to_picker(self) -> None:
        self._cancel_pending_transitions()
        self.audio_player.stop()
        self._rebuild_surah_grid()
        self.pages.setCurrentIndex(PAGE_PICK)
        self._sync_audio_controls()

    def start_surah(self, surah_id: str, *, resume: bool = True) -> None:
        """Open a surah on the play page (resuming from saved progress if available)."""
        self._cancel_pending_transitions()
        self.audio_player.stop()
        resumed = self.engine.select_surah(surah_id, resume=resume)
        self.audio_player.load_surah(surah_id)
        self.pages.setCurrentIndex(PAGE_PLAY)
        self._refresh_play(resumed=resumed)

    def _on_repeat(self) -> None:
        self.start_surah(self.engine.current_surah_id, resume=False)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._cancel_pending_transitions()
        self.audio_player.shutdown()
        super().closeEvent(event)

    # ================================================================= gameplay
    def _set_hint_state(self, state: str) -> None:
        self.hint_label.setProperty("hintState", state)
        self._repolish(self.hint_label)

    def _reset_hint_label(self) -> None:
        self._cooldown_timer.stop()
        self._cooldown_deadline = 0.0
        self._set_hint_state("default")
        self.hint_label.setText(HINT_DEFAULT)

    def _start_rate_limit_countdown(self, cooldown_ms: int) -> None:
        self._hint_timer.stop()
        self._cooldown_deadline = time.monotonic() + max(0, int(cooldown_ms)) / 1000.0
        self._set_hint_state("rateLimited")
        self._on_cooldown_tick()
        self._cooldown_timer.start()

    def _on_cooldown_tick(self) -> None:
        remaining = self._cooldown_deadline - time.monotonic()
        if remaining <= 0.0:
            self._reset_hint_label()
            return
        seconds = max(1, math.ceil(remaining))
        self.hint_label.setText(HINT_RATE_LIMITED.format(seconds=seconds))

    def _cancel_pending_transitions(self) -> None:
        self._next_turn_timer.stop()
        self._hint_timer.stop()
        self._cooldown_timer.stop()
        self._cooldown_deadline = 0.0
        self._set_hint_state("default")
        self._is_transitioning = False
        for btn in self.choice_buttons:
            btn.reset_state()

    def _render_mushaf(self, scroll_to_bottom: bool = True) -> None:
        self.mushaf_display.render_ayat(
            self.engine.revealed,
            theme=self.theme,
            current_ayah=self.engine.current_ayah,
            completed=self.engine.is_completed,
            show_markers=self.engine.shows_ayah_markers,
            playing_range=self._playing_chunk_range,
            clickable_chunks=self._can_play_current_surah(),
            scroll_to_bottom=scroll_to_bottom,
        )

    def _refresh_play(self, *, resumed: bool = False) -> None:
        eng = self.engine
        self.star_badge.set_stars(eng.stars)
        self.surah_title_label.setText(eng.current_surah_name)
        self.surah_arabic_label.setText(eng.current_surah_arabic_name)
        juz_label = format_juz_label(eng.current_surah_juz)
        tag_parts = [f"Surat {eng.current_surah_id}"]
        if juz_label:
            tag_parts.append(juz_label)
        tag_parts.append(f"{eng.total_ayat} ayat")
        self.surah_tag_label.setText(" · ".join(tag_parts))
        self.progress_bar.setMaximum(max(1, eng.total_chunks))
        self.progress_bar.setValue(eng.current_index)
        self.ayah_info_label.setText(
            f"Ayat {eng.current_ayah} / {eng.total_ayat}  ·  "
            f"{eng.current_index}/{eng.total_chunks} potongan"
        )
        self._sync_audio_controls()
        self._render_mushaf()

        if eng.is_completed:
            self._show_completion()
            return

        if resumed:
            self.hint_label.setText(
                f"Melanjutkan dari Ayat {eng.current_ayah} — pilih lanjutan ayatnya 👇"
            )
        else:
            self.hint_label.setText(HINT_DEFAULT)
        choices = eng.get_current_choices()
        for i, btn in enumerate(self.choice_buttons):
            btn.reset_state()
            btn.setText(choices[i] if i < len(choices) else "")
            btn.setVisible(i < len(choices))

    def _show_completion(self) -> None:
        eng = self.engine
        self.completion_subtitle_label.setText(
            f"MasyaAllah, kamu hebat! Surat <b>{eng.current_surah_name}</b> "
            f"({eng.total_ayat} ayat) sudah selesai."
        )
        self.stat_stars_label.setText(f"+{eng.stars_this_round} ⭐")
        self.stat_wrong_label.setText(str(eng.wrong_count))
        self.pages.setCurrentIndex(PAGE_DONE)
        self._sync_audio_controls()

    def _on_choice_clicked(self, clicked: AnimatedChoiceButton) -> None:
        if self._is_transitioning or not clicked.isEnabled():
            return

        result = self.engine.submit_answer(clicked.text())
        if result["correct"]:
            self._is_transitioning = True
            self._hint_timer.stop()
            self._cooldown_timer.stop()
            self._cooldown_deadline = 0.0
            self._set_hint_state("default")
            for btn in self.choice_buttons:
                if btn is not clicked:
                    btn.reset_state()
                btn.setEnabled(False)
            clicked.show_correct()
            self.star_badge.set_stars(result["stars"])
            self.hint_label.setText(HINT_CORRECT)
            chunk_idx = result.get("chunk_index")
            if chunk_idx is not None and self._can_play_current_surah():
                self._is_playing_full_surah = False
                self.audio_player.play_chunk(self.engine.current_surah_id, chunk_idx)
            self._next_turn_timer.start(CORRECT_PAUSE_MS)
        else:
            if hasattr(self.audio_player, "play_wrong_sound"):
                self.audio_player.play_wrong_sound()
            cooldown_ms = int(result.get("cooldown_ms", WRONG_DISABLE_MS))
            clicked.show_wrong_and_disable(cooldown_ms)
            for btn in self.choice_buttons:
                if btn is not clicked:
                    btn.show_cooldown(cooldown_ms)
            if result.get("rate_limited"):
                self._start_rate_limit_countdown(cooldown_ms)
            else:
                self._cooldown_timer.stop()
                self._set_hint_state("default")
                self.hint_label.setText(HINT_WRONG)
                self._hint_timer.start(1200)

    def _finish_correct_transition(self) -> None:
        self._is_transitioning = False
        self._refresh_play()
