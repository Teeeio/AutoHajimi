from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path


def read_project(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def segments_of(project: dict) -> list[dict]:
    return list(project.get("asr", {}).get("segments", []))


def compact_text(text: str) -> str:
    return "".join(str(text).split())


def is_short(seg: dict) -> bool:
    return float(seg["end"]) - float(seg["start"]) <= 1.35 or len(compact_text(seg.get("text", ""))) <= 4


def can_merge(prev: dict, cur: dict, *, max_gap: float, max_duration: float, max_chars: int) -> bool:
    gap = float(cur["start"]) - float(prev["end"])
    if gap < -0.25 or gap > max_gap:
        return False
    duration = max(float(prev["end"]), float(cur["end"])) - float(prev["start"])
    if duration > max_duration:
        return False
    text = compact_text(prev.get("text", "")) + compact_text(cur.get("text", ""))
    if len(text) > max_chars:
        return False
    if not is_short(prev) and not is_short(cur):
        return False
    return True


def merge_longer(segments: list[dict], *, max_gap: float, max_duration: float, max_chars: int) -> list[dict]:
    ordered = sorted(segments, key=lambda item: (float(item["start"]), float(item["end"])))
    out: list[dict] = []
    for seg in ordered:
        item = {
            "start": float(seg["start"]),
            "end": float(seg["end"]),
            "text": str(seg.get("text", "")),
            "source_units": seg.get("source_units") or [
                {"start": float(seg["start"]), "end": float(seg["end"]), "text": str(seg.get("text", ""))}
            ],
        }
        if out and can_merge(out[-1], item, max_gap=max_gap, max_duration=max_duration, max_chars=max_chars):
            prev = out[-1]
            prev["end"] = max(float(prev["end"]), float(item["end"]))
            prev["text"] = compact_text(prev["text"]) + compact_text(item["text"])
            prev["source_units"].extend(item["source_units"])
        else:
            out.append(item)
    return [
        {
            "start": round(float(item["start"]), 6),
            "end": round(float(item["end"]), 6),
            "text": item["text"],
            "source_units": item["source_units"],
        }
        for item in out
    ]


def track_from_segments(name: str, label: str, segments: list[dict], source_material_id: str | None) -> dict:
    return {
        "name": name,
        "label": label,
        "segments": [
            {
                "start": float(seg["start"]),
                "end": float(seg["end"]),
                "text": str(seg.get("text", "")),
                "source_material_id": source_material_id,
                "source_units": seg.get("source_units", []),
            }
            for seg in segments
            if float(seg["end"]) > float(seg["start"])
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--short-dir", default="data/json")
    parser.add_argument("--medium-dir", default="data/json_long_units")
    parser.add_argument("--out-dir", default="data/json_unit_tracks")
    parser.add_argument("--max-gap", type=float, default=0.55)
    parser.add_argument("--max-duration", type=float, default=7.0)
    parser.add_argument("--max-chars", type=int, default=32)
    args = parser.parse_args()

    short_dir = Path(args.short_dir)
    medium_dir = Path(args.medium_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for short_path in sorted(short_dir.glob("p1_*.manual.units.project.json")):
        asset_id = short_path.name.split(".")[0]
        medium_path = medium_dir / f"{asset_id}.manual.long_units.project.json"
        short_project = read_project(short_path)
        medium_project = read_project(medium_path) if medium_path.exists() else short_project
        source_material_id = short_project.get("source_material_id") or short_project.get("asr", {}).get("source_material_id")
        medium_segments = segments_of(medium_project)
        long_segments = merge_longer(
            medium_segments,
            max_gap=args.max_gap,
            max_duration=args.max_duration,
            max_chars=args.max_chars,
        )
        output = {
            "version": 1,
            "mode": "unit_tracks",
            "asset_id": asset_id,
            "source_id": short_project.get("source_id"),
            "part": short_project.get("part"),
            "audio_path": short_project.get("audio_path") or short_project.get("asr", {}).get("audio_path"),
            "parent_audio_path": short_project.get("parent_audio_path") or short_project.get("asr", {}).get("parent_audio_path"),
            "source_material_id": source_material_id,
            "source_material_text": short_project.get("source_material_text") or short_project.get("asr", {}).get("source_material_text"),
            "derived_from": {
                "short": short_path.as_posix(),
                "medium": medium_path.as_posix() if medium_path.exists() else None,
            },
            "tracks": [
                track_from_segments("short", "短", segments_of(short_project), source_material_id),
                track_from_segments("medium", "中", medium_segments, source_material_id),
                track_from_segments("long", "长", long_segments, source_material_id),
            ],
        }
        out_path = out_dir / f"{asset_id}.manual.unit_tracks.project.json"
        out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{asset_id}: short={len(output['tracks'][0]['segments'])} medium={len(output['tracks'][1]['segments'])} long={len(output['tracks'][2]['segments'])}")
        count += 1
    print(f"written={count}")
    print(f"out_dir={out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
