# System Map — Murojaah Ceria

Dokumen ini memetakan arsitektur lengkap **Murojaah Ceria** di seluruh platform (**Desktop PyQt5**, **Mobile Web PWA**, dan **Android APK via Capacitor**), mencakup struktur modul, paritas desktop–mobile, alur data, siklus permainan, subsistem audio offline, kontrak skema JSON, serta pipeline sinkronisasi aset dan build.

---

## 1. Peta Arsitektur Tingkat Tinggi

Seluruh platform berbagi **satu sumber kebenaran aset (*single source of truth*)** yang berada di `murojaah_app/assets/` dan memiliki paritas logika 1:1 antara implementasi Python dan JavaScript.

```mermaid
flowchart TB
    subgraph EXT["Sumber Eksternal (Hanya Saat Pembuatan Aset)"]
        QAPI["Quran.com API v4 (Daftar Kata per Ayat)"]
        QCDN["QuranCDN API (MP3 & Segment Timing Reciter ID 7)"]
    end

    subgraph ASSET_PIPE["Pipeline Aset Offline"]
        DL["scripts/download_audio.py"]
        SSOT["murojaah_app/assets/ (Single Source of Truth)"]
        SYNC["mobile_app/scripts/sync-assets.mjs"]
    end

    subgraph DESKTOP["Aplikasi Desktop (Python / PyQt5)"]
        D_UI["ui/main_window.py & custom_widgets.py & styles.py"]
        D_CORE["core/game_engine.py & audio_player.py & constants.py"]
        D_DATA["data/file_manager.py & templates.py"]
        D_SAVE["save_data.json (Atomic File Write)"]
    end

    subgraph MOBILE["Aplikasi Mobile (Vanilla ESM + Vite)"]
        M_PUB["mobile_app/public/assets/"]
        M_UI["src/ui/appController.js & mushafView.js & styles.css"]
        M_CORE["src/core/gameEngine.js & audioPlayer.js & constants.js"]
        M_DATA["src/data/storageManager.js & templates.js"]
        M_SAVE["localStorage (murojaah_ceria_save_v1)"]
    end

    subgraph DIST["Target Distribusi Mobile"]
        PWA["Mobile Web / PWA (public/sw.js + manifest.webmanifest)"]
        APK["Android APK (Capacitor 7 + Gradle / GitHub Actions)"]
    end

    QAPI --> DL
    QCDN --> DL
    DL --> SSOT

    SSOT --> D_DATA
    SSOT --> D_CORE
    D_UI --> D_CORE
    D_CORE --> D_DATA
    D_DATA <--> D_SAVE

    SSOT --> SYNC
    SYNC --> M_PUB
    M_PUB --> M_DATA
    M_PUB --> M_CORE
    M_UI --> M_CORE
    M_CORE --> M_DATA
    M_DATA <--> M_SAVE

    M_UI --> PWA
    M_UI --> APK
```

### Prinsip Desain Utama
- **100% Offline saat Runtime**: Semua teks surat (38 surat, 571 ayat, 1.298 potongan), font Arab (`Amiri`), dan audio murattal (38 berkas MP3 + `timings.json`) dibundel secara lokal. Internet hanya dibutuhkan saat menjalankan `scripts/download_audio.py` untuk mengunduh/menyelaraskan ulang audio.
- **Isolasi Desktop & Mobile**: Perubahan di `mobile_app/` tidak menyentuh `murojaah_app/`. Aset disalin satu arah dari `murojaah_app/assets/` ke `mobile_app/public/assets/` melalui `sync-assets.mjs`.
- **Single-Player per Perangkat**: Satu perangkat merepresentasikan satu progres anak (total bintang, daftar surat selesai, tema, ukuran font, dan status audio).

---

## 2. Peta Repositori & Modul

