"""Custom PyQt5 widgets: animated choice buttons, RTL Mushaf board, cards, badges."""

from __future__ import annotations

import html
from itertools import groupby
from typing import Iterable

from PyQt5.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt5.QtGui import QFont, QFontDatabase, QTextOption
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.constants import (
    ARABIC_FONT_CANDIDATES,
    BUNDLED_ARABIC_FONTS,
    SHAKE_AMPLITUDE_PX,
    SHAKE_DURATION_MS,
    WRONG_DISABLE_MS,
)
from core.game_engine import format_juz_label
from data.file_manager import resource_path

_ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_fonts_loaded = False
_arabic_family: str | None = None


def to_arabic_digits(number: int) -> str:
    """Convert 12 -> '١٢'."""
    return "".join(_ARABIC_DIGITS[int(d)] for d in str(number))


def load_bundled_fonts() -> None:
    """Register bundled Amiri fonts with Qt (idempotent, safe if files missing)."""
    global _fonts_loaded, _arabic_family
    if _fonts_loaded:
        return
    for name in BUNDLED_ARABIC_FONTS:
        path = resource_path("assets", "fonts", name)
        if path.exists():
            QFontDatabase.addApplicationFont(str(path))
    _fonts_loaded = True
    _arabic_family = None  # re-resolve after registration


def arabic_font_family() -> str:
    """Return the best available Arabic font family (cached)."""
    global _arabic_family
    if _arabic_family is None:
        available = set(QFontDatabase().families())
        _arabic_family = next(
            (f for f in ARABIC_FONT_CANDIDATES if f in available),
            ARABIC_FONT_CANDIDATES[-1],
        )
    return _arabic_family


def resolve_arabic_font(pixel_size: int) -> QFont:
    """Return an Arabic-capable QFont at the given pixel size."""
    font = QFont(arabic_font_family())
    font.setPixelSize(int(pixel_size))
    return font


