"""Architecture rules of ELA as pure functions over a source tree (CLAUDE.md, spec §52).

Every rule takes the root directory of the ``ela`` package (``src/ela``) and returns the
violations it finds; an empty list means the rule holds. The rules read source files with
``ast`` and never import the modules they check, so they run unchanged on a temporary copy
of the tree (see ``test_rules_detect_violations.py``).
"""

from __future__ import annotations

import ast
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

# ----------------------------------------------------------------------------------------
# The trees, read once for their content (M9.5, decision 77 of the review at ``ad1826c``)
# ----------------------------------------------------------------------------------------

_TREES: dict[str, ast.Module] = {}
_WALKED: dict[int, list[ast.AST]] = {}
"""The nodes of each tree of :data:`_TREES`, by the tree's identity: those trees live as long as the
process, so an identity is never another tree's."""


def parsed(path: Path) -> ast.Module:
    """The tree of ``path``, made **once for its content**: the same text is the same tree,
    whatever path it is at — the copies of ``src/ela`` the cases make are mostly the same text —,
    and a file a case changed has a text of its own, so a tree of its own. **The key is the
    content, never the path**: a path whose file changed is read again.

    Safe because **no rule writes on a tree** — the census of 2026-11-17, from the AST of this file:
    two writes, both into a dictionary of the rule's own
    (``.git/m9.5-reference/tempo/censimento-scritture-alberi.txt``). Where the time of the
    architecture tests went, measured on 2026-11-14: reading and walking, not deciding —
    ``ast.walk`` 44,7 s and ``ast.parse`` 18,3 s of the 87,46 s of ``test_violation_is_reported``
    alone."""
    text = path.read_text(encoding="utf-8")
    tree = _TREES.get(text)
    if tree is None:
        tree = _TREES[text] = ast.parse(text, filename=str(path))
        _WALKED[id(tree)] = list(ast.walk(tree))
    return tree


def walked(tree: ast.AST) -> list[ast.AST]:
    """Every node of ``tree``, in the order of ``ast.walk`` — walked once for a tree of
    :func:`parsed`; any other tree, walked each time."""
    known = _WALKED.get(id(tree))
    if known is not None:
        return known
    return list(ast.walk(tree))


ROOT_PACKAGE = "ela"
STDLIB = frozenset(sys.stdlib_module_names)

#: The only third-party package the domain model may use.
DOMAIN_ALLOWED_EXTERNAL = frozenset({"pydantic"})
#: The only internal module the ports may use.
PORTS_ALLOWED_INTERNAL = f"{ROOT_PACKAGE}.domain"
#: Infrastructure libraries the Core must never import.
INFRA_LIBRARIES = frozenset(
    {
        "anthropic",
        "openai",
        "httpx",
        "sqlalchemy",
        "alembic",
        "aiosqlite",
        "fastapi",
        "typer",
        "uvicorn",
    }
)
#: Top-level packages of ``ela`` allowed to import INFRA_LIBRARIES. ``cli`` joined them in M8.2
#: (ADR 0024 §7): the command line speaks HTTP with ``httpx`` and is written with ``typer``, which
#: makes it the fourth edge — and the rule is about *edges*, not about how many there are.
#: ``node`` joined them in M12.3 (ADR 0039 §1), for the same reason and at the same kind of
#: boundary: a node is a client, and a client speaks HTTP with ``httpx``. It is the fifth edge, and
#: the rule is still about *edges* and not about how many there are.
INFRA_PACKAGES = frozenset({"providers", "infrastructure", "api", "cli", "node"})
#: Core packages that must stay independent from providers and infrastructure.
#: ``routing`` joined them in M7.3 (ADR 0022 §2): the Model Router chooses *between* providers
#: and must not import one — it reaches them through ``ProviderRegistryPort``.
#: ``perception`` joined them in M10.1 (ADR 0028 §1): the Perception Core decides what a reading
#: *means* and must not import the adapter that produces it — it reaches the machine through
#: ``PerceptionProbe``, exactly as the router reaches a provider through a port.
CORE_PACKAGES = ("executive", "tasks", "permissions", "perception", "audit", "routing")
CORE_FORBIDDEN = tuple(f"{ROOT_PACKAGE}.{name}" for name in ("providers", "infrastructure"))
#: Rule 26 (ADR 0022 §2): the tools receive a router, they never build one.
TOOLS_PACKAGE = f"{ROOT_PACKAGE}.tools"
ROUTING_PACKAGE = f"{ROOT_PACKAGE}.routing"
TOOLS_DIR = "tools"
#: The only module allowed to change the state of a Task (ADR 0004).
STATE_MACHINE = Path("tasks") / "state_machine.py"
#: Rule 10 (ADR 0008): only the ``tasks`` package may import the state machine.
STATE_MACHINE_MODULE = f"{ROOT_PACKAGE}.tasks.state_machine"
TASKS_DIR = "tasks"
#: Rule 11 (ADR 0009): the ``TaskEvent`` types that move a step, written only by ``ela.tasks``.
STEP_EVENT_PREFIX = "STEP_"
#: The mapper rehydrates a Task in the state the database holds: exempt from rule 5 (ADR 0006).
PERSISTENCE_MAPPERS = Path("infrastructure") / "persistence" / "mappers.py"
STATE_EXEMPT = frozenset({STATE_MACHINE, PERSISTENCE_MAPPERS})
#: Rule 89 (ADR 0088 §1): who says for what ELA gave itself a task — the operation that makes one,
#: and the mapper that reads it back.
ERRAND_MAKERS = frozenset({Path("tasks") / "engine.py", PERSISTENCE_MAPPERS})
#: Rule 8 (ADR 0006): the ORM and the domain never meet in one module.
ORM_PACKAGE = "sqlalchemy.orm"
DOMAIN_MODULE = f"{ROOT_PACKAGE}.domain"
#: Rule 9 (ADR 0007): the audit adapter has no way to update or delete, not even raw SQL.
AUDIT_ADAPTER = Path("infrastructure") / "persistence" / "audit_log.py"
MUTATING_NAMES = frozenset({"update", "delete", "merge"})
MUTATING_SQL = re.compile(r"\b(update|delete|replace|drop)\b", re.IGNORECASE)
#: Rule 20 (ADR 0016 §3, ADR 0017 §7): the availability of a node is *derived* from its last
#: heartbeat, never read from the row. Outside ``ela.devices`` — which derives it — and the mapper
#: — which stores and rehydrates it — nobody touches the field at all.
DEVICES_DIR = "devices"
AVAILABILITY_FIELD = "availability"
#: Rule 21 (ADR 0017 §9, ADR 0027): whoever decides goes through ``DeviceRegistry``, not the raw
#: port. **One** exemption, the package that holds the decision. The other two — ``ela.ports``,
#: which *declares* the port and does not import it, and the SQL adapter, which is structural and
#: names the port only in its docstrings — were opened for modules that never knocked, and are
#: withdrawn by ADR 0027: restricting either of them made no rule speak.
DEVICE_REGISTRY_PORT = f"{ROOT_PACKAGE}.ports.DeviceRegistryPort"
DEVICE_PORT_ALLOWED = (f"{ROOT_PACKAGE}.{DEVICES_DIR}",)
#: Rule 30 (ADR 0026 §5): outside ``ela.devices`` nobody builds a ``PlacementDecision`` that
#: names a node. The mirror of rule 12: ``ensure_placed`` checks a claim, and a claim anybody can
#: forge is not checked at all. No exemption — no fake builds one, and M9.1 does not open a door
#: before somebody knocks.
PLACEMENT_MODEL = "PlacementDecision"
PLACEMENT_DEVICE_FIELD = "device"

