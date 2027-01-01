"""Application-wide constants, color themes, typography, and gameplay settings."""

APP_TITLE = "Murojaah Ceria"
APP_SUBTITLE = "Sambung ayatnya, kumpulkan bintang!"
WINDOW_DEFAULT_WIDTH = 1000
WINDOW_DEFAULT_HEIGHT = 720
WINDOW_MIN_WIDTH = 880
WINDOW_MIN_HEIGHT = 640

# ---------------------------------------------------------------------------
# Color themes (switchable at runtime, persisted in save_data.json)
# ---------------------------------------------------------------------------
THEMES = {
    "mint": {
        "label": "Mint & Krem",
        "bg_top": "#FFF8EC",
        "bg_bottom": "#E8F7F0",
        "header_bg": "#FFFFFF",
        "ink": "#1F3B2D",
        "muted": "#6B7F73",
        "paper": "#FFFDF7",
        "frame": "#E9C77B",
        "frame_soft": "#F7E7C0",
        "mushaf": "#14532D",
        "highlight": "#FEF3C7",
        "playing_bg": "#FDE68A",
        "marker": "#B7791F",
        "btn": "#4F7CFF",
        "btn_dark": "#3B5FE0",
        "btn_hover": "#6A90FF",
        "card": "#FFFFFF",
    },
    "langit": {
        "label": "Langit Ungu",
        "bg_top": "#EEF2FF",
        "bg_bottom": "#FDF2F8",
        "header_bg": "#FFFFFF",
        "ink": "#1E1B4B",
        "muted": "#6366A0",
        "paper": "#FFFFFF",
        "frame": "#A5B4FC",
        "frame_soft": "#E0E7FF",
        "mushaf": "#312E81",
        "highlight": "#E0E7FF",
        "playing_bg": "#C7D2FE",
        "marker": "#6D28D9",
        "btn": "#8B5CF6",
        "btn_dark": "#6D28D9",
        "btn_hover": "#A078FA",
        "card": "#FFFFFF",
    },
}
DEFAULT_THEME = "mint"

# Shared semantic colors (theme-independent)
COLOR_CORRECT = "#10B981"
COLOR_CORRECT_DARK = "#047857"
COLOR_WRONG = "#EF4444"
COLOR_WRONG_DARK = "#B91C1C"
COLOR_STAR_BG = "#FFF7D6"
COLOR_STAR_BORDER = "#FCD34D"
COLOR_STAR_TEXT = "#92400E"
COLOR_STAR = "#F59E0B"

# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------
FONT_SIZE_MUSHAF_DEFAULT = 32
FONT_SIZE_MUSHAF_MIN = 24
FONT_SIZE_MUSHAF_MAX = 44
FONT_SIZE_STEP = 2
CHOICE_FONT_RATIO = 0.78          # choice button font = mushaf size * ratio
FONT_FAMILY_UI = "Segoe UI, Arial, sans-serif"
BUNDLED_ARABIC_FONTS = ("Amiri-Regular.ttf", "Amiri-Bold.ttf")
ARABIC_FONT_CANDIDATES = (
    "Amiri",
    "Scheherazade New",
    "Traditional Arabic",
    "Sakkal Majalla",
    "Segoe UI",
    "Arial",
)

# ---------------------------------------------------------------------------
# Audio settings
# ---------------------------------------------------------------------------
DEFAULT_AUDIO_ENABLED = True
AUDIO_POLL_INTERVAL_MS = 15

# ---------------------------------------------------------------------------
# Gameplay & animation
# ---------------------------------------------------------------------------
CHOICES_COUNT = 3
CORRECT_PAUSE_MS = 400
WRONG_DISABLE_MS = 500
SHAKE_DURATION_MS = 360
SHAKE_AMPLITUDE_PX = 10

# Anti-guess rate limiter (locks all choices briefly on wrong tap, escalates on spam)
RATE_LIMIT_WRONG_THRESHOLD = 2
RATE_LIMIT_WINDOW_MS = 4000
RATE_LIMIT_MAX_ATTEMPTS = 3
RATE_LIMIT_COOLDOWN_MS = 2500
RATE_LIMIT_STEP_MS = 1000
RATE_LIMIT_MAX_COOLDOWN_MS = 5000

# ---------------------------------------------------------------------------
# UI copy
# ---------------------------------------------------------------------------
COMPLETION_MESSAGE = "Alhamdulillah! 🌟"
CHOOSE_OTHER_SURAH_LABEL = "📚 Pilih Surat Lain"
REPEAT_LABEL = "🔁 Ulangi"
AUDIO_ON_LABEL = "🔊 Suara"
AUDIO_OFF_LABEL = "🔇 Senyap"
LISTEN_AYAH_LABEL = "🔊 Dengar"
HINT_AUDIO_LABEL = "🎧 Bantu"
LISTEN_SURAH_LABEL = "🔊 Dengar Surat"
STOP_AUDIO_LABEL = "⏹ Berhenti"
RESUME_LABEL = "▶ Lanjutkan"
RESTART_SURAH_LABEL = "↺ Mulai Ulang"
