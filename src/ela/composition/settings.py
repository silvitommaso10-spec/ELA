"""All of ELA's configuration, read in one place (spec §54 "Configuration"; ADR 0023 §2, §3).

Until M8.1 five ``BaseSettings`` classes shared the ``ELA_`` prefix and nobody read them together:
:class:`~ela.infrastructure.persistence.PersistenceSettings`,
:class:`~ela.tools.settings.WorkspaceSettings`, :class:`~ela.devices.settings.DeviceSettings`,
:class:`~ela.providers.anthropic.AnthropicSettings` and
:class:`~ela.routing.RoutingSettings`. What was scattered was never the *validation* — each piece
is checked next to the code that uses it, by the ADR that decided it — but the **point of
reading**. :meth:`Settings.load` is now that point, and the only one.

Two classes are new here, and hold what only a running ELA needs: :class:`ApiSettings` (the
token, the address) and :class:`CoreSettings` (the durations the Executive Core runs on; who the
user is left it in M12.1, when the identity became the one the API resolves — ADR 0037 §15).
Both keep the ``ELA_`` prefix: one namespace, one ``.env``.
"""

from __future__ import annotations

import ipaddress
import json
import os
import platform
import re
import stat
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Final

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from pydantic_settings.exceptions import SettingsError

import ela
from ela.composition.errors import ConfigurationError
from ela.context import ContextSettings
from ela.devices.settings import DeviceSettings
from ela.domain import NODE_NAME_PATTERN, PerformanceClass, ela_home
from ela.executive import (
    DEFAULT_APPROVAL_TTL,
    DEFAULT_ASSIGNMENT_CAP,
    DEFAULT_ASSIGNMENT_TTL,
    MAX_APPROVAL_TTL,
    MAX_ASSIGNMENT_CAP,
)
from ela.executive.disclosure import SwitchSeen
from ela.infrastructure.machine.fences.profile import refuse_an_unspeakable_path
from ela.infrastructure.persistence import PersistenceSettings
from ela.perception import PerceptionSettings
from ela.permissions import (
    DEFAULT_AUTHORIZATION_TTL,
    DEFAULT_DECISION_TTL,
    DEFAULT_NOTES_SCOPE,
    MAX_AUTHORIZATION_TTL,
    MAX_DECISION_TTL,
    SITE_PATTERN,
    is_valid_scope_entry,
)
from ela.providers.anthropic import AnthropicSettings
from ela.providers.elevenlabs import ElevenLabsSettings
from ela.providers.ntfy import NtfySettings
from ela.routing import RoutingSettings
from ela.tombstones import (
    refuse_retired,
)
from ela.tools.disk import DISK_LIMIT_SECONDS, DiskSilent, Gone, within_the_limit
from ela.tools.paths import (
    PATH_IS_DIRECTORY,
    PATH_MISSING,
    PATH_UNREACHABLE,
    classify,
    within,
)
from ela.tools.programs import same_program
from ela.tools.settings import (
    CaptureSettings,
    ListenSettings,
    VoiceSettings,
    WorkspaceSettings,
    sessions_dir_beside,
    speech_dir_beside,
)

__all__ = [
    "DEFAULT_API_HOST",
    "DEFAULT_API_PORT",
    "DEFAULT_ORPHAN_AFTER_SECONDS",
    "MIN_TOKEN_LENGTH",
    "ApiSettings",
    "BrowserSettings",
    "CoreSettings",
    "MemorySettings",
    "ProjectSettings",
    "Settings",
    "TAILNET_RANGES",
    "TerminalSettings",
]

DEFAULT_API_HOST: Final = "127.0.0.1"
"""Loopback, and only loopback (ADR 0023 §7): ELA on the network is the story of the nodes."""
TAILNET_RANGES: Final = (
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("fd7a:115c:a1e0::/48"),
)
"""The addresses of Tailscale, from its documentation — not from this repository — and verified
with ``tailscale ip`` before the validator was written (ADR 0037 §2, with the machine and the
date)."""
DEFAULT_API_PORT: Final = 8351
"""An uncommon port collides less with whatever else runs on a developer's machine."""
MIN_TOKEN_LENGTH: Final = 32
"""Short enough to type, long enough not to be guessed by whatever else runs on this machine."""
DEFAULT_ORPHAN_AFTER_SECONDS: Final = 900
"""Fifteen minutes, and the reason is ``run`` being synchronous inside an HTTP request
(ADR 0023 §9): an EXECUTING task may legitimately stay silent for as long as a model call takes,
and a shorter default would fail a live task as an orphan on every restart."""

_FIELD = re.compile(r'field "(\w+)"')
"""How pydantic-settings names what it could not read: as a field, not as a variable."""

_SECONDS_IN_AUTHORIZATION_TTL: Final = int(MAX_AUTHORIZATION_TTL.total_seconds())
_SECONDS_IN_APPROVAL_TTL: Final = int(MAX_APPROVAL_TTL.total_seconds())
_SECONDS_IN_DECISION_TTL: Final = int(MAX_DECISION_TTL.total_seconds())
_SECONDS_IN_ASSIGNMENT_CAP: Final = int(MAX_ASSIGNMENT_CAP.total_seconds())

DEFAULT_NODE_POLL_SECONDS: Final = 25
"""How long a node's request for work waits before answering "nothing" (ADR 0038 §11)."""
MAX_NODE_POLL_SECONDS: Final = 60
"""And its ceiling: no waiting without a cap, the rule of M4.2 applied to a held connection."""


def _is_loopback(host: str) -> bool:
    """Whether ``host`` names this machine and nothing else.

    ``localhost`` by name, and every address in ``127.0.0.0/8`` or ``::1`` by number. A name that
    is not an address at all is not loopback: ELA does not resolve it to find out, because what
    a name resolves to can change after the check.
    """
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class ApiSettings(BaseSettings):
    """The local API: the token that opens it and the address it listens on (ADR 0023 §7)."""

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    api_token: SecretStr | None = None
    """``ELA_API_TOKEN``, **required**: an API with no token is an API open to every process on
    this machine. Kept as a ``SecretStr`` so that printing the settings cannot print it."""

    api_host: str = DEFAULT_API_HOST
    """``ELA_API_HOST``: loopback only."""

    api_port: Annotated[int, Field(ge=1, le=65535)] = DEFAULT_API_PORT
    """``ELA_API_PORT``."""

    api_tailnet_host: str | None = None
    """``ELA_API_TAILNET_HOST``: the second address, on the tailnet, where the nodes reach ELA.

    Optional (ADR 0037 §2): without it ELA listens on loopback alone, and local use does not depend
    on a third party's daemon. With it, the same server serves the same application from both
    addresses, on ``ELA_API_PORT``. The boundary is the identity, not the address — which is why
    the address is still held to the tailnet: WireGuard is what keeps "no TLS" true there.
    """

    @field_validator("api_token")
    @classmethod
    def _a_real_token(cls, value: SecretStr | None) -> SecretStr:
        """A token that is missing, blank or short stops ELA here (§33)."""
        secret = "" if value is None else value.get_secret_value().strip()
        if not secret:
            raise ValueError(
                "ELA_API_TOKEN is required: ELA does not open an unauthenticated API. Generate "
                'one with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
            )
        if len(secret) < MIN_TOKEN_LENGTH:
            raise ValueError(
                f"ELA_API_TOKEN must be at least {MIN_TOKEN_LENGTH} characters, not {len(secret)}"
            )
        return SecretStr(secret)

    @property
    def base_url(self) -> str:
        """Where this ELA answers on loopback, as a URL: the address a guided session's gateway is
        reached at (M14.3, ADR 0060). An IPv6 address between brackets."""
        host = f"[{self.api_host}]" if ":" in self.api_host else self.api_host
        return f"http://{host}:{self.api_port}"

    @field_validator("api_host")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        """``0.0.0.0`` and a network address are refused at start-up, not warned about."""
        if not _is_loopback(value):
            raise ValueError(
                f"ELA_API_HOST must be a loopback address, not {value!r}: this API is local "
                "(spec §56 — reaching ELA over the network is what the nodes are for)"
            )
        return value

    @field_validator("api_tailnet_host")
    @classmethod
    def _tailnet_only(cls, value: str | None) -> str | None:
        """An address of the tailnet, by number; anything else stops ELA at start-up (§33).

        Not a name: what a name resolves to can change after the check. Not ``0.0.0.0``, and not
        an address of another network: either would open ELA to more than the machines of the
        user's tailnet. Blank is absent, as for an API key.
        """
        if value is None or not value.strip():
            return None
        host = value.strip()
        ranges = " or ".join(str(network) for network in TAILNET_RANGES)
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            raise ValueError(
                f"ELA_API_TAILNET_HOST must be an address of the tailnet ({ranges}), not {host!r}: "
                "a name is not resolved, because what it resolves to can change after the check"
            ) from None
        if not any(address in network for network in TAILNET_RANGES):
            raise ValueError(
                f"ELA_API_TAILNET_HOST must be in the range of the tailnet ({ranges}), "
                f"not {host!r}: any other address would open ELA beyond the machines of the "
                "tailnet (ADR 0037 §2)"
            )
        return host

    @property
    def token(self) -> str:
        """The token as a string, for the one comparison that needs it."""
        assert self.api_token is not None  # the validator refuses anything else
        return self.api_token.get_secret_value()


