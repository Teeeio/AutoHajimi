from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

import mido
import numpy as np

from guichu.audio_io import write_audio
from guichu.config import load_style
from guichu.corpus.ingest import ingest_corpus
from guichu.dsp.render import render_timeline
from guichu.export.rpp import export_rpp
from guichu.models import SongAnalysis
from guichu.planning.timeline import plan_timelines
from guichu.song.analyze import analyze_song


def _tone(freq: float, duration: float, sr: int = 44100) -> np.ndarray:
    t = np.linspace(0.0, duration, int(sr * duration), endpoint=False)
    return (0.35 * np.sin(2.0 * np.pi * freq * t)).astype(np.float32)


def _write_midi(path: Path) -> None:
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(120), time=0))
    notes = [60, 62, 64, 67, 72, 67, 64, 62]
    for note in notes:
        track.append(mido.Message("note_on", note=note, velocity=96, time=0))
        track.append(mido.Message("note_off", note=note, velocity=0, time=240))
        track.append(mido.Message("note_on", note=note, velocity=0, time=0))
    mid.save(path)


def test_end_to_end_mvp_flow() -> None:
    tmp_path = Path(".tmp") / f"test_mvp_{uuid.uuid4().hex}"
    if tmp_path.exists():
        shutil.rmtree(tmp_path)
    tmp_path.mkdir(parents=True)
    raw = tmp_path / "raw"
    raw.mkdir()
    sample_path = raw / "hakimi.wav"
    write_audio(sample_path, _tone(440, 1.2), 44100)
    (raw / "hakimi.json").write_text(
        json.dumps(
            {
                "source_id": "hakimi",
                "text": "哈基米",
                "tags": ["哈基米"],
                "license_status": "authorized",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (raw / "hakimi.lab.json").write_text(
        json.dumps(
            {
                "segments": [
                    {"text": "哈", "type": "syllable", "start_sec": 0.00, "end_sec": 0.25, "repeatability": 0.9},
                    {"text": "基", "type": "syllable", "start_sec": 0.25, "end_sec": 0.50, "stretchability": 0.8},
                    {"text": "米", "type": "syllable", "start_sec": 0.50, "end_sec": 0.80, "recognizability": 0.8},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    sources, segments = ingest_corpus(raw, tmp_path / "corpus")
    assert len(sources) == 1
    assert len(segments) == 3
    assert all(Path(segment.source_path).exists() for segment in segments)

    song_path = tmp_path / "song.wav"
    midi_path = tmp_path / "song.mid"
    write_audio(song_path, _tone(220, 3.0), 44100)
    _write_midi(midi_path)
    analysis = analyze_song(song_path, midi_path=midi_path, bpm=120, out_path=tmp_path / "song_analysis.json")
    assert isinstance(SongAnalysis.model_validate_json((tmp_path / "song_analysis.json").read_text()), SongAnalysis)
    assert len(analysis.slots) == 8
    assert analysis.phrases

    timelines = plan_timelines(analysis, segments, style=load_style("hard_mad"), top_k=3)
    assert len(timelines) == 3
    assert all(timeline.events for timeline in timelines)
    assert any(event.track == "machine_gun" for event in timelines[0].events)

    out = tmp_path / "out"
    report = render_timeline(timelines[0], out)
    assert Path(report.output_files["final"]).exists()
    assert report.event_count > 0

    rpp = out / "project.rpp"
    export_rpp(timelines[0], rpp)
    text = rpp.read_text(encoding="utf-8")
    assert "<REAPER_PROJECT" in text
    assert "<SOURCE WAVE" in text
    assert "segment_audio" in text
