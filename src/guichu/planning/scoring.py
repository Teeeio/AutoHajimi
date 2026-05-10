from __future__ import annotations

from guichu.models import NoteSlot, Segment


def score_segment_for_slot(segment: Segment, slot: NoteSlot, roughness_weight: float = 0.1) -> float:
    duration_ratio = min(segment.duration_sec, slot.duration_sec) / max(segment.duration_sec, slot.duration_sec, 1e-6)
    role_bonus = 0.0
    if slot.role == "long_note":
        role_bonus += segment.stretchability * 0.25
    if slot.role in {"fast_note", "downbeat"}:
        role_bonus += segment.repeatability * 0.15
    score = (
        segment.recognizability * 0.42
        + duration_ratio * 0.22
        + segment.repeatability * 0.12
        + segment.stretchability * 0.12
        + segment.roughness * roughness_weight
        + role_bonus
    )
    return max(0.0, min(1.0, score))
