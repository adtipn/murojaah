/**
 * Safe persistence and schema validation/repair for Murojaah Ceria mobile.
 * Mirrors murojaah_app/data/file_manager.py using localStorage (with memory fallback).
 */

import {
  DEFAULT_AUDIO_ENABLED,
  DEFAULT_THEME,
  FONT_SIZE_MUSHAF_DEFAULT,
  FONT_SIZE_MUSHAF_MAX,
  FONT_SIZE_MUSHAF_MIN,
  THEMES,
} from '../core/constants.js';
import { getDefaultSaveData, getDefaultSuratData } from './templates.js';

export const SAVE_STORAGE_KEY = 'murojaah_ceria_save_v1';

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isChunkList(value) {
  return (
    Array.isArray(value) &&
    value.length > 0 &&
    value.every((c) => typeof c === 'string' && c.trim().length > 0)
  );
}

/**
 * Validate surah dataset; convert legacy flat `chunks` into `ayat`.
 * Returns normalized `{ surat: { ... } }` or `null` if unusable.
 */
export function normalizeSuratData(data) {
  if (!isPlainObject(data)) return null;
  const surat = data.surat;
  if (!isPlainObject(surat) || Object.keys(surat).length === 0) return null;

  const normalized = {};
  for (const [sid, entry] of Object.entries(surat)) {
    if (!isPlainObject(entry)) return null;
    const nama = entry.nama;
    if (typeof nama !== 'string' || !nama.trim()) return null;

    let ayatClean;
    let legacy = Boolean(entry.legacy);
    if (Array.isArray(entry.ayat) && entry.ayat.length > 0 && entry.ayat.every(isChunkList)) {
      ayatClean = entry.ayat.map((a) => [...a]);
    } else if (isChunkList(entry.chunks)) {
      ayatClean = [[...entry.chunks]];
      legacy = true;
    } else {
      return null;
    }

    let juzClean = [];
    if (Array.isArray(entry.juz)) {
      juzClean = [
        ...new Set(
          entry.juz.filter((j) => Number.isInteger(j) && j >= 1 && j <= 30)
        ),
      ].sort((a, b) => a - b);
    }

    normalized[String(sid)] = {
      nama,
      nama_arab: String(entry.nama_arab ?? ''),
      juz: juzClean,
      ayat: ayatClean,
      legacy,
    };
  }
  return { surat: normalized };
}

/**
 * Normalize and repair save data (including migration from old multi-profile format).
 */
