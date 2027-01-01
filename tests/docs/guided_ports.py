"""The ports ADR 0060 introduced (M14.3), and the ones ADR 0063 did (M13.9): what the tests of the
ADRs before them take away to keep counting what their ADR saw. Read from the ADRs' own tables,
never written twice."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from tests.docs.test_adr_ports import INTRODUCING, documented_ports

GUIDED_ADR: Final = Path(__file__).resolve().parents[2] / "docs" / "adr" / "0060-guided-browser.md"
GUIDED_PORTS: Final = frozenset(
    documented_ports(GUIDED_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
assert GUIDED_PORTS, "ADR 0060 introduces ports"

ACCOUNTS_ADR: Final = GUIDED_ADR.with_name("0063-browser-with-your-accounts.md")
ACCOUNT_PORTS: Final = frozenset(
    documented_ports(ACCOUNTS_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
"""The ports ADR 0063 introduced (M13.9), read from its table in the same way: what the tests of
ADR 0060 and of the ADRs before it take away too."""
assert ACCOUNT_PORTS, "ADR 0063 introduces ports"

STEPS_ADR: Final = GUIDED_ADR.with_name("0065-browser-steps.md")
STEPS_PORTS: Final = frozenset(documented_ports(STEPS_ADR.read_text(encoding="utf-8"), INTRODUCING))
"""The ports ADR 0065 introduced (M13.10), read from its table in the same way: what the tests of
the ADRs before it take away to keep counting the ports their ADR saw."""
assert STEPS_PORTS, "ADR 0065 introduces ports"

PROJECTS_ADR: Final = GUIDED_ADR.with_name("0083-a-session-works-on-a-project.md")
STAGES_ADR: Final = GUIDED_ADR.with_name("0084-a-project-from-a-sentence-to-its-last-stage.md")
MEMORY_ADR: Final = GUIDED_ADR.with_name("0087-the-memory-in-the-files-of-the-person.md")
LEARNING_ADR: Final = GUIDED_ADR.with_name("0088-ela-learns-from-what-is-said.md")
LEARNING_PORTS: Final = frozenset(
    documented_ports(LEARNING_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
assert LEARNING_PORTS, "ADR 0088 introduces ports"
MEMORY_PORTS: Final = LEARNING_PORTS | frozenset(
    documented_ports(MEMORY_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
"""The ports ADR 0087 introduced (M15.4), read from its table in the same way, and the ones after
it: what the test of ADR 0085 takes away to keep counting the ports it saw."""
assert MEMORY_PORTS > LEARNING_PORTS, "ADR 0087 introduces ports"

GITHUB_ADR: Final = GUIDED_ADR.with_name("0085-the-work-goes-to-github.md")
GITHUB_PORTS: Final = MEMORY_PORTS | frozenset(
    documented_ports(GITHUB_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
"""The ports ADR 0085 introduced (M14.7), and the ones after it: what the test of ADR 0084 takes
away to keep counting the ports it saw."""
assert GITHUB_PORTS > MEMORY_PORTS, "ADR 0085 introduces ports"

STAGES_PORTS: Final = GITHUB_PORTS | frozenset(
    documented_ports(STAGES_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
"""The ports ADR 0084 introduced (M14.7), and the ones after it: what the test of ADR 0083 takes
away to keep counting the ports it saw."""
assert STAGES_PORTS > GITHUB_PORTS, "ADR 0084 introduces ports"

PROJECT_PORTS: Final = STAGES_PORTS | frozenset(
    documented_ports(PROJECTS_ADR.read_text(encoding="utf-8"), INTRODUCING)
)
"""The ports ADR 0083 introduced (M14.7), and the ones after it: what the tests of every ADR before
it take away to keep counting the ports theirs saw."""
assert PROJECT_PORTS > STAGES_PORTS, "ADR 0083 introduces ports"


def ports_without(later: frozenset[str]) -> frozenset[str]:
    """Today's ports less the ones that came ``later``: what the total of an older ADR is a claim
    about."""
    from tests.contracts.protocols import port_protocols

    return frozenset(port.__name__ for port in port_protocols()) - later


_ADDED: Final = re.compile(
    r"^\| `((?:browser|project|github|memory)\.\w+)` \| (?:LOW|MEDIUM|HIGH) \| ", re.MULTILINE
)
ACCOUNT_CAPABILITIES: Final = frozenset(
    _ADDED.findall(ACCOUNTS_ADR.read_text(encoding="utf-8").split("Capability aggiunte:", 1)[1])
)
"""The capabilities ADR 0063 added (M13.9), read from its own table of the catalogue: what the tests
of the ADRs before it take away to keep counting the catalogue their ADR saw."""
assert ACCOUNT_CAPABILITIES, "ADR 0063 adds capabilities"


FILES_ADR: Final = GUIDED_ADR.with_name("0066-browser-files.md")
FILE_CAPABILITIES: Final = frozenset(
    _ADDED.findall(FILES_ADR.read_text(encoding="utf-8").split("Capability aggiunte:", 1)[1])
)
"""The capabilities ADR 0066 added (M13.13), read from its own table of the catalogue in the same
way: what the tests of every ADR before it take away to keep counting the catalogue theirs saw."""
assert FILE_CAPABILITIES, "ADR 0066 adds capabilities"


LEARNS_ADR: Final = GUIDED_ADR.with_name("0088-ela-learns-from-what-is-said.md")
MEMORY_CAPABILITIES: Final = frozenset(
    _ADDED.findall(LEARNS_ADR.read_text(encoding="utf-8").split("Capability aggiunte:", 1)[1])
)
"""The capabilities ADR 0088 added (M15.4), read from its own table of the catalogue in the same
way: what the test of ADR 0085 takes away to keep counting the catalogue it saw."""
assert MEMORY_CAPABILITIES, "ADR 0088 adds capabilities"


GITHUB_CAPABILITIES: Final = MEMORY_CAPABILITIES | frozenset(
    _ADDED.findall(GITHUB_ADR.read_text(encoding="utf-8").split("Capability aggiunte:", 1)[1])
)
"""The capabilities ADR 0085 added (M14.7), and the ones after it: what the test of ADR 0084 takes
away to keep counting the catalogue it saw."""
assert GITHUB_CAPABILITIES > MEMORY_CAPABILITIES, "ADR 0085 adds capabilities"

PROJECT_CAPABILITIES: Final = GITHUB_CAPABILITIES | frozenset(
    _ADDED.findall(STAGES_ADR.read_text(encoding="utf-8").split("Capability aggiunte:", 1)[1])
)
"""The capabilities ADR 0084 added (M14.7), and the ones after it: what the tests of every ADR
before it take away to keep counting the catalogue theirs saw."""
assert PROJECT_CAPABILITIES > GITHUB_CAPABILITIES, "ADR 0084 adds capabilities"


def _catalogue_without(later: frozenset[str]) -> tuple[str, ...]:
    from ela.permissions import production_catalogue

    return tuple(spec.id for spec in production_catalogue().specs() if spec.id not in later)


def before_the_memory() -> tuple[str, ...]:
    """The catalogue as ADR 0085 saw it: today's, less what ADR 0088 added."""
    return _catalogue_without(MEMORY_CAPABILITIES)


def before_github() -> tuple[str, ...]:
    """The catalogue as ADR 0084 saw it: less what ADR 0085 added, too."""
    return _catalogue_without(GITHUB_CAPABILITIES)


def before_the_projects() -> tuple[str, ...]:
    """The catalogue as ADR 0066 and the ones after it saw it: less what ADR 0084 added, too."""
    return _catalogue_without(PROJECT_CAPABILITIES)


def before_the_files() -> tuple[str, ...]:
    """The catalogue as ADR 0063, ADR 0064 and ADR 0065 saw it: less what ADR 0066 added, too."""
    return _catalogue_without(PROJECT_CAPABILITIES | FILE_CAPABILITIES)


def before_the_accounts() -> tuple[str, ...]:
    """The catalogue as the ADRs up to ADR 0062 saw it: less what ADR 0063 added, too."""
    return _catalogue_without(PROJECT_CAPABILITIES | FILE_CAPABILITIES | ACCOUNT_CAPABILITIES)
