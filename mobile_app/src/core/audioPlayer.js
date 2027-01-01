/**
 * Offline per-chunk and per-ayah Quran audio playback for Mobile Web & Capacitor.
 * Mirrors murojaah_app/core/audio_player.py using a hybrid engine:
 *   1. Sample-accurate Web Audio API (AudioBufferSourceNode) once the active surah decodes.
 *   2. Immediate HTMLAudioElement fallback with 15ms polling + seek-settle protection
 *      so playback starts with zero wait even before decode completes.
 */

import { AUDIO_POLL_INTERVAL_MS, DEFAULT_AUDIO_ENABLED } from './constants.js';

export class ChunkAudioPlayer {
  constructor({
    audioBaseUrl = './assets/audio',
    enabled = DEFAULT_AUDIO_ENABLED,
    timingsData = null,
  } = {}) {
    this.audioBaseUrl = audioBaseUrl.replace(/\/+$/, '');
    this._enabled = Boolean(enabled);
    this._reciterName = '';
    this._surahs = {};
    this._listeners = new Set();

    // Playback state
    this._loadedSurahId = null;
    this._isPlaying = false;
    this._activeRange = null;
    this._playGeneration = 0;

    // Web Audio state (caches only the active surah buffer to keep mobile RAM low)
    this._audioCtx = null;
    this._decodedSurahId = null;
    this._decodedBuffer = null;
    this._decodingSurahId = null;
    this._activeSource = null;

    // HTMLAudioElement fallback state
    this._htmlAudio = null;
    this._htmlMediaReady = false;
    this._htmlActiveStartMs = 0;
    this._htmlActiveEndMs = null;
    this._htmlSeekSettled = false;
    this._htmlPlayStartedAt = 0;
    this._htmlPendingPlay = null;
    this._pollTimer = null;
    this._safetyTimer = null;

    if (timingsData) {
      this.setTimingsData(timingsData);
    }

    this._initHtmlAudio();
  }

  // ------------------------------------------------------------------ init
  _initHtmlAudio() {
    if (typeof Audio === 'undefined') return;
    try {
      const audio = new Audio();
      audio.preload = 'auto';
      audio.playsInline = true;
      audio.addEventListener('loadeddata', () => this._onHtmlMediaReady());
      audio.addEventListener('canplay', () => this._onHtmlMediaReady());
      audio.addEventListener('ended', () => {
        if (this._isPlaying && !this._activeSource) {
          this._finishPlayback(this._playGeneration);
        }
      });
      audio.addEventListener('error', () => {
        if (this._isPlaying && !this._activeSource) {
          this._finishPlayback(this._playGeneration);
        }
      });
      this._htmlAudio = audio;
    } catch {
      this._htmlAudio = null;
    }
  }

  _ensureAudioContext() {
    if (this._audioCtx) return this._audioCtx;
    const AudioCtx =
      typeof window !== 'undefined'
        ? window.AudioContext || window.webkitAudioContext
        : null;
    if (!AudioCtx) return null;
    try {
      this._audioCtx = new AudioCtx();
    } catch {
      this._audioCtx = null;
    }
    return this._audioCtx;
  }

  async init() {
    if (Object.keys(this._surahs).length > 0) return true;
    if (typeof fetch !== 'function') return false;
    try {
      const res = await fetch(`${this.audioBaseUrl}/timings.json`, { cache: 'no-cache' });
      if (!res.ok) return false;
      const raw = await res.json();
      return this.setTimingsData(raw);
    } catch {
      return false;
    }
  }

