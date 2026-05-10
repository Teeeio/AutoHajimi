from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, TypeVar

from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)


def model_to_dict(model: BaseModel) -> dict:
    return model.model_dump(mode="json")


def write_json(path: str | Path, data: object) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def read_json(path: str | Path) -> object:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_jsonl(path: str | Path, items: Iterable[BaseModel]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for item in items:
            handle.write(json.dumps(model_to_dict(item), ensure_ascii=False))
            handle.write("\n")


def read_jsonl(path: str | Path, model_type: type[T]) -> list[T]:
    items: list[T] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                items.append(model_type.model_validate_json(line))
    return items
