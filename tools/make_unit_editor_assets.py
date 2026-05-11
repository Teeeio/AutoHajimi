from __future__ import annotations

import argparse
import json
from pathlib import Path


SEED_UNITS = {
    "p1_001": [
        ("哈基米", 0.00, 1.15),
        ("哈基米", 1.15, 2.25),
        ("哈基米", 2.25, 3.35),
        ("哈基米哦南北绿豆", 3.35, 5.95),
        ("阿西噶", 5.95, 7.15),
        ("阿西噶", 7.15, 8.35),
        ("阿西噶", 8.35, 9.55),
        ("哈呀库那路", 9.55, 11.60),
        ("哈基米", 11.60, 12.75),
        ("哈基米", 12.75, 13.90),
        ("哈基米", 13.90, 15.05),
        ("哈基米哦南北绿豆", 15.05, 17.80),
    ]
}


def safe_id(index: int) -> str:
    return f"p1_{index:03d}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="data/authorized_sources/BV1QZgzzGEBK_manual/segments_manifest.json")
    parser.add_argument("--out-dir", default="data/units/BV1QZgzzGEBK_manual")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    assets = []
    for index, row in enumerate(rows, start=1):
        asset_id = safe_id(index)
        wav_path = Path(row["corpus_wav_path"]).as_posix()
        duration = float(row["duration_sec"])
        unit_path = out_dir / f"{asset_id}.units.draft.json"
        seeds = SEED_UNITS.get(asset_id)
        if seeds:
            segments = [
                {"start": round(start, 3), "end": round(min(end, duration), 3), "text": text}
                for text, start, end in seeds
                if start < duration
            ]
        else:
            segments = [{"start": 0.0, "end": round(duration, 3), "text": row["text"]}]
        unit_json = {
            "version": 1,
            "segmentation_level": "unit",
            "source_material_id": row["segment_id"],
            "audio_path": wav_path,
            "source_text": row["text"],
            "segments": segments,
        }
        unit_path.write_text(json.dumps(unit_json, ensure_ascii=False, indent=2), encoding="utf-8")
        assets.append(
            {
                "id": asset_id,
                "label": f"{asset_id} {row['text'][:32]}",
                "audio_url": "/" + wav_path,
                "json_url": "/" + unit_path.as_posix(),
                "duration_sec": duration,
                "text": row["text"],
            }
        )

    index_path = out_dir / "assets.json"
    index_path.write_text(json.dumps({"assets": assets}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"assets={len(assets)}")
    print(f"out={index_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
