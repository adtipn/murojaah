"""Download offline murottal MP3s and build exact per-chunk timestamp mappings.

Fetches Mishary Rashid Al-Afasy (Murattal, reciter ID 7) chapter audio files
and word-level timing segments from Quran.com / QuranCDN, aligns every chunk
in ``murojaah_app/assets/data_surat.json`` against Quran.com's word list, and
writes:
  - ``murojaah_app/assets/audio/surah/{surah_id}.mp3``
  - ``murojaah_app/assets/audio/timings.json``

Run from the repository root:
    .venv/Scripts/python.exe scripts/download_audio.py
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "murojaah_app" / "assets"
SURAT_JSON = ASSETS_DIR / "data_surat.json"
AUDIO_DIR = ASSETS_DIR / "audio"
SURAH_AUDIO_DIR = AUDIO_DIR / "surah"
TIMINGS_JSON = AUDIO_DIR / "timings.json"

RECITER_ID = 7
RECITER_NAME = "Mishary Rashid Al-Afasy"
RECITER_STYLE = "Murattal"
HEADERS = {"User-Agent": "MurojaahCeria/1.0 (offline audio builder)"}


def _fetch_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_file(url: str, dest: Path, expected_size: int | None = None) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1000:
        if expected_size is None or dest.stat().st_size == expected_size:
            return dest.stat().st_size
    req = urllib.request.Request(url, headers=HEADERS)
    tmp = dest.with_suffix(".tmp")
    with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as out:
        while True:
            buf = resp.read(65536)
            if not buf:
                break
            out.write(buf)
    tmp.replace(dest)
    return dest.stat().st_size


def _norm_arabic(text: str) -> str:
    """Normalize Arabic text for deterministic chunk-to-API word alignment."""
    # Replace Alef Wasla with plain Alef; strip diacritics, tatweel, pause marks.
    text = text.replace("\u0671", "ا")
    text = re.sub(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"\s+", "", text)


def _fetch_chapter_words(surah_id: str) -> dict[str, list[str]]:
    """Fetch Quran.com word tokens (1-based order) for every verse in a surah."""
    by_vk: dict[str, list[str]] = {}
    page = 1
    while True:
        url = (
            f"https://api.quran.com/api/v4/verses/by_chapter/{surah_id}"
            f"?words=true&word_fields=text_imlaei,text_uthmani&per_page=50&page={page}"
        )
        payload = _fetch_json(url)
        for verse in payload["verses"]:
            words = [
                (w.get("text_imlaei") or w.get("text_uthmani") or "")
                for w in verse["words"]
                if w.get("char_type_name") == "word"
            ]
            by_vk[verse["verse_key"]] = words
        if not payload["pagination"].get("next_page"):
            break
        page = payload["pagination"]["next_page"]
    return by_vk


def _align_chunks_to_word_spans(
    verse_key: str, chunks: list[str], api_words: list[str]
) -> list[tuple[int, int]]:
    """Map each chunk to an inclusive 1-based (start_word, end_word) API span."""
    spans: list[tuple[int, int]] = []
    cursor = 0
    total_api = len(api_words)

    for chunk in chunks:
        target = _norm_arabic(chunk)
        if cursor >= total_api:
            raise ValueError(f"{verse_key}: ran out of API words for chunk {chunk!r}")

        acc = ""
        start_idx = cursor + 1  # 1-based
        matched = False
        while cursor < total_api:
            acc += _norm_arabic(api_words[cursor])
            cursor += 1
            if acc == target:
                spans.append((start_idx, cursor))
                matched = True
                break
            if len(acc) > len(target) + 2:
                break

        if not matched:
            raise ValueError(
                f"{verse_key}: could not align chunk {chunk!r} (norm={target!r}) "
                f"against API words {api_words[start_idx - 1:]!r}"
            )

    if cursor != total_api:
        raise ValueError(
            f"{verse_key}: leftover API words ({cursor}/{total_api}) after aligning {chunks!r}"
        )
    return spans


def _build_word_timing_map(segments: list[list[Any]]) -> dict[int, tuple[int, int]]:
    """Collapse raw API segments [[word_idx, start_ms, end_ms], ...] by word index."""
    by_idx: dict[int, list[int]] = {}
    for seg in segments:
        if len(seg) < 3:
            continue
        w_idx = int(seg[0])
        st = max(0, int(round(float(seg[1]))))
        en = max(st, int(round(float(seg[2]))))
        if w_idx not in by_idx:
            by_idx[w_idx] = [st, en]
        else:
            by_idx[w_idx][0] = min(by_idx[w_idx][0], st)
            by_idx[w_idx][1] = max(by_idx[w_idx][1], en)
    return {k: (v[0], v[1]) for k, v in by_idx.items()}


def _process_surah(surah_id: str, surah_entry: dict[str, Any]) -> tuple[str, dict[str, Any], int]:
    audio_api_url = (
        f"https://api.qurancdn.com/api/qdc/audio/reciters/{RECITER_ID}"
        f"/audio_files?chapter={surah_id}&segments=true"
    )
    af = _fetch_json(audio_api_url)["audio_files"][0]
    audio_url = af["audio_url"]
    expected_size = int(af["file_size"]) if af.get("file_size") else None
    duration_ms = int(round(float(af.get("duration") or 0)))

    mp3_path = SURAH_AUDIO_DIR / f"{surah_id}.mp3"
    size_bytes = _download_file(audio_url, mp3_path, expected_size=expected_size)

    api_words_by_vk = _fetch_chapter_words(surah_id)
    vts = {vt["verse_key"]: vt for vt in af["verse_timings"]}

    ayat: list[list[str]] = surah_entry["ayat"]
    verse_word_maps: list[dict[int, tuple[int, int]]] = []
    verse_to_ms: list[int] = []
    for ai in range(1, len(ayat) + 1):
        vk = f"{surah_id}:{ai}"
        vt = vts[vk]
        wmap = _build_word_timing_map(vt["segments"])
        verse_word_maps.append(wmap)
        verse_to_ms.append(int(round(float(vt["timestamp_to"]))))

    chunk_timings: list[list[int]] = []
    for ai, chunks in enumerate(ayat):
        vk = f"{surah_id}:{ai + 1}"
        spans = _align_chunks_to_word_spans(vk, chunks, api_words_by_vk[vk])
        wmap = verse_word_maps[ai]

        # Clamp ayah-end decay tail so it never bleeds into the next ayah.
        if ai + 1 < len(verse_word_maps) and 1 in verse_word_maps[ai + 1]:
            next_ayah_start = verse_word_maps[ai + 1][1][0]
        else:
            next_ayah_start = max(duration_ms, verse_to_ms[ai])

        for ci, (w_start, w_end) in enumerate(spans):
            if w_start not in wmap or w_end not in wmap:
                raise ValueError(f"{vk}: missing segment for word span {w_start}..{w_end}")
            st = wmap[w_start][0]
            en = wmap[w_end][1]
            is_ayah_end = ci == len(spans) - 1
            if is_ayah_end:
                tail = max(en, verse_to_ms[ai])
                en = max(en, min(tail, next_ayah_start))
            if en <= st:
                raise ValueError(f"{vk} chunk {ci}: invalid timing [{st}, {en}]")
            chunk_timings.append([st, en])

    max_end = max((c[1] for c in chunk_timings), default=duration_ms)
    surah_meta = {
        "file": f"surah/{surah_id}.mp3",
        "duration_ms": max(duration_ms, max_end),
        "chunks": chunk_timings,
    }
    return surah_id, surah_meta, size_bytes


def main() -> int:
    surat_data = json.loads(SURAT_JSON.read_text(encoding="utf-8"))["surat"]
    surah_ids = sorted(surat_data.keys(), key=int)
    print(f"Downloading audio + alignments for {len(surah_ids)} surahs ({RECITER_NAME})...")

    results: dict[str, dict[str, Any]] = {}
    total_bytes = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(_process_surah, sid, surat_data[sid]): sid for sid in surah_ids
        }
        for fut in as_completed(futures):
            sid = futures[fut]
            surah_id, meta, size_bytes = fut.result()
            results[surah_id] = meta
            total_bytes += size_bytes
            print(
                f"  [{len(results):>2}/{len(surah_ids)}] Surah {surah_id:>3} "
                f"({surat_data[surah_id]['nama']:<16}): "
                f"{len(meta['chunks']):>3} chunks, {size_bytes / 1024:>6.1f} KB"
            )

    ordered = {sid: results[sid] for sid in surah_ids}
    output = {
        "reciter_id": RECITER_ID,
        "reciter_name": RECITER_NAME,
        "style": RECITER_STYLE,
        "surahs": ordered,
    }
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    TIMINGS_JSON.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    total_chunks = sum(len(m["chunks"]) for m in ordered.values())
    print(
        f"\nDone! {len(ordered)} surahs, {total_chunks} chunks aligned, "
        f"{total_bytes / 1024 / 1024:.2f} MB total."
    )
    print(f"Timings written to {TIMINGS_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
