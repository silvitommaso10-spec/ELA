"""ADR 0036 and the code say the same thing about the listening (M11.2).

Two things live here rather than beside the feature they describe. The first is the dated debt of
§12 — a value in the audit's enum that nobody writes — kept honest by the smallest defence a debt
can have: an assertion that it was *still* unpaid, which turned round the day M12.1 paid it and now
asserts where the payment is written.

The second is the pin on today's totals, which this ADR takes over because it is the one that last
changed them.
"""

from __future__ import annotations

import ast
import functools
import re
from pathlib import Path

from ela.domain import AuditEventType
from tests.architecture.rules import RULES
from tests.architecture.violations import PACKAGE_ROOT
from tests.contracts.protocols import port_protocols
from tests.docs.test_adr_placement import _rules_up_to
from tests.docs.test_adr_ports import (
    INTRODUCING,
    documented_ports,
)

ADR_PATH = Path(__file__).resolve().parents[2] / "docs" / "adr" / "0036-listening.md"


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


@functools.cache
def _attributes_of_the_package() -> tuple[tuple[str, frozenset[str]], ...]:
    """For every module of ``src/ela`` but the one the enum is declared in, the names of attribute
    its code uses — **read once in a process** (M9.5, decision 77 of the review at ``ad1826c``):
    until 2026-11-17 every member of the enum read the whole package again, 38 × 189 trees for what
    one reading of each file says, and the test was the longest of the suite."""
    found = []
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        if path.name == "domain.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        names = frozenset(node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute))
        found.append((str(path.relative_to(PACKAGE_ROOT)), names))
    return tuple(found)


def writers_of(event: AuditEventType) -> list[str]:
    """Every module of ``src/ela`` that names ``event`` other than where the enum is declared.

    Read from the AST rather than by grep so that the answer is about code and not about prose: a
    docstring that mentions the member is not a writer, and this debt is precisely about the
    difference between naming a thing and doing it.
    """
    return [module for module, names in _attributes_of_the_package() if event.name in names]


def test_the_debt_of_paragraph_12_is_paid_and_a_decision_says_where() -> None:
    """The defence §12 asked for, turned round the day it was paid — as ADR 0035 §7's was in M11.2.

    ``PROVIDER_CALLED`` left the enum, with ``ERROR_RECORDED``, in M12.1 (D11): the milestone that
    added the next types of event, which is who §12 charged. §12 stays in this document — an ADR is
    immutable — and what keeps it honest now is that another decision says where the debt went: a
    debt that does not know it has been paid is the same species of lie as the value it described.
    """
    text = adr_text()
    paid = [
        path.name
        for path in sorted(ADR_PATH.parent.glob("0*.md"))
        if "Il debito di ADR 0036 §12, saldato" in path.read_text(encoding="utf-8")
    ]

    assert "PROVIDER_CALLED" not in AuditEventType.__members__
    assert "2026-09-10" in text
    assert "a carico di chi aggiungerà il prossimo `AuditEventType`" in text
    assert paid, "nothing but ADR 0036 says where its debt went"


def test_the_event_this_milestone_added_does_have_a_writer() -> None:
    """The other half of the debt: a type added here is a type something writes."""
    assert writers_of(AuditEventType.SENSOR_ACTIVATED) == ["executive/executor.py"]


def ports_before(*adrs: Path) -> set[str]:
    """Today's ports without the ones ``adrs`` introduced: what an older total is a claim about.

    Every later ADR that introduced a port is named, not only the next one: with M12.2's
    twenty-fifth, «ventitré» is the ports before both ADR 0037 and ADR 0038.
    """
    later = {
        port
        for adr in adrs
        for port in documented_ports(adr.read_text(encoding="utf-8"), INTRODUCING)
    }
    return {port.__name__ for port in port_protocols()} - later


def test_the_conseguenze_count_the_rules_and_the_ports_up_to_this_adr() -> None:
    """The pin on today's totals, which moves to the ADR that last changed them.

    The rules have moved on: M12.1 adds rules 46 and 47 before ADR 0037 is written (ADR 0030 §15,
    the defence before the room). So ADR 0036's «quarantacinque» is read the way ADR 0026's
    «trentuno» is (``test_adr_placement.py``): as a claim about the rules numbered up to 45, which
    each rule declares in its own docstring — history that stays checkable, not a total. The pin on
    today's number of rules moves to ADR 0037's test when that document exists. The ports moved
    with M12.1's twenty-fourth: «ventitré» is read as the ports before ADR 0037's `Port
    introdotti:`, and the pin on today's ports and capabilities is ADR 0037's test too.
    """
    conseguenze = adr_text().split("## Conseguenze", 1)[1]

    assert "**quarantacinque**" in conseguenze
    assert len(_rules_up_to(45)) == 45
    assert "**ventitré**" in conseguenze
    assert (
        len(
            ports_before(
                ADR_PATH.with_name("0037-node-identity.md"),
                ADR_PATH.with_name("0038-work-protocol.md"),
                ADR_PATH.with_name("0043-companion.md"),
                ADR_PATH.with_name("0047-terminal.md"),
                ADR_PATH.with_name("0048-travelling-action.md"),
                ADR_PATH.with_name("0052-browser.md"),
                ADR_PATH.with_name("0054-stopped-midway.md"),
                ADR_PATH.with_name("0060-guided-browser.md"),
                ADR_PATH.with_name("0063-browser-with-your-accounts.md"),
                ADR_PATH.with_name("0065-browser-steps.md"),
                ADR_PATH.with_name("0083-a-session-works-on-a-project.md"),
                ADR_PATH.with_name("0084-a-project-from-a-sentence-to-its-last-stage.md"),
                ADR_PATH.with_name("0085-the-work-goes-to-github.md"),
                ADR_PATH.with_name("0087-the-memory-in-the-files-of-the-person.md"),
                ADR_PATH.with_name("0088-ela-learns-from-what-is-said.md"),
            )
        )
        == 23
    )


def test_the_adr_names_the_rules_it_renamed_and_they_resolve() -> None:
    """``Regole rinominate:`` is how a rule changes without an older ADR being edited."""
    block = adr_text().split("`Regole rinominate:`", 1)[1].split("\n\n", 3)[1]
    rows = re.findall(r"^\| (\d+) \| `([a-z-]+)` \| `([a-z-]+)` \|", block, re.MULTILINE)

    assert {number for number, *_ in rows} == {"34", "35"}
    for _, old, new in rows:
        assert old not in RULES
        assert new in RULES
