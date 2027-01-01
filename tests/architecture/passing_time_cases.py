"""The cases of ``test_no_time_is_let_pass.py`` (M9.12): what the rule finds in a source, and what
it says of it. Sources and nothing else, as in ``violations.py``: this is the one module the rule
does not read, because half of it is here to be red, and the test holds it to that."""

from __future__ import annotations

from typing import Final

NO_PACE: Final = "a sleep that no loop ends on a thing"
STOPWATCH: Final = "a stopwatch under a short limit"
SILENT: Final = "a short wait whose end nobody asserts"
LITTLE: Final = "a program that sleeps a little"
OF_THE_PAGE: Final = "a sleep of the page: wait for what it shows"
OF_A_SIGNAL: Final = "a signal waited for with a function and a sleep: block it, and sigwait"
NO_REASON: Final = "a duration said without a reason"
ONE_TOO_MANY: Final = "a reason where the form says it already"

WITH_A_LINE: Final = "import time\n\n\ndef test_a():\n    time.sleep(0.2)\n"
"""One whose sleep is at its fifth line."""
WITH_A_NAME: Final = """import asyncio
{taken}
def starts():
    asyncio.ensure_future(asyncio.sleep({name}))
"""
"""One whose sleep, at its fourth line, lasts what a name of another module is worth."""

