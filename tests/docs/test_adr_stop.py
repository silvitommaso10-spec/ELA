"""ADR 0054 and the running code describe the same stop (M6.3c).

§1 — the debt of the CI runner — has its own file, ``test_adr_ci_runner.py``. Here the rest: the two
halves of ``stop_point`` against production, the values of ``halt`` and their words, the rules the
ADR names against ``RULES``, the three exceptions of decision 1 against the test that holds them,
the measure of §13, and the totals of the Conseguenze — the pin on *today's* totals, taken over from
ADR 0052.
"""

from __future__ import annotations

import re
from pathlib import Path

from ela.cli.tasks import HALT_WORDS
from ela.domain import Halt
from ela.ports import ENVELOPE, QUESTION
from tests.architecture.rules import RULES
from tests.docs.test_adr_cli import coded_commands, commands_after_0056
from tests.docs.test_adr_composition import coded_routes, routes_after_0056
from tests.docs.test_adr_listening import ports_before
from tests.docs.test_adr_placement import _rules_up_to
from tests.executive.test_stop import EXCEPTIONS
from tests.tools.test_registry import _production

ROOT = Path(__file__).resolve().parents[2]
ADR_PATH = ROOT / "docs" / "adr" / "0054-stopped-midway.md"
# «la domanda» since 2026-12-10 (M13.11, the stop; ADR 0080 §3): the second value of the half on a
# node, for the tools of the browser that travel and have a point.
ROW = re.compile(r"^\| `([a-z_.]+)` \| (`[^`]+`|`None`) \| (la busta|la domanda|`None`) \|$")
HALT_ROW = re.compile(r"^\| `([A-Z_]+)` \| [^|]+ \| `([^`]+)` \|$")


def adr_text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    text = adr_text()
    start = text.index(f"\n### {number}. ")
    end = text.find("\n### ", start + 1)
    return text[start : text.index("\n## ", start) if end == -1 else end]


def conseguenze() -> str:
    text = adr_text()
    return text[text.index("## Conseguenze") :]


def test_the_table_of_the_two_halves_is_production(tmp_path: Path) -> None:
    guided = ADR_PATH.with_name("0060-guided-browser.md").read_text(encoding="utf-8")
    accounts = ADR_PATH.with_name("0063-browser-with-your-accounts.md").read_text(encoding="utf-8")
    files = ADR_PATH.with_name("0066-browser-files.md").read_text(encoding="utf-8")
    # The rows of the browser that travels (M13.11, ADR 0075 §2): read last, so its row of
    # ``browser.read`` and ``browser.act`` is the one that holds — the table of ADR 0054 §3 stays
    # as it was written, revised openly.
    node = ADR_PATH.with_name("0075-the-browser-on-a-node.md").read_text(encoding="utf-8")
    # And the rows of the profile that travels (M13.11, S2; ADR 0079 §4).
    profile = ADR_PATH.with_name("0079-the-profile-on-a-node.md").read_text(encoding="utf-8")
    # And the rows of the stop on a node (M13.11, the stop; ADR 0080 §3), read last of all.
    question = ADR_PATH.with_name("0080-the-stop-on-a-node.md").read_text(encoding="utf-8")
    # And the rows of the three legs of a project (M14.7; ADR 0084 §6).
    legs = ADR_PATH.with_name("0084-a-project-from-a-sentence-to-its-last-stage.md")
    # And the three that go to GitHub (M14.7; ADR 0085 §2).
    github = ADR_PATH.with_name("0085-the-work-goes-to-github.md")
    # And what ELA learns, which never leaves this machine for a node (M15.4; ADR 0088 §6).
    learns = ADR_PATH.with_name("0088-ela-learns-from-what-is-said.md")
    rows = {
        match.group(1): (match.group(2), match.group(3))
        for line in (
            *section(3).splitlines(),
            *guided.splitlines(),
            *accounts.splitlines(),
            *files.splitlines(),
            *node.splitlines(),
            *profile.splitlines(),
            *question.splitlines(),
            *legs.read_text(encoding="utf-8").splitlines(),
            *github.read_text(encoding="utf-8").splitlines(),
            *learns.read_text(encoding="utf-8").splitlines(),
        )
        if (match := ROW.match(line))
    }
    tools, _, _ = _production(tmp_path)

    def written(half: str | None, *, node: bool) -> str:
        if half is None:
            return "`None`"
        if node and half == QUESTION:
            return "la domanda"
        return "la busta" if node and half == ENVELOPE else f"`{half}`"

    assert rows == {
        str(tool.capability_id): (
            written(tool.stop_point.here, node=False),
            written(tool.stop_point.on_a_node, node=True),
        )
        for tool in tools.tools()
    }


