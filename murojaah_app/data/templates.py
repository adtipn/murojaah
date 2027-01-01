"""Default JSON structures used when asset files are missing or corrupted."""

from __future__ import annotations

import copy
from typing import Any

from core.constants import DEFAULT_AUDIO_ENABLED, DEFAULT_THEME, FONT_SIZE_MUSHAF_DEFAULT

# Each surah is stored as a list of ayat; each ayah is a list of 1-3 word chunks.
DEFAULT_SURAT_DATA: dict[str, Any] = {
    "surat": {
        "1": {
            "nama": "Al-Fatihah",
            "nama_arab": "الفاتحة",
            "ayat": [
                ["بِسْمِ اللَّهِ", "الرَّحْمَنِ", "الرَّحِيمِ"],
                ["الْحَمْدُ لِلَّهِ", "رَبِّ", "الْعَالَمِينَ"],
                ["الرَّحْمَنِ", "الرَّحِيمِ"],
                ["مَالِكِ", "يَوْمِ الدِّينِ"],
                ["إِيَّاكَ نَعْبُدُ", "وَإِيَّاكَ نَسْتَعِينُ"],
                ["اهْدِنَا", "الصِّرَاطَ", "الْمُسْتَقِيمَ"],
                [
                    "صِرَاطَ الَّذِينَ",
                    "أَنْعَمْتَ عَلَيْهِمْ",
                    "غَيْرِ الْمَغْضُوبِ",
                    "عَلَيْهِمْ",
                    "وَلَا الضَّالِّينَ",
                ],
            ],
        },
        "112": {
            "nama": "Al-Ikhlas",
            "nama_arab": "الإخلاص",
            "ayat": [
                ["قُلْ هُوَ", "اللَّهُ أَحَدٌ"],
                ["اللَّهُ الصَّمَدُ"],
                ["لَمْ يَلِدْ", "وَلَمْ يُولَدْ"],
                ["وَلَمْ يَكُنْ", "لَهُ كُفُوًا", "أَحَدٌ"],
            ],
        },
        "113": {
            "nama": "Al-Falaq",
            "nama_arab": "الفلق",
            "ayat": [
                ["قُلْ أَعُوذُ", "بِرَبِّ الْفَلَقِ"],
                ["مِنْ شَرِّ", "مَا خَلَقَ"],
                ["وَمِنْ شَرِّ", "غَاسِقٍ إِذَا", "وَقَبَ"],
                ["وَمِنْ شَرِّ", "النَّفَّاثَاتِ", "فِي الْعُقَدِ"],
                ["وَمِنْ شَرِّ", "حَاسِدٍ إِذَا", "حَسَدَ"],
            ],
        },
        "114": {
            "nama": "An-Nas",
            "nama_arab": "الناس",
            "ayat": [
                ["قُلْ أَعُوذُ", "بِرَبِّ النَّاسِ"],
                ["مَلِكِ النَّاسِ"],
                ["إِلَهِ النَّاسِ"],
                ["مِنْ شَرِّ", "الْوَسْوَاسِ الْخَنَّاسِ"],
                ["الَّذِي يُوَسْوِسُ", "فِي صُدُورِ النَّاسِ"],
                ["مِنَ الْجِنَّةِ", "وَالنَّاسِ"],
            ],
        },
    }
}

# Single-player save file: one device = one child.
DEFAULT_SAVE_DATA: dict[str, Any] = {
    "stars": 0,
    "completed_surahs": [],
    "surah_progress": {},
    "last_surah_id": None,
    "settings": {
        "theme": DEFAULT_THEME,
        "font_size": FONT_SIZE_MUSHAF_DEFAULT,
        "audio_enabled": DEFAULT_AUDIO_ENABLED,
    },
}


def get_default_surat_data() -> dict[str, Any]:
    """Return a deep copy of the default surah dataset."""
    return copy.deepcopy(DEFAULT_SURAT_DATA)


def get_default_save_data() -> dict[str, Any]:
    """Return a deep copy of the default save structure."""
    return copy.deepcopy(DEFAULT_SAVE_DATA)
