"""The ``ela`` command: every sub-command, and nothing else (ADR 0024 §3).

Every command is of one of three kinds (ADR 0024 §3, ADR 0039 §4): the ones whose life *is* one
request; the ones that are not calls at all — ``init``, which prepares the machine, ``serve``,
which starts the process, ``node window`` and ``project login``, which a person does by hand —;
and, since M12.3, the one whose life is not one request: ``node run``, which opens a client and
then stays. Nothing is composed here: the app holds commands, and each command opens a client, or a
whole node, when it runs.
"""

from __future__ import annotations

import typer

from ela.cli import (
    audit,
    browser,
    context,
    memory,
    node,
    nodes,
    policies,
    projects,
    questions,
    serve,
    setup,
    spend,
    system,
    tasks,
    vault,
    voice,
)

__all__ = ["app", "main"]

app = typer.Typer(
    name="ela",
    no_args_is_help=True,
    add_completion=False,
    help="ELA — talk to the assistant running on this machine.",
)

app.add_typer(tasks.app, name="task")
app.add_typer(audit.app, name="audit")
app.add_typer(nodes.devices, name="device")
nodes.node.command("run")(node.run_node)
nodes.node.command("window")(node.window_node)
app.add_typer(nodes.node, name="node")
app.add_typer(nodes.providers, name="provider")
app.add_typer(voice.app, name="voice")
app.add_typer(policies.app, name="policy")
app.add_typer(projects.app, name="project")
app.add_typer(questions.app, name="question")
app.add_typer(memory.app, name="memory")
app.add_typer(vault.app, name="vault")
app.add_typer(browser.app, name="browser")

app.command("health")(system.health)
app.command("diagnostics")(system.diagnostics)
app.command("approvals")(system.approvals)
app.command("context")(context.context)
app.command("perception")(system.perception)
app.command("spend")(spend.spend)
app.command("init")(setup.init)
app.command("serve")(serve.serve)


def main() -> None:
    """``ela``: what the console script and ``python -m ela.cli`` both call."""
    app()