#: Rule 32 (ADR 0028 §1): ELA touches the operating system in exactly one package. ``ctypes`` and
#: process spawning are how a Python program reaches outside its own runtime, and perception is
#: the first thing in ELA that reads the *machine* rather than the database — one door is easier
#: to guard than a habit, and a second one would have no reason to be found.
MACHINE_ADAPTER_DIR = Path("infrastructure") / "machine"
MACHINE_LIBRARIES = frozenset({"ctypes", "playwright", "claude_agent_sdk"})
#: ``playwright`` since M13.4 (ADR 0052): a library that starts processes by itself — its Node
#: driver, and the browser — so an ``import`` of it is a way out as much as ``subprocess`` is.
#: ``claude_agent_sdk`` since M14.3 (ADR 0060): it starts the binary of Claude Code by itself, and
#: its one importer is the adapter of the guided session, ``infrastructure/machine/agent.py``.
#: Ways to start another process. Two spellings, because the rule is about *reaching outside* and
#: neither spelling is more honest than the other: ``import subprocess`` shows up as an import,
#: while ``asyncio.create_subprocess_exec(...)`` — the one this milestone actually uses — shows up
#: only as a call. A rule that read imports alone would have been a defence that looks active and
#: cannot fire, which is worse than none (ADR 0026 §7).
#:
#: M13.2 (dec. 15) widened both, before the code that would test them: the census of the milestone
#: measured the detector blind to ``asyncio.subprocess.create_subprocess_exec``, the loop's own
#: ``subprocess_exec``, the ``exec`` and ``spawn`` families beyond the four it named, ``pty`` and
#: ``multiprocessing`` — each a way to start a program, each with its negative case now.
SPAWNING_MODULES = frozenset({"subprocess", "pty", "multiprocessing"})
SPAWNING_CALLS = frozenset(
    {
        "asyncio.create_subprocess_exec",
        "asyncio.create_subprocess_shell",
        "asyncio.subprocess.create_subprocess_exec",
        "asyncio.subprocess.create_subprocess_shell",
        "os.system",
        "os.popen",
        "os.fork",
        "os.forkpty",
        "os.posix_spawn",
        "os.posix_spawnp",
        *(f"os.exec{tail}" for tail in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")),
        *(f"os.spawn{tail}" for tail in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")),
    }
)
#: The loop's own doors, called on whatever object holds the loop — ``loop.subprocess_exec``,
#: ``asyncio.get_running_loop().subprocess_exec`` —, so matched by the method's name alone.
SPAWNING_METHODS = frozenset({"subprocess_exec", "subprocess_shell"})

#: Rule 33 (ADR 0028 §2, extended in M10.3): every helper *child* under the perception adapter
#: imports only the standard library, never ``ela``. What has to be able to die on its own must
#: not carry the Core's import graph with it, and the Core must not be able to reach into it: the
#: two sides agree on a JSON object and nothing else.
#:
#: M10.1 named one file. M10.2 needed no second one — its child is ``screencapture(1)``, Apple's.
#: M10.3 brings a second child of ours (Vision has no Apple CLI), so the rule had to grow, and a
#: hand-written tuple was the wrong way to grow it: a list is a thing somebody forgets to add to,
#: and the rule would go quietly mute on exactly the file that needed it. So the subject is
#: **derived** — a child is a module in this directory that is executable as a script, which is
#: what :data:`MAIN_GUARD` finds.
#:
#: The derivation is self-enforcing, which is why it is trustworthy: the property that makes the
#: rule apply is the same property that makes the child *work*. ``python -m <module>`` runs the
#: body with ``__name__ == "__main__"``, so a child that lost its guard would print nothing, and
#: its adapter would read an empty stdout and report "not observable". You cannot quietly step out
#: of this rule and still have a working helper.
MAIN_GUARD = "__main__"

#: Rule 34 (ADR 0028 §1): the perception adapter reports primitives and never names a domain
#: state. This is what makes the coverage exemption honest instead of promised — no runner has a
#: webcam, so the adapter cannot be covered, and a module that cannot be covered must not decide.
#: An adapter that does not know the words cannot use them wrongly.
#:
#: M12.3c adds ``PowerSource`` (review of 2026-09-16). The readers of the power source hand over
#: the machine's words — ``"AC Power"``, ``("Online", 0)`` — and the maps in ``ela.devices.local``
#: decide what they are worth: a reader that imports ``PowerSource``, or reaches it by attribute to
#: choose between ``AC`` and ``BATTERY``, is deciding where the gate cannot see. Listed by hand
#: because this file reads the AST and imports nothing of ``ela``. **Its limit**: the rule reads
#: names, so a reader returning the strings ``"AC"`` or ``"BATTERY"`` is not seen — a detector that
#: saw it would read every string constant of the package.
PERCEPTION_VOCABULARY = frozenset({"SensorState", "SensorCause", "PermissionState", "PowerSource"})

#: Rule 35 (M10.2, ADR 0029 §12): the captured image does not leave the machine. The modules that
#: hold a screen capture name no router, no provider registry and no HTTP client — the sentence
#: this milestone is built on, made a rule instead of a promise. It *can* fire, which is why it
#: is worth having: ``ela.tools.model`` really does import the router, so "a tool imports the
#: router" is legal code in this repository, and writing it in ``screen.py`` is exactly what M10.3
#: will be tempted to do (ADR 0026 §7: a defence that cannot fire is worse than none).
#: M10.3 extends it to the modules that hold the *text* of a capture, and extends it **before**
#: the code that produces that text exists (M10.3 dec. 15). The order is part of the decision: a
#: defence written after the thing it defends has a window in which the thing exists and the
#: defence does not, and in that window review looks at the new code and not at the missing rule.
#: The reason the extension is not optional is the sentence the milestone is built on — *text is
#: easier to send away than a PNG*: an OCR is a few kilobytes of searchable text that fits in a
#: prompt, where the image was an awkward megabyte.
CAPTURE_MODULES = (
    Path("tools") / "screen.py",
    Path("tools") / "captures.py",
    Path("tools") / "screen_text.py",
    MACHINE_ADAPTER_DIR / "textrecognition.py",
    MACHINE_ADAPTER_DIR / "vision.py",
)

#: M11.1 dec. H: the same rule, over the modules that hold **what ELA says**. The text of a
#: spoken answer is composed from the context of §44 and from the user's own ``Task.goal`` — the
#: very words rule 39 keeps out of an ``AuditEvent`` and a ``ProviderRequest`` — so a module that
#: holds it must not be able to reach a router, a provider registry or an HTTP client either.
#:
#: Extended **before** the code that speaks exists, which is M10.3 dec. 15 applied a second time:
#: a defence written after the thing it defends has a window in which the thing exists and the
#: defence does not.
#:
#: **A separate tuple, and that is the decision.** M11.3 will send ELA's words to a speech
#: provider, and that milestone has to be able to reopen *this* half — with the four answers of
#: §57 in the shape of ADR 0030 §17 — without touching the capture's half by accident. One
#: constant for both would have made relaxing the voice a relaxation of the screen, silently.
#:
#: The name **was** narrower than the rule — it said "capture" and held the voice too — and M11.2
#: paid that debt: the rule is ``content-stays-on-the-machine``, and the three ADRs that name the
#: old id keep naming it, resolved through :data:`RENAMED_RULES`. The tuples stayed separate
#: through the rename, which is the whole point of them.
#:
#: M12.4 dec. D adds the voice of a PC, which lives in the one module for Windows beside the reader
#: of the power source — so the three rules that read this tuple read that reader too, and found
#: nothing to say about it.
VOICE_MODULES = (
    Path("tools") / "voice.py",
    Path("tools") / "voice_online.py",
    MACHINE_ADAPTER_DIR / "speech.py",
    MACHINE_ADAPTER_DIR / "audition.py",
    MACHINE_ADAPTER_DIR / "windows.py",
)

#: M11.2: the same rule again, over the modules that hold **what ELA hears** — and this is the
#: fourth kind of the user's content to pass under it, after the pixels, the text of a capture and
#: ELA's own words. It is also the first that contains **people who are not the user**: a screen
#: capture photographs what the user chose to have in front of them, a recording takes whoever was
#: in the room, including somebody who never consented and does not know.
#:
#: **A third tuple, and for the reason the second one exists** (ADR 0033 §7): the halves have to be
#: reopenable one at a time. A milestone that one day sends ELA's words to a speech provider must
#: not be able to open the microphone's half by editing one list, and the reverse holds too. One
#: constant for all three would make every reopening a reopening of everything.
#:
#: Written **before** the modules exist, which is ADR 0030 §15 applied a fourth time: a defence
#: written after the thing it defends has a window in which the thing exists and the defence does
#: not, and in that window review looks at the new code and not at the missing rule.
LISTENING_MODULES = (
    Path("tools") / "listen.py",
    MACHINE_ADAPTER_DIR / "listening.py",
    MACHINE_ADAPTER_DIR / "microphone.py",
)

#: Rule 45 (M11.2 dec. E): **what ELA hears never gets a name.** The audio is the raw material and
#: the transcript is the useful datum, and M11.2 decided the raw material is not kept: it lives on
#: an anonymous inode — ``mkstemp`` then ``unlink`` at once, the transcriber given ``/dev/fd/N`` —
#: which is ADR 0034 §7's mechanism, reused for the direction it was not built for. The kernel
#: frees it when the descriptor closes, **even if ELA dies mid-recording**.
#:
#: Between that and a directory holding every conversation that ever happened near this machine
#: there is one missing ``unlink``, and this audio is the first of ELA's data that contains
#: **people who are not the user**.
#:
#: **Narrower than** :data:`LISTENING_MODULES` **on purpose:** ``tools/listen.py`` holds the
#: transcript, not the audio, and hands it to the store that writes it — legitimately, with a name
#: and an expiry. The rule is about the two modules the samples pass through, and so it needs no
#: exemption: the nameless file is made in ``darwin.py``, where the door to the operating system
#: already is (rule 32) and which is not a subject here. A rule with an exemption is a rule
#: somebody widens.
HEARD_AUDIO_MODULES = (
    MACHINE_ADAPTER_DIR / "listening.py",
    MACHINE_ADAPTER_DIR / "microphone.py",
)


#: Rules 41 and 45: **nothing that passes through this machine's speakers or microphone
#: survives with a name.** Named for the voice until M11.2, when the listening began reading
#: it too — one detector, two rules, and a name that describes what it detects.
#:
#: Rule 41 (M11.3 dec. F and G): **nothing ELA says survives with a name.** Rule 40 keeps the
#: local voice off the disk by forbidding ``say -o``; the online voice cannot be held that way,
#: because ``afplay`` refuses a pipe and a FIFO (measured: ``AudioFileOpen -40``) and the audio
#: must therefore be a *file* for as long as it takes to play it. What makes that acceptable is
#: that the file has **no name**: ``mkstemp`` then ``unlink`` at once, and the child receives
#: ``/dev/fd/N``. The rule is the difference between that and a directory of everything ELA has
#: ever said, which is one forgotten ``unlink`` away.
#:
#: Reads calls, not imports, for the reason rules 36 and 40 do: ``tempfile`` is a perfectly
#: ordinary import and the whole question is what happens on the next line.
#:
#: **No exception, and that is why the file lives elsewhere.** The nameless file is made by
#: ``spawn_with_audio`` in :mod:`ela.infrastructure.machine.darwin`, which is where the door
#: to the operating system already is (rule 32) and which holds no words of ELA's — so the
#: modules that *do* hold them can be told, with no allowance to remember, that they never touch
#: a filesystem. A rule with an exemption is a rule somebody widens; this one has none.
NAMED_FILE_WRITERS = frozenset(
    {
        "write_bytes",
        "write_text",
        "mkstemp",
        "mkdtemp",
        "NamedTemporaryFile",
        "TemporaryFile",
        "copyfile",
        "copy",
        "copy2",
    }
)
#: ``open(path, "w")`` and its relatives. ``open`` for reading is not the rule's business.
WRITE_MODES = frozenset({"w", "a", "x", "+"})

#: Rule 42 (M11.3 dec. H): **the voice goes only where it is declared.** One host, written as a
#: constant in the adapter, and no way to point it somewhere else without editing the file — a
#: base URL that came from configuration would be a way to redirect what ELA says to another
#: server with nobody able to see it in a diff. The same sentence as ADR 0029 §3 about the
#: absolute path of ``say``: *what speaks for the user must not be decided by an environment
#: variable.*
#:
#: The rule also keeps the reach of the adapter inside itself: it may hold ``httpx`` — that is
#: what it is for — and it may not hold a router or a provider registry, so the one module of ELA
#: that is allowed to send the user's words out cannot also be the module that decides where
#: they go.
ELEVENLABS_ENDPOINT = "https://api.elevenlabs.io"
#: What makes a string an address rather than a word: the scheme separator.
SCHEME_SEPARATOR = "://"
#: Names that turn an endpoint into a setting. Class-level annotations only: a local ``url`` built
#: from the constant is the ordinary way to write a request.
VOICE_ENDPOINT_FIELDS = frozenset({"base_url", "api_base", "endpoint", "host"})
#: Reading the environment directly is the other way to make the host configurable — and the
#: settings of ELA go through pydantic, never through ``os.environ`` (ADR 0001).
VOICE_ENVIRONMENT_READS = frozenset({"environ", "getenv"})

#: Rule 43 (M11.3 dec. I and J): **the audition says only what the repository says.** Hearing
#: voices must not become a way to speak arbitrary text without a capability: what leaves the
#: machine during an audition is a literal anybody can read in ``git``, and the shape that keeps
#: it true is that no function on that path accepts text at all. It can fire, which is the only
#: reason to have it (ADR 0026 §7): ``--text`` is the obvious feature of tomorrow.
AUDITION_MODULE = MACHINE_ADAPTER_DIR / "audition.py"
AUDITION_TEXT_PARAMETERS = frozenset({"text", "phrase", "phrases", "message", "say", "words"})

#: Rule 44 (M6.1b dec. H, ADR 0035 §4): **a refresh touches only what is declared.** The row of a
#: node has two halves — what whoever composes ELA knows without probing anything (the name, the
#: system, the network, the privacy, the traits, the tools) and what only the heartbeat observes
#: (availability, the last sign of life, the status, the workload). A re-registration rewrites the
#: first and must not touch the second, or a node that was available becomes unavailable until the
#: next heartbeat — a hole opened by an update whose whole point was to keep the node usable.
#:
#: The error has a shape, and it is the obvious one: rebuild the row with ``local_device(...)``,
#: which is right for a **birth** — it sets ``UNKNOWN`` and ``None`` because nothing has been heard
#: yet — and wrong for an **update**. So the rule bans, in the module that builds the reconciled
#: row, both every name that is not declared and the birth constructor itself.
#:
#: Closed-world on names, like rules 5, 12, 15, 16, 20 and 23: a constant, an attribute, a keyword
#: or a bare name, because a field can be written through any of the four and a rule that read only
#: imports would be silent on all of them. It can fire — the shape it forbids is the shortest way to
#: write the reconciliation, which is the reason ADR 0026 §7 asks of every rule.
REFRESH_MODULE = Path(DEVICES_DIR) / "refresh.py"
#: The half the registry writes and no node declares: the observed half of ADR 0037 §10, which
#: M12.1 widened with ``network`` and ``power_source`` (ADR 0035 §2 had the first four).
OBSERVED_FIELDS = frozenset(
    {"availability", "last_seen_at", "status", "current_workload", "network", "power_source"}
)
#: Rule 44, extended by M12.1 (ADR 0037 §10, §16): what is not declared beyond the observed half —
#: the level the user imposed at enrollment, and the state of the node's identity. The builder of
#: the declared half is also the road of a remote announcement, so it must not name these either.
#: M12.5 adds ``role`` to the imposed half (dec. A): what an identity *is* is not a thing it may
#: restate about itself, and a reconciliation that wrote it would be the road that does.
NOT_DECLARED_FIELDS = frozenset({"privacy", "revoked_at", "revision", "role"})
#: The constructor of a *new* row: right for a birth, and a reset for everything else.
BIRTH_CONSTRUCTOR = "local_device"

#: Rule 40 (M11.1 dec. 7, approved by the user): **the voice writes no file.** ``say`` takes
#: ``-o`` and will happily render to AIFF instead of speaking, so "nothing of what ELA says is
#: kept" is one character away from being false. The decision was the user's — *mai su disco per
#: la voce in uscita* — and a decision that lives only in a document is a decision somebody
#: undoes without noticing.
#:
#: Reads **literals**, not imports, for the reason rule 36 does: a command-line flag is not a
#: symbol, it is a string in an ``argv`` list, and a rule reading imports would be silent on the
#: only code that could break it.
VOICE_OUTPUT_FLAGS = frozenset({"-o", "--output-file", "--file-format", "--data-format"})
#: Rule 40, tightened by M12.4 dec. D: the same decision in the vocabulary of Windows. System.Speech
#: has three ways of sending a sentence somewhere other than the speaker, and each one is a method
#: called **inside** a PowerShell script — a line of a constant, never a constant of its own. So
#: these are looked for as **substrings** of every string constant of the voice's modules, where the
#: flags above are compared whole: a rule comparing whole constants would pass a negative case
#: written as a lone literal and stay silent on the real script.
SYSTEM_SPEECH_OUTPUTS = frozenset(
    {"SetOutputToWaveFile", "SetOutputToWaveStream", "SetOutputToAudioStream"}
)

#: Rule 36 (M10.3 dec. 3): ELA never reads a window title. ``kCGWindowOwnerName`` and the geometry
#: come free and are *state*; ``kCGWindowName`` costs the same TCC grant as a screenshot and is
#: *content* — a Chrome title carries a URL or an email subject, a TextEdit title a document name.
#:
#: The precedent is ADR 0028 §11, where the probe reads ``CGSessionCopyCurrentDictionary`` **by
#: named key** so the user's full name is never copied along. That discipline stayed a comment,
#: and the ADR itself calls it "one line of code". Here it becomes a rule for the reason ADR 0029
#: §12 gives for rule 35: it *can* fire. The dictionary-reading code now exists in the probe, so
#: reading titles is one string literal away, and it is precisely what the next milestone will be
#: tempted to do.
#:
#: It reads a **literal**, not an import: a CoreFoundation key is not a symbol, it is a string
#: handed to ``CFStringCreateWithCString``, so a rule reading imports would have been silent on
#: the only code that could break it.
WINDOW_TITLE_KEYS = frozenset({"kCGWindowName"})
#: Written once because rule 42 subtracts it: the voice adapter of M11.3 is the single module
#: allowed to hold an HTTP client, and "allowed to hold *this*" has to name the same string the
#: ban names, or the exception drifts away from the rule it is an exception to.
HTTP_CLIENT = "httpx"
CAPTURE_FORBIDDEN = frozenset(
    {"ModelRouter", "ModelRouterPort", "ProviderRegistry", "ProviderRegistryPort", HTTP_CLIENT}
)
#: Rule 42's half of the same ban: what rule 35 forbids everywhere else, minus the one thing the
#: voice adapter exists to hold. Written as its own constant rather than subtracted inside the
#: rule, so the door is something a reader looks at and not an expression in a function body
#: (ADR 0027).
VOICE_PROVIDER_FORBIDDEN = CAPTURE_FORBIDDEN - {HTTP_CLIENT}

#: Rule 38 (M10.4, ADR 0032 §6): *if answering a context question requires a capability, that
#: answer is not context — it is an action*, and it goes through the Executor. The half that
#: reads names lives here; the half that reads imports is import-linter contract 14, because
#: "the composer cannot reach the Guardian" is exactly a forbidden import and does not need an
#: AST walk. This half exists because the other one is not enough: a port arrives through a
#: constructor, so a module can call ``save`` on something it never imported. The import is the
#: door, the call is the handle, and a rule holding only the door would be silent on the code
#: that can really break it — the same reason rule 32 had to read calls and not only imports.
CONTEXT_DIR = "context"
CONTEXT_WRITE_MEMBERS = frozenset(
    {
        "add",
        "add_plan",
        "append",
        "append_event",
        "authorize",
        "consume",
        "decide",
        "execute",
        "grant",
        "register",
        "respond",
        "save",
        "transition",
        "update",
        "verify",
    }
)
"""Every writing member of the closed port vocabulary. Closed because the ports are closed.

Matched **on the receiver too**, and only on ``self.<port>.<member>()``. Three of these names —
``add``, ``append``, ``update`` — are also list, set and dict methods, so a rule that read the
name alone would fire on ``answered.append(source)`` and the only way to satisfy it would be to
write the composer oddly instead of correctly. A rule that makes correct code contort itself
teaches people to work around rules. The receiver is not a loophole either: a composer holds what
it was given as instance attributes, which is the one shape in which it could write at all.
"""

#: Rule 39 (M10.4, ADR 0032 §7): a snapshot is neither recorded nor sent. Two errors, one shape:
#: an ``AuditEvent`` built from a snapshot would fill the chain of §32 with things ELA did not
#: decide (ADR 0028 §10) and would carry ``Task.goal`` into it, which rule 23 keeps out; a
#: ``ProviderRequest`` built from one is the day the context leaves the machine, and that day
#: needs the four answers of §57 written first (ADR 0030 §17) — a closed door, not a note.
#: Read as names and attributes, like rules 34, 35 and 36, so it costs no import-linter contract.
#: It is silent on today's tree, and that silence is asserted: the rule guards a door nobody has
#: walked through yet, which is the only moment at which such a door can still be shut.
CONTEXT_SNAPSHOT = "ContextSnapshot"
CONTEXT_NOT_RECORDED = frozenset({"AuditEvent", "ProviderRequest"})

#: Rule 31 (ADR 0026 §6): the API's token is compared only with ``secrets.compare_digest``.
#: The one mutation of eight the suite did not notice: ``compare_digest`` swapped for ``==``
#: leaves 3551 tests green, because 100% branch coverage proves the line runs and says nothing
#: about how long it takes. A property that cannot be timed without measuring the machine is
#: defended in the shape of the code instead.
SECURITY_MODULE = Path("api") / "security.py"
CONSTANT_TIME_COMPARE = "compare_digest"
TOKEN_NAMES = frozenset({"token", "presented", "node_secret", "presented_hash", "secret_hash"})
#: The secret of a node, in every name M12.1 gives it: what the node presents, its SHA-256, the hash
#: the registry keeps, the enrollment code and its hash (M12.1 dec. D, E). Read by two rules. By
#: rule 31, extended, through :data:`COMPARED_SECRET_NAMES`. By
#: rule 46: never inside an ``AuditEvent``, a wire shape of the API, or the entity every reader of
#: the registry holds. The names do not exist yet: the rules are written before the code (ADR 0030
#: §15), so the day it exists it is born inside the fence.
#: M12.5 adds two secrets of the same family and puts them behind the same fence (dec. C.1, E):
#: ``companion_cookie``, the credential a browser carries, and ``bell_topic``, the name of the ntfy
#: topic — which on the public server *is* the password of that topic.
NODE_SECRET_NAMES = frozenset(
    {
        "node_secret",
        "presented_hash",
        "secret_hash",
        "enrollment_code",
        "code_hash",
        "companion_cookie",
        "bell_topic",
    }
)
#: Rule 31, extended (ADR 0037 §16): the names of a node's secret that no module but
#: :data:`SECURITY_MODULE` compares **by value** — ``is None`` stays allowed anywhere, because
#: asking whether a hash exists says nothing about it. Not the enrollment code's: dec. D finds a
#: code by its hash, in the conditional ``UPDATE`` that spends it (``WHERE code_hash = :h``, ADR
#: 0037 §5), and a lookup by the hash of a 256-bit value can leak at most the hash, which is not
#: the code. A node is found by its id instead, and its hash is compared in the middleware.
COMPARED_SECRET_NAMES = frozenset({"node_secret", "presented_hash", "secret_hash"})
#: Rule 46 (M12.1): the three readable boundaries a node's secret must not cross. ``api/schemas.py``
#: is where every wire shape of the API is declared; ``Device`` is the entity the registry hands to
#: every reader — the orchestrator, ``/devices``, the context — so a hash on it would be read by
#: all of them. The ORM row may hold the hash (M12.1 dec. G): it is not a boundary, it is the vault.
#: A path, and so not :data:`DOMAIN_MODULE`, which is the dotted name rule 8 reads.
WIRE_SHAPES = Path("api") / "schemas.py"
#: Rule 46 (M12.1), in :data:`WIRE_SHAPES` only: the names the wire gives the two things §5 hands
#: out once — the enrollment code and the node's secret, ``{device_id, secret, revision}``
#: (ADR 0037 §5). Without them the two answers that carry them would be invisible to the rule that
#: must open their door, and a third shape that carried one would pass in silence.
WIRE_SECRET_NAMES = frozenset({"code", "secret"})
#: Rule 46 (M12.1), the door: the two answers of :data:`WIRE_SHAPES` that hand out, once, the code
#: and the secret (ADR 0037 §5) — and only for :data:`WIRE_SECRET_NAMES`. A hash on either of them
#: is still reported: what they may carry is the value handed out, never what ELA keeps.
ONCE_SECRET_SHAPES = frozenset({"EnrollmentCodeOut", "EnrolledOut"})
ENTITIES_FILE = Path("domain.py")
DEVICE_ENTITY = "Device"
#: Rule 47 (M12.1): who is calling is decided in one place — the middleware of
#: :data:`SECURITY_MODULE` — and every route reads the identity it resolved, never the header it
#: came in. Silent on today's tree, and its silence is asserted: it guards a door nobody has opened
#: yet, which D12 opens — the routes of approvals and cancellation will read the identity, and the
#: shortest way to write that is to read it from the header.
AUTHORIZATION_HEADER = "authorization"
#: Rule 47, extended (M12.5 dec. C.1): a browser cannot set a header, so a browser's credential
#: travels in a cookie — and a second place that read *or wrote* it would be a second place where
#: who is calling is decided, and the one that forgets the revocation. The middleware is the only
#: module of ``ela.api`` allowed to write one.
#:
#: **The names are derived** (M17.2 dec. C.2). Until M17.2 there was one, written here by hand,
#: and the rule was silent beside every other: a second surface would have meant a second literal
#: somebody had to remember. They are read instead from the table of surfaces in
#: :data:`SECURITY_MODULE` — the ``cookie=`` of every ``Surface(...)`` — so a cookie is walked the
#: day the surface that carries it is written, and an empty derivation is a failure of its own
#: (``tests/architecture/test_layers.py``).
SURFACE_CLASS = "Surface"
COOKIE_FIELD = "cookie"
#: Rule 55 (M12.5 dec. D; ADR 0043): the pages of a surface are another representation of the
#: routes, not a second way into the world. A page module may call the route functions of
#: ``ela.api`` — handing them the world it was given — and must not reach a port, a store, the
#: catalogue or the executor *through* it: «un Command Center che leggesse il database sarebbe un
#: secondo ELA» (``docs/STATO.md``, 5.10). The shape of rule 28 for the CLI, at the other end of
#: the same boundary, and with no door: there is no attribute of ``Ela`` a page needs, because what
#: a page shows has to exist in a route first — which is why ``ApprovalOut`` grew (dec. F).
#:
#: **Which modules are pages is derived** (M17.2 dec. C.1). Until M17.2 it was one path, written
#: here, and the rule was mute wherever that file was not: with two surfaces it would have been
#: two names by hand, and at the third somebody would forget one. A page module is a module of
#: ``api/`` that **declares an ``APIRouter`` and names the composer** — it serves pages as routes.
#: That shape is also what leaves the middleware out without an exemption: ``api/security.py``
#: composes two refusals but declares no router and serves nothing, and it is the one module that
#: *must* read the world, because it answers «who is calling» (rule 47).
ROUTER_CLASS = "APIRouter"
COMPOSER_MODULE = "pages"
COMPOSED_WORLD = "ela"
#: Rule 56 (M12.5 dec. E; ADR 0043 §8): the bell's vocabulary is closed **by the shape of the
#: port** — one method per thing that can ring, and one caller for each. The voices are read from
#: the port itself (its ``async def``s), not listed here: a second voice added tomorrow is walked
#: by this rule the day it is written, and it has to arrive with its caller.
PORTS_FILE = Path("ports.py")
BELL_PORT = "Bell"
#: A voice of the bell and the one module that may ring it: the executor for a request for consent,
#: and for the projects who tells the user of them (M14.7, ADR 0084 §10), and not even the room.
_OF_THE_PROJECTS = Path("executive") / "ringing.py"
BELL_CALLERS = frozenset(
    {
        ("approval_waiting", Path("executive") / "executor.py"),
        ("stage_finished", _OF_THE_PROJECTS),
        ("project_waits_for_you", _OF_THE_PROJECTS),
        ("project_on_hold", _OF_THE_PROJECTS),
    }
)
#: And no parameter of a voice is a ``str``: what the user is told is composed by the adapter from
#: a table of its own, so «niente dell'utente nel testo» is a property of the types and not of
#: everybody's attention (dec. E).
FORBIDDEN_VOICE_PARAMETER = "str"
#: Rule 57 (M12.5 dec. D; ADR 0043 §5): every page of ``ela.api`` — the answers, the ``401`` that
#: is the enrolment form, the ``404`` «non esiste», the errors under the prefix — is composed by
#: :data:`HTML_COMPOSER`, which is where the ``Content-Security-Policy`` is put on it. A response
#: built beside it would be a page without the header that makes «niente JavaScript» true in the
#: browser and not only in the templates.
HTML_COMPOSER = Path("api") / "pages.py"
HTML_RESPONSE = "HTMLResponse"
HTML_MEDIA_TYPE = "text/html"
#: Rule 48 (M12.2, ADR 0038): the port of the assignments returns the row *as written* — ``OFFERED``
#: even when it has expired — and whoever decides goes through the service, which derives the
#: expiry and writes the task's heartbeat before every expiry it sets (dec. G). The mirror of rule
#: 21, for the same reason as ADR 0016 §3. Born with no exemption: nobody names the port yet, and a
#: door opens with the code behind it (ADR 0027 §3).
ASSIGNMENT_PORT = f"{ROOT_PACKAGE}.ports.AssignmentStore"
#: Rule 48's door, opened by the commit that writes the service (ADR 0027 §3): the one module that
#: derives the expiry and writes the heartbeat in front of it.
ASSIGNMENT_PORT_READERS = (f"{ROOT_PACKAGE}.executive.assignments",)
#: Rule 49 (M12.2, ADR 0038): an assignment names a node and carries a bearer title, and one built
#: by hand skips ``ensure_placed`` and every check on the decision. The mirror of rule 30: «a
#: defence that can be bypassed by building by hand the object it defends is not a defence» (ADR
#: 0026 §5).
ASSIGNMENT_MODEL = "Assignment"
#: Rule 49's doors, each opened by the commit that writes the code behind it (ADR 0027 §3): the
#: mapper that rebuilds an assignment from its row, validated on every read, and the fake of
#: ``ela.testing``, which keeps rows too and rebuilds the same way — so that it moves a row by its
#: fields and never copies the entity past its validators (the reason rules 5 and 15 watch
#: ``model_copy``). ``ela.testing`` never reaches production (rule 6).
ASSIGNMENT_BUILDERS = (
    Path("executive") / "assignments.py",
    Path("infrastructure") / "persistence" / "mappers.py",
    Path("testing") / "fakes.py",
)
#: Rules 49, 51, 52 (M12.2): besides the call of the class, the doors pydantic leaves open to build
#: a model — one of them, ``model_construct``, without even validating it.
MODEL_CONSTRUCTORS = frozenset({"model_validate", "model_validate_json", "model_construct"})
#: Rule 50 (M12.2, ADR 0038): the engine cannot know whether the store holds anything for a step,
#: and releasing a step somebody may have run is the double execution the protocol exists to
#: prevent. The guard lives in the caller, so the caller is one. The mirror of rule 10 (ADR 0008
#: §12).
RELEASE_METHOD = "release_step"
#: Rule 50's door, opened by the commit that writes the service: the one caller that can see the
#: store holds nothing for the step.
RELEASE_CALLERS = (Path("executive") / "assignments.py",)
#: Rule 51 (M12.2, ADR 0038, dec. N): an order carries the user's arguments to a node, and its one
#: way out is the answer to the request of the node it was assigned to. The composer of
#: :data:`WORK_ORDER_COMPOSER` builds it and no other module does, and the composer imports no
#: network client: that is the half an AST can see. The other half — the two ids compared — is a
#: test at runtime (criterion 21). Rule 35 does not look at ``ela.api``, and rule 3 lets it import
#: network libraries: this rule is the difference.
WORK_ORDER_MODEL = "WorkOrderOut"
WORK_ORDER_COMPOSER = Path("api") / "nodes.py"
NETWORK_CLIENTS = frozenset({"httpx", "urllib.request", "http.client", "socket"})
#: Rule 52 (M12.2, ADR 0038, dec. B): the node delivers an envelope, a DTO, and the Core mints the
#: result — an id derived from the assignment, a time from its own clock (M12.1, D1, D7). A route
#: that built the entity from the envelope would pass every other test and put the node's id and
#: the node's clock into the store and the chain of §32.
RESULT_MODEL = "ExecutionResult"

#: Rule 22 (ADR 0017 §6): the orchestrator advises and never commands. A package that cannot
#: reach the Task Engine cannot fail a task because it found no node.
DEVICES_PACKAGE = f"{ROOT_PACKAGE}.{DEVICES_DIR}"
DEVICES_FORBIDDEN = (f"{ROOT_PACKAGE}.{TASKS_DIR}",)
#: Rule 29 (ADR 0025 §4): what a tool produced is the user's content too, and one model of
#: ``ela.api`` carries it out. ``ExecutionResultOut`` lives in ``schemas.py`` because that is
#: where every wire shape of the API is declared, so the single reader is that file.
API_DIR = "api"
OUTPUT_NAME = "output"
OUTPUT_MODEL = "ExecutionResultOut"
OUTPUT_SCHEMAS = Path("api") / "schemas.py"
#: And since M12.2 (ADR 0038 §4) one model carries it **in**: the envelope a node delivers holds
#: what its tool produced, on its way to the store. Rule 29 is about the boundary the content
#: crosses *outwards*; what keeps the envelope honest is rule 52 — no module of ``ela.api`` builds
#: the entity — so the same word in the other direction is a declared exemption and not a hole.
ENVELOPE_MODEL = "WorkResultIn"
#: Rule 23 (ADR 0018 §5): the arguments of a step are the user's content (§57). They live in the
#: plan and in the private database; the audit log records the *targets* of a call, never what was
#: passed. With ADR 0018 the arguments became a persisted field read in three places, so the
#: convention of the executor's docstring becomes a rule.
AUDIT_EVENT = "AuditEvent"
ARGUMENTS_NAME = "arguments"

#: Rule 24 (ADR 0020 §11): ``anthropic`` is importable only from ``ela.providers.anthropic``.
#: Rule 3 lets *all* of ``providers``, ``infrastructure`` and ``api`` import an infrastructure
#: library; "one module imports the SDK" (§26, §50) needs its own rule, or it is a sentence in a
#: README. The exemption is a directory, not a name: everything under the adapter may import it.
ANTHROPIC_LIBRARY = "anthropic"
PROVIDERS_DIR = "providers"
PROVIDERS_PACKAGE = f"{ROOT_PACKAGE}.{PROVIDERS_DIR}"
ANTHROPIC_ADAPTER_DIR = Path(PROVIDERS_DIR) / ANTHROPIC_LIBRARY
ANTHROPIC_ADAPTER_MODULE = f"{PROVIDERS_PACKAGE}.{ANTHROPIC_LIBRARY}"

#: M11.3: where the words of ELA are put on the wire. Separate from :data:`VOICE_MODULES` because
#: this is the half ADR 0033 §7 promised M11.3 could reopen — **and only this half**: here
#: ``httpx`` is the job, so rule 35 cannot hold, and what holds instead is rule 42, which is
#: narrower and says where those words may go.
ELEVENLABS_ADAPTER_DIR = Path(PROVIDERS_DIR) / "elevenlabs"

#: Rule 27 (ADR 0023 §12): the concrete implementations are named by the composition root and by
#: nobody else. Rule 4 asks the same question of five packages, because they were the only ones it
#: could be asked of; with a composition root it is asked of everything — ``ela.api`` included,
#: which receives the world already built and does not build it.
COMPOSITION_DIR = "composition"
COMPOSITION_PACKAGE = f"{ROOT_PACKAGE}.{COMPOSITION_DIR}"
CONCRETE_ALLOWED = frozenset({PROVIDERS_DIR, "infrastructure", COMPOSITION_DIR})
#: Rule 19's one exemption (ADR 0015 §9, ADR 0023 §8): the module of the API through which the
#: user answers. Promised when the rule was written, opened now that the code behind it exists.
APPROVAL_RESPONDER = Path("api") / "approvals.py"

#: Rule 28 (ADR 0024 §7): the CLI talks to the ELA that is running, and never becomes a second
#: one. Two clauses inside the package — no module of it names ``build`` or ``Ela``, and only
#: ``cli/serve.py`` may reach ``ela.api`` or the composition root, because starting the process is
#: the one command that is not a call — and one clause outside it: nobody imports ``ela.cli``, a
#: CLI that is imported having become a library without anyone deciding so.
CLI_DIR = "cli"
CLI_PACKAGE = f"{ROOT_PACKAGE}.{CLI_DIR}"
CLI_SERVE = Path(CLI_DIR) / "serve.py"
#: M12.3 (dec. C): ``build_node`` and ``NodeWorld`` join them the day the second way to compose a
#: world exists. A fence with a new gate in it is not a fence, and ``ela node run`` composes
#: nothing itself — ``cli/node.py`` calls ``ela.node.run(...)``, which is outside ``cli/``, exactly
#: the shape ``serve.py`` already has.
COMPOSED_NAMES = frozenset({"build", "Ela", "build_node", "NodeWorld"})
CLI_FORBIDDEN_INTERNAL = (f"{ROOT_PACKAGE}.api", f"{COMPOSITION_PACKAGE}.root")

#: Rule 25 (ADR 0021 §5): ``ModelProvider.complete`` is called from one module, the tool of
#: ``model.complete``. It is where the user's content leaves this machine (§57), and it may leave
#: only under a decision of the Guardian (§27) — which is a property of *that* module, not of the
#: call. A second caller would be content going out on some other path. The definitions
#: (``ports.py``, the adapter, the fakes) are ``def complete``, not calls, and are not reported.
MODEL_TOOL_MODULE = Path("tools") / "model.py"
COMPLETE_METHOD = "complete"
#: The one homonym: ``TaskEngine.complete`` closes a task (ADR 0008). The exemption is the
#: receiver, an attribute named ``_engine``, and not the module — a field called ``_engine``
#: holding a provider would be reported, and a provider called through any other name is too.
ENGINE_RECEIVERS = frozenset({"_engine"})

#: Rules 60 and 61 (M14.1, ADR 0057): the method by which a tool says the most its call can cost,
#: before the call. The cap reserves that amount on the ``STARTED`` record of ADR 0021 §1.
WORST_CASE_METHOD = "worst_case"
#: Rule 60's one door: the base class, whose ``worst_case`` is the default — ``None``, a tool that
#: spends nothing — and whose two flags have no default at all (the registry refuses silence).
BASE_TOOL_MODULE = Path("tools") / "base.py"

#: Rule 62 (M14.2, ADR 0058): the door a plan enters a task by is the Task Engine's ``plan``, and
#: two modules open it — the route of a plan written by hand and ELA's Planner. The receiver
#: decides, as for rule 61: ``repository.plan(…)`` reads a plan and is not the door.
PLAN_METHOD = "plan"
PLAN_RECEIVERS = frozenset({"engine", "_engine"})
PLAN_DOORS = frozenset(
    {
        Path("api") / "tasks.py",
        Path("executive") / "planner.py",
        Path("executive") / "sessions.py",
        Path("executive") / "projects.py",
        Path("executive") / "errands.py",
    }
)
#: The third door since M14.3 (ADR 0060): the room of the guided sessions plans the child task of a
#: gesture — one step, the capability the model asked for, the catalogue's risk, the session's
#: sites as ``within`` — and the slug stays the one of M14.2, read with ADR 0060 beside it.
#: The fourth since M14.7 (ADR 0084 §6): the room of the projects plans the child task of a leg —
#: one step, whose one argument is the project — and the task a project is born in.
#: The fifth since M15.4 (ADR 0088 §1): who makes the tasks ELA gives itself plans each of them —
#: one step, whose one argument is the id of something the person said.
#: Rule 66 (M13.12, ADR 0062): a policy of §59 is born only at the route of its creation. Three
#: parts: outside :data:`POLICY_ROUTE` nobody calls :data:`POLICY_FACTORY`; nobody saves a grant
#: (``.grant(``, **on any receiver** since M13.14 — answer 33 of the review of its SPEC, ADR 0068:
#: ``grant`` is a member of ``AuthorizationStore`` alone, so a store held under another name is a
#: store all the same) but the route and the executor — and the executor only one bound, in the
#: same function, from :data:`APPROVAL_FACTORY`; nobody revokes one but the route, and no module of
#: ``ela.tools`` names :data:`STORE_PORT`. **For the revocation the receiver decides**, as for rule
#: 62: ``ela.devices.revoke(…)`` revokes a node, not a policy — and a revocation outside the route,
#: on a store under another name, takes away and never widens: declared in ADR 0068.
POLICY_FACTORY = "authorization_from_policy"
POLICY_ROUTE = Path("api") / "policies.py"
APPROVAL_FACTORY = "authorization_from_approval"
STORE_RECEIVERS = frozenset({"authorizations", "_authorizations"})
GRANT_METHOD = "grant"
REVOKE_METHOD = "revoke"
STORE_PORT = "AuthorizationStore"
#: Rule 67 (M13.9, ADR 0063): what covers a ``MEDIUM`` read a guided session's model wrote is the
#: room's word about that session — open, in which task, of which capability, on which sites —,
#: read when the step is decided. Outside :data:`SESSION_ROOM` nobody builds a
#: :data:`SESSION_COVER_MODEL`: not a tool, not the executor that hands it to the Guardian, not a
#: route. A word anybody could write would be a cover anybody could give themselves.
SESSION_COVER_MODEL = "SessionCover"
SESSION_ROOM = Path("executive") / "sessions.py"
#: Rule 68 (M13.9, ADR 0063): a password taken from the vault travels inside a ``Secret``, which
#: shows nothing of itself and opens with one method, :data:`OPENING_METHOD`. Only the adapters of
#: :data:`MACHINE_ADAPTER_DIR` — the one that reads it from the vault and the one that types it
#: into a page — and the fakes of :data:`TESTING_DIR`, which stand in for those two, call it. A
#: tool, a route or the executor opening one would hold a password where a result, a message or a
#: log line is one statement away.
OPENING_METHOD = "reveal"
#: Rule 69 (M13.9, ADR 0063; the fifth criterion of the registration): the folder of the browser's
#: profile holds the user's sessions, and is read by its adapter and by nothing else in ELA. The
#: line that declares it is :data:`PROFILE_FIELD`; it is named by the settings, which declare and
#: check it, and by the composition root, which hands the folder to the adapter under another
#: name — :data:`PROFILE_READERS` — and by no other module: not a route, not a tool, not the
#: audit. Whoever else needs to know something of the profile asks the port, which answers with
#: facts.
#: **And since M13.11 the composition root of a node** (S2, 8; ADR 0079): a Windows node has a
#: profile of its own, and ``composition/node.py`` hands its folder to the adapter as ``root.py``
#: does on the Core.
PROFILE_FIELD = "browser_profile_dir"
PROFILE_READERS = frozenset(
    {
        Path(COMPOSITION_DIR) / "settings.py",
        Path(COMPOSITION_DIR) / "root.py",
        Path(COMPOSITION_DIR) / "node.py",
    }
)
#: Rule 72 (M13.9c, ADR 0066 §3): the vault's program is launched by the vault's adapter alone,
#: with its closed list of commands (ADR 0063 §2) — a program of the terminal is launched with the
#: arguments of a plan, and the settings refuse a configuration that makes the vault's program one
#: of the terminal's. The line that declares it is :data:`VAULT_FIELD`; it is named by the settings,
#: which declare and check it, and by the composition root — :data:`VAULT_READERS` —, which hands it
#: to :data:`VAULT_RECEIVERS` and to nothing else: the adapter, which launches it; the vault's
#: door, which fixes its identity and launches nothing (a tool launches no process: rule 32); and
#: **the terminal's table of programs, which is told it so as to refuse it at every launch**
#: (decision 28 of the review after the red CI of ``56c672c``: the check of the start-up is a
#: belief about the launch). Each receiver is named by its class and its constructor — two of the
#: three are called ``fixed``, and a name alone would let any ``fixed`` in.
VAULT_FIELD = "vault_program"
VAULT_READERS = frozenset(
    {Path(COMPOSITION_DIR) / "settings.py", Path(COMPOSITION_DIR) / "root.py"}
)
VAULT_ROOT = Path(COMPOSITION_DIR) / "root.py"
VAULT_RECEIVERS = frozenset({"BitwardenVault", "VaultDoor.fixed", "Programs.fixed"})
#: Rule 73 (M13.13, ADR 0066): the files of a page, as far as a static test sees them. Under
#: :data:`MACHINE_ADAPTER_DIR`, a call of :data:`FILE_GIVING_CALL` is handed **one payload of
#: bytes** — a dictionary written there, with the key :data:`BYTES_KEY` — and never a path or a
#: list of paths: a path given to the engine is a file the engine reads by itself, whatever ELA
#: read when it asked. And :data:`DOOR_COMMAND` is sent **with the behaviour written beside it**,
#: one of :data:`DOOR_BEHAVIOURS`: never ``allow``, which writes under the name the site chooses
#: and overwrites in silence (measure (c) of M13.10), never ``default``, never a dictionary built
#: elsewhere, which nobody reading the call can check. **What the rule cannot see**: that the
#: folder is the one of the target, and that the door is closed again — held by the tests of the
#: behaviour on the real browsers.
#: Rule 74 (M13.14, ADR 0068): a program is launched by the terminal. No policy of §59 covers a
#: capability that launches a program the plan chooses (``LAUNCHES_A_PROGRAM`` in
#: ``ela.permissions.rows``): a program launched as the user can read the Core's token and create a
#: policy, and only the user creates one. The set is true only if no other tool can launch one, so
#: in ``ela.tools`` the port that launches, :data:`LAUNCHER_PORT`, is named by
#: :data:`LAUNCHER_HOLDERS` alone — the terminal's module, whose tool holds it, and the registry,
#: which hands it over — and by no other module: a tool that held a launcher would be a capability
#: that launches, outside the set. **What the rule cannot see**: a program launched through another
#: door — a process the tool spawns by itself, which rule 32 refuses, or an adapter that launches —;
#: the vault's program and the browser are launched by their adapters with ELA's own arguments.
LAUNCHER_PORT = "CommandLauncher"
LAUNCHER_HOLDERS = frozenset({Path(TOOLS_DIR) / "terminal.py", Path(TOOLS_DIR) / "registry.py"})
#: Rule 75 (M13.14b): how a sentence of the product must not call ELA's own command — it is ``ela``.
UV_RUN_ELA = "uv run ela"
#: Rule 76 (M14.1c, ADR 0077): the model of the adapter, the one module that makes one, and the copy
#: of a dataclass that would make one too.
MODEL_CLASS = "Model"
MODELS_MODULE = Path("providers") / "anthropic" / "models.py"
DATACLASSES = "dataclasses"
MODEL_COPY = "replace"
FILE_GIVING_CALL = "set_input_files"
BYTES_KEY = "buffer"
DOOR_COMMAND = "Browser.setDownloadBehavior"
DOOR_BEHAVIOUR_KEY = "behavior"
DOOR_BEHAVIOURS = frozenset({"allowAndName", "deny"})
#: Rule 70 (M13.4f, ADR 0064): the gate of the browser **looks at** the requests the browser makes,
#: and makes none in its place. Until M13.4f it was a route of Playwright's that fetched the
#: document of the main frame itself and handed it to the page: the driver chose the cookies of
#: that request beside the browser, answered by itself a question the browser asks another site,
#: and was called for one hop of a chain of redirects (measured on 2026-10-12). So the adapters of
#: :data:`MACHINE_ADAPTER_DIR` call none of :data:`REDOING_CALLS` — a route, what a route does with
#: a request, and the detaching of a session, which does not return with a request paused — and
#: name none of :data:`COMMANDS_NEVER_SENT`, the same things said in the browser's own protocol:
#: an alert that is turned off lets go what it had paused, an answer given in the site's place or
#: changed on its way is a request redone, and a session detached by its target is a session
#: detached. **What the rule cannot see** is a request let go with something changed — the same
#: command the gate sends, with more in it: that is held by the test that compares what a site
#: receives through the gate with what the browser alone sends.
REDOING_CALLS = frozenset({"route", "unroute", "route_from_har", "fetch", "fulfill", "detach"})
#: Rule 71 (M13.10, ADR 0065): what a question named for its tool — the second bag beside an
#: approval, kept under the executor's constant :data:`NAMED_CONSTANT` — goes to the tool with the
#: yes, and **nowhere else**: no module names it inside the building of an :data:`AUDIT_EVENT`
#: (the audit is the log that is never redacted, and for a login the bag holds the id of an entry of
#: the vault, which no surface shows), and no module of :data:`API_DIR` names it at all (no route
#: serves it). **Anchored to the constant and not to the word**: ``named`` is a function of
#: ``ela.ports`` and a method of ``SessionGestures``, and a rule on the word would find them.
NAMED_CONSTANT = "NAMED"
COMMANDS_NEVER_SENT = frozenset(
    {"Fetch.disable", "Fetch.fulfillRequest", "Fetch.continueResponse", "Target.detachFromTarget"}
)
#: Rule 63 (M14.2, ADR 0058): the plan is independent of the device (§13), so the Planner's module
#: names nothing of the machines. A contract of import-linter cannot say it: the Planner imports the
#: runner, and the runner the orchestrator.
PLANNER_MODULE = Path("executive") / "planner.py"
DEVICE_WORDS = ("device", "orchestrat", "placement", "node")
#: Rule 64 (M13.1e, ADR 0059): the words of the transition that ended a task have one reader. The
#: engine writes ``new_state`` in the payload of every transition, and ``ela.tasks.ending`` reads it
#: back; a third module that looked for the transition by itself would be the second copy of the
#: reason decision A of M13.1e forbids.
END_KEY = "new_state"
END_MODULES = frozenset({Path("tasks") / "engine.py", Path("tasks") / "ending.py"})
#: Rule 65 (M14.3, ADR 0060): who spends passes the gate. The two passes of the cap — what the gate
#: gives a ``STARTED`` record it reserved, and what the budget of a guided session gives one call
#: it admitted —, minted in one module.
ADMISSION_TYPE = "Admission"
RESERVATION_TYPE = "Reservation"
PASS_TYPES = frozenset({ADMISSION_TYPE, RESERVATION_TYPE})
SPENDING_MODULE = Path("executive") / "spending.py"
#: The field that holds the key of the model's provider: a package with a module that reads it is
#: a package that holds the key, and calls the provider only in the two forms of the rule.
KEY_FIELD = "anthropic_api_key"
#: How a call leaves for the provider: the SDK's ``messages.create`` and an HTTP client's verbs.
NETWORK_CALLS = frozenset({"create", "send", "post", "stream", "request"})
#: Who launches a session, by the receiver's name — the heuristic of rules 61 and 62.
SESSION_RECEIVERS = frozenset({"sessions", "_sessions"})
#: The door with no pass (M14.7, ADR 0083 §7): the leg of a session on the user's subscription, and
#: the whole of what it carries. Closed: a field more is a line here, and somebody who reads it.
LEG_CLASS = "ProjectLeg"
LEG_FIELDS = frozenset(
    {
        ("project", "ProjectId"),
        ("prompt", "str"),
        ("instructions", "str"),
        ("model", "str"),
        ("resume", "str | None"),
        ("trade", "LegTrade"),
        ("managers", "tuple[str, ...]"),
        ("kept", "tuple[ProjectStage, ...]"),
        ("commit", "str | None"),
        ("pages", "tuple[str, ...]"),
    }
)

#: The in-memory fakes: used by tests only, never by production code (ADR 0005).
TESTING_PACKAGE = f"{ROOT_PACKAGE}.testing"
TESTING_DIR = "testing"
#: What the fakes may import besides the standard library: the domain and the ports, which is
#: what ADR 0002 and contract 5 have always said this rule allows. ``ela.testing`` itself was in
#: the list and no module used it — ``fakes.py`` is one module — so the list said something the
#: documentation never did. Withdrawn by ADR 0027, which closes a doc-vs-code drift rather than a
#: decision: a second module under ``testing/`` will reopen it as an addition, with its reason.
TESTING_ALLOWED_INTERNAL = (f"{ROOT_PACKAGE}.domain", f"{ROOT_PACKAGE}.ports")
#: The only state a Task may be *born* in outside the state machine.
INITIAL_STATE = ("TaskState", "CREATED")
#: Rule 13 (ADR 0010): the permissions package imports the standard library, the domain, the
#: ports, itself and the JSON Schema validator — never a tool, a provider, the engine, the audit.
PERMISSIONS_DIR = "permissions"
PERMISSIONS_PACKAGE = f"{ROOT_PACKAGE}.permissions"
PERMISSIONS_ALLOWED_INTERNAL = (DOMAIN_MODULE, f"{ROOT_PACKAGE}.ports", PERMISSIONS_PACKAGE)
PERMISSIONS_ALLOWED_EXTERNAL = frozenset({"jsonschema"})
#: Rule 12 (ADR 0011): outside the Guardian nobody builds an allowing decision. The fakes may:
#: rule 6 keeps them out of production, and a table-driven fake must be able to answer ALLOWED.
DECISION_MODEL = "PermissionDecision"
DENIED_OUTCOME = ("PermissionOutcome", "DENIED")
DECISION_BUILDERS_EXEMPT = frozenset({PERMISSIONS_DIR, TESTING_DIR})
#: Rule 14 (ADR 0011): outside ``ela.permissions`` nobody calls ``decide`` — only ``authorize``,
#: which writes the audit event. No exemption: the fake *defines* ``decide``, it never calls it.
DECIDE_METHOD = "decide"
#: Rule 15 (ADR 0012): outside ``ela.permissions`` nobody builds an ``Authorization`` or widens one
#: by ``model_copy`` — every production grant is born from one of two functions of that package,
#: ``authorization_from_approval`` and, since M13.12, ``authorization_from_policy`` (ADR 0062;
#: where the second may be called is rule 66). The persistence mapper reads grants back from rows,
#: it does not coin them, and is the one exact-path exemption. ``bounds`` is a field a copy could
#: widen since M13.12. ``revoked_at`` is not here, on purpose: it is a field of ``Device`` too
#: (ADR 0037 §12), and a rule on names would report the revocation of a node. Rule 66 says who may
#: revoke, and does not stop a copy read before the revocation from reaching the Guardian: that
#: copy is not spent because ``consume`` rereads the row (``revoked_at IS NULL``, ADR 0062 §2),
#: which ``tests/executive/test_policy_question.py`` sees refuse.
AUTHORIZATION_MODEL = "Authorization"
AUTHORIZATION_WIDENING_FIELDS = frozenset(
    {
        "approval_id",
        "task_id",
        "step_id",
        "scope",
        "expires_at",
        "max_uses",
        "capability_id",
        "bounds",
    }
)
#: ``ela.testing`` was exempt here too and never coined a grant — the fakes import
#: ``Authorization`` as a type, they do not build one. Withdrawn by ADR 0027; unlike rule 12,
#: whose fake must be able to answer ALLOWED, no fake is the legitimate author of a grant.
AUTHORIZATION_BUILDERS_EXEMPT = frozenset({PERMISSIONS_DIR})
AUTHORIZATION_READER = PERSISTENCE_MAPPERS
#: Rule 16 (ADR 0013): only the executor calls ``Tool.execute``. The exemption is one exact path;
#: a receiver named like a SQLAlchemy session or cursor is SQL's ``execute``, not a tool's — an
#: exemption by name, closed and tested.
EXECUTOR_MODULE = Path("executive") / "executor.py"
EXECUTE_METHOD = "execute"
#: Rule 16 (ADR 0019 §3): ``self._executor.execute(...)`` is the runner driving the executor, not
#: a second place where a tool runs. One receiver name **in one module**: the exemption belongs to
#: the runner, not to the name, so an attribute called ``_executor`` anywhere else does not
#: inherit it (review of M6.3). Everything else called ``.execute(...)`` outside the executor is
#: still reported.
RUNNER_MODULE = Path("executive") / "runner.py"
EXECUTOR_RECEIVERS = frozenset({"_executor"})
#: Rule 16 (ADR 0039 §3, M12.3): the node's cycle runs the call the Core sent it, and it is the
#: only other place a tool runs. **By path and by receiver**, not by package: one module of
#: ``ela.node``, and in it only a local called ``tool`` — so a second module of the node, or a
#: differently named receiver in this one, is reported like everything else. The reason is M12.1
#: D1's and it is a reason about machines, not about code: the Core's executor stays the only
#: thing that runs a tool **on this machine**, and this is the only thing that runs one on a
#: machine the Core is not.
NODE_RUNNER_MODULE = Path("node") / "runner.py"
NODE_TOOL_RECEIVERS = frozenset({"tool"})
#: Rules 53 and 54 (ADR 0039 §5, M12.3; M12.4 dec. A): the package a node's cycle lives in.
NODE_DIR = "node"
#: Rule 53: what minting a deadline looks like. ``timedelta(...)`` is how a duration becomes a
#: point in time, and ``expires_at=`` is how one is handed to something that stores it. Reading the
#: Core's own value back — ``datetime.fromisoformat(order["expires_at"])`` — is neither: it is a
#: subscript of a mapping the Core sent, not a construction, and the rule is deliberately blind to
#: it. Subtracting two instants to learn how long is left is not minting either, and stays legal.
DEADLINE_BUILDERS = frozenset({"timedelta"})
DEADLINE_FIELD = "expires_at"
#: Rule 53, ***widened on 2026-12-11*** (M13.11, S4; ADR 0082; point 15): **the room of the pages
#: a node holds between two steps** is the node's code, and it lives in the composition of the node
#: only because ``ela.node`` imports that module and the room cannot import ``ela.node`` back. Its
#: class is read as if it were under ``ela.node``; the rest of the module is not.
NODE_ROOM_MODULE = Path("composition") / "node.py"
NODE_ROOM_CLASS = "NodePages"
#: Rule 54 (M12.4 dec. A): the questions that name a system — by import (``import platform``,
#: ``from sys import platform``) or by attribute (``os.name``, ``sys.platform``,
#: ``sys.version_info``). A dotted name, matched as a prefix of what is imported and exactly against
#: what is read, so ``import sys`` and ``os.open`` stay legal.
MACHINE_QUESTIONS = frozenset({"platform", "sys.platform", "sys.version_info", "os.name"})
#: Rule 54: the other way of asking, and the likelier one — whether ``os`` *has* something.
#: ``getattr(os, "O_NOFOLLOW", 0)`` was in the secret's writer until M12.4 dec. B.
MACHINE_PROBES = frozenset({"getattr", "hasattr"})
PROBED_MODULE = "os"
#: ``connection`` was in this set and no module ever used it: ADR 0013 §9 wrote three names and
#: the persistence has always executed through ``session`` and ``cursor``. Withdrawn by ADR 0027,
#: with its price written there: the day the persistence executes on a ``connection`` this rule
#: speaks, and reopening the name is one line plus a reason, not an accident.
SQL_EXECUTORS = frozenset({"session", "cursor"})
# Rule 17 (ADR 0014 §9): only the executor completes a step, and only after verification.
COMPLETE_STEP_METHOD = "complete_step"
# Rule 17, extended by M6.3c (ADR 0054 §4): and only the executor stops one — it is the one that
# knows whether the step's tool passed its point of no return.
STOP_STEP_METHOD = "stop_step"
# Rule 58 (M6.3c, ADR 0054 §2): the stop of a task is raised in the engine and nowhere else. The
# engine's method that hands out the event of a task, the one place that may raise it, the stop of
# one call — the only thing outside the engine the event may be handed to —, the module that
# defines it, and what raising looks like.
STOP_SIGNAL_METHOD = "stop_signal"
STOP_RAISER = Path(TASKS_DIR) / "engine.py"
STOP_OF_A_CALL = "StopOfTask"
STOPS_MODULE = Path("executive") / "stops.py"
RAISE_METHOD = "set"
# Rule 58, widened by M13.11 (the stop; ADR 0080 §1–§2; the adversary of the stop of the third part,
# 10): **on a node** the stop of a tool's call is raised only where the question is answered — the
# module of the node's stop, the one method of the answer —; and **for a node** the end of a task is
# read only by the one module that composes ``stopped``: under the two packages that answer a node,
# nobody else calls the reader of the end.
NODE_STOP_MODULE = Path(NODE_DIR) / "stop.py"
THE_ANSWER = "_question"
END_READER = "ended"
READING_FOR_A_NODE = ("api", "executive")
STOP_COMPOSER = Path("executive") / "assignments.py"
# Rule 59 (M6.3c, ADR 0054 §3): the stop of a task arrives per call, never at construction. The
# names of its types, and the method that builds an object.
STOP_TYPES = frozenset({"TaskStop", STOP_OF_A_CALL, "NodeStop"})
"""``NodeStop`` since 2026-12-10 (M13.11, ADR 0080 §2): the node's stop is one per call too."""
CONSTRUCTOR = "__init__"
RESPOND_METHOD = "respond"
# Rule 79 (M14.7, ADR 0083 §9): the answer to a question of a session, recorded in one place.
ANSWER_METHOD = "record_answer"
QUESTION_CLOSER = Path("api") / "questions.py"
# Rule 80 (M14.7, ADR 0084 §7): what only the user says of a project, and the kind each is kept by.
WORDS_OF_THE_USER = frozenset(
    {
        "ModelChosen",
        "PlanApproved",
        "ChangeAsked",
        "ProjectResumed",
        "ProjectClosed",
        "PhoneSet",
        "NoticeSaid",
        "NoticeWished",
        "NoticeWishDropped",
        "RepositoryNamed",
        "WholeApproved",
    }
)
KINDS_OF_THOSE_WORDS = frozenset(
    {
        "MODEL_CHOSEN",
        "PLAN_APPROVED",
        "CHANGE_ASKED",
        "PROJECT_RESUMED",
        "PROJECT_CLOSED",
        "PHONE_SET",
        "NOTICE_SAID",
        "NOTICE_WISHED",
        "NOTICE_WISH_DROPPED",
        "REPOSITORY_NAMED",
        "WHOLE_APPROVED",
    }
)
USER_S_DOOR = Path("api") / "projects.py"
WHERE_FACTS_ARE_DEFINED = Path("domain.py")
READERS_OF_A_FACT = frozenset({"isinstance", "last"})
"""The two calls that take the class of a fact to look for it: nothing is built by either."""
# Rule 81 (M14.7, ADR 0085 §3): who holds the key of GitHub, who speaks with it, and who makes it do
# something. The setting with the file of the key and the two modules that name it; the adapter, by
# folder, the names that are its own and the one that composes it; an address of GitHub and the
# modules that write one; the calls that change something there and the one module that makes them.
GITHUB_KEY_FIELD = "github_token_file"
GITHUB_KEY_READERS = frozenset(
    {
        Path("composition") / "settings.py",
        Path("composition") / "root.py",
        Path("cli") / "setup.py",  # the empty line of a new configuration
    }
)
GITHUB_ADAPTER_DIR = Path("infrastructure") / "github"
GITHUB_ADAPTER_NAMES = frozenset({"GitHubHost", "read_key"})
GITHUB_COMPOSER = Path("composition") / "root.py"
GITHUB_ADDRESS = "GITHUB"
GITHUB_NAME = re.compile(r"github\\?\.com", re.IGNORECASE)
GITHUB_ADDRESS_WRITERS = frozenset(
    {
        Path("domain.py"),
        GITHUB_ADAPTER_DIR / "host.py",
        GITHUB_ADAPTER_DIR / "address.py",
        Path("permissions") / "capabilities.py",  # the head of the places a policy names
        Path("tools") / "github.py",  # where the work goes, in the question
        Path("api") / "schemas.py",  # the link to the pull request
        Path("composition") / "fences.py",  # the command the user runs with their own git
    }
)
GITHUB_GESTURES = frozenset({"push", "open_pull", "set_words"})
GITHUB_SENDER = Path("executive") / "sending.py"
WORKFLOWS_START_AT = "push"
WORKFLOW_READERS = frozenset(
    {
        Path("executive") / "remote.py",
        Path("api") / "project_words.py",
        GITHUB_ADAPTER_DIR / "workflows.py",
    }
)
# Rule 82 (M14.7, ADR 0085 §2): what a step says of GitHub is compared, and never used. The one
# module that reads a step, how it reads it, the type that carries the three places on and the two
# of them that would be an address and a name of git's.
GITHUB_TOOL = Path("tools") / "github.py"
STEP_ARGUMENTS = "arguments"
PLACES_READER = "of_github_place"
PLACES_OF_A_STEP = "Agreed"
WHERE_THE_PLACES_GO = PLACES_OF_A_STEP  # in the tool, the one thing they are handed to
PLACE_FIELDS = frozenset({"repository", "branch"})
NAME_OF_THE_PLACES = "yes"
# Rule 83 (M14.1d, ADR 0091): the most a call can cost is worked out in one module of the adapter;
# the function of the price list it asks, and the class of the answer, which nobody else there
# builds.
WEIGHING_CALL = "worst_cost"
WEIGHED = "WorstCase"
WEIGHING_MODULE = Path(PROVIDERS_DIR) / ANTHROPIC_LIBRARY / "counting.py"
# Rule 84 (M14.1d, ADR 0091): the error of a tool that refuses its decision, and the one function
# that raises it.
REFUSAL_OF_A_DECISION = "NotAllowedError"
REFUSING_FUNCTION = "check_decision"
REFUSING_MODULE = Path(TOOLS_DIR) / "base.py"
# Rule 18 (ADR 0014 §10): the module of the verifiers, and the shared path classification the
# tool and the verifier both use, have no path that writes — and, from M13.2, the identity of the
# terminal's programs, which the tool and its verifier share the same way.
VERIFIERS_MODULE = Path("tools") / "verifiers.py"
PATHS_MODULE = Path("tools") / "paths.py"
PROGRAMS_MODULE = Path("tools") / "programs.py"
READ_ONLY_MODULES = (VERIFIERS_MODULE, PATHS_MODULE, PROGRAMS_MODULE)
OPENERS = frozenset({"open", "fdopen"})
WRITING_OPEN_MODES = frozenset("wax+")
WRITING_OPEN_FLAGS = frozenset({"O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND", "O_EXCL"})
WRITING_CALLS = frozenset(
    {
        "write",
        "writelines",
        "unlink",
        "remove",
        "removedirs",
        "rename",
        "replace",
        "rmdir",
        "mkdir",
        "makedirs",
        "write_text",
        "write_bytes",
        "touch",
        "chmod",
        "chown",
        "symlink",
        "link",
        "truncate",
        "ftruncate",
        "utime",
        "rmtree",
        "copy",
        "copyfile",
        "copytree",
        "move",
    }
)
SHUTIL = "shutil"

# Rules 85, 86, 87 and 88 (M15.4, ADR 0087): what ELA remembers of the person who uses it. Who may
# ask for it, by path; how the composed ELA calls it; the package, and the one module of it that
# writes the files; the ports it is given; who makes the one room and its one adapter; and what
# would keep a word of it somewhere else.
MEMORY_PACKAGE = f"{ROOT_PACKAGE}.memory"
MEMORY_DIR = "memory"
MEMORY_OF_ELA = "memory"
MEMORY_READERS = frozenset(
    {
        Path("composition") / "root.py",
        Path("api") / "app.py",
        Path("api") / "schemas.py",
        Path("api") / "memory.py",
        Path("api") / "memory_words.py",
        Path("api") / "console_memory.py",
        # Who learns (ADR 0088 §6): handed what is behind the yes, and what says no word.
        Path("tools") / "memory.py",
    }
)
MEMORY_PORTS = frozenset(
    f"{ROOT_PACKAGE}.ports.{name}"
    for name in (
        "Clock",
        "FileStamp",
        "IdGenerator",
        "KnownMemory",
        "MOST_READ",
        "MemoryFiles",
        "MemoryIdentity",
        "MemoryYes",
        "MemoryYesStore",
    )
)
MEMORY_WRITER = Path(MEMORY_DIR) / "book.py"
MEMORY_WRITES = frozenset({"make", "put", "exchange", "swap", "rename", "remove"})
MEMORY_MADE_ONCE = frozenset({"DiskMemoryFiles", "MemoryRoom"})
MEMORY_MAKERS = frozenset(
    {
        Path("composition") / "root.py",
        Path("infrastructure") / "machine" / "__init__.py",
        Path(MEMORY_DIR) / "__init__.py",
        Path(MEMORY_DIR) / "room.py",  # where it is, with what it gives to who learns (ADR 0088 §7)
    }
)
#: Rule 90 (ADR 0088 §4, §7): how ELA is given something to learn from, and how a person says yes
#: to it. **Nobody does either of the two**: the room of block 2B will, and will be written here.
GIVES_A_SOURCE = "hears"
TAKES_A_YES = "say_yes"
#: Rule 91 (ADR 0088 §6): all the tools of the memory reach.
MEMORY_TOOLS = Path("tools") / "memory.py"
REACHED_BY_THE_MEMORY_TOOLS = frozenset(
    {
        "abc.abstractmethod",
        "collections.abc.Mapping",
        "datetime.date",
        "typing.Any",
        "typing.ClassVar",
        "typing.Final",
        f"{ROOT_PACKAGE}.domain",
        f"{ROOT_PACKAGE}.memory",
        f"{ROOT_PACKAGE}.ports",
        f"{ROOT_PACKAGE}.tools.base",
        f"{ROOT_PACKAGE}.tools.model",
        f"{ROOT_PACKAGE}.tools.verify",
    }
)
KEEPERS_OF_WORDS = frozenset(
    {
        "AuditEvent",
        "AuditLog",
        "audit",
        "engine",
        "getLogger",
        "logger",
        "logging",
        "print",
        "repository",
        "warnings",
    }
)


@dataclass(frozen=True)
class Violation:
    rule: str
    module: str
    imported: str
    line: int

    def __str__(self) -> str:
        return f"[{self.rule}] {self.module}:{self.line} imports {self.imported}"


def top_level_modules(pkg_root: Path) -> set[str]:
    """Dotted names of the packages and modules directly under ``pkg_root``."""
    names: set[str] = set()
    for path in pkg_root.iterdir():
        if path.is_dir() and (path / "__init__.py").is_file():
            names.add(f"{ROOT_PACKAGE}.{path.name}")
        elif path.suffix == ".py" and path.name != "__init__.py":
            names.add(f"{ROOT_PACKAGE}.{path.stem}")
    return names


def provider_modules_outside_the_adapter(pkg_root: Path) -> set[str]:
    """The modules under ``ela.providers`` that are not the Anthropic adapter (rule 24).

    Import-linter needs them listed one by one: naming ``ela.providers`` as a source would name
    the adapter too. What this cannot cover — ``ela/providers/__init__.py`` itself — is covered by
    the closed-world rule, which is why every contract has one (``test_import_linter.py``).
    """
    names: set[str] = set()
    for path in (pkg_root / PROVIDERS_DIR).iterdir():
        if path.name == ANTHROPIC_LIBRARY:
            continue
        if path.is_dir() and (path / "__init__.py").is_file():
            names.add(f"{PROVIDERS_PACKAGE}.{path.name}")
        elif path.suffix == ".py" and path.name != "__init__.py":
            names.add(f"{PROVIDERS_PACKAGE}.{path.stem}")
    return names


def module_name(path: Path, pkg_root: Path) -> str:
    parts = list(path.relative_to(pkg_root).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join([ROOT_PACKAGE, *parts])


def _source_files(directory: Path) -> Iterator[Path]:
    yield from sorted(p for p in directory.rglob("*.py") if "__pycache__" not in p.parts)


def imported_modules(path: Path, pkg_root: Path) -> list[tuple[str, int]]:
    """Absolute dotted names imported by ``path`` (relative imports resolved), with lines.

    ``from pkg import name`` yields ``pkg.name``: whether ``name`` is a submodule or an
    attribute, the dependency on ``pkg`` is captured by prefix matching in the rules.
    """
    current = module_name(path, pkg_root)
    package = current if path.name == "__init__.py" else current.rpartition(".")[0]
    tree = parsed(path)
    found: list[tuple[str, int]] = []
    for node in walked(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_base(node, package)
            if any(alias.name == "*" for alias in node.names):
                found.append((base, node.lineno))
            else:
                found.extend((f"{base}.{alias.name}", node.lineno) for alias in node.names)
    return found


def _resolve_base(node: ast.ImportFrom, package: str) -> str:
    if node.level == 0:
        assert node.module is not None
        return node.module
    parts = package.split(".")
    ancestor = ".".join(parts[: len(parts) - (node.level - 1)])
    return f"{ancestor}.{node.module}" if node.module else ancestor


def _is_within(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def _top_level(module: str) -> str:
    return module.partition(".")[0]


def _violations(
    rule: str,
    files: Iterator[Path],
    pkg_root: Path,
    is_forbidden: Callable[[str], bool],
) -> list[Violation]:
    found: list[Violation] = []
    for path in files:
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, imported, line)
            for imported, line in imported_modules(path, pkg_root)
            if is_forbidden(imported)
        )
    return found


def check_domain(pkg_root: Path) -> list[Violation]:
    """Rule 1: ``ela.domain`` imports only the standard library and pydantic."""
    allowed = STDLIB | DOMAIN_ALLOWED_EXTERNAL
    return _violations(
        "domain-imports-only-stdlib-and-pydantic",
        iter([pkg_root / "domain.py"]),
        pkg_root,
        lambda imported: _top_level(imported) not in allowed,
    )


def check_ports(pkg_root: Path) -> list[Violation]:
    """Rule 2: ``ela.ports`` imports only the standard library and ``ela.domain``."""
    return _violations(
        "ports-import-only-stdlib-and-domain",
        iter([pkg_root / "ports.py"]),
        pkg_root,
        lambda imported: (
            _top_level(imported) not in STDLIB and not _is_within(imported, PORTS_ALLOWED_INTERNAL)
        ),
    )


def check_infra_libraries(pkg_root: Path) -> list[Violation]:
    """Rule 3: only providers/, infrastructure/ and api/ import infrastructure libraries."""
    files = (
        path
        for path in _source_files(pkg_root)
        if path.relative_to(pkg_root).parts[0] not in INFRA_PACKAGES
    )
    return _violations(
        "core-does-not-import-infra-libraries",
        files,
        pkg_root,
        lambda imported: _top_level(imported) in INFRA_LIBRARIES,
    )


def check_core_isolation(pkg_root: Path) -> list[Violation]:
    """Rule 4: executive/, tasks/, permissions/, audit/ import neither providers nor infra."""
    files = (path for name in CORE_PACKAGES for path in _source_files(pkg_root / name))
    return _violations(
        "core-packages-do-not-import-providers-or-infrastructure",
        files,
        pkg_root,
        lambda imported: any(_is_within(imported, prefix) for prefix in CORE_FORBIDDEN),
    )


def check_tools_routing_isolation(pkg_root: Path) -> list[Violation]:
    """Rule 26: ``ela.tools`` does not import ``ela.routing`` (ADR 0022 §2).

    The tool of ``model.complete`` and its verifier are given a :class:`~ela.ports.ModelRouterPort`
    and know nothing else about routing: which table is in force, and how a route is chosen, is a
    policy of the Core that the composition root assembles. A tool that imported the policy could
    build one of its own — a second table, deciding where the user's content goes, next to the
    one an operator configured (§25, §33).
    """
    return _violations(
        "tools-do-not-import-the-router",
        _source_files(pkg_root / TOOLS_DIR),
        pkg_root,
        lambda imported: _is_within(imported, ROUTING_PACKAGE),
    )


def check_state_changes(pkg_root: Path) -> list[Violation]:
    """Rule 5: outside ``ela.tasks.state_machine`` nobody changes the state of a Task (ADR 0004).

    Reported: ``x.model_copy(update={... "state": ...})`` with a literal dict, and
    ``Task(..., state=<anything but TaskState.CREATED>)``. A heuristic on names, not on types:
    it catches the obvious bypass, the review catches the rest.

    Since M17.2b (ADR 0049) the hour of an outcome is part of the state it belongs to, and the rule
    watches it the same way: ``model_copy(update={... "finished_at": ...})`` and
    ``Task(..., finished_at=<anything but None>)`` are a finish nobody reached.
    """
    rule = "task-state-changes-only-in-the-state-machine"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in STATE_EXEMPT:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.Call):
                continue
            if _copies_state(node):
                found.append(
                    Violation(rule, name, 'model_copy(update={"state": ...})', node.lineno)
                )
            elif _copies_field(node, "finished_at"):
                found.append(
                    Violation(rule, name, 'model_copy(update={"finished_at": ...})', node.lineno)
                )
            elif _builds_task_in_a_state(node):
                found.append(Violation(rule, name, "Task(state=...)", node.lineno))
            elif _builds_task_finished(node):
                found.append(Violation(rule, name, "Task(finished_at=...)", node.lineno))
    return found


def _copies_state(call: ast.Call) -> bool:
    return _copies_field(call, "state")


def _copies_field(call: ast.Call, field: str) -> bool:
    """``x.model_copy(update={... field: ...})`` with a literal dict."""
    if not (isinstance(call.func, ast.Attribute) and call.func.attr == "model_copy"):
        return False
    for keyword in call.keywords:
        if keyword.arg == "update" and isinstance(keyword.value, ast.Dict):
            return any(
                isinstance(key, ast.Constant) and key.value == field for key in keyword.value.keys
            )
    return False


def _builds_task_finished(call: ast.Call) -> bool:
    """``Task(..., finished_at=<anything but None>)``: a task born with an outcome's hour."""
    return _builds_task_with(call, "finished_at")


def _builds_task_with(call: ast.Call, field: str) -> bool:
    """``Task(..., field=<anything but None>)``."""
    callee = call.func
    callee_name = callee.id if isinstance(callee, ast.Name) else getattr(callee, "attr", None)
    if callee_name != "Task":
        return False
    return any(
        keyword.arg == field
        and not (isinstance(keyword.value, ast.Constant) and keyword.value.value is None)
        for keyword in call.keywords
    )


def _builds_task_in_a_state(call: ast.Call) -> bool:
    callee = call.func
    callee_name = callee.id if isinstance(callee, ast.Name) else getattr(callee, "attr", None)
    if callee_name != "Task":
        return False
    for keyword in call.keywords:
        if keyword.arg == "state":
            return not _is_initial_state(keyword.value)
    return False


def _is_initial_state(value: ast.expr) -> bool:
    enum_name, member = INITIAL_STATE
    return (
        isinstance(value, ast.Attribute)
        and value.attr == member
        and isinstance(value.value, ast.Name)
        and value.value.id == enum_name
    )


def _is_testing(path: Path, pkg_root: Path) -> bool:
    return path.relative_to(pkg_root).parts[0] == TESTING_DIR


def check_testing_isolation(pkg_root: Path) -> list[Violation]:
    """Rule 6: no production module imports ``ela.testing`` (ADR 0005).

    A fake that reaches production code is a security bug, not a style issue: a ``FakeGuardian``
    that allows everything must never be one import away from the real pipeline.
    """
    files = (path for path in _source_files(pkg_root) if not _is_testing(path, pkg_root))
    return _violations(
        "production-does-not-import-testing",
        files,
        pkg_root,
        lambda imported: _is_within(imported, TESTING_PACKAGE),
    )


def check_testing_imports(pkg_root: Path) -> list[Violation]:
    """Rule 7: ``ela.testing`` imports only the standard library, the domain and the ports."""
    files = (path for path in _source_files(pkg_root) if _is_testing(path, pkg_root))
    return _violations(
        "testing-imports-only-stdlib-domain-and-ports",
        files,
        pkg_root,
        lambda imported: (
            _top_level(imported) not in STDLIB
            and not any(_is_within(imported, prefix) for prefix in TESTING_ALLOWED_INTERNAL)
        ),
    )


def check_orm_separation(pkg_root: Path) -> list[Violation]:
    """Rule 8: no module imports both ``sqlalchemy.orm`` and ``ela.domain`` (ADR 0006).

    An ORM row that could see the domain could subclass it, or a domain model could be mapped
    imperatively; keeping the two imports in different modules makes the explicit mapper the only
    bridge. Reported: the domain import, in a module that also imports ``sqlalchemy.orm``.
    """
    rule = "orm-and-domain-never-meet"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        imports = imported_modules(path, pkg_root)
        if not any(_is_within(name, ORM_PACKAGE) for name, _ in imports):
            continue
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, imported, line)
            for imported, line in imports
            if _is_within(imported, DOMAIN_MODULE)
        )
    return found


