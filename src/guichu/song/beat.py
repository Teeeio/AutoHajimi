from __future__ import annotations

from pathlib import Path

from guichu.audio_io import load_audio
from guichu.models import BeatAnalysis


def analyze_beats(song_path: str | Path, bpm: float | None = None) -> BeatAnalysis:
    y, sr = load_audio(song_path, sr=44100, mono=True)
    duration = len(y) / float(sr)
    if bpm is None:
        try:
            import librosa

            tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
            bpm = float(tempo)
            beat_times = [float(t) for t in librosa.frames_to_time(beats, sr=sr)]
        except Exception:
            bpm = 120.0
            beat = 60.0 / bpm
            beat_times = [i * beat for i in range(int(duration / beat) + 1)]
    else:
        beat = 60.0 / bpm
        beat_times = [i * beat for i in range(int(duration / beat) + 1)]
    downbeats = beat_times[::4]
    return BeatAnalysis(bpm=float(bpm), beat_times=beat_times, downbeat_times=downbeats)
