from __future__ import annotations

from pathlib import Path

import numpy as np

from guichu.audio_io import ensure_wav, load_audio, write_audio
from guichu.dsp.slicing import crop, rough_segments_from_text, segments_from_lab
from guichu.jsonio import read_json, write_jsonl
from guichu.models import Segment, SourceAudio


AUDIO_EXTENSIONS = {".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aiff", ".aif"}


def _metadata_for_audio(path: Path) -> dict:
    meta_path = path.with_suffix(".json")
    if meta_path.exists():
        data = read_json(meta_path)
        if not isinstance(data, dict):
            raise ValueError(f"Metadata must be an object: {meta_path}")
        return data
    return {
        "text": path.stem,
        "tags": [path.stem],
        "license_status": "unknown",
    }


def _lab_for_audio(path: Path) -> dict | None:
    candidates = [
        path.with_suffix(".lab.json"),
        path.with_name(f"{path.stem}.lab.json"),
    ]
    for candidate in candidates:
        if candidate.exists():
            data = read_json(candidate)
            if not isinstance(data, dict):
                raise ValueError(f"Lab file must be an object: {candidate}")
            return data
    return None


def ingest_corpus(
    input_dir: str | Path,
    out_dir: str | Path,
    *,
    sample_rate: int = 44100,
    auto_segment: bool = True,
    allow_unknown_license: bool = False,
    min_segment_sec: float = 0.035,
    max_segment_sec: float = 8.0,
) -> tuple[list[SourceAudio], list[Segment]]:
    input_dir = Path(input_dir)
    out_dir = Path(out_dir)
    wav_dir = out_dir / "wav"
    segment_dir = out_dir / "segment_audio"
    wav_dir.mkdir(parents=True, exist_ok=True)
    segment_dir.mkdir(parents=True, exist_ok=True)

    sources: list[SourceAudio] = []
    segments: list[Segment] = []
    audio_files = sorted(p for p in input_dir.rglob("*") if p.suffix.lower() in AUDIO_EXTENSIONS)
    for audio_path in audio_files:
        metadata = _metadata_for_audio(audio_path)
        license_status = metadata.get("license_status", "unknown")
        if license_status == "unknown" and not allow_unknown_license:
            continue
        source_id = metadata.get("source_id") or audio_path.stem
        tags = list(metadata.get("tags") or [source_id])
        wav_path = wav_dir / f"{source_id}.wav"
        ensure_wav(audio_path, wav_path, sample_rate)
        source = SourceAudio(
            source_id=source_id,
            path=str(audio_path),
            wav_path=str(wav_path),
            text=metadata.get("text"),
            tags=tags,
            license_status=license_status,
            speaker=metadata.get("speaker"),
            created_at=metadata.get("created_at"),
            notes=metadata.get("notes"),
        )
        sources.append(source)

        y, sr = load_audio(wav_path, sr=sample_rate, mono=True)
        duration_sec = len(y) / float(sr)
        lab = _lab_for_audio(audio_path)
        if lab is not None:
            source_segments = segments_from_lab(lab, source_id, str(wav_path), tags)
        elif auto_segment:
            source_segments = rough_segments_from_text(
                source_id,
                str(wav_path),
                duration_sec,
                metadata.get("text") or source_id,
                tags,
                min_segment_sec=min_segment_sec,
                max_segment_sec=max_segment_sec,
            )
        else:
            source_segments = []

        for segment in source_segments:
            original_start = segment.start_sec
            original_end = segment.end_sec
            seg_audio = crop(y, sr, segment.start_sec, segment.end_sec)
            if seg_audio.size == 0 or np.max(np.abs(seg_audio)) <= 1e-7:
                continue
            segment_path = segment_dir / f"{segment.segment_id}.wav"
            write_audio(segment_path, seg_audio, sr)
            segment.source_path = str(segment_path)
            segment.start_sec = 0.0
            segment.end_sec = len(seg_audio) / float(sr)
            segment.duration_sec = segment.end_sec
            if segment.attack_start_sec is not None:
                segment.attack_start_sec = 0.0
            if segment.vowel_start_sec is not None:
                segment.vowel_start_sec = max(0.0, segment.vowel_start_sec - original_start)
            if segment.vowel_end_sec is not None:
                segment.vowel_end_sec = min(segment.end_sec, segment.vowel_end_sec - original_start)
            segment.tail_end_sec = segment.end_sec
            segments.append(segment)

    write_jsonl(out_dir / "sources.jsonl", sources)
    write_jsonl(out_dir / "segments.jsonl", segments)
    return sources, segments


def load_segments(corpus_dir: str | Path) -> list[Segment]:
    from guichu.jsonio import read_jsonl

    return read_jsonl(Path(corpus_dir) / "segments.jsonl", Segment)