Rule = Callable[[Path], list[Violation]]


def check_audit_adapter_append_only(pkg_root: Path) -> list[Violation]:
    """Rule 9: ``audit_log.py`` never names ``update``, ``delete`` or ``merge`` (ADR 0007).

    Neither as an import, a name, an attribute (``session.delete``), nor as a word of a raw SQL
    string passed to ``text(...)``. The other adapters may update; the audit adapter has no such
    path at all, and the database and the ORM refuse one anyway.
    """
    rule = "audit-adapter-is-append-only"
    path = pkg_root / AUDIT_ADAPTER
    if not path.is_file():
        return []
    name = module_name(path, pkg_root)
    found: list[Violation] = []
    tree = parsed(path)
    for node in walked(tree):
        if isinstance(node, ast.ImportFrom):
            found.extend(
                Violation(rule, name, alias.name, node.lineno)
                for alias in node.names
                if alias.name in MUTATING_NAMES
            )
        elif isinstance(node, ast.Name) and node.id in MUTATING_NAMES:
            found.append(Violation(rule, name, node.id, node.lineno))
        elif isinstance(node, ast.Attribute) and node.attr in MUTATING_NAMES:
            found.append(Violation(rule, name, node.attr, node.lineno))
        elif isinstance(node, ast.Call) and _is_named(node.func, "text"):
            found.extend(
                Violation(rule, name, f"text: {match.group(1).upper()}", node.lineno)
                for argument in node.args
                if isinstance(argument, ast.Constant) and isinstance(argument.value, str)
                for match in [MUTATING_SQL.search(argument.value)]
                if match is not None
            )
    return found


def _is_named(callee: ast.expr, function: str) -> bool:
    return (isinstance(callee, ast.Name) and callee.id == function) or (
        isinstance(callee, ast.Attribute) and callee.attr == function
    )


def check_state_machine_callers(pkg_root: Path) -> list[Violation]:
    """Rule 10: outside ``ela.tasks`` nobody imports ``ela.tasks.state_machine`` (ADR 0008).

    The Task Engine is the only caller of ``transition``: a module that moved a task itself and
    saved it would change state without a trail event and without an audit event. The rest of
    ``ela.tasks`` (errors) stays importable from anywhere.
    """
    files = (
        path for path in _source_files(pkg_root) if path.relative_to(pkg_root).parts[0] != TASKS_DIR
    )
    return _violations(
        "state-machine-called-only-by-the-task-engine",
        files,
        pkg_root,
        lambda imported: _is_within(imported, STATE_MACHINE_MODULE),
    )


def check_step_event_writers(pkg_root: Path) -> list[Violation]:
    """Rule 11: outside ``ela.tasks`` nobody builds a ``TaskEvent`` of a ``STEP_*`` type (ADR 0009).

    The state of a step is folded from those events: a module that wrote one itself would move
    a step without the graph's checks and without an audit event. Reported: a ``TaskEvent(...)``
    call whose ``event_type`` is an attribute or a string starting with ``STEP_``. A heuristic on
    names, like rule 5: it catches the obvious bypass, the review catches the rest.
    """
    rule = "step-events-written-only-by-the-task-engine"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root).parts[0] == TASKS_DIR:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.Call) and _is_named(node.func, "TaskEvent"):
                found.extend(
                    Violation(rule, name, "TaskEvent(event_type=STEP_*)", node.lineno)
                    for keyword in node.keywords
                    if keyword.arg == "event_type" and _is_step_event(keyword.value)
                )
    return found


def _is_step_event(value: ast.expr) -> bool:
    if isinstance(value, ast.Attribute):
        return value.attr.startswith(STEP_EVENT_PREFIX)
    return (
        isinstance(value, ast.Constant)
        and isinstance(value.value, str)
        and value.value.startswith(STEP_EVENT_PREFIX)
    )


def check_permissions_imports(pkg_root: Path) -> list[Violation]:
    """Rule 13: ``ela.permissions`` imports stdlib, domain, ports and ``jsonschema`` (ADR 0010).

    The Guardian must be independent enough to block ELA (§47): the package that hosts it and
    its catalogue reaches no tool, provider, engine, audit or infrastructure, and no pydantic
    directly — the domain is its only way to a model. ``jsonschema`` is the one library it needs.
    """
    files = (path for path in _source_files(pkg_root / PERMISSIONS_DIR))
    return _violations(
        "permissions-import-only-stdlib-domain-ports-and-jsonschema",
        files,
        pkg_root,
        lambda imported: (
            _top_level(imported) not in STDLIB | PERMISSIONS_ALLOWED_EXTERNAL
            and not any(_is_within(imported, prefix) for prefix in PERMISSIONS_ALLOWED_INTERNAL)
        ),
    )


def check_decision_builders(pkg_root: Path) -> list[Violation]:
    """Rule 12: outside ``ela.permissions`` nobody builds a ``PermissionDecision`` that could allow.

    Reported: ``PermissionDecision(...)`` whose ``outcome`` is not the literal
    ``PermissionOutcome.DENIED`` / ``"DENIED"`` — a variable, another member, or no ``outcome``
    keyword at all (``**kwargs``) is a doubt — and ``x.model_copy(update={"outcome": ...})``. The
    Guardian is the only producer of ``ALLOWED`` (ADR 0011); ``ela.testing`` is exempt because the
    table-driven fake must answer ``ALLOWED`` in tests and rule 6 keeps it out of production.
    A heuristic on names, like rules 5 and 11.
    """
    rule = "allowing-decisions-built-only-by-the-guardian"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root).parts[0] in DECISION_BUILDERS_EXEMPT:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.Call):
                continue
            if _is_named(node.func, DECISION_MODEL) and not _denies(node):
                found.append(Violation(rule, name, "PermissionDecision(outcome=...)", node.lineno))
            elif _copies_field(node, "outcome"):
                found.append(
                    Violation(rule, name, 'model_copy(update={"outcome": ...})', node.lineno)
                )
    return found


def _denies(call: ast.Call) -> bool:
    """The call names ``outcome`` and it is the literal DENIED; anything else is a doubt."""
    enum_name, member = DENIED_OUTCOME
    for keyword in call.keywords:
        if keyword.arg == "outcome":
            value = keyword.value
            if isinstance(value, ast.Attribute):
                return (
                    value.attr == member
                    and isinstance(value.value, ast.Name)
                    and value.value.id == enum_name
                )
            return isinstance(value, ast.Constant) and value.value == member
    return False


def check_decide_callers(pkg_root: Path) -> list[Violation]:
    """Rule 14: outside ``ela.permissions`` nobody calls ``<something>.decide(...)`` (ADR 0011).

    ``decide`` is the pure port; ``authorize`` decides *and* writes ``PERMISSION_DECIDED``. A
    module that called ``decide`` directly would obtain a decision the audit log never saw.
    Reported: any call whose callee is an attribute named ``decide``. No exemption: the fake
    defines ``decide`` and never calls it; the Guardian's own ``self.decide`` lives inside the
    package.
    """
    rule = "decide-called-only-inside-permissions"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root).parts[0] == PERMISSIONS_DIR:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{DECIDE_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == DECIDE_METHOD
        )
    return found


def check_authorization_builders(pkg_root: Path) -> list[Violation]:
    """Rule 15: outside ``ela.permissions`` nobody builds or widens an ``Authorization`` (ADR 0012).

    Reported: any call ``Authorization(...)`` — by name or as an attribute — and any
    ``x.model_copy(update={...})`` whose literal dict names a field that could widen a grant
    (``max_uses``, ``expires_at``, ``scope``, the bindings). ``model_copy`` does not run the
    validators, so a copy is the one way to hold a grant the type would refuse. ``ela.testing``
    is exempt (rule 6 keeps it out of production); ``persistence/mappers.py`` reads rows back
    and is exempt by exact path. A heuristic on names, like rules 5, 11 and 12.
    """
    rule = "authorizations-built-only-by-permissions"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative.parts[0] in AUTHORIZATION_BUILDERS_EXEMPT or relative == AUTHORIZATION_READER:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.Call):
                continue
            if _is_named(node.func, AUTHORIZATION_MODEL):
                found.append(Violation(rule, name, f"{AUTHORIZATION_MODEL}(...)", node.lineno))
            else:
                widened = [
                    f for f in sorted(AUTHORIZATION_WIDENING_FIELDS) if _copies_field(node, f)
                ]
                if widened:
                    found.append(
                        Violation(
                            rule, name, f"model_copy(update={{{widened[0]!r}: ...}})", node.lineno
                        )
                    )
    return found


def check_tool_execute_callers(pkg_root: Path) -> list[Violation]:
    """Rule 16: outside ``executive/executor.py`` nobody calls ``<x>.execute(...)`` (ADR 0013).

    The executor is the only place where a tool runs, and it runs it only with an ``ALLOWED``
    decision in hand; a second caller would be a second place to get that wrong. Reported: any
    call whose callee is an attribute named ``execute``, unless the receiver is a bare name in
    :data:`SQL_EXECUTORS` (``session.execute(...)`` of SQLAlchemy in the persistence adapters) or
    an attribute in :data:`EXECUTOR_RECEIVERS` **inside** :data:`RUNNER_MODULE`
    (``self._executor.execute(...)``: the runner driving the executor, ADR 0019 §3 — one step
    still runs in one place, and this is that place being *called*, not a second tool call). The
    second exemption is bound to the module and not to the name: a field called ``_executor`` in
    any other module is reported like everything else (review of M6.3).
    A heuristic on names, like rules 5, 11, 12 and 15.
    """
    rule = "tool-execute-called-only-by-the-executor"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative == EXECUTOR_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{EXECUTE_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == EXECUTE_METHOD
            and not _is_sql_executor(node.func.value)
            and not (relative == RUNNER_MODULE and _is_the_executor(node.func.value))
            and not (relative == NODE_RUNNER_MODULE and _is_the_nodes_tool(node.func.value))
        )
    return found


def _is_sql_executor(receiver: ast.expr) -> bool:
    return isinstance(receiver, ast.Name) and receiver.id in SQL_EXECUTORS


def _is_the_executor(receiver: ast.expr) -> bool:
    return isinstance(receiver, ast.Attribute) and receiver.attr in EXECUTOR_RECEIVERS


def _is_the_nodes_tool(receiver: ast.expr) -> bool:
    return isinstance(receiver, ast.Name) and receiver.id in NODE_TOOL_RECEIVERS


def check_step_completers(pkg_root: Path) -> list[Violation]:
    """Rule 17: outside ``executive/executor.py`` nobody calls ``<x>.complete_step(...)`` (ADR
    0014 §9) — nor, since M6.3c, ``<x>.stop_step(...)`` (ADR 0054 §4).

    A step is COMPLETED only after its result was verified (§63), and the verification happens
    in one place, the executor; a second caller of ``complete_step`` would be a second place to
    complete a step on the tool's word alone. A step is stopped only where it is known whether its
    tool passed its point of no return — the executor again —; a second caller of ``stop_step``
    would say «it did not act» about a tool it never watched. The definitions in
    ``tasks/engine.py`` are not calls and are not reported. A heuristic on names, like rule 16.
    """
    rule = "step-completed-only-by-the-executor"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == EXECUTOR_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{node.func.attr}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {COMPLETE_STEP_METHOD, STOP_STEP_METHOD}
        )
    return found


def check_only_the_engine_raises_a_stop(pkg_root: Path) -> list[Violation]:
    """Rule 58: the stop of a task is raised by the engine alone (M6.3c, ADR 0054 §2).

    The engine raises it after the row, the trail and the audit of the transition that ended the
    task: the stop is a fact before it is a signal. A second place that raised it would stop a tool
    for an end nobody wrote — a stop the audit does not have. So outside :data:`STOP_RAISER`:

    * a call ``<x>.stop_signal(...)`` is reported unless its value is handed straight to the stop
      of one call, ``StopOfTask(<x>.stop_signal(...), ...)`` — which reads it and has no way to
      raise it;
    * in the module of that stop, :data:`STOPS_MODULE`, any ``.set(...)``.

    **Widened by M13.11** (the stop; ADR 0080): on a node the stop is raised by the answer to the
    question, and the end of a task is read for a node in one place:

    * in the module of the node's stop, :data:`NODE_STOP_MODULE`, a ``.set(...)`` outside the method
      of the answer, :data:`THE_ANSWER`;
    * under :data:`READING_FOR_A_NODE`, a call of the reader of the end, :data:`END_READER`, outside
      :data:`STOP_COMPOSER` — the one module that composes ``stopped`` from the audit.

    **Its limit, written**: an event held under another name and raised elsewhere is not seen —
    the event can only be had from ``stop_signal``, and that is what the first half watches.
    """
    rule = "only-the-engine-raises-a-stop"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative == STOP_RAISER:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        handed = {
            id(node.args[0])
            for node in walked(tree)
            if isinstance(node, ast.Call) and _call_name(node.func) == STOP_OF_A_CALL and node.args
        }
        for node in walked(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            if node.func.attr == STOP_SIGNAL_METHOD and id(node) not in handed:
                found.append(Violation(rule, name, f".{STOP_SIGNAL_METHOD}(", node.lineno))
            elif node.func.attr == RAISE_METHOD and relative == STOPS_MODULE:
                found.append(Violation(rule, name, f".{RAISE_METHOD}(", node.lineno))
        if relative == NODE_STOP_MODULE:
            answered = {
                id(inner)
                for function in walked(tree)
                if isinstance(function, ast.AsyncFunctionDef | ast.FunctionDef)
                and function.name == THE_ANSWER
                for inner in ast.walk(function)
            }
            found.extend(
                Violation(rule, name, f".{RAISE_METHOD}(", node.lineno)
                for node in walked(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == RAISE_METHOD
                and id(node) not in answered
            )
        if relative.parts[0] in READING_FOR_A_NODE and relative != STOP_COMPOSER:
            found.extend(
                Violation(rule, name, f"{END_READER}(", node.lineno)
                for node in walked(tree)
                if isinstance(node, ast.Call) and _call_name(node.func) == END_READER
            )
    return found


def check_a_stop_arrives_per_call(pkg_root: Path) -> list[Violation]:
    """Rule 59: the stop of a task arrives per call, never at construction (M6.3c, ADR 0054 §3).

    A tool, an adapter or a launcher built with the stop of one task would stop the next one —
    or never stop at all —, and the composition builds them once, for every task. So the types of
    the stop (:data:`STOP_TYPES`) are reported:

    * as the annotation of a parameter of a constructor (:data:`CONSTRUCTOR`);
    * as the annotation of a field in a class body — a dataclass is built with its fields;
    * anywhere in ``ela.composition``, which builds and does not run.

    As the parameter of any other method they are what the rule asks for.
    """
    rule = "a-stop-arrives-per-call"
    found: list[Violation] = []

    def named(annotation: ast.expr | None) -> list[str]:
        if annotation is None:
            return []
        return sorted(
            {
                node.id
                for node in ast.walk(annotation)
                if isinstance(node, ast.Name) and node.id in STOP_TYPES
            }
        )

    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        if path.relative_to(pkg_root).parts[0] == COMPOSITION_DIR:
            found.extend(
                Violation(rule, name, node.id, node.lineno)
                for node in walked(tree)
                if isinstance(node, ast.Name) and node.id in STOP_TYPES
            )
            found.extend(
                Violation(rule, name, alias.name, node.lineno)
                for node in walked(tree)
                if isinstance(node, ast.ImportFrom)
                for alias in node.names
                if alias.name in STOP_TYPES
            )
            continue
        for node in walked(tree):
            if (
                isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                and node.name == CONSTRUCTOR
            ):
                arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
                found.extend(
                    Violation(rule, name, stop, node.lineno)
                    for argument in arguments
                    for stop in named(argument.annotation)
                )
            elif isinstance(node, ast.ClassDef):
                found.extend(
                    Violation(rule, name, stop, member.lineno)
                    for member in node.body
                    if isinstance(member, ast.AnnAssign)
                    for stop in named(member.annotation)
                )
    return found


def check_a_tool_that_spends_is_neither_repeated_nor_moved(pkg_root: Path) -> list[Violation]:
    """Rule 60: a tool that says what its call can cost is not idempotent and not relocatable
    (M14.1, ADR 0057).

    The reservation of a call that spends *is* its ``STARTED`` record (ADR 0021 §1), and a tool
    has one only if it cannot be run twice — ``idempotent = False`` — and is not moved to another
    node when a claim lapses — ``relocatable = False`` (ADR 0048 §6). Either flag ``True`` and one
    of the two roads, on the Core or at a node's claim, would run the call with no reservation and
    nothing for the month's ledger to count.

    Reported: a class under ``tools/`` that defines :data:`WORST_CASE_METHOD` in its body and does
    not assign both flags ``False`` in the same body — the place a reader looks. The base class is
    the door (:data:`BASE_TOOL_MODULE`): its ``worst_case`` answers ``None``, a tool that spends
    nothing, and its flags are declared without a value.
    """
    rule = "a-tool-that-spends-is-neither-repeated-nor-moved"
    found: list[Violation] = []
    for path in _source_files(pkg_root / TOOLS_DIR):
        if path.relative_to(pkg_root) == BASE_TOOL_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.ClassDef) or not any(
                isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef)
                and member.name == WORST_CASE_METHOD
                for member in node.body
            ):
                continue
            false = {
                target.id
                for member in node.body
                if isinstance(member, ast.Assign | ast.AnnAssign)
                and isinstance(member.value, ast.Constant)
                and member.value.value is False
                for target in (
                    member.targets if isinstance(member, ast.Assign) else [member.target]
                )
                if isinstance(target, ast.Name)
            }
            found.extend(
                Violation(rule, name, f"{node.name}.{flag}", node.lineno)
                for flag in ("idempotent", "relocatable")
                if flag not in false
            )
    return found


def check_plans_enter_by_two_doors(pkg_root: Path) -> list[Violation]:
    """Rule 62: outside :data:`PLAN_DOORS` nobody calls ``<engine>.plan(...)`` (M14.2, ADR 0058).

    A plan enters a task by the Task Engine's ``plan`` — the graph checked, the trail and the audit
    written — and since M14.2 two modules open that door: ``api/tasks.py``, for a plan written by
    hand, which passes the executor's preconditions first; and the Planner, for the plan the model
    wrote, which passes the same and the Guardian's arguments. **Since M14.3 a third** (ADR 0060):
    the room of the guided sessions, for the one step of a gesture, written by ELA from the
    catalogue and narrowed to the session's sites. **Since M14.7 a fourth** (ADR 0084 §6): the room
    of the projects, for the one step of a leg, which names the project and nothing else. **Since
    M15.4 a fifth** (ADR 0088 §1): the tasks ELA gives itself, for the one step that learns, which
    names an id and nothing else. A sixth caller would be a sixth way in.
    Reported: a call to ``.plan(`` whose receiver is named in :data:`PLAN_RECEIVERS` —
    ``ela.engine``, ``self._engine``, ``engine``. A heuristic on names, like rules 16 and 17:
    ``repository.plan(…)``, the read, has another receiver.
    """
    rule = "plans-enter-by-two-doors"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in PLAN_DOORS:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{PLAN_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == PLAN_METHOD
            and _names_a_plan_receiver(node.func.value)
        )
    return found


def _names_a_plan_receiver(receiver: ast.expr) -> bool:
    if isinstance(receiver, ast.Name):
        return receiver.id in PLAN_RECEIVERS
    return isinstance(receiver, ast.Attribute) and receiver.attr in PLAN_RECEIVERS


def check_a_policy_is_born_at_its_route(pkg_root: Path) -> list[Violation]:
    """Rule 66: a policy of §59 is born only at the route of its creation (M13.12, ADR 0062).

    Three parts, each with its negative cases in ``violations.py``:

    1. outside :data:`POLICY_ROUTE` nobody calls :data:`POLICY_FACTORY`, by name or as an
       attribute — a standing yes is Tommaso's, and it is born where he creates it;
    2. nobody saves a grant — ``.grant(`` on **any** receiver (M13.14, ADR 0068: only
       ``AuthorizationStore`` has the member, so ``self._grants.grant(…)`` is the store under
       another name) — but the route and :data:`EXECUTOR_MODULE`, and the executor only a grant
       bound, in the same function, from :data:`APPROVAL_FACTORY`: **the executor never saves a
       grant without** ``approval_id``;
    3. nobody revokes one but the route, and no module of ``ela.tools`` names :data:`STORE_PORT`:
       **no capability creates or revokes a policy**.

    A heuristic on names, like rules 16 and 62. For the revocation the receiver decides, so
    ``ela.devices.revoke(…)`` — a node — is not a policy's revocation; a revocation on a store held
    under another name is not reported, and ADR 0068 declares it: it takes away, never widens.
    """
    rule = "a-policy-is-born-at-its-route"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative == POLICY_ROUTE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if relative.parts[0] == TOOLS_DIR and _names_the_store_port(node):
                found.append(Violation(rule, name, STORE_PORT, getattr(node, "lineno", 0)))
            if not isinstance(node, ast.Call):
                continue
            if _is_named(node.func, POLICY_FACTORY):
                found.append(Violation(rule, name, f"{POLICY_FACTORY}(", node.lineno))
            elif _on_the_store(node, REVOKE_METHOD):
                found.append(Violation(rule, name, f".{REVOKE_METHOD}(", node.lineno))
            elif _calls_the_method(node, GRANT_METHOD) and not (
                relative == EXECUTOR_MODULE and _saves_a_yes(node, tree)
            ):
                found.append(Violation(rule, name, f".{GRANT_METHOD}(", node.lineno))
    return found


def check_the_room_s_word_is_the_room_s(pkg_root: Path) -> list[Violation]:
    """Rule 67: the word about an open guided session is built by the room (M13.9, ADR 0063).

    Reported: any call :data:`SESSION_COVER_MODEL` ``(...)`` — by name or as an attribute —
    outside :data:`SESSION_ROOM`. The executor asks the room and hands the answer to the Guardian;
    a tool, a route or the executor itself building one would be a session covering its own reads
    on its own say-so. A heuristic on names, like rules 12 and 15.
    """
    rule = "the-room-s-word-is-the-room-s"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == SESSION_ROOM:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f"{SESSION_COVER_MODEL}(...)", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call) and _is_named(node.func, SESSION_COVER_MODEL)
        )
    return found


def check_a_secret_is_opened_only_by_an_adapter(pkg_root: Path) -> list[Violation]:
    """Rule 68: only an adapter of the machine, or a fake, opens a ``Secret`` (M13.9, ADR 0063).

    Reported: any call whose callee is an attribute named :data:`OPENING_METHOD`, outside
    :data:`MACHINE_ADAPTER_DIR` and :data:`TESTING_DIR`. The type itself — in ``ela.ports`` —
    defines the method and never calls it. A heuristic on a name, like rule 14: no other method
    of ELA is called that.
    """
    rule = "a-secret-is-opened-only-by-an-adapter"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative.parts[0] == TESTING_DIR or relative.parts[:2] == MACHINE_ADAPTER_DIR.parts:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{OPENING_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == OPENING_METHOD
        )
    return found


def check_the_profile_s_folder_is_its_adapter_s(pkg_root: Path) -> list[Violation]:
    """Rule 69: outside the settings and the composition root, nobody names the folder of the
    browser's profile (M13.9, ADR 0063).

    Reported: :data:`PROFILE_FIELD` as an attribute, a name, a parameter, a keyword or a string —
    ``getattr`` reads by a string —, outside :data:`PROFILE_READERS`. The adapter receives the
    folder under another name and never asks the settings; that only the composition builds the
    adapter is rule 27's. A heuristic on a name: no other thing in ELA is called that.
    """
    rule = "the-profile-s-folder-is-its-adapter-s"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in PROFILE_READERS:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, PROFILE_FIELD, getattr(node, "lineno", 0))
            for node in walked(tree)
            if _names_the_profile(node)
        )
    return found


