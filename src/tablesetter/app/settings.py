from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TransformSettings:
    modify_text: bool = False
