from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np

from guichu.audio_io import gain_db_to_amp, load_audio, peak_db, sec_to_sample, write_audio
from guichu.dsp.envelopes import apply_fade, limit_peak
from guichu.dsp.slicing import crop
from guichu.dsp.stretch import apply_playrate, loop_vowel_to_duration, resample_to_length
from guichu.jsonio import model_to_dict, read_json, write_json
from guichu.models import RenderReport, Timeline, TimelineEvent


def _render_event(event: TimelineEvent, sr: int) -> np.ndarray:
    y, read_sr = load_audio(event.source_path, sr=sr, mono=True)
    item = crop(y, read_sr, event.source_start_sec, event.source_end_sec)
    if event.reverse:
        item = item[::-1].copy()
    target_samples = sec_to_sample(event.event_duration_sec, sr)
    if event.stretch_mode == "loop_vowel":
        n = len(item)
        attack_end = max(1, int(n * 0.25))
        vowel_end = max(attack_end + 1, int(n * 0.80))
        item = loop_vowel_to_duration(item[:attack_end], item[attack_end:vowel_end], item[vowel_end:], target_samples)
    elif event.stretch_mode in {"classic_playrate", "modern_stretch"}:
        item = apply_playrate(item, event.playrate)
        if len(item) < target_samples:
            item = resample_to_length(item, target_samples)
        else:
            item = item[:target_samples]
    elif event.stretch_mode == "hard_repeat":
        if len(item) == 0:
            item = np.zeros(target_samples, dtype=np.float32)
        else:
            item = np.tile(item, int(np.ceil(target_samples / len(item))))[:target_samples]
    else:
        item = resample_to_length(item, target_samples)
    item = apply_fade(item, sr, event.fade_in_sec, event.fade_out_sec)
    return (item * gain_db_to_amp(event.gain_db)).astype(np.float32)


def render_timeline(
    timeline: Timeline,
    out_dir: str | Path,
    *,
    stems: bool = True,
    limiter_peak_db: float = -0.8,
    master_gain_db: float = -1.5,
) -> RenderReport:
    out_dir = Path(out_dir)
    stems_dir = out_dir / "stems"
    out_dir.mkdir(parents=True, exist_ok=True)
    if stems:
        stems_dir.mkdir(parents=True, exist_ok=True)
    sr = timeline.sample_rate
    total_samples = sec_to_sample(timeline.duration_sec + 0.25, sr)
    track_buffers = {
        track: np.zeros(total_samples, dtype=np.float32)
        for track in timeline.tracks
    }
    warnings: list[str] = []
    used_segments: Counter[str] = Counter()
    for event in timeline.events:
        source_path = Path(event.source_path)
        if not source_path.exists():
            warnings.append(f"missing source_path for {event.event_id}: {event.source_path}")
            continue
        try:
            item = _render_event(event, sr)
        except Exception as exc:
            warnings.append(f"skipped {event.event_id}: {exc}")
            continue
        start = sec_to_sample(event.timeline_start_sec, sr)
        end = min(total_samples, start + len(item))
        if end <= start:
            warnings.append(f"skipped {event.event_id}: zero-length render range")
            continue
        track_buffers.setdefault(event.track, np.zeros(total_samples, dtype=np.float32))
        track_buffers[event.track][start:end] += item[: end - start]
        used_segments[event.segment_id] += 1

    stem_paths: dict[str, str] = {}
    mix = np.zeros(total_samples, dtype=np.float32)
    for track, buffer in track_buffers.items():
        track_audio, _ = limit_peak(buffer, peak=0.98)
        mix += track_audio
        if stems:
            stem_path = stems_dir / f"{track}.wav"
            write_audio(stem_path, track_audio, sr)
            stem_paths[track] = str(stem_path)
    mix *= gain_db_to_amp(master_gain_db)
    limiter_peak = gain_db_to_amp(limiter_peak_db)
    mix, clip_count = limit_peak(mix, peak=limiter_peak)
    final_path = out_dir / "final.wav"
    write_audio(final_path, mix, sr)
    timeline_path = out_dir / "timeline.json"
    write_json(timeline_path, model_to_dict(timeline))
    report = RenderReport(
        project_id=timeline.project_id,
        output_files={
            "final": str(final_path),
            "timeline": str(timeline_path),
            **{f"stem:{track}": path for track, path in stem_paths.items()},
        },
        event_count=len(timeline.events),
        used_segments=dict(used_segments),
        estimated_peak_db=peak_db(mix),
        clip_count=clip_count,
        long_chunk_count=sum(1 for event in timeline.events if event.track == "long_chunk"),
        machine_gun_count=sum(1 for event in timeline.events if event.track == "machine_gun"),
        warnings=warnings,
    )
    write_json(out_dir / "report.json", model_to_dict(report))
    return report


def render_timeline_file(timeline_path: str | Path, out_dir: str | Path, *, stems: bool = True) -> RenderReport:
    timeline = Timeline.model_validate(read_json(timeline_path))
    return render_timeline(timeline, out_dir, stems=stems)
