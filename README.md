# Murojaah Ceria 📖🌟

> **Sambung ayatnya, kumpulkan bintang!**

**Murojaah Ceria** adalah aplikasi permainan edukatif **100% offline** untuk membantu anak-anak dan pemula melatih hafalan Al-Qur'an melalui metode **sambung potongan ayat** yang interaktif, lengkap dengan tampilan Mushaf Arab (RTL) dan audio murattal per potongan ayat.

Aplikasi ini tersedia dalam **tiga target platform** dengan paritas fitur dan data 1:1:
- **Desktop** — Python + PyQt5 (`murojaah_app/`)
- **Mobile Web (PWA)** — Vanilla ES Modules + Vite + Service Worker (`mobile_app/`)
- **Android APK** — Capacitor 7 + Gradle / GitHub Actions (`mobile_app/android/`)

Untuk peta arsitektur lengkap, diagram alur data, kontrak skema JSON, dan pemetaan modul lintas platform, lihat **[`SYSTEM_MAP.md`](SYSTEM_MAP.md)**.

---

## Fitur Utama

- **38 Surat Lengkap (Al-Fatihah + Juz 30)**
  Mencakup Surat Al-Fatihah (`1`) serta Juz 'Amma dari An-Naba' (`78`) hingga An-Nas (`114`) dengan total **571 ayat** dan **1.298 potongan ayat** (1–3 kata per potongan).
- **Tampilan Mushaf Arab RTL yang Nyaman**
  Menggunakan font **Amiri** terbundel, penanda akhir ayat berornamen `﴿١﴾`, sorotan ayat yang sedang disusun, sorotan potongan yang sedang dibacakan, serta tombol pengatur ukuran huruf (**`A−`** / **`A+`**, rentang 24–44 px).
- **Audio Murattal Offline Presisi Per Potongan**
  Dibundel dengan rekaman **Mishary Rashid Al-Afasy (*Murattal*)** (38 berkas MP3, ~50,69 MB) dan pemetaan waktu `[start_ms, end_ms]` per potongan:
  - Diputar otomatis setiap kali memilih lanjutan ayat yang benar.
  - **`🔊 Dengar`** — memutar ulang ayat terakhir yang sedang/baru terbuka.
  - **`🎧 Bantu`** — memberi petunjuk suara untuk potongan berikutnya yang harus ditebak.
  - **Ketuk / klik potongan di Mushaf** — memutar ulang potongan ayat tertentu kapan saja.
  - **`🔊 Dengar Surat`** — memutar bacaan satu surat secara utuh di halaman selesai.
  - **`🔊 Suara` / `🔇 Senyap`** — menghidupkan atau mematikan audio secara global.
- **Ramah Anak & Tanpa Hukuman Pengurangan Bintang**
  Jawaban benar menambah `+1 ⭐` dan langsung membuka potongan di papan Mushaf. Jawaban salah memberi efek getar ringan dan menonaktifkan tombol sejenak (`500 ms`) tanpa mengurangi bintang yang sudah dikumpulkan.
- **Pencarian, Filter & 2 Tema Warna**
  Cari surat berdasarkan nama Latin, teks Arab, atau nomor surat; saring berdasarkan status (**Semua**, **Belum**, **Selesai**); serta pilih tema **Mint & Krem** atau **Langit Ungu**.
- **Progres Tersimpan Lokal & Otomatis**
  Total bintang, daftar surat selesai, tema, ukuran huruf, dan status suara disimpan secara aman di perangkat (penulisan JSON atomik di desktop; `localStorage` di mobile/Android).

---

## Ringkasan Arsitektur

Seluruh platform berbagi **satu sumber kebenaran aset** di `murojaah_app/assets/`. Skrip `mobile_app/scripts/sync-assets.mjs` menyalin aset secara inkremental ke `mobile_app/public/assets/` sehingga kode desktop tidak pernah terdampak perubahan mobile.

```mermaid
flowchart LR
    ASSETS["murojaah_app/assets/ (38 Surat, Font Amiri, 38 MP3 + timings.json)"]
    DESKTOP["Desktop App (Python / PyQt5)"]
    SYNC["sync-assets.mjs"]
    MOBILE["Mobile Web PWA (Vite + Service Worker)"]
    ANDROID["Android APK (Capacitor 7 + Gradle)"]

    ASSETS --> DESKTOP
    ASSETS --> SYNC --> MOBILE --> ANDROID
```

Lihat detail arsitektur, matriks paritas desktop–mobile, mesin status UI, alur gameplay, serta skema data lengkap di **[`SYSTEM_MAP.md`](SYSTEM_MAP.md)**.

---

## Struktur Direktori

