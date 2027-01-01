"""What a test says of the result of a step **before it reads anything of its output** (M14.6b,
decision 35; here since M9.12): a step that failed shows its reason, and not the ``KeyError`` of a
field it never wrote. The red of ``a5a74fd`` on the macOS runner, and two of a hundred on the Mac,
were that ``KeyError``.

::

    assert result.status is ExecutionStatus.SUCCEEDED, why_not(result)
"""

from __future__ import annotations

from ela.domain import ExecutionResult

__all__ = ["why_not"]


def why_not(result: ExecutionResult) -> str:
    """What a step that did not succeed said: its status, its code, its message."""
    error = result.error
    if error is None:
        return f"{result.status.value}, without an error"
    return f"{result.status.value}: {error.code}: {error.message}"