```text
murojaah/
├── README.md                                  # Dokumentasi utama proyek
├── SYSTEM_MAP.md                              # Peta arsitektur sistem (dokumen ini)
├── requirements.txt                           # Dependensi Python (PyQt5, pytest)
├── .github/workflows/build-android-apk.yml    # CI GitHub Actions untuk build APK otomatis
├── scripts/
│   └── download_audio.py                      # Pengunduh MP3 & pembentuk timings.json
├── tests/
│   └── test_murojaah.py                       # Unit & offscreen UI tests (pytest + PyQt5)
├── murojaah_app/                              # ===== VERSI DESKTOP (PyQt5) =====
│   ├── main.py                                # Entry point Qt, High-DPI, font & dependency wiring
│   ├── core/
│   │   ├── constants.py                       # Tema warna, tipografi, timing animasi, label UI
│   │   ├── game_engine.py                     # State kuis, Chunk, distraktor, skor, pengaturan
│   │   └── audio_player.py                    # Pemutar potongan MP3 via QtMultimedia (QMediaPlayer)
│   ├── data/
│   │   ├── file_manager.py                    # CRUD JSON atomik, validasi/repair, path PyInstaller
│   │   └── templates.py                       # Data bawaan (4 surat inti & default save)
│   ├── ui/
│   │   ├── main_window.py                     # Jendela utama (Header + QStackedWidget 3 halaman)
│   │   ├── custom_widgets.py                  # AnimatedChoiceButton, MushafDisplay, StarBadge, SurahCard
│   │   └── styles.py                          # Generator QSS dinamis berbasis tema
│   └── assets/                                # ===== SINGLE SOURCE OF TRUTH ASET =====
│       ├── data_surat.json                    # 38 surat (Al-Fatihah + Juz 30), 571 ayat, 1.298 chunk
│       ├── save_data.json                     # Progres & preferensi lokal versi desktop
│       ├── fonts/                             # Amiri-Regular.ttf, Amiri-Bold.ttf, OFL.txt
│       └── audio/
│           ├── timings.json                   # Metadata qari & pemetaan [start_ms, end_ms] per chunk
│           └── surah/*.mp3                    # 38 berkas MP3 murattal (~50,69 MB total)
└── mobile_app/                                # ===== VERSI MOBILE (PWA + CAPACITOR ANDROID) =====
    ├── README.md                              # Panduan dev, PWA, dan build Android APK
    ├── package.json                           # Skrip npm (sync:assets, dev, build, test, cap:*)
    ├── vite.config.js                         # Konfigurasi bundler Vite & Vitest
    ├── capacitor.config.json                  # Konfigurasi Capacitor (appId: id.murojaah.ceria)
    ├── index.html                             # Kerangka DOM 3 halaman + deklarasi @font-face Amiri
    ├── scripts/
    │   └── sync-assets.mjs                    # Sinkronisasi inkremental murojaah_app/assets -> public/assets
    ├── public/
    │   ├── manifest.webmanifest               # Metadata instalasi PWA (standalone, portrait-primary)
    │   ├── sw.js                              # Service Worker cache offline (shell + lazy audio)
    │   ├── icons/                             # Ikon aplikasi (icon.svg, icon-192.png, icon-512.png)
    │   └── assets/                            # Hasil sinkronisasi dari murojaah_app/assets/
    ├── src/
    │   ├── main.js                            # Entry point mobile, Capacitor StatusBar/BackButton, SW
    │   ├── core/
    │   │   ├── constants.js                   # Cerminan 1:1 constants.py
    │   │   ├── gameEngine.js                  # Cerminan 1:1 game_engine.py
    │   │   └── audioPlayer.js                 # Pemutar hybrid (Web Audio API + HTMLAudioElement)
    │   ├── data/
    │   │   ├── storageManager.js              # Persistensi localStorage (+ MemoryStorage) & repair
    │   │   └── templates.js                   # Cerminan 1:1 templates.py
    │   └── ui/
    │       ├── appController.js               # Pengendali 3 halaman & event DOM (cerminan main_window.py)
    │       ├── mushafView.js                  # Renderer papan Mushaf RTL & penanda ayat ﴿١﴾
    │       └── styles.css                     # Desain responsif sentuh + CSS variables 2 tema
    ├── tests/
    │   └── gameEngine.test.js                 # Unit & integritas dataset/timings tests (Vitest)
    └── android/                               # Proyek native Android hasil Capacitor (minSdk 23, targetSdk 35)
        └── app/src/main/java/id/murojaah/ceria/MainActivity.java
```

