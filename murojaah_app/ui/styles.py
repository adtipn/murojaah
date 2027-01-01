"""Externalized, theme-aware PyQt5 QSS stylesheet for Murojaah Ceria."""

from core.constants import (
    COLOR_CORRECT,
    COLOR_CORRECT_DARK,
    COLOR_STAR,
    COLOR_STAR_BG,
    COLOR_STAR_BORDER,
    COLOR_STAR_TEXT,
    COLOR_WRONG,
    COLOR_WRONG_DARK,
    DEFAULT_THEME,
    THEMES,
)


def get_theme(name: str) -> dict:
    """Return the theme palette dict (falls back to the default theme)."""
    return THEMES.get(name, THEMES[DEFAULT_THEME])


def build_stylesheet(theme_name: str = DEFAULT_THEME) -> str:
    """Return the complete QSS stylesheet for the given theme."""
    t = get_theme(theme_name)
    return f"""
    QMainWindow {{ background: {t['bg_top']}; }}

    QWidget#CentralWidget {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {t['bg_top']}, stop:1 {t['bg_bottom']});
    }}
    QWidget#Page, QWidget#ChoicesRow, QScrollArea, QWidget#PickGrid {{
        background: transparent;
    }}
    QLabel {{ color: {t['ink']}; background: transparent; }}

    /* ---------------- Header ---------------- */
    QFrame#HeaderBar {{
        background: {t['header_bg']};
        border: none;
        border-bottom: 1px solid {t['frame_soft']};
    }}
    QLabel#LogoBadge {{
        background: {t['frame']};
        border-radius: 12px;
        font-size: 22px;
    }}
    QLabel#AppTitle {{ font-size: 19px; font-weight: 800; color: {t['ink']}; }}
    QLabel#AppSubtitle {{ font-size: 12px; color: {t['muted']}; }}

    QPushButton#ThemeButton, QPushButton#AudioToggleButton {{
        background: {t['frame_soft']};
        color: {t['ink']};
        border: none;
        border-radius: 16px;
        padding: 8px 14px;
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#ThemeButton:hover, QPushButton#AudioToggleButton:hover {{ background: {t['frame']}; }}
    QPushButton#AudioToggleButton[audioOn="false"] {{
        background: {t['card']};
        color: {t['muted']};
        border: 1px solid {t['frame_soft']};
    }}

    QLabel#StarBadge {{
        background: {COLOR_STAR_BG};
        color: {COLOR_STAR_TEXT};
        border: 2px solid {COLOR_STAR_BORDER};
        border-radius: 20px;
        padding: 6px 18px;
        font-size: 18px;
        font-weight: 800;
        min-width: 70px;
    }}

    /* ---------------- Play page ---------------- */
    QPushButton#BackButton, QPushButton#FontButton, QPushButton#SecondaryButton,
    QPushButton#AudioButton, QPushButton#AudioHintButton {{
        background: {t['card']};
        color: {t['ink']};
        border: 1px solid {t['frame_soft']};
        border-radius: 12px;
        padding: 8px 14px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#BackButton:hover, QPushButton#FontButton:hover,
    QPushButton#SecondaryButton:hover, QPushButton#AudioButton:hover,
    QPushButton#AudioHintButton:hover {{ background: {t['frame_soft']}; }}
    QPushButton#AudioButton {{
        background: {t['highlight']};
        border-color: {t['frame']};
        padding: 6px 12px;
        font-size: 13px;
    }}
    QPushButton#AudioButton[playing="true"] {{
        background: {t['frame']};
        color: #FFFFFF;
        border-color: {t['frame']};
    }}
    QPushButton#AudioHintButton {{
        background: {t['card']};
        border-color: {t['btn']};
        color: {t['btn_dark']};
        padding: 6px 12px;
        font-size: 13px;
    }}
    QPushButton#AudioButton:disabled, QPushButton#AudioHintButton:disabled,
    QPushButton#SecondaryButton:disabled {{
        background: {t['card']};
        color: #B8B8B8;
        border-color: {t['frame_soft']};
    }}
    QPushButton#FontButton {{ padding: 6px 10px; min-width: 34px; }}
    QPushButton#FontButton:disabled {{ color: #B8B8B8; }}

    QLabel#SurahTitle {{ font-size: 21px; font-weight: 800; color: {t['ink']}; }}
    QLabel#SurahArabicTitle {{ color: {t['mushaf']}; }}
    QLabel#SurahTag {{
        background: {t['card']};
        color: {t['muted']};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#AyahInfo {{ font-size: 13px; font-weight: 700; color: {t['muted']}; }}

    QProgressBar#SurahProgress {{
        background: {t['card']};
        border: none;
        border-radius: 6px;
        max-height: 12px;
        min-height: 12px;
    }}
    QProgressBar#SurahProgress::chunk {{
        border-radius: 6px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {COLOR_CORRECT}, stop:1 #34D399);
    }}

    QFrame#MushafPaper {{
        background: {t['paper']};
        border: 3px solid {t['frame']};
        border-radius: 22px;
    }}
    QFrame#MushafInner {{
        background: {t['paper']};
        border: 1px solid {t['frame_soft']};
        border-radius: 16px;
    }}
    QTextEdit#MushafDisplay {{
        background: transparent;
        border: none;
        color: {t['mushaf']};
    }}

    QLabel#HintLabel {{ font-size: 15px; font-weight: 700; color: {t['muted']}; }}
    QLabel#HintLabel[hintState="rateLimited"] {{ color: {COLOR_WRONG_DARK}; }}

    QPushButton#ChoiceButton {{
        background: {t['btn']};
        color: #FFFFFF;
        border: none;
        border-bottom: 6px solid {t['btn_dark']};
        border-radius: 18px;
        padding: 6px 12px;
    }}
    QPushButton#ChoiceButton:hover {{ background: {t['btn_hover']}; }}
    QPushButton#ChoiceButton:pressed {{
        border-bottom: 2px solid {t['btn_dark']};
        margin-top: 4px;
    }}
    QPushButton#ChoiceButton:disabled {{ color: #FFFFFF; }}
    QPushButton#ChoiceButton[answerState="correct"] {{
        background: {COLOR_CORRECT};
        border-bottom: 6px solid {COLOR_CORRECT_DARK};
    }}
    QPushButton#ChoiceButton[answerState="wrong"] {{
        background: {COLOR_WRONG};
        border-bottom: 6px solid {COLOR_WRONG_DARK};
    }}
    QPushButton#ChoiceButton[answerState="cooldown"] {{
        background: {t['frame_soft']};
        color: {t['muted']};
        border-bottom: 6px solid {t['frame']};
    }}

    /* ---------------- Surah picker page ---------------- */
    QLabel#PageTitle {{ font-size: 20px; font-weight: 800; color: {t['ink']}; }}
    QLabel#PageSubtitle {{ font-size: 13px; color: {t['muted']}; }}

    QLineEdit#SearchInput {{
        background: {t['card']};
        color: {t['ink']};
        border: 2px solid {t['frame_soft']};
        border-radius: 14px;
        padding: 5px 12px;
        font-size: 13px;
        min-height: 24px;
    }}
    QLineEdit#SearchInput:focus {{ border-color: {t['btn']}; }}

    QComboBox#JuzFilter {{
        background: {t['card']};
        color: {t['ink']};
        border: 2px solid {t['frame_soft']};
        border-radius: 14px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 700;
        min-height: 24px;
        min-width: 108px;
    }}
    QComboBox#JuzFilter:hover, QComboBox#JuzFilter:focus {{
        border-color: {t['btn']};
    }}
    QComboBox#JuzFilter::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox#JuzFilter QAbstractItemView {{
        background: {t['card']};
        color: {t['ink']};
        border: 1px solid {t['frame']};
        selection-background-color: {t['btn']};
        selection-color: #FFFFFF;
    }}

    QPushButton#FilterPill {{
        background: {t['card']};
        color: {t['muted']};
        border: 1px solid {t['frame_soft']};
        border-radius: 14px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#FilterPill:hover {{ background: {t['frame_soft']}; color: {t['ink']}; }}
    QPushButton#FilterPill:checked {{
        background: {t['btn']};
        color: #FFFFFF;
        border-color: {t['btn']};
    }}

    QFrame#ResumeBanner {{
        background: {t['paper']};
        border: 2px solid {t['btn']};
        border-radius: 18px;
    }}
    QLabel#ResumeKicker {{
        font-size: 11px;
        font-weight: 800;
        color: {t['btn_dark']};
    }}
    QLabel#ResumeSurahTitle {{
        font-size: 16px;
        font-weight: 800;
        color: {t['ink']};
    }}
    QLabel#ResumeMeta {{
        font-size: 12px;
        font-weight: 600;
        color: {t['muted']};
    }}

    QPushButton#SurahCard {{
        background: {t['paper']};
        border: 2px solid {t['frame']};
        border-radius: 15px;
    }}
    QPushButton#SurahCard[completed="true"] {{
        border-color: {COLOR_CORRECT};
    }}
    QPushButton#SurahCard[inProgress="true"] {{
        border-color: {t['btn']};
    }}
    QPushButton#SurahCard:hover {{
        background: {t['highlight']};
        border-color: {t['btn']};
    }}
    QLabel#SurahNumber {{
        background: {t['frame']};
        color: #FFFFFF;
        border-radius: 13px;
        font-size: 11px;
        font-weight: 800;
    }}
    QLabel#SurahArabic {{ color: {t['mushaf']}; }}
    QLabel#SurahLatin {{ font-size: 13px; font-weight: 800; color: {t['ink']}; }}
    QLabel#SurahMeta {{ font-size: 11px; color: {t['muted']}; }}
    QLabel#SurahDone {{
        background: {COLOR_STAR_BG};
        color: {COLOR_STAR_TEXT};
        border: 1px solid {COLOR_STAR_BORDER};
        border-radius: 9px;
        padding: 1px 6px;
        font-size: 10px;
        font-weight: 800;
    }}
    QLabel#SurahProgressBadge {{
        background: {t['btn']};
        color: #FFFFFF;
        border-radius: 9px;
        padding: 1px 6px;
        font-size: 10px;
        font-weight: 800;
    }}
    QLabel#EmptySearchLabel {{
        font-size: 15px;
        font-weight: 600;
        color: {t['muted']};
        padding: 36px;
    }}

    /* ---------------- Completion page ---------------- */
    QFrame#DoneCard {{
        background: {t['paper']};
        border: 3px solid {t['frame']};
        border-radius: 28px;
    }}
    QLabel#DoneEmoji {{ font-size: 44px; }}
    QLabel#DoneTitle {{ font-size: 30px; font-weight: 800; color: {t['mushaf']}; }}
    QLabel#DoneSubtitle {{ font-size: 15px; color: {t['muted']}; }}
    QFrame#StatBox {{
        background: {t['card']};
        border: 1px solid {t['frame_soft']};
        border-radius: 16px;
    }}
    QLabel#StatStars {{ font-size: 24px; font-weight: 800; color: {COLOR_STAR}; }}
    QLabel#StatWrong {{ font-size: 24px; font-weight: 800; color: {COLOR_WRONG}; }}
    QLabel#StatCaption {{ font-size: 12px; color: {t['muted']}; }}

    QPushButton#PrimaryButton {{
        background: {t['btn']};
        color: #FFFFFF;
        border: none;
        border-bottom: 5px solid {t['btn_dark']};
        border-radius: 16px;
        padding: 10px 22px;
        font-size: 15px;
        font-weight: 800;
    }}
    QPushButton#PrimaryButton:hover {{ background: {t['btn_hover']}; }}
    QPushButton#PrimaryButton:pressed {{ border-bottom: 2px solid {t['btn_dark']}; margin-top: 3px; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
    QScrollBar::handle:vertical {{ background: {t['frame_soft']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    """