def test_the_values_of_halt_and_their_words_are_the_code_s() -> None:
    rows = {
        match.group(1): match.group(2)
        for line in section(7).splitlines()
        if (match := HALT_ROW.match(line))
    }

    assert rows == {value.value: HALT_WORDS[value] for value in Halt}


def test_the_rules_it_names_are_registered_with_their_numbers() -> None:
    assert "la regola 58,\n`only-the-engine-raises-a-stop`" in section(2)
    assert "la regola 59, `a-stop-arrives-per-call`" in section(3)
    assert "la regola 17,\n`step-completers`, si estende" in section(4)
    assert {"only-the-engine-raises-a-stop", "a-stop-arrives-per-call", "step-completers"} <= set(
        RULES
    )
    assert set(_rules_up_to(59)) - set(_rules_up_to(57)) == {
        "only-the-engine-raises-a-stop",
        "a-stop-arrives-per-call",
    }


def test_the_exceptions_of_decision_1_are_the_three_the_test_holds() -> None:
    text = section(12)

    assert "**alla lettera è falsa**" in text
    assert "lo step di un tool sul\nCore oltre il punto che non è ancora tornato" in text
    assert "quello di un nodo con la presa viva" in text
    assert "quello di una presa scaduta\nfino al primo avvio o al primo `run` del task" in text
    assert len(EXCEPTIONS) == 3


def test_the_conseguenze_count_the_rules_the_ports_the_routes_and_the_commands_of_today() -> None:
    """The pin on today's totals, taken over from ADR 0052, moved on to ADR 0057 (M14.1): what
    this ADR saw, counted without what came after it."""
    text = conseguenze()

    assert "**cinquantanove**" in text
    assert len(_rules_up_to(59)) == 59  # rules 60 and 61 are ADR 0057's
    assert "**trenta**" in text
    later = (
        "0060-guided-browser.md",
        "0063-browser-with-your-accounts.md",
        "0065-browser-steps.md",
        "0083-a-session-works-on-a-project.md",
        "0084-a-project-from-a-sentence-to-its-last-stage.md",
        "0085-the-work-goes-to-github.md",
        "0087-the-memory-in-the-files-of-the-person.md",
        "0088-ela-learns-from-what-is-said.md",
    )
    assert len(ports_before(*(ADR_PATH.with_name(name) for name in later))) == 30
    assert "**quarantanove**" in text
    assert len(coded_routes() - routes_after_0056()) == 49
    assert "**ventisette**" in text
    assert len(coded_commands() - commands_after_0056()) == 27


def test_the_measure_of_the_start_up_is_written_with_its_file_and_its_numbers() -> None:
    """Decision 2 of the review: how many ended tasks the start-up reads, closes, and how long."""
    text = section(13)

    assert "Si scrive qui quando c'è" not in text
    assert "`~/Downloads/m6.3c-misura-avvio.txt`" in text
    assert "**letti**" in text and "**chiusi**" in text
    assert "**160 ms**" in text
    assert "il difetto del §15 di ADR 0052" in text


def test_it_is_accepted_with_the_hand_test_and_its_two_files() -> None:
    """Accepted when the Mac's half of §21 passed (2026-10-02), with the debt of step 8 written."""
    text = adr_text()
    proof = section(15)

    assert "- **Stato:** **Accettata il 2026-10-02**" in text
    assert "`~/Downloads/prova-m6.3c-20261002-101840.txt`" in proof
    assert "`~/Downloads/prova-m6.3c-20261002-102354.txt`" in proof
    assert "**Nessun difetto del codice di ELA.**" in proof


def test_the_debt_of_step_8_has_an_owner_a_day_a_deadline_and_a_way_to_be_paid() -> None:
    """The form of ADR 0052 §15, read by ``scripts/generate_stato.py`` into the table of debts."""
    debt = section(16)

    assert debt.startswith("\n### 16. Un debito datato: il passo 8 della prova a mano")
    assert "entro domenica 2026-10-04" in debt
    assert "**Debito a carico del giro di domenica della prova di M6.3c, su `main`**" in debt
    assert "dichiarato il **2026-10-02**" in debt
    assert "saldato da un file che dice «La prova è passata»" in debt
    assert "si apre una riparazione con la sua lettera" in debt
    stato = (ROOT / "docs" / "STATO.md").read_text(encoding="utf-8")
    assert "| ADR 0054 §16 — il passo 8 della prova a mano, entro domenica 2026-10-04 |" in stato
