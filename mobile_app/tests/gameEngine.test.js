import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { ChunkAudioPlayer } from '../src/core/audioPlayer.js';
import { FONT_SIZE_MUSHAF_DEFAULT } from '../src/core/constants.js';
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

describe('Synced Juz 30 dataset & audio timings integrity', () => {
  it('loads all 38 surahs and 571 ayat with valid choices', () => {
    const rawSurat = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'data_surat.json'), 'utf-8')
    );
    const sm = new StorageManager({ suratData: rawSurat, storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(123));

    const list = engine.getSurahList();
    const expectedIds = ['1', ...Array.from({ length: 37 }, (_, i) => String(78 + i))];
    expect(list.map((s) => s.id)).toEqual(expectedIds);
    expect(list.reduce((sum, s) => sum + s.ayat_count, 0)).toBe(571);

    for (const item of list) {
      engine.selectSurah(item.id);
      expect(engine.showsAyahMarkers).toBe(true);
      const choices = engine.getCurrentChoices();
      expect(choices).toHaveLength(3);
      expect(new Set(choices).size).toBe(3);
    }
  });

  it('has valid monotonic audio timings and MP3 files for all 1298 chunks', () => {
    const rawSurat = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'data_surat.json'), 'utf-8')
    );
    const rawTimings = JSON.parse(
      fs.readFileSync(path.join(assetsDir, 'audio', 'timings.json'), 'utf-8')
    );

    const sm = new StorageManager({ suratData: rawSurat, storage: createMemoryStorage() });
    const engine = new GameEngine(sm, createSeededRng(7));
    const player = new ChunkAudioPlayer({ timingsData: rawTimings, enabled: true });

    expect(player.reciterName).not.toBe('');
    let totalChecked = 0;

    for (const item of engine.getSurahList()) {
      engine.selectSurah(item.id);
      expect(player.hasSurahAudio(item.id)).toBe(true);
      const mp3File = path.join(assetsDir, 'audio', rawTimings.surahs[item.id].file);
      expect(fs.existsSync(mp3File)).toBe(true);
      expect(fs.statSync(mp3File).size).toBeGreaterThan(10_000);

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

    expect(totalChecked).toBe(1298);
  });
});