class CoreSettings(BaseSettings):
    """The durations ELA runs on, and where a note may be written.

    Three durations in M8.1 (ADR 0023 §3), four in M8.3, plus ``notes_scope`` (ADR 0025 §5, §6).

    ``notes_scope`` is a path inside the workspace and would read better next to
    ``ELA_WORKSPACE_DIR`` in :class:`~ela.tools.settings.WorkspaceSettings`. It is here instead
    because what it configures is the **catalogue**: validating it means asking
    :func:`~ela.permissions.is_valid_scope_entry` whether it is a well-formed scope entry, and
    ``ela.tools`` imports only ``ela.domain`` and ``ela.ports`` today — a tool implements a
    capability, it does not hold the catalogue. Copying the rule into ``ela.tools`` to avoid the
    import would leave two definitions of "a valid scope", which is worse than one variable
    sitting in the second-best class.
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    user_name: str | None = None
    """``ELA_USER_NAME``, **retired** in M12.1: a tombstone, never a value (ADR 0037 §15).

    It signed an answer to a request for approval while one token meant one identity, and ADR 0023
    §4 said it would go the day the nodes brought an authenticated identity. Since M12.1 who answers
    is the identity the API resolves for the call — with the Core's token, the user at this machine
    — and setting this variable stops ELA at start-up, naming why."""

    authorization_ttl_seconds: Annotated[int, Field(gt=0, le=_SECONDS_IN_AUTHORIZATION_TTL)] = int(
        DEFAULT_AUTHORIZATION_TTL.total_seconds()
    )
    """``ELA_AUTHORIZATION_TTL_SECONDS``: how long a grant born from an approval lives, **counted
    from the answer** (ADR 0012 §2, ADR 0090 §1). Capped, because a grant without a ceiling is a
    bearer token left open. Read when the grant is born, at the ``run`` after the yes."""

    approval_ttl_seconds: Annotated[int, Field(gt=0, le=_SECONDS_IN_APPROVAL_TTL)] = int(
        DEFAULT_APPROVAL_TTL.total_seconds()
    )
    """``ELA_APPROVAL_TTL_SECONDS``: how long a request for consent waits (ADR 0013)."""

    decision_ttl_seconds: Annotated[int, Field(gt=0, le=_SECONDS_IN_DECISION_TTL)] = int(
        DEFAULT_DECISION_TTL.total_seconds()
    )
    """``ELA_DECISION_TTL_SECONDS``: how long an ``ALLOWED`` decision stays usable (ADR 0011 §9).

    Capped at :data:`~ela.permissions.MAX_DECISION_TTL`, and the reason is written there: past an
    hour it is not a decision any more, it is a permission — and permissions are
    ``Authorization``, which has a grant, a count of uses and an audit trail of its own."""

    notes_scope: str = DEFAULT_NOTES_SCOPE
    """``ELA_NOTES_SCOPE``: the only folder ``workspace.write_note`` may write in (§29).

    Relative to the workspace, and it is the **scope** of the capability — what makes writing a
    note LOW rather than something that needs consent every time. Changing it on an ELA that has
    already run does not move the notes already written, and puts the grants given for paths in
    the old scope out of scope: the Guardian will deny them, correctly and without warning."""

    task_orphan_after_seconds: Annotated[int, Field(gt=0)] = DEFAULT_ORPHAN_AFTER_SECONDS
    """``ELA_TASK_ORPHAN_AFTER_SECONDS``: how long an EXECUTING task may stay silent before
    ``recover()`` fails it as an orphan (ADR 0008 §6)."""

    assignment_ttl_seconds: Annotated[int, Field(gt=0)] = int(
        DEFAULT_ASSIGNMENT_TTL.total_seconds()
    )
    """``ELA_ASSIGNMENT_TTL_SECONDS``: how long the Core waits before deciding a node is gone — for
    the claim of work offered to it, and for a sign of the work it took (ADR 0038 §5).

    No ceiling of its own, because it has three, checked together at start-up by
    :meth:`_the_silence_fits`: the decision's TTL, the orphan threshold, and the cap of a piece of
    work."""

    assignment_max_seconds: Annotated[int, Field(gt=0, le=_SECONDS_IN_ASSIGNMENT_CAP)] = int(
        DEFAULT_ASSIGNMENT_CAP.total_seconds()
    )
    """``ELA_ASSIGNMENT_MAX_SECONDS``: the longest life of work a node took, however often it
    renews (ADR 0038 §13). Capped at a day: no TTL without a cap, and the cap has one too."""

    node_poll_seconds: Annotated[int, Field(gt=0, le=MAX_NODE_POLL_SECONDS)] = (
        DEFAULT_NODE_POLL_SECONDS
    )
    """``ELA_NODE_POLL_SECONDS``: how long ``POST /nodes/work`` holds a request that found nothing.

    Twenty-five seconds, under the thirty of inactivity many intermediaries tolerate — a reason and
    not a measurement (ADR 0038 §11). Capped at a minute: a held connection is the same resource as
    a synchronous ``run``, and what *n* nodes cost a single-process uvicorn is to be measured.
    """

    @property
    def authorization_ttl(self) -> timedelta:
        return timedelta(seconds=self.authorization_ttl_seconds)

    @property
    def approval_ttl(self) -> timedelta:
        return timedelta(seconds=self.approval_ttl_seconds)

    @property
    def orphan_after(self) -> timedelta:
        return timedelta(seconds=self.task_orphan_after_seconds)

    @property
    def decision_ttl(self) -> timedelta:
        return timedelta(seconds=self.decision_ttl_seconds)

    @property
    def assignment_ttl(self) -> timedelta:
        return timedelta(seconds=self.assignment_ttl_seconds)

    @property
    def node_poll(self) -> timedelta:
        return timedelta(seconds=self.node_poll_seconds)

    @property
    def assignment_cap(self) -> timedelta:
        return timedelta(seconds=self.assignment_max_seconds)

    @field_validator("notes_scope")
    @classmethod
    def _a_well_formed_scope(cls, value: str) -> str:
        """A scope ELA cannot compare a path against stops the start-up, it is not repaired.

        The same syntax the catalogue requires of every scope entry (ADR 0010 §5): relative, no
        empty segment, no ``.`` or ``..``, no backslash. A malformed one would either be refused
        later by ``check_capability`` — with a message about a capability, to somebody who wrote
        a variable — or, worse, compared against a path and never match.
        """
        if not is_valid_scope_entry(value):
            raise ValueError(
                f"ELA_NOTES_SCOPE must be a relative path with no empty, '.' or '..' segment "
                f"and no backslash, not {value!r} (spec §29: the scope is what makes "
                "workspace.write_note LOW)"
            )
        return value

    @model_validator(mode="after")
    def _no_retired_setting(self) -> CoreSettings:
        """A retired variable stops ELA at start-up and says why (ADR 0037 §15)."""
        refuse_retired(self, prefix="ELA_")
        return self

    @model_validator(mode="after")
    def _the_silence_fits(self) -> CoreSettings:
        """The TTL of an assignment fits the three durations it answers to (ADR 0038 §5, §9).

        In the form of ADR 0023 §5: what would make a setting lie, or make ``recover()`` fail a
        task whose work is still out, stops the start-up with the reason, naming both variables.
        """
        ttl = self.assignment_ttl_seconds
        if ttl > self.decision_ttl_seconds:
            raise ValueError(
                f"ELA_ASSIGNMENT_TTL_SECONDS ({ttl}) must be at most ELA_DECISION_TTL_SECONDS "
                f"({self.decision_ttl_seconds}): an offer never outlives its decision, so beyond "
                "it the setting would never count — and a setting that does not count lies"
            )
        if ttl >= self.task_orphan_after_seconds:
            raise ValueError(
                f"ELA_ASSIGNMENT_TTL_SECONDS ({ttl}) must be below "
                f"ELA_TASK_ORPHAN_AFTER_SECONDS ({self.task_orphan_after_seconds}): otherwise "
                "recover() could fail as an orphan a task whose work is still out on a node"
            )
        if ttl > self.assignment_max_seconds:
            raise ValueError(
                f"ELA_ASSIGNMENT_TTL_SECONDS ({ttl}) must be at most ELA_ASSIGNMENT_MAX_SECONDS "
                f"({self.assignment_max_seconds}): the cap of a piece of work cannot be shorter "
                "than its first stretch"
            )
        return self


DEFAULT_NODE_CORE_URL: Final = "http://127.0.0.1:8351"
"""Where a node looks for the Core when nobody said otherwise: this machine (M12.3, dec. C).

ADR 0037 §2 gives ELA two addresses — loopback for the command line, the tailnet for the nodes —
and declares that without a tailnet address "a node does not reach ELA". That is about a
**remote** node: the middleware classifies by identity and never by address (``api/security.py``
compares ``(method, path)``, and ``request.client`` does not appear in it), so a node on the same
machine as the Core reaches it on loopback exactly as the command line does. A node on another
machine sets this to the tailnet address, and then the constraint of ADR 0037 §2 is about it.
"""

DEFAULT_NODE_RETRY_SECONDS: Final = 5.0
"""How long a node waits before asking again when nobody answered at the address.

The CLI does not retry — ``Unreachable`` and exit 3 — and that is right for a command and wrong
for a node: a command is a question a person asked and is waiting for, a node is a process whose
whole job is to be there when the Core comes back. To be measured against a real node (dec. K.2).
"""

DEFAULT_NODE_RETRY_CEILING: Final = 60
"""How many refused connections in a row before a node stops instead of waiting forever.

A ceiling and not a flag, for the reason ADR 0023 §3 gives about TTLs: "a TTL without a ceiling is
a door that can be left open forever by writing a big number". A node that never gives up on a
Core that is never coming back is a process nobody will notice is useless.
"""


class FilesystemSettings(BaseSettings):
    """Where ``fs.read`` and ``fs.write`` may work: a root, and **the list of the folders under it**
    that the user opens (M13.1 dec. A; M13.17, ADR 0074).

    **Neither has a default, and that is the decision.** The boundary is the *pair* — a relative
    scope alone names nothing on disk, a root alone is a house with no door — so ELA refuses to
    start until both are written, with one message naming both lines.

    **Since M13.17 the scope is a list**, one line of JSON as ``ELA_TERMINAL_PROGRAMS`` and
    ``ELA_BROWSER_SITES`` are: ``["Documents", "Desktop"]``. Each entry has the grammar of every
    scope (``is_valid_scope_entry``), and **no entry means «the whole root»** — who wants the home
    whole names its folders. **The line of yesterday is refused** (answer 35 of the review of its
    SPEC): ``ELA_FS_SCOPE=ELA`` and ``["ELA"]`` cannot be told apart without guessing — a folder
    may be named ``["ELA"]`` —, so a line that is not a list of JSON stops the start-up with the
    line to write instead, the user's own value inside it. **``[]`` is refused too** (answer 36):
    the scope opens at least one folder, and «no folder» is a state nobody asked for.

    The root is never created by ELA, and what it may and may not hold is in
    :meth:`Settings._a_root_that_is_not_ela_s_own`, derived rather than listed.
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    fs_root: Path | None = None
    """``ELA_FS_ROOT``: the directory ``fs.read`` and ``fs.write`` are relative to."""

    fs_scope: Annotated[list[str] | None, NoDecode] = None
    """``ELA_FS_SCOPE``: the folders under the root those two may touch, one line of JSON. Read
    as the raw text (``NoDecode``) and judged by :meth:`_a_list_of_json`: decoded the way the
    programs and the sites are, ``null`` would read as a missing line, in silence."""

    @field_validator("fs_scope", mode="before")
    @classmethod
    def _a_list_of_json(cls, value: object) -> object:
        """The raw line, as one list of strings: what is not one is refused with the line to
        write. A list handed by a constructor is taken as it is, and judged below."""
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text.startswith("["):
            written = json.dumps([text], ensure_ascii=False)
            raise ValueError(
                "since M13.17 the scope is a list of folders, one line of JSON. Write\n"
                f"    ELA_FS_SCOPE={written}\n"
                "for the folder this line named until now (M13.17)."
            )
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if not isinstance(parsed, list) or not all(isinstance(one, str) for one in parsed):
            raise ValueError(
                f"{text!r} is not a list of folders in JSON. Write the folders under ELA_FS_ROOT "
                f"ELA may touch as one line, for example\n    ELA_FS_SCOPE={SCOPE_EXAMPLE}"
            )
        return parsed

    @model_validator(mode="after")
    def _both_or_neither(self) -> FilesystemSettings:
        missing = [
            name
            for name, value in (("ELA_FS_ROOT", self.fs_root), ("ELA_FS_SCOPE", self.fs_scope))
            if value is None
        ]
        if missing:
            raise ValueError(
                "ELA cannot start without the folders it may read and write outside its "
                f"workspace: {' and '.join(missing)} "
                f"{'is' if len(missing) == 1 else 'are'} missing. Write both lines in .env, "
                "for example:\n"
                f"    ELA_FS_ROOT={ROOT_EXAMPLE}\n"
                f"    ELA_FS_SCOPE={SCOPE_EXAMPLE}\n"
                "The root is one folder, up to your home; the scope is the list of the folders "
                "under it that ELA may touch, one line of JSON — the first is where a command of "
                "the terminal starts. ELA does not choose them for you (M13.1, M13.17)."
            )
        assert self.fs_scope is not None  # noqa: S101 — said missing above
        if not self.fs_scope:
            raise ValueError(
                "ELA_FS_SCOPE is [], and the scope opens at least one folder: write the folders "
                f"under ELA_FS_ROOT that ELA may touch, for example ELA_FS_SCOPE={SCOPE_EXAMPLE}"
            )
        for entry in self.fs_scope:
            if not is_valid_scope_entry(entry):
                raise ValueError(
                    f"ELA_FS_SCOPE: {entry!r} is not a folder under the root. Each entry is a "
                    "relative path with no empty, '.' or '..' segment and no backslash: it is the "
                    "scope of fs.read and fs.write, and a scope ELA cannot compare a path against "
                    "protects nothing"
                )
        return self

    @property
    def root(self) -> Path:
        """The declared root, expanded and absolute. Never created here."""
        assert self.fs_root is not None  # noqa: S101 — the validator refuses the start-up
        return self.fs_root.expanduser().absolute()

    @property
    def scope(self) -> tuple[str, ...]:
        """The folders under the root, in the order written: the first is the terminal's."""
        assert self.fs_scope is not None  # noqa: S101 — the validator refuses the start-up
        return tuple(self.fs_scope)


