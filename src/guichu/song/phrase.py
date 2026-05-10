from __future__ import annotations

from guichu.models import NoteSlot, PhraseSlot


def group_slots_into_phrases(slots: list[NoteSlot], beats_per_phrase: int = 16, bpm: float | None = None) -> list[PhraseSlot]:
    if not slots:
        return []
    if bpm:
        phrase_len = (60.0 / bpm) * beats_per_phrase
    else:
        phrase_len = max(2.0, (slots[-1].end_sec - slots[0].start_sec) / max(1, len(slots) // 8))
    phrase_map: dict[int, list[NoteSlot]] = {}
    origin = slots[0].start_sec
    for slot in slots:
        phrase_index = int((slot.start_sec - origin) / phrase_len)
        phrase_map.setdefault(phrase_index, []).append(slot)
    phrases: list[PhraseSlot] = []
    for phrase_index, phrase_slots in sorted(phrase_map.items()):
        phrase_id = f"phrase_{phrase_index:03d}"
        for slot in phrase_slots:
            slot.phrase_id = phrase_id
        start = min(slot.start_sec for slot in phrase_slots)
        end = max(slot.end_sec for slot in phrase_slots)
        phrases.append(
            PhraseSlot(
                phrase_id=phrase_id,
                start_sec=start,
                end_sec=end,
                duration_sec=end - start,
                slots=[slot.slot_id for slot in phrase_slots],
                accent_profile=[slot.accent for slot in phrase_slots],
                pitch_profile=[slot.pitch_midi for slot in phrase_slots if slot.pitch_midi is not None],
            )
        )
    return phrases