RED: Final[dict[tuple[str, str], dict[str, str]]] = {
    ("sleep", NO_PACE): {
        "a sleep, and then the assertion": """
            async def test_a():
                await asyncio.sleep(0.2)
                assert done
        """,
        "a long sleep in the body of a test": """
            async def test_a():
                await asyncio.sleep(25)
                assert done
        """,
        "a long sleep of a test that is not async": """
            def test_a():
                time.sleep(25)
                assert done
        """,
        "a sleep whose duration has its name": """
            async def test_a():
                await asyncio.sleep(delay=0.5)
                assert done
        """,
        "a sleep whose duration nobody can read": """
            class Slow:
                async def run(self):
                    await asyncio.sleep(self.delay)
        """,
        "a sleep under the longest, worked out": """
            LONG = 50
            def slow():
                time.sleep((LONG - 12) / 2)
        """,
        "a loop with no way out": """
            async def beat():
                while True:
                    await asyncio.sleep(0.01)
        """,
        "a loop that waits for the clock": """
            def test_a():
                end = time.monotonic() + 3
                while time.monotonic() < end:
                    time.sleep(0.01)
        """,
        "a loop that leaves when the clock says so": """
            def test_a():
                began = time.monotonic()
                while True:
                    took = time.monotonic() - began
                    if took > 3:
                        break
                    time.sleep(0.01)
        """,
        "a while that counts": """
            def test_a():
                n = 0
                while n < 5:
                    time.sleep(0.01)
                    n += 1
        """,
        "a while that counts, written in full": """
            def test_a():
                n = 0
                while n < 5:
                    time.sleep(0.01)
                    n = n + 1
        """,
        "a while that counts on an attribute": """
            TURNS = 5
            def test_a():
                while self.n < TURNS:
                    time.sleep(0.01)
                    self.n += 1
        """,
        "a for that leaves on its number": """
            def test_a():
                for i in range(5):
                    time.sleep(0.01)
                    if i == 4:
                        break
        """,
        "a for that leaves on the number of enumerate": """
            def test_a():
                for i, one in enumerate(names):
                    time.sleep(0.01)
                    if i == 4:
                        break
        """,
        "a for over numbers written there": """
            def test_a():
                for i in (1, 2, 3):
                    time.sleep(0.01)
                    if i > 2:
                        break
        """,
        "a loop around the function that sleeps": """
            def test_a():
                while not ready():
                    def later():
                        time.sleep(0.01)
        """,
        "an if that does not leave the loop": """
            def test_a():
                while True:
                    time.sleep(0.01)
                    if ready():
                        look()
        """,
    },
    ("sleep", OF_THE_PAGE): {
        "a sleep of the page": """
            async def test_a():
                await page.wait_for_timeout(300)
        """,
        "a sleep of the page in a loop": """
            async def test_a():
                while not ready():
                    await page.wait_for_timeout(300)
        """,
    },
    ("wait", SILENT): {
        "a short Event.wait, and nobody looks": """
            def test_a():
                ready.wait(0.3)
                look()
        """,
        "a short asyncio.wait, and nobody looks": """
            async def test_a():
                await asyncio.wait({task}, timeout=0.3)
                look()
        """,
        "a short asyncio.wait, and another is looked at": """
            async def test_a():
                await asyncio.wait({task}, timeout=0.3)
                assert other.done()
        """,
        "a short wait looked at before it, and not after": """
            def test_a():
                assert not ready.is_set()
                ready.wait(0.3)
        """,
        "a short wait under an if that says nothing": """
            def test_a():
                if not ready.wait(0.3):
                    look()
        """,
        "a short join, and nobody looks": """
            def test_a():
                thread.join(0.2)
                look()
        """,
        "a short join by its name, and another is looked at": """
            def test_a():
                thread.join(timeout=0.2)
                assert not other.is_alive()
        """,
    },
    ("timer", "a timer"): {
        "a Timer": """
            def test_a():
                threading.Timer(0.05, send).start()
        """,
        "a Timer whose arguments have their names": """
            def test_a():
                threading.Timer(interval=0.05, function=send).start()
        """,
        "a call_later": """
            async def test_a():
                loop.call_later(0.05, send)
        """,
    },
    ("stopwatch", STOPWATCH): {
        "a short stopwatch": """
            def test_a():
                began = time.monotonic()
                go()
                took = time.monotonic() - began
                assert took < 1
        """,
        "a short stopwatch, written the other way round": """
            def test_a():
                began = time.monotonic()
                go()
                assert 1 > time.monotonic() - began
        """,
        "a stopwatch under a limit nobody can read": """
            def test_a(limit):
                began = time.monotonic()
                go()
                assert time.monotonic() - began <= limit
        """,
    },
    ("program", NO_PACE): {
        "a program that sleeps a little": "CHILD = 'import time; time.sleep(0.6); print(1)'",
        "the number in the hole of a program": """
            REST = 2
            CHILD = f'import time; time.sleep({REST})'
        """,
    },
    ("program", LITTLE): {
        "a program inside a command": """
            CHILD = "python3 -c 'import time; time.sleep(0.6)' &"
        """,
        "a short /bin/sleep": "subprocess.Popen(['/bin/sleep', '0.3'])  # of time",
        "a short /bin/sleep and its arguments": "ONE = ('/bin/sleep', ['0.3'])  # of time",
    },
    ("signal", OF_A_SIGNAL): {
        "a signal waited for with a sleep": """
            def said(*_):
                sys.exit(0)
            signal.signal(signal.SIGINT, said)
            born()
            time.sleep(120)
        """,
    },
    ("program", OF_A_SIGNAL): {
        "a signal waited for with a sleep, in a program": """
            CHILD = 'signal.signal(signal.SIGINT, lambda *_: None)\\nborn()\\ntime.sleep(120)'
        """,
    },
    ("shell", LITTLE): {
        "a script of the shell": "SCRIPT = 'sleep 1; touch sign'",
        "a loop of the shell that counts": """
            SCRIPT = 'for i in 1 2 3; do sleep 0.1; done; touch sign'
        """,
        "a loop of the shell that never ends": "SCRIPT = 'while :; do sleep 0.1; done'",
        "a sleep after a loop of the shell": """
            SCRIPT = 'while [ ! -e x ]; do look; done; sleep 0.1'
        """,
    },
    ("page", "a page with a timer"): {
        "a page with a timer": "PAGE = '<script>setTimeout(() => go(), 300)</script>'",
        "a page with a timer it repeats": "GO = '() => setInterval(go, 300)'",
    },
    ("sleep", NO_REASON): {
        "a reason of one word": """
            async def test_a():
                await asyncio.sleep(lasts(0.2, "needed"))
        """,
        "a reason that is no text": """
            async def test_a():
                await asyncio.sleep(lasts(0.2, WHY))
        """,
        "a duration said with no reason at all": """
            async def test_a():
                await asyncio.sleep(lasts(0.2))
        """,
    },
    ("text", NO_REASON): {
        "a reason of one word, in a script of the shell": """
            SCRIPT = f"sleep {lasts(1.2, 'needed')}; exit 44"
        """,
    },
    ("sleep", ONE_TOO_MANY): {
        "a reason in a loop that ends on a thing": """
            async def test_a():
                while not ready():
                    await asyncio.sleep(lasts(0.2, "the page takes a little to come"))
        """,
        "a reason for what never answers": """
            async def never():
                await asyncio.sleep(lasts(3600, "this one never answers at all"))
        """,
    },
}
"""The sources in which one thing is red, under its kind and what is wrong with it."""