ROOT_EXAMPLE: Final = "/Users/you"
SCOPE_EXAMPLE: Final = '["Documents", "Desktop"]'
"""What the messages and ``ela init`` teach (M13.17): the home as the root, and two folders of it.
``you``, never a name (ADR 0056)."""


class NodeFilesystemSettings(BaseSettings):
    """Where ``fs.read`` and ``fs.write`` may work **on a node**: ``ELA_FS_ROOT``, optional, and
    alone (M13.3, ADR 0048).

    **The same variable, a different obligation.** On the Core the root is required with its scope,
    because the scope is the user's boundary and the Guardian compares with it. A node has no
    Guardian and gains none: the scope stays one, the user's, on the Core, and each machine lays the
    relative path it approves on its own root. A node without a root builds neither tool and
    declares neither, and ``ela node run`` says so with one line — the tools have nothing to act on.

    What the root may not be or lie inside — and, since M13.17 (ADR 0074), what no read and no write
    of the node reaches when the root holds it — is derived from what the **node** uses to exist, in
    :meth:`NodeConfig._a_root_that_is_not_the_node_s_own`: a node has no database, no workspace and
    no captures, and it knows only its own settings.
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    fs_root: Path | None = None
    """``ELA_FS_ROOT``: the directory the node's ``fs.read`` and ``fs.write`` are relative to."""

    @property
    def root(self) -> Path | None:
        """The declared root, expanded and absolute, or ``None``. Never created here."""
        if self.fs_root is None:
            return None
        return self.fs_root.expanduser().absolute()


DEFAULT_TERMINAL_TIMEOUT_SECONDS: Final = 120
MAX_TERMINAL_TIMEOUT_SECONDS: Final = 900
"""How long ELA waits for a command, and the most it may be told to (M13.2 dec. 7).

**Not measured, and why** (ADR 0029 §14, ADR 0030 §14 want every timeout measured on its own work):
the work of a terminal is whatever program the user chooses, and it has no median. What is measured
is the other half — how long ELA takes, from the timeout, to have no process of the command's group
left —, once, in ADR 0047. The ceiling has the shape of the network knobs (``le=MAX``): a timeout
without one is a door left open by writing a big number."""
DEFAULT_TERMINAL_OUTPUT_MAX_BYTES: Final = 65536
MAX_TERMINAL_OUTPUT_MAX_BYTES: Final = 1048576
"""How much of each stream a result keeps — half the head, half the tail — and the most (dec. 8)."""

PROGRAMS_EXAMPLE: Final = '["usr/bin/git"]'


class TerminalSettings(BaseSettings):
    """What ``terminal.run`` may launch, and for how long (M13.2 dec. 7, 8, 16; ADR 0047).

    **``ELA_TERMINAL_PROGRAMS`` has no default, and ``[]`` is an answer.** ELA does not choose what
    may run on the user's machine, as it does not choose their folder (M13.1 dec. A): without the
    line ELA does not start, and the message says the line to write and that ``[]`` — no program —
    is admitted. One line of JSON, each program **relative to** ``/`` in the grammar of every scope.

    **At start-up only three things are refused**, each named with the entry and how to write it: an
    entry the grammar does not admit — a leading slash, a ``..`` —, a folder, which would admit
    everything in it, and a file that does not execute. **Nothing else** (Domanda 3 of M13.2): not
    the Python of ELA, not its tree or its ``.venv/bin`` — any interpreter admitted reaches the same
    things, and the defence is the question at every use (dec. 2) —, and not an entry that is not
    there, whose every call is refused before the question with ``terminal.no_program``.
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    terminal_programs: list[str] | None = None
    """``ELA_TERMINAL_PROGRAMS``: the scope of ``terminal.run``, one line of JSON."""
    terminal_timeout_seconds: Annotated[int, Field(gt=0, le=MAX_TERMINAL_TIMEOUT_SECONDS)] = (
        DEFAULT_TERMINAL_TIMEOUT_SECONDS
    )
    terminal_output_max_bytes: Annotated[int, Field(gt=0, le=MAX_TERMINAL_OUTPUT_MAX_BYTES)] = (
        DEFAULT_TERMINAL_OUTPUT_MAX_BYTES
    )

    @model_validator(mode="after")
    def _declared_and_runnable(self) -> TerminalSettings:
        if self.terminal_programs is None:
            raise ValueError(
                "ELA cannot start without the programs terminal.run may launch: "
                "ELA_TERMINAL_PROGRAMS is missing. Write it in .env as one line of JSON, each "
                "program relative to /, for example:\n"
                f"    ELA_TERMINAL_PROGRAMS={PROGRAMS_EXAMPLE}\n"
                "or, for no program at all — an answer, not an error:\n"
                "    ELA_TERMINAL_PROGRAMS=[]"
            )
        for entry in self.terminal_programs:
            refused = _not_a_program(entry)
            if refused is not None:
                raise ValueError(f"ELA_TERMINAL_PROGRAMS: {refused}")
        return self

    @property
    def programs(self) -> tuple[str, ...]:
        assert self.terminal_programs is not None  # noqa: S101 — the validator refuses the start-up
        return tuple(self.terminal_programs)

    @property
    def timeout_seconds(self) -> int:
        return self.terminal_timeout_seconds

    @property
    def output_max_bytes(self) -> int:
        return self.terminal_output_max_bytes


SITES_EXAMPLE: Final = '["example.com"]'

LOOPBACK_SUFFIX: Final = ".localhost"
"""The names a browser sends to this machine (RFC 6761 §6.3; M13.14, ADR 0068, answer 26 of the
review of its SPEC): ``SITE_PATTERN`` refuses ``localhost`` and admits ``app.localhost``, two
labels, which Chrome resolves to the loopback. Refused here, in the settings, and not in the
pattern: the schema of a capability is copied into what a policy was born under, and changing it
would stop the policies of the user from covering."""


def _as_the_volume_reads(path: Path) -> Path:
    """``path`` where it really leads, in the one spelling of its capitals: for the volume of a Mac
    ``~/.Claude`` is ``~/.claude``."""
    return Path(str(path.resolve()).casefold())


class ProjectSettings(BaseSettings):
    """Where the sessions that work on a project live (M14.7, ADR 0083 §3).

    Both have a default beside the capture store, for the reason of
    :func:`~ela.tools.settings.sessions_dir_beside`: a test that redirects ``ELA_CAPTURE_DIR``
    redirects these too. Both are ELA's own, and no tool of ELA reads or writes there. Empty is a
    line nobody wrote.
    """

    # What was written is in no error: in the place of the file of the key there may be the key.
    model_config = SettingsConfigDict(
        env_prefix="ELA_",
        env_file=".env",
        extra="ignore",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    projects_dir: Path | None = None
    """``ELA_PROJECTS_DIR``: a folder a project, with its copy and ELA's own repository of it."""
    claude_config_dir: Path | None = None
    """``ELA_CLAUDE_CONFIG_DIR``: where Claude Code keeps the login of the sessions of ELA and
    their records. Never the user's own ``~/.claude``."""
    claude_training_seen: str | None = None
    """``ELA_CLAUDE_TRAINING_SEEN``: what the user saw the last time they looked at the switch of
    their account that lets Anthropic train on what they send, and the day: ``on 2026-01-31``. ELA
    cannot see the switch, and shows this as what it is (ADR 0084 §7)."""

    github_token_file: Path | None = None
    """``ELA_GITHUB_TOKEN_FILE``: the file, ``0600``, with the user's key for GitHub: one limited
    to the repositories they chose (M14.7, ADR 0085 §3). ELA reads it at every use and keeps it
    nowhere. Without one no work of ELA goes to GitHub."""

    @field_validator("claude_training_seen")
    @classmethod
    def _what_was_seen(cls, value: str | None) -> str | None:
        if value is not None:
            SwitchSeen.read(value)
        return value

    @field_validator("github_token_file")
    @classmethod
    def _a_whole_path(cls, value: Path | None) -> Path | None:
        """**What was written is not repeated**: the easiest mistake here is to write the key."""
        if value is None:
            return None
        if not value.is_absolute():
            raise ValueError(
                "write here the path of the file with the key, and not the key: the whole path, "
                "from the first slash. ELA does not expand ~, and does not repeat what is there"
            )
        try:
            refuse_an_unspeakable_path(value)
        except ValueError as wrong:
            raise ValueError(
                "that is a path no fence can name, and every session has one that closes it: "
                f"{wrong}"
            ) from None
        return value

    @field_validator("projects_dir", "claude_config_dir")
    @classmethod
    def _a_folder_of_ela_s(cls, value: Path | None) -> Path | None:
        """Whole, and not in a repository's ``.git``, where Claude Code writes nothing."""
        if value is not None and not value.is_absolute():
            raise ValueError(
                f"{str(value)!r} is not an absolute path. Write the whole path of the folder, "
                "from the first slash: ELA does not expand ~"
            )
        if value is not None and ".git" in {part.casefold() for part in value.parts}:
            raise ValueError(f"{str(value)!r} is inside a .git: Claude Code writes nothing there")
        return value

    @model_validator(mode="after")
    def _not_the_user_s_own(self) -> ProjectSettings:
        if self.claude_config_dir is not None:
            theirs = _as_the_volume_reads(Path.home() / ".claude")
            chosen = _as_the_volume_reads(self.claude_config_dir)
            if chosen == theirs or theirs in chosen.parents or chosen in theirs.parents:
                raise ValueError(
                    "ELA_CLAUDE_CONFIG_DIR cannot be, hold or be inside your own ~/.claude: the "
                    "sessions of ELA have a login and a configuration of their own"
                )
        return self


