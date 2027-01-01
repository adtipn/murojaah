import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { ChunkAudioPlayer } from '../src/core/audioPlayer.js';
import {
  FONT_SIZE_MUSHAF_DEFAULT,
  RATE_LIMIT_COOLDOWN_MS,
  RATE_LIMIT_MAX_COOLDOWN_MS,
  RATE_LIMIT_STEP_MS,
  WRONG_DISABLE_MS,
} from '../src/core/constants.js';
import { GameEngine } from '../src/core/gameEngine.js';
import { normalizeSuratData, repairSaveData, StorageManager } from '../src/data/storageManager.js';
import { toArabicDigits } from '../src/ui/mushafView.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const mobileRoot = path.resolve(__dirname, '..');
const assetsDir = path.join(mobileRoot, 'public', 'assets');

function createSeededRng(seed = 42) {
  let state = seed >>> 0;
  return () => {
    state = (1664525 * state + 1013904223) >>> 0;
    return state / 0x100000000;
  };
}

function createMemoryStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

describe('StorageManager & schema repair', () => {
  it('recreates defaults when storage is empty or corrupt', () => {
    const storage = createMemoryStorage();
    const sm = new StorageManager({ storage });
    const save = sm.loadSaveData();
    expect(save.stars).toBe(0);
    expect(save.settings.font_size).toBe(FONT_SIZE_MUSHAF_DEFAULT);
    expect(save.settings.audio_enabled).toBe(true);

    storage.setItem('murojaah_ceria_save_v1', '{corrupt json');
    const repaired = sm.loadSaveData();
    expect(repaired.completed_surahs).toEqual([]);
    expect(repaired.settings.theme).toBe('mint');
  });

  it('migrates old multi-profile save structure', () => {
    const { data, modified } = repairSaveData({
      players: { Abang: { stars: 5, completed_surahs: ['1'] } },
      last_active_player: 'Abang',
    });
    expect(modified).toBe(true);
    expect(data.stars).toBe(5);
    expect(data.completed_surahs).toEqual(['1']);
  });

  it('supports legacy flat chunks format', () => {
    const normalized = normalizeSuratData({
      surat: { '1': { nama: 'X', chunks: ['a', 'b', 'c', 'd'] } },
    });
    const engine = new GameEngine(new StorageManager({ suratData: normalized }));
    expect(engine.totalChunks).toBe(4);
    expect(engine.showsAyahMarkers).toBe(false);
  });
});

