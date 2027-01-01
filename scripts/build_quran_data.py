"""Build complete 114-surah dataset (Juz 1-30, 6,236 ayat) for Murojaah Ceria.

Preserves existing hand-curated surahs in ``murojaah_app/assets/data_surat.json``
(Al-Fatihah + Juz 30) while fetching and chunking surahs 2-77 from Quran.com API v4,
and attaches ``juz`` metadata (list of Juz numbers 1..30) to all 114 surahs.

Run from repository root:
    .venv/Scripts/python.exe scripts/build_quran_data.py
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SURAT_JSON = ROOT_DIR / "murojaah_app" / "assets" / "data_surat.json"
HEADERS = {"User-Agent": "MurojaahCeria/1.0 (dataset builder)"}

# Standard Indonesian / Kemenag Latin surah names for consistency with Juz 30
INDONESIAN_SURAH_NAMES: dict[int, str] = {
    1: "Al-Fatihah",
    2: "Al-Baqarah",
    3: "Ali 'Imran",
    4: "An-Nisa'",
    5: "Al-Ma'idah",
    6: "Al-An'am",
    7: "Al-A'raf",
    8: "Al-Anfal",
    9: "At-Taubah",
    10: "Yunus",
    11: "Hud",
    12: "Yusuf",
    13: "Ar-Ra'd",
    14: "Ibrahim",
    15: "Al-Hijr",
    16: "An-Nahl",
    17: "Al-Isra'",
    18: "Al-Kahf",
    19: "Maryam",
    20: "Taha",
    21: "Al-Anbiya'",
    22: "Al-Hajj",
    23: "Al-Mu'minun",
    24: "An-Nur",
    25: "Al-Furqan",
    26: "Asy-Syu'ara'",
    27: "An-Naml",
    28: "Al-Qasas",
    29: "Al-'Ankabut",
    30: "Ar-Rum",
    31: "Luqman",
    32: "As-Sajdah",
    33: "Al-Ahzab",
    34: "Saba'",
    35: "Fatir",
    36: "Yasin",
    37: "As-Saffat",
    38: "Sad",
    39: "Az-Zumar",
    40: "Ghafir",
    41: "Fussilat",
    42: "Asy-Syura",
    43: "Az-Zukhruf",
    44: "Ad-Dukhan",
    45: "Al-Jasiyah",
    46: "Al-Ahqaf",
    47: "Muhammad",
    48: "Al-Fath",
    49: "Al-Hujurat",
    50: "Qaf",
    51: "Az-Zariyat",
    52: "At-Tur",
    53: "An-Najm",
    54: "Al-Qamar",
    55: "Ar-Rahman",
    56: "Al-Waqi'ah",
    57: "Al-Hadid",
    58: "Al-Mujadalah",
    59: "Al-Hasyr",
    60: "Al-Mumtahanah",
    61: "As-Saff",
    62: "Al-Jumu'ah",
    63: "Al-Munafiqun",
    64: "At-Tagabun",
    65: "At-Talaq",
    66: "At-Tahrim",
    67: "Al-Mulk",
    68: "Al-Qalam",
    69: "Al-Haqqah",
    70: "Al-Ma'arij",
    71: "Nuh",
    72: "Al-Jinn",
    73: "Al-Muzzammil",
    74: "Al-Muddassir",
    75: "Al-Qiyamah",
    76: "Al-Insan",
    77: "Al-Mursalat",
}


def _fetch_json(url: str, retries: int = 4) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}") from last_err


def _chunk_words(words: list[str]) -> list[str]:
    """Split a verse's word list into child-friendly 2-3 word chunks (1-3 words max)."""
    n = len(words)
    if n <= 3:
        return [" ".join(words)]

    chunks: list[str] = []
    i = 0
    while i < n:
        rem = n - i
        if rem <= 3:
            chunks.append(" ".join(words[i : i + rem]))
            break
        if rem == 4:
            chunks.append(" ".join(words[i : i + 2]))
            chunks.append(" ".join(words[i + 2 : i + 4]))
            break
        if rem == 5:
            chunks.append(" ".join(words[i : i + 2]))
            chunks.append(" ".join(words[i + 2 : i + 5]))
            break
        # Default chunk size of 2 or 3 words; use 2 when next word is long, else 3
        take = 2 if (len(words[i]) + len(words[i + 1]) >= 14) else 3
        if n - (i + take) == 1:
            take = 2
        chunks.append(" ".join(words[i : i + take]))
        i += take
    return chunks


