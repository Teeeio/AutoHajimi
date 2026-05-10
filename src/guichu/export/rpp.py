from __future__ import annotations

from pathlib import Path
from typing import Literal

from guichu.jsonio import read_json
from guichu.models import Timeline


def _escape_path(path: str | Path) -> str:
    return str(path).replace("\\", "/").replace('"', '\\"')


def _item_block(position: float, length: float, source_path: str, playrate: float = 1.0, soffset: float = 0.0) -> str:
    return f'''    <ITEM
      POSITION {position:.9f}
      SNAPOFFS 0
      LENGTH {length:.9f}
      LOOP 0
      ALLTAKES 0
      FADEIN 1 0.002 0 1 0 0
      FADEOUT 1 0.006 0 1 0 0
      <TAKE
        NAME "{Path(source_path).name}"
        SOFFS {soffset:.9f}
        PLAYRATE {playrate:.9f} 1 0 -1 0 0.0025
        <SOURCE WAVE
          FILE "{_escape_path(source_path)}"
        >
      >
    >'''


def export_rpp(
    timeline: Timeline,
    output_path: str | Path,
    *,
    audio_root: str | Path | None = None,
    mode: Literal["stems", "items"] = "items",
) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "<REAPER_PROJECT 0.1 \"6.0\" 1700000000",
        f"  TEMPO {timeline.bpm or 120.0:.9f} 4 4",
        "  RIPPLE 0",
        "  GROUPOVERRIDE 0 0 0",
        "  AUTOXFADE 129",
    ]
    if mode == "stems":
        root = Path(audio_root or output_path.parent)
        for track in timeline.tracks:
            stem_path = root / "stems" / f"{track}.wav"
            lines.extend(
                [
                    "  <TRACK",
                    f'    NAME "{track}"',
                    _item_block(0.0, timeline.duration_sec, str(stem_path)),
                    "  >",
                ]
            )
    else:
        for track in timeline.tracks:
            events = [event for event in timeline.events if event.track == track]
            lines.extend(["  <TRACK", f'    NAME "{track}"'])
            for event in events:
                lines.append(
                    _item_block(
                        event.timeline_start_sec,
                        event.event_duration_sec,
                        event.source_path,
                        event.playrate,
                        event.source_start_sec,
                    )
                )
            lines.append("  >")
    lines.append(">")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_rpp_file(
    timeline_path: str | Path,
    output_path: str | Path,
    *,
    audio_root: str | Path | None = None,
    mode: Literal["stems", "items"] = "items",
) -> None:
    timeline = Timeline.model_validate(read_json(timeline_path))
    export_rpp(timeline, output_path, audio_root=audio_root, mode=mode)