def _names_the_profile(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == PROFILE_FIELD
    if isinstance(node, ast.Name):
        return node.id == PROFILE_FIELD
    if isinstance(node, (ast.arg, ast.keyword)):
        return node.arg == PROFILE_FIELD
    return isinstance(node, ast.Constant) and node.value == PROFILE_FIELD


def check_the_vault_s_program_is_its_adapter_s(pkg_root: Path) -> list[Violation]:
    """Rule 72: the vault's program reaches its adapter, and its door, and nothing else (M13.9c).

    Reported: :data:`VAULT_FIELD` as an attribute, a name, a parameter, a keyword or a string,
    outside :data:`VAULT_READERS`; and in :data:`VAULT_ROOT`, a call that is handed the field — or a
    name the root bound to it — and whose callee is not one of :data:`VAULT_RECEIVERS`. A heuristic
    on a name, like rule 69: no other thing in ELA is called that.
    """
    rule = "the-vault-s-program-is-its-adapter-s"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        name = module_name(path, pkg_root)
        tree = parsed(path)
        if where not in VAULT_READERS:
            found.extend(
                Violation(rule, name, VAULT_FIELD, getattr(node, "lineno", 0))
                for node in walked(tree)
                if _names_the_vault_program(node)
            )
        elif where == VAULT_ROOT:
            found.extend(_handed_elsewhere(rule, name, tree))
    return found


def _names_the_vault_program(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == VAULT_FIELD
    if isinstance(node, ast.Name):
        return node.id == VAULT_FIELD
    if isinstance(node, (ast.arg, ast.keyword)):
        return node.arg == VAULT_FIELD
    return isinstance(node, ast.Constant) and node.value == VAULT_FIELD


def _handed_elsewhere(rule: str, module: str, tree: ast.AST) -> list[Violation]:
    """The calls of the composition root that are handed the vault's program and are not one of
    :data:`VAULT_RECEIVERS`.

    «Handed» is an argument that names the field, or a name the root bound to it — however many
    names it went through —, anywhere inside the argument **but not inside a call or a lambda in
    it**: those are calls of their own, judged by their own callee. So ``to_thread(lambda:
    Programs.fixed(entries, never=program))`` hands it to ``Programs.fixed``, and ``Other(str(
    program))`` hands it to ``str`` — which is not a receiver."""
    holders: set[str] = set()

    def carries(value: ast.AST) -> bool:
        todo = [value]
        while todo:
            node = todo.pop()
            if isinstance(node, (ast.Call, ast.Lambda)):
                continue
            if _names_the_vault_program(node) or (
                isinstance(node, ast.Name) and node.id in holders
            ):
                return True
            todo.extend(ast.iter_child_nodes(node))
        return False

    assignments = [node for node in walked(tree) if isinstance(node, ast.Assign)]
    grew = True
    while grew:
        grew = False
        for node in assignments:
            if not carries(node.value):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id not in holders:
                    holders.add(target.id)
                    grew = True

    found: list[Violation] = []
    for node in walked(tree):
        if not isinstance(node, ast.Call):
            continue
        handed = [*node.args, *(keyword.value for keyword in node.keywords)]
        if not any(carries(value) for value in handed):
            continue
        called = _called(node.func)
        if called not in VAULT_RECEIVERS:
            found.append(Violation(rule, module, called or VAULT_FIELD, node.lineno))
    return found


def _called(callee: ast.AST) -> str:
    """How a call names what it calls: ``Name``, or ``Owner.name`` for a method of a named
    owner — the last two parts of a longer chain."""
    if isinstance(callee, ast.Name):
        return callee.id
    if isinstance(callee, ast.Attribute):
        owner = callee.value
        if isinstance(owner, ast.Name):
            return f"{owner.id}.{callee.attr}"
        if isinstance(owner, ast.Attribute):
            return f"{owner.attr}.{callee.attr}"
        return callee.attr
    return ""


def check_a_program_is_launched_by_the_terminal(pkg_root: Path) -> list[Violation]:
    """Rule 74: in ``ela.tools`` a launcher is held by the terminal alone (M13.14, ADR 0068).

    Reported: :data:`LAUNCHER_PORT` imported, named or read as an attribute in a module of
    :data:`TOOLS_DIR` that is not one of :data:`LAUNCHER_HOLDERS`. A heuristic on a name, like rule
    72: no other thing in ELA is called that, and a docstring that mentions it is not a holder.
    """
    rule = "a-program-is-launched-by-the-terminal"
    found: list[Violation] = []
    for path in _source_files(pkg_root / TOOLS_DIR):
        if path.relative_to(pkg_root) in LAUNCHER_HOLDERS:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, LAUNCHER_PORT, getattr(node, "lineno", 0))
            for node in walked(tree)
            if _names_the_launcher(node)
        )
    return found


def _names_the_launcher(node: ast.AST) -> bool:
    if isinstance(node, ast.alias):
        return node.name == LAUNCHER_PORT or node.name.endswith(f".{LAUNCHER_PORT}")
    if isinstance(node, ast.Name):
        return node.id == LAUNCHER_PORT
    return isinstance(node, ast.Attribute) and node.attr == LAUNCHER_PORT


def check_the_product_calls_itself_ela(pkg_root: Path) -> list[Violation]:
    """Rule 75: no sentence of the product calls ELA's command ``uv run ela`` (M13.14b).

    The command of the product is ``ela``: ``uv run`` is how a repository runs it, and a sentence
    that says it to whoever uses ELA names a command they may not have. Reported: every string of
    the source — a literal, or a piece of an f-string — that contains :data:`UV_RUN_ELA`, **except
    a string that is a statement by itself**: a docstring, or the documentation under an assignment,
    which the program never uses. ``uv run playwright`` and ``uv run alembic`` name other programs,
    and the rule does not see them. No exemption.
    """
    rule = "the-product-calls-itself-ela"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        documentation = {
            id(node.value)
            for node in walked(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        found.extend(
            Violation(rule, name, UV_RUN_ELA, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and UV_RUN_ELA in node.value
            and id(node) not in documentation
        )
    return found


def check_a_model_is_born_in_models(pkg_root: Path) -> list[Violation]:
    """Rule 76: a ``Model`` of the adapter is born in ``models.py`` alone (M14.1c, ADR 0077).

    The worst case of a call has no branch for a model without a price: the fail-safe stands on the
    closed world of the price list and on this. Reported, in every module but
    :data:`MODELS_MODULE`: a call of :data:`MODEL_CLASS` — by its name, under any alias it was
    imported with, or as an attribute —; and, in a module that imports it, a call of
    :data:`MODEL_COPY` of :data:`DATACLASSES`, which makes a ``Model`` from another. A heuristic on
    a name, like rule 74: nothing else in ELA is called that. A copy made another way is not seen.
    """
    rule = "a-model-is-born-in-models"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == MODELS_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        nodes = walked(tree)
        named = _aliases_of(nodes, MODEL_CLASS)
        imports_a_model = bool(named)
        models = {MODEL_CLASS} | {local for local, _ in named}
        copies = {
            local
            for local, module in _aliases_of(nodes, MODEL_COPY)
            if module == DATACLASSES and imports_a_model
        }
        for node in nodes:
            if not isinstance(node, ast.Call):
                continue
            callee = node.func
            if (isinstance(callee, ast.Name) and callee.id in models) or (
                isinstance(callee, ast.Attribute) and callee.attr == MODEL_CLASS
            ):
                found.append(Violation(rule, name, MODEL_CLASS, node.lineno))
            elif (isinstance(callee, ast.Name) and callee.id in copies) or (
                imports_a_model
                and isinstance(callee, ast.Attribute)
                and callee.attr == MODEL_COPY
                and isinstance(callee.value, ast.Name)
                and callee.value.id == DATACLASSES
            ):
                found.append(Violation(rule, name, f"{DATACLASSES}.{MODEL_COPY}", node.lineno))
    return found


LAUNCHING_NAMES = frozenset(
    {
        "launch_persistent_context",
        "create_subprocess_exec",
        "create_subprocess_shell",
        "subprocess_exec",
        "subprocess_shell",
        "Popen",
        "CreateProcessW",
        "CreateProcessA",
        "CreateProcessAsUserW",
        "CreateProcessWithLogonW",
        "ShellExecuteW",
        "ShellExecuteExW",
        "WinExec",
        "startfile",
        "posix_spawn",
        "posix_spawnp",
        "fork",
        "forkpty",
        "execl",
        "execle",
        "execlp",
        "execlpe",
        "execv",
        "execve",
        "execvp",
        "execvpe",
        "spawnl",
        "spawnle",
        "spawnlp",
        "spawnlpe",
        "spawnv",
        "spawnve",
        "spawnvp",
        "spawnvpe",
        "async_playwright",
        "sync_playwright",
    }
)
"""Rule 77: the names that start a program whatever they are called on — the driver of Playwright
too, which is a program."""
LAUNCHING_MODULES = frozenset({"subprocess"})
"""Rule 77: a module whose every use starts a program: importing it is reported."""
OS_LAUNCHES = frozenset({"system", "popen"})
"""Rule 77: the names of ``os`` that start a program and are the names of other things elsewhere
(``platform.system``): reported on ``os`` and when imported from it."""
ENGINES = frozenset({"chromium", "firefox", "webkit"})
"""Rule 77: ``launch`` starts a browser when it is called on one of Playwright's engines."""
IGNORED_DEFAULTS = "ignore_default_args"
"""Rule 77: the option of Playwright that would take ``--user-data-dir`` away from a launch (267
(b)): never passed, as a keyword or as the key of the options."""
LAUNCHES = frozenset(
    {
        (
            "infrastructure/machine/account.py",
            "command_line",
            "create_subprocess_exec",
            "ps, the system's own program at its absolute path: the arguments of one process; "
            "no browser",
        ),
        (
            "infrastructure/machine/account.py",
            "process_table",
            "create_subprocess_exec",
            "ps, the system's own program at its absolute path: the processes of this user; "
            "no browser",
        ),
        (
            "infrastructure/machine/account.py",
            "AccountChrome._begun",
            "launch_persistent_context",
            "Chrome on the profile folder of ELA, its user_data_dir (ADR 0062); never "
            "ignore_default_args",
        ),
        (
            "infrastructure/machine/account.py",
            "AccountChrome._started_in_a_job",
            "create_subprocess_exec",
            "the window of the login on a Windows node: its first argument after the program is "
            "--user-data-dir=<the profile folder of ELA> (M13.11, S2, 7; ADR 0079 §6)",
        ),
        (
            "infrastructure/machine/account.py",
            "AccountChrome._launched",
            "create_subprocess_exec",
            "the window of the login: its first argument is --user-data-dir=<the profile folder "
            "of ELA>",
        ),
        (
            "infrastructure/machine/agent.py",
            "ClaudeAgentSession._is_the_binary",
            "create_subprocess_exec",
            "the binary of the agent, asked its version; no browser",
        ),
        (
            "infrastructure/machine/agent.py",
            "_started_at",
            "create_subprocess_exec",
            "ps, the system's own program at its absolute path: when one process started (M14.3b); "
            "no browser",
        ),
        (
            "infrastructure/machine/fences/awake.py",
            "awake",
            "create_subprocess_exec",
            "caffeinate, the system's own program at its absolute path, with an empty "
            "environment: the Mac stays awake; no browser",
        ),
        (
            "infrastructure/machine/browser.py",
            "PlaywrightBrowser._begun",
            "launch",
            "Chrome — the shell of the lock, or the installed one on a Windows node — on "
            "Playwright's temporary profile, a folder of its own in TEMP; never "
            "ignore_default_args nor a channel (ADR 0075 §4)",
        ),
        (
            "infrastructure/machine/browser.py",
            "PlaywrightBrowser._driver",
            "async_playwright",
            "the driver of Playwright: launches no browser by itself",
        ),
        (
            "infrastructure/machine/browser.py",
            "_processes",
            "create_subprocess_exec",
            "ps, the system's own program at its absolute path: the process table; no browser",
        ),
        (
            "infrastructure/machine/browser.py",
            "_profiles",
            "create_subprocess_exec",
            "ps, the system's own program at its absolute path: the arguments of the browsers "
            "the adapter started; no browser",
        ),
        (
            "infrastructure/machine/darwin.py",
            "_start",
            "subprocess_exec",
            "the launcher of the machine's own commands — say, afplay, pmset, open on the Finder, "
            "PowerShell —, each "
            "at its absolute path, named by its caller; no browser",
        ),
        (
            "infrastructure/machine/fences/ears.py",
            "listeners",
            "create_subprocess_exec",
            "lsof, the system's own program at its absolute path: who listens, and where; no "
            "browser",
        ),
        (
            "infrastructure/machine/fences/login.py",
            "log_in",
            "create_subprocess_exec",
            "the binary of the agent, for the user's login, in its fence (ADR 0083); the address "
            "it prints is opened by the user, and the fence lets it start no browser",
        ),
        (
            "infrastructure/machine/fences/login.py",
            "log_out",
            "create_subprocess_exec",
            "the binary of the agent, to leave the user's login, in the fence of a session, whose "
            "input is closed (ADR 0083); it opens nothing",
        ),
        (
            "infrastructure/machine/fences/starter.py",
            "FencedLauncher._start",
            "subprocess_exec",
            "a program in a fence of a project, through sandbox-exec (ADR 0083); one of them is "
            "the browser of the pictures, the shell of the lock, on --user-data-dir=<a folder of "
            "ELA's for the pictures of that project, emptied before each>; a fence lets no Chrome "
            "of the user's start",
        ),
        (
            "infrastructure/machine/fences/way_out.py",
            "way_out",
            "create_subprocess_exec",
            "ELA's proxy, a file of the standard library alone run by this Python (ADR 0083); no "
            "browser",
        ),
        (
            "infrastructure/machine/launcher.py",
            "ProcessGroupLauncher.run",
            "subprocess_exec",
            "the commands of the terminal, each decided by the Guardian (ADR 0068); never a "
            "browser of ELA",
        ),
        (
            "infrastructure/machine/vault.py",
            "BitwardenVault._run",
            "create_subprocess_exec",
            "bw, at the path the configuration names (ADR 0063); no browser",
        ),
    }
)
"""Rule 77: **every launch of a program in ``src/``, by its module, its function and the name that
starts it, with the reason why the folder of a Chrome it starts is ELA's or why it starts no
browser** (M13.11, 267 (b); the adversary of S1 of the third part, 4)."""


FENCE_LANGUAGE = frozenset({"(version 1)", "(allow ", "(deny "})
"""What only the text of a fence has in it."""
FENCE_WRITER = Path("infrastructure/machine/fences/profile.py")
FENCE_PROGRAM = "sandbox-exec"
FENCE_STARTER = Path("infrastructure/machine/fences/starter.py")
FENCE_CLASS = "Fence"
FENCE_BUILDER = Path("infrastructure/machine/fences/workshop.py")
A_TEST_S_CERTIFICATES = "certificates"
"""The one thing a test gives a fence that ELA never does: an authority of its own."""


def check_a_fence_is_written_in_one_place(pkg_root: Path) -> list[Violation]:
    """Rule 78: a fence is written by one function, built for a project by one class and put on by
    one launcher (M14.7, ADR 0083 §1).

    What a fence shuts is proved for that text and that launcher: a second profile, written by hand
    somewhere else, would be a fence nobody asked the kernel about. Reported, outside documentation:
    a string with a piece of :data:`FENCE_LANGUAGE` in a module that is not :data:`FENCE_WRITER`;
    one with :data:`FENCE_PROGRAM` outside :data:`FENCE_STARTER`; a call of :data:`FENCE_CLASS`,
    and :data:`A_TEST_S_CERTIFICATES` given as a keyword, outside :data:`FENCE_BUILDER` — whoever
    composes ELA has no authority to add to the ones of the Mac.

    A heuristic on names, like rule 76. A profile put together from pieces that hold none of the
    three words is not seen, and nor is the class under another name.
    """
    rule = "a-fence-is-written-in-one-place"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative, name = path.relative_to(pkg_root), module_name(path, pkg_root)
        nodes = walked(parsed(path))
        documentation = {
            id(node.value)
            for node in nodes
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        for node in nodes:
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if id(node) in documentation:
                    continue
                if relative != FENCE_WRITER:
                    found.extend(
                        Violation(rule, name, word, node.lineno)
                        for word in sorted(FENCE_LANGUAGE)
                        if word in node.value
                    )
                if relative != FENCE_STARTER and FENCE_PROGRAM in node.value:
                    found.append(Violation(rule, name, FENCE_PROGRAM, node.lineno))
            elif isinstance(node, ast.Call) and relative != FENCE_BUILDER:
                callee = node.func
                called = callee.id if isinstance(callee, ast.Name) else ""
                called = callee.attr if isinstance(callee, ast.Attribute) else called
                if called == FENCE_CLASS:
                    found.append(Violation(rule, name, FENCE_CLASS, node.lineno))
                found.extend(
                    Violation(rule, name, A_TEST_S_CERTIFICATES, node.lineno)
                    for keyword in node.keywords
                    if keyword.arg == A_TEST_S_CERTIFICATES
                )
    return found


def check_every_launch_is_named(pkg_root: Path) -> list[Violation]:
    """Rule 77: every launch of a program in the product is one of :data:`LAUNCHES` (M13.11, ADR
    0075 §4; 267 (b)).

    A Chrome launched without ``--user-data-dir`` would open the profile of whoever uses the
    machine. Reported: a call of one of :data:`LAUNCHING_NAMES` — by its name or as an attribute —;
    ``launch`` called on one of :data:`ENGINES`; ``os.system`` and ``os.popen``
    (:data:`OS_LAUNCHES`), and either imported from ``os``; an import of a module of
    :data:`LAUNCHING_MODULES`; **unless** the module, the function it stands in — its classes and
    functions joined by dots — and the name are a row of :data:`LAUNCHES`. And
    :data:`IGNORED_DEFAULTS` as a keyword or a string that is not documentation, everywhere.

    **What it does not see, by name**: a launch through ``getattr`` or a string, ``ctypes`` reaching
    a function under another name, a C extension, and what a library starts by itself beyond the
    driver of Playwright.
    """
    rule = "every-launch-is-named"
    named = {(path, function, primitive) for path, function, primitive, _ in LAUNCHES}
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root).as_posix()
        name = module_name(path, pkg_root)
        tree = parsed(path)
        documentation = {
            id(node.value)
            for node in walked(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        for node in walked(tree):
            if isinstance(node, ast.keyword) and node.arg == IGNORED_DEFAULTS:
                found.append(Violation(rule, name, IGNORED_DEFAULTS, node.value.lineno))
            elif (
                isinstance(node, ast.Constant)
                and node.value == IGNORED_DEFAULTS
                and id(node) not in documentation
            ):
                found.append(Violation(rule, name, IGNORED_DEFAULTS, node.lineno))
            elif isinstance(node, ast.Import):
                found.extend(
                    Violation(rule, name, alias.name, node.lineno)
                    for alias in node.names
                    if alias.name.split(".")[0] in LAUNCHING_MODULES
                )
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module.split(".")[0] in LAUNCHING_MODULES:
                    found.append(Violation(rule, name, module, node.lineno))
                elif module == "os":
                    found.extend(
                        Violation(rule, name, f"os.{alias.name}", node.lineno)
                        for alias in node.names
                        if alias.name in OS_LAUNCHES
                    )
        for function, call, primitive in _launches_in(tree):
            if (relative, function, primitive) not in named:
                found.append(Violation(rule, name, f"{function}:{primitive}", call.lineno))
    return found


def _launches_in(tree: ast.Module) -> list[tuple[str, ast.Call, str]]:
    """``(function, call, name)`` of every call of ``tree`` that starts a program, with the
    classes and functions it stands in joined by dots (empty at the module's top)."""
    found: list[tuple[str, ast.Call, str]] = []

    def visit(node: ast.AST, inside: tuple[str, ...]) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inside = (*inside, node.name)
        if isinstance(node, ast.Call):
            primitive = _launching(node.func)
            if primitive is not None:
                found.append((".".join(inside), node, primitive))
        for child in ast.iter_child_nodes(node):
            visit(child, inside)

    visit(tree, ())
    return found


def _launching(callee: ast.expr) -> str | None:
    """The name that starts a program, when ``callee`` is one."""
    if isinstance(callee, ast.Name):
        return callee.id if callee.id in LAUNCHING_NAMES else None
    if not isinstance(callee, ast.Attribute):
        return None
    if callee.attr in LAUNCHING_NAMES:
        return callee.attr
    receiver = callee.value
    last = (
        receiver.attr
        if isinstance(receiver, ast.Attribute)
        else receiver.id
        if isinstance(receiver, ast.Name)
        else None
    )
    if callee.attr == "launch" and last in ENGINES:
        return "launch"
    if callee.attr in OS_LAUNCHES and isinstance(receiver, ast.Name) and receiver.id == "os":
        return f"os.{callee.attr}"
    return None


def _aliases_of(nodes: list[ast.AST], wanted: str) -> list[tuple[str, str]]:
    """``(local name, module)`` of every ``from module import wanted [as local]``."""
    return [
        (alias.asname or alias.name, node.module or "")
        for node in nodes
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name == wanted
    ]


def check_the_gate_looks_and_does_not_redo(pkg_root: Path) -> list[Violation]:
    """Rule 70: the browser's adapter looks at a request, and never makes one (M13.4f, ADR 0064).

    Reported, under :data:`MACHINE_ADAPTER_DIR`: a call whose callee is an attribute named in
    :data:`REDOING_CALLS`, and a text that names one of :data:`COMMANDS_NEVER_SENT` — a docstring
    too, as for rule 36: what the adapter must never send is not written in it either. Scoped to
    the adapter because that is where Playwright is allowed to be (rule 32): outside it nothing
    can reach a route or a session — and ``route`` is the name of other things there, a model's
    router among them. A heuristic on a name, like rule 68.
    """
    rule = "the-gate-looks-and-does-not-redo"
    found: list[Violation] = []
    for path in _source_files(pkg_root / MACHINE_ADAPTER_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in REDOING_CALLS
            ):
                found.append(Violation(rule, name, f".{node.func.attr}(", node.lineno))
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found.extend(
                    Violation(rule, name, command, node.lineno)
                    for command in sorted(COMMANDS_NEVER_SENT)
                    if command in node.value
                )
    return found


def check_a_file_is_given_as_bytes_and_a_download_is_named(pkg_root: Path) -> list[Violation]:
    """Rule 73: a page is given bytes, and a download a name of the browser's (M13.13, ADR 0066).

    Reported, under :data:`MACHINE_ADAPTER_DIR`: a call of :data:`FILE_GIVING_CALL` whose
    arguments are not exactly one dictionary written there with the key :data:`BYTES_KEY`; and
    every text that names :data:`DOOR_COMMAND` unless it is the first argument of a call whose
    second is a dictionary written there, with :data:`DOOR_BEHAVIOUR_KEY` one of
    :data:`DOOR_BEHAVIOURS` — a docstring too, as for rule 70: the command is named where it is
    sent, with what it is sent with. A heuristic on two names, like rule 70.
    """
    rule = "a-file-is-given-as-bytes-and-a-download-is-named"
    found: list[Violation] = []
    for path in _source_files(pkg_root / MACHINE_ADAPTER_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        sent_well: set[int] = set()
        for node in walked(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Attribute) and node.func.attr == FILE_GIVING_CALL:
                given = [*node.args, *(keyword.value for keyword in node.keywords)]
                if len(given) != 1 or BYTES_KEY not in _written_keys(given[0]):
                    found.append(Violation(rule, name, f".{FILE_GIVING_CALL}(", node.lineno))
            if node.args and _is_the_text(node.args[0], DOOR_COMMAND):
                said = _written_keys(node.args[1]) if len(node.args) == 2 else {}
                behaviour = said.get(DOOR_BEHAVIOUR_KEY)
                if isinstance(behaviour, ast.Constant) and behaviour.value in DOOR_BEHAVIOURS:
                    sent_well.add(id(node.args[0]))
        found.extend(
            Violation(rule, name, DOOR_COMMAND, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and DOOR_COMMAND in node.value
            and id(node) not in sent_well
        )
    return found


def _is_the_text(node: ast.expr, text: str) -> bool:
    return isinstance(node, ast.Constant) and node.value == text


def _written_keys(node: ast.expr) -> dict[str, ast.expr]:
    """The keys of a dictionary written where it is used, with their values; none for anything
    else — a name, a call, a dictionary that unpacks another."""
    if not isinstance(node, ast.Dict):
        return {}
    keys: dict[str, ast.expr] = {}
    for key, value in zip(node.keys, node.values, strict=True):
        if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            return {}
        keys[key.value] = value
    return keys


def check_named_reaches_the_tool_only(pkg_root: Path) -> list[Violation]:
    """Rule 71: what a question named reaches the tool with the yes, and nothing else (M13.10).

    Reported: an ``AuditEvent(...)`` call that names the constant :data:`NAMED_CONSTANT` — as a
    name or an attribute — anywhere inside it, once per call; and the constant anywhere at all in a
    module of :data:`API_DIR`, imported names included. The executor writes it and reads it;
    nobody else names it.
    """
    rule = "named-reaches-the-tool-only"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        served = path.relative_to(pkg_root).parts[0] == API_DIR
        for node in walked(tree):
            if served and _names_the_named_bag(node):
                found.append(Violation(rule, name, NAMED_CONSTANT, getattr(node, "lineno", 0)))
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == AUDIT_EVENT
            ):
                inside = [inner for inner in ast.walk(node) if _names_the_named_bag(inner)]
                if inside:
                    found.append(Violation(rule, name, NAMED_CONSTANT, node.lineno))
    return found


def _names_the_named_bag(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id == NAMED_CONSTANT
    if isinstance(node, ast.Attribute):
        return node.attr == NAMED_CONSTANT
    return isinstance(node, ast.alias) and node.name == NAMED_CONSTANT


def _on_the_store(call: ast.Call, method: str) -> bool:
    callee = call.func
    if not isinstance(callee, ast.Attribute) or callee.attr != method:
        return False
    receiver = callee.value
    if isinstance(receiver, ast.Name):
        return receiver.id in STORE_RECEIVERS
    return isinstance(receiver, ast.Attribute) and receiver.attr in STORE_RECEIVERS


def _calls_the_method(call: ast.Call, method: str) -> bool:
    """Whether ``call`` is ``<anything>.<method>(…)``, whatever the receiver is called."""
    return isinstance(call.func, ast.Attribute) and call.func.attr == method


def _names_the_store_port(node: ast.AST) -> bool:
    if isinstance(node, ast.alias):
        return node.name == STORE_PORT
    if isinstance(node, ast.Name):
        return node.id == STORE_PORT
    return isinstance(node, ast.Attribute) and node.attr == STORE_PORT


def _saves_a_yes(call: ast.Call, tree: ast.Module) -> bool:
    """Whether the grant ``call`` saves is a name bound, in the innermost function around it, from
    a call of :data:`APPROVAL_FACTORY`."""
    around = [
        function
        for function in walked(tree)
        if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef)
        and any(inner is call for inner in ast.walk(function))
    ]
    if not around or len(call.args) != 1 or not isinstance(call.args[0], ast.Name):
        return False
    innermost = min(around, key=lambda function: len(list(ast.walk(function))))
    bound = {
        target.id
        for node in ast.walk(innermost)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and _is_named(node.value.func, APPROVAL_FACTORY)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    return call.args[0].id in bound


def check_the_planner_names_no_device(pkg_root: Path) -> list[Violation]:
    """Rule 63: the Planner's module names no machine (M14.2, ADR 0058; §13).

    The plan is independent of the device: where a step runs is the orchestrator's, at the run.
    The schema of the answer has no key that chooses a machine and the Planner's constructor takes
    no registry of devices — two tests say so —; this rule keeps the module from reaching one by
    another way. Reported: an import, an identifier, an attribute, a parameter or a definition in
    :data:`PLANNER_MODULE` whose name holds one of :data:`DEVICE_WORDS`. **Names, not strings**: the
    instructions may say what the plan must not name, and a docstring may say why.
    """
    rule = "the-planner-names-no-device"
    path = pkg_root / PLANNER_MODULE
    if not path.is_file():
        return []
    name = module_name(path, pkg_root)
    tree = parsed(path)
    found: list[Violation] = []
    for node in walked(tree):
        for named in _names_of(node):
            if any(word in named.lower() for word in DEVICE_WORDS):
                found.append(Violation(rule, name, named, getattr(node, "lineno", 0)))
    return found


def _names_of(node: ast.AST) -> list[str]:
    """The names a node writes in the source: what a reader would call an identifier."""
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Attribute):
        return [node.attr]
    if isinstance(node, ast.arg):
        return [node.arg]
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return [node.name]
    if isinstance(node, ast.alias):
        return [node.name, *([node.asname] if node.asname else [])]
    if isinstance(node, ast.ImportFrom):
        return [node.module or ""]
    return []


def check_the_end_has_one_reader(pkg_root: Path) -> list[Violation]:
    """Rule 64: outside :data:`END_MODULES` nobody names the key ``new_state`` (M13.1e, ADR 0059).

    The reason of an end is the summary of the audit event whose ``payload.new_state`` is the
    task's state (ADR 0055), and since M13.1e every route that carries a task's state carries it:
    **one reading** of it, ``ela.tasks.ending``, which the engine composes and the runner, the
    Planner and the routes call. The engine writes the key; a third module that names it is looking
    for the transition by itself. Reported: a string constant equal to :data:`END_KEY`. A heuristic
    on strings, like rules 16, 17 and 62: ``TaskEvent.new_state``, the attribute of the trail, is
    a name and not a string, and ``ela.tasks.halt`` reads it for another fact.
    """
    rule = "the-end-has-one-reader"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in END_MODULES:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, END_KEY, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Constant) and node.value == END_KEY
        )
    return found


def check_who_calls_the_model_bounds_the_call(pkg_root: Path) -> list[Violation]:
    """Rule 61: a class that calls ``<x>.complete(...)`` says what the call can cost (M14.1,
    ADR 0057).

    The cap holds only for a call whose worst case the gate can read before it leaves, and the gate
    reads it from the tool. Rule 25 already keeps the call to one module; this rule keeps the
    module honest about the money: whoever calls the provider defines ``worst_case`` in the same
    class. The receiver of :data:`ENGINE_RECEIVERS` is the homonym of rule 25 — the Task Engine
    closing a task — and is not a call to a model.

    **It sees only a call to ``.complete(``** (review decision 15): a session of Claude Code,
    which M14.3 brings, spends on the same key without calling it — through ELA's gateway — and
    **the other road is rule 65's** (ADR 0060): this rule is one of the two. Calls at module level
    are rule 25's.
    """
    rule = "who-calls-the-model-bounds-the-call"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            calls = [
                call
                for call in ast.walk(node)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == COMPLETE_METHOD
                and not _is_the_engine(call.func.value)
            ]
            bounded = any(
                isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef)
                and member.name == "worst_case"
                for member in node.body
            )
            if calls and not bounded:
                found.append(
                    Violation(rule, name, f"{node.name}.{COMPLETE_METHOD}(", calls[0].lineno)
                )
    return found


def check_who_spends_passes_the_gate(pkg_root: Path) -> list[Violation]:
    """Rule 65: whoever spends on the model's key passes the gate (M14.3, ADR 0060).

    Rule 61 sees a call to ``.complete(``; a guided session of Claude Code spends on the same key
    without calling it — through ELA's gateway — and this rule is the other road. Three parts:

    1. **The passes are minted by the gate**: outside :data:`SPENDING_MODULE` nobody constructs an
       ``Admission`` or a ``Reservation`` — the form of rules 12, 15 and 30.
    2. **Who spends is found by reading the tree, not a list**: the methods of the ports that
       receive a pass in a parameter — ``ModelGateway.forward``, ``AgentSession.launch`` —, and in
       every package with a module that reads :data:`KEY_FIELD`, every function that calls the
       provider (:data:`NETWORK_CALLS`) either is a method of a class that defines ``complete`` —
       the road of ADR 0057 — or receives an ``Admission``. A module that reads the key and calls
       out in another form fails here. **The vacuity**: on the real tree the ports have a method
       for each pass, or the rule watches nothing and says so.
    3. **Who launches a session declares its worst case**: a class that calls a method receiving a
       ``Reservation`` on a receiver of :data:`SESSION_RECEIVERS` defines ``worst_case``, so that
       the gate reserves before the launch — rule 61's form, extended.
    4. **The door with no pass has no room for one** (M14.7, ADR 0083 §7): the leg of a session on
       the user's subscription carries :data:`LEG_FIELDS` and nothing else. ELA pays nothing for
       it, and a reservation, a key, a token or a gateway in it would be the other door again.
    """
    rule = "who-spends-passes-the-gate"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == SPENDING_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f"{_call_name(node.func)}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call) and _call_name(node.func) in PASS_TYPES
        )
    spenders = _methods_receiving_a_pass(pkg_root)
    for kind in sorted(PASS_TYPES - set(spenders.values())):
        found.append(Violation(rule, "ela.ports", f"no port method receives a {kind}", 1))
    for directory in sorted({path.parent for path in _source_files(pkg_root) if _reads_key(path)}):
        for path in _source_files(directory):
            found.extend(_calls_out_without_a_pass(path, pkg_root, rule))
    launchers = {method for method, kind in spenders.items() if kind == RESERVATION_TYPE}
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            calls = [
                call
                for call in ast.walk(node)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr in launchers
                and _names_a_session(call.func.value)
            ]
            if calls and not _defines(node, WORST_CASE_METHOD):
                found.append(
                    Violation(rule, name, f"{node.name}.{calls[0].func.attr}(", calls[0].lineno)  # type: ignore[attr-defined]
                )
    found.extend(_a_leg_with_something_more(pkg_root, rule))
    return found


def _a_leg_with_something_more(pkg_root: Path, rule: str) -> list[Violation]:
    """What :data:`LEG_CLASS` of ``ela.ports`` holds beyond :data:`LEG_FIELDS`. That it is there at
    all is ``test_layers.py``'s to say."""
    return [
        Violation(rule, "ela.ports", f"{LEG_CLASS}.{ast.unparse(member.target)}", member.lineno)
        for leg in walked(parsed(pkg_root / "ports.py"))
        if isinstance(leg, ast.ClassDef) and leg.name == LEG_CLASS
        for member in leg.body
        if isinstance(member, ast.AnnAssign)
        and (ast.unparse(member.target), ast.unparse(member.annotation)) not in LEG_FIELDS
    ]


def _methods_receiving_a_pass(pkg_root: Path) -> dict[str, str]:
    """The methods of the protocols of ``ela.ports`` with a parameter annotated with a pass."""
    path = pkg_root / "ports.py"
    tree = parsed(path)
    methods: dict[str, str] = {}
    for node in walked(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for member in node.body:
            if not isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for argument in member.args.args + member.args.kwonlyargs:
                kind = ast.unparse(argument.annotation) if argument.annotation else ""
                if kind in PASS_TYPES:
                    methods[member.name] = kind
    return methods


def _reads_key(path: Path) -> bool:
    tree = parsed(path)
    return any(
        isinstance(node, ast.Attribute)
        and node.attr == KEY_FIELD
        and isinstance(node.ctx, ast.Load)
        for node in walked(tree)
    )


def _calls_out_without_a_pass(path: Path, pkg_root: Path, rule: str) -> list[Violation]:
    """The functions of a module holding the key that call the provider outside the two roads."""
    name = module_name(path, pkg_root)
    tree = parsed(path)
    on_the_road: set[int] = set()
    for node in walked(tree):
        if isinstance(node, ast.ClassDef) and _defines(node, COMPLETE_METHOD):
            on_the_road.update(id(inner) for inner in ast.walk(node))
    found: list[Violation] = []
    for function in walked(tree):
        if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        if id(function) in on_the_road or _receives(function, ADMISSION_TYPE):
            continue
        outer = [
            call
            for call in _own_nodes(function)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr in NETWORK_CALLS
        ]
        found.extend(
            Violation(rule, name, f"{function.name} -> .{call.func.attr}(", call.lineno)  # type: ignore[attr-defined]
            for call in outer
        )
    return found


def _own_nodes(function: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.AST]:
    """The nodes of ``function`` outside the functions nested in it, which are judged on their
    own — and inherit nothing: a nested function of a road is on the road by its enclosing one."""
    stack: list[ast.AST] = list(function.body)
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        stack.extend(ast.iter_child_nodes(node))


def _receives(function: ast.FunctionDef | ast.AsyncFunctionDef, kind: str) -> bool:
    return any(
        argument.annotation is not None and ast.unparse(argument.annotation) == kind
        for argument in function.args.args + function.args.kwonlyargs
    )


def _defines(node: ast.ClassDef, method: str) -> bool:
    return any(
        isinstance(member, ast.FunctionDef | ast.AsyncFunctionDef) and member.name == method
        for member in node.body
    )


def _names_a_session(receiver: ast.expr) -> bool:
    if isinstance(receiver, ast.Name):
        return receiver.id in SESSION_RECEIVERS
    return isinstance(receiver, ast.Attribute) and receiver.attr in SESSION_RECEIVERS


def check_approval_responders(pkg_root: Path) -> list[Violation]:
    """Rule 19: no module of ``src/ela`` calls ``<x>.respond(...)`` (ADR 0015 §9, ADR 0023 §8).

    The Core never answers its own requests for approval: a "yes" is the user's (§30, §62), and
    it reaches the store through the API — :data:`APPROVAL_RESPONDER`, the **one** exemption, by
    path, promised when this rule was written and opened in M8.1 now that the code behind it
    exists. A second caller anywhere is still a violation. The definitions in ``ports.py``, in
    the SQL store and in the fake are not calls and are not reported. A heuristic on names, like
    rules 16 and 17.
    """
    rule = "approval-answered-only-by-the-user"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == APPROVAL_RESPONDER:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{RESPOND_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == RESPOND_METHOD
        )
    return found


def check_questions_answered_only_by_the_user(pkg_root: Path) -> list[Violation]:
    """Rule 79: one module of ``src/ela`` records the answer to a question (M14.7, ADR 0083 §9).

    The twin of rule 19. A session that works on a project stops to ask the user, and what it may
    do next is the answer: neither ELA nor a session may write one. The one caller of
    :data:`ANSWER_METHOD` is :data:`QUESTION_CLOSER`, by path: the module of the API where the user
    reaches ELA. The definitions — the port, the SQL store, the fake — are not calls.

    A heuristic on the name, which is why the port's method is called like nothing else: a call
    through ``getattr`` is not seen.
    """
    rule = "question-answered-only-by-the-user"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == QUESTION_CLOSER:
            continue
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, f".{ANSWER_METHOD}", node.lineno)
            for node in walked(parsed(path))
            if isinstance(node, ast.Attribute) and node.attr == ANSWER_METHOD
        )
    return found


def check_the_user_s_words_are_said_at_one_door(pkg_root: Path) -> list[Violation]:
    """Rule 80: the facts only the user can say are built in one module (M14.7, ADR 0084 §7).

    A model that was chosen, a yes to the goal and the roadmap, a change that was asked, «go on» and
    «close it»: from each of them ELA goes on to work by itself, so neither ELA nor a session may
    make one. They are built in :data:`USER_S_DOOR`, the module of the API where the user reaches
    ELA. **Closed world**: everywhere else in ``src/ela`` the class of one of them, under any name
    it was imported by, may be looked for — as an argument of :data:`READERS_OF_A_FACT` — or be an
    annotation, and nothing else; and the kind it is kept by is not written at all, because a
    mapping with that word is the same fact. ``ProjectHalted`` is not one of them: ELA stops a
    project too, and a stop starts nothing.

    What it does not see: ``getattr``, a name put together from pieces.
    """
    rule = "the-user-s-words-are-said-at-one-door"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in (USER_S_DOOR, WHERE_FACTS_ARE_DEFINED):
            continue
        name, nodes = module_name(path, pkg_root), walked(parsed(path))
        known = {one: one for one in WORDS_OF_THE_USER}
        for node in nodes:
            if isinstance(node, ast.ImportFrom):
                known |= {
                    one.asname: one.name
                    for one in node.names
                    if one.asname is not None and one.name in WORDS_OF_THE_USER
                }
        read = {id(one) for node in nodes for one in _only_named(node)}
        for node in nodes:
            if id(node) in read:
                continue
            if isinstance(node, ast.Name | ast.Attribute):
                called = node.id if isinstance(node, ast.Name) else node.attr
                if called in known:
                    found.append(Violation(rule, name, known[called], node.lineno))
            elif isinstance(node, ast.Constant) and node.value in KINDS_OF_THOSE_WORDS:
                found.append(Violation(rule, name, str(node.value), node.lineno))
    return found


def _looked_for(node: ast.AST) -> list[ast.expr]:
    """What under ``node`` only reads or names a class: the arguments of the two readers, and the
    annotations."""
    if isinstance(node, ast.Call) and _callee(node.func).lstrip(".") in READERS_OF_A_FACT:
        return [*node.args]
    if isinstance(node, ast.AnnAssign | ast.arg) and node.annotation is not None:
        return [node.annotation]
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns is not None:
        return [node.returns]
    return []


def _only_named(node: ast.AST) -> Iterator[ast.AST]:
    """The nodes of :func:`_looked_for`, but for what a call inside them holds: ``last(One())``
    builds one, and does not look for it."""
    left: list[ast.AST] = [*_looked_for(node)]
    while left:
        one = left.pop()
        if not isinstance(one, ast.Call):
            yield one
            left.extend(ast.iter_child_nodes(one))


def check_github_is_reached_by_one_adapter(pkg_root: Path) -> list[Violation]:
    """Rule 81: one adapter holds the key of GitHub and speaks with it, and one module makes it
    change something there (M14.7, ADR 0085 §3).

    Reported: the setting of the key outside :data:`GITHUB_KEY_READERS`; a name of the adapter's
    outside its folder and :data:`GITHUB_COMPOSER`; a text with the name of GitHub's host in it — a
    docstring too — or the address the domain has, outside :data:`GITHUB_ADDRESS_WRITERS`; one of
    :data:`GITHUB_GESTURES`, called or only taken, outside :data:`GITHUB_SENDER`. So no other module
    can hand the key to a program, or send something where nobody compared what the user said yes
    to. ``push`` is also what a workflow says of itself: :data:`WORKFLOW_READERS` read it, and may
    not call it.

    A heuristic on names, like rules 14 and 69: ``getattr`` and the name of the host in pieces are
    not seen.
    """
    rule = "github-is-reached-by-one-adapter"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where, name = path.relative_to(pkg_root), module_name(path, pkg_root)
        inside = where.parent == GITHUB_ADAPTER_DIR or where == GITHUB_COMPOSER
        nodes = walked(parsed(path))
        called = {id(node.func) for node in nodes if isinstance(node, ast.Call)}
        for node in nodes:
            said = _of_github(node)
            reads = said == WORKFLOWS_START_AT and where in WORKFLOW_READERS
            if (
                (said == GITHUB_KEY_FIELD and where not in GITHUB_KEY_READERS)
                or (said in GITHUB_ADAPTER_NAMES and not inside)
                or (
                    said in (GITHUB_ADDRESS, GITHUB_NAME.pattern)
                    and where not in GITHUB_ADDRESS_WRITERS
                )
                or (
                    said in GITHUB_GESTURES
                    and where != GITHUB_SENDER
                    and not (reads and id(node) not in called)
                )
            ):
                found.append(Violation(rule, name, str(said), getattr(node, "lineno", 0)))
    return found


def _of_github(node: ast.AST) -> str | None:
    """Which of the things rule 81 looks for ``node`` is, if it is one."""
    if isinstance(node, ast.Attribute) and node.attr in GITHUB_GESTURES:
        return node.attr
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if GITHUB_NAME.search(node.value):
            return GITHUB_NAME.pattern
        named = node.value.casefold().removeprefix("ela_")
        return GITHUB_KEY_FIELD if named == GITHUB_KEY_FIELD else _adapter_s(node.value)
    if isinstance(node, ast.Name | ast.Attribute):
        named = node.id if isinstance(node, ast.Name) else node.attr
    elif isinstance(node, ast.arg | ast.keyword):
        named = node.arg or ""
    elif isinstance(node, ast.alias):
        named = node.name.rpartition(".")[2]
    else:
        return None
    if named in {GITHUB_KEY_FIELD, GITHUB_ADDRESS}:
        return named
    return _adapter_s(named)


def _adapter_s(named: str) -> str | None:
    return named if named in GITHUB_ADAPTER_NAMES else None


def check_a_call_is_weighed_in_one_place(pkg_root: Path) -> list[Violation]:
    """Rule 83: the most a call can cost is worked out in :data:`WEIGHING_MODULE` alone (M14.1d,
    ADR 0091).

    The planner's request, a ``model.complete`` on the Core or on a node, and a call of a guided
    session are weighed by the same function, on what they carry: whoever weighs a call in another
    way says of it another most. Reported, everywhere else in ``src/ela``:
    :data:`WEIGHING_CALL` imported, under any alias, or taken as an attribute; and, under
    :data:`PROVIDERS_DIR`, a :data:`WEIGHED` that is built. A heuristic on two names, like rule 76;
    a tool builds a :data:`WEIGHED` too, of a whole session, and that is what the user allowed and
    no weight of a call.
    """
    rule = "a-call-is-weighed-in-one-place"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if where == WEIGHING_MODULE:
            continue
        name, nodes = module_name(path, pkg_root), walked(parsed(path))
        built = {WEIGHED} | {local for local, _ in _aliases_of(nodes, WEIGHED)}
        for node in nodes:
            if (isinstance(node, ast.alias) and node.name == WEIGHING_CALL) or (
                isinstance(node, ast.Attribute) and node.attr == WEIGHING_CALL
            ):
                found.append(Violation(rule, name, WEIGHING_CALL, node.lineno))
            elif (
                isinstance(node, ast.Call)
                and where.parts[0] == PROVIDERS_DIR
                and _callee(node.func).lstrip(".") in built
            ):
                found.append(Violation(rule, name, f"{WEIGHED}(", node.lineno))
    return found


def check_only_one_function_refuses_a_decision(pkg_root: Path) -> list[Violation]:
    """Rule 84: :data:`REFUSAL_OF_A_DECISION` is raised by :data:`REFUSING_FUNCTION` alone (M14.1d,
    ADR 0091).

    It is the first line of every tool, before anything is done: so an executor that catches it
    knows that nothing was, and writes the row that gives a call its reservation back. Raised after
    a request left, the same row would say of a paid call that it cost nothing. Reported: the error
    raised, built or not, under any alias or as an attribute, anywhere in ``src/ela`` but in that
    function of :data:`REFUSING_MODULE` and in the fakes of :data:`TESTING_DIR`, whose tool holds
    the same contract. What it does not see: an error built in one place and raised in another.
    """
    rule = "only-one-function-refuses-a-decision"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if where.parts[0] == TESTING_DIR:
            continue
        name, nodes = module_name(path, pkg_root), walked(parsed(path))
        known = {REFUSAL_OF_A_DECISION} | {
            local for local, _ in _aliases_of(nodes, REFUSAL_OF_A_DECISION)
        }
        fine = {
            id(one)
            for node in nodes
            if where == REFUSING_MODULE
            and isinstance(node, ast.FunctionDef)
            and node.name == REFUSING_FUNCTION
            for one in ast.walk(node)
        }
        for node in nodes:
            if not isinstance(node, ast.Raise) or node.exc is None or id(node) in fine:
                continue
            raised = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if _callee(raised).lstrip(".") in known:
                found.append(Violation(rule, name, REFUSAL_OF_A_DECISION, node.lineno))
    return found


def check_what_a_step_says_of_github_is_only_compared(pkg_root: Path) -> list[Violation]:
    """Rule 82: no argument of a plan becomes an address, a name of git's, an option or a program
    (M14.7, ADR 0085 §2).

    A step on GitHub names three places, and whoever writes a plan writes them. **Where the work
    goes is read from the facts of the project**; what the step says is only held against it.
    Reported: in :data:`GITHUB_TOOL`, the arguments of the step handed to anything but
    :data:`PLACES_READER`, and the repository or the branch that comes out of it handed to anything
    but a :data:`PLACES_OF_A_STEP`; elsewhere, one of those that is built; and everywhere, a field
    of one — a parameter with that type, or whatever is called :data:`NAME_OF_THE_PLACES` — that is
    read outside a comparison, and one that is copied with something else in it.

    A heuristic on the annotation of a parameter and on that name: another name for the same object
    is not seen.
    """
    rule = "what-a-step-says-of-github-is-only-compared"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name, nodes = module_name(path, pkg_root), walked(parsed(path))
        if path.relative_to(pkg_root) == GITHUB_TOOL:
            read = {
                id(one)
                for node in nodes
                if isinstance(node, ast.Call) and _callee(node.func) == PLACES_READER
                for one in node.args
            }
            found.extend(
                Violation(rule, name, STEP_ARGUMENTS, node.lineno)
                for node in nodes
                if isinstance(node, ast.Name) and node.id == STEP_ARGUMENTS and id(node) not in read
            )
            for node in nodes:
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    found.extend(_places_spilled(rule, name, node))
        else:
            found.extend(
                Violation(rule, name, f"{PLACES_OF_A_STEP}(", node.lineno)
                for node in nodes
                if isinstance(node, ast.Call)
                and _callee(node.func).rpartition(".")[2] == PLACES_OF_A_STEP
            )
        for node in nodes:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                found.extend(_places_used(rule, name, node))
    return found


def check_the_memory_has_named_readers(pkg_root: Path) -> list[Violation]:
    """Rule 85: what ELA remembers of the person is asked for by the modules that are named, and by
    no other (M15.4, ADR 0087 §8).

    **Closed world**, so it holds what the rule is for: who decides a permission — the Guardian, the
    questions, the policies — does not read the memory, and a sentence somebody wrote in it can make
    no answer wider. Reported outside :data:`MEMORY_READERS` and the package itself: an import of
    :data:`MEMORY_PACKAGE`, and the memory of the composed ELA, ``ela.memory``. A new reader enters
    that list in the open, with its reason in an ADR.

    What it does not see: ``getattr``, a memory handed on under another name.
    """
    rule = "the-memory-has-named-readers"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where, name = path.relative_to(pkg_root), module_name(path, pkg_root)
        if where in MEMORY_READERS or where.parts[0] == MEMORY_DIR:
            continue
        found.extend(
            Violation(rule, name, imported, line)
            for imported, line in imported_modules(path, pkg_root)
            if _is_within(imported, MEMORY_PACKAGE)
        )
        found.extend(
            Violation(rule, name, MEMORY_PACKAGE, node.lineno)
            for node in walked(parsed(path))
            if isinstance(node, ast.Attribute)
            and node.attr == MEMORY_OF_ELA
            and _last_name(node.value) == ROOT_PACKAGE
        )
    return found


def check_the_memory_asks_nobody(pkg_root: Path) -> list[Violation]:
    """Rule 86: ``ela.memory`` imports the standard library, itself and the ports it is given
    (M15.4, ADR 0087 §8).

    Not ``ela.context``, whose rules are its own; not a provider, not the room of the tasks, and of
    ``ela.ports`` only :data:`MEMORY_PORTS`: with no audit log and no repository in its hands, it
    has nowhere to leave a word but the files.
    """
    return _violations(
        "the-memory-asks-nobody",
        _source_files(pkg_root / MEMORY_DIR),
        pkg_root,
        lambda imported: (
            imported.split(".")[0] not in STDLIB
            and not _is_within(imported, MEMORY_PACKAGE)
            and imported not in MEMORY_PORTS
        ),
    )


def check_one_hand_writes_the_memory(pkg_root: Path) -> list[Violation]:
    """Rule 87: one module writes the files of the memory, and one object of ELA's holds them
    (M15.4, ADR 0087 §4).

    Two hands of ELA's on the same file would each take what the other wrote for a correction of the
    person's. Reported: one of :data:`MEMORY_WRITES`, called or only taken, in the package outside
    :data:`MEMORY_WRITER`; and one of :data:`MEMORY_MADE_ONCE` — the adapter of the folder and the
    room with its lock — named outside :data:`MEMORY_MAKERS`.
    """
    rule = "one-hand-writes-the-memory"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where, name = path.relative_to(pkg_root), module_name(path, pkg_root)
        if where.parts[0] == MEMORY_DIR and where != MEMORY_WRITER:
            found.extend(
                Violation(rule, name, f".{node.attr}", node.lineno)
                for node in walked(parsed(path))
                if isinstance(node, ast.Attribute) and node.attr in MEMORY_WRITES
            )
        if where not in MEMORY_MAKERS:
            found.extend(
                Violation(rule, name, made, 0) for made in sorted(_named(path) & MEMORY_MADE_ONCE)
            )
    return found


def check_the_memory_leaves_no_word_elsewhere(pkg_root: Path) -> list[Violation]:
    """Rule 88: nothing that handles the words of a memory names a log, the audit or the database
    (M15.4, ADR 0087 §8).

    The package, and the modules of the API that carry :data:`MEMORY_OF_ELA` in their name: the
    routes, the two surfaces, their words. ``tests/api/test_memory.py`` does every gesture and looks
    for the words in every byte of the database and of the log; this is the line somebody writes one
    day in a branch that test does not walk.
    """
    rule = "the-memory-leaves-no-word-elsewhere"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if where.parts[0] != MEMORY_DIR and MEMORY_OF_ELA not in where.stem:
            continue
        if where.parts[0] not in (MEMORY_DIR, API_DIR):
            continue
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, keeper, 0) for keeper in sorted(_named(path) & KEEPERS_OF_WORDS)
        )
    return found


