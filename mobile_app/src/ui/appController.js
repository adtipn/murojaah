/**
 * Main mobile UI controller: header, surah picker, play board, and completion screen.
 * Mirrors murojaah_app/ui/main_window.py while keeping desktop UI completely untouched.
 */

import {
  AUDIO_OFF_LABEL,
  AUDIO_ON_LABEL,
  CHOICE_FONT_RATIO,
  CHOICES_COUNT,
  CHOOSE_OTHER_SURAH_LABEL,
  COMPLETION_MESSAGE,
  CORRECT_PAUSE_MS,
  FONT_SIZE_MUSHAF_MAX,
  FONT_SIZE_MUSHAF_MIN,
  FONT_SIZE_STEP,
  HINT_AUDIO_LABEL,
  HINT_AUDIO_PLAYING,
  HINT_CORRECT,
  HINT_DEFAULT,
  HINT_RATE_LIMITED,
  HINT_WRONG,
  LISTEN_AYAH_LABEL,
  LISTEN_SURAH_LABEL,
  REPEAT_LABEL,
  RESTART_SURAH_LABEL,
  RESUME_LABEL,
  SHAKE_DURATION_MS,
  STOP_AUDIO_LABEL,
  THEMES,
  WRONG_DISABLE_MS,
} from '../core/constants.js';
import { formatJuzLabel } from '../core/gameEngine.js';
import { MushafView } from './mushafView.js';

export const PAGE_PICK = 'pick';
export const PAGE_PLAY = 'play';
export const PAGE_DONE = 'done';

export class AppController {
  constructor({ engine, audioPlayer, onThemeChange = null }) {
    this.engine = engine;
    this.audioPlayer = audioPlayer;
    this._onThemeChange = typeof onThemeChange === 'function' ? onThemeChange : null;

    this._currentPage = PAGE_PICK;
    this._pickFilter = 'all';
    this._pickJuz = null;
    this._resumeSurahId = null;
    this._isTransitioning = false;
    this._playingChunkRange = null;
    this._isPlayingFullSurah = false;

    this._nextTurnTimer = null;
    this._hintTimer = null;
    this._cooldownTimer = null;
    this._cooldownDeadline = 0;
    this._choiceRecoverTimers = new Map();
    this._choiceShakeTimers = new Map();

    this._bindDom();
    this._createChoiceButtons();

    this._mushafView = new MushafView(this.dom.mushafDisplay, {
      onChunkClick: (chunkIndex) => this._onMushafChunkClicked(chunkIndex),
    });

    this.audioPlayer.setEnabled(this.engine.audioEnabled);
    this.audioPlayer.onPlaybackChange((isPlaying, chunkRange) =>
      this._onPlaybackChanged(isPlaying, chunkRange)
    );

    this._bindEvents();
    this._applyTheme();
    this._applyFontSize();
    this._syncAudioControls();
    this._updateStarBadge(this.engine.stars);
    this._rebuildSurahGrid();
    this._showPage(PAGE_PICK);
  }

