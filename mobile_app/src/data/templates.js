/**
 * Default JSON structures used when asset files or saved preferences are missing/corrupt.
 * Mirrors murojaah_app/data/templates.py.
 */

import {
  DEFAULT_AUDIO_ENABLED,
  DEFAULT_THEME,
  FONT_SIZE_MUSHAF_DEFAULT,
} from '../core/constants.js';

export const DEFAULT_SURAT_DATA = {
  surat: {
    '1': {
      nama: 'Al-Fatihah',
      nama_arab: 'الفاتحة',
      ayat: [
        ['بِسْمِ اللَّهِ', 'الرَّحْمَنِ', 'الرَّحِيمِ'],
        ['الْحَمْدُ لِلَّهِ', 'رَبِّ', 'الْعَالَمِينَ'],
        ['الرَّحْمَنِ', 'الرَّحِيمِ'],
        ['مَالِكِ', 'يَوْمِ الدِّينِ'],
        ['إِيَّاكَ نَعْبُدُ', 'وَإِيَّاكَ نَسْتَعِينُ'],
        ['اهْدِنَا', 'الصِّرَاطَ', 'الْمُسْتَقِيمَ'],
        [
          'صِرَاطَ الَّذِينَ',
          'أَنْعَمْتَ عَلَيْهِمْ',
          'غَيْرِ الْمَغْضُوبِ',
          'عَلَيْهِمْ',
          'وَلَا الضَّالِّينَ',
        ],
      ],
    },
    '112': {
      nama: 'Al-Ikhlas',
      nama_arab: 'الإخلاص',
      ayat: [
        ['قُلْ هُوَ', 'اللَّهُ أَحَدٌ'],
        ['اللَّهُ الصَّمَدُ'],
        ['لَمْ يَلِدْ', 'وَلَمْ يُولَدْ'],
        ['وَلَمْ يَكُنْ', 'لَهُ كُفُوًا', 'أَحَدٌ'],
      ],
    },
    '113': {
      nama: 'Al-Falaq',
      nama_arab: 'الفلق',
      ayat: [
        ['قُلْ أَعُوذُ', 'بِرَبِّ الْفَلَقِ'],
        ['مِنْ شَرِّ', 'مَا خَلَقَ'],
        ['وَمِنْ شَرِّ', 'غَاسِقٍ إِذَا', 'وَقَبَ'],
        ['وَمِنْ شَرِّ', 'النَّفَّاثَاتِ', 'فِي الْعُقَدِ'],
        ['وَمِنْ شَرِّ', 'حَاسِدٍ إِذَا', 'حَسَدَ'],
      ],
    },
    '114': {
      nama: 'An-Nas',
      nama_arab: 'الناس',
      ayat: [
        ['قُلْ أَعُوذُ', 'بِرَبِّ النَّاسِ'],
        ['مَلِكِ النَّاسِ'],
        ['إِلَهِ النَّاسِ'],
        ['مِنْ شَرِّ', 'الْوَسْوَاسِ الْخَنَّاسِ'],
        ['الَّذِي يُوَسْوِسُ', 'فِي صُدُورِ النَّاسِ'],
        ['مِنَ الْجِنَّةِ', 'وَالنَّاسِ'],
      ],
    },
  },
};

export const DEFAULT_SAVE_DATA = {
  stars: 0,
  completed_surahs: [],
  surah_progress: {},
  last_surah_id: null,
  settings: {
    theme: DEFAULT_THEME,
    font_size: FONT_SIZE_MUSHAF_DEFAULT,
    audio_enabled: DEFAULT_AUDIO_ENABLED,
  },
};

export function getDefaultSuratData() {
  return structuredClone(DEFAULT_SURAT_DATA);
}

export function getDefaultSaveData() {
  return structuredClone(DEFAULT_SAVE_DATA);
}
