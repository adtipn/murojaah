/**
 * Application-wide constants, color themes, typography, and gameplay settings.
 * Mirrors murojaah_app/core/constants.py so mobile matches desktop 1:1.
 */

export const APP_TITLE = 'Murojaah Ceria';
export const APP_SUBTITLE = 'Sambung ayatnya, kumpulkan bintang!';

export const THEMES = {
  mint: {
    label: 'Mint & Krem',
    bg_top: '#FFF8EC',
    bg_bottom: '#E8F7F0',
    header_bg: '#FFFFFF',
    ink: '#1F3B2D',
    muted: '#6B7F73',
    paper: '#FFFDF7',
    frame: '#E9C77B',
    frame_soft: '#F7E7C0',
    mushaf: '#14532D',
    highlight: '#FEF3C7',
    playing_bg: '#FDE68A',
    marker: '#B7791F',
    btn: '#4F7CFF',
    btn_dark: '#3B5FE0',
    btn_hover: '#6A90FF',
    card: '#FFFFFF',
    status_bar: '#FFFFFF',
  },
  langit: {
    label: 'Langit Ungu',
    bg_top: '#EEF2FF',
    bg_bottom: '#FDF2F8',
    header_bg: '#FFFFFF',
    ink: '#1E1B4B',
    muted: '#6366A0',
    paper: '#FFFFFF',
    frame: '#A5B4FC',
    frame_soft: '#E0E7FF',
    mushaf: '#312E81',
    highlight: '#E0E7FF',
    playing_bg: '#C7D2FE',
    marker: '#6D28D9',
    btn: '#8B5CF6',
    btn_dark: '#6D28D9',
    btn_hover: '#A078FA',
    card: '#FFFFFF',
    status_bar: '#FFFFFF',
  },
};

export const DEFAULT_THEME = 'mint';

// Shared semantic colors (theme-independent)
export const COLOR_CORRECT = '#10B981';
export const COLOR_CORRECT_DARK = '#047857';
export const COLOR_WRONG = '#EF4444';
export const COLOR_WRONG_DARK = '#B91C1C';
export const COLOR_STAR_BG = '#FFF7D6';
export const COLOR_STAR_BORDER = '#FCD34D';
export const COLOR_STAR_TEXT = '#92400E';
export const COLOR_STAR = '#F59E0B';

// Typography
export const FONT_SIZE_MUSHAF_DEFAULT = 32;
export const FONT_SIZE_MUSHAF_MIN = 24;
export const FONT_SIZE_MUSHAF_MAX = 44;
export const FONT_SIZE_STEP = 2;
export const CHOICE_FONT_RATIO = 0.78;

// Audio settings
export const DEFAULT_AUDIO_ENABLED = true;
export const AUDIO_POLL_INTERVAL_MS = 15;

// Gameplay & animation
export const CHOICES_COUNT = 3;
export const CORRECT_PAUSE_MS = 400;
export const WRONG_DISABLE_MS = 500;
export const SHAKE_DURATION_MS = 360;
export const SHAKE_AMPLITUDE_PX = 10;

// Anti-guess rate limiter (locks all choices briefly on wrong tap, escalates on spam)
export const RATE_LIMIT_WRONG_THRESHOLD = 2;
export const RATE_LIMIT_WINDOW_MS = 4000;
export const RATE_LIMIT_MAX_ATTEMPTS = 3;
export const RATE_LIMIT_COOLDOWN_MS = 2500;
export const RATE_LIMIT_STEP_MS = 1000;
export const RATE_LIMIT_MAX_COOLDOWN_MS = 5000;

// UI copy
export const COMPLETION_MESSAGE = 'Alhamdulillah! 🌟';
export const CHOOSE_OTHER_SURAH_LABEL = '📚 Pilih Surat Lain';
export const REPEAT_LABEL = '🔁 Ulangi';
export const AUDIO_ON_LABEL = '🔊 Suara';
export const AUDIO_OFF_LABEL = '🔇 Senyap';
export const LISTEN_AYAH_LABEL = '🔊 Dengar';
export const HINT_AUDIO_LABEL = '🎧 Bantu';
export const LISTEN_SURAH_LABEL = '🔊 Dengar Surat';
export const STOP_AUDIO_LABEL = '⏹ Berhenti';
export const RESUME_LABEL = '▶ Lanjutkan';
export const RESTART_SURAH_LABEL = '↺ Mulai Ulang';

export const HINT_DEFAULT = 'Pilih lanjutan ayat yang benar 👇';
export const HINT_CORRECT = 'MasyaAllah, benar! ✨';
export const HINT_WRONG = 'Coba lagi ya, kamu pasti bisa! 💪';
export const HINT_RATE_LIMITED = 'Pelan-pelan ya, baca dulu 📖 Tunggu {seconds} detik...';
export const HINT_AUDIO_PLAYING = 'Dengarkan baik-baik lalu pilih tulisannya 🎧';