---

## 3. Matriks Paritas Desktop ↔ Mobile

Setiap lapisan pada versi mobile dirancang untuk mencerminkan tanggung jawab modul desktop secara 1:1 agar perilaku permainan dan skema datanya selalu konsisten.

| Lapisan | Desktop (`murojaah_app/`) | Mobile (`mobile_app/`) | Catatan Perbedaan Platform |
| :--- | :--- | :--- | :--- |
| **Entry Point** | `main.py` | `src/main.js` + `index.html` | Desktop mengaktifkan High-DPI Qt & memuat font via `QFontDatabase`; Mobile mendaftarkan `sw.js` (PWA) atau listener `StatusBar` & `backButton` (Capacitor). |
| **Konstanta & Tema** | `core/constants.py` | `src/core/constants.js` | Identik: 2 tema (`mint`, `langit`), ukuran font `24–44px` (step `2px`, default `32px`), rasio tombol pilihan `0.78`, `3` pilihan, jeda benar `400ms`, penalti salah `500ms`, getar `360ms` / `10px`, serta rate limiter anti-tebak (ambang `2` salah beruntun / `3` dalam `4s`, cooldown `2500–5000ms`). |
| **Mesin Permainan** | `core/game_engine.py` (`GameEngine`, `Chunk`) | `src/core/gameEngine.js` (`GameEngine`) | Algoritma pengurutan ID surat, pembuatan 3 pilihan unik (dengan fallback lintas surat), penjejakan batas ayat, skor bintang (+1 benar, 0 pengurangan salah), serta pelacakan `wrong_streak` & rate limiter anti-tebak identik. |
| **Pemutar Audio** | `core/audio_player.py` (`ChunkAudioPlayer`) | `src/core/audioPlayer.js` (`ChunkAudioPlayer`) | Desktop: `QMediaPlayer` + polling `15ms`, plus efek bunyi salah `"TE-TOOOT"` offline via WAV sintetis (`QSoundEffect`). Mobile: Hybrid `AudioBufferSourceNode` (Web Audio API presisi sampel setelah decode latar) + fallback instan `HTMLAudioElement` (`15ms` polling), plus bunyi salah `"TE-TOOOT"` sintetis via Web Audio API. |
| **Persistensi & Validasi** | `data/file_manager.py` (`FileManager`) | `src/data/storageManager.js` (`StorageManager`) | Desktop: tulis atomik ke `save_data.json` + dukungan path PyInstaller. Mobile: `localStorage` (`murojaah_ceria_save_v1`) dengan fallback `MemoryStorage` + `fetchSuratData()`. |
| **Data Bawaan** | `data/templates.py` | `src/data/templates.js` | Keduanya memuat 4 surat cadangan (`1`, `112`, `113`, `114`) dan `DEFAULT_SAVE_DATA` yang sama bila aset utama hilang/rusak. |
| **Kontroler UI Utama** | `ui/main_window.py` (`MainWindow`) | `src/ui/appController.js` (`AppController`) | Sama-sama mengelola 3 tampilan (`pick`, `play`, `done`), pencarian live, filter (`all`/`todo`/`done`), tombol `🔊 Dengar`, `🎧 Bantu`, `A−`/`A+`, dan `🔊 Dengar Surat`. |
| **Tampilan Mushaf & Widget** | `ui/custom_widgets.py` (`MushafDisplay`, `AnimatedChoiceButton`, `SurahCard`, `StarBadge`) | `src/ui/mushafView.js` (`MushafView`) + helper DOM di `appController.js` | Sama-sama merender teks Arab RTL dengan penanda ayat berornamen `﴿١﴾` (`\uFD3F`…`\uFD3E`), highlight ayat aktif, highlight chunk yang sedang diputar, dan klik/ketuk chunk untuk memutar ulang. |
| **Styling** | `ui/styles.py` (`build_stylesheet`) | `src/ui/styles.css` | Desktop menggunakan QSS dinamis; Mobile menggunakan CSS custom properties melalui atribut `html[data-theme]`. |
| **Pengujian** | `tests/test_murojaah.py` (`pytest`) | `tests/gameEngine.test.js` (`vitest`) | Keduanya memverifikasi migrasi data lama, logika kuis, integritas 38 surat / 571 ayat, dan validitas monotonik seluruh 1.298 timing audio + keberadaan MP3. |