  // ------------------------------------------------------------------ DOM lookup
  _bindDom() {
    const q = (id) => document.getElementById(id);
    this.dom = {
      metaThemeColor: document.querySelector('meta[name="theme-color"]'),
      audioToggleBtn: q('audio-toggle-btn'),
      themeBtn: q('theme-btn'),
      starBadge: q('star-badge'),

      pagePick: q('page-pick'),
      pickSubtitle: q('pick-subtitle'),
      searchInput: q('search-input'),
      searchClearBtn: q('search-clear-btn'),
      juzFilter: q('juz-filter'),
      filterButtons: {
        all: q('filter-all'),
        todo: q('filter-todo'),
        done: q('filter-done'),
      },
      resumeBanner: q('resume-banner'),
      resumeSurahTitle: q('resume-surah-title'),
      resumeMeta: q('resume-meta'),
      resumeRestartBtn: q('resume-restart-btn'),
      resumeContinueBtn: q('resume-continue-btn'),
      pickGrid: q('pick-grid'),

      pagePlay: q('page-play'),
      backBtn: q('back-btn'),
      surahTitle: q('surah-title'),
      surahArabic: q('surah-arabic-title'),
      surahTag: q('surah-tag'),
      listenBtn: q('listen-btn'),
      hintAudioBtn: q('hint-audio-btn'),
      fontMinusBtn: q('font-minus-btn'),
      fontPlusBtn: q('font-plus-btn'),
      progressTrack: q('surah-progress-track'),
      progressFill: q('surah-progress-fill'),
      ayahInfo: q('ayah-info'),
      mushafDisplay: q('mushaf-display'),
      hintLabel: q('hint-label'),
      choicesRow: q('choices-row'),
      choiceButtons: [],

      pageDone: q('page-done'),
      doneTitle: q('done-title'),
      doneSubtitle: q('done-subtitle'),
      statStars: q('stat-stars'),
      statWrong: q('stat-wrong'),
      listenSurahBtn: q('listen-surah-btn'),
      repeatBtn: q('repeat-btn'),
      chooseSurahBtn: q('choose-surah-btn'),
    };

    this.dom.doneTitle.textContent = COMPLETION_MESSAGE;
    this.dom.repeatBtn.textContent = REPEAT_LABEL;
    this.dom.chooseSurahBtn.textContent = CHOOSE_OTHER_SURAH_LABEL;
    this.dom.listenBtn.textContent = LISTEN_AYAH_LABEL;
    this.dom.hintAudioBtn.textContent = HINT_AUDIO_LABEL;
    this.dom.listenSurahBtn.textContent = LISTEN_SURAH_LABEL;
    if (this.dom.resumeContinueBtn) {
      this.dom.resumeContinueBtn.textContent = RESUME_LABEL;
    }
    if (this.dom.resumeRestartBtn) {
      this.dom.resumeRestartBtn.textContent = RESTART_SURAH_LABEL;
    }
    if (this.dom.juzFilter) {
      this.dom.juzFilter.replaceChildren();
      const allOpt = document.createElement('option');
      allOpt.value = 'all';
      allOpt.textContent = 'Semua Juz';
      this.dom.juzFilter.appendChild(allOpt);
      for (let juzNum = 1; juzNum <= 30; juzNum += 1) {
        const opt = document.createElement('option');
        opt.value = String(juzNum);
        opt.textContent = `Juz ${juzNum}`;
        this.dom.juzFilter.appendChild(opt);
      }
    }
  }

