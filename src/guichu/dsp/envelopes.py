from __future__ import annotations

import numpy as np


def apply_fade(y: np.ndarray, sr: int, fade_in_sec: float, fade_out_sec: float) -> np.ndarray:
    out = np.asarray(y, dtype=np.float32).copy()
    if out.size == 0:
        return out
    n = out.shape[0]
    fade_in = min(n, max(0, int(round(fade_in_sec * sr))))
    fade_out = min(n, max(0, int(round(fade_out_sec * sr))))
    if fade_in > 0:
        ramp = np.linspace(0.0, 1.0, fade_in, endpoint=True, dtype=np.float32)
        out[:fade_in] *= ramp if out.ndim == 1 else ramp[:, None]
    if fade_out > 0:
        ramp = np.linspace(1.0, 0.0, fade_out, endpoint=True, dtype=np.float32)
        out[n - fade_out :] *= ramp if out.ndim == 1 else ramp[:, None]
    return out


def limit_peak(y: np.ndarray, peak: float = 0.912) -> tuple[np.ndarray, int]:
    out = np.asarray(y, dtype=np.float32)
    clip_count = int(np.count_nonzero(np.abs(out) > peak))
    max_abs = float(np.max(np.abs(out))) if out.size else 0.0
    if max_abs > peak and max_abs > 0:
        out = out * (peak / max_abs)
    return np.clip(out, -peak, peak).astype(np.float32), clip_count
