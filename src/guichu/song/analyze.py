from __future__ import annotations

from pathlib import Path

from guichu.audio_io import load_audio
from guichu.jsonio import model_to_dict, write_json
from guichu.models import NoteSlot, SongAnalysis
from guichu.song.beat import analyze_beats
from guichu.song.midi import midi_to_slots
from guichu.song.phrase import group_slots_into_phrases


def grid_to_slots(duration_sec: float, bpm: float, grid: str = "16th") -> list[NoteSlot]:
    if grid not in {"8th", "16th"}:
        raise ValueError("grid must be 8th or 16th")
    beat = 60.0 / bpm
    step = beat / (2.0 if grid == "8th" else 4.0)
    slots: list[NoteSlot] = []
    index = 0
    t = 0.0
    while t < duration_sec:
        end = min(duration_sec, t + step * 0.9)
        if end > t:
            role = "downbeat" if abs(t % (beat * 4.0)) < 1e-6 else "fast_note"
            slots.append(
                NoteSlot(
                    slot_id=f"slot_grid_{index:05d}",
                    start_sec=t,
                    end_sec=end,
                    duration_sec=end - t,
                    beat_index=int(t / beat),
                    bar_index=int(t / (beat * 4.0)),
                    pitch_midi=None,
                    accent=0.8 if role == "downbeat" else 0.45,
                    role=role,
                )
            )
        index += 1
        t += step
    return slots


def analyze_song(
    song_path: str | Path,
    *,
    midi_path: str | Path | None = None,
    bpm: float | None = None,
    midi_track: int | None = None,
    grid: str = "16th",
    out_path: str | Path | None = None,
) -> SongAnalysis:
    y, sr = load_audio(song_path, sr=44100, mono=True)
    duration_sec = len(y) / float(sr)
    beat_analysis = analyze_beats(song_path, bpm=bpm)
    effective_bpm = bpm or beat_analysis.bpm
    if midi_path:
        slots = midi_to_slots(midi_path, bpm=effective_bpm, track_index=midi_track)
    else:
        slots = grid_to_slots(duration_sec, effective_bpm, grid=grid)
    phrases = group_slots_into_phrases(slots, bpm=effective_bpm)
    analysis = SongAnalysis(
        song_path=str(song_path),
        bpm=effective_bpm,
        duration_sec=max(duration_sec, max((slot.end_sec for slot in slots), default=duration_sec)),
        slots=slots,
        phrases=phrases,
        beat_analysis=beat_analysis,
        metadata={"midi_path": str(midi_path) if midi_path else None, "grid": grid},
    )
    if out_path:
        write_json(out_path, model_to_dict(analysis))
    return analysis