---

## 4. Arsitektur Lapisan & Dependensi Internal

Aplikasi mengikuti arsitektur berlapis satu arah (**UI → Core → Data → Storage/Assets**). Lapisan `core` tidak bergantung pada lapisan `ui`.

```mermaid
flowchart LR
    subgraph UI["Lapisan UI"]
        MW["MainWindow / AppController"]
        MV["MushafDisplay / MushafView"]
        ST["styles.py / styles.css"]
    end

    subgraph CORE["Lapisan Core"]
        GE["GameEngine"]
        AP["ChunkAudioPlayer"]
        CN["Constants & Themes"]
    end

    subgraph DATA["Lapisan Data"]
        FM["FileManager / StorageManager"]
        TP["Templates (Fallback Defaults)"]
    end

    subgraph RES["Aset & Penyimpanan"]
        SJ["data_surat.json"]
        TJ["timings.json & surah/*.mp3"]
        SV["save_data.json / localStorage"]
    end

    MW --> MV
    MW --> ST
    MW --> GE
    MW --> AP
    MW --> CN
    MV --> CN
    ST --> CN

    GE --> CN
    GE --> FM
    AP --> CN
    AP --> TJ

    FM --> CN
    FM --> TP
    FM --> SJ
    FM <--> SV
```

---

## 5. Mesin Status Navigasi UI (State Machine)

Baik `QStackedWidget` di Desktop (`PAGE_PICK = 0`, `PAGE_PLAY = 1`, `PAGE_DONE = 2`) maupun elemen `<section>` di Mobile (`pick`, `play`, `done`) berbagi transisi halaman yang sama:

```mermaid
stateDiagram-v2
    [*] --> PAGE_PICK: Startup (muat data_surat, save_data, timings)

    state PAGE_PICK {
        [*] --> GridSurat
        GridSurat --> GridSurat: Cari nama/nomor atau Filter (Semua / Belum / Selesai)
    }

    state PAGE_PLAY {
        [*] --> MenungguJawaban
        MenungguJawaban --> FeedbackSalah: Klik pilihan salah (bunyi TE-TOOOT, getar 360ms, kunci semua tombol 500ms atau cooldown 2.5-5s jika menebak berulang)
        FeedbackSalah --> MenungguJawaban: Timer pulih selesai
        MenungguJawaban --> TransisiBenar: Klik pilihan benar (+1 bintang, putar audio chunk)
        TransisiBenar --> MenungguJawaban: Setelah 400ms (masih ada chunk tersisa)
        MenungguJawaban --> MenungguJawaban: Klik Dengar / Bantu / Potongan di Mushaf / A- A+
    }

    state PAGE_DONE {
        [*] --> RingkasanSelesai
        RingkasanSelesai --> RingkasanSelesai: Dengar Surat Utuh / Berhenti
    }

    PAGE_PICK --> PAGE_PLAY: Pilih kartu surat (start_surah)
    PAGE_PLAY --> PAGE_DONE: Chunk terakhir benar (is_completed == true)
    PAGE_PLAY --> PAGE_PICK: Klik tombol Kembali Surat atau Android Back
    PAGE_DONE --> PAGE_PLAY: Klik Ulangi (start_surah)
    PAGE_DONE --> PAGE_PICK: Klik Pilih Surat Lain atau Android Back
    PAGE_PICK --> [*]: Tutup jendela (Desktop) / Android Back (exitApp)
```

