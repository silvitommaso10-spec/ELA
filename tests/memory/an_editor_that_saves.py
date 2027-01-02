"""An editor that has the file of a topic open, as a process of its own (M15.4 §1, criterion 7).

At every byte that comes on its input it adds a line and saves its whole text, once by a rename and
once in place, and says that it did with a byte on its output. It ends when nobody can ask any more.

**A program, and not a function given to** ``multiprocessing``: that one starts a process of its
own to keep the accounts, which lives as long as whoever used it — here a worker of the suite, and
the next test of the browser finds it there.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path


def main(path: Path) -> None:
    run = 0
    while os.read(sys.stdin.fileno(), 1):
        text = f"{path.read_text(encoding='utf-8')}\n- La frase {run} della persona.\n"
        opened = path.open("r+", encoding="utf-8", newline="") if run % 2 else None
        time.sleep((run % 40) * 25e-6)
        if opened is None:
            new = path.with_name("editor~")
            new.write_text(text, encoding="utf-8", newline="")
            os.replace(new, path)
        else:
            with opened:
                opened.write(text)
                opened.truncate()
        os.write(sys.stdout.fileno(), b".")
        run += 1


if __name__ == "__main__":
    main(Path(sys.argv[1]))