def check_only_the_engine_writes_an_errand(pkg_root: Path) -> list[Violation]:
    """Rule 89: nobody but :data:`ERRAND_MAKERS` says for what ELA gave itself a task (M15.4, ADR
    0088 §1).

    It is what lets a step use a capability that only ELA may ask for, and what keeps a task out of
    the lists of the person's: a route that wrote it would open the first, and hide the second.
    Reported: ``Task(..., errand=<anything but None>)``, and a ``model_copy`` that changes it.
    """
    rule = "only-the-engine-writes-an-errand"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in ERRAND_MAKERS:
            continue
        name = module_name(path, pkg_root)
        for node in walked(parsed(path)):
            if not isinstance(node, ast.Call):
                continue
            if _copies_field(node, "errand"):
                found.append(
                    Violation(rule, name, 'model_copy(update={"errand": ...})', node.lineno)
                )
            elif _builds_task_with(node, "errand"):
                found.append(Violation(rule, name, "Task(errand=...)", node.lineno))
    return found


def check_ela_learns_through_named_doors(pkg_root: Path) -> list[Violation]:
    """Rule 90: nobody gives ELA something to learn from, and nobody takes the yes of the person,
    until the module that does is named here (M15.4, ADR 0088 §4, §7).

    A second place that called :data:`GIVES_A_SOURCE` could give it what a page, a mail or a project
    says, and every memory born of it would say «said by you». A second place that called
    :data:`TAKES_A_YES` could say yes without the page that says what leaves this machine. Reported,
    called or only taken, in every module but the memory's own.
    """
    rule = "ela-learns-through-named-doors"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if where.parts[0] == MEMORY_DIR:
            continue
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, f".{node.attr}", node.lineno)
            for node in walked(parsed(path))
            if isinstance(node, ast.Attribute) and node.attr in {GIVES_A_SOURCE, TAKES_A_YES}
        )
    return found


def check_the_memory_tools_reach_a_closed_list(pkg_root: Path) -> list[Violation]:
    """Rule 91: the tools of the memory import :data:`REACHED_BY_THE_MEMORY_TOOLS` and nothing else
    (M15.4, ADR 0088 §6).

    They ask nobody before they act, and it is right only as long as they reach two things: a model,
    through the one module that calls it, and the memory, through the door of who learns. No network
    of their own, no disk, no program, no log.
    """
    path = pkg_root / MEMORY_TOOLS
    if not path.is_file():
        return []
    return _violations(
        "the-memory-tools-reach-a-closed-list",
        iter([path]),
        pkg_root,
        lambda imported: (
            imported != "__future__.annotations"
            and not any(_is_within(imported, one) for one in REACHED_BY_THE_MEMORY_TOOLS)
        ),
    )


def _places_spilled(
    rule: str, name: str, function: ast.FunctionDef | ast.AsyncFunctionDef
) -> Iterator[Violation]:
    """In the tool: what :data:`PLACES_READER` read, but for the project, used as anything else than
    one side of a comparison or a part of a :data:`PLACES_OF_A_STEP`."""
    whole: set[str] = set()
    parts: set[str] = set()
    fine: set[int] = set()
    nodes = list(ast.walk(function))
    assigned = [node for node in nodes if isinstance(node, ast.Assign)]
    for node in assigned:
        reads = (_callee(one.func) for one in ast.walk(node.value) if isinstance(one, ast.Call))
        if PLACES_READER in reads:
            whole.update(one.id for one in node.targets if isinstance(one, ast.Name))
            parts.update(_all_but_the_first(node.targets))
    for node in assigned:
        if isinstance(node.value, ast.Name) and node.value.id in whole:
            fine.add(id(node.value))
            parts.update(_all_but_the_first(node.targets))
    for node in nodes:
        if isinstance(node, ast.Compare):
            fine.update(id(one) for one in (node.left, *node.comparators))
        elif isinstance(node, ast.Call) and _callee(node.func) == WHERE_THE_PLACES_GO:
            fine.update(id(one) for one in node.args)
    for node in nodes:
        read = isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        if read and node.id in whole | parts and id(node) not in fine:
            yield Violation(rule, name, node.id, node.lineno)


def _all_but_the_first(targets: list[ast.expr]) -> Iterator[str]:
    """The names a tuple is taken apart into, but for the first: of the three, the project."""
    for target in targets:
        if isinstance(target, ast.Tuple):
            yield from (one.id for one in target.elts[1:] if isinstance(one, ast.Name))


def _places_used(
    rule: str, name: str, function: ast.FunctionDef | ast.AsyncFunctionDef
) -> Iterator[Violation]:
    """The reads of a place of a step's in ``function`` that are not one side of a comparison."""
    asked = function.args
    given = {
        one.arg
        for one in (*asked.posonlyargs, *asked.args, *asked.kwonlyargs)
        if one.annotation is not None
        and any(
            isinstance(part, ast.Name | ast.Attribute)
            and _callee(part).rpartition(".")[2] == PLACES_OF_A_STEP
            for part in ast.walk(one.annotation)
        )
    } | {NAME_OF_THE_PLACES}
    compared: set[int] = set()
    for node in ast.walk(function):
        left: list[ast.AST] = []
        if isinstance(node, ast.Compare):
            left = [node.left, *node.comparators]
        while left:
            one = left.pop()
            if not isinstance(one, ast.Call):
                compared.add(id(one))
                left.extend(ast.iter_child_nodes(one))
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute) and node.attr in PLACE_FIELDS:
            of = _last_name(node.value)
            if of in given and id(node) not in compared:
                yield Violation(rule, name, f"{of}.{node.attr}", node.lineno)
        elif isinstance(node, ast.Call) and node.args:
            of = _last_name(node.args[0])
            if _callee(node.func).rpartition(".")[2] == "replace" and of in given:
                yield Violation(rule, name, f"replace({of}", node.lineno)


def _last_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None


def check_verifier_read_only(pkg_root: Path) -> list[Violation]:
    """Rule 18: ``tools/verifiers.py``, ``tools/paths.py`` and ``tools/programs.py`` have no path
    that writes (ADR 0014 §10, decision I; review of M5.2 for the shared classification; M13.2 for
    the programs' identity).

    A verifier is read-only by construction: it looks at the world and changes nothing, and so
    is the path classification it shares with the tool. Reported in those modules:
    ``open``/``fdopen`` in a writing mode (``w``, ``a``, ``x``, ``+``) or with a mode that is not
    a literal; ``os.open`` with a writing flag (``O_WRONLY``, ``O_RDWR``, ``O_CREAT``, ``O_TRUNC``,
    ``O_APPEND``, ``O_EXCL``); any call named after a write — ``write``, ``unlink``, ``rename``,
    ``mkdir``, ``chmod``, ``write_text``… (:data:`WRITING_CALLS`) — and any call through
    ``shutil``. Closed-world on names, like rules 5, 11, 12, 15 and 16.
    """
    rule = "verifier-read-only"
    found: list[Violation] = []
    for relative in READ_ONLY_MODULES:
        path = pkg_root / relative
        if not path.is_file():
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f"{callee}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            for callee in [_callee(node.func)]
            if _writes(node, callee)
        )
    return found


def _callee(function: ast.expr) -> str:
    if isinstance(function, ast.Name):
        return function.id
    if isinstance(function, ast.Attribute):
        return f".{function.attr}"
    return ""


def _writes(call: ast.Call, callee: str) -> bool:
    """Whether ``call`` may write, by the name of what it calls and its mode or flags."""
    bare = callee.lstrip(".")
    if bare in OPENERS:
        if callee == ".open":  # os.open(path, flags): the flags say
            return _has_writing_flag(_argument(call, 1, "flags"))
        return _is_writing_mode(_argument(call, 1, "mode"))
    if bare in WRITING_CALLS:
        return True
    receiver = call.func.value if isinstance(call.func, ast.Attribute) else None
    return isinstance(receiver, ast.Name) and receiver.id == SHUTIL


def _argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    for item in call.keywords:
        if item.arg == keyword:
            return item.value
    return call.args[position] if len(call.args) > position else None


def _is_writing_mode(mode: ast.expr | None) -> bool:
    if mode is None:
        return False  # the default mode of ``open`` reads
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        return any(letter in WRITING_OPEN_MODES for letter in mode.value)
    return True  # a mode that is not a literal is a doubt


def _has_writing_flag(flags: ast.expr | None) -> bool:
    if flags is None:
        return True  # ``os.open`` without flags is not a call this module may make
    for node in ast.walk(flags):
        if isinstance(node, ast.Attribute) and node.attr in WRITING_OPEN_FLAGS:
            return True
        if isinstance(node, ast.Name) and node.id in WRITING_OPEN_FLAGS:
            return True
    return False


def check_audit_arguments(pkg_root: Path) -> list[Violation]:
    """Rule 23: no ``AuditEvent`` is built with the arguments of a call anywhere inside it.

    ADR 0018 §5. What a tool was called *with* can be the user's content — the body of a note, the
    text of a message — and §57 keeps that in the private database: the plan holds it, the
    ``ExecutionResult`` holds it, the audit log holds the *targets* the scope constrains and the
    decision that allowed them. Until M6.3 the arguments were a parameter and the rule was a
    sentence in a docstring; now they are a field of ``TaskStep`` that three modules read, and a
    sentence is not a guarantee.
    Reported, anywhere in the subtree of an ``AuditEvent(...)`` call: the name ``arguments`` as a
    variable, as an attribute, as a keyword or as a string literal (a payload key). Closed-world
    on names, like rules 5, 12, 15, 16 and 20: in a repository where the word has one meaning, a
    false positive costs less than a false negative.
    """
    rule = "arguments-never-enter-the-audit"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for call in walked(tree):
            if not (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Name)
                and call.func.id == AUDIT_EVENT
            ):
                continue
            for node in ast.walk(call):
                mention = _mentions_arguments(node)
                if mention is not None:
                    found.append(Violation(rule, name, mention, node.lineno))
    return found


def _mentions_arguments(node: ast.AST) -> str | None:
    """How ``node`` names the arguments of a call, or ``None`` if it does not."""
    if isinstance(node, ast.Name) and node.id == ARGUMENTS_NAME:
        return ARGUMENTS_NAME
    if isinstance(node, ast.Attribute) and node.attr == ARGUMENTS_NAME:
        return f".{ARGUMENTS_NAME}"
    if isinstance(node, ast.keyword) and node.arg == ARGUMENTS_NAME:
        return f"{ARGUMENTS_NAME}="
    if isinstance(node, ast.Constant) and node.value == ARGUMENTS_NAME:
        return f'"{ARGUMENTS_NAME}"'
    return None


def check_device_availability_readers(pkg_root: Path) -> list[Violation]:
    """Rule 20: outside ``ela.devices`` and the mapper nobody touches ``availability``.

    ADR 0016 §3 and ADR 0017 §9. A stored ``availability`` says what was true when someone wrote
    it and keeps saying it after the node went quiet; the answer a decision needs comes from
    ``DeviceRegistry``, which derives it from the last heartbeat. The orchestrator (§17) is the
    first reader with a motive to trust the column — it is indexed and one ``SELECT`` away — so
    the convention becomes a rule here.
    Reported: any ``.availability`` attribute and any ``availability=`` keyword. Closed-world on
    names, like rules 5, 11, 12, 15 and 16: in a repository where the word has one meaning, a
    false positive costs less than a false negative.
    """
    rule = "availability-derived-not-read"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        relative = path.relative_to(pkg_root)
        if relative.parts[0] == DEVICES_DIR or relative == PERSISTENCE_MAPPERS:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.Attribute) and node.attr == AVAILABILITY_FIELD:
                found.append(Violation(rule, name, f".{AVAILABILITY_FIELD}", node.lineno))
            elif isinstance(node, ast.keyword) and node.arg == AVAILABILITY_FIELD:
                found.append(Violation(rule, name, f"{AVAILABILITY_FIELD}=", node.lineno))
    return found


def check_device_port_readers(pkg_root: Path) -> list[Violation]:
    """Rule 21: outside ``ela.devices`` nobody names ``DeviceRegistryPort`` (ADR 0017 §9).

    Rule 20 forbids reading the stale field (ADR 0016 §3); this one removes the temptation, by
    keeping the raw port out of the hands of whoever decides. ``ela.devices`` holds the decision:
    everybody else asks ``DeviceRegistry``, and gets an availability that is already judged.

    Two more modules were exempt and neither used it (ADR 0027). The rule looks at *imports*:
    ``ela.ports`` **declares** ``DeviceRegistryPort`` and cannot import what it defines, and the
    SQL adapter satisfies it structurally — it is a ``Protocol`` — so it names the port only in
    its docstrings. Restricting either exemption made no rule speak, so both are withdrawn, and
    the day one of those modules imports the port this rule says so.
    """
    files = (
        path
        for path in _source_files(pkg_root)
        if not any(
            _is_within(module_name(path, pkg_root), prefix) for prefix in DEVICE_PORT_ALLOWED
        )
    )
    return _violations(
        "device-registry-port-reached-only-through-the-registry",
        files,
        pkg_root,
        lambda imported: _is_within(imported, DEVICE_REGISTRY_PORT),
    )


def check_devices_isolation(pkg_root: Path) -> list[Violation]:
    """Rule 22: ``ela.devices`` does not import ``ela.tasks`` (ADR 0017 §6).

    "The orchestrator only advises" is the property that makes a missing node an *attesa* and not
    a failure (§17, §33). Kept structurally rather than promised in a docstring: a package with no
    path to the Task Engine cannot move a task, whatever a future ``place`` decides to do.
    """
    files = _source_files(pkg_root / DEVICES_DIR)
    return _violations(
        "devices-advise-and-never-move-a-task",
        files,
        pkg_root,
        lambda imported: any(_is_within(imported, prefix) for prefix in DEVICES_FORBIDDEN),
    )


def check_anthropic_isolation(pkg_root: Path) -> list[Violation]:
    """Rule 24: only ``ela.providers.anthropic`` imports the Anthropic SDK (ADR 0020 §11).

    The adapter is the whole boundary with the vendor: what a provider's API is called, how it
    fails, what it charges. A second module importing it would be a second boundary, and §26
    ("il Core deve parlare con una Model Provider abstraction") would hold only by habit.

    Note that ``ela.providers.anthropic`` — ELA's own package — is not the library: an import of
    ``ela.providers.anthropic.settings`` is an internal import and is not reported.
    """
    files = (
        path
        for path in _source_files(pkg_root)
        if ANTHROPIC_ADAPTER_DIR not in path.relative_to(pkg_root).parents
    )
    return _violations(
        "anthropic-imported-only-by-its-adapter",
        files,
        pkg_root,
        lambda imported: _top_level(imported) == ANTHROPIC_LIBRARY,
    )


def check_provider_complete_callers(pkg_root: Path) -> list[Violation]:
    """Rule 25: outside ``tools/model.py`` nobody calls ``<x>.complete(...)`` (ADR 0021 §5).

    ``model.complete`` is the capability through which the user's content leaves this machine
    (§29, §57), and the guarantee that it leaves only under an ``ALLOWED`` decision is not a
    property of ``ModelProvider.complete`` — which will answer anyone — but of the one module
    that calls it, a :class:`~ela.tools.base.Tool` whose base class checks the decision first.
    A second caller anywhere in ``src/ela`` would be a second way out with no such check, which
    is the same argument rule 16 makes for ``Tool.execute``.

    Reported: any call whose callee is an attribute named ``complete``, unless the receiver is an
    attribute in :data:`ENGINE_RECEIVERS` — ``self._engine.complete(...)``, the Task Engine
    closing a task (ADR 0008), which shares the name and nothing else. A heuristic on the name,
    like rules 5, 11, 12, 15, 16 and 17: ``complete_step`` is a different name and is rule 17's.

    **It says where the call to** ``complete`` **is, and since M14.3 that is all it says** (ADR
    0060): a guided session's calls leave through ELA's gateway, which does not call ``complete``,
    each under the ``Admission`` of the session's budget — rule 65 — and the session itself under
    the Guardian's decision on ``browser.guided``.
    """
    rule = "provider-complete-called-only-by-the-model-tool"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) == MODEL_TOOL_MODULE:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f".{COMPLETE_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == COMPLETE_METHOD
            and not _is_the_engine(node.func.value)
        )
    return found


def _is_the_engine(receiver: ast.expr) -> bool:
    return isinstance(receiver, ast.Attribute) and receiver.attr in ENGINE_RECEIVERS


def check_concrete_names(pkg_root: Path) -> list[Violation]:
    """Rule 27: only ``ela.composition`` imports ``ela.providers`` or ``ela.infrastructure``.

    ADR 0023 §12. A composition root is worth having only if it is the *one* place that knows
    what ELA is wired to: a second module naming an adapter is a second wiring, and §50 ("il Core
    deve parlare con una Model Provider abstraction") would hold by habit rather than by
    construction. The two packages themselves are exempt — an adapter may import its neighbours —
    and so is the composition root, which exists to name them.
    """
    files = (
        path
        for path in _source_files(pkg_root)
        if path.relative_to(pkg_root).parts[0] not in CONCRETE_ALLOWED
    )
    return _violations(
        "concretes-named-only-by-the-composition-root",
        files,
        pkg_root,
        lambda imported: any(_is_within(imported, prefix) for prefix in CORE_FORBIDDEN),
    )


def check_cli_over_the_api(pkg_root: Path) -> list[Violation]:
    """Rule 28: the CLI is a client of the local API, and nobody imports the CLI (ADR 0024 §7).

    Three things would each turn the command line into a second ELA, and each has a consequence
    that is not a matter of taste: a second world writing the same database has the ``run`` lock
    of ADR 0023 §9 in only one of the two processes; a world built to answer one command declares
    the ``local`` node alive (ADR 0023 §5-bis) and then exits; and a "yes" typed into a CLI that
    called ``respond`` itself would be a second door into the system, where rule 19 allows exactly
    one — the API's.

    So: no module under ``cli/`` names ``build`` or ``Ela``, and none of them imports ``ela.api``
    or ``ela.composition.root`` — except ``cli/serve.py``, an exemption by path, for the one
    command whose job is to start the process there is nothing to talk to without.
    ``ela.composition.settings`` stays open to all of them: reading the token is not composing.

    Reported: the forbidden import, or the composing name wherever it appears — imported, called
    or annotated. Closed-world on names, like rules 5, 11, 12, 15, 16 and 17.
    """
    rule = "cli-talks-over-the-api"
    found: list[Violation] = []
    for path in _source_files(pkg_root / CLI_DIR):
        relative, name = path.relative_to(pkg_root), module_name(path, pkg_root)
        if relative != CLI_SERVE:
            found.extend(
                Violation(rule, name, imported, line)
                for imported, line in imported_modules(path, pkg_root)
                if any(_is_within(imported, prefix) for prefix in CLI_FORBIDDEN_INTERNAL)
            )
        found.extend(_composing_names(path, name, rule))
    outside = (
        path for path in _source_files(pkg_root) if path.relative_to(pkg_root).parts[0] != CLI_DIR
    )
    return found + _violations(
        rule, outside, pkg_root, lambda imported: _is_within(imported, CLI_PACKAGE)
    )


def _composing_names(path: Path, name: str, rule: str) -> Iterator[Violation]:
    """``build`` and ``Ela`` wherever they are written: the CLI holds no built world."""
    tree = parsed(path)
    for node in walked(tree):
        if isinstance(node, ast.alias) and node.name in COMPOSED_NAMES:
            yield Violation(rule, name, node.name, getattr(node, "lineno", 0))
        elif isinstance(node, ast.Name) and node.id in COMPOSED_NAMES:
            yield Violation(rule, name, node.id, node.lineno)
        elif isinstance(node, ast.Attribute) and node.attr in COMPOSED_NAMES:
            yield Violation(rule, name, node.attr, node.lineno)


def check_tool_output_readers(pkg_root: Path) -> list[Violation]:
    """Rule 29: inside ``ela.api``, what a tool produced has one model and one reader (M8.3).

    ADR 0025 §4. ``ExecutionResult.output`` is the user's own content (§57) — the answer of a
    model, the body of a note — and until M8.3 it left the machine nowhere. Now one route
    returns it, and this rule is what keeps that "one" true: an ``output`` field added to
    ``StepOut`` or to ``AuditEventOut`` would carry the same content out through a route that
    was never meant to, and nothing in the type system would object.

    The mirror of rule 23, at the opposite boundary: 23 says where the user's content may not
    **enter** (an ``AuditEvent``), 29 says where it may **leave**. Two things are reported:

    * a class field named ``output`` in any module of ``ela.api``, unless the class is
      :data:`OUTPUT_MODEL` — the one that carries it out — or :data:`ENVELOPE_MODEL`, the one that
      carries it **in** since M12.2: a node's tool produced it, and it reaches the store through the
      executor, which is the entity's one minter (rule 52);
    * the name ``output`` — as an attribute, a variable, a keyword or a string literal — in any
      module of ``ela.api`` other than :data:`OUTPUT_SCHEMAS`, which is where the one model
      reads it.

    Closed-world on the name, like rules 5, 12, 15, 16, 20 and 23: in this package the word has
    one meaning, and a false positive costs less than a false negative.
    """
    rule = "tool-output-readers"
    found: list[Violation] = []
    for path in _source_files(pkg_root / API_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.ClassDef) and node.name not in {OUTPUT_MODEL, ENVELOPE_MODEL}:
                found.extend(
                    Violation(rule, name, f"{node.name}.{OUTPUT_NAME}", field.lineno)
                    for field in node.body
                    if isinstance(field, ast.AnnAssign)
                    and isinstance(field.target, ast.Name)
                    and field.target.id == OUTPUT_NAME
                )
        if path.relative_to(pkg_root) == OUTPUT_SCHEMAS:
            continue
        found.extend(
            Violation(rule, name, mention, node.lineno)
            for node in walked(tree)
            if (mention := _mentions_output(node)) is not None
        )
    return found


def _mentions_output(node: ast.AST) -> str | None:
    """How ``node`` names the output of an execution, or ``None`` if it does not."""
    if isinstance(node, ast.Name) and node.id == OUTPUT_NAME:
        return OUTPUT_NAME
    if isinstance(node, ast.Attribute) and node.attr == OUTPUT_NAME:
        return f".{OUTPUT_NAME}"
    if isinstance(node, ast.keyword) and node.arg == OUTPUT_NAME:
        return f"{OUTPUT_NAME}="
    if isinstance(node, ast.Constant) and node.value == OUTPUT_NAME:
        return f'"{OUTPUT_NAME}"'
    return None


