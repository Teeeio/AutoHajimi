from __future__ import annotations

import numpy as np


def semitone_to_rate(semitones: float) -> float:
    return float(2.0 ** (semitones / 12.0))


def resample_to_length(y: np.ndarray, target_samples: int) -> np.ndarray:
    audio = np.asarray(y, dtype=np.float32)
    target_samples = max(0, int(target_samples))
    if target_samples == 0:
        return np.zeros((0,) + audio.shape[1:], dtype=np.float32)
    if audio.shape[0] == 0:
        return np.zeros((target_samples,) + audio.shape[1:], dtype=np.float32)
    if audio.shape[0] == target_samples:
        return audio.copy()
    old_x = np.linspace(0.0, 1.0, audio.shape[0], endpoint=True)
    new_x = np.linspace(0.0, 1.0, target_samples, endpoint=True)
    if audio.ndim == 1:
        return np.interp(new_x, old_x, audio).astype(np.float32)
    channels = [np.interp(new_x, old_x, audio[:, idx]) for idx in range(audio.shape[1])]
    return np.stack(channels, axis=1).astype(np.float32)


def resample_linear(y: np.ndarray, source_sr: int, target_sr: int) -> np.ndarray:
    target_samples = int(round(len(y) * float(target_sr) / float(source_sr)))
    return resample_to_length(y, target_samples)


def apply_playrate(y: np.ndarray, playrate: float) -> np.ndarray:
    if playrate <= 0:
        raise ValueError("playrate must be positive")
    target_samples = max(1, int(round(len(y) / playrate)))
    return resample_to_length(y, target_samples)


def loop_vowel_to_duration(
    attack: np.ndarray,
    vowel: np.ndarray,
    tail: np.ndarray,
    target_samples: int,
    crossfade_samples: int = 96,
) -> np.ndarray:
    target_samples = max(0, int(target_samples))
    if target_samples == 0:
        return np.zeros(0, dtype=np.float32)
    attack = np.asarray(attack, dtype=np.float32)
    vowel = np.asarray(vowel, dtype=np.float32)
    tail = np.asarray(tail, dtype=np.float32)
    if vowel.size == 0:
        base = np.concatenate([attack, tail])
        return resample_to_length(base, target_samples)
    remaining = target_samples - len(attack) - len(tail)
    if remaining <= 0:
        return resample_to_length(np.concatenate([attack, tail]), target_samples)
    repeats = int(np.ceil(remaining / max(1, len(vowel))))
    looped = np.tile(vowel, repeats)[:remaining]
    if crossfade_samples > 0 and len(vowel) > crossfade_samples * 2 and repeats > 1:
        # Keep MVP simple and deterministic: short linear smoothing at loop joins.
        looped = looped.copy()
        for pos in range(len(vowel), len(looped), len(vowel)):
            end = min(pos + crossfade_samples, len(looped))
            start = max(pos - crossfade_samples, 0)
            if end > pos and pos > start:
                looped[start:pos] *= np.linspace(1.0, 0.7, pos - start, dtype=np.float32)
                looped[pos:end] *= np.linspace(0.7, 1.0, end - pos, dtype=np.float32)
    return np.concatenate([attack, looped, tail]).astype(np.float32)[:target_samples]
