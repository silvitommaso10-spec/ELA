"""The one shape every failure of the API takes (ADR 0023 §10)."""

from __future__ import annotations

from ela.ports import WireCode

__all__ = ["problem"]


def problem(
    code: WireCode, message: str, *, stopped: bool | None = None
) -> dict[str, dict[str, str | bool]]:
    """``{"error": {"code": …, "message": …}}`` — a code to branch on, a message to read.

    ``code`` is a member of :class:`~ela.ports.WireCode` and never a string (M12.4): a code a client
    may branch on that is not in the vocabulary is a code no client can know about. **And**
    ``stopped``, **the one third key** (M13.11, ADR 0080, revising ADR 0023 §10): the ``409`` of a
    renewal at its cap says whether the task has ended, so that a node's question at the cap is
    answered as from a ``200`` (301 (d)).
    """
    error: dict[str, str | bool] = {"code": code.value, "message": message}
    if stopped is not None:
        error["stopped"] = stopped
    return {"error": error}