# ---------------------------------------------------------------------------
# Choice button
# ---------------------------------------------------------------------------
class AnimatedChoiceButton(QPushButton):
    """Big 3D-style choice button with answer-state colors and shake animation."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("ChoiceButton")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.set_arabic_pixel_size(25)

        self._base_pos: QPoint | None = None
        self._shake_anim = QPropertyAnimation(self, b"pos", self)
        self._shake_anim.setDuration(SHAKE_DURATION_MS)
        self._shake_anim.setEasingCurve(QEasingCurve.InOutSine)
        self._shake_anim.finished.connect(self._snap_back_to_base)

        self._recover_timer = QTimer(self)
        self._recover_timer.setSingleShot(True)
        self._recover_timer.timeout.connect(self._recover_from_wrong)

        self._set_answer_state("default")

    def set_arabic_pixel_size(self, pixel_size: int) -> None:
        self.setFont(resolve_arabic_font(pixel_size))
        self.setMinimumHeight(int(pixel_size * 2.9))
        self.setMaximumHeight(int(pixel_size * 2.9))

    def _set_answer_state(self, state: str) -> None:
        self.setProperty("answerState", state)
        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
        self.update()

    def _snap_back_to_base(self) -> None:
        if self._base_pos is not None:
            self.move(self._base_pos)
            self._base_pos = None

    def shake(self) -> None:
        """Horizontal shake around the resting position (never drifts)."""
        if self._shake_anim.state() == QAbstractAnimation.Running:
            self._shake_anim.stop()
            self._snap_back_to_base()

        base = QPoint(self.pos())
        self._base_pos = QPoint(base)
        amp = SHAKE_AMPLITUDE_PX
        offsets = (0, -amp, amp, -int(amp * .8), int(amp * .8), -int(amp * .4), int(amp * .4), 0)
        self._shake_anim.setKeyValues([])
        steps = len(offsets) - 1
        for i, dx in enumerate(offsets):
            self._shake_anim.setKeyValueAt(i / steps, QPoint(base.x() + dx, base.y()))
        self._shake_anim.start()

    def show_correct(self) -> None:
        self._recover_timer.stop()
        if self._shake_anim.state() == QAbstractAnimation.Running:
            self._shake_anim.stop()
            self._snap_back_to_base()
        self._set_answer_state("correct")

    def show_wrong_and_disable(self, disable_ms: int = WRONG_DISABLE_MS) -> None:
        self._recover_timer.stop()
        self._set_answer_state("wrong")
        self.setEnabled(False)
        self.shake()
        self._recover_timer.start(max(0, int(disable_ms)))

    def show_cooldown(self, disable_ms: int = WRONG_DISABLE_MS) -> None:
        """Temporarily lock this choice button during anti-guess cooldown."""
        self._recover_timer.stop()
        if self._shake_anim.state() == QAbstractAnimation.Running:
            self._shake_anim.stop()
            self._snap_back_to_base()
        self._set_answer_state("cooldown")
        self.setEnabled(False)
        self._recover_timer.start(max(0, int(disable_ms)))

    def _recover_from_wrong(self) -> None:
        self._set_answer_state("default")
        self.setEnabled(True)

    def reset_state(self) -> None:
        self._recover_timer.stop()
        if self._shake_anim.state() == QAbstractAnimation.Running:
            self._shake_anim.stop()
        self._snap_back_to_base()
        self._set_answer_state("default")
        self.setEnabled(True)


# ---------------------------------------------------------------------------
# Mushaf board
# ---------------------------------------------------------------------------
class MushafDisplay(QTextEdit):
    """Read-only continuous RTL Mushaf paragraph with clickable chunks and ayah markers ﴿١﴾."""

    chunk_clicked = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("MushafDisplay")
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setFrameShape(QTextEdit.NoFrame)
        self.setMinimumHeight(220)
        self.document().setDocumentMargin(8)
        self.viewport().setMouseTracking(True)

        option = self.document().defaultTextOption()
        option.setTextDirection(Qt.RightToLeft)
        option.setAlignment(Qt.AlignRight | Qt.AlignTop)
        option.setWrapMode(QTextOption.WordWrap)
        self.document().setDefaultTextOption(option)

        self._pixel_size = 32
        self._clickable_chunks = False
        self.setFont(resolve_arabic_font(self._pixel_size))

    def set_pixel_size(self, pixel_size: int) -> None:
        self._pixel_size = int(pixel_size)
        self.setFont(resolve_arabic_font(self._pixel_size))

    def _chunk_index_at(self, pos: QPoint) -> int | None:
        if not self._clickable_chunks:
            return None
        href = self.anchorAt(pos)
        if href.startswith("chunk:"):
            try:
                return int(href.split(":", 1)[1])
            except ValueError:
                return None
        return None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self._chunk_index_at(event.pos()) is not None:
            self.viewport().setCursor(Qt.PointingHandCursor)
        else:
            self.viewport().setCursor(Qt.ArrowCursor)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.button() == Qt.LeftButton:
            idx = self._chunk_index_at(event.pos())
            if idx is not None:
                self.chunk_clicked.emit(idx)
                return
        super().mousePressEvent(event)

    def render_ayat(
        self,
        revealed: Iterable,
        theme: dict,
        current_ayah: int,
        completed: bool,
        show_markers: bool = True,
        playing_range: tuple[int, int] | None = None,
        clickable_chunks: bool = False,
        scroll_to_bottom: bool = True,
    ) -> None:
        """Render revealed chunks grouped per ayah, with markers and highlight."""
        chunks = list(revealed)
        family = arabic_font_family()
        self._clickable_chunks = bool(clickable_chunks and chunks)
        if not self._clickable_chunks:
            self.viewport().setCursor(Qt.ArrowCursor)

        if not chunks:
            self.setHtml(
                f'<div align="center" style="color:{theme["muted"]}; font-size:17px; '
                f'font-family:Segoe UI, Arial; font-weight:600;">'
                f"<br>Ayo mulai! Pilih potongan ayat pertama di bawah ini 👇"
                f"</div>"
            )
            return

        playing_bg = theme.get("playing_bg", theme["highlight"])
        parts: list[str] = []
        for ayah_no, group in groupby(chunks, key=lambda c: c.ayah):
            group = list(group)
            is_current_ayah = not completed and ayah_no == current_ayah
            chunk_htmls: list[str] = []
            for c in group:
                escaped = html.escape(c.text)
                is_playing = (
                    playing_range is not None
                    and playing_range[0] <= c.index <= playing_range[1]
                )
                bg = playing_bg if is_playing else (theme["highlight"] if is_current_ayah else "")
                style = f"background-color:{bg};" if bg else ""
                if clickable_chunks:
                    inner = (
                        f'<a href="chunk:{c.index}" '
                        f'style="text-decoration:none; color:{theme["mushaf"]}; {style}">'
                        f"{escaped}</a>"
                    )
                elif style:
                    inner = f'<span style="{style}">{escaped}</span>'
                else:
                    inner = escaped
                chunk_htmls.append(inner)

            sep = (
                f'<span style="background-color:{theme["highlight"]};"> </span>'
                if is_current_ayah
                else " "
            )
            parts.append(sep.join(chunk_htmls))
            if show_markers and group[-1].is_ayah_end:
                parts.append(
                    f'<span style="color:{theme["marker"]};">'
                    f"\uFD3F{to_arabic_digits(ayah_no)}\uFD3E</span>"
                )

        if not completed:
            parts.append(f'<span style="color:{theme["frame"]};">•••</span>')

        bar = self.verticalScrollBar()
        prev_scroll = bar.value() if bar is not None else 0

        self.setHtml(
            f'<div dir="rtl" align="right" style="font-family:\'{family}\'; '
            f'font-size:{self._pixel_size}px; line-height:190%; color:{theme["mushaf"]};">'
            f"&#x200F;{' '.join(parts)}</div>"
        )
        if bar is not None:
            bar.setValue(bar.maximum() if scroll_to_bottom else min(prev_scroll, bar.maximum()))


# ---------------------------------------------------------------------------
# Small widgets
# ---------------------------------------------------------------------------
class StarBadge(QLabel):
    """Pill badge showing the star count."""

    def __init__(self, stars: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("StarBadge")
        self.setAlignment(Qt.AlignCenter)
        self.set_stars(stars)

    def set_stars(self, stars: int) -> None:
        self.setText(f"⭐ {int(stars)}")


class SurahCard(QPushButton):
    """Compact clickable surah tile used on the surah picker page."""

    def __init__(self, item: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SurahCard")
        self.surah_id = str(item["id"])
        in_progress = int(item.get("progress_chunks", 0)) > 0
        self.setProperty("completed", "true" if item.get("completed") else "false")
        self.setProperty("inProgress", "true" if in_progress else "false")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(154)
        self.setFixedHeight(114)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(1)

        def make_label(text: str, name: str, font: QFont | None = None) -> QLabel:
            lbl = QLabel(text, self)
            lbl.setObjectName(name)
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setAttribute(Qt.WA_TransparentForMouseEvents)
            if font is not None:
                lbl.setFont(font)
            return lbl

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(4)

        number = make_label(self.surah_id, "SurahNumber")
        number.setFixedSize(26, 26)
        top_row.addWidget(number, alignment=Qt.AlignLeft | Qt.AlignVCenter)
        top_row.addStretch(1)

        if in_progress:
            prog = make_label(
                f"▶ Ayat {item['progress_ayah']}/{item['ayat_count']}",
                "SurahProgressBadge",
            )
            top_row.addWidget(prog, alignment=Qt.AlignRight | Qt.AlignVCenter)
        elif item.get("completed"):
            done = make_label("🌟 Selesai", "SurahDone")
            top_row.addWidget(done, alignment=Qt.AlignRight | Qt.AlignVCenter)
        layout.addLayout(top_row)

        arabic = make_label(
            item.get("nama_arab") or item["nama"],
            "SurahArabic",
            resolve_arabic_font(24),
        )
        layout.addWidget(arabic, alignment=Qt.AlignHCenter)

        latin = make_label(item["nama"], "SurahLatin")
        juz_text = format_juz_label(item.get("juz", []))
        meta_text = f"{item['ayat_count']} ayat · {juz_text}" if juz_text else f"{item['ayat_count']} ayat"
        meta = make_label(meta_text, "SurahMeta")
        layout.addWidget(latin, alignment=Qt.AlignHCenter)
        layout.addWidget(meta, alignment=Qt.AlignHCenter)