GREEN: Final[dict[str | None, dict[str, str]]] = {
    "sleep": {
        "the pace of a loop": """
            def until(holds):
                end = time.monotonic() + 20
                while not holds():
                    assert time.monotonic() < end
                    time.sleep(0.02)
        """,
        "the pace of a loop, by the name of the argument": """
            async def test_a():
                while not ready():
                    await asyncio.sleep(delay=0.5)
        """,
        "a for that leaves on a thing": """
            async def test_a():
                for _ in range(500):
                    if ready():
                        break
                    await asyncio.sleep(0.01)
                else:
                    pytest.fail("never")
        """,
        "a while that counts, and looks at a thing too": """
            def test_a():
                n = 0
                while n < 500 and not ready():
                    time.sleep(0.01)
                    n += 1
        """,
        "a for that leaves on a thing it finds by its number": """
            def test_a():
                for i in range(500):
                    if seen[i] == wanted:
                        break
                    time.sleep(0.01)
        """,
        "a for over the lines of a program": """
            def test_a():
                for line in program.stdout:
                    time.sleep(0.01)
                    if line == "ready":
                        break
        """,
        "the thing of enumerate, and not its number": """
            def test_a():
                for i, line in enumerate(program.stdout):
                    time.sleep(0.01)
                    if line == "ready":
                        break
        """,
        "what a loop gathers is no count": """
            def test_a():
                said = b""
                while b"x" not in said:
                    said += read()
                    time.sleep(0.01)
        """,
        "a loop that tries again": """
            def test_a():
                while True:
                    try:
                        return ask()
                    except OSError:
                        time.sleep(0.02)
        """,
        "a list made by asking until the answer": """
            def test_a():
                [time.sleep(0.01) for _ in iter(ready, True)]
        """,
        "a fake that does not answer": """
            async def never():
                await asyncio.sleep(3600)
        """,
        "a long one, worked out": """
            A_TURN = 5
            async def never():
                await asyncio.sleep(A_TURN * 3 + 5)
        """,
        "a long sleep that a test hands to somebody": """
            def test_a():
                asked = asyncio.ensure_future(asyncio.sleep(3600))
        """,
        "a signal ignored, and a sleep": """
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            time.sleep(600)
        """,
        "a signal for a function, and the sleep of another": """
            def test_a():
                signal.signal(signal.SIGTERM, said)
                def stays():
                    time.sleep(600)
            def said(*_):
                pass
        """,
        "a reason": """
            async def test_a():
                await asyncio.sleep(lasts(0.2, "the time the page shows its text for"))
        """,
    },
    "timer": {
        "a Timer that never comes": """
            def test_a():
                threading.Timer(3600, send).start()
        """,
    },
    None: {
        "a turn of the event loop": """
            async def test_a():
                await asyncio.sleep(0)
        """,
        "a ceiling": """
            async def test_a():
                await asyncio.wait_for(event.wait(), 20)
        """,
        "the things asyncio.wait is given": """
            async def test_a():
                await asyncio.wait(2)
        """,
        "the join of a text": """
            def test_a():
                x = ", ".join(names)
                time.monotonic()
        """,
        "the page waited for by what it shows": """
            async def test_a():
                await page.wait_for_selector("#x")
        """,
        "at least": """
            def test_a():
                began = time.monotonic()
                go()
                assert time.monotonic() - began >= 0.2
        """,
        "one clock against another": """
            def test_a():
                began = time.monotonic()
                go()
                assert began < time.monotonic()
        """,
        "a program whose name ends so": "subprocess.Popen(['/bin/nosleep', '0.3'])",
        "a line that somebody quotes": "FOUND = ('await asyncio.sleep(1.5)', 'x')",
        "a docstring that speaks of it": "'''Then: import time; time.sleep(1); look.'''",
    },
    "wait": {
        "a short Event.wait, asserted": """
            def test_a():
                assert ready.wait(0.3)
        """,
        "a short wait under an if that fails": """
            def test_a():
                if not ready.wait(0.3):
                    pytest.fail("it never came")
        """,
        "a short Event.wait, and then is_set": """
            def test_a():
                ready.wait(0.3)
                assert ready.is_set()
        """,
        "a short asyncio.wait, and then done": """
            async def test_a():
                await asyncio.wait({task}, timeout=0.3)
                assert task.done()
        """,
        "the condition of the loop": """
            def test_a():
                while not ready.wait(0.05):
                    look()
        """,
        "a short join, and then is_alive": """
            def test_a():
                thread.join(0.2)
                assert not thread.is_alive()
        """,
        "a join for as long as it is alive": """
            def test_a():
                while thread.is_alive():
                    thread.join(0.2)
        """,
    },
    "stopwatch": {
        "a wide stopwatch": """
            def test_a():
                began = time.monotonic()
                go()
                assert time.monotonic() - began < 20
        """,
        "a reason for a stopwatch": """
            def test_a():
                began = time.monotonic()
                go()
                assert time.monotonic() - began < lasts(1, "the limit the page itself is given")
        """,
    },
    "program": {
        "a program that stays": "CHILD = 'import time; time.sleep(60)'",
        "a program that stays, inside a command": """
            CHILD = "python3 -c 'import time; time.sleep(60)' &"
        """,
        "a program with its own pace": """
            CHILD = 'import os, time\\nwhile not os.path.exists(x):\\n    time.sleep(0.01)'
        """,
        "a long /bin/sleep": "subprocess.Popen(['/bin/sleep', '60'])  # of time",
        "a long /bin/sleep and its arguments": "ONE = ('/bin/sleep', ['60'])  # of time",
        "a long number in the hole of a program": """
            REST = 60
            CHILD = f'import time; time.sleep({REST})'
        """,
        "a reason in the hole of a program": """
            CHILD = f"import time; time.sleep({lasts(0.2, 'to put away takes a little')})"
        """,
    },
    "shell": {
        "the pace of a script of the shell": "SCRIPT = 'while [ ! -e x ]; do sleep 0.01; done'",
        "a script of the shell that stays": "SCRIPT = '#!/bin/sh\\nsleep 60'",
    },
    "page": {
        "a setTimeout of nothing": "PAGE = '<script>setTimeout(() => go(), 0)</script>'",
    },
    "text": {
        "a reason in a script of the shell": """
            SCRIPT = f"sleep {lasts(1.2, 'it answers late, and is refused')}; exit 44"
        """,
        "a reason in a program inside a command": """
            CHILD = f"python3 -c 'import time; time.sleep({lasts(0.6, 'the rest of a chain')})'"
        """,
    },
}
"""The sources in which one thing is found and nothing is wrong with it, under its kind; under
``None``, the ones in which nothing is time let pass."""
