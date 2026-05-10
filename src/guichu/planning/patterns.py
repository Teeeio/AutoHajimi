from __future__ import annotations

import random

from guichu.dsp.stretch import semitone_to_rate
from guichu.models import NoteSlot, Segment, TimelineEvent
from guichu.planning.scoring import score_segment_for_slot


TRACK_MAIN = "main_meme"
TRACK_MACHINE_GUN = "machine_gun"
TRACK_LONG = "long_chunk"


def choose_segment(
    segments: list[Segment],
    slot: NoteSlot,
    *,
    rng: random.Random,
    style: dict,
    variant: int = 0,
) -> Segment:
    syllables = [seg for seg in segments if seg.type in {"syllable", "vowel", "phrase", "chunk"}]
    if not syllables:
        raise ValueError("No usable segments in corpus")
    scored = sorted(
        syllables,
        key=lambda seg: score_segment_for_slot(seg, slot, float(style.get("roughness_weight", 0.1))),
        reverse=True,
    )
    pool_size = min(len(scored), max(1, 3 + variant))
    return rng.choice(scored[:pool_size])


def make_event_from_slot(
    segment: Segment,
    slot: NoteSlot,
    *,
    event_index: int,
    manualness: float,
    style: dict,
    rng: random.Random,
) -> TimelineEvent:
    pitch_shift = 0.0
    if slot.pitch_midi is not None:
        base_pitch = 60.0
        pitch_shift = max(-12.0, min(12.0, slot.pitch_midi - base_pitch))
        pitch_shift += rng.uniform(-1.0, 1.0) * float(style.get("pitch_jitter_cents", 0.0)) / 100.0
    pitch_rate = semitone_to_rate(pitch_shift)
    duration_rate = segment.duration_sec / max(slot.duration_sec, 1e-6)
    playrate = max(0.25, min(4.0, (pitch_rate * 0.65) + (duration_rate * 0.35)))
    jitter = rng.uniform(-1.0, 1.0) * float(style.get("beat_jitter_ms", 0.0)) / 1000.0
    start = max(0.0, slot.start_sec + jitter)
    end = max(start + 0.01, slot.end_sec + jitter)
    mode = "loop_vowel" if slot.role == "long_note" and segment.stretchability >= 0.4 else "classic_playrate"
    fade_scale = float(style.get("fade_scale", 1.0))
    return TimelineEvent(
        event_id=f"evt_{event_index:06d}",
        track=TRACK_MAIN if mode != "loop_vowel" else TRACK_LONG,
        segment_id=segment.segment_id,
        source_path=segment.source_path,
        timeline_start_sec=start,
        timeline_end_sec=end,
        event_duration_sec=end - start,
        source_start_sec=0.0,
        source_end_sec=segment.duration_sec,
        gain_db=(slot.accent - 0.5) * 3.0,
        pitch_shift_semitones=pitch_shift,
        playrate=playrate,
        stretch_mode=mode,
        fade_in_sec=max(0.001, 0.002 * fade_scale),
        fade_out_sec=max(0.003, 0.006 * fade_scale),
        manualness_applied=manualness,
        tags=[*segment.tags, slot.role],
        debug={
            "pattern_type": "syllable_melody",
            "slot_id": slot.slot_id,
            "score": score_segment_for_slot(segment, slot, float(style.get("roughness_weight", 0.1))),
        },
    )


def propose_machine_gun_events(
    segments: list[Segment],
    start_sec: float,
    end_sec: float,
    *,
    bpm: float,
    event_start_index: int,
    manualness: float,
    rng: random.Random,
) -> list[TimelineEvent]:
    repeatables = sorted(
        segments,
        key=lambda seg: (seg.repeatability, seg.transient_strength or 0.0, -seg.duration_sec),
        reverse=True,
    )
    if not repeatables:
        return []
    segment = repeatables[0]
    beat = 60.0 / bpm
    step = beat / 4.0
    events: list[TimelineEvent] = []
    t = start_sec
    index = event_start_index
    while t < end_sec:
        item_end = min(t + step * 0.75, end_sec)
        if item_end > t:
            shift = (len(events) % 8) * 1.0
            events.append(
                TimelineEvent(
                    event_id=f"evt_{index:06d}",
                    track=TRACK_MACHINE_GUN,
                    segment_id=segment.segment_id,
                    source_path=segment.source_path,
                    timeline_start_sec=t,
                    timeline_end_sec=item_end,
                    event_duration_sec=item_end - t,
                    source_start_sec=0.0,
                    source_end_sec=min(segment.duration_sec, item_end - t),
                    gain_db=-1.0,
                    pitch_shift_semitones=shift,
                    playrate=semitone_to_rate(shift),
                    stretch_mode="classic_playrate",
                    fade_in_sec=0.001,
                    fade_out_sec=0.004,
                    manualness_applied=manualness,
                    tags=[*segment.tags, "machine_gun"],
                    debug={"pattern_type": "machine_gun"},
                )
            )
            index += 1
        t += step
    return events