def _fetch_surah_verses(surah_id: int) -> tuple[int, list[list[str]], list[int]]:
    """Fetch all verses (chunked) and sorted unique Juz numbers for a surah."""
    ayat: list[list[str]] = []
    juz_set: set[int] = set()
    page = 1
    while True:
        url = (
            f"https://api.quran.com/api/v4/verses/by_chapter/{surah_id}"
            f"?words=true&word_fields=text_imlaei,text_uthmani&per_page=50&page={page}"
        )
        payload = _fetch_json(url)
        for verse in payload["verses"]:
            juz_num = verse.get("juz_number")
            if isinstance(juz_num, int) and 1 <= juz_num <= 30:
                juz_set.add(juz_num)
            words = [
                (w.get("text_imlaei") or w.get("text_uthmani") or "").strip()
                for w in verse["words"]
                if w.get("char_type_name") == "word"
            ]
            words = [w for w in words if w]
            if not words:
                raise ValueError(f"Surah {surah_id} verse {verse.get('verse_key')} has no words")
            ayat.append(_chunk_words(words))
        if not payload["pagination"].get("next_page"):
            break
        page = payload["pagination"]["next_page"]
    return surah_id, ayat, sorted(juz_set)


def main() -> int:
    existing = json.loads(SURAT_JSON.read_text(encoding="utf-8"))["surat"]
    print(f"Loaded {len(existing)} existing surahs from {SURAT_JSON}")

    chapters_payload = _fetch_json("https://api.quran.com/api/v4/chapters?language=id")
    chapters = {int(ch["id"]): ch for ch in chapters_payload["chapters"]}
    assert len(chapters) == 114, f"Expected 114 chapters, got {len(chapters)}"

    # Fetch verses for surahs 2-77 (and verify Juz numbers for all 114 surahs)
    missing_ids = [sid for sid in range(1, 115) if str(sid) not in existing]
    print(f"Fetching {len(missing_ids)} surahs (2-77) from Quran.com API v4...")

    fetched_ayat: dict[int, list[list[str]]] = {}
    fetched_juz: dict[int, list[int]] = {}

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_fetch_surah_verses, sid): sid for sid in missing_ids}
        done_count = 0
        for fut in as_completed(futures):
            sid, ayat, juz_list = fut.result()
            fetched_ayat[sid] = ayat
            fetched_juz[sid] = juz_list
            done_count += 1
            if done_count % 10 == 0 or done_count == len(missing_ids):
                print(
                    f"  [{done_count:>2}/{len(missing_ids)}] Surah {sid:>3} "
                    f"({INDONESIAN_SURAH_NAMES.get(sid, chapters[sid]['name_simple']):<16}): "
                    f"{len(ayat):>3} ayat, Juz {juz_list}"
                )

    merged: dict[str, dict[str, Any]] = {}
    for sid in range(1, 115):
        key = str(sid)
        ch = chapters[sid]
        expected_verses = int(ch["verses_count"])
        if key in existing:
            entry = dict(existing[key])
            entry["juz"] = [1] if sid == 1 else [30]
            assert len(entry["ayat"]) == expected_verses, (
                f"Surah {sid}: expected {expected_verses} ayat, got {len(entry['ayat'])}"
            )
            merged[key] = entry
        else:
            ayat = fetched_ayat[sid]
            assert len(ayat) == expected_verses, (
                f"Surah {sid}: expected {expected_verses} ayat, got {len(ayat)}"
            )
            merged[key] = {
                "nama": INDONESIAN_SURAH_NAMES.get(sid, ch["name_simple"]),
                "nama_arab": ch["name_arabic"],
                "juz": fetched_juz[sid],
                "ayat": ayat,
            }

    total_ayat = sum(len(s["ayat"]) for s in merged.values())
    total_chunks = sum(sum(len(a) for a in s["ayat"]) for s in merged.values())
    assert len(merged) == 114
    assert total_ayat == 6236, f"Expected 6236 total ayat, got {total_ayat}"

    SURAT_JSON.write_text(
        json.dumps({"surat": merged}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nDone! Wrote {len(merged)} surahs, {total_ayat} ayat, {total_chunks} chunks to {SURAT_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
