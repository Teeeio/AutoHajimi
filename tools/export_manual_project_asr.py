from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    asr = data.get("asr")
    if not isinstance(asr, dict) or not isinstance(asr.get("segments"), list):
        raise SystemExit("manual project JSON does not contain asr.segments")

    segments = []
    for item in asr["segments"]:
        start = float(item["start"])
        end = float(item["end"])
        text = str(item.get("text", "")).strip()
        if end <= start:
            continue
        segments.append({"start": round(start, 6), "end": round(end, 6), "text": text})

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"segments": segments}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"segments={len(segments)}")
    print(f"out={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