> **Catatan Header Global**: Di ketiga halaman, bar header selalu aktif untuk mengganti status suara (`🔊 Suara` / `🔇 Senyap`), mengganti tema (`🎨 Mint & Krem` / `🎨 Langit Ungu`), dan menampilkan total bintang kumulatif (`⭐ N`). Perubahan preferensi langsung disimpan.

---

## 6. Alur Interaksi Gameplay & Audio

Diagram urutan berikut menggambarkan interaksi pengguna saat memainkan satu sesi surat, termasuk sinkronisasi highlight Mushaf dengan pemutar audio offline.

```mermaid
sequenceDiagram
    actor User as Pengguna
    participant UI as MainWindow / AppController
    participant Engine as GameEngine
    participant Storage as FileManager / StorageManager
    participant Audio as ChunkAudioPlayer
    participant Mushaf as MushafDisplay / MushafView

    User->>UI: Pilih surat (mis. Al-Ikhlas "112")
    UI->>Audio: stop() lalu loadSurah("112")
    Note right of Audio: Desktop setMedia(112.mp3) | Mobile preload HTMLAudio + decode Web Audio di latar
    UI->>Engine: selectSurah("112")
    UI->>Engine: getCurrentChoices()
    Engine-->>UI: 3 pilihan acak (1 benar + 2 distraktor unik)
    UI->>Mushaf: renderAyat(revealed=[])

    opt Minta Petunjuk Suara
        User->>UI: Klik "🎧 Bantu"
        UI->>Audio: playChunk("112", currentIndex)
        Audio-->>UI: playback_changed(true, [idx, idx])
    end

    alt Jawaban Salah
        User->>UI: Klik tombol pilihan salah
        UI->>Engine: submitAnswer(selected)
        Engine-->>UI: {correct: false, stars: tetap, rate_limited, cooldown_ms}
        UI->>Audio: playWrongSound() (bunyi "TE-TOOOT" jika suara aktif)
        UI->>UI: Getar tombol salah 360ms, kunci semua tombol selama cooldown_ms + hitung mundur bila rate_limited
    else Jawaban Benar
        User->>UI: Klik tombol pilihan benar
        UI->>Engine: submitAnswer(selected)
        Engine->>Storage: saveData(stars + 1, completed_surahs jika selesai)
        Engine-->>UI: {correct: true, chunk_index, ayah_completed, completed}
        UI->>UI: Kunci tombol pilihan, ubah warna hijau, perbarui StarBadge
        UI->>Audio: playChunk("112", chunk_index)
        Audio-->>UI: playback_changed(true, [chunk_index, chunk_index])
        UI->>Mushaf: renderAyat(playingRange=[chunk_index, chunk_index])
        Note over UI: Jeda 400ms (CORRECT_PAUSE_MS)
        UI->>UI: _refreshPlay() memuat 3 pilihan berikutnya atau masuk PAGE_DONE
        Audio-->>UI: playback_changed(false, null) saat melewati end_ms
        UI->>Mushaf: Hapus highlight pemutaran
    end

    opt Dengar Ulang
        User->>UI: Klik "🔊 Dengar" atau ketuk potongan di Mushaf
        UI->>Audio: playChunkRange(lastRevealedAyahSpan) atau playChunk(idx)
    end
```

### Logika Pembuatan Pilihan (`get_current_choices`)
1. Pilihan di-cache pada `self._cached_choices` sampai pengguna menjawab benar (sehingga klik salah tidak mengacak ulang posisi tombol).
2. Mengambil **2 distraktor unik** dari potongan lain dalam surat yang sama (`pool`).
3. Jika jumlah potongan unik di surat saat ini kurang dari 2 (misalnya data custom yang sangat pendek), secara otomatis mengambil fallback dari potongan unik di surat lain.
4. Mengacak urutan 3 opsi menggunakan `rng` yang dapat diinjeksi (mendukung pengujian deterministik).