export function repairSaveData(raw) {
  if (!isPlainObject(raw)) {
    return { data: getDefaultSaveData(), modified: true };
  }

  let working = raw;
  let modified = false;

  // Migration from old multi-profile structure
  if ('players' in working && !('stars' in working)) {
    const players = isPlainObject(working.players) ? working.players : {};
    const last = working.last_active_player;
    const source = isPlainObject(players[last]) ? players[last] : {};
    working = {
      stars: source.stars ?? 0,
      completed_surahs: source.completed_surahs ?? [],
    };
    modified = true;
  }

  // Stars
  const rawStars = working.stars ?? 0;
  let stars;
  if (typeof rawStars === 'boolean' || !Number.isInteger(rawStars) || rawStars < 0) {
    if (typeof rawStars === 'boolean') {
      stars = 0;
    } else {
      const parsed = Number.parseInt(String(rawStars), 10);
      stars = Number.isNaN(parsed) ? 0 : Math.max(0, parsed);
    }
    modified = true;
  } else {
    stars = rawStars;
  }

  // Completed surahs
  const completed = [];
  let rawCompleted = working.completed_surahs ?? [];
  if (!Array.isArray(rawCompleted)) {
    modified = true;
    rawCompleted = [];
  }
  for (const item of rawCompleted) {
    const itemStr = String(item);
    if (itemStr !== item || completed.includes(itemStr)) {
      modified = true;
    }
    if (!completed.includes(itemStr)) {
      completed.push(itemStr);
    }
  }

  // Surah in-progress tracking
  const surahProgress = {};
  const rawProgress = working.surah_progress;
  if (rawProgress === undefined) {
    modified = true;
  } else if (!isPlainObject(rawProgress)) {
    modified = true;
  } else {
    for (const [sid, chunkIdx] of Object.entries(rawProgress)) {
      const sidStr = String(sid);
      if (sidStr !== sid) {
        modified = true;
      }
      if (typeof chunkIdx === 'boolean' || !Number.isInteger(chunkIdx) || chunkIdx <= 0) {
        modified = true;
        continue;
      }
      surahProgress[sidStr] = chunkIdx;
    }
  }

  let lastSurahId = null;
  if (!('last_surah_id' in working)) {
    modified = true;
  }
  const rawLastSurah = working.last_surah_id;
  if (rawLastSurah !== null && rawLastSurah !== undefined) {
    const candidate = String(rawLastSurah);
    if (candidate in surahProgress) {
      if (candidate !== rawLastSurah) {
        modified = true;
      }
      lastSurahId = candidate;
    } else {
      modified = true;
    }
  }

  // Settings
  let rawSettings = working.settings;
  if (!isPlainObject(rawSettings)) {
    rawSettings = {};
    modified = true;
  }

  let theme = rawSettings.theme ?? DEFAULT_THEME;
  if (!(theme in THEMES)) {
    theme = DEFAULT_THEME;
    modified = true;
  }

  let fontSize = rawSettings.font_size ?? FONT_SIZE_MUSHAF_DEFAULT;
  if (typeof fontSize === 'boolean' || !Number.isInteger(fontSize)) {
    fontSize = FONT_SIZE_MUSHAF_DEFAULT;
    modified = true;
  }
  const clampedFontSize = Math.max(
    FONT_SIZE_MUSHAF_MIN,
    Math.min(FONT_SIZE_MUSHAF_MAX, fontSize)
  );
  if (clampedFontSize !== fontSize) {
    modified = true;
  }

  let audioEnabled = rawSettings.audio_enabled ?? DEFAULT_AUDIO_ENABLED;
  if (typeof audioEnabled !== 'boolean') {
    audioEnabled = DEFAULT_AUDIO_ENABLED;
    modified = true;
  }
  if (!('audio_enabled' in rawSettings)) {
    modified = true;
  }

  return {
    data: {
      stars,
      completed_surahs: completed,
      surah_progress: surahProgress,
      last_surah_id: lastSurahId,
      settings: {
        theme,
        font_size: clampedFontSize,
        audio_enabled: audioEnabled,
      },
    },
    modified,
  };
}

class MemoryStorage {
  constructor() {
    this._map = new Map();
  }
  getItem(key) {
    return this._map.has(key) ? this._map.get(key) : null;
  }
  setItem(key, value) {
    this._map.set(key, String(value));
  }
  removeItem(key) {
    this._map.delete(key);
  }
}

function resolveDefaultStorage() {
  try {
    if (typeof globalThis !== 'undefined' && globalThis.localStorage) {
      const probe = '__murojaah_probe__';
      globalThis.localStorage.setItem(probe, '1');
      globalThis.localStorage.removeItem(probe);
      return globalThis.localStorage;
    }
  } catch {
    // Private browsing or non-browser environment
  }
  return new MemoryStorage();
}

export class StorageManager {
  constructor({
    suratData = null,
    storage = null,
    storageKey = SAVE_STORAGE_KEY,
  } = {}) {
    this._storage = storage ?? resolveDefaultStorage();
    this._storageKey = storageKey;
    this._suratData = suratData;
  }

  setSuratData(raw) {
    this._suratData = raw;
  }

  loadSuratData() {
    if (this._suratData !== null) {
      const normalized = normalizeSuratData(this._suratData);
      if (normalized !== null) {
        return normalized;
      }
    }
    return normalizeSuratData(getDefaultSuratData());
  }

  loadSaveData() {
    try {
      const serialized = this._storage.getItem(this._storageKey);
      if (serialized !== null) {
        const parsed = JSON.parse(serialized);
        const { data, modified } = repairSaveData(parsed);
        if (modified) {
          this.saveData(data);
        }
        return data;
      }
    } catch {
      // Fall through to default save data
    }

    const defaultSave = getDefaultSaveData();
    this.saveData(defaultSave);
    return defaultSave;
  }

  saveData(data) {
    const { data: repaired } = repairSaveData(data);
    try {
      this._storage.setItem(this._storageKey, JSON.stringify(repaired));
      return true;
    } catch {
      return false;
    }
  }
}

export async function fetchSuratData(url = './assets/data_surat.json') {
  try {
    const response = await fetch(url, { cache: 'no-cache' });
    if (!response.ok) return getDefaultSuratData();
    const parsed = await response.json();
    const normalized = normalizeSuratData(parsed);
    return normalized ?? getDefaultSuratData();
  } catch {
    return getDefaultSuratData();
  }
}
