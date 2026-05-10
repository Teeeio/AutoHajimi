from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def sec_to_sample(sec: float, sr: int) -> int:
    return max(0, int(round(sec * sr)))


def sample_to_sec(sample: int, sr: int) -> float:
    return float(sample) / float(sr)


def load_audio(path: str | Path, sr: int = 44100, mono: bool = True) -> tuple[np.ndarray, int]:
    data, file_sr = sf.read(str(path), dtype="float32", always_2d=False)
    y = np.asarray(data, dtype=np.float32)
    if y.ndim == 2 and mono:
        y = y.mean(axis=1, dtype=np.float32)
    if sr and file_sr != sr:
        from guichu.dsp.stretch import resample_linear

        if y.ndim == 1:
            y = resample_linear(y, file_sr, sr)
        else:
            channels = [resample_linear(y[:, idx], file_sr, sr) for idx in range(y.shape[1])]
            min_len = min(len(ch) for ch in channels)
            y = np.stack([ch[:min_len] for ch in channels], axis=1).astype(np.float32)
        file_sr = sr
    return np.clip(y, -1.0, 1.0).astype(np.float32), file_sr


def write_audio(path: str | Path, y: np.ndarray, sr: int = 44100, subtype: str = "PCM_16") -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    audio = np.asarray(y, dtype=np.float32)
    if np.any(~np.isfinite(audio)):
        raise ValueError(f"audio contains NaN or Inf before writing {path}")
    sf.write(str(output), np.clip(audio, -1.0, 1.0), sr, subtype=subtype)


def ensure_wav(input_path: str | Path, output_path: str | Path, sr: int = 44100) -> str:
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if input_path.suffix.lower() == ".wav":
        y, read_sr = load_audio(input_path, sr=sr, mono=False)
        write_audio(output_path, y, read_sr)
        return str(output_path)

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(input_path),
            "-ar",
            str(sr),
            "-ac",
            "1",
            str(output_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return str(output_path)

    y, read_sr = load_audio(input_path, sr=sr, mono=True)
    write_audio(output_path, y, read_sr)
    return str(output_path)


def peak_db(y: np.ndarray) -> float:
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak <= 1e-12:
        return -120.0
    return 20.0 * float(np.log10(peak))


def gain_db_to_amp(gain_db: float) -> float:
    return float(10.0 ** (gain_db / 20.0))