---

## 7. Subsistem Audio Offline & Penyelarasan Timestamp

### A. Pipeline Pembangkitan Aset (`scripts/download_audio.py`)
Skrip ini berjalan secara paralel (`ThreadPoolExecutor(max_workers=6)`) untuk seluruh surat dalam `murojaah_app/assets/data_surat.json`:
1. Mengunduh metadata audio dan segmen kata qari **Mishary Rashid Al-Afasy** (`reciter_id = 7`, `style = Murattal`) dari `api.qurancdn.com`.
2. Mengunduh berkas MP3 surat ke `murojaah_app/assets/audio/surah/{surah_id}.mp3` (melewati unduhan jika ukuran berkas lokal sudah cocok). Total aset terbundel: **38 MP3 (50,69 MB)**.
3. Mengambil token kata per ayat dari `api.quran.com/api/v4/verses/by_chapter/{surah_id}`.
4. Menormalkan teks Arab (`_norm_arabic`: menyamakan Alef Wasla/Hamzah, menghapus harakat, tatweel, tanda waqaf) untuk menyelaraskan setiap potongan di `data_surat.json` secara deterministik ke rentang indeks kata 1-based `(start_word, end_word)`.
5. Mengonversi rentang kata menjadi `[start_ms, end_ms]`, dengan penjagaan ekor akhir ayat (`clamp` terhadap `next_ayah_start`) agar suara tidak bocor ke awal ayat berikutnya.
6. Menulis hasilnya ke `murojaah_app/assets/audio/timings.json` (total **1.298 rentang chunk**).

### B. Strategi Pemutaran Presisi di Runtime

| Aspek | Desktop (`murojaah_app/core/audio_player.py`) | Mobile (`mobile_app/src/core/audioPlayer.js`) |
| :--- | :--- | :--- |
| **Mesin Utama** | `PyQt5.QtMultimedia.QMediaPlayer` | **Hybrid**: Web Audio API (`AudioBufferSourceNode`) untuk presisi tingkat sampel setelah decode latar per surat aktif. |
| **Mesin Cadangan / Instan** | Degradasi aman (*no-op*) bila `QtMultimedia` atau MP3 tidak tersedia. | `HTMLAudioElement` (`preload="auto"`, `playsInline=true`) langsung aktif sebelum proses `decodeAudioData` selesai. |
| **Penghentian Segmen** | `setNotifyInterval(15ms)` + pemeriksaan `positionChanged >= end_ms`. | Web Audio: parameter `duration` pada `source.start(0, offset, duration)`. HTMLAudio: `setInterval(..., 15ms)`. |
| **Perlindungan Seek & Stale Event** | `_seek_settled` mengabaikan posisi pra-seek yang basi; `_play_generation` mencegah callback lama menghentikan pemutaran baru; `_safety_timer` mencegah state macet. | Mekanisme `_htmlSeekSettled`, `_playGeneration`, dan `_safetyTimer` identik dengan versi desktop. |
| **Manajemen Memori** | Menjaga 1 pipeline media tetap hangat (*pause*, bukan unload) per surat aktif. | Hanya menyimpan 1 `AudioBuffer` terdekode untuk surat aktif agar penggunaan RAM ponsel tetap rendah. |

---

## 8. Kontrak Data & Skema Penyimpanan

### 8.1 `data_surat.json` (Dataset Surat)
Lokasi sumber: `murojaah_app/assets/data_surat.json` (38 surat: `1` Al-Fatihah + `78–114` Juz 30; 571 ayat; 1.298 potongan; setiap potongan berisi 1–3 kata).

