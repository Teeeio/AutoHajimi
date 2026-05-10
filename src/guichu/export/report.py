from __future__ import annotations

from pathlib import Path

from guichu.jsonio import model_to_dict, write_json
from guichu.models import RenderReport


def write_report(report: RenderReport, path: str | Path) -> None:
    write_json(path, model_to_dict(report))
