# Murojaah Ceria — Versi Mobile (Web PWA + Capacitor Android APK)

Folder ini berisi versi **Mobile Web (PWA)** dan proyek **Android APK (Capacitor)** yang berdiri terpisah dari versi desktop PyQt5 di `../murojaah_app/`.

- Folder desktop `../murojaah_app/` **tidak diubah sama sekali**.
- Aset (`data_surat.json`, font `Amiri`, serta 38 file audio MP3 + `timings.json`) disinkronkan otomatis dari `../murojaah_app/assets/` ke `public/assets/` setiap kali menjalankan `npm run dev` atau `npm run build`.

---

## Prasyarat Node.js

Proyek ini memerlukan **Node.js 20+** (di komputer ini sudah tersedia versi `20.19.6` melalui `nvm`):

```powershell
nvm use 20.19.6
cd d:\Research\murojaah\mobile_app
```

*(Atau tanpa mengubah versi global `nvm`, tambahkan `D:\Users\aboba\AppData\Local\nvm\v20.19.6` ke `PATH` di sesi terminal.)*

---

## 1. Jalankan & Coba Langsung di Browser / HP (Wi-Fi)

```powershell
npm run dev
```

Vite akan menampilkan URL lokal dan URL jaringan (mis. `http://192.168.x.x:5173`).
- Buka di browser PC (gunakan DevTools mode HP) untuk preview cepat.
- Buka URL jaringan di browser HP (satu Wi-Fi yang sama) untuk mencoba langsung layar sentuh, audio murattal, dan tampilan Mushaf.
- Di Chrome Android / Safari iOS, kamu juga bisa memilih **Add to Home Screen / Install App** agar terpasang sebagai **PWA offline**.

---

## 2. Build File `.apk` Android

Ada **2 cara** membuat file `.apk`:

### Cara A — Tanpa Install Android Studio (Otomatis via GitHub Actions)
1. Push repositori ini ke GitHub.
2. Buka tab **Actions** → pilih workflow **Build Android APK (Murojaah Ceria)** → klik **Run workflow** (atau otomatis jalan saat push).
3. Setelah selesai (~2–3 menit), unduh file **`MurojaahCeria-Android-APK`** (`MurojaahCeria-debug.apk`) dari bagian **Artifacts** dan langsung install di HP Android.

### Cara B — Build Lokal di Windows (Memerlukan Android Studio + JDK 21)
1. Pasang **Android Studio** (termasuk Android SDK Platform 35) dan **JDK 21**.
2. Sinkronkan bundle terbaru ke proyek Android:
   ```powershell
   npm run cap:sync
   ```
3. Buka proyek Android di Android Studio:
   ```powershell
   npm run cap:open
   ```
   Lalu pilih menu **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
4. Atau build langsung via terminal Gradle:
   ```powershell
   cd android
   .\gradlew.bat assembleDebug
   ```
   File APK akan muncul di:
   `mobile_app\android\app\build\outputs\apk\debug\app-debug.apk`

---

## 3. Menjalankan Automated Test

```powershell
npm test
```

## 4. Sinkronisasi Aset Jika Data Surat / Audio Desktop Berubah

Jika suatu saat kamu menambah surat atau mengubah audio di `murojaah_app/assets/`, jalankan:

```powershell
npm run cap:sync
```

Perintah ini otomatis menyalin ulang aset yang berubah, mem-build ulang web bundle, dan menyinkronkannya ke `android/`.