  _createChoiceButtons() {
    this.dom.choicesRow.replaceChildren();
    this.dom.choiceButtons = [];
    for (let i = 0; i < CHOICES_COUNT; i += 1) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'choice-btn';
      btn.dir = 'rtl';
      btn.lang = 'ar';
      btn.dataset.answerState = 'default';
      btn.addEventListener('click', () => this._onChoiceClicked(btn));
      this.dom.choicesRow.appendChild(btn);
      this.dom.choiceButtons.push(btn);
    }
  }

  _bindEvents() {
    this.dom.audioToggleBtn.addEventListener('click', () => this._onAudioToggleClicked());
    this.dom.themeBtn.addEventListener('click', () => this._onThemeClicked());

    this.dom.searchInput.addEventListener('input', () => {
      this._syncSearchClear();
      this._rebuildSurahGrid();
    });
    this.dom.searchClearBtn.addEventListener('click', () => {
      this.dom.searchInput.value = '';
      this._syncSearchClear();
      this._rebuildSurahGrid();
      this.dom.searchInput.focus();
    });

    for (const [key, btn] of Object.entries(this.dom.filterButtons)) {
      btn.addEventListener('click', () => this._setPickFilter(key));
    }

    if (this.dom.juzFilter) {
      this.dom.juzFilter.addEventListener('change', () => {
        const val = this.dom.juzFilter.value;
        const parsed = Number.parseInt(val, 10);
        this._pickJuz = Number.isInteger(parsed) && parsed >= 1 && parsed <= 30 ? parsed : null;
        this._rebuildSurahGrid();
      });
    }

    this.dom.backBtn.addEventListener('click', () => this.goToPicker());
    this.dom.listenBtn.addEventListener('click', () => this._onListenClicked());
    this.dom.hintAudioBtn.addEventListener('click', () => this._onHintAudioClicked());
    this.dom.fontMinusBtn.addEventListener('click', () => this._changeFontSize(-FONT_SIZE_STEP));
    this.dom.fontPlusBtn.addEventListener('click', () => this._changeFontSize(FONT_SIZE_STEP));

    this.dom.listenSurahBtn.addEventListener('click', () => this._onListenSurahClicked());
    this.dom.repeatBtn.addEventListener('click', () =>
      this.startSurah(this.engine.currentSurahId, { resume: false })
    );
    this.dom.chooseSurahBtn.addEventListener('click', () => this.goToPicker());

    if (this.dom.resumeContinueBtn) {
      this.dom.resumeContinueBtn.addEventListener('click', () => {
        if (this._resumeSurahId !== null) {
          this.startSurah(this._resumeSurahId, { resume: true });
        }
      });
    }
    if (this.dom.resumeRestartBtn) {
      this.dom.resumeRestartBtn.addEventListener('click', () => {
        if (this._resumeSurahId !== null) {
          this.startSurah(this._resumeSurahId, { resume: false });
        }
      });
    }
  }

  _syncSearchClear() {
    this.dom.searchClearBtn.hidden = this.dom.searchInput.value.length === 0;
  }

  _setPillContent(btn, fullLabel) {
    const spaceIdx = fullLabel.indexOf(' ');
    const iconText = spaceIdx > 0 ? fullLabel.slice(0, spaceIdx) : fullLabel;
    const labelText = spaceIdx > 0 ? fullLabel.slice(spaceIdx + 1) : '';
    const icon = document.createElement('span');
    icon.className = 'pill-icon';
    icon.setAttribute('aria-hidden', 'true');
    icon.textContent = iconText;
    const text = document.createElement('span');
    text.className = 'pill-text';
    text.textContent = labelText;
    btn.replaceChildren(icon, text);
    btn.title = fullLabel;
    btn.setAttribute('aria-label', fullLabel);
  }

  // ------------------------------------------------------------------ theme / font
  _applyTheme() {
    const themeKey = this.engine.theme;
    const palette = THEMES[themeKey] ?? THEMES.mint;
    document.documentElement.dataset.theme = themeKey;
    this._setPillContent(this.dom.themeBtn, `🎨 ${palette.label}`);
    if (this.dom.metaThemeColor) {
      this.dom.metaThemeColor.setAttribute('content', palette.status_bar ?? '#FFFFFF');
    }
    if (this._onThemeChange) {
      this._onThemeChange(themeKey, palette);
    }
    this._syncAudioControls();
    if (this._currentPage === PAGE_PLAY) {
      this._renderMushaf({ scrollToBottom: false });
    }
  }

  _onThemeClicked() {
    this.engine.nextTheme();
    this._applyTheme();
  }

  _applyFontSize() {
    const size = this.engine.fontSize;
    const choicePx = Math.round(size * CHOICE_FONT_RATIO);
    this._mushafView.setPixelSize(size);
    document.documentElement.style.setProperty('--mushaf-font-size', `${size}px`);
    document.documentElement.style.setProperty('--choice-font-size', `${choicePx}px`);
    this.dom.fontMinusBtn.disabled = size <= FONT_SIZE_MUSHAF_MIN;
    this.dom.fontPlusBtn.disabled = size >= FONT_SIZE_MUSHAF_MAX;
    if (this._currentPage === PAGE_PLAY) {
      this._renderMushaf({ scrollToBottom: true });
    }
  }

  _changeFontSize(step) {
    this.engine.setFontSize(this.engine.fontSize + step);
    this._applyFontSize();
  }

  _updateStarBadge(stars) {
    this.dom.starBadge.textContent = `⭐ ${Math.trunc(Number(stars))}`;
  }

  // ------------------------------------------------------------------ audio
  _canPlayCurrentSurah() {
    return (
      this.engine.audioEnabled &&
      this.audioPlayer.hasSurahAudio(this.engine.currentSurahId)
    );
  }

  _syncAudioControls() {
    const audioOn = this.engine.audioEnabled;
    this._setPillContent(
      this.dom.audioToggleBtn,
      audioOn ? AUDIO_ON_LABEL : AUDIO_OFF_LABEL
    );
    this.dom.audioToggleBtn.dataset.audioOn = audioOn ? 'true' : 'false';
    this.dom.audioToggleBtn.setAttribute('aria-pressed', audioOn ? 'true' : 'false');

    const canPlay = this._canPlayCurrentSurah();
    this.dom.listenBtn.disabled = !canPlay;
    this.dom.listenBtn.dataset.playing =
      canPlay && this.audioPlayer.isPlaying ? 'true' : 'false';

    this.dom.hintAudioBtn.disabled = !canPlay || this.engine.isCompleted;

    this.dom.listenSurahBtn.disabled = !canPlay;
    this.dom.listenSurahBtn.textContent =
      this._isPlayingFullSurah && this.audioPlayer.isPlaying
        ? STOP_AUDIO_LABEL
        : LISTEN_SURAH_LABEL;
  }

  _onAudioToggleClicked() {
    const enabled = this.engine.toggleAudio();
    this.audioPlayer.setEnabled(enabled);
    this._syncAudioControls();
    if (this._currentPage === PAGE_PLAY) {
      this._renderMushaf({ scrollToBottom: false });
    }
  }

  _onListenClicked() {
    if (!this._canPlayCurrentSurah()) return;
    this._isPlayingFullSurah = false;
    const sid = this.engine.currentSurahId;
    const span = this.engine.lastRevealedAyahSpan;
    if (span !== null) {
      this.audioPlayer.playChunkRange(sid, span[0], span[1]);
    } else {
      this.audioPlayer.playChunk(sid, 0);
    }
  }

  _onHintAudioClicked() {
    if (!this._canPlayCurrentSurah() || this.engine.isCompleted) return;
    this._isPlayingFullSurah = false;
    const played = this.audioPlayer.playChunk(
      this.engine.currentSurahId,
      this.engine.currentIndex
    );
    if (played) {
      this._setTemporaryHint(HINT_AUDIO_PLAYING, 2200);
    }
  }

  _onMushafChunkClicked(chunkIndex) {
    if (!this._canPlayCurrentSurah()) return;
    this._isPlayingFullSurah = false;
    this.audioPlayer.playChunk(this.engine.currentSurahId, chunkIndex);
  }

  _onListenSurahClicked() {
    if (!this._canPlayCurrentSurah()) return;
    if (this._isPlayingFullSurah && this.audioPlayer.isPlaying) {
      this.audioPlayer.stop();
      return;
    }
    this._isPlayingFullSurah = true;
    this.audioPlayer.playSurah(this.engine.currentSurahId);
  }

  _onPlaybackChanged(isPlaying, chunkRange) {
    this._playingChunkRange = isPlaying ? chunkRange : null;
    if (!isPlaying) {
      this._isPlayingFullSurah = false;
    }
    this._syncAudioControls();
    if (this._currentPage === PAGE_PLAY) {
      this._renderMushaf({ scrollToBottom: false });
    }
  }

  // ------------------------------------------------------------------ navigation
  _showPage(page) {
    this._currentPage = page;
    this.dom.pagePick.hidden = page !== PAGE_PICK;
    this.dom.pagePlay.hidden = page !== PAGE_PLAY;
    this.dom.pageDone.hidden = page !== PAGE_DONE;
  }

  handleBackNavigation() {
    if (this._currentPage === PAGE_PLAY || this._currentPage === PAGE_DONE) {
      this.goToPicker();
      return true;
    }
    return false;
  }

  _setPickFilter(filterKey) {
    this._pickFilter = filterKey;
    for (const [key, btn] of Object.entries(this.dom.filterButtons)) {
      const checked = key === filterKey;
      btn.classList.toggle('is-checked', checked);
      btn.setAttribute('aria-pressed', checked ? 'true' : 'false');
    }
    this._rebuildSurahGrid();
  }

  _updateResumeBanner() {
    if (!this.dom.resumeBanner) return;
    const info = this.engine.getResumeInfo();
    if (!info) {
      this._resumeSurahId = null;
      this.dom.resumeBanner.hidden = true;
      return;
    }
    this._resumeSurahId = info.surah_id;
    const arabic = info.nama_arab ? ` · ${info.nama_arab}` : '';
    this.dom.resumeSurahTitle.textContent = `Surat ${info.surah_id}: ${info.nama}${arabic}`;
    this.dom.resumeMeta.textContent =
      `Terakhir di Ayat ${info.current_ayah} / ${info.total_ayat} · ` +
      `${info.chunk_index}/${info.total_chunks} potongan`;
    this.dom.resumeBanner.hidden = false;
  }

  _rebuildSurahGrid() {
    this._updateResumeBanner();
    const allSurahs = this.engine.getSurahList();
    const doneCount = allSurahs.filter((s) => s.completed).length;
    this.dom.pickSubtitle.textContent =
      `${doneCount} / ${allSurahs.length} surat selesai 🌟 · ` +
      'Ketuk kartu surat untuk mulai murojaah';

    const query = this.dom.searchInput.value.trim().toLowerCase();
    const filtered = allSurahs.filter((s) => {
      if (this._pickJuz !== null && !(s.juz ?? []).includes(this._pickJuz)) return false;
      if (this._pickFilter === 'done' && !s.completed) return false;
      if (this._pickFilter === 'todo' && s.completed) return false;
      if (query) {
        const juzTokens = (s.juz ?? []).map((j) => `juz ${j}`).join(' ');
        const haystack = `${s.id} ${s.nama} ${s.nama_arab} ${juzTokens}`.toLowerCase();
        if (!haystack.includes(query)) return false;
      }
      return true;
    });

    const frag = document.createDocumentFragment();
    if (filtered.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'empty-search-label';
      empty.textContent = 'Surat tidak ditemukan. Coba kata kunci lain ya.';
      frag.appendChild(empty);
      this.dom.pickGrid.replaceChildren(frag);
      return;
    }

    for (const surah of filtered) {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'surah-card';
      card.dataset.surahId = surah.id;
      const inProgress = Number(surah.progress_chunks) > 0;
      card.dataset.completed = surah.completed ? 'true' : 'false';
      card.dataset.inProgress = inProgress ? 'true' : 'false';

      const topRow = document.createElement('div');
      topRow.className = 'surah-card-top';

      const num = document.createElement('span');
      num.className = 'surah-number';
      num.textContent = surah.id;
      topRow.appendChild(num);

      if (inProgress) {
        const prog = document.createElement('span');
        prog.className = 'surah-progress-badge';
        prog.textContent = `▶ Ayat ${surah.progress_ayah}/${surah.ayat_count}`;
        topRow.appendChild(prog);
      } else if (surah.completed) {
        const done = document.createElement('span');
        done.className = 'surah-done';
        done.textContent = '🌟 Selesai';
        topRow.appendChild(done);
      }

      const arabic = document.createElement('span');
      arabic.className = 'surah-arabic';
      arabic.dir = 'rtl';
      arabic.lang = 'ar';
      arabic.textContent = surah.nama_arab || surah.nama;

      const latin = document.createElement('span');
      latin.className = 'surah-latin';
      latin.textContent = surah.nama;

      const meta = document.createElement('span');
      meta.className = 'surah-meta';
      const juzText = formatJuzLabel(surah.juz);
      meta.textContent = juzText ? `${surah.ayat_count} ayat · ${juzText}` : `${surah.ayat_count} ayat`;

      card.append(topRow, arabic, latin, meta);
      card.addEventListener('click', () => this.startSurah(surah.id));
      frag.appendChild(card);
    }

    this.dom.pickGrid.replaceChildren(frag);
  }

  goToPicker() {
    this._cancelPendingTransitions();
    this.audioPlayer.stop();
    this._rebuildSurahGrid();
    this._showPage(PAGE_PICK);
    this._syncAudioControls();
  }

  startSurah(surahId, { resume = true } = {}) {
    this._cancelPendingTransitions();
    this.audioPlayer.stop();
    const resumed = this.engine.selectSurah(surahId, { resume });
    this.audioPlayer.loadSurah(surahId);
    this._showPage(PAGE_PLAY);
    this._refreshPlay({ resumed });
  }

  // ------------------------------------------------------------------ gameplay
  _clearChoiceTimers(btn) {
    const recover = this._choiceRecoverTimers.get(btn);
    if (recover !== undefined) {
      clearTimeout(recover);
      this._choiceRecoverTimers.delete(btn);
    }
    const shake = this._choiceShakeTimers.get(btn);
    if (shake !== undefined) {
      clearTimeout(shake);
      this._choiceShakeTimers.delete(btn);
    }
  }

  _resetChoiceButton(btn) {
    this._clearChoiceTimers(btn);
    btn.classList.remove('is-shaking');
    btn.dataset.answerState = 'default';
    btn.disabled = false;
  }

  _showChoiceCorrect(btn) {
    this._clearChoiceTimers(btn);
    btn.classList.remove('is-shaking');
    btn.dataset.answerState = 'correct';
  }

  _showChoiceWrong(btn, disableMs = WRONG_DISABLE_MS) {
    this._clearChoiceTimers(btn);
    btn.dataset.answerState = 'wrong';
    btn.disabled = true;
    btn.classList.remove('is-shaking');
    void btn.offsetWidth;
    btn.classList.add('is-shaking');

    const shakeTimer = setTimeout(() => {
      btn.classList.remove('is-shaking');
      this._choiceShakeTimers.delete(btn);
    }, SHAKE_DURATION_MS);
    this._choiceShakeTimers.set(btn, shakeTimer);

    const recoverTimer = setTimeout(() => {
      btn.dataset.answerState = 'default';
      btn.disabled = false;
      this._choiceRecoverTimers.delete(btn);
    }, Math.max(0, Math.trunc(disableMs)));
    this._choiceRecoverTimers.set(btn, recoverTimer);
  }

  _showChoiceCooldown(btn, disableMs = WRONG_DISABLE_MS) {
    this._clearChoiceTimers(btn);
    btn.classList.remove('is-shaking');
    btn.dataset.answerState = 'cooldown';
    btn.disabled = true;

    const recoverTimer = setTimeout(() => {
      btn.dataset.answerState = 'default';
      btn.disabled = false;
      this._choiceRecoverTimers.delete(btn);
    }, Math.max(0, Math.trunc(disableMs)));
    this._choiceRecoverTimers.set(btn, recoverTimer);
  }

  _clearCooldownHint() {
    if (this._cooldownTimer !== null) {
      clearInterval(this._cooldownTimer);
      this._cooldownTimer = null;
    }
    this._cooldownDeadline = 0;
    if (this.dom.hintLabel) {
      this.dom.hintLabel.dataset.state = 'default';
    }
  }

  _startRateLimitCountdown(cooldownMs) {
    if (this._hintTimer !== null) {
      clearTimeout(this._hintTimer);
      this._hintTimer = null;
    }
    this._clearCooldownHint();
    this._cooldownDeadline = Date.now() + Math.max(0, Math.trunc(cooldownMs));
    this.dom.hintLabel.dataset.state = 'rate-limited';

    const updateText = () => {
      const remainingMs = this._cooldownDeadline - Date.now();
      if (remainingMs <= 0) {
        this._clearCooldownHint();
        this.dom.hintLabel.textContent = HINT_DEFAULT;
        return;
      }
      const seconds = Math.max(1, Math.ceil(remainingMs / 1000));
      this.dom.hintLabel.textContent = HINT_RATE_LIMITED.replace('{seconds}', String(seconds));
    };

    updateText();
    this._cooldownTimer = setInterval(updateText, 200);
  }

  _setTemporaryHint(message, durationMs) {
    this._clearCooldownHint();
    if (this._hintTimer !== null) {
      clearTimeout(this._hintTimer);
    }
    this.dom.hintLabel.textContent = message;
    this._hintTimer = setTimeout(() => {
      this._hintTimer = null;
      this.dom.hintLabel.textContent = HINT_DEFAULT;
    }, durationMs);
  }

  _cancelPendingTransitions() {
    if (this._nextTurnTimer !== null) {
      clearTimeout(this._nextTurnTimer);
      this._nextTurnTimer = null;
    }
    if (this._hintTimer !== null) {
      clearTimeout(this._hintTimer);
      this._hintTimer = null;
    }
    this._clearCooldownHint();
    this._isTransitioning = false;
    for (const btn of this.dom.choiceButtons) {
      this._resetChoiceButton(btn);
    }
  }

  _renderMushaf({ scrollToBottom = true } = {}) {
    this._mushafView.renderAyat({
      revealed: this.engine.revealed,
      currentAyah: this.engine.currentAyah,
      completed: this.engine.isCompleted,
      showMarkers: this.engine.showsAyahMarkers,
      playingRange: this._playingChunkRange,
      clickableChunks: this._canPlayCurrentSurah(),
      scrollToBottom,
    });
  }

  _refreshPlay({ resumed = false } = {}) {
    const eng = this.engine;
    this._updateStarBadge(eng.stars);
    this.dom.surahTitle.textContent = eng.currentSurahName;
    this.dom.surahArabic.textContent = eng.currentSurahArabicName;
    const juzText = formatJuzLabel(eng.currentSurahJuz);
    const tagParts = [`Surat ${eng.currentSurahId}`];
    if (juzText) tagParts.push(juzText);
    tagParts.push(`${eng.totalAyat} ayat`);
    this.dom.surahTag.textContent = tagParts.join(' · ');

    const maxChunks = Math.max(1, eng.totalChunks);
    const pct = Math.min(100, Math.round((eng.currentIndex / maxChunks) * 100));
    this.dom.progressTrack.setAttribute('aria-valuemax', String(maxChunks));
    this.dom.progressTrack.setAttribute('aria-valuenow', String(eng.currentIndex));
    this.dom.progressFill.style.width = `${pct}%`;

    this.dom.ayahInfo.textContent =
      `Ayat ${eng.currentAyah} / ${eng.totalAyat} · ` +
      `${eng.currentIndex}/${eng.totalChunks} potongan`;

    this._syncAudioControls();
    this._renderMushaf({ scrollToBottom: true });

    if (eng.isCompleted) {
      this._showCompletion();
      return;
    }

    this.dom.hintLabel.textContent = resumed
      ? `Melanjutkan dari Ayat ${eng.currentAyah} — pilih lanjutan ayatnya 👇`
      : HINT_DEFAULT;
    const choices = eng.getCurrentChoices();
    this.dom.choiceButtons.forEach((btn, idx) => {
      this._resetChoiceButton(btn);
      if (idx < choices.length) {
        btn.textContent = choices[idx];
        btn.hidden = false;
      } else {
        btn.textContent = '';
        btn.hidden = true;
      }
    });
  }

  _showCompletion() {
    const eng = this.engine;
    const strong = document.createElement('strong');
    strong.textContent = eng.currentSurahName;
    this.dom.doneSubtitle.replaceChildren(
      document.createTextNode('MasyaAllah, kamu hebat! Surat '),
      strong,
      document.createTextNode(` (${eng.totalAyat} ayat) sudah selesai.`)
    );
    this.dom.statStars.textContent = `+${eng.starsThisRound} ⭐`;
    this.dom.statWrong.textContent = String(eng.wrongCount);
    this._showPage(PAGE_DONE);
    this._syncAudioControls();
  }

  _onChoiceClicked(clickedBtn) {
    if (this._isTransitioning || clickedBtn.disabled) return;

    const result = this.engine.submitAnswer(clickedBtn.textContent);
    if (result.correct) {
      this._isTransitioning = true;
      this._clearCooldownHint();
      if (this._hintTimer !== null) {
        clearTimeout(this._hintTimer);
        this._hintTimer = null;
      }
      for (const btn of this.dom.choiceButtons) {
        if (btn !== clickedBtn) {
          this._resetChoiceButton(btn);
        }
        btn.disabled = true;
      }
      this._showChoiceCorrect(clickedBtn);
      this._updateStarBadge(result.stars);
      this.dom.hintLabel.textContent = HINT_CORRECT;

      if (result.chunk_index !== null && this._canPlayCurrentSurah()) {
        this._isPlayingFullSurah = false;
        this.audioPlayer.playChunk(this.engine.currentSurahId, result.chunk_index);
      }

      this._nextTurnTimer = setTimeout(() => {
        this._nextTurnTimer = null;
        this._isTransitioning = false;
        this._refreshPlay();
      }, CORRECT_PAUSE_MS);
    } else {
      if (typeof this.audioPlayer.playWrongSound === 'function') {
        this.audioPlayer.playWrongSound();
      }
      const cooldownMs = Number(result.cooldown_ms ?? WRONG_DISABLE_MS);
      this._showChoiceWrong(clickedBtn, cooldownMs);
      for (const btn of this.dom.choiceButtons) {
        if (btn !== clickedBtn) {
          this._showChoiceCooldown(btn, cooldownMs);
        }
      }
      if (result.rate_limited) {
        this._startRateLimitCountdown(cooldownMs);
      } else {
        this._setTemporaryHint(HINT_WRONG, 1200);
      }
    }
  }
}
