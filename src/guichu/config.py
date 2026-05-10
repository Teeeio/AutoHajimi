from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_yaml(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    return load_yaml(path or PROJECT_ROOT / "config" / "default.yaml")


def load_styles(path: str | Path | None = None) -> dict[str, Any]:
    return load_yaml(path or PROJECT_ROOT / "config" / "styles.yaml")


def load_style(style_name: str, path: str | Path | None = None) -> dict[str, Any]:
    styles = load_styles(path)
    if style_name not in styles:
        available = ", ".join(sorted(styles))
        raise ValueError(f"Unknown style {style_name!r}; available: {available}")
    style = dict(styles[style_name])
    style["name"] = style_name
    return style