```json
{
  "surat": {
    "112": {
      "nama": "Al-Ikhlas",
      "nama_arab": "الإخلاص",
      "ayat": [
        ["قُلْ هُوَ", "اللَّهُ أَحَدٌ"],
        ["اللَّهُ الصَّمَدُ"],
        ["لَمْ يَلِدْ", "وَلَمْ يُولَدْ"],
        ["وَلَمْ يَكُنْ", "لَهُ كُفُوًا", "أَحَدٌ"]
      ]
    }
  }
}
```
- **Kompatibilitas Legacy**: Jika sebuah entri memakai field datar `"chunks": [...]` tanpa `"ayat"`, loader menormalisasinya menjadi `ayat: [chunks]` dengan flag `legacy: true` sehingga penanda nomor ayat `﴿١﴾` otomatis disembunyikan.
- **Pemulihan Otomatis**: Jika berkas hilang atau JSON rusak, aplikasi jatuh kembali ke 4 surat default di `templates.py` / `templates.js` (`1`, `112`, `113`, `114`).

### 8.2 `timings.json` (Pemetaan Waktu Audio)
Lokasi sumber: `murojaah_app/assets/audio/timings.json`.

```json
{
  "reciter_id": 7,
  "reciter_name": "Mishary Rashid Al-Afasy",
  "style": "Murattal",
  "surahs": {
    "1": {
      "file": "surah/1.mp3",
      "duration_ms": 46490,
      "chunks": [
        [0, 1409],
        [1409, 2502]
      ]
    }
  }
}
```
- Indeks array `chunks[i]` berkorespondensi 1:1 dengan indeks datar `Chunk.index` pada `GameEngine`.

### 8.3 `save_data.json` / `localStorage["murojaah_ceria_save_v1"]`

```json
{
  "stars": 24,
  "completed_surahs": ["1", "112"],
  "settings": {
    "theme": "mint",
    "font_size": 32,
    "audio_enabled": true
  }
}
```

#### Aturan Validasi, Repair & Migrasi
- **Migrasi Multi-Profil Lama**: Jika ditemukan struktur lama `{ "players": { ... }, "last_active_player": "..." }` tanpa field `stars`, loader otomatis memigrasikan `stars` dan `completed_surahs` dari profil aktif terakhir ke format single-player.
- **Sanitasi Nilai**: `stars >= 0`, `completed_surahs` unik bertipe string, `theme` ∈ `{ "mint", "langit" }`, `font_size` di-clamp ke rentang `[24, 44]`, dan `audio_enabled` bertipe boolean.
- **Keamanan Penulisan Desktop (`FileManager`)**:
  - Menulis atomik melalui berkas sementara di direktori yang sama + `fsync()` + `os.replace()` untuk mencegah korupsi data saat aplikasi mati mendadak.
  - Resolusi path sadar PyInstaller (`sys.frozen`): aset baca-saja dari `sys._MEIPASS`, sedangkan `save_data.json` diarahkan ke `<folder_exe>/assets/save_data.json` jika bisa ditulisi, atau fallback ke `~/.murojaah_ceria/save_data.json`.
- **Keamanan Penulisan Mobile (`StorageManager`)**:
  - Memeriksa ketersediaan `localStorage` dengan probe tulis/hapus; jika gagal (mis. mode privat ketat atau lingkungan Node/test), otomatis jatuh ke `MemoryStorage`.

---

## 9. Pipeline Sinkronisasi Aset, PWA & Build Android

```mermaid
flowchart LR
    SRC["murojaah_app/assets/ (data_surat.json, fonts, audio)"] --> SYNC["npm run sync:assets (sync-assets.mjs)"]
    SYNC --> PUB["mobile_app/public/assets/"]
    PUB --> DEV["npm run dev (Vite Dev Server :5173)"]
    PUB --> BUILD["npm run build (Vite -> dist/)"]

    BUILD --> PWA_OUT["Deploy Web Statis (PWA)"]
    PWA_OUT --> SW_SHELL["sw.js: murojaah-shell-v1 (Cache-First + Refresh Latar)"]
    PWA_OUT --> SW_AUDIO["sw.js: murojaah-audio-v1 (Lazy Cache-First per MP3)"]

    BUILD --> CAP["npx cap sync android (Salin dist/ ke Android)"]
    CAP --> GRADLE["./gradlew assembleDebug (JDK 21 + Android SDK 35)"]
    GRADLE --> APK_OUT["MurojaahCeria-debug.apk (Lokal / GitHub Actions)"]
```