```text
murojaah/
├── README.md                                # Dokumentasi utama (file ini)
├── SYSTEM_MAP.md                            # Peta arsitektur & kontrak sistem lengkap
├── requirements.txt                         # Dependensi Python (PyQt5, pytest)
├── .github/workflows/build-android-apk.yml  # Workflow GitHub Actions untuk build APK
├── murojaah_app/                            # Aplikasi Desktop PyQt5
│   ├── main.py                              # Entry point desktop
│   ├── core/                                # Konstanta, GameEngine, ChunkAudioPlayer
│   ├── data/                                # FileManager (JSON atomik) & template default
│   ├── ui/                                  # MainWindow, widget kustom, stylesheet QSS
│   └── assets/                              # Sumber aset utama (data_surat, fonts, audio, save_data)
├── mobile_app/                              # Aplikasi Mobile Web (PWA) & Capacitor Android
│   ├── README.md                            # Panduan khusus Mobile PWA & build Android APK
│   ├── src/                                 # Implementasi ES Modules (paritas 1:1 dengan desktop)
│   ├── public/                              # Manifest PWA, sw.js, ikon, dan aset tersinkronisasi
│   ├── scripts/sync-assets.mjs              # Sinkronisasi aset dari murojaah_app/assets/
│   ├── tests/gameEngine.test.js             # Unit & integritas dataset tests (Vitest)
│   └── android/                             # Proyek Android native (Capacitor)
├── scripts/
│   └── download_audio.py                    # Pengunduh MP3 murattal & pembentuk timings.json
└── tests/
    └── test_murojaah.py                     # Automated unit & offscreen UI tests (pytest)
```

---

## Cara Menjalankan

### 1. Versi Desktop (Python / PyQt5)

**Prasyarat:** Python **3.10+** (direkomendasikan 3.12).

**Windows (PowerShell):**

```powershell
# 1. Buat & aktifkan virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Pasang dependensi
pip install -r requirements.txt

# 3. Jalankan aplikasi desktop
python murojaah_app/main.py
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python murojaah_app/main.py
```

### 2. Versi Mobile Web (PWA) & Android APK

**Prasyarat:** Node.js **20+**.

```powershell
cd mobile_app
npm install

# Jalankan server dev lokal & jaringan Wi-Fi (otomatis sinkronisasi aset)
npm run dev
```

Buka URL jaringan (mis. `http://192.168.x.x:5173`) dari browser HP dalam satu Wi-Fi untuk mencoba langsung di layar sentuh atau memasangnya sebagai **PWA offline** (*Add to Home Screen*).

**Build produksi & sinkronisasi proyek Android:**

```powershell
cd mobile_app
npm run cap:sync   # Sinkronisasi aset -> Vite build -> Capacitor sync android
npm run cap:open   # Buka proyek di Android Studio (opsional)
```

> Untuk panduan lengkap build `.apk` Android tanpa Android Studio (via **GitHub Actions**) maupun build lokal via **Android Studio / Gradle (JDK 21 + Android SDK 35)**, lihat **[`mobile_app/README.md`](mobile_app/README.md)**.

---

## Menjalankan Pengujian Otomatis

**Pengujian Desktop (pytest + offscreen PyQt5):**

```powershell
# Dari root repositori (dengan .venv aktif)
pytest
```

**Pengujian Mobile (Vitest):**

```powershell
cd mobile_app
npm test
```

Kedua suite pengujian memverifikasi logika `GameEngine`, perbaikan/migrasi data simpanan, integritas 38 surat (571 ayat), serta konsistensi seluruh 1.298 timestamp audio dan 38 berkas MP3 offline.

---

## Menambah atau Memperbarui Surat & Audio

1. Perbarui daftar surat dan potongan ayat di `murojaah_app/assets/data_surat.json` (setiap ayat berupa array potongan 1–3 kata Arab berharakat).
2. Jalankan skrip pengunduh audio & penyelarasan timestamp dari root repositori (memerlukan koneksi internet):
   ```powershell
   python scripts/download_audio.py
   ```
   Skrip ini mengunduh MP3 Mishary Rashid Al-Afasy ke `murojaah_app/assets/audio/surah/` dan memperbarui `murojaah_app/assets/audio/timings.json`.
3. Sinkronkan aset terbaru ke versi mobile:
   ```powershell
   cd mobile_app
   npm run cap:sync
   ```
4. Jalankan `pytest` dan `npm test` untuk memastikan integritas seluruh surat dan timing.

---

## Teknologi & Kredit Aset

- **Desktop**: Python 3, PyQt5 (`QtWidgets`, `QtMultimedia`), `pytest`
- **Mobile & Android**: Vite 6, Vanilla JavaScript (ESM), Web Audio API, Service Worker (PWA), Capacitor 7 (`@capacitor/android`, `@capacitor/app`, `@capacitor/status-bar`), Vitest
- **Font Arab**: [Amiri](https://github.com/aliftype/amiri) — berlisensi *SIL Open Font License 1.1* (`murojaah_app/assets/fonts/OFL.txt`)
- **Audio Murattal & Penyelarasan Kata**: **Mishary Rashid Al-Afasy (*Murattal*)** melalui [Quran.com API v4](https://api.quran.com/) & QuranCDN API
