from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceAudio(BaseModel):
    source_id: str
    path: str
    wav_path: str | None = None
    text: str | None = None
    tags: list[str] = Field(default_factory=list)
    license_status: Literal["authorized", "owned", "public_domain", "unknown"]
    speaker: str | None = None
    created_at: str | None = None
    notes: str | None = None


class Segment(BaseModel):
    segment_id: str
    source_id: str
    source_path: str
    type: Literal["chunk", "phrase", "syllable", "vowel", "transient", "sfx"]
    text: str
    tags: list[str] = Field(default_factory=list)

    start_sec: float
    end_sec: float
    duration_sec: float

    attack_start_sec: float | None = None
    vowel_start_sec: float | None = None
    vowel_end_sec: float | None = None
    tail_end_sec: float | None = None

    pitch_center_hz: float | None = None
    energy_rms: float | None = None
    transient_strength: float | None = None
    voiced_ratio: float | None = None

    recognizability: float = 0.5
    stretchability: float = 0.5
    repeatability: float = 0.5
    roughness: float = 0.5

    graph_cluster: str | None = None
    popularity: float = 0.0

    @model_validator(mode="after")
    def validate_times(self) -> "Segment":
        if self.end_sec <= self.start_sec:
            raise ValueError("segment end_sec must be greater than start_sec")
        expected = self.end_sec - self.start_sec
        if abs(self.duration_sec - expected) > 1e-3:
            self.duration_sec = expected
        return self


class NoteSlot(BaseModel):
    slot_id: str
    phrase_id: str | None = None
    start_sec: float
    end_sec: float
    duration_sec: float
    beat_index: int | None = None
    beat_phase: float | None = None
    bar_index: int | None = None
    pitch_midi: float | None = None
    accent: float = 0.5
    role: Literal["normal", "downbeat", "long_note", "fast_note", "ending"] = "normal"

    @model_validator(mode="after")
    def validate_times(self) -> "NoteSlot":
        if self.end_sec <= self.start_sec:
            raise ValueError("slot end_sec must be greater than start_sec")
        self.duration_sec = self.end_sec - self.start_sec
        return self


class PhraseSlot(BaseModel):
    phrase_id: str
    start_sec: float
    end_sec: float
    duration_sec: float
    slots: list[str]
    section: str | None = None
    accent_profile: list[float] = Field(default_factory=list)
    pitch_profile: list[float] = Field(default_factory=list)


class TimelineEvent(BaseModel):
    event_id: str
    track: str
    segment_id: str
    source_path: str

    timeline_start_sec: float
    timeline_end_sec: float
    event_duration_sec: float

    source_start_sec: float
    source_end_sec: float

    gain_db: float = 0.0
    pan: float = 0.0

    pitch_shift_semitones: float = 0.0
    playrate: float = 1.0
    stretch_mode: Literal[
        "classic_playrate",
        "modern_stretch",
        "loop_vowel",
        "hard_repeat",
        "none",
    ] = "classic_playrate"

    fade_in_sec: float = 0.002
    fade_out_sec: float = 0.006
    reverse: bool = False

    manualness_applied: float = 0.0
    tags: list[str] = Field(default_factory=list)
    debug: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_times(self) -> "TimelineEvent":
        if self.timeline_end_sec <= self.timeline_start_sec:
            raise ValueError("event timeline_end_sec must be greater than timeline_start_sec")
        if self.source_end_sec <= self.source_start_sec:
            raise ValueError("event source_end_sec must be greater than source_start_sec")
        self.event_duration_sec = self.timeline_end_sec - self.timeline_start_sec
        if self.playrate <= 0:
            raise ValueError("event playrate must be positive")
        return self


class Timeline(BaseModel):
    project_id: str
    sample_rate: int = 44100
    bpm: float | None = None
    duration_sec: float
    style: str
    tracks: list[str]
    events: list[TimelineEvent]
    source_song_path: str | None = None
    accompaniment_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("tracks")
    @classmethod
    def tracks_unique(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            if item not in seen:
                seen.append(item)
        return seen


class BeatAnalysis(BaseModel):
    bpm: float
    beat_times: list[float]
    downbeat_times: list[float] = Field(default_factory=list)


class SongAnalysis(BaseModel):
    song_path: str
    bpm: float | None = None
    duration_sec: float
    slots: list[NoteSlot]
    phrases: list[PhraseSlot]
    beat_analysis: BeatAnalysis | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RenderReport(BaseModel):
    project_id: str
    output_files: dict[str, str]
    event_count: int
    used_sources: dict[str, str] = Field(default_factory=dict)
    used_segments: dict[str, int] = Field(default_factory=dict)
    estimated_peak_db: float | None = None
    clip_count: int = 0
    long_chunk_count: int = 0
    machine_gun_count: int = 0
    warnings: list[str] = Field(default_factory=list)