  setTimingsData(raw) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return false;
    this._reciterName = String(raw.reciter_name ?? '');
    const surahs = raw.surahs;
    if (surahs && typeof surahs === 'object' && !Array.isArray(surahs)) {
      const clean = {};
      for (const [k, v] of Object.entries(surahs)) {
        if (v && typeof v === 'object' && !Array.isArray(v)) {
          clean[String(k)] = v;
        }
      }
      this._surahs = clean;
      return true;
    }
    return false;
  }

  // ------------------------------------------------------------------ events
  onPlaybackChange(listener) {
    this._listeners.add(listener);
    return () => this._listeners.delete(listener);
  }

  _emitPlaybackChange(isPlaying, chunkRange) {
    for (const listener of this._listeners) {
      try {
        listener(isPlaying, chunkRange);
      } catch {
        // Isolate listener failures
      }
    }
  }

  // ------------------------------------------------------------------ metadata
  get reciterName() {
    return this._reciterName;
  }

  get enabled() {
    return this._enabled;
  }

  get isPlaying() {
    return this._isPlaying;
  }

  get activeRange() {
    return this._activeRange;
  }

  setEnabled(enabled) {
    this._enabled = Boolean(enabled);
    if (!this._enabled) {
      this.stop();
    }
  }

  getSurahUrl(surahId) {
    const entry = this._surahs[String(surahId)];
    if (!entry) return null;
    if (entry.bundled === false && typeof entry.audio_url === 'string' && entry.audio_url) {
      return entry.audio_url;
    }
    if (typeof entry.file === 'string' && entry.file) {
      return `${this.audioBaseUrl}/${entry.file}`;
    }
    if (typeof entry.audio_url === 'string' && entry.audio_url) {
      return entry.audio_url;
    }
    return null;
  }

  isBundledSurah(surahId) {
    const entry = this._surahs[String(surahId)];
    return Boolean(entry && entry.bundled !== false && entry.file);
  }

  hasSurahAudio(surahId) {
    const entry = this._surahs[String(surahId)];
    return Boolean(
      entry &&
        Array.isArray(entry.chunks) &&
        entry.chunks.length > 0 &&
        (entry.file || entry.audio_url)
    );
  }

  getChunkTiming(surahId, chunkIndex) {
    const entry = this._surahs[String(surahId)];
    if (!entry) return null;
    const chunks = entry.chunks;
    if (!Array.isArray(chunks) || chunkIndex < 0 || chunkIndex >= chunks.length) {
      return null;
    }
    const pair = chunks[chunkIndex];
    if (!Array.isArray(pair) || pair.length < 2) return null;
    const st = Math.trunc(Number(pair[0]));
    const en = Math.trunc(Number(pair[1]));
    return en > st && st >= 0 ? [st, en] : null;
  }

  getRangeTiming(surahId, startChunk, endChunk) {
    if (startChunk > endChunk) return null;
    const first = this.getChunkTiming(surahId, startChunk);
    const last = this.getChunkTiming(surahId, endChunk);
    if (!first || !last) return null;
    const [st] = first;
    const [, en] = last;
    return en > st && st >= 0 ? [st, en] : null;
  }

  // ------------------------------------------------------------------ preload
  loadSurah(surahId) {
    const sid = String(surahId);
    if (!this.hasSurahAudio(sid)) return false;
    if (this._loadedSurahId === sid) return true;

    this.stop();
    const url = this.getSurahUrl(sid);
    if (!url) return false;

    this._loadedSurahId = sid;
    this._decodedSurahId = null;
    this._decodedBuffer = null;
    this._decodingSurahId = sid;

    // Prepare HTMLAudioElement immediately
    if (this._htmlAudio) {
      this._htmlMediaReady = false;
      this._htmlAudio.crossOrigin = url.startsWith('http') ? 'anonymous' : null;
      this._htmlAudio.src = url;
      this._htmlAudio.load();
    }

    // Background fetch & decode into sample-accurate Web Audio buffer
    this._decodeSurahInBackground(sid, url);
    return true;
  }

  async _decodeSurahInBackground(sid, url) {
    if (typeof fetch !== 'function') return;
    const ctx = this._ensureAudioContext();
    if (!ctx) return;

    try {
      const response = await fetch(url);
      if (!response.ok || this._loadedSurahId !== sid) return;
      const arrayBuffer = await response.arrayBuffer();
      if (this._loadedSurahId !== sid) return;
      const audioBuffer = await ctx.decodeAudioData(arrayBuffer);
      if (this._loadedSurahId !== sid) return;
      this._decodedBuffer = audioBuffer;
      this._decodedSurahId = sid;
    } catch {
      // HTMLAudioElement fallback remains active
    } finally {
      if (this._decodingSurahId === sid) {
        this._decodingSurahId = null;
      }
    }
  }

  // ------------------------------------------------------------------ playback
  playChunk(surahId, chunkIndex) {
    const timing = this.getChunkTiming(surahId, chunkIndex);
    if (!timing) return false;
    return this._startSegment(surahId, timing[0], timing[1], [chunkIndex, chunkIndex]);
  }

  playChunkRange(surahId, startChunk, endChunk) {
    const timing = this.getRangeTiming(surahId, startChunk, endChunk);
    if (!timing) return false;
    return this._startSegment(surahId, timing[0], timing[1], [startChunk, endChunk]);
  }

  playSurah(surahId) {
    const entry = this._surahs[String(surahId)];
    if (!entry || !Array.isArray(entry.chunks) || entry.chunks.length === 0) {
      return false;
    }
    const chunks = entry.chunks;
    const durationMs = Math.trunc(Number(entry.duration_ms || chunks[chunks.length - 1][1]));
    return this._startSegment(surahId, 0, durationMs, [0, chunks.length - 1]);
  }

  _startSegment(surahId, startMs, endMs, chunkRange) {
    if (!this._enabled || !this.hasSurahAudio(surahId)) {
      return false;
    }

    const sid = String(surahId);
    if (this._loadedSurahId !== sid) {
      if (!this.loadSurah(sid)) return false;
    }

    // Stop any previous active source without firing an extra false flicker
    this._stopActiveBackends();
    this._playGeneration += 1;
    const gen = this._playGeneration;

    // Prefer sample-accurate Web Audio API if this surah buffer is decoded
    if (this._decodedSurahId === sid && this._decodedBuffer) {
      const ctx = this._ensureAudioContext();
      if (ctx) {
        return this._playViaWebAudio(ctx, startMs, endMs, chunkRange, gen);
      }
    }

    // Fallback to HTMLAudioElement (immediately available even during decode)
    if (!this._htmlAudio) return false;
    return this._playViaHtmlAudio(startMs, endMs, chunkRange, gen);
  }

  _playViaWebAudio(ctx, startMs, endMs, chunkRange, gen) {
    try {
      if (ctx.state === 'suspended') {
        ctx.resume().catch(() => {});
      }
      const source = ctx.createBufferSource();
      source.buffer = this._decodedBuffer;
      source.connect(ctx.destination);

      const startSec = Math.max(0, startMs / 1000);
      const bufferDuration = this._decodedBuffer.duration;
      const clampedStart = Math.min(startSec, Math.max(0, bufferDuration - 0.05));
      const requestedDuration =
        endMs !== null ? Math.max(0.05, (endMs - startMs) / 1000) : bufferDuration - clampedStart;
      const clampedDuration = Math.min(requestedDuration, Math.max(0.05, bufferDuration - clampedStart));

      this._activeSource = source;
      this._isPlaying = true;
      this._activeRange = chunkRange;
      this._emitPlaybackChange(true, chunkRange);

      source.onended = () => {
        if (this._activeSource === source) {
          this._activeSource = null;
        }
        this._finishPlayback(gen);
      };

      source.start(0, clampedStart, clampedDuration);

      const safetyMs = Math.max(300, Math.round(clampedDuration * 1000) + 1500);
      this._safetyTimer = setTimeout(() => this._finishPlayback(gen), safetyMs);
      return true;
    } catch {
      return false;
    }
  }

  _playViaHtmlAudio(startMs, endMs, chunkRange, gen) {
    const audio = this._htmlAudio;
    if (!audio) return false;

    if (this._htmlMediaReady || audio.readyState >= 2) {
      this._htmlMediaReady = true;
      this._executeHtmlPlay(startMs, endMs, chunkRange, gen);
    } else {
      this._htmlPendingPlay = { startMs, endMs, chunkRange, gen };
      this._isPlaying = true;
      this._activeRange = chunkRange;
      this._emitPlaybackChange(true, chunkRange);
      const isRemote = !this.isBundledSurah(this._loadedSurahId);
      this._safetyTimer = setTimeout(() => this._finishPlayback(gen), isRemote ? 12000 : 3500);
    }
    return true;
  }

  _executeHtmlPlay(startMs, endMs, chunkRange, gen) {
    if (gen !== this._playGeneration || !this._htmlAudio) return;

    this._htmlPendingPlay = null;
    this._htmlActiveStartMs = Math.max(0, Math.trunc(startMs));
    this._htmlActiveEndMs = endMs !== null ? Math.trunc(endMs) : null;
    this._htmlSeekSettled = false;
    this._htmlPlayStartedAt = performance.now();
    this._activeRange = chunkRange;
    this._isPlaying = true;
    this._emitPlaybackChange(true, chunkRange);

    try {
      this._htmlAudio.currentTime = this._htmlActiveStartMs / 1000;
    } catch {
      // Some browsers throw if seeking before metadata fully settles
    }

    const playPromise = this._htmlAudio.play();
    if (playPromise && typeof playPromise.catch === 'function') {
      playPromise.catch(() => {
        this._finishPlayback(gen);
      });
    }

    if (this._htmlActiveEndMs !== null) {
      this._pollTimer = setInterval(() => this._pollHtmlPosition(gen), AUDIO_POLL_INTERVAL_MS);
      const span = Math.max(250, this._htmlActiveEndMs - this._htmlActiveStartMs);
      this._safetyTimer = setTimeout(() => this._finishPlayback(gen), span + 2500);
    }
  }

  _onHtmlMediaReady() {
    this._htmlMediaReady = true;
    if (this._htmlPendingPlay) {
      const { startMs, endMs, chunkRange, gen } = this._htmlPendingPlay;
      this._executeHtmlPlay(startMs, endMs, chunkRange, gen);
    }
  }

  _pollHtmlPosition(gen) {
    if (gen !== this._playGeneration || !this._isPlaying || !this._htmlAudio) return;
    if (this._htmlActiveEndMs === null) return;

    const pos = this._htmlAudio.currentTime * 1000;
    const st = this._htmlActiveStartMs;
    const en = this._htmlActiveEndMs;

    if (!this._htmlSeekSettled) {
      if (pos >= Math.max(0, st - 180) && pos < en) {
        this._htmlSeekSettled = true;
        return;
      }
      const elapsedMs = performance.now() - this._htmlPlayStartedAt;
      if (pos >= en && pos <= en + 450 && elapsedMs >= Math.max(120, (en - st) * 0.55)) {
        this._htmlSeekSettled = true;
      } else {
        return;
      }
    }

    if (pos >= en) {
      this._finishPlayback(gen);
    }
  }

  _stopActiveBackends() {
    if (this._pollTimer !== null) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
    if (this._safetyTimer !== null) {
      clearTimeout(this._safetyTimer);
      this._safetyTimer = null;
    }
    this._htmlPendingPlay = null;
    this._htmlActiveEndMs = null;
    this._htmlSeekSettled = false;

    if (this._activeSource) {
      const src = this._activeSource;
      this._activeSource = null;
      src.onended = null;
      try {
        src.stop();
      } catch {
        // Already stopped
      }
      try {
        src.disconnect();
      } catch {
        // Already disconnected
      }
    }

    if (this._htmlAudio) {
      try {
        this._htmlAudio.pause();
      } catch {
        // Ignore
      }
    }
  }

  _finishPlayback(gen) {
    if (gen !== this._playGeneration) return;
    this._stopActiveBackends();
    const wasPlaying = this._isPlaying;
    this._isPlaying = false;
    this._activeRange = null;
    if (wasPlaying) {
      this._emitPlaybackChange(false, null);
    }
  }

  playWrongSound() {
    if (!this._enabled) return false;
    const ctx = this._ensureAudioContext();
    if (!ctx) return false;
    try {
      if (ctx.state === 'suspended') {
        ctx.resume().catch(() => {});
      }
      const now = ctx.currentTime;
      const filter = ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(1200, now);
      filter.connect(ctx.destination);

      const scheduleTone = (startOffset, duration, startFreq, endFreq, peakGain) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const t0 = now + startOffset;
        const t1 = t0 + duration;

        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(startFreq, t0);
        if (endFreq !== startFreq) {
          osc.frequency.exponentialRampToValueAtTime(endFreq, t1);
        }

        gain.gain.setValueAtTime(0.0001, t0);
        gain.gain.linearRampToValueAtTime(peakGain, t0 + 0.012);
        gain.gain.setValueAtTime(peakGain, Math.max(t0 + 0.012, t1 - 0.04));
        gain.gain.exponentialRampToValueAtTime(0.0001, t1);

        osc.connect(gain);
        gain.connect(filter);
        osc.start(t0);
        osc.stop(t1 + 0.01);
      };

      // Friendly two-tone descending "TE-TOOOT" buzzer
      scheduleTone(0.0, 0.13, 330, 330, 0.22);
      scheduleTone(0.16, 0.28, 220, 190, 0.24);
      return true;
    } catch {
      return false;
    }
  }

  stop() {
    this._playGeneration += 1;
    this._stopActiveBackends();
    const wasPlaying = this._isPlaying;
    this._isPlaying = false;
    this._activeRange = null;
    if (wasPlaying) {
      this._emitPlaybackChange(false, null);
    }
  }
}