def check_placement_builders(pkg_root: Path) -> list[Violation]:
    """Rule 30: outside ``ela.devices`` nobody builds a ``PlacementDecision`` that names a node.

    The mirror of rule 12 (ADR 0026 §5). ``ensure_placed`` lets the executor check the
    orchestrator's claim instead of believing it — but a claim anybody can forge is not a claim.
    A module that could write ``PlacementDecision(device=some_node, ...)`` would hand the executor
    a signature it cannot tell from the real one.

    Reported: ``PlacementDecision(...)`` whose ``device`` is not the literal ``None`` — another
    value, a variable, or no ``device`` keyword at all (``**kwargs``) is a doubt (§33) — and
    ``x.model_copy(update={"device": ...})``, which would widen one that named nobody. A
    heuristic on names, like rules 5, 11, 12 and 15.

    No exemption. ``ela.testing`` has none because no fake builds a placement; the tests that need
    a forged one live outside ``src/ela``, where the rules do not look, which is the honest place
    for a forgery.
    """
    rule = "placement-decisions-built-only-by-the-orchestrator"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root).parts[0] == DEVICES_DIR:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.Call):
                continue
            if _is_named(node.func, PLACEMENT_MODEL) and not _places_nobody(node):
                found.append(Violation(rule, name, "PlacementDecision(device=...)", node.lineno))
            elif _copies_field(node, PLACEMENT_DEVICE_FIELD):
                found.append(
                    Violation(rule, name, 'model_copy(update={"device": ...})', node.lineno)
                )
    return found


def _places_nobody(call: ast.Call) -> bool:
    """The call names ``device`` and it is the literal ``None``; anything else is a doubt."""
    for keyword in call.keywords:
        if keyword.arg == PLACEMENT_DEVICE_FIELD:
            return isinstance(keyword.value, ast.Constant) and keyword.value.value is None
    return False


def check_constant_time_token(pkg_root: Path) -> list[Violation]:
    """Rule 31: the API's token is compared only with ``secrets.compare_digest`` (ADR 0026 §6).

    Two things are reported in :data:`SECURITY_MODULE`:

    * the module does not call ``compare_digest`` at all — the comparison has been replaced;
    * a ``==``/``!=``/``in`` whose operands name the token (:data:`TOKEN_NAMES`, as a bare name or
      as ``.encode()`` on one) — the comparison has been *added* beside it, which is the same
      leak with the safe call left in place as decoration.

    The scheme is compared with ``!=`` on purpose and stays allowed: it is not a secret, it is in
    every request, and comparing it in variable time tells an attacker nothing they did not send.

    Why a rule and not a test: the property is *how long the comparison takes*, and a test that
    measured it would measure the runner instead — the mistake M9.1 spent its first commit
    undoing (ADR 0006 §13). The shape of the code is the only place this can be pinned.

    **Extended by M12.1 (dec. E)** to the secret of a node, which is compared the same way and in
    the same place: :data:`TOKEN_NAMES` learns its names, so inside the module a ``==`` on them is
    reported like one on the token; and **outside** the module, any comparison *by value* — ``==``,
    ``!=``, ``in``, ``not in`` — that names one of :data:`COMPARED_SECRET_NAMES` is reported too. A
    second place that compares a secret is a second place that can compare it in variable time.
    """
    rule = "token-compared-in-constant-time"
    path = pkg_root / SECURITY_MODULE
    name = module_name(path, pkg_root)
    tree = parsed(path)
    found = [
        Violation(rule, name, f"{CONSTANT_TIME_COMPARE}(...)", 1)
        for node in [tree]
        if not any(
            isinstance(call, ast.Call) and _is_named(call.func, CONSTANT_TIME_COMPARE)
            for call in ast.walk(node)
        )
    ]
    found.extend(
        Violation(rule, name, f"{_operator(node)} on the token", node.lineno)
        for node in walked(tree)
        if isinstance(node, ast.Compare) and _compares_the_token(node)
    )
    for other in _source_files(pkg_root):
        if other == path:
            continue
        found.extend(
            Violation(
                rule,
                module_name(other, pkg_root),
                f"{_operator(node)} on a node's secret",
                node.lineno,
            )
            for node in walked(parsed(other))
            if isinstance(node, ast.Compare) and _compares_a_secret_by_value(node)
        )
    return found


def _operator(node: ast.Compare) -> str:
    return {ast.Eq: "==", ast.NotEq: "!=", ast.In: "in", ast.NotIn: "not in"}.get(
        type(node.ops[0]), type(node.ops[0]).__name__
    )


def _names_the_token(node: ast.expr) -> bool:
    """``token``/``presented``, bare or through a call on it (``token.encode()``)."""
    if isinstance(node, ast.Name):
        return node.id in TOKEN_NAMES
    if isinstance(node, ast.Call):
        return _names_the_token(node.func)
    if isinstance(node, ast.Attribute):
        return _names_the_token(node.value)
    return False


def _compares_the_token(node: ast.Compare) -> bool:
    return any(_names_the_token(operand) for operand in [node.left, *node.comparators])


def _compares_a_secret_by_value(node: ast.Compare) -> bool:
    """A ``==``/``!=``/``in``/``not in`` with a node's secret on either side (rule 31, M12.1).

    :data:`COMPARED_SECRET_NAMES` and not all of :data:`NODE_SECRET_NAMES`: the enrollment code is
    looked up by its hash in SQL, which is what dec. D asks for (ADR 0037 §5, §16).
    """
    return isinstance(node.ops[0], (ast.Eq, ast.NotEq, ast.In, ast.NotIn)) and any(
        _names_a_node_secret(operand) in COMPARED_SECRET_NAMES
        for operand in [node.left, *node.comparators]
    )


def _names_a_node_secret(node: ast.AST) -> str | None:
    """How ``node`` names a node's secret — a name, an attribute, a keyword, a string — or ``None``.

    Through a call as well (``secret_hash.hex()``), the way :func:`_names_the_token` follows
    ``token.encode()``: the secret does not stop being the secret because a method was called on it.
    """
    if isinstance(node, ast.Name) and node.id in NODE_SECRET_NAMES:
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr if node.attr in NODE_SECRET_NAMES else _names_a_node_secret(node.value)
    if isinstance(node, ast.Call):
        return _names_a_node_secret(node.func)
    if isinstance(node, ast.keyword) and node.arg in NODE_SECRET_NAMES:
        return node.arg
    if isinstance(node, ast.Constant) and node.value in NODE_SECRET_NAMES:
        return str(node.value)
    return None


def check_machine_access(pkg_root: Path) -> list[Violation]:
    """Rule 32: only ``ela.infrastructure.machine`` reaches the operating system (ADR 0028 §1).

    ``ctypes`` and starting a process are the two ways a Python program leaves its own runtime.
    Before M10.1 ``ela`` used neither, anywhere; perception is the first thing that needs them,
    and the value of writing the rule the same day is that "ELA touches the machine in one place"
    is a fact a reader can check instead of a claim they have to trust.

    Everything else reaches the machine through :class:`~ela.ports.PerceptionProbe`, which is
    also what lets the whole Core be tested with no hardware at all.
    """
    rule = "machine-access-in-one-place"
    files = [
        path
        for path in _source_files(pkg_root)
        if not path.is_relative_to(pkg_root / MACHINE_ADAPTER_DIR)
    ]
    found = _violations(
        rule,
        iter(files),
        pkg_root,
        lambda imported: (
            _top_level(imported) in MACHINE_LIBRARIES
            or _top_level(imported) in SPAWNING_MODULES
            or imported in SPAWNING_CALLS
        ),
    )
    for path in files:
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, f"{_dotted(node.func) or node.func.attr}(...)", node.lineno)  # type: ignore[attr-defined]
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and (
                _dotted(node.func) in SPAWNING_CALLS
                or (isinstance(node.func, ast.Attribute) and node.func.attr in SPAWNING_METHODS)
            )
        )
    return found


def _dotted(function: ast.expr) -> str:
    """``asyncio.create_subprocess_exec`` for an attribute chain, ``""`` for anything else."""
    if isinstance(function, ast.Name):
        return function.id
    if isinstance(function, ast.Attribute):
        base = _dotted(function.value)
        return f"{base}.{function.attr}" if base else ""
    return ""


def _is_child(path: Path) -> bool:
    """Whether this module is a helper child: executable as a script (M10.3).

    Derived rather than listed, so a child added tomorrow is covered by rule 33 **by default**
    instead of when somebody remembers to add it — the same fail-safe direction as
    ``fingerprint()`` deriving its keys from the model's fields (ADR 0028 §5).
    """
    tree = parsed(path)
    return any(
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and any(
            isinstance(operand, ast.Constant) and operand.value == MAIN_GUARD
            for operand in [node.test.left, *node.test.comparators]
        )
        for node in walked(tree)
    )


def perception_children(pkg_root: Path) -> list[Path]:
    """Every helper child under the perception adapter, in path order."""
    return [path for path in _source_files(pkg_root / MACHINE_ADAPTER_DIR) if _is_child(path)]


def check_children_are_standalone(pkg_root: Path) -> list[Violation]:
    """Rule 33: every perception helper child imports only the standard library (ADR 0028 §2).

    A child process exists to be allowed to die: a mistaken Objective-C message kills it, and that
    is the containment working rather than failing — M10.3 saw it again, a first attempt at Vision
    through ``ctypes`` ending in SIGSEGV. A child that imported ``ela`` would drag the Core's
    import graph into the thing designed to crash, and would give the Core a path into the modules
    no runner can cover. The contract between the two sides is a JSON object.

    The subject is derived (:func:`perception_children`) and not listed, so the rule cannot go
    mute on a child somebody forgot to declare.
    """
    return _violations(
        "perception-children-import-only-stdlib",
        iter(perception_children(pkg_root)),
        pkg_root,
        lambda imported: _is_within(imported, ROOT_PACKAGE),
    )


def check_no_window_titles(pkg_root: Path) -> list[Violation]:
    """Rule 36: nothing under the perception adapter ever names a window-title key (M10.3 dec. 3).

    Window owners, PIDs and geometry come with no permission at all and are *state*. A window
    **title** needs the same Screen Recording grant a screenshot needs — measured, from a process
    that was its own TCC responsible process: owners present, titles absent — and it is *content*.
    So it does not enter the perception ring, and "it does not" is a rule rather than a habit.

    Scoped to the adapter because that is where ``ctypes`` is allowed to be (rule 32): the key
    cannot be used anywhere else, so this is the whole surface, derived rather than named.
    """
    rule = "perception-reads-no-window-titles"
    found: list[Violation] = []
    for path in _source_files(pkg_root / MACHINE_ADAPTER_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if not isinstance(node, ast.Constant):
                continue
            text = node.value if isinstance(node.value, str) else None
            if isinstance(node.value, bytes):
                text = node.value.decode("utf-8", "replace")
            if text is None:
                continue
            found.extend(
                Violation(rule, name, key, node.lineno)
                for key in sorted(WINDOW_TITLE_KEYS)
                if key in text
            )
    return found


def check_the_voice_writes_no_file(pkg_root: Path) -> list[Violation]:
    """Rule 40: nothing of what ELA says is ever written to a file (M11.1 dec. 7).

    The user's decision, in their words: *mai su disco per la voce in uscita*. What makes it a
    rule rather than a note is that ``say`` makes the opposite trivial — ``say -o out.aiff`` is
    a supported, documented flag, and one character stands between "ELA spoke" and "ELA kept a
    recording of everything it told you".

    A recording of what ELA said is a record of what ELA knew: the answers are composed from the
    context of §44 and from the user's own goal, so a directory of them is the accumulation §57
    exists to forbid — and unlike a capture it would have no TTL, no ceiling and no store, because
    nobody designed one.

    Reads the **literals** in the voice modules, the way rule 36 reads a CoreFoundation key: a
    flag is a string in an ``argv`` list, never an import, so a rule that read imports would be
    mute on the only line that could break it.

    **Two shapes of literal since M12.4 dec. D.** A flag of ``say`` is a whole constant; a method
    of System.Speech is a line inside a PowerShell script, so :data:`SYSTEM_SPEECH_OUTPUTS` is
    looked for inside every string constant. Its limit, written: a script assembled at run time
    from pieces that each lack the name — ``"SetOutputTo" + "WaveFile"`` — is not seen.
    """
    rule = "the-voice-writes-no-file"
    found: list[Violation] = []
    for relative in VOICE_MODULES:
        path = pkg_root / relative
        if not path.is_file():
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        literals = [
            node
            for node in walked(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        ]
        found.extend(
            Violation(rule, name, node.value, node.lineno)
            for node in literals
            if node.value in VOICE_OUTPUT_FLAGS
        )
        found.extend(
            Violation(rule, name, method, node.lineno)
            for node in literals
            for method in sorted(SYSTEM_SPEECH_OUTPUTS)
            if method in node.value
        )
    return found


def _voice_paths(pkg_root: Path) -> list[Path]:
    """Every module that holds what ELA says, on either side of the wire (rules 41 and 42)."""
    named = [pkg_root / relative for relative in VOICE_MODULES]
    return [path for path in named if path.is_file()] + list(
        _source_files(pkg_root / ELEVENLABS_ADAPTER_DIR)
    )


def _writes_a_named_file(node: ast.AST) -> str | None:
    """The name of the file-writing call ``node`` is, or ``None``.

    ``open`` counts only with a writing mode: reading a file is nobody's business here, and a
    rule that reported every ``open`` would be turned off by the first person who needed one.
    """
    if not isinstance(node, ast.Call):
        return None
    called = node.func.attr if isinstance(node.func, ast.Attribute) else None
    called = called or (node.func.id if isinstance(node.func, ast.Name) else None)
    if called in NAMED_FILE_WRITERS:
        return called
    if called != "open":
        return None
    modes = [arg.value for arg in node.args[1:2] if isinstance(arg, ast.Constant)]
    modes += [
        kw.value.value
        for kw in node.keywords
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant)
    ]
    if any(isinstance(mode, str) and set(mode) & WRITE_MODES for mode in modes):
        return "open"
    return None


def check_the_voice_leaves_no_named_file(pkg_root: Path) -> list[Violation]:
    """Rule 41: nothing ELA says survives with a name (M11.3 dec. F, G).

    Rule 40 could say it in one word — the local voice never writes, because ``say`` speaks by
    itself and only ``-o`` would make it write. The online voice has no such luck: the audio
    arrives as bytes, and ``afplay`` cannot read a pipe or a FIFO. Measured, both of them:
    ``AudioFileOpen failed (-40)``. So there **is** a file, and what makes that acceptable is
    that it has no name — ``mkstemp`` and then ``unlink`` immediately, with the child given
    ``/dev/fd/N``. An inode nobody can open by path, freed when the descriptor closes, and freed
    even if ELA dies mid-sentence.

    Between that and a directory holding everything ELA has ever said there is one missing
    ``unlink``, and the rule does not try to check that pairing by reading: it puts the pairing
    somewhere else entirely. ``spawn_with_audio`` in
    :mod:`ela.infrastructure.machine.darwin` makes the nameless file, spawns the player and
    closes the descriptor in a ``finally`` — one function, in the module that already owns the
    door to the operating system (rule 32), holding no words of ELA's. Everything that *does*
    hold them may not touch a filesystem at all, which is a rule with no allowance to widen.
    """
    rule = "the-voice-leaves-no-named-file"
    found: list[Violation] = []
    for path in _voice_paths(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, written, node.lineno)
            for node in walked(tree)
            if (written := _writes_a_named_file(node)) is not None
        )
    return found


def check_what_ela_hears_leaves_no_named_file(pkg_root: Path) -> list[Violation]:
    """Rule 45: the audio of a recording never gets a name (M11.2 dec. E).

    Rule 41 says it for what ELA *says*; this says it for what ELA *hears*, and it is a rule of
    its own rather than an extension because ``the-voice-leaves-no-named-file`` would then be the
    fourth name in this repository narrower than the thing it names — three commits after M11.2
    paid off two of them.

    The two are not symmetrical, either. What ELA says it composed itself; what ELA hears it took
    from a room, and a room contains people who never agreed to be recorded and do not know they
    were. That is the difference the rule is protecting, and it is why the subject is the modules
    the **samples** pass through and not the module that holds the transcript.

    Reads calls and not imports, for the reason rules 36, 40 and 41 do: ``tempfile`` is a
    perfectly ordinary import and the whole question is what happens on the next line.
    """
    rule = "what-ela-hears-leaves-no-named-file"
    found: list[Violation] = []
    for relative in HEARD_AUDIO_MODULES:
        path = pkg_root / relative
        if not path.is_file():
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, written, node.lineno)
            for node in walked(tree)
            if (written := _writes_a_named_file(node)) is not None
        )
    return found


def check_the_voice_goes_only_where_it_is_declared(pkg_root: Path) -> list[Violation]:
    """Rule 42: the adapter talks to one host, and it is written here (M11.3 dec. H).

    This is the module M11.3 opened in rule 35's fence, and it is opened for exactly one thing:
    ``httpx`` towards ``api.elevenlabs.io``. Three ways that opening could quietly become
    something else, and each is reported:

    * **another address** — any string literal carrying a scheme separator that is not the
      constant. Not "starting with ``http``", which was the first spelling and was wrong in a way
      worth keeping: it also caught the word ``"https"`` used to *check* a scheme, so the adapter
      would have had to weaken the rule in order to validate a URL. An address is the thing with
      a ``://`` in it;
    * **a configurable host** — a field called ``base_url``, ``endpoint``, ``host``…, which would
      put the destination of ELA's words in an environment variable, where no diff shows it;
    * **the environment read directly** — the same move, one layer down.

    And the reach stays narrow: the one module allowed to send the user's words out must not also
    be the module that chooses where they go, so a router and a provider registry are as
    forbidden here as they are in :data:`VOICE_MODULES`.
    """
    rule = "the-voice-goes-only-where-it-is-declared"
    forbidden = VOICE_PROVIDER_FORBIDDEN
    files = list(_source_files(pkg_root / ELEVENLABS_ADAPTER_DIR))
    found = _violations(
        rule, files, pkg_root, lambda imported: imported.rpartition(".")[2] in forbidden
    )
    for path in files:
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if SCHEME_SEPARATOR in node.value and node.value != ELEVENLABS_ENDPOINT:
                    found.append(Violation(rule, name, node.value, node.lineno))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                if node.target.id in VOICE_ENDPOINT_FIELDS:
                    found.append(Violation(rule, name, node.target.id, node.lineno))
            elif isinstance(node, ast.Attribute) and node.attr in (
                VOICE_ENVIRONMENT_READS | forbidden
            ):
                found.append(Violation(rule, name, node.attr, node.lineno))
    return found


def check_the_audition_speaks_only_the_repositorys_words(pkg_root: Path) -> list[Violation]:
    """Rule 43: an audition says the two sentences of §9 and nothing anybody typed (M11.3 dec. I).

    Hearing voices cannot be allowed to become a way of saying arbitrary things out loud,
    and over the network, without a capability. What leaves the machine during an audition is a
    literal that is in the repository and in nobody's private context — and the shape that keeps
    that true is not a comment but an absence: **no function on the audition path takes text.**

    Reported: a parameter that would carry words. The audition chooses a voice and a model, which
    are names, and never a sentence.
    """
    rule = "the-audition-speaks-only-the-repositorys-words"
    path = pkg_root / AUDITION_MODULE
    if not path.is_file():
        return []
    name = module_name(path, pkg_root)
    tree = parsed(path)
    found: list[Violation] = []
    for node in walked(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        arguments = node.args
        every = [
            *arguments.posonlyargs,
            *arguments.args,
            *arguments.kwonlyargs,
            arguments.vararg,
            arguments.kwarg,
        ]
        found.extend(
            Violation(rule, name, argument.arg, argument.lineno)
            for argument in every
            if argument is not None and argument.arg in AUDITION_TEXT_PARAMETERS
        )
    return found


def check_a_refresh_touches_only_what_is_declared(pkg_root: Path) -> list[Violation]:
    """Rule 44: the row a re-registration writes names no field the heartbeat owns (M6.1b dec. H).

    ``ensure_local`` stopped being "register it once" in M6.1b: it reads the row, compares the
    declared half against what this process declares, and writes when they differ (ADR 0035 §2).
    What it must never rewrite is the other half — ``availability``, ``last_seen_at``, ``status``,
    ``current_workload`` — because those say what was *observed* of the node, and a start-up that
    reset them would make the node unavailable until the next heartbeat: an update whose only
    purpose is to keep the node usable would be the thing that stops it being used.

    Reported, in the module that builds the reconciled row: any of the names of
    :data:`OBSERVED_FIELDS` or :data:`NOT_DECLARED_FIELDS`, however it is written — a payload key,
    an attribute, a keyword, a bare name — and any mention of
    :func:`~ela.devices.local.local_device`, which builds a birth and would reset the observed half
    at once. That call is the shortest way to write this function and the reason the rule exists.

    **Extended by M12.1** (ADR 0037 §10, §16). The rule's name says "a refresh touches only what is
    declared", but it forbade only the observed half. With the imposed half and the identity, what
    is not declared grew — ``network`` and ``power_source`` joined the observed half, and
    ``privacy``, ``revoked_at`` and ``revision`` are nobody's to restate — and the builder of the
    declared half became the road of a remote announcement too. The extension entered with the
    commit that took ``network`` and ``privacy`` out of ``DECLARED_FIELDS``: before it, the rule
    would have been born red, and a rule born red defends nothing.
    """
    rule = "a-refresh-touches-only-what-is-declared"
    path = pkg_root / REFRESH_MODULE
    if not path.is_file():
        return []
    name = module_name(path, pkg_root)
    found: list[Violation] = []
    for node in walked(parsed(path)):
        named = _names_what_is_not_declared(node)
        if named is not None:
            found.append(Violation(rule, name, named, node.lineno))
    return found


def _names_what_is_not_declared(node: ast.AST) -> str | None:
    """How ``node`` reaches a field no node declares, or ``None`` if it does not."""
    forbidden = OBSERVED_FIELDS | NOT_DECLARED_FIELDS
    if isinstance(node, ast.Constant) and node.value in forbidden:
        return str(node.value)
    if isinstance(node, ast.Attribute) and node.attr in forbidden:
        return node.attr
    if isinstance(node, ast.keyword) and node.arg in forbidden:
        return node.arg
    if isinstance(node, ast.Name) and node.id in forbidden | {BIRTH_CONSTRUCTOR}:
        return node.id
    return None


def check_adapter_names_no_state(pkg_root: Path) -> list[Violation]:
    """Rule 34: the perception adapter never names a domain state (ADR 0028 §1).

    The coverage gate covers what can be run on a runner, and no runner has a webcam. The
    adapter's exemption is therefore paid for structurally: it hands over primitives — an ``int``
    for an ``AVAuthorizationStatus``, ``None`` for "not read" — and :func:`ela.perception.interpret`
    decides what they mean, inside the package the gate does cover.

    Since M12.3c the same holds for the power source: the readers hand over words, and
    :mod:`ela.devices.local` decides whether they mean ``AC``.

    Reported as an *import* and as a *name*: a module that never imports ``SensorState`` cannot
    build one, and one that mentions it by attribute is reaching for the same words the long way.
    """
    rule = "machine-adapter-decides-nothing"
    found = _violations(
        rule,
        _source_files(pkg_root / MACHINE_ADAPTER_DIR),
        pkg_root,
        lambda imported: imported.rpartition(".")[2] in PERCEPTION_VOCABULARY,
    )
    for path in _source_files(pkg_root / MACHINE_ADAPTER_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, node.attr, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Attribute) and node.attr in PERCEPTION_VOCABULARY
        )
    return found


def check_content_stays_on_the_machine(pkg_root: Path) -> list[Violation]:
    """Rule 35: nothing that holds the user's content can send it anywhere (ADR 0029 §12).

    M10.2's whole promise is that the image does not leave this machine: no OCR, no provider, no
    network. A promise like that is worth what the thing that holds it is worth, so it is held by
    the shape of the code — :mod:`ela.tools.screen` and :mod:`ela.tools.captures` do not name a
    router, a provider registry or an HTTP client, by import or by attribute.

    Not a rule about tools in general: ``ela.tools.model`` names the router on purpose and must.
    It is a rule about the modules that have the user's content in their hands.

    M10.3 reopened it, examined it and **confirmed** it: nothing goes out. M11.1 extended it in a
    direction the old name did not describe — :data:`VOICE_MODULES`, which hold **what ELA says**,
    and whose words come from the same places the capture's text does. The subjects are separate
    constants on purpose: M11.3 had to be able to open the voice's half without opening the
    screen's, and one list would have made that a single careless edit.

    **Named ``capture-stays-on-the-machine`` until M11.2**, which is where a fourth kind of the
    user's content — what ELA *hears* — made the word "capture" plainly wrong instead of merely
    narrow. The ADRs that gave it the old name keep it; :data:`RENAMED_RULES` is how they still
    resolve. :data:`LISTENING_MODULES` is the third subject, separate for the reason the second
    one is.
    """
    rule = "content-stays-on-the-machine"
    paths = [
        pkg_root / relative for relative in (*CAPTURE_MODULES, *VOICE_MODULES, *LISTENING_MODULES)
    ]
    found = _violations(
        rule,
        [path for path in paths if path.is_file()],
        pkg_root,
        lambda imported: imported.rpartition(".")[2] in CAPTURE_FORBIDDEN,
    )
    for path in paths:
        if not path.is_file():
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, node.attr, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Attribute) and node.attr in CAPTURE_FORBIDDEN
        )
    return found


PLATFORM_WORDS = frozenset(
    {
        "platform",  # ``platform.system()``, ``sys.platform``, ``platform.machine()``
        "uname",
        "darwin",
        "linux",
        "windows",
        "macos",
        "win32",
        "cygwin",
        "posix",
        "nt",
    }
)
"""The words that make a condition a question about *which machine this is* (ADR 0031).

Matched as whole identifiers and whole string constants, never as substrings: ``nt`` is a word in
``os.name != "nt"`` and a coincidence in ``count``. ``os.name`` needs no entry of its own — the
value it is compared against is always one of these.
"""


def _condition_words(test: ast.expr) -> set[str]:
    """Every identifier, attribute name and string constant in a condition, lowercased."""
    words: set[str] = set()
    for node in ast.walk(test):
        if isinstance(node, ast.Name):
            words.add(node.id.lower())
        elif isinstance(node, ast.Attribute):
            words.add(node.attr.lower())
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            words.add(node.value.lower())
    return words


def check_platform_choice_is_a_statement(pkg_root: Path) -> list[Violation]:
    """Rule 37: a choice made on which machine this is is an ``if``, never ``X if p else Y``.

    This is a rule about the *measuring instrument*, and it is why it is worth a rule. The
    ``cov-critical`` gate at 100% branch is what proves that no decision goes unproved — but the
    side a conditional **expression** does not take costs it nothing: no missing line and no
    missing arc, because a ternary is a single statement (measured, ADR 0031 §1). So a platform
    choice written as an expression is invisible exactly where the invisibility is dangerous, and
    the only trace it leaves surfaces one frame lower, in whatever pure function the arm that did
    not run would have called — a line that has nothing to do with the platform, in another
    package, on the other runner. That is how ``ela.tools.settings.ocr_timeout`` came to be the
    single uncovered line of a green macOS build (M10.3).

    Written as a statement, the same choice becomes two arcs the gate measures and refuses to
    leave unproved, so the test that names the other system stops being optional.

    Scoped to all of ``src/ela`` and not to the composition root: the root is where the choice
    belongs today (rule 27), and this rule is what the *next* one — a Windows node in Fase 12 —
    runs into wherever it is written.
    """
    rule = "platform-choice-is-a-statement"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, ast.unparse(node.test), node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.IfExp) and _condition_words(node.test) & PLATFORM_WORDS
        )
    return found


def _named(path: Path) -> set[str]:
    """Every name and attribute a module mentions, however it reached for it."""
    tree = parsed(path)
    found: set[str] = set()
    for node in walked(tree):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.alias):
            found.add(node.asname or node.name.rpartition(".")[2])
    return found


def _writes_through_self(func: ast.expr) -> bool:
    """``self.<something>.<writing member>`` — the one shape in which a composer could write."""
    return (
        isinstance(func, ast.Attribute)
        and func.attr in CONTEXT_WRITE_MEMBERS
        and isinstance(func.value, ast.Attribute)
        and isinstance(func.value.value, ast.Name)
        and func.value.value.id == "self"
    )


def check_context_writes_nothing(pkg_root: Path) -> list[Violation]:
    """Rule 38: the Context Core reads, and calls nothing that writes (ADR 0032 §6).

    The rule that makes the content/state line automatic instead of case-by-case: everything
    that costs a ``PermissionDecision`` is out by construction, because a composer that cannot
    reach the Guardian cannot ask it for one and a composer that cannot call a writing member
    cannot change anything it was handed.

    Reads **calls**, where contract 14 reads imports. A port comes through a constructor, so
    ``self._repository.save(...)`` names no module and would pass every import contract there is.
    """
    rule = "context-writes-nothing"
    found: list[Violation] = []
    for path in _source_files(pkg_root / CONTEXT_DIR):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        found.extend(
            Violation(rule, name, node.func.attr, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call) and _writes_through_self(node.func)
        )
    return found


def check_context_is_not_recorded(pkg_root: Path) -> list[Violation]:
    """Rule 39: whatever names a snapshot names no audit event and no provider request.

    Symmetric on purpose, and per module rather than per package: the day somebody writes the
    line that puts the context into a prompt, that line is in a module that already holds the
    snapshot, and this is what it meets. ADR 0032 §7 says what has to happen before the door
    reopens — the four questions of §57, answered, not the four questions of §57, remembered.
    """
    rule = "context-is-not-recorded"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        named = _named(path)
        if CONTEXT_SNAPSHOT not in named:
            continue
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, forbidden, 0)
            for forbidden in sorted(named & CONTEXT_NOT_RECORDED)
        )
    return found


def check_a_nodes_secret_crosses_no_readable_boundary(pkg_root: Path) -> list[Violation]:
    """Rule 46: a node's secret enters no audit event, no wire shape, and not the entity (M12.1).

    The shape of rule 23, for a value worse than an argument: an argument is the user's content,
    and a node's secret is the key to speaking to ELA as a machine the user trusted. Whoever reads
    the audit, a response of the API, or a ``Device`` must not be able to read it — and the audit
    is the worst of the three, because it is append-only: a secret written there is written for
    ever, and revoking the node would not unwrite it.

    Reported, for any of :data:`NODE_SECRET_NAMES` as a name, an attribute, a keyword or a string:
    anywhere inside an ``AuditEvent(...)`` call in the package; anywhere in ``api/schemas.py`` —
    where :data:`WIRE_SECRET_NAMES`, the names the wire gives them, count too; and as a field of
    ``Device`` in ``domain.py``. **One door**, :data:`ONCE_SECRET_SHAPES`: the two answers that hand
    a node its code and its secret, once (ADR 0037 §5), opened by the commit that wrote them — and
    only for the wire names, so a hash on either is still reported.
    """
    rule = "a-nodes-secret-crosses-no-readable-boundary"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for call in walked(tree):
            if not (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Name)
                and call.func.id == AUDIT_EVENT
            ):
                continue
            found.extend(
                Violation(rule, name, named, node.lineno)
                for node in ast.walk(call)
                if (named := _names_a_node_secret(node)) is not None
            )
    shapes = pkg_root / WIRE_SHAPES
    if shapes.is_file():
        tree = parsed(shapes)
        handed_out = {
            id(node)
            for shape in walked(tree)
            if isinstance(shape, ast.ClassDef) and shape.name in ONCE_SECRET_SHAPES
            for node in ast.walk(shape)
        }
        found.extend(
            Violation(rule, module_name(shapes, pkg_root), named, node.lineno)
            for node in walked(tree)
            if (
                named := _names_a_node_secret(node)
                or (None if id(node) in handed_out else _names_a_wire_secret(node))
            )
            is not None
        )
    entities = pkg_root / ENTITIES_FILE
    if not entities.is_file():
        return found
    for entity in walked(parsed(entities)):
        if isinstance(entity, ast.ClassDef) and entity.name == DEVICE_ENTITY:
            found.extend(
                Violation(rule, module_name(entities, pkg_root), field.target.id, field.lineno)
                for field in entity.body
                if isinstance(field, ast.AnnAssign)
                and isinstance(field.target, ast.Name)
                and field.target.id in NODE_SECRET_NAMES
            )
    return found


def _names_a_wire_secret(node: ast.AST) -> str | None:
    """How ``node`` names a secret by its name on the wire (:data:`WIRE_SECRET_NAMES`)."""
    if isinstance(node, ast.Name) and node.id in WIRE_SECRET_NAMES:
        return node.id
    if isinstance(node, ast.Attribute) and node.attr in WIRE_SECRET_NAMES:
        return node.attr
    if isinstance(node, ast.keyword) and node.arg in WIRE_SECRET_NAMES:
        return node.arg
    if isinstance(node, ast.Constant) and node.value in WIRE_SECRET_NAMES:
        return str(node.value)
    return None


