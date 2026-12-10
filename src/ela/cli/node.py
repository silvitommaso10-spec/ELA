"""``ela node run``: this machine as a node, in the foreground, until you stop it (M12.3 dec. C).

**A third kind of command** (dec. M). ADR 0024 §2 knew two: the callers, whose life *is* one
request and which end in one of four ways, and the two locals — ``init`` and ``serve`` — which open
no client and so can only work or be misconfigured. This is neither. It opens a client, so it can
be refused and can find nobody there; but its life is not a request, so nothing here returns when
an answer arrives. The criterion that names it is exactly that: **a command whose life is not one
request.**

It composes nothing itself — architecture rule 28 lets no module of ``cli/`` name ``build``,
``Ela``, ``build_node`` or ``NodeWorld``, ``serve.py`` included — it calls ``ela.node.run(...)``,
which is outside ``cli/`` and does the composing there. The same shape ``ela serve`` has had since
M8.1, and for the same reason.
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Final

import typer

from ela.cli.errors import REFUSED, UNREACHABLE, fail, handled
from ela.composition import NodeConfig
from ela.composition.settings import name_said
from ela.node import CoreUnreachable, NodeError, WindowRefused, run, window

__all__ = ["NO_ROOT", "run_node", "window_node"]

NO_ROOT: Final = (
    "No ELA_FS_ROOT here: this node does not declare fs.read and fs.write, and the Core will not "
    "send it that work. Write ELA_FS_ROOT in this machine's .env to have them."
)
"""The one line a node without a root says at start-up (M13.3, ADR 0048): a node does not declare
what it does not have, and silence would leave the user wondering why a file never lands here."""

JOIN_PROMPT = "Enrollment code"
"""Asked for, never taken as an argument. ADR 0037 §5 in its own words: "on the node's side the
code is read from stdin without echo, never as an argument", citing ADR 0024 §2 — "a secret on the
command line ends up in the shell's history and in ``ps``". M12.1 dec. D had already tabulated the
argument as the branch that was refused."""


@handled
def run_node(
    join: Annotated[
        bool,
        typer.Option(
            "--join",
            help="Enrol this machine first: asks for the code, and does not echo it.",
        ),
    ] = False,
) -> None:
    """Run as a node: take the Core's calls, run them here, hand back what came out.

    Leave it open. ``Ctrl-C`` stops it, and for the Core a node that stopped is a node that has
    gone quiet — which the protocol already handles as an assignment that expires, not as a case of
    its own. There is no ``launchd`` plist and this milestone writes none: ADR 0029 §16 walls that
    off until ELA has a signed executable, and the Keychain measurement of M12.3 found the same
    wall around the secret. One wall, brought down once.

    The first run needs ``--join`` and a code from ``ela node enroll`` on the Core. After that the
    node knows who it is, and running it again just runs it.
    """
    code = typer.prompt(JOIN_PROMPT, hide_input=True) if join else None
    config = NodeConfig.load()
    if config.filesystem.root is None:
        typer.echo(NO_ROOT)
    adapted = name_said(config.node)
    if adapted is not None:
        typer.echo(adapted)
    try:
        asyncio.run(run(config, join=code))
    except CoreUnreachable as away:
        # The one a script has to tell from the others: nobody answered at the address, which is
        # exit 3 everywhere else in this CLI (ADR 0024 §6). A node that reported it as a refusal
        # would have whoever wrote the script looking at the wrong end of the wire.
        fail(UNREACHABLE, str(away))
    except NodeError as stopped:
        fail(REFUSED, str(stopped))
    except KeyboardInterrupt:
        # `Ctrl-C` is how a resident command is *meant* to end, so it is a success: the price of
        # dec. C, and for the Core a window that closed is a node that has gone quiet.
        typer.echo("")


@handled
def window_node(
    address: Annotated[
        str | None,
        typer.Argument(help="The address of a site to open the window on; none for an empty one."),
    ] = None,
) -> None:
    """Open the window of ELA's browser on this PC, to sign in to your sites by hand.

    Run it in a second window of PowerShell, beside ``ela node run``: it reads the node's .env, and
    opens the installed Chrome on the folder of ELA_BROWSER_PROFILE_DIR — never your own profile —,
    with the preferences that keep it from saving passwords and from signing in to Google. Sign in
    to each site once, then close the window: the sessions stay in the folder, and the steps «with
    your accounts» sent to this PC use them, with no window (M13.11, ADR 0079 §6).
    """
    config = NodeConfig.load()
    try:
        killed = asyncio.run(window(config, address))
    except WindowRefused as refused:
        fail(REFUSED, str(refused))
    except KeyboardInterrupt:
        typer.echo("")
        return
    if killed:
        typer.echo(f"Still alive at the end of the window, and closed: {', '.join(killed)}.")
