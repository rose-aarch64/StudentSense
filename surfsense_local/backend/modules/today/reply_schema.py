"""A move the Today chat's agent asks for, named by the user's own words."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelAction:
    action: str
    workspace: str | None
    title: str | None
    titles: tuple[str, ...]
    all: bool
