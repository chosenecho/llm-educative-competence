"""Offline contract for an explicit version selection, not installed in DSH.

Host-supplied data only. The test harness provides immutable view snapshots.
No selector, ID, deletion, or authorization is inferred from chat text.
"""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Ref:
    subject: str
    session: str
    message: str
    revision: int


@dataclass(frozen=True)
class Item:
    ref: Ref
    kind: Literal["user-original", "assistant-draft", "comment"]
    state: Literal["visible", "hidden", "withdrawn", "deleted", "unknown"]
    text: str | None
    parts: int = 1


@dataclass(frozen=True)
class View:
    subject: str
    session: str
    epoch: int
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Selection:
    ref: Ref
    epoch: int
    kind: str


def resolve(view: View, selection: Selection | None) -> tuple[str, str | None]:
    """A failed look-up is terminal for this operation. No model or text fallback."""
    if selection is None:
        return "clarify", None
    ref = selection.ref
    if (not all((view.subject, view.session, ref.message)) or ref.revision < 1 or
            (view.subject, view.session, view.epoch) != (ref.subject, ref.session, selection.epoch)):
        return "unavailable", None
    matches = [item for item in view.items if item.ref == ref]
    if len(matches) != 1:
        return "unavailable", None
    item = matches[0]
    if item.state != "visible" or item.kind not in ("assistant-draft", "user-original"):
        return "unavailable", None
    if item.kind != selection.kind or item.parts != 1:
        return "clarify", None
    if not isinstance(item.text, str) or not item.text.strip():
        return "unavailable", None
    return "show", item.text