### Detail Konfigurasi Mobile & CI/CD
- **Identitas Android**: `applicationId = "id.murojaah.ceria"`, `minSdkVersion = 23` (Android 6.0+), `compileSdkVersion = 35`, `targetSdkVersion = 35`, `MainActivity` mewarisi `com.getcapacitor.BridgeActivity`.
- **Plugin Capacitor Terpasang**: `@capacitor/core`, `@capacitor/android`, `@capacitor/app` (penanganan tombol Back perangkat keras), dan `@capacitor/status-bar` (sinkronisasi warna status bar dengan tema).
- **Strategi Service Worker (`public/sw.js`)**:
  - Dinonaktifkan otomatis di dalam APK native (`Capacitor.isNativePlatform() === true`) karena aset sudah disajikan lokal oleh WebView Capacitor.
  - Di browser PWA, berkas shell + `data_surat.json` + `timings.json` + font Amiri langsung di-precache pada event `install`, sementara 38 MP3 di-cache secara malas (*lazy*) per surat saat dibuka agar tidak membebani unduhan awal sebesar ~50 MB.
- **GitHub Actions (`.github/workflows/build-android-apk.yml`)**:
  - Berjalan saat `workflow_dispatch` atau `push` ke `main`/`master` ketika ada perubahan pada `mobile_app/**`, `murojaah_app/assets/**`, atau berkas workflow itu sendiri.
  - Tahapan: Checkout → Node 20 → Java 21 (Temurin) → `npm ci` → `npm run sync:assets` → `npm test` → `npm run build` → `npx cap sync android` → `./gradlew assembleDebug` → unggah artifact `MurojaahCeria-Android-APK` (`MurojaahCeria-debug.apk`, retensi 30 hari).

---

## 10. Peta Pengujian Otomatis

| Suite Pengujian | Perintah | Lingkup Verifikasi |
| :--- | :--- | :--- |
| **Desktop (`tests/test_murojaah.py`)** | `pytest` (mode `QT_QPA_PLATFORM=offscreen`) | - Pemulihan otomatis JSON hilang/rusak (`data_surat.json`, `save_data.json`)<br>- Migrasi format multi-profil lama & kompatibilitas legacy `chunks`<br>- Alur penuh `GameEngine` (pelacakan ayat, 3 pilihan unik, bintang, tema, font clamp, toggle audio)<br>- Alur UI `MainWindow` end-to-end (font Amiri, RTL, A+, tombol salah 500ms, penanda `﴿١﴾`, halaman selesai)<br>- Integritas dataset Juz 30 (38 surat, 571 ayat, 1–3 kata/chunk)<br>- Pencarian live & filter kartu surat (`Semua` / `Belum` / `Selesai`)<br>- Integritas seluruh 1.298 timing monotonik & 38 MP3 offline + degradasi aman saat audio hilang<br>- Interaksi tombol suara (`🔊 Suara`, `🔊 Dengar`, `🎧 Bantu`, klik Mushaf) dengan spy player |
| **Mobile (`mobile_app/tests/gameEngine.test.js`)** | `npm test` di `mobile_app/` (`vitest run`) | - `StorageManager` & `repairSaveData` (default, JSON rusak, migrasi multi-profil, legacy `chunks`)<br>- Paritas `GameEngine` penuh dengan desktop (Al-Fatihah 7 ayat / 20 chunk, scoring, pengaturan, `toArabicDigits`)<br>- Integritas dataset tersinkronisasi di `mobile_app/public/assets/data_surat.json` (38 surat, 571 ayat)<br>- Integritas 1.298 timing monotonik di `timings.json` & keberadaan 38 berkas MP3 tersinkronisasi |
