from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from guichu.audio_io import sec_to_sample
from guichu.models import Segment


def estimate_vowel_region(start: float, end: float) -> tuple[float, float]:
    dur = end - start
    attack_end = start + min(0.08, dur * 0.35)
    vowel_start = attack_end
    vowel_end = start + dur * 0.85
    return vowel_start, vowel_end


def crop(y: np.ndarray, sr: int, start_sec: float, end_sec: float) -> np.ndarray:
    start = min(len(y), sec_to_sample(start_sec, sr))
    end = min(len(y), sec_to_sample(end_sec, sr))
    if end <= start:
        return np.zeros(0, dtype=np.float32)
    return np.asarray(y[start:end], dtype=np.float32)


def stable_id(*parts: object, prefix: str = "seg") -> str:
    digest = hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def segments_from_lab(
    lab_data: dict,
    source_id: str,
    source_path: str,
    fallback_tags: list[str],
) -> list[Segment]:
    segments: list[Segment] = []
    for index, item in enumerate(lab_data.get("segments", [])):
        start = float(item["start_sec"])
        end = float(item["end_sec"])
        vowel_start, vowel_end = estimate_vowel_region(start, end)
        segment_id = item.get("segment_id") or stable_id(source_id, index, start, end)
        segments.append(
            Segment(
                segment_id=segment_id,
                source_id=source_id,
                source_path=source_path,
                type=item.get("type", "syllable"),
                text=item.get("text", ""),
                tags=item.get("tags") or fallback_tags,
                start_sec=start,
                end_sec=end,
                duration_sec=end - start,
                attack_start_sec=start,
                vowel_start_sec=item.get("vowel_start_sec", vowel_start),
                vowel_end_sec=item.get("vowel_end_sec", vowel_end),
                tail_end_sec=item.get("tail_end_sec", end),
                recognizability=float(item.get("recognizability", 0.7)),
                stretchability=float(item.get("stretchability", 0.6)),
                repeatability=float(item.get("repeatability", 0.5)),
                roughness=float(item.get("roughness", 0.5)),
                popularity=float(item.get("popularity", 0.0)),
            )
        )
    return segments


def rough_segments_from_text(
    source_id: str,
    source_path: str,
    duration_sec: float,
    text: str,
    tags: list[str],
    min_segment_sec: float = 0.035,
    max_segment_sec: float = 8.0,
) -> list[Segment]:
    cleaned = [ch for ch in text.strip() if not ch.isspace()]
    if not cleaned:
        cleaned = [Path(source_path).stem]
    count = max(1, len(cleaned))
    slot = max(min_segment_sec, duration_sec / count)
    segments: list[Segment] = []
    for index, token in enumerate(cleaned):
        start = min(duration_sec, index * slot)
        end = min(duration_sec, (index + 1) * slot)
        if end - start < min_segment_sec:
            continue
        if end - start > max_segment_sec:
            end = start + max_segment_sec
        vowel_start, vowel_end = estimate_vowel_region(start, end)
        segments.append(
            Segment(
                segment_id=stable_id(source_id, index, token, start, end),
                source_id=source_id,
                source_path=source_path,
                type="syllable" if count > 1 else "chunk",
                text=token,
                tags=tags,
                start_sec=start,
                end_sec=end,
                duration_sec=end - start,
                attack_start_sec=start,
                vowel_start_sec=vowel_start,
                vowel_end_sec=vowel_end,
                tail_end_sec=end,
                recognizability=0.45,
                stretchability=0.45,
                repeatability=0.45,
                roughness=0.55,
            )
        )
    if not segments:
        start, end = 0.0, min(duration_sec, max_segment_sec)
        vowel_start, vowel_end = estimate_vowel_region(start, end)
        segments.append(
            Segment(
                segment_id=stable_id(source_id, "chunk", start, end),
                source_id=source_id,
                source_path=source_path,
                type="chunk",
                text=text or source_id,
                tags=tags,
                start_sec=start,
                end_sec=end,
                duration_sec=end - start,
                attack_start_sec=start,
                vowel_start_sec=vowel_start,
                vowel_end_sec=vowel_end,
                tail_end_sec=end,
            )
        )
    return segments
