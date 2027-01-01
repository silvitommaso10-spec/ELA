"""How the contract tests look at a ``Protocol``: members, signatures, sync/async.

Shared with ``tests/architecture/test_ports.py`` and ``tests/docs/test_adr_ports.py``: the three
must agree on what "the members of a port" means. Python 3.12 has no ``typing.get_protocol_members``
yet, so ``__protocol_attrs__`` is read directly.
"""

from __future__ import annotations

import inspect
from typing import Any

from ela import ports

REQUIRED_PORTS = frozenset(
    {
        "TaskRepository",
        "AuditLog",
        "DeviceRegistryPort",
        "CapabilityRegistryPort",
        "ToolPort",
        "PermissionGuardianPort",
        "AuthorizationStore",
        "AuthorizingGuardianPort",
        "ToolRegistryPort",
        "VerifierPort",
        "VerifierRegistryPort",
        "ApprovalStore",
        "ExecutionResultStore",
        "ModelProvider",
        "ProviderRegistryPort",
        "ModelRouterPort",
        "Clock",
        "IdGenerator",
        "PerceptionProbe",
        "ScreenCapturePort",
        "SpeechPort",
        "ListeningPort",
        "TextRecognitionPort",
        "EnrollmentStore",
        "AssignmentStore",
        "Bell",
        "CommandLauncher",
        "LocalBeat",
        "Browser",
        "TaskStop",
        "ModelGateway",
        "Gestures",
        "Vault",
        "AccountBrowser",
        "AgentSession",
        "TaskPages",
        "ProjectSession",
        "CodeHost",
        "ProjectStore",
        "ProjectWork",
        "QuestionStore",
        "MemoryFiles",
        "MemoryIdentity",
        "MemoryYesStore",
        "References",
    }
)
"""The eleven ports of M1.3, the two of M5.1 (ADR 0013: the audited Guardian, the tools), the
two of M5.2 (ADR 0014: the verifiers), the two of M5.3 (ADR 0015: the requests for approval,
the results), ``ModelRouterPort`` from M7.3 (ADR 0022 §5: who chooses the model) and
``PerceptionProbe`` from M10.1 (ADR 0028: where ELA reads the machine it runs on) and
``ScreenCapturePort`` from M10.2 (ADR 0029 §11: where ELA photographs it) and
``TextRecognitionPort`` from M10.3 (ADR 0030 §11: where ELA reads what it photographed) and
``SpeechPort`` from M11.1 (ADR 0033: where ELA says something out loud — the first whose
effect is outside the screen), ``ListeningPort`` from M11.2 (ADR 0036 §5: where ELA hears)
and ``EnrollmentStore`` from M12.1 (ADR 0037 §8: the one-shot codes that enroll a node) and
``AssignmentStore`` from M12.2 (ADR 0038: the work handed to a node that is not this process), and
``CommandLauncher`` from M13.2 (ADR 0047: how the terminal starts a program in a group of its
own), and ``LocalBeat`` from M13.3 (ADR 0048 §2: the heartbeat of ``local`` the runner asks for
before every placement), and ``Browser`` from M13.4 (ADR 0052 §11: a browser of ELA's own, empty for
every page), and the three of M14.3 (ADR 0060: ``ModelGateway``, where a call of a guided session
leaves with the key; ``Gestures``, the room where every gesture becomes a child task;
``AgentSession``, a session of Claude Code launched as a program), and the two of M13.9 (ADR 0063:
``Vault``, the passwords that stay in the vault; ``AccountBrowser``, the browser with the profile
that lasts), and ``TaskPages`` from M13.10 (ADR 0065 §3: where the page a step leaves waits for
the step that continues on it), and the three of M14.7 (ADR 0083: ``ProjectSession``, a session on
the user's own subscription, in the fences of the kernel; ``QuestionStore``, what such a session
asks the user; ADR 0084: ``ProjectStore``, the projects and what happened to them), and the two of
M15.4 (ADR 0087: ``MemoryFiles``, the folder of the memory; ``MemoryIdentity``, whose it is), and
the two of its block 2A (ADR 0088: ``MemoryYesStore``, every yes to what leaves this machine;
``References``, the words behind the ids of a plan), by name."""


def is_protocol(obj: object) -> bool:
    return isinstance(obj, type) and bool(getattr(obj, "_is_protocol", False))


def is_runtime_checkable(protocol: type) -> bool:
    return bool(getattr(protocol, "_is_runtime_protocol", False))


def protocols_of(module: Any) -> list[type]:
    """The protocols a module exports, in ``__all__`` order."""
    return [obj for name in module.__all__ if is_protocol(obj := getattr(module, name))]


def port_protocols() -> list[type]:
    return protocols_of(ports)


def members(protocol: type) -> frozenset[str]:
    """Public members declared by the protocol: methods and properties."""
    attrs: set[str] = getattr(protocol, "__protocol_attrs__", set())
    return frozenset(name for name in attrs if not name.startswith("_"))


def is_property(protocol: type, name: str) -> bool:
    return isinstance(inspect.getattr_static(protocol, name), property)


def method_names(protocol: type) -> frozenset[str]:
    return frozenset(name for name in members(protocol) if not is_property(protocol, name))


def is_async(owner: type, name: str) -> bool:
    return inspect.iscoroutinefunction(inspect.getattr_static(owner, name))


def parameter_shape(owner: type, name: str) -> list[tuple[str, Any, Any]]:
    """Names, kinds and defaults of a method's parameters, ``self`` excluded."""
    function = inspect.getattr_static(owner, name)
    return [(p.name, p.kind, p.default) for p in inspect.signature(function).parameters.values()][
        1:
    ]
