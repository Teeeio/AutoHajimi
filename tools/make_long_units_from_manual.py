from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path


REPEATABLE_TEXTS = {
    "哈基米",
    "哈吉米",
    "阿西噶",
    "胖宝宝",
    "叮咚鸡",
    "诶呦喂",
    "哎呦喂",
    "我草",
    "欧耶",
    "呵",
    "啊",
}


def clean_text(text: str) -> str:
    return "".join(str(text).split())


def can_merge(prev: dict, cur: dict, max_gap: float, max_duration: float, max_chars: int) -> bool:
    prev_text = clean_text(prev.get("text", ""))
    cur_text = clean_text(cur.get("text", ""))
    if not prev_text or prev_text != cur_text:
        return False
    if prev_text not in REPEATABLE_TEXTS and len(prev_text) > 3:
        return False
    gap = float(cur["start"]) - float(prev["end"])
    if gap > max_gap:
        return False
    merged_duration = float(cur["end"]) - float(prev["start"])
    if merged_duration > max_duration:
        return False
    merged_chars = len(clean_text(prev.get("text", "")) + clean_text(cur.get("text", "")))
    return merged_chars <= max_chars


def merge_segments(segments: list[dict], max_gap: float, max_duration: float, max_chars: int) -> list[dict]:
    ordered = sorted(segments, key=lambda item: (float(item["start"]), float(item["end"])))
    merged: list[dict] = []
    for seg in ordered:
        item = {
            "start": float(seg["start"]),
            "end": float(seg["end"]),
            "text": str(seg.get("text", "")),
            "source_units": [
                {
                    "start": float(seg["start"]),
                    "end": float(seg["end"]),
                    "text": str(seg.get("text", "")),
                }
            ],
        }
        if merged and can_merge(merged[-1], item, max_gap, max_duration, max_chars):
            prev = merged[-1]
            prev["end"] = max(float(prev["end"]), float(item["end"]))
            prev["text"] = f"{clean_text(prev['text'])}{clean_text(item['text'])}"
            prev["source_units"].extend(item["source_units"])
        else:
            merged.append(item)
    return [
        {
            "start": round(float(item["start"]), 6),
            "end": round(float(item["end"]), 6),
            "text": item["text"],
            "source_units": item["source_units"],
        }
        for item in merged
        if float(item["end"]) > float(item["start"])
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default="data/json")
    parser.add_argument("--out-dir", default="data/json_long_units")
    parser.add_argument("--max-gap", type=float, default=0.35)
    parser.add_argument("--max-duration", type=float, default=4.0)
    parser.add_argument("--max-chars", type=int, default=18)
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for path in sorted(input_dir.glob("p1_*.manual.units.project.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        segments = data.get("asr", {}).get("segments", [])
        long_segments = merge_segments(segments, args.max_gap, args.max_duration, args.max_chars)
        output = copy.deepcopy(data)
        output["mode"] = "long_unit"
        output["derived_from"] = path.as_posix()
        output["merge_policy"] = {
            "type": "repeat_adjacent_same_text",
            "max_gap": args.max_gap,
            "max_duration": args.max_duration,
            "max_chars": args.max_chars,
        }
        output.setdefault("asr", {})
        output["asr"]["segments"] = [
            {
                "start": item["start"],
                "end": item["end"],
                "text": item["text"],
                "source_material_id": data.get("source_material_id"),
                "source_units": item["source_units"],
            }
            for item in long_segments
        ]
        output.setdefault("lab", {})
        output["lab"]["segments"] = [
            {
                "text": item["text"],
                "type": "phrase" if float(item["end"]) - float(item["start"]) > 0.8 else "syllable",
                "start_sec": item["start"],
                "end_sec": item["end"],
                "recognizability": 0.7,
                "stretchability": 0.55 if float(item["end"]) - float(item["start"]) > 0.4 else 0.35,
                "repeatability": 0.7 if len(item["source_units"]) > 1 else 0.5,
                "roughness": 0.6,
                "source_units": item["source_units"],
            }
            for item in long_segments
        ]
        out_path = out_dir / path.name.replace(".manual.units.", ".manual.long_units.")
        out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{path.name}: {len(segments)} -> {len(long_segments)}")
        written += 1
    print(f"written={written}")
    print(f"out_dir={out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