def check_identity_resolved_in_one_place(pkg_root: Path) -> list[Violation]:
    """Rule 47: no module of ``ela.api`` but the middleware reads the ``Authorization`` header.

    M12.1 (D10, D12): the middleware of ``api/security.py`` recognises three identities — the
    Core's token, a node's secret, an enrollment code on its own route — and hands the identity it
    resolved to the route. A route that read the header itself would be a second place where
    *who is calling* is decided, and the second place is the one that forgets the revocation.

    Reported: the header's name, as a string in any case, in every module under ``api/`` except
    the middleware. Silent on today's tree, where the middleware is the only reader
    (``api/security.py``), and asserted silent: the rule is written before the routes that will
    want to know who called (ADR 0030 §15).

    **Extended in M12.5** (dec. C.1): a browser cannot send a header, so a browser's credential
    arrives in a cookie. Its name is reported the same way, and for the same reason — one place
    decides who is calling — with one addition: the middleware is also the only module that
    *writes* it, so the ``Set-Cookie`` that hands out the credential and the one that clears it
    are composed where the credential is understood.

    **Derived in M17.2** (dec. C.2): the names come from :func:`cookie_names`, which reads the
    table of surfaces of the middleware itself. A second surface is walked the day it is written,
    and nobody has to remember a literal.
    """
    rule = "identity-resolved-in-one-place"
    cookies = cookie_names(pkg_root)
    found: list[Violation] = []
    for path in sorted((pkg_root / API_DIR).rglob("*.py")):
        if path == pkg_root / SECURITY_MODULE:
            continue
        tree = parsed(path)
        found.extend(
            Violation(rule, module_name(path, pkg_root), named, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and (named := _names_an_identity(node.value, cookies)) is not None
        )
    return found


def cookie_names(pkg_root: Path) -> set[str]:
    """Every cookie that carries an identity, read from the table of surfaces (M17.2 dec. C.2).

    The middleware declares one ``Surface(...)`` per browser ELA serves, and the ``cookie=`` of
    each is the name this rule forbids everywhere else. Read statically — the rules never import
    ``ela``, because their negative cases run on a synthetic tree — and through the module's own
    string constants, which is how the table is written.

    An **empty** answer would leave the rule watching the header alone:
    ``tests/architecture/test_layers.py`` asserts it is not.
    """
    path = pkg_root / SECURITY_MODULE
    if not path.is_file():
        return set()
    tree = parsed(path)
    constants = {
        target.id: node.value.value
        for node in walked(tree)
        if isinstance(node, ast.Assign | ast.AnnAssign)
        for target in ([node.target] if isinstance(node, ast.AnnAssign) else node.targets)
        if isinstance(target, ast.Name)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    found = set()
    for node in walked(tree):
        if not isinstance(node, ast.Call) or _call_name(node.func) != SURFACE_CLASS:
            continue
        for keyword in node.keywords:
            if keyword.arg != COOKIE_FIELD:
                continue
            if isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str):
                found.add(keyword.value.value)
            elif isinstance(keyword.value, ast.Name) and keyword.value.id in constants:
                found.add(constants[keyword.value.id])
    return found


def _names_an_identity(value: str, cookies: set[str]) -> str | None:
    """The header or a cookie that carries an identity, or ``None`` (rule 47, M12.1 and M12.5)."""
    if value.lower() == AUTHORIZATION_HEADER:
        return AUTHORIZATION_HEADER
    return value if value in cookies else None


def check_the_bell_rings_a_method(pkg_root: Path) -> list[Violation]:
    """Rule 56: one caller per voice of the bell, and no voice takes a string (M12.5 dec. E).

    The vocabulary of the bell is not an enum but **a method per voice**: an enum with one member
    invites a second voice with no writer, a method obliges every future event to arrive with its
    own caller and its own decision (the review of 2026-09-19). This rule is what makes that shape
    hold — the voices are read from the port, so a second one is walked the day it is written.

    Two things are reported:

    * a call ``<x>.<voice>(...)`` outside the module :data:`BELL_CALLERS` names for that voice. A
      second place that rang would be a second decision about when ELA disturbs the user, taken
      where nobody decided it. The definitions — in ``ports.py``, in the adapter,
      in the fake — are ``def``s, not calls, and are not reported (the heuristic of rules 16, 17
      and 19);
    * a parameter of a voice annotated :data:`FORBIDDEN_VOICE_PARAMETER`. The one thing a bell
      must never carry is a sentence of the user's, and a port that took a ``str`` would make that
      a matter of who is writing the call.

    Silent on a tree with no such port, and written with it (ADR 0030 §15).
    """
    rule = "the-bell-rings-a-method"
    ports = pkg_root / PORTS_FILE
    if not ports.is_file():
        return []
    voices: dict[str, ast.AsyncFunctionDef] = {}
    for node in walked(parsed(ports)):
        if isinstance(node, ast.ClassDef) and node.name == BELL_PORT:
            voices = {
                member.name: member
                for member in node.body
                if isinstance(member, ast.AsyncFunctionDef)
            }
    if not voices:
        return []
    name = module_name(ports, pkg_root)
    found = [
        Violation(rule, name, f"{voice}({argument.arg}: {FORBIDDEN_VOICE_PARAMETER})", node.lineno)
        for voice, node in voices.items()
        for argument in node.args.args
        if isinstance(argument.annotation, ast.Name)
        and argument.annotation.id == FORBIDDEN_VOICE_PARAMETER
    ]
    for path in _source_files(pkg_root):
        where = path.relative_to(pkg_root)
        if where == PORTS_FILE:
            continue
        tree = parsed(path)
        found.extend(
            Violation(rule, module_name(path, pkg_root), f".{node.func.attr}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in voices
            and (node.func.attr, where) not in BELL_CALLERS
        )
    return found


def check_one_composer_for_a_page(pkg_root: Path) -> list[Violation]:
    """Rule 57: every HTML answer of ``ela.api`` is composed in one module (M12.5 dec. D).

    «Niente JavaScript» is defended twice, and deliberately not by the same defence twice: the
    templates carry no script, and a ``Content-Security-Policy`` forbids one anyway — so a value
    that one day escaped the escaping would be refused by the browser instead of run by it. The
    second half is only as true as the number of places that build a page, and this rule is that
    number: one.

    Reported, in every module under ``api/`` but the composer: the name :data:`HTML_RESPONSE`,
    however it is written — an import, a call, an attribute — and the string
    :data:`HTML_MEDIA_TYPE`, which is the other way to say the same thing.
    """
    rule = "one-composer-for-a-page"
    found: list[Violation] = []
    for path in sorted((pkg_root / API_DIR).rglob("*.py")):
        if path == pkg_root / HTML_COMPOSER:
            continue
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if _names_the_html_response(node):
                found.append(Violation(rule, name, HTML_RESPONSE, getattr(node, "lineno", 0)))
            elif (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and HTML_MEDIA_TYPE in node.value
            ):
                found.append(Violation(rule, name, HTML_MEDIA_TYPE, node.lineno))
    return found


def _names_the_html_response(node: ast.AST) -> bool:
    """``HTMLResponse``, however it is written: imported, called, or reached as an attribute."""
    if isinstance(node, ast.alias):
        return node.name == HTML_RESPONSE
    if isinstance(node, ast.Name):
        return node.id == HTML_RESPONSE
    return isinstance(node, ast.Attribute) and node.attr == HTML_RESPONSE


def page_modules(pkg_root: Path) -> list[Path]:
    """The modules of ``api/`` that serve pages: a router **and** the composer (M17.2 dec. C.1).

    Derived and not listed, and with no name to skip: a route module declares a router and
    composes nothing; the composer composes and serves nothing — it neither imports itself nor
    builds a router; the middleware composes its two refusals and declares no router,
    and it is the one module that must read the world to answer «who is calling» (rule 47). What
    is left is exactly the pages of the surfaces — today ``api/companion.py`` and
    ``api/console.py``, tomorrow whatever a third surface is called.

    An **empty** answer here would make rule 55 pass for ever: ``tests/architecture/test_layers.py``
    asserts it is not, which is the alarm dec. C asks for.
    """
    found = []
    for path in sorted((pkg_root / API_DIR).rglob("*.py")):
        tree = parsed(path)
        if _names_the_composer(tree) and _declares_a_router(tree):
            found.append(path)
    return found


def _names_the_composer(tree: ast.AST) -> bool:
    """Whether this module imports the one module that builds a page (:data:`HTML_COMPOSER`)."""
    for node in walked(tree):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            if node.module.endswith(f".{API_DIR}") and any(
                alias.name == COMPOSER_MODULE for alias in node.names
            ):
                return True
            if node.module.endswith(f".{API_DIR}.{COMPOSER_MODULE}"):
                return True
    return False


def _declares_a_router(tree: ast.AST) -> bool:
    """Whether this module builds an ``APIRouter``: what makes it serve, and not only compose."""
    return any(
        isinstance(node, ast.Call) and _call_name(node.func) == ROUTER_CLASS
        for node in walked(tree)
    )


def _call_name(func: ast.expr) -> str | None:
    """What is being called, by its last name: ``APIRouter(...)`` or ``x.APIRouter(...)``."""
    if isinstance(func, ast.Name):
        return func.id
    return func.attr if isinstance(func, ast.Attribute) else None


def check_pages_read_the_routes(pkg_root: Path) -> list[Violation]:
    """Rule 55: a surface's pages call the routes and reach nothing through ``Ela`` (M12.5).

    Dec. D chose to let ``ela.api`` itself serve the pages — the browser is the client — and that
    is only «client dell'API come la CLI» if a page is *another representation of the same routes*.
    What would quietly make it a second ELA is a page reading a store, the catalogue or the
    executor off the composed world and deciding for itself: the same defect rule 28 exists for,
    one layer in.

    Reported: any attribute read on the name :data:`COMPOSED_WORLD` inside any module of
    :func:`page_modules`. Passing ``ela`` on to a route function is a *name*, not an attribute,
    and is not reported — that is exactly how a route is called. No exemption: a page that needs a
    fact the routes do not give is a route that needs a field.

    Written before the module it defends, and silent on a tree without it (ADR 0030 §15).
    """
    rule = "pages-read-the-routes"
    found = []
    for path in page_modules(pkg_root):
        tree = parsed(path)
        name = module_name(path, pkg_root)
        found.extend(
            Violation(rule, name, f"{COMPOSED_WORLD}.{node.attr}", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == COMPOSED_WORLD
        )
    return found


def check_assignment_port_readers(pkg_root: Path) -> list[Violation]:
    """Rule 48: no module imports ``AssignmentStore``; the assignments are reached through the
    service that derives their expiry (M12.2, ADR 0038).

    The port returns the row as it is written, and an ``OFFERED`` row may have expired an hour ago:
    the reading that counts is the service's, which says what the row is *now* (ADR 0016 §3,
    applied to a second deadline). And every expiry the service sets is preceded by a heartbeat of
    the task, which is what keeps ``recover()`` from failing a task whose work is still out (dec.
    G) — a route that wrote the row through the port would set an expiry with no sign of life in
    front of it. The mirror of rule 21. The service of :data:`ASSIGNMENT_PORT_READERS` is the one
    module that names it.
    """
    files = (
        path
        for path in _source_files(pkg_root)
        if module_name(path, pkg_root) not in ASSIGNMENT_PORT_READERS
    )
    return _violations(
        "assignments-reached-only-through-the-service",
        files,
        pkg_root,
        lambda imported: _is_within(imported, ASSIGNMENT_PORT),
    )


def _builds(callee: ast.expr, model: str) -> str | None:
    """How a call builds ``model`` — the class called, or a constructor pydantic gives it."""
    if _is_named(callee, model):
        return f"{model}(...)"
    if (
        isinstance(callee, ast.Attribute)
        and callee.attr in MODEL_CONSTRUCTORS
        and _is_named(callee.value, model)
    ):
        return f"{model}.{callee.attr}(...)"
    return None


def check_assignment_builders(pkg_root: Path) -> list[Violation]:
    """Rule 49: nobody builds an ``Assignment`` but the service that assigns (M12.2, ADR 0038).

    An assignment names the node the work goes to and carries a ``PermissionDecision`` — a bearer
    title (ADR 0011 §9). The service builds it after ``ensure_placed`` and after checking that the
    decision is ``ALLOWED``, about that step and not expired; a module that built one by hand
    would hand work to a node nobody placed, under a decision nobody checked. The mirror of rule
    30 (ADR 0026 §5).

    Reported: a call of the class, and a call of the constructors pydantic gives it
    (``model_validate``, ``model_validate_json``, ``model_construct``), in every module but the
    builders of :data:`ASSIGNMENT_BUILDERS`. The rule was written before the class (ADR 0030 §15),
    and each builder opens its door in the commit that writes it: the mapper that reads a row back,
    then the service.
    """
    rule = "assignments-built-only-by-the-assigner"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in ASSIGNMENT_BUILDERS:
            continue
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.Call) and (built := _builds(node.func, ASSIGNMENT_MODEL)):
                found.append(Violation(rule, module_name(path, pkg_root), built, node.lineno))
    return found


def check_release_step_callers(pkg_root: Path) -> list[Violation]:
    """Rule 50: ``release_step`` has one caller, the service of the assignments (M12.2, ADR 0038).

    RUNNING → PENDING puts a step back in play, and it is safe only for a step nobody can have
    run: no STARTED record, no outcome in the store (M12.1, D14). The engine does not know the
    tools or the results, so it cannot tell; the guard lives in the caller, and so the caller is
    one. The mirror of rule 10 (ADR 0008 §12). The one caller is :data:`RELEASE_CALLERS`, the
    service of the assignments, and the engine that defines the operation does not call it.
    """
    rule = "release-step-has-one-caller"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        if path.relative_to(pkg_root) in RELEASE_CALLERS:
            continue
        tree = parsed(path)
        found.extend(
            Violation(rule, module_name(path, pkg_root), f".{RELEASE_METHOD}(", node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call) and _is_named(node.func, RELEASE_METHOD)
        )
    return found


def check_a_work_order_goes_only_to_its_node(pkg_root: Path) -> list[Violation]:
    """Rule 51: the order is composed in one place, and that place cannot send it anywhere.

    M12.2 (dec. N; §57, «quale nodo»): the order that goes to a node carries the arguments of a
    step — the user's content — and its one way out is the answer to the request of the node the
    assignment names. Two halves, because an AST cannot compare two ids:

    * **built in one place**: outside the composer of ``api/nodes.py`` no module builds the order
      (``WorkOrderOut``, by the call or by a constructor pydantic gives it);
    * **with no way out but the answer**: the module that composes it imports no network client
      (``httpx``, ``urllib.request``, ``http.client``, ``socket``).

    The runtime half — the composer refuses an identity that is not the assignment's — is
    criterion 21, a test of ``api/nodes.py``. The composer exists since the commit of the work
    routes, so the exemption is justified by the tree itself rather than by its allowed case.

    ***Since 2026-12-11*** (M13.11, S4; ADR 0082; point 9): **the order carries two keys more**,
    ``leaves`` and ``place``, both composed here and nowhere else. ``place`` is what a node itself
    said of a page it holds, and it goes back only to the node that holds it: the composer has it
    from the take, which gives it only to the machine the room holds the page on — the runtime half
    is ``test_the_take_lets_the_tenure_go_and_hands_the_place`` (``tests/executive/test_pages.py``),
    and the closed world of the keys is ``tests/api/test_nodes_work.py``.
    """
    rule = "a-work-order-goes-only-to-its-node"
    found: list[Violation] = []
    for path in _source_files(pkg_root):
        tree = parsed(path)
        built = [
            (description, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and (description := _builds(node.func, WORK_ORDER_MODEL)) is not None
        ]
        if not built:
            continue
        name = module_name(path, pkg_root)
        if path.relative_to(pkg_root) != WORK_ORDER_COMPOSER:
            found.extend(Violation(rule, name, description, line) for description, line in built)
            continue
        found.extend(
            Violation(rule, name, imported, line)
            for imported, line in imported_modules(path, pkg_root)
            if any(_is_within(imported, client) for client in NETWORK_CLIENTS)
        )
    return found


def check_results_are_minted_by_the_core(pkg_root: Path) -> list[Violation]:
    """Rule 52: no module of ``ela.api`` builds an ``ExecutionResult``.

    M12.2 (dec. B; M12.1, D1, D7): a node does not deliver a result, it delivers an envelope, and
    the Core rebuilds the result from it — the id derived from the assignment, the time from the
    Core's clock, the decision and the grant stamped from the assignment. ``TOOL_EXECUTED`` takes
    its instant from the result (``executor.py``), so a result built by a route from the envelope
    would put the node's clock into the order of the chain of §32. The entity is minted by the
    executor; ``ela.api`` holds only the envelope. Silent on today's tree.
    """
    rule = "results-are-minted-by-the-core"
    found: list[Violation] = []
    for path in sorted((pkg_root / API_DIR).rglob("*.py")):
        tree = parsed(path)
        found.extend(
            Violation(rule, module_name(path, pkg_root), built, node.lineno)
            for node in walked(tree)
            if isinstance(node, ast.Call)
            and (built := _builds(node.func, RESULT_MODEL)) is not None
        )
    return found


def check_a_node_mints_no_deadline(pkg_root: Path) -> list[Violation]:
    """Rule 53: no module of ``ela.node`` builds a deadline (M12.3, criterion 6; ADR 0039 §5).

    **The time is the Core's** (M12.1 D6, D14). A node asks for more of it and is told; it never
    decides when its own work dies, because the Core is the only place that can know whether a
    piece of work may be replaced or has to be closed ``interrupted``, and that judgement rests on
    a clock nobody else shares. A node that computed its own expiry would be a second opinion about
    when something is over — and the two would disagree exactly when it matters, on a slow network.

    So: no ``timedelta(...)`` and no ``expires_at=`` anywhere under ``ela.node``. Reading the value
    the order carries is untouched, and that is the whole difference — one is being told, the other
    is deciding. Without this rule "the Core decides the time" stays a sentence in a document; the
    node's cycle does read a deadline, twice, and nothing but this would notice the day one of
    those readings became an arithmetic.

    ***Revised on 2026-12-11*** (M13.11, S4; ADR 0082; point 15): **the node keeps one end, that of
    a page it holds between two steps — named by the Core as a duration, ``ends_in``; it does not
    build it.** The check is the same, and it reads **the room of the node** too
    (:data:`NODE_ROOM_CLASS` of :data:`NODE_ROOM_MODULE`), which is the node's code living in its
    composition. Where the node compares the time with that end is named, in a closed world, by
    ``tests/architecture/test_the_node_keeps_one_end.py``.
    """
    rule = "a-node-mints-no-deadline"
    found: list[Violation] = []
    looked: list[tuple[Path, ast.AST]] = [
        (path, parsed(path)) for path in sorted((pkg_root / NODE_DIR).rglob("*.py"))
    ]
    room = pkg_root / NODE_ROOM_MODULE
    if room.is_file():
        looked.extend(
            (room, node)
            for node in parsed(room).body
            if isinstance(node, ast.ClassDef) and node.name == NODE_ROOM_CLASS
        )
    for path, tree in looked:
        name = module_name(path, pkg_root)
        for node in walked(tree):
            if isinstance(node, ast.Call):
                called = node.func
                if isinstance(called, ast.Name) and called.id in DEADLINE_BUILDERS:
                    found.append(Violation(rule, name, f"{called.id}(", node.lineno))
                elif isinstance(called, ast.Attribute) and called.attr in DEADLINE_BUILDERS:
                    found.append(Violation(rule, name, f"{called.attr}(", node.lineno))
                found.extend(
                    Violation(rule, name, f"{DEADLINE_FIELD}=", node.lineno)
                    for word in node.keywords
                    if word.arg == DEADLINE_FIELD
                )
    return found


def check_a_node_does_not_ask_which_machine_it_is(pkg_root: Path) -> list[Violation]:
    """Rule 54: no module of ``ela.node`` asks the machine which machine it is (M12.4 dec. A).

    ADR 0039 §1 wrote it in prose — «un modulo per sistema dietro una porta, mai un ``if
    platform.system()`` dentro il ciclo» — and M12.4 found that the platform decides **three**
    things about a node, not one: its voice, what it declares, and how its secret is written. All
    three are chosen by the composition, naming the system (ADR 0031 §3), and handed to the node
    already chosen; a node that asked again would be a second place where the choice is made, and
    the one no test that names a system could reach.

    So: under ``ela.node``, no import of ``platform``, no ``sys.platform``, ``os.name`` or
    ``sys.version_info``, and no ``getattr`` or ``hasattr`` whose first argument is the module
    ``os`` — the shape "does ``os`` have ``fchmod``", which is how the question is really asked, and
    which the secret's writer asked until dec. B. **Born without exemptions.**

    **Its limit, written**: a ``try: os.fchmod(...) except AttributeError`` asks the same question
    and is not seen, and a detector that saw it would read every ``except AttributeError`` of the
    package; nor are ``os`` or ``sys`` imported under another name.
    """
    rule = "a-node-does-not-ask-which-machine-it-is"
    files = list(_source_files(pkg_root / NODE_DIR))
    found = _violations(
        rule,
        iter(files),
        pkg_root,
        lambda imported: any(_is_within(imported, asked) for asked in MACHINE_QUESTIONS),
    )
    for path in files:
        name = module_name(path, pkg_root)
        tree = parsed(path)
        for node in walked(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                read = f"{node.value.id}.{node.attr}"
                if read in MACHINE_QUESTIONS:
                    found.append(Violation(rule, name, read, node.lineno))
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in MACHINE_PROBES
                and node.args
                and isinstance(node.args[0], ast.Name)
                and node.args[0].id == PROBED_MODULE
            ):
                found.append(Violation(rule, name, f"{node.func.id}({PROBED_MODULE}", node.lineno))
    return found


RULES: dict[str, Rule] = {
    "domain": check_domain,
    "ports": check_ports,
    "infra-libraries": check_infra_libraries,
    "core-isolation": check_core_isolation,
    "tools-routing-isolation": check_tools_routing_isolation,
    "state-changes": check_state_changes,
    "testing-isolation": check_testing_isolation,
    "testing-imports": check_testing_imports,
    "orm-separation": check_orm_separation,
    "audit-append-only": check_audit_adapter_append_only,
    "state-machine-callers": check_state_machine_callers,
    "step-event-writers": check_step_event_writers,
    "permissions-imports": check_permissions_imports,
    "decision-builders": check_decision_builders,
    "decide-callers": check_decide_callers,
    "authorization-builders": check_authorization_builders,
    "tool-execute-callers": check_tool_execute_callers,
    "step-completers": check_step_completers,
    "verifier-read-only": check_verifier_read_only,
    "approval-responders": check_approval_responders,
    "device-availability-readers": check_device_availability_readers,
    "device-port-readers": check_device_port_readers,
    "devices-isolation": check_devices_isolation,
    "audit-arguments": check_audit_arguments,
    "anthropic-import-isolation": check_anthropic_isolation,
    "provider-complete-callers": check_provider_complete_callers,
    "concrete-names": check_concrete_names,
    "cli-over-the-api": check_cli_over_the_api,
    "tool-output-readers": check_tool_output_readers,
    "placement-builders": check_placement_builders,
    "constant-time-token": check_constant_time_token,
    "machine-access-in-one-place": check_machine_access,
    "content-stays-on-the-machine": check_content_stays_on_the_machine,
    "perception-children-import-only-stdlib": check_children_are_standalone,
    "perception-reads-no-window-titles": check_no_window_titles,
    "machine-adapter-decides-nothing": check_adapter_names_no_state,
    "platform-choice-is-a-statement": check_platform_choice_is_a_statement,
    "context-writes-nothing": check_context_writes_nothing,
    "context-is-not-recorded": check_context_is_not_recorded,
    "the-voice-writes-no-file": check_the_voice_writes_no_file,
    "the-voice-leaves-no-named-file": check_the_voice_leaves_no_named_file,
    "the-voice-goes-only-where-it-is-declared": check_the_voice_goes_only_where_it_is_declared,
    "the-audition-speaks-only-the-repositorys-words": (
        check_the_audition_speaks_only_the_repositorys_words
    ),
    "a-refresh-touches-only-what-is-declared": check_a_refresh_touches_only_what_is_declared,
    "what-ela-hears-leaves-no-named-file": check_what_ela_hears_leaves_no_named_file,
    "a-nodes-secret-crosses-no-readable-boundary": (
        check_a_nodes_secret_crosses_no_readable_boundary
    ),
    "identity-resolved-in-one-place": check_identity_resolved_in_one_place,
    "assignment-port-readers": check_assignment_port_readers,
    "assignments-built-only-by-the-assigner": check_assignment_builders,
    "release-step-has-one-caller": check_release_step_callers,
    "a-work-order-goes-only-to-its-node": check_a_work_order_goes_only_to_its_node,
    "results-are-minted-by-the-core": check_results_are_minted_by_the_core,
    "a-node-mints-no-deadline": check_a_node_mints_no_deadline,
    "a-node-does-not-ask-which-machine-it-is": check_a_node_does_not_ask_which_machine_it_is,
    "pages-read-the-routes": check_pages_read_the_routes,
    "one-composer-for-a-page": check_one_composer_for_a_page,
    "the-bell-rings-a-method": check_the_bell_rings_a_method,
    "only-the-engine-raises-a-stop": check_only_the_engine_raises_a_stop,
    "a-stop-arrives-per-call": check_a_stop_arrives_per_call,
    "a-tool-that-spends-is-neither-repeated-nor-moved": (
        check_a_tool_that_spends_is_neither_repeated_nor_moved
    ),
    "who-calls-the-model-bounds-the-call": check_who_calls_the_model_bounds_the_call,
    "plans-enter-by-two-doors": check_plans_enter_by_two_doors,
    "the-planner-names-no-device": check_the_planner_names_no_device,
    "the-end-has-one-reader": check_the_end_has_one_reader,
    "who-spends-passes-the-gate": check_who_spends_passes_the_gate,
    "a-policy-is-born-at-its-route": check_a_policy_is_born_at_its_route,
    "the-room-s-word-is-the-room-s": check_the_room_s_word_is_the_room_s,
    "a-secret-is-opened-only-by-an-adapter": check_a_secret_is_opened_only_by_an_adapter,
    "the-profile-s-folder-is-its-adapter-s": check_the_profile_s_folder_is_its_adapter_s,
    "the-gate-looks-and-does-not-redo": check_the_gate_looks_and_does_not_redo,
    "named-reaches-the-tool-only": check_named_reaches_the_tool_only,
    "the-vault-s-program-is-its-adapter-s": check_the_vault_s_program_is_its_adapter_s,
    "a-file-is-given-as-bytes-and-a-download-is-named": (
        check_a_file_is_given_as_bytes_and_a_download_is_named
    ),
    "a-program-is-launched-by-the-terminal": check_a_program_is_launched_by_the_terminal,
    "the-product-calls-itself-ela": check_the_product_calls_itself_ela,
    "a-model-is-born-in-models": check_a_model_is_born_in_models,
    "every-launch-is-named": check_every_launch_is_named,
    "a-fence-is-written-in-one-place": check_a_fence_is_written_in_one_place,
    "question-answered-only-by-the-user": check_questions_answered_only_by_the_user,
    "the-user-s-words-are-said-at-one-door": check_the_user_s_words_are_said_at_one_door,
    "github-is-reached-by-one-adapter": check_github_is_reached_by_one_adapter,
    "what-a-step-says-of-github-is-only-compared": (
        check_what_a_step_says_of_github_is_only_compared
    ),
    "a-call-is-weighed-in-one-place": check_a_call_is_weighed_in_one_place,
    "only-one-function-refuses-a-decision": check_only_one_function_refuses_a_decision,
    "the-memory-has-named-readers": check_the_memory_has_named_readers,
    "the-memory-asks-nobody": check_the_memory_asks_nobody,
    "one-hand-writes-the-memory": check_one_hand_writes_the_memory,
    "the-memory-leaves-no-word-elsewhere": check_the_memory_leaves_no_word_elsewhere,
    "only-the-engine-writes-an-errand": check_only_the_engine_writes_an_errand,
    "ela-learns-through-named-doors": check_ela_learns_through_named_doors,
    "the-memory-tools-reach-a-closed-list": check_the_memory_tools_reach_a_closed_list,
}


RENAMED_RULES: Final[Mapping[str, str]] = {
    # M10.3 (ADR 0030 §15): rule 33's subject stopped being one named file and became a derived
    # set, so its name went to the plural. Held in `tests/docs/test_adr_perception.py` until M11.2
    # moved it here — two alias tables for one purpose is the same defect one floor up.
    "perception-probe-imports-only-stdlib": "perception-children-import-only-stdlib",
    # M11.2: the package the rule guards was renamed in this milestone's first commit, so the
    # mismatch is this milestone's own — one line now rather than a debt somebody inherits.
    "perception-adapter-decides-nothing": "machine-adapter-decides-nothing",
    # M11.2 (dec. A): rule 35 was born holding a screen capture, then took the text of one, then
    # what ELA says, and now what ELA hears. "capture" stopped describing it two milestones ago,
    # and this is the milestone where the mismatch became plain rather than merely wide.
    "capture-stays-on-the-machine": "content-stays-on-the-machine",
}
"""Rules that changed name, old name to new (M11.2 dec. A).

**An ADR is immutable, and keeps naming the rule as it was called when it was written.** ADR 0029
§12 introduced ``capture-stays-on-the-machine``; ADR 0030 §15 and ADR 0033 §7 extended it under
that name. None of those documents may be edited, and two doc tests assert that the name an ADR
prints is a name that is *registered* — so a rename without this table breaks them, and the two
easy ways out are editing an ADR (forbidden) or loosening the tests (removing the defence they
exist to be).

The history of a name is data, not a comment: it lives here, where the tests can resolve through
it, and :func:`current_name` is how they do it.
"""


def current_name(rule: str) -> str:
    """The name ``rule`` goes by today — itself, unless it has been renamed."""
    return RENAMED_RULES.get(rule, rule)


# --------------------------------------------------------------------------------------------
# What each rule reads, and what kind of thing it is (ADR 0027)
# --------------------------------------------------------------------------------------------

#: A door: who is *exempt* from the rule. Restricted, the rule must report at least one
#: violation — otherwise nobody is behind the door and it is an opening the next person will read
#: as a permission already granted (review of M6.2, ADR 0017 §9).
EXEMPTION = "exemption"
#: What the rule *looks for* or *looks at*: a library, a method name, a field, a file. Restricted,
#: it can only make the rule quieter, never louder — so the rule must report nothing.
DETECTOR = "detector"
#: What the rule could not be asked about at all. Not asserted, and the row carries **why** in
#: one word plus the reason in full — so a reader sees a declared exception and not an oversight.
SUBJECT = "subject"
#: There is no way to ask the question: restricting the constant removes the subject of the rule.
INEVITABLE = "inevitable"
#: Restricting it makes the rule raise, or speak about itself. What comes out is an artefact of
#: the restriction, not a signal about a door.
ARTEFACT = "artefact"

#: Restrict the constant as a whole: to a path that exists nowhere, a name nobody has, an empty
#: set, a pattern that matches nothing.
WHOLE = "whole"
#: Restrict one element at a time. The elements are **read from the constant**, never listed
#: here: a value added to an allowlist is covered without anybody remembering to add it twice.
EACH = "each"

_THE_PACKAGE_ITSELF = (
    "the name of the package every rule walks: restricting it does not open or close a door, "
    "it removes the subject"
)


@dataclass(frozen=True)
class Constant:
    """One constant, as one rule reads it.

    ``tests/architecture/test_exemptions.py`` derives the (rule, constant) pairs from the AST of
    this module and requires that they be exactly the rows below — so a constant added to an
    existing rule has to be classified before the suite goes green — and then asserts the two
    opposite properties: an ``EXEMPTION`` restricted makes its rule speak, a ``DETECTOR``
    restricted leaves it silent. Misfiling a live door therefore fails; the shape it could still
    hide in is a ``SUBJECT`` row, and there are three of those.
    """

    rule: str
    name: str
    kind: str
    by: str = WHOLE
    #: The ADR that opened the door, for an ``EXEMPTION``; ``"—"`` when no ADR documents it.
    adr: str = ""
    #: Required for a ``SUBJECT``: ``INEVITABLE`` or ``ARTEFACT``, the reason in one word.
    why: str = ""
    #: Required for a ``SUBJECT``, and for an ``EXEMPTION`` the real tree cannot prove.
    reason: str = ""
    #: The ``violations.ALLOWED`` case that stands in when the real tree is silent. An exemption
    #: is proved by the real tree or by a case named here — never by nothing.
    proof: str = ""


CONSTANTS: tuple[Constant, ...] = (
    # a-nodes-secret-crosses-no-readable-boundary (rule 46, M12.1)
    Constant("a-nodes-secret-crosses-no-readable-boundary", "AUDIT_EVENT", DETECTOR),
    Constant("a-nodes-secret-crosses-no-readable-boundary", "DEVICE_ENTITY", DETECTOR),
    Constant("a-nodes-secret-crosses-no-readable-boundary", "ENTITIES_FILE", DETECTOR),
    Constant("a-nodes-secret-crosses-no-readable-boundary", "NODE_SECRET_NAMES", DETECTOR),
    Constant(
        "a-nodes-secret-crosses-no-readable-boundary",
        "ONCE_SECRET_SHAPES",
        EXEMPTION,
        adr="ADR 0037 §5",
    ),
    Constant(
        "a-nodes-secret-crosses-no-readable-boundary",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant("a-nodes-secret-crosses-no-readable-boundary", "WIRE_SECRET_NAMES", DETECTOR),
    Constant("a-nodes-secret-crosses-no-readable-boundary", "WIRE_SHAPES", DETECTOR),
    # a-refresh-touches-only-what-is-declared (rule 44, M6.1b dec. H)
    Constant("a-refresh-touches-only-what-is-declared", "BIRTH_CONSTRUCTOR", DETECTOR),
    Constant("a-refresh-touches-only-what-is-declared", "NOT_DECLARED_FIELDS", DETECTOR),
    Constant("a-refresh-touches-only-what-is-declared", "OBSERVED_FIELDS", DETECTOR),
    Constant("a-refresh-touches-only-what-is-declared", "REFRESH_MODULE", DETECTOR),
    Constant(
        "a-refresh-touches-only-what-is-declared",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # anthropic-import-isolation
    Constant(
        "anthropic-import-isolation",
        "ANTHROPIC_ADAPTER_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0020 §11",
    ),
    Constant("anthropic-import-isolation", "ANTHROPIC_LIBRARY", DETECTOR),
    Constant(
        "anthropic-import-isolation",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # approval-responders
    Constant(
        "approval-responders",
        "APPROVAL_RESPONDER",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0015 §9; ADR 0023 §12",
    ),
    Constant("approval-responders", "RESPOND_METHOD", DETECTOR),
    Constant(
        "approval-responders", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # audit-append-only
    Constant("audit-append-only", "AUDIT_ADAPTER", DETECTOR),
    Constant("audit-append-only", "MUTATING_NAMES", DETECTOR),
    Constant("audit-append-only", "MUTATING_SQL", DETECTOR),
    Constant(
        "audit-append-only", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # audit-arguments
    Constant("audit-arguments", "ARGUMENTS_NAME", DETECTOR),
    Constant("audit-arguments", "AUDIT_EVENT", DETECTOR),
    Constant(
        "audit-arguments", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # authorization-builders
    Constant(
        "authorization-builders",
        "AUTHORIZATION_BUILDERS_EXEMPT",
        EXEMPTION,
        by=EACH,
        adr="ADR 0012 §7; ADR 0027",
    ),
    Constant("authorization-builders", "AUTHORIZATION_MODEL", DETECTOR),
    Constant(
        "authorization-builders", "AUTHORIZATION_READER", EXEMPTION, by=WHOLE, adr="ADR 0012 §7"
    ),
    Constant("authorization-builders", "AUTHORIZATION_WIDENING_FIELDS", DETECTOR),
    Constant(
        "authorization-builders",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # cli-over-the-api
    Constant(
        "cli-over-the-api",
        "CLI_DIR",
        SUBJECT,
        why=ARTEFACT,
        reason="the package the rule is about, on both sides of it: restricted, every module "
        'becomes "outside the CLI" and the rule reports itself',
    ),
    Constant("cli-over-the-api", "CLI_FORBIDDEN_INTERNAL", DETECTOR),
    Constant("cli-over-the-api", "CLI_PACKAGE", DETECTOR),
    Constant("cli-over-the-api", "CLI_SERVE", EXEMPTION, by=WHOLE, adr="ADR 0024 §7"),
    Constant("cli-over-the-api", "COMPOSED_NAMES", DETECTOR),
    Constant(
        "cli-over-the-api", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # concrete-names
    Constant("concrete-names", "CONCRETE_ALLOWED", EXEMPTION, by=EACH, adr="ADR 0023 §12"),
    Constant("concrete-names", "CORE_FORBIDDEN", DETECTOR),
    Constant("concrete-names", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    # constant-time-token
    Constant(
        "constant-time-token", "CONSTANT_TIME_COMPARE", EXEMPTION, by=WHOLE, adr="ADR 0026 §6"
    ),
    Constant(
        "constant-time-token", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant(
        "constant-time-token",
        "SECURITY_MODULE",
        SUBJECT,
        why=ARTEFACT,
        reason="the one file this rule reads: restricted, the rule has nothing to open and "
        "raises instead of speaking",
    ),
    Constant("constant-time-token", "COMPARED_SECRET_NAMES", DETECTOR),
    Constant("constant-time-token", "NODE_SECRET_NAMES", DETECTOR),
    Constant("constant-time-token", "TOKEN_NAMES", DETECTOR),
    # core-isolation
    Constant("core-isolation", "CORE_FORBIDDEN", DETECTOR),
    Constant("core-isolation", "CORE_PACKAGES", DETECTOR),
    Constant("core-isolation", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    # identity-resolved-in-one-place (rule 47, M12.1)
    Constant("identity-resolved-in-one-place", "API_DIR", DETECTOR),
    Constant("identity-resolved-in-one-place", "AUTHORIZATION_HEADER", DETECTOR),
    Constant("identity-resolved-in-one-place", "COOKIE_FIELD", DETECTOR),
    Constant("identity-resolved-in-one-place", "SURFACE_CLASS", DETECTOR),
    Constant(
        "identity-resolved-in-one-place",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant(
        "identity-resolved-in-one-place", "SECURITY_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0023 §7"
    ),
    # assignment-port-readers (rule 48, M12.2)
    Constant("assignment-port-readers", "ASSIGNMENT_PORT", DETECTOR),
    Constant(
        "assignment-port-readers", "ASSIGNMENT_PORT_READERS", EXEMPTION, by=EACH, adr="ADR 0038"
    ),
    Constant(
        "assignment-port-readers",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # assignments-built-only-by-the-assigner (rule 49, M12.2)
    Constant(
        "assignments-built-only-by-the-assigner",
        "ASSIGNMENT_BUILDERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0038",
    ),
    Constant("assignments-built-only-by-the-assigner", "ASSIGNMENT_MODEL", DETECTOR),
    Constant("assignments-built-only-by-the-assigner", "MODEL_CONSTRUCTORS", DETECTOR),
    Constant(
        "assignments-built-only-by-the-assigner",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # release-step-has-one-caller (rule 50, M12.2)
    Constant("release-step-has-one-caller", "RELEASE_CALLERS", EXEMPTION, by=EACH, adr="ADR 0038"),
    Constant("release-step-has-one-caller", "RELEASE_METHOD", DETECTOR),
    Constant(
        "release-step-has-one-caller",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-work-order-goes-only-to-its-node (rule 51, M12.2)
    Constant("a-work-order-goes-only-to-its-node", "MODEL_CONSTRUCTORS", DETECTOR),
    Constant("a-work-order-goes-only-to-its-node", "NETWORK_CLIENTS", DETECTOR),
    Constant(
        "a-work-order-goes-only-to-its-node",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant(
        "a-work-order-goes-only-to-its-node",
        "WORK_ORDER_COMPOSER",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0038",
    ),
    Constant("a-work-order-goes-only-to-its-node", "WORK_ORDER_MODEL", DETECTOR),
    # results-are-minted-by-the-core (rule 52, M12.2)
    Constant("results-are-minted-by-the-core", "API_DIR", DETECTOR),
    Constant("results-are-minted-by-the-core", "MODEL_CONSTRUCTORS", DETECTOR),
    Constant("results-are-minted-by-the-core", "RESULT_MODEL", DETECTOR),
    Constant(
        "results-are-minted-by-the-core",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # decide-callers
    Constant("decide-callers", "DECIDE_METHOD", DETECTOR),
    Constant("decide-callers", "PERMISSIONS_DIR", EXEMPTION, by=WHOLE, adr="ADR 0011"),
    Constant("decide-callers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    # decision-builders
    Constant(
        "decision-builders", "DECISION_BUILDERS_EXEMPT", EXEMPTION, by=EACH, adr="ADR 0011 §11"
    ),
    Constant("decision-builders", "DECISION_MODEL", DETECTOR),
    Constant("decision-builders", "DENIED_OUTCOME", DETECTOR),
    Constant(
        "decision-builders", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # device-availability-readers
    Constant("device-availability-readers", "AVAILABILITY_FIELD", DETECTOR),
    Constant(
        "device-availability-readers",
        "DEVICES_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0016 §3; ADR 0017 §7",
    ),
    Constant(
        "device-availability-readers", "PERSISTENCE_MAPPERS", EXEMPTION, by=WHOLE, adr="ADR 0016 §3"
    ),
    Constant(
        "device-availability-readers",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # device-port-readers
    Constant(
        "device-port-readers",
        "DEVICE_PORT_ALLOWED",
        EXEMPTION,
        by=EACH,
        adr="ADR 0017 §9; ADR 0027",
    ),
    Constant("device-port-readers", "DEVICE_REGISTRY_PORT", DETECTOR),
    Constant(
        "device-port-readers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # devices-isolation
    Constant("devices-isolation", "DEVICES_DIR", DETECTOR),
    Constant("devices-isolation", "DEVICES_FORBIDDEN", DETECTOR),
    Constant(
        "devices-isolation", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # domain
    Constant("domain", "DOMAIN_ALLOWED_EXTERNAL", EXEMPTION, by=EACH, adr="ADR 0002 §1"),
    Constant("domain", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    Constant("domain", "STDLIB", EXEMPTION, by=WHOLE, adr="ADR 0002 §1"),
    # infra-libraries
    Constant("infra-libraries", "INFRA_LIBRARIES", DETECTOR),
    Constant("infra-libraries", "INFRA_PACKAGES", EXEMPTION, by=EACH, adr="ADR 0002 §3"),
    Constant(
        "infra-libraries", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # orm-separation
    Constant("orm-separation", "DOMAIN_MODULE", DETECTOR),
    Constant("orm-separation", "ORM_PACKAGE", DETECTOR),
    Constant("orm-separation", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    # permissions-imports
    Constant(
        "permissions-imports", "PERMISSIONS_ALLOWED_EXTERNAL", EXEMPTION, by=EACH, adr="ADR 0010"
    ),
    Constant(
        "permissions-imports", "PERMISSIONS_ALLOWED_INTERNAL", EXEMPTION, by=EACH, adr="ADR 0010"
    ),
    Constant("permissions-imports", "PERMISSIONS_DIR", DETECTOR),
    Constant(
        "permissions-imports", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("permissions-imports", "STDLIB", EXEMPTION, by=WHOLE, adr="ADR 0010"),
    # one-composer-for-a-page (rule 57, M12.5 dec. D)
    Constant("one-composer-for-a-page", "API_DIR", DETECTOR),
    Constant("one-composer-for-a-page", "HTML_COMPOSER", EXEMPTION, by=WHOLE, adr="ADR 0043 §5"),
    Constant("one-composer-for-a-page", "HTML_MEDIA_TYPE", DETECTOR),
    Constant("one-composer-for-a-page", "HTML_RESPONSE", DETECTOR),
    Constant(
        "one-composer-for-a-page",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # only-the-engine-raises-a-stop (rule 58, M6.3c)
    Constant("only-the-engine-raises-a-stop", "RAISE_METHOD", DETECTOR),
    Constant("only-the-engine-raises-a-stop", "STOPS_MODULE", DETECTOR),
    Constant(
        "only-the-engine-raises-a-stop", "STOP_OF_A_CALL", EXEMPTION, by=WHOLE, adr="ADR 0054 §3"
    ),
    Constant(
        "only-the-engine-raises-a-stop", "STOP_RAISER", EXEMPTION, by=WHOLE, adr="ADR 0054 §2"
    ),
    Constant("only-the-engine-raises-a-stop", "STOP_SIGNAL_METHOD", DETECTOR),
    Constant("only-the-engine-raises-a-stop", "NODE_STOP_MODULE", DETECTOR),
    Constant("only-the-engine-raises-a-stop", "END_READER", DETECTOR),
    Constant("only-the-engine-raises-a-stop", "READING_FOR_A_NODE", DETECTOR),
    Constant("only-the-engine-raises-a-stop", "THE_ANSWER", EXEMPTION, by=WHOLE, adr="ADR 0080 §2"),
    Constant(
        "only-the-engine-raises-a-stop", "STOP_COMPOSER", EXEMPTION, by=WHOLE, adr="ADR 0080 §1"
    ),
    Constant(
        "only-the-engine-raises-a-stop",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-stop-arrives-per-call (rule 59, M6.3c)
    Constant("a-stop-arrives-per-call", "COMPOSITION_DIR", DETECTOR),
    Constant("a-stop-arrives-per-call", "CONSTRUCTOR", DETECTOR),
    Constant("a-stop-arrives-per-call", "STOP_TYPES", DETECTOR),
    Constant(
        "a-stop-arrives-per-call",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-tool-that-spends-is-neither-repeated-nor-moved (rule 60, M14.1)
    Constant(
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "BASE_TOOL_MODULE",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0057",
    ),
    Constant("a-tool-that-spends-is-neither-repeated-nor-moved", "TOOLS_DIR", DETECTOR),
    Constant("a-tool-that-spends-is-neither-repeated-nor-moved", "WORST_CASE_METHOD", DETECTOR),
    Constant(
        "a-tool-that-spends-is-neither-repeated-nor-moved",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # who-calls-the-model-bounds-the-call (rule 61, M14.1)
    Constant("who-calls-the-model-bounds-the-call", "COMPLETE_METHOD", DETECTOR),
    Constant(
        "who-calls-the-model-bounds-the-call",
        "ENGINE_RECEIVERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0021 §5",
    ),
    Constant(
        "who-calls-the-model-bounds-the-call",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # plans-enter-by-two-doors (rule 62, M14.2)
    Constant("plans-enter-by-two-doors", "PLAN_DOORS", EXEMPTION, by=EACH, adr="ADR 0058"),
    Constant("plans-enter-by-two-doors", "PLAN_METHOD", DETECTOR),
    Constant("plans-enter-by-two-doors", "PLAN_RECEIVERS", DETECTOR),
    Constant(
        "plans-enter-by-two-doors",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # who-spends-passes-the-gate (rule 65, M14.3)
    Constant("who-spends-passes-the-gate", "SPENDING_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0060"),
    Constant("who-spends-passes-the-gate", "PASS_TYPES", DETECTOR),
    Constant("who-spends-passes-the-gate", "ADMISSION_TYPE", EXEMPTION, by=WHOLE, adr="ADR 0060"),
    Constant("who-spends-passes-the-gate", "RESERVATION_TYPE", DETECTOR),
    Constant("who-spends-passes-the-gate", "KEY_FIELD", DETECTOR),
    Constant("who-spends-passes-the-gate", "NETWORK_CALLS", DETECTOR),
    Constant("who-spends-passes-the-gate", "SESSION_RECEIVERS", DETECTOR),
    Constant("who-spends-passes-the-gate", "LEG_CLASS", DETECTOR),
    Constant("who-spends-passes-the-gate", "LEG_FIELDS", EXEMPTION, adr="ADR 0083 §7"),
    Constant("who-spends-passes-the-gate", "COMPLETE_METHOD", EXEMPTION, by=WHOLE, adr="ADR 0057"),
    Constant(
        "who-spends-passes-the-gate", "WORST_CASE_METHOD", EXEMPTION, by=WHOLE, adr="ADR 0060"
    ),
    Constant(
        "who-spends-passes-the-gate",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-policy-is-born-at-its-route (rule 66, M13.12)
    Constant("a-policy-is-born-at-its-route", "POLICY_FACTORY", DETECTOR),
    Constant("a-policy-is-born-at-its-route", "POLICY_ROUTE", EXEMPTION, by=WHOLE, adr="ADR 0062"),
    Constant(
        "a-policy-is-born-at-its-route", "EXECUTOR_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0062"
    ),
    Constant(
        "a-policy-is-born-at-its-route", "APPROVAL_FACTORY", EXEMPTION, by=WHOLE, adr="ADR 0062"
    ),
    Constant("a-policy-is-born-at-its-route", "STORE_RECEIVERS", DETECTOR),
    Constant("a-policy-is-born-at-its-route", "GRANT_METHOD", DETECTOR),
    Constant("a-policy-is-born-at-its-route", "REVOKE_METHOD", DETECTOR),
    Constant("a-policy-is-born-at-its-route", "STORE_PORT", DETECTOR),
    Constant("a-policy-is-born-at-its-route", "TOOLS_DIR", DETECTOR),
    Constant(
        "a-policy-is-born-at-its-route",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-file-is-given-as-bytes-and-a-download-is-named (rule 73, M13.13)
    Constant("a-file-is-given-as-bytes-and-a-download-is-named", "MACHINE_ADAPTER_DIR", DETECTOR),
    Constant("a-file-is-given-as-bytes-and-a-download-is-named", "FILE_GIVING_CALL", DETECTOR),
    Constant("a-file-is-given-as-bytes-and-a-download-is-named", "DOOR_COMMAND", DETECTOR),
    Constant(
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "BYTES_KEY",
        EXEMPTION,
        adr="ADR 0066",
    ),
    Constant(
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "DOOR_BEHAVIOUR_KEY",
        EXEMPTION,
        adr="ADR 0066",
    ),
    Constant(
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "DOOR_BEHAVIOURS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0066",
    ),
    Constant(
        "a-file-is-given-as-bytes-and-a-download-is-named",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-model-is-born-in-models (rule 76, M14.1c)
    Constant("a-model-is-born-in-models", "MODEL_CLASS", DETECTOR),
    Constant("a-model-is-born-in-models", "MODEL_COPY", DETECTOR),
    Constant("a-model-is-born-in-models", "DATACLASSES", DETECTOR),
    Constant("a-model-is-born-in-models", "MODELS_MODULE", EXEMPTION, adr="ADR 0077"),
    Constant(
        "a-model-is-born-in-models",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # question-answered-only-by-the-user (rule 79, M14.7)
    Constant("question-answered-only-by-the-user", "ANSWER_METHOD", DETECTOR),
    Constant(
        "question-answered-only-by-the-user",
        "QUESTION_CLOSER",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0083 §9",
    ),
    Constant(
        "question-answered-only-by-the-user",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-user-s-words-are-said-at-one-door (rule 80, M14.7)
    Constant("the-user-s-words-are-said-at-one-door", "WORDS_OF_THE_USER", DETECTOR),
    Constant("the-user-s-words-are-said-at-one-door", "KINDS_OF_THOSE_WORDS", DETECTOR),
    Constant(
        "the-user-s-words-are-said-at-one-door",
        "READERS_OF_A_FACT",
        EXEMPTION,
        adr="ADR 0084 §7",
    ),
    Constant(
        "the-user-s-words-are-said-at-one-door",
        "USER_S_DOOR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0084 §7",
    ),
    Constant(
        "the-user-s-words-are-said-at-one-door",
        "WHERE_FACTS_ARE_DEFINED",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0084 §7",
    ),
    Constant(
        "the-user-s-words-are-said-at-one-door",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # github-is-reached-by-one-adapter (rule 81, M14.7)
    Constant("github-is-reached-by-one-adapter", "GITHUB_KEY_FIELD", DETECTOR),
    Constant(
        "github-is-reached-by-one-adapter",
        "GITHUB_KEY_READERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0085 §3",
    ),
    Constant(
        "github-is-reached-by-one-adapter",
        "GITHUB_ADAPTER_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §3",
    ),
    Constant("github-is-reached-by-one-adapter", "GITHUB_ADAPTER_NAMES", DETECTOR),
    Constant(
        "github-is-reached-by-one-adapter",
        "GITHUB_COMPOSER",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §3",
    ),
    Constant("github-is-reached-by-one-adapter", "GITHUB_ADDRESS", DETECTOR),
    Constant(
        "github-is-reached-by-one-adapter",
        "GITHUB_ADDRESS_WRITERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0085 §3",
    ),
    Constant("github-is-reached-by-one-adapter", "GITHUB_NAME", DETECTOR),
    Constant("github-is-reached-by-one-adapter", "GITHUB_GESTURES", DETECTOR),
    Constant(
        "github-is-reached-by-one-adapter",
        "WORKFLOWS_START_AT",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §3",
    ),
    Constant(
        "github-is-reached-by-one-adapter",
        "WORKFLOW_READERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0085 §3",
    ),
    Constant(
        "github-is-reached-by-one-adapter", "GITHUB_SENDER", EXEMPTION, by=WHOLE, adr="ADR 0085 §3"
    ),
    Constant(
        "github-is-reached-by-one-adapter",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # what-a-step-says-of-github-is-only-compared (rule 82, M14.7)
    Constant(
        "what-a-step-says-of-github-is-only-compared",
        "GITHUB_TOOL",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §2",
    ),
    Constant("what-a-step-says-of-github-is-only-compared", "STEP_ARGUMENTS", DETECTOR),
    Constant(
        "what-a-step-says-of-github-is-only-compared",
        "PLACES_READER",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §2",
    ),
    Constant("what-a-step-says-of-github-is-only-compared", "PLACES_OF_A_STEP", DETECTOR),
    Constant(
        "what-a-step-says-of-github-is-only-compared",
        "WHERE_THE_PLACES_GO",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0085 §2",
    ),
    Constant("what-a-step-says-of-github-is-only-compared", "PLACE_FIELDS", DETECTOR),
    Constant("what-a-step-says-of-github-is-only-compared", "NAME_OF_THE_PLACES", DETECTOR),
    Constant(
        "what-a-step-says-of-github-is-only-compared",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-call-is-weighed-in-one-place (rule 83, M14.1d)
    Constant("a-call-is-weighed-in-one-place", "WEIGHING_CALL", DETECTOR),
    Constant("a-call-is-weighed-in-one-place", "WEIGHED", DETECTOR),
    Constant("a-call-is-weighed-in-one-place", "PROVIDERS_DIR", DETECTOR),
    Constant(
        "a-call-is-weighed-in-one-place", "WEIGHING_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0091 §4"
    ),
    Constant(
        "a-call-is-weighed-in-one-place",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # only-one-function-refuses-a-decision (rule 84, M14.1d)
    Constant("only-one-function-refuses-a-decision", "REFUSAL_OF_A_DECISION", DETECTOR),
    Constant(
        "only-one-function-refuses-a-decision",
        "REFUSING_FUNCTION",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0091 §8",
    ),
    Constant(
        "only-one-function-refuses-a-decision",
        "REFUSING_MODULE",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0091 §8",
    ),
    Constant(
        "only-one-function-refuses-a-decision",
        "TESTING_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0091 §8",
    ),
    Constant(
        "only-one-function-refuses-a-decision",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-memory-has-named-readers (rule 85, M15.4)
    Constant("the-memory-has-named-readers", "MEMORY_PACKAGE", DETECTOR),
    Constant("the-memory-has-named-readers", "MEMORY_OF_ELA", DETECTOR),
    Constant(
        "the-memory-has-named-readers", "MEMORY_READERS", EXEMPTION, by=EACH, adr="ADR 0087 §8"
    ),
    Constant("the-memory-has-named-readers", "MEMORY_DIR", EXEMPTION, by=WHOLE, adr="ADR 0087 §8"),
    Constant(
        "the-memory-has-named-readers",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-memory-asks-nobody (rule 86, M15.4)
    Constant("the-memory-asks-nobody", "MEMORY_DIR", DETECTOR),
    Constant("the-memory-asks-nobody", "MEMORY_PACKAGE", EXEMPTION, by=WHOLE, adr="ADR 0087 §8"),
    Constant("the-memory-asks-nobody", "MEMORY_PORTS", EXEMPTION, by=EACH, adr="ADR 0087 §8"),
    Constant("the-memory-asks-nobody", "STDLIB", EXEMPTION, by=WHOLE, adr="ADR 0087 §8"),
    Constant(
        "the-memory-asks-nobody",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # one-hand-writes-the-memory (rule 87, M15.4)
    Constant("one-hand-writes-the-memory", "MEMORY_DIR", DETECTOR),
    Constant("one-hand-writes-the-memory", "MEMORY_WRITER", EXEMPTION, by=WHOLE, adr="ADR 0087 §4"),
    Constant("one-hand-writes-the-memory", "MEMORY_WRITES", DETECTOR),
    Constant("one-hand-writes-the-memory", "MEMORY_MADE_ONCE", DETECTOR),
    Constant("one-hand-writes-the-memory", "MEMORY_MAKERS", EXEMPTION, by=EACH, adr="ADR 0087 §4"),
    Constant(
        "one-hand-writes-the-memory",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-memory-leaves-no-word-elsewhere (rule 88, M15.4)
    Constant("the-memory-leaves-no-word-elsewhere", "MEMORY_DIR", DETECTOR),
    Constant("the-memory-leaves-no-word-elsewhere", "MEMORY_OF_ELA", DETECTOR),
    Constant("the-memory-leaves-no-word-elsewhere", "API_DIR", DETECTOR),
    Constant("the-memory-leaves-no-word-elsewhere", "KEEPERS_OF_WORDS", DETECTOR),
    Constant(
        "the-memory-leaves-no-word-elsewhere",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # only-the-engine-writes-an-errand (rule 89, M15.4)
    Constant(
        "only-the-engine-writes-an-errand", "ERRAND_MAKERS", EXEMPTION, by=EACH, adr="ADR 0088 §1"
    ),
    Constant(
        "only-the-engine-writes-an-errand",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # ela-learns-through-named-doors (rule 90, M15.4)
    Constant("ela-learns-through-named-doors", "MEMORY_DIR", EXEMPTION, adr="ADR 0088 §7"),
    Constant("ela-learns-through-named-doors", "GIVES_A_SOURCE", DETECTOR),
    Constant("ela-learns-through-named-doors", "TAKES_A_YES", DETECTOR),
    Constant(
        "ela-learns-through-named-doors",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-memory-tools-reach-a-closed-list (rule 91, M15.4)
    Constant("the-memory-tools-reach-a-closed-list", "MEMORY_TOOLS", DETECTOR),
    Constant(
        "the-memory-tools-reach-a-closed-list",
        "REACHED_BY_THE_MEMORY_TOOLS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0088 §6",
    ),
    Constant(
        "the-memory-tools-reach-a-closed-list",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-fence-is-written-in-one-place (rule 78, M14.7)
    Constant("a-fence-is-written-in-one-place", "FENCE_LANGUAGE", DETECTOR),
    Constant("a-fence-is-written-in-one-place", "FENCE_PROGRAM", DETECTOR),
    Constant("a-fence-is-written-in-one-place", "FENCE_CLASS", DETECTOR),
    Constant("a-fence-is-written-in-one-place", "A_TEST_S_CERTIFICATES", DETECTOR),
    Constant("a-fence-is-written-in-one-place", "FENCE_WRITER", EXEMPTION, adr="ADR 0083 §1"),
    Constant("a-fence-is-written-in-one-place", "FENCE_STARTER", EXEMPTION, adr="ADR 0083 §1"),
    Constant("a-fence-is-written-in-one-place", "FENCE_BUILDER", EXEMPTION, adr="ADR 0083 §1"),
    Constant(
        "a-fence-is-written-in-one-place",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # every-launch-is-named (rule 77, M13.11)
    Constant("every-launch-is-named", "LAUNCHING_NAMES", DETECTOR),
    Constant("every-launch-is-named", "LAUNCHING_MODULES", DETECTOR),
    Constant("every-launch-is-named", "OS_LAUNCHES", DETECTOR),
    Constant("every-launch-is-named", "ENGINES", DETECTOR),
    Constant("every-launch-is-named", "IGNORED_DEFAULTS", DETECTOR),
    Constant("every-launch-is-named", "LAUNCHES", EXEMPTION, by=EACH, adr="ADR 0075 §4"),
    Constant(
        "every-launch-is-named",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-product-calls-itself-ela (rule 75, M13.14b)
    Constant("the-product-calls-itself-ela", "UV_RUN_ELA", DETECTOR),
    Constant(
        "the-product-calls-itself-ela",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-program-is-launched-by-the-terminal (rule 74, M13.14)
    Constant("a-program-is-launched-by-the-terminal", "LAUNCHER_PORT", DETECTOR),
    Constant("a-program-is-launched-by-the-terminal", "TOOLS_DIR", DETECTOR),
    Constant(
        "a-program-is-launched-by-the-terminal",
        "LAUNCHER_HOLDERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0068",
    ),
    Constant(
        "a-program-is-launched-by-the-terminal",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-vault-s-program-is-its-adapter-s (rule 72, M13.9c)
    Constant("the-vault-s-program-is-its-adapter-s", "VAULT_FIELD", DETECTOR),
    Constant("the-vault-s-program-is-its-adapter-s", "VAULT_ROOT", DETECTOR),
    Constant(
        "the-vault-s-program-is-its-adapter-s",
        "VAULT_RECEIVERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0066",
    ),
    Constant(
        "the-vault-s-program-is-its-adapter-s",
        "VAULT_READERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0066",
    ),
    Constant(
        "the-vault-s-program-is-its-adapter-s",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # named-reaches-the-tool-only (rule 71, M13.10)
    Constant("named-reaches-the-tool-only", "NAMED_CONSTANT", DETECTOR),
    Constant("named-reaches-the-tool-only", "AUDIT_EVENT", DETECTOR),
    Constant("named-reaches-the-tool-only", "API_DIR", DETECTOR),
    Constant(
        "named-reaches-the-tool-only",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-gate-looks-and-does-not-redo (rule 70, M13.4f)
    Constant("the-gate-looks-and-does-not-redo", "MACHINE_ADAPTER_DIR", DETECTOR),
    Constant("the-gate-looks-and-does-not-redo", "REDOING_CALLS", DETECTOR),
    Constant("the-gate-looks-and-does-not-redo", "COMMANDS_NEVER_SENT", DETECTOR),
    Constant(
        "the-gate-looks-and-does-not-redo",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-profile-s-folder-is-its-adapter-s (rule 69, M13.9)
    Constant("the-profile-s-folder-is-its-adapter-s", "PROFILE_FIELD", DETECTOR),
    Constant(
        "the-profile-s-folder-is-its-adapter-s",
        "PROFILE_READERS",
        EXEMPTION,
        by=EACH,
        adr="ADR 0063",
    ),
    Constant(
        "the-profile-s-folder-is-its-adapter-s",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-secret-is-opened-only-by-an-adapter (rule 68, M13.9)
    Constant("a-secret-is-opened-only-by-an-adapter", "OPENING_METHOD", DETECTOR),
    Constant(
        "a-secret-is-opened-only-by-an-adapter",
        "MACHINE_ADAPTER_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0063",
    ),
    Constant(
        "a-secret-is-opened-only-by-an-adapter",
        "TESTING_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0063",
    ),
    Constant(
        "a-secret-is-opened-only-by-an-adapter",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-room-s-word-is-the-room-s (rule 67, M13.9)
    Constant("the-room-s-word-is-the-room-s", "SESSION_COVER_MODEL", DETECTOR),
    Constant("the-room-s-word-is-the-room-s", "SESSION_ROOM", EXEMPTION, by=WHOLE, adr="ADR 0063"),
    Constant(
        "the-room-s-word-is-the-room-s",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-end-has-one-reader (rule 64, M13.1e)
    Constant("the-end-has-one-reader", "END_KEY", DETECTOR),
    Constant("the-end-has-one-reader", "END_MODULES", EXEMPTION, by=EACH, adr="ADR 0059"),
    Constant(
        "the-end-has-one-reader",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-planner-names-no-device (rule 63, M14.2)
    Constant("the-planner-names-no-device", "DEVICE_WORDS", DETECTOR),
    Constant("the-planner-names-no-device", "PLANNER_MODULE", DETECTOR),
    Constant(
        "the-planner-names-no-device",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-bell-rings-a-method (rule 56, M12.5 dec. E)
    Constant("the-bell-rings-a-method", "BELL_CALLERS", EXEMPTION, by=EACH, adr="ADR 0084 §10"),
    Constant("the-bell-rings-a-method", "BELL_PORT", DETECTOR),
    Constant("the-bell-rings-a-method", "FORBIDDEN_VOICE_PARAMETER", DETECTOR),
    Constant("the-bell-rings-a-method", "PORTS_FILE", DETECTOR),
    Constant(
        "the-bell-rings-a-method",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # pages-read-the-routes (rule 55, M12.5 dec. D; derived in M17.2 dec. C.1)
    Constant("pages-read-the-routes", "API_DIR", DETECTOR),
    Constant("pages-read-the-routes", "COMPOSED_WORLD", DETECTOR),
    Constant("pages-read-the-routes", "COMPOSER_MODULE", DETECTOR),
    Constant("pages-read-the-routes", "ROUTER_CLASS", DETECTOR),
    Constant(
        "pages-read-the-routes", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # placement-builders
    Constant("placement-builders", "DEVICES_DIR", EXEMPTION, by=WHOLE, adr="ADR 0026 §5"),
    Constant("placement-builders", "PLACEMENT_DEVICE_FIELD", DETECTOR),
    Constant("placement-builders", "PLACEMENT_MODEL", DETECTOR),
    Constant(
        "placement-builders", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # ports
    Constant("ports", "PORTS_ALLOWED_INTERNAL", EXEMPTION, by=WHOLE, adr="ADR 0002 §2"),
    Constant("ports", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    Constant("ports", "STDLIB", EXEMPTION, by=WHOLE, adr="ADR 0002 §2"),
    # provider-complete-callers
    Constant("provider-complete-callers", "COMPLETE_METHOD", DETECTOR),
    Constant(
        "provider-complete-callers", "ENGINE_RECEIVERS", EXEMPTION, by=EACH, adr="ADR 0021 §5"
    ),
    Constant(
        "provider-complete-callers", "MODEL_TOOL_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0021 §5"
    ),
    Constant(
        "provider-complete-callers",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # state-changes
    Constant("state-changes", "INITIAL_STATE", EXEMPTION, by=WHOLE, adr="ADR 0004"),
    Constant("state-changes", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF),
    Constant("state-changes", "STATE_EXEMPT", EXEMPTION, by=EACH, adr="ADR 0004; ADR 0006"),
    # state-machine-callers
    Constant(
        "state-machine-callers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("state-machine-callers", "STATE_MACHINE_MODULE", DETECTOR),
    Constant("state-machine-callers", "TASKS_DIR", EXEMPTION, by=WHOLE, adr="ADR 0008"),
    # step-completers
    Constant("step-completers", "COMPLETE_STEP_METHOD", DETECTOR),
    Constant("step-completers", "STOP_STEP_METHOD", DETECTOR),
    Constant("step-completers", "EXECUTOR_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0014 §9"),
    Constant(
        "step-completers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # step-event-writers
    Constant(
        "step-event-writers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("step-event-writers", "STEP_EVENT_PREFIX", DETECTOR),
    Constant(
        "step-event-writers",
        "TASKS_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0009",
        proof="step-event-built-by-engine",
        reason="the Task Engine is the legitimate writer, and it is silent on the real tree "
        "only because it passes ``event_type=op.event_type`` from ``STEP_OPERATIONS`` — a "
        "variable the name heuristic cannot see (ADR 0027)",
    ),
    # testing-imports
    Constant(
        "testing-imports", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("testing-imports", "STDLIB", EXEMPTION, by=WHOLE, adr="ADR 0002 §7"),
    Constant(
        "testing-imports",
        "TESTING_ALLOWED_INTERNAL",
        EXEMPTION,
        by=EACH,
        adr="ADR 0002 §7; ADR 0005",
    ),
    Constant("testing-imports", "TESTING_DIR", DETECTOR),
    # testing-isolation
    Constant(
        "testing-isolation", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("testing-isolation", "TESTING_DIR", DETECTOR),
    Constant("testing-isolation", "TESTING_PACKAGE", DETECTOR),
    # a-node-does-not-ask-which-machine-it-is (rule 54, M12.4 dec. A)
    Constant("a-node-does-not-ask-which-machine-it-is", "MACHINE_PROBES", DETECTOR),
    Constant("a-node-does-not-ask-which-machine-it-is", "MACHINE_QUESTIONS", DETECTOR),
    Constant("a-node-does-not-ask-which-machine-it-is", "NODE_DIR", DETECTOR),
    Constant("a-node-does-not-ask-which-machine-it-is", "PROBED_MODULE", DETECTOR),
    Constant(
        "a-node-does-not-ask-which-machine-it-is",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # a-node-mints-no-deadline (rule 53, M12.3)
    Constant("a-node-mints-no-deadline", "DEADLINE_BUILDERS", DETECTOR),
    Constant("a-node-mints-no-deadline", "DEADLINE_FIELD", DETECTOR),
    Constant("a-node-mints-no-deadline", "NODE_DIR", DETECTOR),
    Constant("a-node-mints-no-deadline", "NODE_ROOM_CLASS", DETECTOR),
    Constant("a-node-mints-no-deadline", "NODE_ROOM_MODULE", DETECTOR),
    Constant(
        "a-node-mints-no-deadline",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # tool-execute-callers
    Constant("tool-execute-callers", "EXECUTE_METHOD", DETECTOR),
    Constant("tool-execute-callers", "EXECUTOR_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0013 §9"),
    Constant("tool-execute-callers", "EXECUTOR_RECEIVERS", EXEMPTION, by=EACH, adr="ADR 0019 §3"),
    Constant(
        "tool-execute-callers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("tool-execute-callers", "NODE_RUNNER_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0039 §3"),
    Constant("tool-execute-callers", "NODE_TOOL_RECEIVERS", EXEMPTION, by=EACH, adr="ADR 0039 §3"),
    Constant("tool-execute-callers", "RUNNER_MODULE", EXEMPTION, by=WHOLE, adr="ADR 0019 §3"),
    Constant(
        "tool-execute-callers", "SQL_EXECUTORS", EXEMPTION, by=EACH, adr="ADR 0013 §9; ADR 0027"
    ),
    # content-stays-on-the-machine (rule 35, ADR 0029 §12; extended M11.1 dec. H)
    Constant("content-stays-on-the-machine", "CAPTURE_FORBIDDEN", DETECTOR),
    Constant("content-stays-on-the-machine", "CAPTURE_MODULES", DETECTOR),
    Constant("content-stays-on-the-machine", "LISTENING_MODULES", DETECTOR),
    Constant("content-stays-on-the-machine", "VOICE_MODULES", DETECTOR),
    Constant(
        "content-stays-on-the-machine",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-voice-writes-no-file (rule 40, M11.1 dec. 7)
    Constant("the-voice-writes-no-file", "VOICE_MODULES", DETECTOR),
    Constant("the-voice-writes-no-file", "VOICE_OUTPUT_FLAGS", DETECTOR),
    Constant("the-voice-writes-no-file", "SYSTEM_SPEECH_OUTPUTS", DETECTOR),
    Constant(
        "the-voice-writes-no-file",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-voice-leaves-no-named-file (rule 41, M11.3 dec. F, G)
    Constant("the-voice-leaves-no-named-file", "ELEVENLABS_ADAPTER_DIR", DETECTOR),
    Constant("the-voice-leaves-no-named-file", "NAMED_FILE_WRITERS", DETECTOR),
    Constant("the-voice-leaves-no-named-file", "VOICE_MODULES", DETECTOR),
    # what-ela-hears-leaves-no-named-file (rule 45, M11.2 dec. E)
    Constant("the-voice-leaves-no-named-file", "WRITE_MODES", DETECTOR),
    Constant(
        "the-voice-leaves-no-named-file",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-voice-goes-only-where-it-is-declared (rule 42, M11.3 dec. H)
    Constant("the-voice-goes-only-where-it-is-declared", "ELEVENLABS_ADAPTER_DIR", DETECTOR),
    Constant("the-voice-goes-only-where-it-is-declared", "SCHEME_SEPARATOR", DETECTOR),
    Constant("the-voice-goes-only-where-it-is-declared", "VOICE_ENDPOINT_FIELDS", DETECTOR),
    Constant("the-voice-goes-only-where-it-is-declared", "VOICE_ENVIRONMENT_READS", DETECTOR),
    Constant("the-voice-goes-only-where-it-is-declared", "VOICE_PROVIDER_FORBIDDEN", DETECTOR),
    Constant(
        "the-voice-goes-only-where-it-is-declared",
        "ELEVENLABS_ENDPOINT",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0034 §5",
        reason="the single address that is allowed: restricted to something nobody writes, the "
        "real endpoint becomes another host and the rule reports it",
    ),
    Constant(
        "the-voice-goes-only-where-it-is-declared",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # the-audition-speaks-only-the-repositorys-words (rule 43, M11.3 dec. I, J)
    Constant(
        "the-audition-speaks-only-the-repositorys-words", "AUDITION_TEXT_PARAMETERS", DETECTOR
    ),
    # what-ela-hears-leaves-no-named-file (rule 45, M11.2 dec. E)
    Constant("what-ela-hears-leaves-no-named-file", "HEARD_AUDIO_MODULES", DETECTOR),
    Constant("what-ela-hears-leaves-no-named-file", "NAMED_FILE_WRITERS", DETECTOR),
    Constant("what-ela-hears-leaves-no-named-file", "WRITE_MODES", DETECTOR),
    Constant(
        "what-ela-hears-leaves-no-named-file",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant("the-audition-speaks-only-the-repositorys-words", "AUDITION_MODULE", DETECTOR),
    Constant(
        "the-audition-speaks-only-the-repositorys-words",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # context-is-not-recorded (rule 39, ADR 0032 §7)
    Constant("context-is-not-recorded", "CONTEXT_NOT_RECORDED", DETECTOR),
    Constant("context-is-not-recorded", "CONTEXT_SNAPSHOT", DETECTOR),
    Constant(
        "context-is-not-recorded",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # context-writes-nothing (rule 38, ADR 0032 §6)
    Constant("context-writes-nothing", "CONTEXT_DIR", DETECTOR),
    Constant("context-writes-nothing", "CONTEXT_WRITE_MEMBERS", DETECTOR),
    Constant(
        "context-writes-nothing",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # machine-access-in-one-place (rule 32, ADR 0028 §1)
    Constant("machine-access-in-one-place", "MACHINE_LIBRARIES", DETECTOR),
    Constant(
        "machine-access-in-one-place",
        "MACHINE_ADAPTER_DIR",
        EXEMPTION,
        by=WHOLE,
        adr="ADR 0028 §1",
    ),
    Constant(
        "machine-access-in-one-place",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant("machine-access-in-one-place", "SPAWNING_CALLS", DETECTOR),
    Constant("machine-access-in-one-place", "SPAWNING_METHODS", DETECTOR),
    Constant("machine-access-in-one-place", "SPAWNING_MODULES", DETECTOR),
    # machine-adapter-decides-nothing (rule 34, ADR 0028 §1)
    Constant("machine-adapter-decides-nothing", "MACHINE_ADAPTER_DIR", DETECTOR),
    Constant("machine-adapter-decides-nothing", "PERCEPTION_VOCABULARY", DETECTOR),
    Constant(
        "machine-adapter-decides-nothing",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # perception-children-import-only-stdlib (rule 33, ADR 0028 §2; M10.3 dec. 6)
    Constant("perception-children-import-only-stdlib", "MAIN_GUARD", DETECTOR),
    Constant("perception-children-import-only-stdlib", "MACHINE_ADAPTER_DIR", DETECTOR),
    Constant("perception-children-import-only-stdlib", "ROOT_PACKAGE", DETECTOR),
    # perception-reads-no-window-titles (rule 36, M10.3 dec. 3)
    Constant("perception-reads-no-window-titles", "MACHINE_ADAPTER_DIR", DETECTOR),
    Constant(
        "perception-reads-no-window-titles",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant("perception-reads-no-window-titles", "WINDOW_TITLE_KEYS", DETECTOR),
    # platform-choice-is-a-statement (rule 37, ADR 0031)
    Constant("platform-choice-is-a-statement", "PLATFORM_WORDS", DETECTOR),
    Constant(
        "platform-choice-is-a-statement",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    # tool-output-readers
    Constant("tool-output-readers", "API_DIR", DETECTOR),
    Constant("tool-output-readers", "ENVELOPE_MODEL", EXEMPTION, by=WHOLE, adr="ADR 0038 §4"),
    Constant("tool-output-readers", "OUTPUT_MODEL", EXEMPTION, by=WHOLE, adr="ADR 0025 §4"),
    Constant("tool-output-readers", "OUTPUT_NAME", DETECTOR),
    Constant("tool-output-readers", "OUTPUT_SCHEMAS", EXEMPTION, by=WHOLE, adr="ADR 0025 §4"),
    Constant(
        "tool-output-readers", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    # tools-routing-isolation
    Constant(
        "tools-routing-isolation",
        "ROOT_PACKAGE",
        SUBJECT,
        why=INEVITABLE,
        reason=_THE_PACKAGE_ITSELF,
    ),
    Constant("tools-routing-isolation", "ROUTING_PACKAGE", DETECTOR),
    Constant("tools-routing-isolation", "TOOLS_DIR", DETECTOR),
    # verifier-read-only
    Constant("verifier-read-only", "OPENERS", DETECTOR),
    Constant("verifier-read-only", "READ_ONLY_MODULES", DETECTOR),
    Constant(
        "verifier-read-only", "ROOT_PACKAGE", SUBJECT, why=INEVITABLE, reason=_THE_PACKAGE_ITSELF
    ),
    Constant("verifier-read-only", "SHUTIL", DETECTOR),
    Constant("verifier-read-only", "WRITING_CALLS", DETECTOR),
    Constant("verifier-read-only", "WRITING_OPEN_FLAGS", DETECTOR),
    Constant("verifier-read-only", "WRITING_OPEN_MODES", DETECTOR),
)
"""Every (rule, constant) pair the rules read, one row each (ADR 0027).

How big this table is, :func:`constants_summary` counts. It used to be written out here by hand,
and it stopped being true without anything noticing — ADR 0035 §7 found it on 2026-09-09, dated
the debt and handed it to whoever added rule 45. That is M11.2, and this is it paid: a count
written by hand inside the file that holds the self-checking lists is the thing that file exists
to make impossible everywhere else.
"""


def constants_summary() -> str:
    """How many rows of each kind this table holds, counted now and never transcribed.

    **Rows, not distinct names**, and the reason is what the old sentence got wrong: a line at the
    head of a table says how big the table is, not the cardinality of a set — "thirty-three
    subjects" was read both ways, and neither reading matched. **And each number carries its
    unit**, because leaving the unit out is what made the sentence ambiguous rather than merely
    stale: a bare number invites the reader to guess what is being counted.

    Deriving it, instead of writing today's correct values by hand, is the whole point (M11.2, and
    the user's own reason): *a correct number written by hand is the same defect postponed by six
    months.* Once the code counts them, "which reading did whoever wrote ADR 0027 intend" stops
    being a question anybody has to answer.
    """
    kinds = Counter(row.kind for row in CONSTANTS)
    return (
        f"{kinds[EXEMPTION]} exemption rows, {kinds[DETECTOR]} detector rows, "
        f"{kinds[SUBJECT]} subject rows, {len(CONSTANTS)} rows in all"
    )
