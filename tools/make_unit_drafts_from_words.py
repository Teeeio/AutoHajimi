from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_words(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    words = []
    for item in data.get("segments", []):
        start = float(item["start"])
        end = float(item["end"])
        text = str(item.get("text", "")).strip()
        if text and end > start:
            words.append({"start": start, "end": end, "text": text})
    return words


def merge_short_units(units: list[dict], min_sec: float) -> list[dict]:
    merged: list[dict] = []
    for unit in units:
        if merged and unit["end"] - unit["start"] < min_sec:
            prev = merged[-1]
            prev["end"] = unit["end"]
            prev["text"] += unit["text"]
        else:
            merged.append(dict(unit))
    return merged


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/authorized_sources/BV1QZgzzGEBK_manual/segments_manifest.json")
    parser.add_argument("--words", default="data/authorized_sources/BV1QZgzzGEBK/asr/p1.words.asr.json")
    parser.add_argument("--out-dir", default="data/units/BV1QZgzzGEBK_manual")
    parser.add_argument("--start-index", type=int, default=5)
    parser.add_argument("--min-sec", type=float, default=0.12)
    parser.add_argument("--merge-short", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    rows = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    words = load_words(Path(args.words))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0

    for index, row in enumerate(rows, start=1):
        if index < args.start_index:
            continue
        asset_id = f"p1_{index:03d}"
        out_path = out_dir / f"{asset_id}.units.draft.json"
        if out_path.exists() and not args.overwrite:
            continue
        material_start = float(row["start_sec"])
        material_end = float(row["end_sec"])
        units = []
        for word in words:
            if word["end"] <= material_start or word["start"] >= material_end:
                continue
            start = max(0.0, word["start"] - material_start)
            end = min(material_end, word["end"]) - material_start
            if end - start >= 0.03:
                units.append({"start": round(start, 3), "end": round(end, 3), "text": word["text"]})
        if args.merge_short:
            units = merge_short_units(units, args.min_sec)
        if not units:
            units = [{"start": 0.0, "end": round(float(row["duration_sec"]), 3), "text": row["text"]}]
        payload = {
            "version": 1,
            "segmentation_level": "unit",
            "draft_source": "qwen3_words",
            "source_material_id": row["segment_id"],
            "audio_path": Path(row["corpus_wav_path"]).as_posix(),
            "source_text": row["text"],
            "segments": units,
        }
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        written += 1
    print(f"written={written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
