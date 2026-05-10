from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from guichu.models import NoteSlot


def _role_for_note(start_sec: float, duration_sec: float, bpm: float | None) -> str:
    if duration_sec < 0.180:
        return "fast_note"
    if duration_sec > 0.500:
        return "long_note"
    if bpm:
        beat = 60.0 / bpm
        if beat > 0 and abs((start_sec % (beat * 4.0))) < 0.035:
            return "downbeat"
    return "normal"


def midi_to_slots(midi_path: str | Path, bpm: float | None = None, track_index: int | None = None) -> list[NoteSlot]:
    try:
        import mido
    except ImportError as exc:
        raise RuntimeError("mido is required for MIDI analysis") from exc

    mid = mido.MidiFile(str(midi_path))
    tempo = mido.bpm2tempo(bpm or 120.0)
    tracks = list(enumerate(mid.tracks))
    if track_index is not None:
        tracks = [(track_index, mid.tracks[track_index])]

    best_slots: list[NoteSlot] = []
    for current_track_index, track in tracks:
        now_ticks = 0
        active: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
        notes: list[tuple[int, int, int, int]] = []
        local_tempo = tempo
        for message in track:
            now_ticks += message.time
            if message.type == "set_tempo":
                local_tempo = message.tempo
            if message.type == "note_on" and message.velocity > 0:
                active[(message.channel, message.note)].append((now_ticks, message.velocity))
            elif message.type in {"note_off", "note_on"}:
                key = (message.channel, message.note)
                if active[key]:
                    start_ticks, velocity = active[key].pop(0)
                    notes.append((start_ticks, now_ticks, message.note, velocity))
        slots: list[NoteSlot] = []
        for index, (start_ticks, end_ticks, note, velocity) in enumerate(notes):
            start_sec = mido.tick2second(start_ticks, mid.ticks_per_beat, local_tempo)
            end_sec = mido.tick2second(end_ticks, mid.ticks_per_beat, local_tempo)
            if end_sec <= start_sec:
                continue
            duration = end_sec - start_sec
            slots.append(
                NoteSlot(
                    slot_id=f"slot_t{current_track_index}_{index:05d}",
                    start_sec=start_sec,
                    end_sec=end_sec,
                    duration_sec=duration,
                    beat_index=int(start_sec / (60.0 / (bpm or 120.0))) if bpm else None,
                    bar_index=int(start_sec / ((60.0 / (bpm or 120.0)) * 4.0)) if bpm else None,
                    pitch_midi=float(note),
                    accent=min(1.0, max(0.1, velocity / 127.0)),
                    role=_role_for_note(start_sec, duration, bpm),
                )
            )
        if len(slots) > len(best_slots):
            best_slots = slots
    if not best_slots:
        raise ValueError(f"MIDI contains no note events: {midi_path}")
    return sorted(best_slots, key=lambda slot: (slot.start_sec, slot.end_sec))
