from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf


TOKEN_REPLACEMENTS = {
    "HATCHIMI": "hajimi",
    "HACHIMI": "hajimi",
    "HACIMI": "hajimi",
    "MAMBO": "mambo",
    "ARV": "arv",
    "淡寶包": "pangbaobao",
    "淡寶": "pangbao",
    "胖寶寶": "pangbaobao",
    "胖宝宝": "pangbaobao",
    "叮咚": "dingdong",
    "電棍": "diangun",
    "电棍": "diangun",
}


def slug_text(text: str, fallback: str) -> str:
    raw = text.strip()
    for src, dst in TOKEN_REPLACEMENTS.items():
        raw = raw.replace(src, f" {dst} ")
    raw = raw.lower()
    raw = re.sub(r"\s+", "_", raw)
    raw = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", raw)
    raw = re.sub(r"_+", "_", raw).strip("._ ")
    if not raw:
        raw = fallback
    return raw[:48]


def load_audio(path: Path) -> tuple[np.ndarray, int]:
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim == 2:
        y = y.mean(axis=1)
    return y.astype(np.float32), sr


def write_clip(y: np.ndarray, sr: int, out_wav: Path, start: float, end: float) -> None:
    start_i = max(0, int(round(start * sr)))
    end_i = min(len(y), int(round(end * sr)))
    clip = y[start_i:end_i]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), clip, sr)


def split_long_segment(segment: dict, max_sec: float, mode: str) -> list[dict]:
    start = float(segment["start"])
    end = float(segment["end"])
    text = str(segment.get("text", "")).strip()
    duration = end - start
    if mode == "none" or duration <= max_sec:
        return [segment]
    words = [w for w in str(text).split() if w]
    if len(words) >= 2:
        step = duration / len(words)
        return [
            {
                "start": start + idx * step,
                "end": start + (idx + 1) * step,
                "text": word,
                "parent_text": text,
            }
            for idx, word in enumerate(words)
        ]
    count = int(np.ceil(duration / max_sec))
    step = duration / count
    return [
        {
            "start": start + idx * step,
            "end": min(end, start + (idx + 1) * step),
            "text": f"{text}_part{idx + 1}",
            "parent_text": text,
        }
        for idx in range(count)
    ]


def padded_boundaries(segments: list[dict], duration_sec: float, pad_start: float, pad_end: float) -> list[dict]:
    out: list[dict] = []
    for index, segment in enumerate(segments):
        original_start = float(segment["start"])
        original_end = float(segment["end"])
        start = max(0.0, original_start - pad_start)
        end = min(duration_sec, original_end + pad_end)
        if index > 0:
            prev_end = float(segments[index - 1]["end"])
            if prev_end <= original_start:
                start = max(start, (prev_end + original_start) / 2.0)
        if index + 1 < len(segments):
            next_start = float(segments[index + 1]["start"])
            if original_end <= next_start:
                end = min(end, (original_end + next_start) / 2.0)
        item = dict(segment)
        item["start"] = start
        item["end"] = end
        item["asr_start"] = original_start
        item["asr_end"] = original_end
        out.append(item)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", default="data/authorized_sources/BV1QZgzzGEBK")
    parser.add_argument("--out-dir", default="data/authorized_sources/BV1QZgzzGEBK/segments")
    parser.add_argument("--corpus-raw-dir", default="data/corpus/raw/BV1QZgzzGEBK_asr")
    parser.add_argument("--min-sec", type=float, default=0.12)
    parser.add_argument("--max-sec", type=float, default=8.0)
    parser.add_argument("--split-long", choices=["none", "equal"], default="none")
    parser.add_argument("--pad-start-sec", type=float, default=0.04)
    parser.add_argument("--pad-end-sec", type=float, default=0.30)
    parser.add_argument("--include-word-asr", action="store_true")
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    out_dir = Path(args.out_dir)
    corpus_raw = Path(args.corpus_raw_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_raw.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict] = []
    for asr_path in sorted((source_dir / "asr").glob("p*.asr.json")):
        if ".words." in asr_path.name and not args.include_word_asr:
            continue
        part = asr_path.stem.split(".")[0]
        source_wav = source_dir / f"{part}.wav"
        source_audio, source_sr = load_audio(source_wav)
        source_duration = len(source_audio) / float(source_sr)
        data = json.loads(asr_path.read_text(encoding="utf-8"))
        index = 1
        originals = sorted(data.get("segments", []), key=lambda item: (float(item["start"]), float(item["end"])))
        for original in padded_boundaries(originals, source_duration, args.pad_start_sec, args.pad_end_sec):
            for segment in split_long_segment(original, args.max_sec, args.split_long):
                start = float(segment["start"])
                end = float(segment["end"])
                text = str(segment.get("text", "")).strip()
                duration = end - start
                if duration < args.min_sec:
                    continue
                slug = slug_text(text, f"seg_{index:03d}")
                segment_id = f"BV1QZgzzGEBK_{part}_{index:03d}_{slug}"
                wav_name = f"{segment_id}.wav"
                out_wav = out_dir / wav_name
                write_clip(source_audio, source_sr, out_wav, start, end)
                raw_wav = corpus_raw / wav_name
                write_clip(source_audio, source_sr, raw_wav, start, end)
                metadata = {
                    "source_id": segment_id,
                    "text": text,
                    "tags": ["BV1QZgzzGEBK", part, slug],
                    "license_status": "authorized",
                    "speaker": "authorized_bilibili_source",
                    "notes": f"ASR cut from BV1QZgzzGEBK {part}: {start:.2f}-{end:.2f}",
                }
                raw_wav.with_suffix(".json").write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                raw_wav.with_suffix(".lab.json").write_text(
                    json.dumps(
                        {
                            "source_id": segment_id,
                            "segments": [
                                {
                                    "text": text,
                                    "type": "phrase" if duration > 0.8 else "syllable",
                                    "start_sec": 0.0,
                                    "end_sec": round(duration, 6),
                                    "recognizability": 0.55,
                                    "stretchability": 0.55 if duration > 0.4 else 0.35,
                                    "repeatability": 0.75 if duration <= 0.8 else 0.45,
                                    "roughness": 0.6,
                                }
                            ],
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                manifest_rows.append(
                    {
                        "segment_id": segment_id,
                        "part": part,
                        "start_sec": round(start, 3),
                        "end_sec": round(end, 3),
                        "duration_sec": round(duration, 3),
                        "asr_start_sec": round(float(segment.get("asr_start", start)), 3),
                        "asr_end_sec": round(float(segment.get("asr_end", end)), 3),
                        "text": text,
                        "wav_path": str(out_wav),
                        "corpus_wav_path": str(raw_wav),
                    }
                )
                index += 1

    manifest_json = source_dir / "segments_manifest.json"
    manifest_json.write_text(json.dumps(manifest_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    with (source_dir / "segments_manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(manifest_rows[0]) if manifest_rows else ["segment_id"])
        writer.writeheader()
        writer.writerows(manifest_rows)
    print(f"segments={len(manifest_rows)}")
    print(f"manifest={manifest_json}")
    print(f"corpus_raw={corpus_raw}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
