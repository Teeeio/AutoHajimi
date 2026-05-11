from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="data/json")
    parser.add_argument("--out-dir", default="data/units/BV1QZgzzGEBK_manual")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    out_dir = Path(args.out_dir)
    count = 0
    for path in sorted(input_dir.glob("p1_*.manual.units.project.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        asset_id = path.name.split(".")[0]
        asr = data.get("asr", {})
        segments = asr.get("segments", [])
        payload = {
            "version": 1,
            "segmentation_level": "unit",
            "draft_source": "manual_export",
            "manual_project_path": path.as_posix(),
            "source_material_id": data.get("source_material_id") or asr.get("source_material_id"),
            "audio_path": data.get("audio_path") or asr.get("audio_path"),
            "parent_audio_path": data.get("parent_audio_path") or asr.get("parent_audio_path"),
            "source_text": data.get("source_material_text") or asr.get("source_material_text"),
            "segments": [
                {
                    "start": float(item["start"]),
                    "end": float(item["end"]),
                    "text": str(item.get("text", "")),
                }
                for item in segments
                if float(item["end"]) > float(item["start"])
            ],
        }
        out_path = out_dir / f"{asset_id}.units.draft.json"
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"synced {path} -> {out_path} ({len(payload['segments'])} segments)")
        count += 1
    print(f"synced={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