describe('GameEngine parity with desktop', () => {
  it('tracks ayah boundaries, scoring, choices, and persisted settings', () => {
    const sm = new StorageManager({ storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(42));
    engine.selectSurah('1');
    expect(engine.totalAyat).toBe(7);
    expect(engine.totalChunks).toBe(20);

    for (let idx = 0; idx < engine.totalChunks; idx += 1) {
      const choices = engine.getCurrentChoices();
      const expected = engine.currentChunks[idx];
      expect(choices).toHaveLength(3);
      expect(new Set(choices).size).toBe(3);
      expect(choices).toContain(expected);

      const wrong = choices.find((c) => c !== expected);
      const before = engine.stars;
      expect(engine.submitAnswer(wrong).correct).toBe(false);
      expect(engine.stars).toBe(before);
      expect(engine.currentIndex).toBe(idx);

      const res = engine.submitAnswer(expected);
      expect(res.correct).toBe(true);
      expect(engine.stars).toBe(before + 1);

      if (idx === 2) {
        const last = engine.revealed[engine.revealed.length - 1];
        expect(last.isAyahEnd).toBe(true);
        expect(last.ayah).toBe(1);
        expect(engine.currentAyah).toBe(2);
      }
    }

    expect(engine.isCompleted).toBe(true);
    expect(engine.completedSurahs).toEqual(['1']);
    expect(engine.wrongCount).toBe(20);
    expect(engine.starsThisRound).toBe(20);

    expect(engine.nextTheme()).toBe('langit');
    expect(engine.setFontSize(999)).toBe(44);
    expect(engine.audioEnabled).toBe(true);
    expect(engine.toggleAudio()).toBe(false);

    const saved = sm.loadSaveData();
    expect(saved.settings).toEqual({
      theme: 'langit',
      font_size: 44,
      audio_enabled: false,
    });
    expect(saved.stars).toBe(20);
    expect(toArabicDigits(12)).toBe('١٢');
  });
});

describe('Synced full Quran (Juz 1–30) dataset & audio timings integrity', () => {
  it('loads all 114 surahs and 6236 ayat across Juz 1–30 with valid choices', () => {
    const rawSurat = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'data_surat.json'), 'utf-8')
    );
    const sm = new StorageManager({ suratData: rawSurat, storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(123));

    const list = engine.getSurahList();
    const expectedIds = Array.from({ length: 114 }, (_, i) => String(i + 1));
    expect(list.map((s) => s.id)).toEqual(expectedIds);
    expect(list.reduce((sum, s) => sum + s.ayat_count, 0)).toBe(6236);

    const coveredJuz = new Set();
    for (const item of list) {
      expect(item.juz.length).toBeGreaterThan(0);
      item.juz.forEach((j) => coveredJuz.add(j));
      engine.selectSurah(item.id);
      expect(engine.showsAyahMarkers).toBe(true);
      const choices = engine.getCurrentChoices();
      expect(choices).toHaveLength(3);
      expect(new Set(choices).size).toBe(3);
    }
    expect(coveredJuz.size).toBe(30);
    expect(list.find((s) => s.id === '2').juz).toEqual([1, 2, 3]);
  });

  it('has valid monotonic audio timings for all 33772 chunks and bundled/on-demand audio sources', () => {
    const rawSurat = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'data_surat.json'), 'utf-8')
    );
    const rawTimings = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'audio', 'timings.json'), 'utf-8')
    );

    const bundledIds = new Set(['1', ...Array.from({ length: 37 }, (_, i) => String(78 + i))]);
    const sm = new StorageManager({ suratData: rawSurat, storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(7));
    const player = new ChunkAudioPlayer({ timingsData: rawTimings, enabled: true });

    expect(player.reciterName).not.toBe('');
    let totalChecked = 0;

    for (const item of engine.getSurahList()) {
      engine.selectSurah(item.id);
      expect(player.hasSurahAudio(item.id)).toBe(true);
      if (bundledIds.has(item.id)) {
        expect(player.isBundledSurah(item.id)).toBe(true);
        const mp3File = path.join(assetsDir, 'audio', rawTimings.surahs[item.id].file);
        expect(fs.existsSync(mp3File)).toBe(true);
        expect(fs.statSync(mp3File).size).toBeGreaterThan(10_000);
      } else {
        expect(player.isBundledSurah(item.id)).toBe(false);
        expect(player.getSurahUrl(item.id)).toMatch(/^https:\/\//);
      }

      let prevStart = -1;
      for (let ci = 0; ci < engine.totalChunks; ci += 1) {
        const timing = player.getChunkTiming(item.id, ci);
        expect(timing).not.toBeNull();
        const [st, en] = timing;
        expect(st).toBeGreaterThanOrEqual(0);
        expect(en).toBeGreaterThan(st);
        expect(st).toBeGreaterThanOrEqual(prevStart);
        prevStart = st;
        totalChecked += 1;
      }
    }

    expect(totalChecked).toBe(33772);
  });
});

