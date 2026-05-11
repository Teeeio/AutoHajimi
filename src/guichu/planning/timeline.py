from __future__ import annotations

import random
from pathlib import Path

from guichu.corpus.ingest import load_segments
from guichu.jsonio import model_to_dict, read_json, write_json
from guichu.models import SongAnalysis, Timeline
from guichu.planning.patterns import (
    TRACK_LONG,
    TRACK_MACHINE_GUN,
    TRACK_MAIN,
    choose_segment,
    make_event_from_slot,
    propose_machine_gun_events,
)


def plan_timelines(
    analysis: SongAnalysis,
    segments: list,
    *,
    style: dict,
    top_k: int = 3,
    seed: int = 1234,
) -> list[Timeline]:
    if not analysis.slots:
        raise ValueError("Song analysis contains no slots")
    if not segments:
        raise ValueError("Corpus contains no segments")
    timelines: list[Timeline] = []
    manualness = float(style.get("manualness", 0.5))
    bpm = float(analysis.bpm or 120.0)
    for variant in range(top_k):
        rng = random.Random(seed + variant)
        events = []
        event_index = 1
        for slot in analysis.slots:
            segment = choose_segment(segments, slot, rng=rng, style=style, variant=variant)
            events.append(
                make_event_from_slot(
                    segment,
                    slot,
                    event_index=event_index,
                    manualness=manualness,
                    style=style,
                    rng=rng,
                )
            )
            event_index += 1
        if analysis.phrases:
            phrase = max(analysis.phrases, key=lambda p: p.duration_sec)
            mg_start = phrase.start_sec
            mg_end = min(phrase.end_sec, mg_start + (60.0 / bpm) * 2.0)
            events.extend(
                propose_machine_gun_events(
                    segments,
                    mg_start,
                    mg_end,
                    bpm=bpm,
                    event_start_index=event_index,
                    manualness=manualness,
                    rng=rng,
                )
            )
        events = sorted(events, key=lambda event: (event.timeline_start_sec, event.track))
        for index, event in enumerate(events, start=1):
            event.event_id = f"evt_{index:06d}"
        timelines.append(
            Timeline(
                project_id=f"candidate_{variant + 1:02d}",
                sample_rate=44100,
                bpm=analysis.bpm,
                duration_sec=max(analysis.duration_sec, max(event.timeline_end_sec for event in events)),
                style=str(style.get("name", "custom")),
                tracks=[TRACK_MAIN, TRACK_MACHINE_GUN, TRACK_LONG],
                events=events,
                source_song_path=analysis.song_path,
                metadata={
                    "generator": "hajimi-guichu-autotuner",
                    "version": "0.1.0",
                    "variant": variant + 1,
                    "seed": seed + variant,
                },
            )
        )
    return timelines


def plan_from_files(
    analysis_path: str | Path,
    corpus_dir: str | Path,
    out_dir: str | Path,
    *,
    style: dict,
    top_k: int = 3,
    seed: int = 1234,
) -> list[Timeline]:
    analysis = SongAnalysis.model_validate(read_json(analysis_path))
    segments = load_segments(corpus_dir)
    timelines = plan_timelines(analysis, segments, style=style, top_k=top_k, seed=seed)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scores = []
    for index, timeline in enumerate(timelines, start=1):
        timeline_path = out_dir / f"timeline_{index:03d}.json"
        write_json(timeline_path, model_to_dict(timeline))
        scores.append(
            {
                "timeline": str(timeline_path),
                "event_count": len(timeline.events),
                "machine_gun_count": sum(1 for event in timeline.events if event.track == TRACK_MACHINE_GUN),
            }
        )
    write_json(out_dir / "scores.json", {"scores": scores})
    return timelines