class MemorySettings(BaseSettings):
    """Where the memory is (M15.4, ADR 0087 §1): one folder, optional, and only the Core's."""

    model_config = SettingsConfigDict(
        env_prefix="ELA_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    memory_dir: Path | None = None
    """``ELA_MEMORY_DIR``: the files ELA and the user both write. ELA makes it at the first gesture
    of the user, and never at a start."""

    @field_validator("memory_dir")
    @classmethod
    def _a_whole_path(cls, value: Path | None) -> Path | None:
        if value is not None and not value.is_absolute():
            raise ValueError(
                f"{str(value)!r} is not an absolute path. Write the whole path of the folder, "
                "from the first slash: ELA does not expand ~"
            )
        return value


class BrowserSettings(BaseSettings):
    """Which sites the browser of ELA may open (M13.4 form E, ADR 0052).

    **``ELA_BROWSER_SITES`` has no default, and ``[]`` is an answer** — the form of
    ``ELA_TERMINAL_PROGRAMS`` (M13.2 dec. 16): a boundary ELA chose for the user is a boundary
    nobody decided. One line of JSON, each entry **a host name and nothing else**, in the grammar
    the catalogue's schema and the tool read (``SITE_PATTERN``): no ``https://``, no port, no path,
    no capital; ``www.example.com`` is not ``example.com``, and each is declared on its own. An
    entry outside the grammar stops the start-up with its reason.

    **The browser's time is not here**: thirty seconds are a constant of the tool, shown by the
    question (decision 8 of the review of M13.4).
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    browser_sites: list[str] | None = None
    """``ELA_BROWSER_SITES``: the scope of ``browser.read`` and ``browser.act``, one line of
    JSON."""

    @model_validator(mode="after")
    def _declared_and_sites(self) -> BrowserSettings:
        if self.browser_sites is None:
            raise ValueError(
                "ELA cannot start without the sites its browser may open: ELA_BROWSER_SITES is "
                "missing. Write it in .env as one line of JSON, each site a host name without "
                "https://, for example:\n"
                f"    ELA_BROWSER_SITES={SITES_EXAMPLE}\n"
                "or, for no site at all — an answer, not an error:\n"
                "    ELA_BROWSER_SITES=[]"
            )
        for entry in self.browser_sites:
            if re.fullmatch(SITE_PATTERN, entry) is None:
                raise ValueError(
                    f"ELA_BROWSER_SITES: {entry!r} is not a host name. Write the name alone, in "
                    "lower case, such as 'example.com': no https://, no port, no path, and a name "
                    "that is not in ASCII in its punycode form (xn--…)"
                )
            if entry.endswith(LOOPBACK_SUFFIX):
                raise ValueError(
                    f"ELA_BROWSER_SITES: {entry!r} ends in {LOOPBACK_SUFFIX}, a name kept for this "
                    "machine: the browser of ELA opens sites of the network, never a page served "
                    "here — where ELA itself may be listening. Take it out of the list"
                )
        return self

    @property
    def sites(self) -> tuple[str, ...]:
        assert self.browser_sites is not None  # noqa: S101 — the validator refuses the start-up
        return tuple(self.browser_sites)


def _not_a_program(entry: str) -> str | None:
    """Why ``entry`` cannot be a program ELA launches, or ``None``: the three refusals, no more."""
    if not is_valid_scope_entry(entry) or "\0" in entry:
        written = entry.lstrip("/")
        hint = (
            f"write {written!r}"
            if entry.startswith("/") and is_valid_scope_entry(written)
            else "write the path after the first slash, for example 'usr/bin/git'"
        )
        return (
            f"{entry!r} is not a path relative to / without empty, '.' or '..' segments: {hint}. "
            "Programs are written relative to /, as a scope is"
        )
    resolved = os.path.realpath("/" + entry)
    try:
        mode = os.stat(resolved).st_mode
    except OSError:
        return None  # not there: it does not stop ELA, and every call of it asks nothing
    if stat.S_ISDIR(mode):
        return (
            f"{entry!r} is a folder, and a folder would admit every program in it: name the "
            "programs one by one"
        )
    if not stat.S_ISREG(mode) or not os.access(resolved, os.X_OK):
        return f"{entry!r} is not a file that executes"
    return None


CANDIDATES_VARIABLE: Final = "ELA_ELEVENLABS_CANDIDATES"
"""The line that fills the audition's catalogue: ``GET /voice`` names it when the catalogue is
empty, so that whoever reads ``ela voice`` learns what to write and where (M9.6, decision K)."""


class AuditionSettings(BaseSettings):
    """The voices an audition offers: chosen by whoever listens, written in their ``.env`` (M9.6).

    **Whoever chooses writes** (decision K, ADR 0056). Until M9.6 the catalogue was a tuple in the
    repository, the voices its author had chosen for their own ELA; now it is one line of JSON, an
    object ``{"<voice_id>": "<name>"}`` in the order the voices are heard — the order is kept, from
    the file and from the environment. **Empty by default, and the empty value is an empty
    catalogue**, as ``ELA_ELEVENLABS_VOICE_ID=`` is no voice: ``env_ignore_empty`` reads it before
    the JSON parser would refuse it. An empty catalogue is not an error — ``ela voice`` says so and
    names this line —, and the configured voice speaks as before. Malformed JSON, or a value that
    is not an object of names, stops the start-up with the variable named.

    **A section of its own, and only the Core's**: not in ``ElevenLabsSettings``, which a node
    reads too (:class:`NodeConfig`). The audition is the Core's, and a malformed line of its
    catalogue must not stop ``ela node run`` on a machine that never runs one.
    """

    model_config = SettingsConfigDict(
        env_prefix="ELA_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    elevenlabs_candidates: dict[str, str] = Field(default_factory=dict)
    """``ELA_ELEVENLABS_CANDIDATES``: the voices to try, one line of JSON."""

    @property
    def catalogue(self) -> tuple[tuple[str, str], ...]:
        """The voices as ``(voice_id, name)``, in the order they were written."""
        return tuple(self.elevenlabs_candidates.items())


class SpendingSettings(BaseSettings):
    """The month's spending cap on the model's key, in dollars (§30; M14.1, ADR 0057).

    **One line, written by whoever pays** (decision A): ``ELA_SPENDING_CAP_USD``, in dollars like
    the price list and the console, below the monthly limit of the organization — the second cap,
    on the Billing page of the console (ADR 0057 §1, revised on 2026-10-07) — with a margin. No
    number of the author's is here: the default is **no cap**, and
    without a cap no call that spends goes out (decision B), with a reason that names this line.
    ELA starts the same: a missing cap is a configuration, and every call that would spend says so.

    **Zero is a cap**: nothing is spent. Empty is no cap, as an empty key is no key
    (``env_ignore_empty``). A value that is not a finite amount of at least zero stops the start-up
    with the variable named.

    **A section of its own, and only the Core's**: a node has no cap of its own — it spends only
    what the Core reserved for the work it sends (decision B) —, so :class:`NodeConfig` does not
    read this, and the price list's sections (``AnthropicSettings``) do not hold it either.
    """

    model_config = SettingsConfigDict(
        env_prefix="ELA_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    spending_cap_usd: Annotated[Decimal, Field(ge=0, allow_inf_nan=False)] | None = None
    """``ELA_SPENDING_CAP_USD``: the most the month may spend on the model's key, in dollars."""


PROFILE_VARIABLE: Final = "ELA_BROWSER_PROFILE_DIR"
VAULT_VARIABLE: Final = "ELA_VAULT_PROGRAM"
TERMINAL_VARIABLE: Final = "ELA_TERMINAL_PROGRAMS"
VAULT_PROGRAM_VARIABLE: Final = "ELA_VAULT_PROGRAM"

COPIED_ELSEWHERE: Final = ("Library/Mobile Documents", "Library/CloudStorage")
"""The two folders of a macOS home whose contents leave the machine — iCloud Drive, and what the
providers of File Provider keep in step —, relative to the home. A home that has neither refuses
nothing: the comparison is between places, and is the same on every system."""


def a_profile_folder(value: Path | None) -> Path | None:
    """The line ``ELA_BROWSER_PROFILE_DIR``, as the Core and a node read it alike: an absolute path,
    and not a link — nothing is made here."""
    if value is None:
        return None
    if not value.is_absolute():
        raise ValueError(
            f"{str(value)!r} is not an absolute path. Write the whole path of the folder, "
            "from the first slash: ELA does not expand ~ and does not choose where your "
            "sessions are kept"
        )
    # A junction is a link (ADR 0048 §4): ``is_symlink`` does not see one on Windows.
    if value.is_symlink() or value.is_junction():
        raise ValueError(
            f"{value} is a symbolic link (-> {value.readlink()}). The folder that holds the "
            "sessions of your accounts is named by the path it really has: write that one"
        )
    return value


class AccountSettings(BaseSettings):
    """The browser with the user's accounts: the folder of its profile, and the program of the
    vault (M13.9, ADR 0063; decisions 16d and 35).

    **Both optional, and neither has a default**: ELA does not invent a place for credentials, nor
    a program to hand the vault's key to. Without them ELA starts the same — a missing line is a
    configuration, and every call that needs it says so before the question, with the line to
    write (``browser.profile_undeclared``, ``vault.undeclared``): the form of
    ``ELA_SPENDING_CAP_USD``. Empty is a line nobody wrote (``env_ignore_empty``).

    **What is refused here** is what can be read off the line alone: a folder or a program that is
    not written as an absolute path — ``~`` is not expanded, and a bare name is never looked up in
    the ``PATH`` —, and a folder that is a link. **Where the folder is** is asked by
    :meth:`Settings._a_profile_that_stays_where_it_is`, which knows the other sections.

    **Nothing is looked at beyond that, and nothing is made.** The folder is created, ``0700``,
    the first time its adapter looks at it — a use of the browser, or a look at who holds it:
    ``GET /browser``, a capture, a listening —, and one found wider or somebody else's is refused
    then (``browser.profile_unsafe``); a program that is not there is ``vault.no_program``, and its
    identity is fixed by the tools when ELA starts.

    **A section of its own, and only the Core's**: the profile and the vault's key never travel to
    a node, so :class:`NodeConfig` does not read this, and a line the Core would refuse does not
    stop ``ela node run``. ***Since M13.11*** (S2, 2; ADR 0079): a Windows node has **a profile of
    its own**, read from its own ``.env`` by :class:`NodeProfileSettings` — never this section,
    never the vault's program, and never a copy of the Core's folder.
    """

    model_config = SettingsConfigDict(
        env_prefix="ELA_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    browser_profile_dir: Path | None = None
    """``ELA_BROWSER_PROFILE_DIR``: where the browser keeps the sessions of the user's accounts."""
    vault_program: str | None = None
    """``ELA_VAULT_PROGRAM``: the vault's own program (``bw``), as an absolute path."""

    @field_validator("browser_profile_dir")
    @classmethod
    def _an_absolute_folder_that_is_not_a_link(cls, value: Path | None) -> Path | None:
        return a_profile_folder(value)

    @field_validator("vault_program")
    @classmethod
    def _an_absolute_path(cls, value: str | None) -> str | None:
        if value is not None and not Path(value).is_absolute():
            raise ValueError(
                f"{value!r} is not an absolute path. Write the whole path of the vault's "
                "program, from the first slash: ELA never looks a program up in the PATH, and "
                "this one receives the key of your vault"
            )
        return value


UNNAMED_MACHINE: Final = "node"
"""The name of a node whose system says no name of its own — ``platform.node`` may answer an empty
string."""
NODE_NAME_MOST: Final = 64
"""How long a name of a node is, at most: the bound of :data:`~ela.domain.NODE_NAME_PATTERN`."""
_OUTSIDE_A_NAME: Final = re.compile(r"[^\w .'()-]")


def machine_name() -> str:
    """The machine's own name, as the system says it (``platform.node``), **made a name a node may
    declare** (M13.11, ADR 0075 §6): every character outside :data:`~ela.domain.NODE_NAME_PATTERN`
    becomes ``-``, what is past :data:`NODE_NAME_MOST` is cut, and a machine with no name is
    :data:`UNNAMED_MACHINE`. **A name that is already one is left as it is.**

    The default is the system's, and a Core or a node does not refuse to start because of a name
    it did not write: a section of the Core's settings too, ``NodeSettings`` is read at every
    start-up. The giro 48566618110 met a runner of macOS named with 91 characters. Only a name
    written by hand in ``ELA_NODE_NAME`` is refused, and said at start-up.
    """
    named = _OUTSIDE_A_NAME.sub("-", platform.node())[:NODE_NAME_MOST]
    return named or UNNAMED_MACHINE


def name_said(node: NodeSettings) -> str | None:
    """**What ``ela node run`` says when the name it declares is the machine's, adapted** (M13.11,
    answer 309): the name of the machine as the system says it, and the name this node declares —
    the «where» of the questions of its steps. ``None`` for a name written in ``ELA_NODE_NAME``,
    and for a machine's name that was already one."""
    if "node_name" in node.model_fields_set:
        return None
    machine = platform.node()
    if node.node_name == machine:
        return None
    return (
        f"The name of this machine, {machine!r}, is outside the grammar of a node's name: this "
        f"node declares itself {node.node_name!r}, the name its questions say. Write "
        "ELA_NODE_NAME in the .env to choose another."
    )


class NodeSettings(BaseSettings):
    """What a node reads from the environment, from ``ELA_NODE_*`` (M12.3).

    A section like every other, and it lives here rather than beside the node's code for the same
    reason all of them do: ``ela init`` writes ``.env.example`` from one list, and a variable ELA
    reads from somewhere else is a variable nobody documents. **The secret is not here** — it is in
    the node's state file, because an environment variable is visible in ``ps`` and lands in the
    shell's history, which is the reason ADR 0024 §2 gives for refusing ``--token``.
    """

    model_config = SettingsConfigDict(env_prefix="ELA_", env_file=".env", extra="ignore")

    node_core_url: Annotated[str, Field(min_length=1)] = DEFAULT_NODE_CORE_URL
    node_state_dir: Path = Field(default_factory=lambda: ela_home())
    """Where the node keeps its id and its secret: beside the database, never inside the workspace.

    The workspace is what §23 calls synchronised, and a secret in a folder something may one day
    sync leaves the machine without anybody having decided it (ADR 0029 §1, the same reason
    ``ELA_CAPTURE_DIR`` has).
    """
    node_name: Annotated[str, Field(pattern=NODE_NAME_PATTERN)] = Field(
        default_factory=machine_name
    )
    """What ``ela device list`` shows. The machine's own name by default, because a name a program
    invented is a name nobody recognises in a list of three. **Limited** since M13.11 (ADR 0075
    §6): it is the only «where» of the question of a step placed on this node — the Core refuses a
    name outside :data:`~ela.domain.NODE_NAME_PATTERN`, and the node says so at start-up instead of
    being refused at its announcement."""
    node_performance: PerformanceClass = PerformanceClass.UNKNOWN
    """What the node claims of its own power, and it claims nothing by default.

    ``UNKNOWN`` is the only honest answer a node can give about itself without measuring: the fake
    node says ``HIGH`` because it is built to win on points, which is right for a fake and would be
    a pretension in a real one. A variable rather than a fixed ``UNKNOWN`` because dec. K.3 has to
    make this node win *and* lose to measure the weights of §17.
    """
    node_retry_seconds: Annotated[float, Field(gt=0)] = DEFAULT_NODE_RETRY_SECONDS
    node_retry_ceiling: Annotated[int, Field(gt=0)] = DEFAULT_NODE_RETRY_CEILING
    node_browser: bool = False
    """Whether this node builds the tools of the browser (M13.11, ADR 0075; answer 275): **a line
    the user writes once, on that machine** — the browser on a machine is turned on there, by
    whoever uses it. Without it the node builds none, and ``ela node run`` says so in one line;
    with it, the node builds ``browser.read`` and ``browser.act`` if the browser is there at
    start-up — on Windows the installed Chrome, elsewhere the browser of the lock —, and on Windows,
    with ``ELA_BROWSER_PROFILE_DIR``, the two with your accounts (ADR 0079). And before it,
    the privacy of the task: a step goes to a node only from a task that declares it may
    travel."""


def refuse_the_root(root: Path, own: Mapping[str, Path], *, home: Path) -> None:
    """Refuse a root that is a link, that is not a directory, that **is or lies inside** one of
    ``own`` — what the process uses to exist, resolved —, or that **holds the home of who uses ELA
    and is not it** (M13.1 dec. F; M13.3 for a node; M13.17, ADR 0074).

    One text for the Core and for a node, so the two cannot say the rule differently: the list of
    what the root may not be is each one's own, derived from its settings, and the sentences are
    these. A ``ValueError``, which the settings turn into the message that names the variable.

    **Since M13.17 a root may hold what ELA uses to exist** — the home holds ``~/.ela``, and the
    root may be the home (STATO 5.15). The direction «holds» left this check: what keeps those
    places out of every read and write is the check at every use, ``path.ela_s_own``, which became
    the first line and the only one. What stays refused is a root that *is* or *lies inside* one of
    them — the root ELA would read and write would be its own state —, and **a root above the
    home**: the folders ELA may touch reach at most up to it. ``home`` is passed, never read here:
    ``Path.home()`` of the caller, which a test injects.

    **Where a place is, is asked of the volume** (M13.14, ADR 0068):
    :func:`~ela.tools.paths.within`.
    """
    # A junction is a link (M13.3, ADR 0048 §4): ``is_symlink`` does not see one on Windows.
    if root.is_symlink() or root.is_junction():
        raise ValueError(
            f"ELA_FS_ROOT is a symbolic link ({root} -> {root.readlink()}). ELA refuses to "
            "walk through a link to reach your files (§33), so every read and write under it "
            "would fail one by one with path.symlink. Point ELA_FS_ROOT at the real "
            "directory. On macOS this is what ~/Documents becomes when iCloud Drive's "
            "'Desktop & Documents Folders' is on."
        )
    if not root.is_dir():
        raise ValueError(
            f"ELA_FS_ROOT does not exist, or is not a directory: {root}. ELA never creates "
            "this folder — it is yours, not ELA's — so make it, or point the variable at one "
            "that is already there."
        )
    resolved = root.resolve()
    for what, place in own.items():
        if within(resolved, place):
            raise ValueError(
                f"ELA_FS_ROOT ({resolved}) is, or lies inside, {what} ({place}). The folder ELA "
                "may read and write for you cannot be one ELA uses to exist: fs.write is HIGH, and "
                "HIGH is not a permission to edit ELA's own state (M13.1). Choose a folder of your "
                "own, up to your home."
            )
    yours = home.expanduser().absolute().resolve()
    if within(yours, resolved) and not within(resolved, yours):
        raise ValueError(
            f"ELA_FS_ROOT ({resolved}) holds your home ({yours}): the folders ELA may touch "
            "reach at most up to your home (M13.17). Write your home, a folder inside it, or a "
            "folder elsewhere that does not hold it."
        )


def refuse_the_folders(
    root: Path, entries: Sequence[str], own: Mapping[str, Path], *, limit: float
) -> None:
    """Refuse an entry of the scope that does not open a folder of the user's (M13.17, ADR 0074;
    decisions 6, 13 and 51 of its blocks): one that is not there, is a file, a link or goes
    through one, that the system does not let ELA look at or does not answer for, or that **is or
    lies inside** a place of ELA's — it would open nothing, every use there being
    ``path.ela_s_own``. An entry may hold a place of ELA's: every use refuses it.

    **The look is the one every use takes**, :func:`~ela.tools.paths.classify`, and the folder is
    **opened as a folder and closed, without reading a name** (decision 51): so a permission the
    system withholds is met here, with the person who started ELA in front of it, and not later
    under a policy with nobody there. Each look has the guard's limit
    (:func:`~ela.tools.disk.within_the_limit`). **A belief of the start-up**: every use looks again.
    """
    looked_root = root.resolve()
    for entry in entries:
        try:
            refused = within_the_limit(
                _the_look_at(looked_root, entry), f"ELA_FS_SCOPE: {entry!r}", limit=limit
            )
        except DiskSilent as silent:
            raise ValueError(str(silent)) from None
        if refused is not None:
            raise ValueError(f"ELA_FS_SCOPE: {entry!r} {refused}")
        folder = (looked_root / entry).resolve()
        for what, place in own.items():
            if within(folder, place):
                raise ValueError(
                    f"ELA_FS_SCOPE: {entry!r} is, or lies inside, {what} ({place}): it would open "
                    "nothing — every read and write there is refused as ELA's own. Take it out of "
                    "the list."
                )


PERMISSION_IS_THE_TERMINAL_S: Final = (
    "The permission is the terminal's, not ELA's: on macOS give it to the program you started ELA "
    "from, in System Settings › Privacy & Security › Files and Folders, and start ELA again."
)
"""What ELA says of a folder the system does not let it look at (M13.17; decision 13): what the
system answered, and where the permission is given. ELA asks for none, goes around none and keeps
none (ADR 0029 §16: the permission is the responsible process's)."""


def _the_look_at(root: Path, entry: str) -> Callable[[Gone], str | None]:
    """The work the guard runs for one entry: :func:`_a_folder_to_open`, bound to it."""
    return lambda _: _a_folder_to_open(root, entry)


def _a_folder_to_open(root: Path, entry: str) -> str | None:
    """Why ``root / entry`` is no folder to open, or ``None``: in the guard's thread."""
    problem = classify(root, entry)
    if problem is None:
        return "is a file, not a folder: the scope opens folders."
    if problem.code == PATH_MISSING:
        return (
            f"is not under ELA_FS_ROOT ({root / entry} does not exist): ELA never creates a "
            "folder you open. Make it, or take it out of the list."
        )
    if problem.code == PATH_UNREACHABLE:
        return f"{problem.reason}: the system did not let ELA look. {PERMISSION_IS_THE_TERMINAL_S}"
    if problem.code != PATH_IS_DIRECTORY:
        return f"{problem.reason}: the scope opens folders under the root, never through a link."
    try:
        with os.scandir(root / entry):
            pass
    except PermissionError as error:
        return (
            f"cannot be opened ({type(error).__name__}): the system did not let ELA look. "
            f"{PERMISSION_IS_THE_TERMINAL_S}"
        )
    except OSError as error:
        return f"cannot be opened as a folder ({type(error).__name__})."
    return None


def refuse_the_vault_program(program: str, terminal: Sequence[str]) -> None:
    """Refuse a configuration in which **the vault's program is one of the terminal's** (M13.9c,
    ADR 0066 §3): the vault's adapter launches it with a closed list of commands (ADR 0063 §2), and
    a program of the terminal is launched with the arguments of a plan (ADR 0047) — declared in
    both, the closed list would be a defence the terminal steps around.

    **By identity, not by name** (answer 18 of the review of M13.9c):
    :func:`~ela.tools.programs.same_program`, the comparison the launch makes too — the same
    resolved path, or the same file under a second name; a copy in another file is another
    program, and is not recognised (declared in ADR 0066).

    **A check of the start-up, and so a belief about the launch** (decision 28 of the review after
    the red CI of ``56c672c``): a program that is not there now cannot be compared by identity, and
    what a path leads to changes after. This refuses the configuration somebody can see is wrong
    today; what decides a launch is asked at the launch (``ela.tools.programs.Programs``). A
    ``ValueError`` whose sentence names both variables: a check of the whole configuration, with
    no field to point at."""
    for entry in terminal:
        if same_program("/" + entry, program):
            raise ValueError(
                f"{VAULT_VARIABLE} ({program}) is also a program of {TERMINAL_VARIABLE} "
                f"(/{entry}). The vault's program is launched by the vault's adapter alone, with "
                "its closed list of commands; a program of the terminal is launched with the "
                f"arguments of a plan. Take it out of {TERMINAL_VARIABLE}."
            )


def refuse_the_profile(
    profile: Path, *, tree: Path, home: Path, theirs: Mapping[str, Path]
) -> None:
    """Refuse a folder for the browser's profile that sits inside ``tree`` — ELA's own code — or
    inside one of the folders of ``home`` whose contents leave the machine, or that holds or sits
    inside one of ``theirs`` (M13.9, decision 35). Every place is compared **resolved**: a folder
    reached through a link is where the link leads. **And where a folder is, is asked of the
    volume** (:func:`~ela.tools.paths.within`): a spelling is not a place.

    A ``ValueError`` whose sentence names the variable: it is a check of the whole configuration,
    and has no field to point at.
    """
    resolved = profile.resolve()
    if within(resolved, tree):
        raise ValueError(
            f"{PROFILE_VARIABLE} ({resolved}) is inside ELA's own source tree ({tree}). The "
            "sessions of your accounts do not live in a folder that a version control system "
            "reads and an editor indexes: choose one outside it, such as a folder beside the "
            "node's secret."
        )
    for copied in COPIED_ELSEWHERE:
        place = (home / copied).resolve()
        if within(resolved, place):
            raise ValueError(
                f"{PROFILE_VARIABLE} ({resolved}) is inside ~/{copied}: what is kept there "
                "leaves this machine, and the sessions of your accounts would leave with it. "
                "Choose a folder that stays here."
            )
    for what, place in theirs.items():
        if within(resolved, place) or within(place, resolved):
            raise ValueError(
                f"{PROFILE_VARIABLE} ({resolved}) and {what} ({place}) contain one another. The "
                "folder that holds the sessions of your accounts is neither inside a folder ELA "
                "fills and sweeps, nor around one: choose a folder of its own."
            )


def refuse_the_memory(
    folder: Path, *, tree: Path | None, home: Path, theirs: Mapping[str, Path]
) -> None:
    """Refuse a folder for the memory that a version control system would read, that would leave
    this machine by itself, or that is mixed with one ELA fills and empties (M15.4, ADR 0087 §1).
    Every place is asked of the volume, as for the profile."""
    resolved = folder.resolve()
    if tree is not None and within(resolved, tree):
        raise ValueError(f"ELA_MEMORY_DIR ({resolved}) is inside ELA's own source tree ({tree}).")
    for copied in COPIED_ELSEWHERE:
        if within(resolved, (home / copied).resolve()):
            raise ValueError(
                f"ELA_MEMORY_DIR ({resolved}) is inside ~/{copied}: what is kept there leaves this "
                "machine, and what ELA remembers of you would leave with it."
            )
    for what, place in theirs.items():
        if within(resolved, place) or within(place, resolved):
            raise ValueError(
                f"ELA_MEMORY_DIR ({resolved}) and {what} ({place}) contain one another: choose a "
                "folder of its own."
            )


def _sqlite_file(db_url: str) -> Path | None:
    """The file a sqlite URL names, or ``None`` when the database is not a file at all."""
    prefix = "sqlite:///"
    if not db_url.startswith(prefix):
        return None
    rest = db_url[len(prefix) :]
    return None if rest in {"", ":memory:"} else Path(rest)


def env_file() -> Path | None:
    """The ``.env`` this process would read, when there is one: ``None`` when nobody wrote it."""
    env = env_path()
    return env if env.exists() else None


def env_path() -> Path:
    """The ``.env`` of the folder this process starts from, **whether or not it is there**
    (M13.17, ADR 0074; answer 39): one written after the start-up is the one the next start reads,
    and no read or write of ELA reaches it."""
    return Path(".env").absolute()


THE_ENV: Final = "the .env ELA read"
"""The name of the ``.env`` among ELA's places: the one of the folder ELA starts from — read at
this start, or at the next one."""

DATABASE_JOURNAL: Final = ("-wal", "-shm", "-journal")
"""What SQLite keeps beside the file of the database (``PRAGMA journal_mode=WAL``, ADR 0006 §12):
its journal, which is the database as much as the file is (M13.17; answer 39)."""


def _ela_source_tree() -> Path:
    """Where ELA's own code lives: a directory somebody could edit.

    The package's parent — ``src/`` in a checkout, ``site-packages`` in an install — and the
    checkout's root when there is a ``pyproject.toml`` above it. Not a constant: it is asked of
    the module, so it is right wherever ELA is running from.
    """
    package = Path(ela.__file__).resolve().parent
    checkout = package.parent.parent
    if (checkout / "pyproject.toml").exists():
        return checkout
    return package.parent


ELA_S_HOME: Final = "ELA's home"
PYTHON_ENVIRONMENT: Final = "the Python environment ELA runs in (sys.prefix)"
PYTHON_INSTALLATION: Final = "the Python installation ELA runs on (sys.base_prefix)"
VAULT_PROGRAM_PLACE: Final = f"the program of your vault ({VAULT_PROGRAM_VARIABLE})"
VAULT_PROGRAM_TARGET: Final = (
    f"the file the program of your vault leads to ({VAULT_PROGRAM_VARIABLE})"
)
"""The names of the places M13.14 added to what ELA uses to exist (ADR 0068; decision 9, answers 27
and 32 of the review of its SPEC), as the refusal of a root says them."""


def _the_python_ela_runs_on() -> dict[str, Path]:
    """What this process loads its code from besides its own tree (answer 32): the environment it
    runs in, ``sys.prefix`` — a ``.venv`` —, and the installation it was made from,
    ``sys.base_prefix``, whose standard library the Guardian loads at the next start.

    **Asked of the process, like the source tree**, and only what the process loads: the program
    that launches ELA and the others of the ``PATH`` are not here — they are the first of the roads
    ADR 0068 declares. One function for the Core and for a node, so the two lists cannot name the
    Python differently."""
    return {PYTHON_ENVIRONMENT: Path(sys.prefix), PYTHON_INSTALLATION: Path(sys.base_prefix)}


class Settings(BaseModel):
    """Everything ELA reads from the environment, in one immutable object (ADR 0023 §2).

    Not a ``BaseSettings`` itself: it reads *through* the sections, not instead of them, and each of
    them stays constructible on its own — which is what keeps the tests that know one piece
    working, and keeps every validation next to the code it protects.
    """

    model_config = ConfigDict(frozen=True)

    persistence: PersistenceSettings
    workspace: WorkspaceSettings
    devices: DeviceSettings
    anthropic: AnthropicSettings
    routing: RoutingSettings
    api: ApiSettings
    core: CoreSettings
    perception: PerceptionSettings
    captures: CaptureSettings
    voice: VoiceSettings
    listen: ListenSettings
    """What ELA hears (M11.2). A section of its own and not part of ``perception``: that one
    watches the machine, this one opens a device and holds the fingerprint of what transcribes
    it."""
    elevenlabs: ElevenLabsSettings
    """The online voice (M11.3). A section of its own and not part of ``voice``: one is a switch
    and a helper on this machine, the other is a credential, a supplier and a bill."""
    audition: AuditionSettings
    """The voices an audition offers (M9.6): the user's choice, and only the Core's — a node reads
    ``elevenlabs`` and not this."""
    spending: SpendingSettings
    """The month's cap on the model's key (M14.1): only the Core's — a node has none."""
    ntfy: NtfySettings
    """The bell of the companion (M12.5 dec. E): a topic, which is a credential, and an address.

    Without a topic ELA is silent — that is a configuration and not a failure — and the iPhone
    still sees every question when the user opens the page."""
    context: ContextSettings
    filesystem: FilesystemSettings
    terminal: TerminalSettings
    """What ``terminal.run`` may launch and for how long (M13.2): required, and ``[]`` admitted."""
    browser: BrowserSettings
    """Which sites the browser may open (M13.4): required, and ``[]`` admitted."""
    projects: ProjectSettings
    """Where the sessions that work on a project live (M14.7): only the Core's."""
    memory: MemorySettings
    """Where the memory is (M15.4): only the Core's."""
    accounts: AccountSettings
    """The profile of the browser with the user's accounts and the vault's program (M13.9): both
    optional, without a default, and only the Core's — a node reads neither."""
    node: NodeSettings
    """What a node on this machine reads (M12.3). Held here so that ``.env.example`` and
    ``VARIABLES`` document it with everything else — the Core itself reads none of it."""

    @model_validator(mode="after")
    def _a_root_that_is_not_ela_s_own(self) -> Settings:
        """The declared root must not be, or sit inside, what ELA uses to exist, nor hold the
        user's home (M13.1 dec. F; M13.17, ADR 0074) — and every folder the scope opens is looked
        at, opened and closed, now (:func:`refuse_the_folders`).

        **The list is derived, not written**, so it cannot go stale the day a setting is added:
        it is what the other sections already say — the workspace of §23, the database and its
        journal, the captures and the audio and the sessions beside them, the folder where a node
        keeps its secret (ADR 0039 §6), the ``.env`` of the folder ELA starts from, and ELA's own
        source tree when it is reachable. **Since M13.17 the root may hold them** — the home holds
        ``~/.ela`` —, and every read and write refuses them (``path.ela_s_own``); a root *above*
        the home is refused, with a sentence of its own.

        The root is **resolved here and the answer is said out loud**: a root that does not exist,
        or that is a symbolic link — the shape ``~/Documents`` takes when iCloud's "Desktop &
        Documents" is on — stops the start-up with a sentence, instead of dying at every call with
        ``path.symlink`` and no explanation.
        """
        own = self.ela_s_own()
        refuse_the_root(self.filesystem.root, own, home=Path.home())
        refuse_the_folders(
            self.filesystem.root, self.filesystem.scope, own, limit=DISK_LIMIT_SECONDS
        )
        return self

    @model_validator(mode="after")
    def _a_profile_that_stays_where_it_is(self) -> Settings:
        """A declared profile is on this machine, outside ELA's code, and in a folder of its own
        (M13.9, decision 35).

        **What it may not touch is read off the other sections**, as for the root: ELA's source
        tree, the two folders of the home that macOS copies elsewhere, the workspace of §23 and the
        capture store. **The root is not in this list** (M13.17, ADR 0074): the profile is among
        what ELA uses to exist — :meth:`ela_s_own` —, so a root that is the profile or lies inside
        it is refused above, and **a profile inside the root is admitted at start-up and refused at
        every read and write**, ``path.ela_s_own``, like every place of ELA's under the root.
        **Beside the node's secret is allowed**: it is the place the guide proposes.
        """
        profile = self.accounts.browser_profile_dir
        if profile is not None:
            own = self.ela_s_own()
            refuse_the_profile(
                profile,
                tree=_ela_source_tree(),
                home=Path.home(),
                theirs={what: own[what] for what in ("the workspace", "the capture store")},
            )
        return self

    @model_validator(mode="after")
    def _a_memory_in_a_folder_of_its_own(self) -> Settings:
        """A declared memory is on this machine, outside ELA's code, and mixed with nothing (M15.4,
        ADR 0087 §1). The one nobody declared is beside the capture store, and stops no start."""
        if self.memory.memory_dir is not None:
            own = self.ela_s_own()
            refuse_the_memory(
                self.memory.memory_dir,
                tree=_ela_source_tree(),
                home=Path.home(),
                theirs={
                    what: own[what]
                    for what in (
                        "the workspace",
                        "the capture store",
                        "the folders of the projects",
                        "the login of the sessions on a project",
                    )
                },
            )
        return self

    @model_validator(mode="after")
    def _a_vault_program_that_is_not_the_terminal_s(self) -> Settings:
        """The vault's program is not one of the terminal's (M13.9c, ADR 0066 §3): only the
        vault's adapter launches it, with its closed list of commands."""
        program = self.accounts.vault_program
        if program is not None:
            refuse_the_vault_program(program, self.terminal.programs)
        return self

    @model_validator(mode="after")
    def _a_key_no_session_can_reach(self) -> Settings:
        """The key for GitHub is not where a session of a project reads or writes (M14.7, ADR 0085
        §3): the fences open those folders, and close the rest."""
        key = self.projects.github_token_file
        if key is not None:
            wanted = _as_the_volume_reads(key)
            for folder in (self.projects_dir, self.claude_config_dir, self.tools_dir):
                if _as_the_volume_reads(folder) in wanted.parents:
                    raise ValueError(
                        f"ELA_GITHUB_TOKEN_FILE is inside {str(folder)!r}, where the sessions of "
                        "the projects work: put the key somewhere else"
                    )
        return self

    @property
    def projects_dir(self) -> Path:
        """Where each project has its folder: declared, or beside the capture store."""
        return self.projects.projects_dir or self.captures.capture_dir.parent / "projects"

    @property
    def claude_config_dir(self) -> Path:
        """The configuration of the sessions on a project: declared, or beside the capture
        store."""
        return self.projects.claude_config_dir or self.captures.capture_dir.parent / "claude"

    @property
    def memory_dir(self) -> Path:
        """Where the memory is: declared, or beside the capture store."""
        return self.memory.memory_dir or self.captures.capture_dir.parent / "memoria"

    @property
    def training_seen(self) -> SwitchSeen | None:
        """What the user last saw of the switch of their account, if they told ELA."""
        written = self.projects.claude_training_seen
        return None if written is None else SwitchSeen.read(written)

    @property
    def tools_dir(self) -> Path:
        """Where ELA installs the program it carries for those sessions (ADR 0083 §3)."""
        return self.captures.capture_dir.parent / "tools"

    def ela_s_own(self) -> dict[str, Path]:
        """What ELA uses to exist, read off the settings that already name it and off the process:
        the places the root may not be or lie inside, and **the places no read and no write of ELA
        reaches**, under a yes or under a policy (M13.1 dec. F; M13.14, ADR 0068, decision 9;
        M13.17, ADR 0074). Public since M13.14: the composition hands this list to the tools.

        **Since M13.17** (answer 39 of the review of its SPEC) also the journal of the database —
        ``-wal``, ``-shm``, ``-journal`` beside its file —, the folders of the guided sessions,
        and **the ``.env`` of the folder ELA starts from even when there is none**: the next start
        reads the one written meanwhile. **Paths, not files that exist**: a place born after the
        start-up at its path is compared at every use, by its spelling and by the volume.

        Since M13.14 it holds also **ELA's home** (:func:`~ela.domain.ela_home`), whatever the
        sections say — a database moved elsewhere leaves the home where it is —; **the Python ELA
        runs on**, ``sys.prefix`` and ``sys.base_prefix`` (answer 32 of the review of its SPEC);
        and **the program of the vault**, when it is declared: the name it is written with, and the
        file it leads to when that is another one. Every place is resolved, the program's name
        only up to its folder — a link is a place of its own, and what it leads to is another.
        """
        state = self.node.node_state_dir.expanduser().absolute().resolve()
        places = {
            "the workspace": self.workspace.workspace_dir,
            "the capture store": self.captures.capture_dir,
            "the audio ELA sweeps at start-up": speech_dir_beside(self.captures.capture_dir),
            "the folders of the guided sessions": sessions_dir_beside(self.captures.capture_dir),
            "the folders of the projects": self.projects_dir,
            "the login of the sessions on a project": self.claude_config_dir,
            "the programs ELA carries for them": self.tools_dir,
            "the memory": self.memory_dir,
            "the folder a node keeps its secret in": state,
            ELA_S_HOME: ela_home(),
            THE_ENV: env_path(),
            **_the_python_ela_runs_on(),
        }
        # Those that may not be there: a database that is not a file, a ``.env`` nobody wrote, a
        # profile nobody declared. One loop rather than a condition each, so that "it is not
        # there" is one answer and not as many shapes of the same answer.
        profile = THE_PROFILE
        database = _sqlite_file(self.persistence.db_url)
        for what, place in (
            ("the key for GitHub", self.projects.github_token_file),
            ("the database", database),
            ("ELA's own source tree", _ela_source_tree()),
            (profile, self.accounts.browser_profile_dir),
        ):
            if place is not None:
                places[what] = place
        if database is not None:
            for suffix in DATABASE_JOURNAL:
                places[f"the journal of the database ({suffix})"] = database.with_name(
                    database.name + suffix
                )
        own = {what: place.expanduser().absolute().resolve() for what, place in places.items()}
        program = self.accounts.vault_program
        if program is not None:
            written = Path(program)
            named = written.parent.absolute().resolve() / written.name
            own[VAULT_PROGRAM_PLACE] = named
            leads = written.resolve()
            if leads != named:
                own[VAULT_PROGRAM_TARGET] = leads
        return own

    @classmethod
    def load(cls) -> Settings:
        """Read the environment (and ``.env``) once; :class:`ConfigurationError` if it is wrong.

        The sections are built here and nowhere else. A failure names the variable and what to do
        with it: whoever reads this message wrote the ``.env``, and a ``ValidationError`` dumped
        on a terminal is not an answer to them.

        The ``.env`` it reads is the one in the working directory, as every settings class of
        ELA already does: a test that must not see the developer's own runs from elsewhere.

        **Every section is read before anything is refused** (M13.2): a ``.env`` that misses the
        lines of two sections is told about both at once. Until M13.2 the first section that failed
        stopped the reading, and with ``ELA_TERMINAL_PROGRAMS`` beside ``ELA_FS_*`` the message
        would have named one required line and hidden the other.
        """
        sections: dict[str, type[BaseSettings]] = {
            "persistence": PersistenceSettings,
            "workspace": WorkspaceSettings,
            "devices": DeviceSettings,
            "anthropic": AnthropicSettings,
            "routing": RoutingSettings,
            "api": ApiSettings,
            "core": CoreSettings,
            "filesystem": FilesystemSettings,
            "terminal": TerminalSettings,
            "browser": BrowserSettings,
            "projects": ProjectSettings,
            "memory": MemorySettings,
            "accounts": AccountSettings,
            "perception": PerceptionSettings,
            "captures": CaptureSettings,
            "voice": VoiceSettings,
            "listen": ListenSettings,
            "elevenlabs": ElevenLabsSettings,
            "audition": AuditionSettings,
            "spending": SpendingSettings,
            "ntfy": NtfySettings,
            "context": ContextSettings,
            "node": NodeSettings,
        }
        built: dict[str, BaseSettings] = {}
        problems: list[str] = []
        for name, section in sections.items():
            try:
                built[name] = section()
            except ValidationError as invalid:
                problems.extend(_problems(invalid))
            except SettingsError as unreadable:
                raise ConfigurationError(cannot_read(unreadable)) from unreadable
        if problems:
            raise ConfigurationError(_NOT_CONFIGURED + "\n".join(problems))
        try:
            return cls(**built)  # type: ignore[arg-type]
        except ValidationError as invalid:
            raise ConfigurationError(explain(invalid)) from invalid


class NodeProfileSettings(BaseSettings):
    """**The folder of ELA's profile on a node** (M13.11, S2, 2; ADR 0079):
    ``ELA_BROWSER_PROFILE_DIR`` in the node's own ``.env`` — **a folder of that machine's, never a
    copy of the Core's** —, read with the Core's rule (:func:`a_profile_folder`). Optional: without
    it the node builds no tool «with your accounts», and ``ela node run`` says so. **Only this
    line**: the vault's program is the Core's alone, and so is the login (M13.21)."""

    model_config = SettingsConfigDict(
        env_prefix="ELA_", env_file=".env", extra="ignore", env_ignore_empty=True
    )

    browser_profile_dir: Path | None = None

    @field_validator("browser_profile_dir")
    @classmethod
    def _an_absolute_folder_that_is_not_a_link(cls, value: Path | None) -> Path | None:
        return a_profile_folder(value)


def _nobody_s_profile() -> NodeProfileSettings:
    return NodeProfileSettings(browser_profile_dir=None)


THE_PROFILE: Final = f"the profile of ELA's browser ({PROFILE_VARIABLE})"
"""How the folder of ELA's profile is named among the places ELA uses to exist — on the Core and on
a node alike."""
CHROME_DATA_OF_THE_USER: Final = ("Google", "Chrome")
"""Below the user's local data, on Windows: the data folder of the installed Chrome — **the profile
of whoever uses the PC**, which no read and no write of a node reaches (S2, 2; 267 (b))."""


class NodeConfig(BaseModel):
    """What a **node** reads from the environment: six sections, and not the Core's thirteen.

    A node is not a small ELA. It opens no API, so ``ELA_API_TOKEN`` — which :meth:`Settings.load`
    refuses to start without, because "ELA does not open an unauthenticated API" — is not its
    business; it keeps no database, no workspace, no captures, and it places nothing, so none of
    those sections say anything about it. A node that loaded the Core's ``Settings`` would be a
    process stopped by a missing token it never uses, on a machine where nothing of the Core is
    configured, which on a second machine is the normal case and not the exception.

    The precedent is ``cli/client.py``'s, in its own words: *"``ela health`` must not refuse to
    answer because ``ELA_MODEL_ROUTES`` has a typo in it, since that line is not about the question
    being asked."* Here the question being asked is "run as a node", and the six sections below
    are what that needs: its own cycle, the credentials of the four tools that travel everywhere,
    and — since M13.3 — the root of the two that travel only to a node that has one.
    """

    model_config = ConfigDict(frozen=True)

    node: NodeSettings
    anthropic: AnthropicSettings
    """The key is the **node's**: the order carries the call, never the credentials (M12.1 D1).

    A key travelling inside a work order would be a secret of the Core's on a machine that is not
    its own, which is §57 read backwards.
    """
    routing: RoutingSettings
    """And it must agree with the Core's, or the verification of ``model.complete`` fails whatever
    the node answered: the verifier recomputes the route with the **Core's** router and compares
    the provider the node reports (M12.2 dec. L). On one machine the two are the same ``.env`` and
    nobody notices; on two machines it is the first thing that breaks."""
    voice: VoiceSettings
    elevenlabs: ElevenLabsSettings
    filesystem: NodeFilesystemSettings
    """The node's root, when it has one (M13.3, ADR 0048): the sixth section, and optional."""
    profile: NodeProfileSettings = Field(default_factory=_nobody_s_profile)
    """The folder of ELA's profile on this node, when it has one (M13.11, S2, 2; ADR 0079): the
    seventh section, optional, and nobody's unless :meth:`load` reads it."""

    @model_validator(mode="after")
    def _a_root_that_is_not_the_node_s_own(self) -> NodeConfig:
        """A declared root obeys the Core's rules, derived from what **the node** uses to exist.

        The folder that holds the node's secret (ADR 0039 §6), the ``.env`` of the folder this
        process starts from — read now, or written for the next start (M13.17) —, and
        ELA's source tree when it is reachable: the Core's list less what a node does not have — a
        database, a workspace, the captures. Not a link, and never created by ELA.

        Since M13.14 (ADR 0068; answers 27 and 32 of the review of its SPEC) also **ELA's home**
        and **the Python the node runs on**, as on the Core; not the vault's program, because a
        node has no vault. The list is :meth:`own`, which the composition hands to the node's tool
        that writes.
        """
        root = self.filesystem.root
        if root is None:
            return self
        refuse_the_root(root, self.own(), home=Path.home())
        return self

    def own(self) -> dict[str, Path]:
        """What the node uses to exist, resolved: the places its root may not be or lie inside,
        and that no read and no write of the node reaches (M13.3; M13.14, ADR 0068; M13.17, ADR
        0074)."""
        own = {
            "the folder a node keeps its secret in": self.node.node_state_dir,
            ELA_S_HOME: ela_home(),
            "ELA's own source tree": _ela_source_tree(),
            THE_ENV: env_path(),
            **_the_python_ela_runs_on(),
            **self._the_profiles(),
        }
        return {what: place.expanduser().absolute().resolve() for what, place in own.items()}

    def _the_profiles(self) -> dict[str, Path]:
        """**The profiles a node keeps its hands off** (M13.11, S2, 2; ADR 0079): the folder of
        ELA's, when the node has one — as on the Core —, and, where the system names the user's
        local data (``LOCALAPPDATA``, Windows), **the data folder of the installed Chrome**, which
        holds the profile of whoever uses the PC and which a root in the home would reach."""
        places: dict[str, Path] = {}
        if self.profile.browser_profile_dir is not None:
            places[THE_PROFILE] = self.profile.browser_profile_dir
        local = os.environ.get("LOCALAPPDATA")
        if local:
            places["the data folder of the installed Chrome"] = Path(local).joinpath(
                *CHROME_DATA_OF_THE_USER
            )
        return places

    @classmethod
    def load(cls) -> NodeConfig:
        """Read the environment (and ``.env``) once; :class:`ConfigurationError` if it is wrong."""
        try:
            return cls(
                node=NodeSettings(),
                anthropic=AnthropicSettings(),
                routing=RoutingSettings(),
                voice=VoiceSettings(),
                elevenlabs=ElevenLabsSettings(),
                filesystem=NodeFilesystemSettings(),
                profile=NodeProfileSettings(),
            )
        except ValidationError as invalid:
            raise ConfigurationError(explain(invalid)) from invalid
        except SettingsError as unreadable:
            raise ConfigurationError(cannot_read(unreadable)) from unreadable


def explain(invalid: ValidationError) -> str:
    """A pydantic failure as one line per problem, each naming its ``ELA_`` variable.

    A whole-model check — the retired ``ELA_ANTHROPIC_MODEL`` is one — has no field to point at,
    and its own message already names what it is about: it is quoted as it stands.

    **A message of several lines is indented on all of them.** One problem is one block, and a
    block whose first line sits under «ELA is not configured:» while the rest runs flush left
    reads as two problems, the second of which nobody wrote — and these messages are read by a
    person who has just written a ``.env`` (M13.1 dec. R).
    """
    return _NOT_CONFIGURED + "\n".join(_problems(invalid))


_NOT_CONFIGURED: Final = "ELA is not configured:\n"


def _problems(invalid: ValidationError) -> list[str]:
    """One block per problem, each naming its variable and indented on every line."""
    lines = []
    for error in invalid.errors():
        message = error["msg"].removeprefix("Value error, ").replace("\n", "\n  ")
        location = error["loc"]
        lines.append(f"  {_variable(location)}: {message}" if location else f"  {message}")
    return lines


def cannot_read(unreadable: SettingsError) -> str:
    """A variable pydantic-settings could not parse at all — malformed JSON in a complex one.

    It is raised instead of a ``ValidationError`` and it talks about *fields*, so the field is
    turned back into the variable an operator actually set. Same voice as :func:`explain`: a
    configuration problem is a sentence, never a stack trace.
    """
    named = _FIELD.sub(lambda found: f'variable "{_variable((found.group(1),))}"', str(unreadable))
    return f"ELA is not configured:\n  {named.partition(' from source')[0]} (is it valid JSON?)"


def _variable(location: tuple[int | str, ...]) -> str:
    """The environment variable behind a field name: every settings class uses the prefix."""
    return "ELA_" + str(location[0]).upper()


def default_here(variable: str) -> str:
    """The default ELA uses for ``variable`` on this machine, as the value of one line of ``.env``
    (M10.3b): what ``ela init`` writes beside a variable whose default is not a constant — a path
    in the user's home, the machine's own name, the routing table of §25.

    Read from the field of its section, with its default factory called **now**: the value is the
    one ELA computes when the variable is absent, on the machine where this runs, and nothing is
    written twice. A value the settings read as JSON — a table, a route — is written as JSON, in the
    form they read back. A variable no section declares is a ``KeyError``.
    """
    for group in Settings.model_fields.values():
        section: Any = group.annotation
        for name, field in section.model_fields.items():
            if f"ELA_{name.upper()}" != variable:
                continue
            value = field.get_default(call_default_factory=True, validated_data={})
            if isinstance(value, str):
                return value
            if isinstance(value, Path):
                return str(value)
            return TypeAdapter(field.annotation).dump_json(value).decode()
    raise KeyError(variable)