describe('Resume murojaah persistence & repair', () => {
  it('saves mid-surah progress, resumes after reload, restarts, and clears on completion', () => {
    const storage = createMemoryStorage();
    const sm1 = new StorageManager({ storage });
    const eng1 = new GameEngine(sm1, createSeededRng(11));
    expect(eng1.getResumeInfo()).toBeNull();

    // Answer first 3 chunks of Al-Fatihah (ayah 1 done, now on ayah 2)
    expect(eng1.selectSurah('1')).toBe(false);
    for (let idx = 0; idx < 3; idx += 1) {
      expect(eng1.submitAnswer(eng1.currentChunks[idx]).correct).toBe(true);
    }
    expect(eng1.currentIndex).toBe(3);
    expect(eng1.currentAyah).toBe(2);

    // Simulate closing and reopening the app
    const sm2 = new StorageManager({ storage });
    const eng2 = new GameEngine(sm2, createSeededRng(11));
    const info = eng2.getResumeInfo();
    expect(info).not.toBeNull();
    expect(info.surah_id).toBe('1');
    expect(info.chunk_index).toBe(3);
    expect(info.current_ayah).toBe(2);
    expect(info.total_ayat).toBe(7);

    const listEntry = eng2.getSurahList().find((s) => s.id === '1');
    expect(listEntry.progress_chunks).toBe(3);
    expect(listEntry.progress_ayah).toBe(2);

    // Selecting surah resumes at chunk 3 (ayah 2)
    expect(eng2.selectSurah('1')).toBe(true);
    expect(eng2.currentIndex).toBe(3);
    expect(eng2.currentAyah).toBe(2);
    expect(eng2.revealed).toHaveLength(3);

    // Selecting with resume: false restarts from chunk 0 and clears saved progress
    expect(eng2.selectSurah('1', { resume: false })).toBe(false);
    expect(eng2.currentIndex).toBe(0);
    expect(eng2.getResumeInfo()).toBeNull();

    // Play Al-Ikhlas partially then finish it -> progress cleared on completion
    eng2.selectSurah('112');
    eng2.submitAnswer(eng2.currentChunks[0]);
    expect(eng2.getSavedProgress('112')).toBe(1);
    for (let idx = 1; idx < eng2.totalChunks; idx += 1) {
      eng2.submitAnswer(eng2.currentChunks[idx]);
    }
    expect(eng2.isCompleted).toBe(true);
    expect(eng2.getSavedProgress('112')).toBe(0);
    expect(eng2.getResumeInfo()).toBeNull();
  });

  it('repairs invalid surah_progress and dangling last_surah_id', () => {
    const { data, modified } = repairSaveData({
      stars: 4,
      completed_surahs: [],
      surah_progress: { '1': -1, '112': 2, bad: 'x', flag: true },
      last_surah_id: '999',
    });
    expect(modified).toBe(true);
    expect(data.surah_progress).toEqual({ '112': 2 });
    expect(data.last_surah_id).toBeNull();
  });
});

describe('Anti-guess rate limiter & wrong-answer buzzer parity', () => {
  it('locks briefly on 1st wrong, escalates cooldown on consecutive wrongs, and resets on correct', () => {
    let now = 1000;
    const sm = new StorageManager({ storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(9), () => now);
    engine.selectSurah('112');

    const choices = engine.getCurrentChoices();
    const expected = engine.currentChunks[0];
    const wrongs = choices.filter((c) => c !== expected);

    // 1st wrong tap -> standard 500ms anti-mash lock
    const r1 = engine.submitAnswer(wrongs[0]);
    expect(r1.correct).toBe(false);
    expect(r1.wrong_streak).toBe(1);
    expect(r1.rate_limited).toBe(false);
    expect(r1.cooldown_ms).toBe(WRONG_DISABLE_MS);

    // 2nd consecutive wrong tap -> rate-limited cooldown
    now += 600;
    const r2 = engine.submitAnswer(wrongs[1]);
    expect(r2.correct).toBe(false);
    expect(r2.wrong_streak).toBe(2);
    expect(r2.rate_limited).toBe(true);
    expect(r2.cooldown_ms).toBe(RATE_LIMIT_COOLDOWN_MS);

    // 3rd consecutive wrong tap -> escalated cooldown
    now += 600;
    const r3 = engine.submitAnswer(wrongs[0]);
    expect(r3.rate_limited).toBe(true);
    expect(r3.cooldown_ms).toBe(
      Math.min(RATE_LIMIT_MAX_COOLDOWN_MS, RATE_LIMIT_COOLDOWN_MS + RATE_LIMIT_STEP_MS)
    );

    // Correct answer resets wrongStreak
    const rc = engine.submitAnswer(expected);
    expect(rc.correct).toBe(true);
    expect(rc.wrong_streak).toBe(0);
    expect(rc.rate_limited).toBe(false);
    expect(engine.wrongStreak).toBe(0);

    // After window expires, next chunk single wrong tap is not rate-limited
    now += 10_000;
    const nextChoices = engine.getCurrentChoices();
    const nextExpected = engine.currentChunks[1];
    const nextWrong = nextChoices.find((c) => c !== nextExpected);
    const r4 = engine.submitAnswer(nextWrong);
    expect(r4.rate_limited).toBe(false);
    expect(r4.cooldown_ms).toBe(WRONG_DISABLE_MS);
  });

  it('respects muted state in ChunkAudioPlayer.playWrongSound()', () => {
    const player = new ChunkAudioPlayer({ enabled: false });
    expect(player.playWrongSound()).toBe(false);
    player.setEnabled(true);
    // In Node test environment without Web Audio API, gracefully returns false without throwing
    expect(player.playWrongSound()).toBe(false);
  });
});
