/**
 * Pure-JS quiz state, chunk/ayah tracking, choice shuffling, and scoring.
 * Mirrors murojaah_app/core/game_engine.py so mobile gameplay matches desktop 1:1.
 */

import {
  CHOICES_COUNT,
  FONT_SIZE_MUSHAF_MAX,
  FONT_SIZE_MUSHAF_MIN,
  THEMES,
} from './constants.js';

export function compareSurahIds(a, b) {
  const aIsNum = /^\d+$/.test(a);
  const bIsNum = /^\d+$/.test(b);
  if (aIsNum && bIsNum) {
    return Number(a) - Number(b);
  }
  if (aIsNum) return -1;
  if (bIsNum) return 1;
  return a.localeCompare(b);
}

function sampleUnique(pool, count, rng) {
  const copy = [...pool];
  const n = Math.min(count, copy.length);
  for (let i = 0; i < n; i += 1) {
    const j = i + Math.floor(rng() * (copy.length - i));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy.slice(0, n);
}

function shuffleInPlace(items, rng) {
  for (let i = items.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

export class GameEngine {
  constructor(storageManager, rng = Math.random) {
    this._storage = storageManager;
    this._rng = typeof rng === 'function' ? rng : Math.random;

    this._surahs = storageManager.loadSuratData().surat;
    this._save = storageManager.loadSaveData();

    const sortedIds = Object.keys(this._surahs).sort(compareSurahIds);
    this._currentSurahId = sortedIds[0];
    this._chunks = [];
    this._currentIndex = 0;
    this._wrongCount = 0;
    this._starsThisRound = 0;
    this._cachedChoices = null;
    this._loadChunks();
  }

  // ------------------------------------------------------------------ helpers
  _loadChunks() {
    const ayat = this._surahs[this._currentSurahId].ayat;
    const chunks = [];
    let idx = 0;
    for (let ai = 0; ai < ayat.length; ai += 1) {
      const ayahChunks = ayat[ai];
      for (let ci = 0; ci < ayahChunks.length; ci += 1) {
        chunks.push(
          Object.freeze({
            text: ayahChunks[ci],
            ayah: ai + 1,
            isAyahEnd: ci === ayahChunks.length - 1,
            index: idx,
          })
        );
        idx += 1;
      }
    }
    this._chunks = chunks;
  }

  _persist() {
    this._storage.saveData(this._save);
  }

  // ------------------------------------------------------------------ progress
  get stars() {
    return Number(this._save.stars);
  }

  get completedSurahs() {
    return [...this._save.completed_surahs];
  }

  get currentSurahId() {
    return this._currentSurahId;
  }

  get currentSurahName() {
    return String(this._surahs[this._currentSurahId].nama);
  }

  get currentSurahArabicName() {
    return String(this._surahs[this._currentSurahId].nama_arab ?? '');
  }

  get showsAyahMarkers() {
    return !this._surahs[this._currentSurahId].legacy;
  }

  get totalAyat() {
    return this._surahs[this._currentSurahId].ayat.length;
  }

  get currentChunks() {
    return this._chunks.map((c) => c.text);
  }

  get currentIndex() {
    return this._currentIndex;
  }

  get totalChunks() {
    return this._chunks.length;
  }

  get revealed() {
    return this._chunks.slice(0, this._currentIndex);
  }

  get revealedChunks() {
    return this.revealed.map((c) => c.text);
  }

  get lastRevealedAyahSpan() {
    const rev = this.revealed;
    if (rev.length === 0) return null;
    const targetAyah = rev[rev.length - 1].ayah;
    const matching = rev.filter((c) => c.ayah === targetAyah).map((c) => c.index);
    return matching.length > 0 ? [matching[0], matching[matching.length - 1]] : null;
  }

  get currentAyah() {
    if (this.isCompleted) {
      return this.totalAyat;
    }
    return this._chunks[this._currentIndex].ayah;
  }

  get isCompleted() {
    return this._currentIndex >= this._chunks.length;
  }

  get wrongCount() {
    return this._wrongCount;
  }

  get starsThisRound() {
    return this._starsThisRound;
  }

  getSurahList() {
    const done = new Set(this._save.completed_surahs);
    return Object.keys(this._surahs)
      .sort(compareSurahIds)
      .map((sid) => {
        const entry = this._surahs[sid];
        return {
          id: sid,
          nama: String(entry.nama),
          nama_arab: String(entry.nama_arab ?? ''),
          ayat_count: entry.ayat.length,
          chunk_count: entry.ayat.reduce((sum, a) => sum + a.length, 0),
          completed: done.has(sid),
        };
      });
  }

  // ------------------------------------------------------------------ settings
  get theme() {
    return String(this._save.settings.theme);
  }

  setTheme(theme) {
    if (!(theme in THEMES)) {
      throw new Error(`Unknown theme: ${theme}`);
    }
    this._save.settings.theme = theme;
    this._persist();
  }

  nextTheme() {
    const names = Object.keys(THEMES);
    const next = names[(names.indexOf(this.theme) + 1) % names.length];
    this.setTheme(next);
    return next;
  }

  get fontSize() {
    return Number(this._save.settings.font_size);
  }

  setFontSize(size) {
    const clamped = Math.max(
      FONT_SIZE_MUSHAF_MIN,
      Math.min(FONT_SIZE_MUSHAF_MAX, Math.trunc(Number(size)))
    );
    this._save.settings.font_size = clamped;
    this._persist();
    return clamped;
  }

  get audioEnabled() {
    return Boolean(this._save.settings.audio_enabled);
  }

  setAudioEnabled(enabled) {
    const value = Boolean(enabled);
    this._save.settings.audio_enabled = value;
    this._persist();
    return value;
  }

  toggleAudio() {
    return this.setAudioEnabled(!this.audioEnabled);
  }

  // ------------------------------------------------------------------ flow
  selectSurah(surahId) {
    const key = String(surahId);
    if (!(key in this._surahs)) {
      throw new Error(`Unknown surah ID: ${surahId}`);
    }
    this._currentSurahId = key;
    this._loadChunks();
    this.resetCurrentSurah();
  }

  resetCurrentSurah() {
    this._currentIndex = 0;
    this._wrongCount = 0;
    this._starsThisRound = 0;
    this._cachedChoices = null;
  }

  getCurrentChoices() {
    if (this.isCompleted) return [];
    if (this._cachedChoices !== null) {
      return [...this._cachedChoices];
    }

    const correct = this._chunks[this._currentIndex].text;
    const needed = CHOICES_COUNT - 1;
    const pool = [...new Set(this._chunks.map((c) => c.text).filter((t) => t !== correct))];

    let distractors;
    if (pool.length >= needed) {
      distractors = sampleUnique(pool, needed, this._rng);
    } else {
      distractors = [...pool];
      const used = new Set([...distractors, correct]);
      const fallback = [];
      for (const sid of Object.keys(this._surahs).sort(compareSurahIds)) {
        if (sid === this._currentSurahId) continue;
        for (const ayah of this._surahs[sid].ayat) {
          for (const text of ayah) {
            if (!used.has(text)) {
              used.add(text);
              fallback.push(text);
            }
          }
        }
      }
      const short = needed - distractors.length;
      if (fallback.length > 0 && short > 0) {
        distractors.push(...sampleUnique(fallback, short, this._rng));
      }
    }

    const options = shuffleInPlace([correct, ...distractors], this._rng);
    this._cachedChoices = options;
    return [...options];
  }

  submitAnswer(selected) {
    if (this.isCompleted) {
      return {
        correct: false,
        stars: this.stars,
        completed: true,
        chunk: selected,
        chunk_index: null,
        ayah_completed: false,
      };
    }

    const target = this._chunks[this._currentIndex];
    if (selected === target.text) {
      this._save.stars = this.stars + 1;
      this._starsThisRound += 1;
      this._currentIndex += 1;
      if (this.isCompleted && !this._save.completed_surahs.includes(this._currentSurahId)) {
        this._save.completed_surahs.push(this._currentSurahId);
      }
      this._persist();
      this._cachedChoices = null;
      return {
        correct: true,
        stars: this.stars,
        completed: this.isCompleted,
        chunk: selected,
        chunk_index: target.index,
        ayah_completed: target.isAyahEnd,
      };
    }

    this._wrongCount += 1;
    return {
      correct: false,
      stars: this.stars,
      completed: false,
      chunk: selected,
      chunk_index: target.index,
      ayah_completed: false,
    };
  }
}
