"""ADR 0091 (M14.1d): the true worst case — held to the tree.

What the ADR writes and the code does cannot part: the margin, the forms and the day the count is
trusted from; the measure of each model beside the date the price list carries; the sentences it
quotes; its table of amounts, worked out again; the two rules. And the marks on the «Stato:» lines
of the ADRs it revises, one for one with the ones it lists.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from ela.domain import WorstCase
from ela.executive.executor import _refusal
from ela.executive.spending import ON_THE_WINDOW, Overrun, SpendingGate, worst_said
from ela.ports import COUNTED_SINCE, PROVIDER_TIMEOUT, PROVIDER_UNREACHABLE, WorstCases
from ela.providers.anthropic.counting import FORMS, MARGIN_TOKENS, NAME_CHARS, weigh
from ela.providers.anthropic.errors import NEVER_CONNECTED
from ela.providers.anthropic.models import HAIKU_5_5, MODELS, OPUS_5_6, SONNET_5_6, Model
from ela.providers.anthropic.pricing import worst_cost
from ela.testing.fakes import (
    FakeClock,
    FakeExecutionResultStore,
    FakeIdGenerator,
    FakeTool,
)
from ela.tools import MODEL_COMPLETE, ModelCompleteTool
from ela.tools.guided import GUIDED_MAX_TOKENS
from tests.architecture.rules import RULES
from tests.docs.test_adr_placement import _rules_up_to
from tests.providers.support import make_provider
from tests.routing.support import routing_for
from tests.tools.support import allowed

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs" / "adr"
ADR_PATH = ADRS / "0091-the-true-worst-case.md"
MOST = Decimal("0.8")
"""The rule of the measure (``docs/milestones/M14.1d.md``, letter e): above it, no model is counted
on that measure."""
MEASURED = re.compile(
    r"^\| `(claude-[\w-]+)` \| (\d{4}-\d{2}-\d{2}) \| (\d+) \| (\d+,\d+) \| ([\d–]+) \|$",
    re.MULTILINE,
)
AMOUNT = re.compile(
    r"^\| (.+?), su `(claude-[\w-]+)` \| (\d+) \| (\d+) \| ([\d,]+) \$ \| ([\d,]+) \$ \|$",
    re.MULTILINE,
)
REVISED = {
    "0013-executor.md": "§7 — il rifiuto di una chiamata che spende",
    "0015-approval-and-result-persistence.md": "§5 — la ripresa trova anche la riga di un rifiuto",
    "0021-started-protocol-and-model-complete.md": "§12 — un esito in più",
    "0038-work-protocol.md": "§4, §12, §19 — un `refused` che spende",
    "0054-stopped-midway.md": "§4 — la riga `CANCELLED` di un tool che non ha passato il suo punto",
    "0057-spending-cap.md": "§2, §6, §8, §9, §10 — l'ingresso del caso peggiore è il più piccolo",
    "0058-planner.md": "§2 — una pianificazione prenota ciò che porta",
    "0060-guided-browser.md": "§1, §2, §11 — la frase del caso peggiore di una sessione",
    "0061-haiku-5-5.md": "§4, §5 — l'ingresso del caso peggiore è preso dalla richiesta",
    "0062-policies.md": "§7 — l'anteprima di una policy di sessione",
    "0067-three-models.md": "§2 — quei casi peggiori sono quelli della finestra",
    "0077-the-worst-case-always-has-an-amount.md": "§1 — `worst` del gateway",
    "0086-opus-5-6-and-sonnet-5-6.md": "§1, §2, §3 — quei casi peggiori sono quelli della finestra",
}
"""What each revised ADR says on its «Stato:» line, beside the name of this one."""
REVISED_AGAIN = {
    "0060-guided-browser.md": "§2 — la ragione di `guided.cost`",
    "0077-the-worst-case-always-has-an-amount.md": "§4 — la frase di `spending.over_cap`",
}
"""And the two that M14.1e reads again, on a mark of its own."""


def text() -> str:
    return ADR_PATH.read_text(encoding="utf-8")


def section(number: int) -> str:
    """The ``### number.`` section, on one line."""
    return " ".join(re.split(r"^### \d+\. ", text(), flags=re.MULTILINE)[number].split())


def quoted(number: int) -> str:
    """The quotation of a section, on one line and without its marks."""
    body = re.split(r"^### \d+\. ", text(), flags=re.MULTILINE)[number]
    lines = [one.strip() for one in body.splitlines()]
    return " ".join(one.removeprefix("> ") for one in lines if one.startswith("> "))


def status_of(adr: str) -> str:
    return adr.split("- **Stato:**", 1)[1].split("\n- **", 1)[0]


def number(written: str) -> Decimal:
    return Decimal(written.replace(",", "."))


def test_it_is_a_proposal_until_both_parts_of_its_proof_have_passed() -> None:
    said = " ".join(status_of(text()).split())
    index = (ADRS / "README.md").read_text(encoding="utf-8")

    assert said.startswith("Proposta il **2026-12-29**") and "sezione 42" in said
    assert re.search(
        r"^\| \[0091\]\(0091-the-true-worst-case\.md\) \| .+ \| Proposta \|$", index, re.MULTILINE
    )


def test_the_count_it_writes_is_the_one_of_the_code() -> None:
    assert "ingresso = min(finestra − max_tokens, T + M)" in section(1)
    assert f"**M è {MARGIN_TOKENS} token**, `MARGIN_TOKENS`" in section(2)
    assert f"com'è, {', '.join(FORMS[:3])} e {FORMS[3]}" in section(2)
    assert f"**`COUNTED_SINCE`**, il {COUNTED_SINCE.isoformat()}" in section(6)


# --------------------------------------------------------------------------------------
# A date in the code wants its row here (acceptance criterion 1)
# --------------------------------------------------------------------------------------


def unmeasured(dates: dict[str, date | None], adr: str) -> list[str]:
    """What is wrong between the dates of the price list and the table of the measures."""
    rows = {model: (day, number(ratio)) for model, day, _, ratio, _ in MEASURED.findall(adr)}
    wrong = []
    for model, day in dates.items():
        if day is None:
            continue
        if model not in rows:
            wrong.append(f"{model}: no row")
        elif rows[model][0] != day.isoformat():
            wrong.append(f"{model}: the row says {rows[model][0]}")
        elif rows[model][1] > MOST:
            wrong.append(f"{model}: {rows[model][1]} tokens to a byte")
        elif day < COUNTED_SINCE:
            wrong.append(f"{model}: measured before the day the count is trusted from")
    return wrong


def test_every_date_of_the_price_list_has_its_measure() -> None:
    dates = {name: model.measured_on for name, model in MODELS.items()}

    assert unmeasured(dates, text()) == []
    assert all(dates.values()), "the three of today were all measured"
    assert {model for model, *_ in MEASURED.findall(text())} == set(MODELS)


@pytest.mark.parametrize(
    ("model", "day", "wrong"),
    [
        ("claude-new-6", date(2027, 1, 5), "claude-new-6: no row"),
        (HAIKU_5_5, date(2026, 12, 30), f"{HAIKU_5_5}: the row says 2026-12-29"),
        ("claude-dense", date(2027, 1, 5), "claude-dense: 0.81 tokens to a byte"),
        ("claude-old", date(2026, 12, 1), "claude-old: measured before"),
    ],
)
def test_a_date_without_its_measure_is_found(model: str, day: date, wrong: str) -> None:
    """The negative case, on dates and rows built here."""
    adr = text() + "\n".join(
        (
            "",
            "| `claude-dense` | 2027-01-05 | 9 | 0,81 | 100–200 |",
            "| `claude-old` | 2026-12-01 | 9 | 0,3 | 100–200 |",
        )
    )
    (found,) = unmeasured({model: day, "claude-unmeasured": None}, adr)
    assert found.startswith(wrong)


# --------------------------------------------------------------------------------------
# The sentences and the amounts it quotes
# --------------------------------------------------------------------------------------


def test_the_sentence_of_a_refusal_is_the_one_the_executor_writes() -> None:
    tool = FakeTool(MODEL_COMPLETE, FakeClock(), FakeIdGenerator(), name="model-complete")
    ends = datetime(2026, 12, 27, 15, tzinfo=UTC)
    decision = allowed(MODEL_COMPLETE).model_copy(update={"expires_at": ends})

    assert quoted(8) == _refusal(tool, decision, "the Core's clock").message
    assert "«by the clock of node `<id>`»" in section(8)


def test_the_sentence_of_a_session_is_the_one_its_question_shows() -> None:
    worst = WorstCase(
        amount=Decimal("0.1"),
        currency="USD",
        model=HAIKU_5_5,
        input_tokens=MODELS[HAIKU_5_5].context_window - GUIDED_MAX_TOKENS,
        output_tokens=GUIDED_MAX_TOKENS,
        per_call=True,
    )
    assert quoted(9) == worst_said(worst)


async def test_the_cases_of_a_call_weighed_on_the_window_are_the_ones_the_code_says() -> None:
    """§12: every row of its table, said by the gate and by whoever weighs, in this order."""
    said = section(12)
    gate = SpendingGate(FakeExecutionResultStore(), Decimal(5))
    never = replace(MODELS[HAIKU_5_5], measured_on=None)
    known = {"model": "m", "max_tokens": 9, "messages": []}
    unread = gate.choose(weigh(never, known, output_tokens=9))[1]
    await gate.at_start(datetime(2027, 1, 2, tzinfo=UTC))

    def why(model: Model, body: object, beta: str | None = None, *, over: bool = False) -> str:
        found = gate.choose(weigh(model, body, output_tokens=9, beta=beta), over=over)[1]
        assert found is not None and found.startswith(ON_THE_WINDOW)
        return found.removeprefix(ON_THE_WINDOW)

    tight = replace(MODELS[HAIKU_5_5], context_window=20)
    window = weigh(never, known, output_tokens=9).window
    gate_cases = [why(never, known, over=True), str(unread).removeprefix(ON_THE_WINDOW)]
    gate_cases += [why(never, known), why(MODELS[HAIKU_5_5], known, "zz")]
    gate_cases += [why(MODELS[HAIKU_5_5], {**known, "zz": 1})]
    gate_cases += [re.sub(r"\d+", "`<token>`", why(tight, known))]
    silent = gate.choose(WorstCases(counted=window, window=window))[1]
    gate_cases += [str(silent).removeprefix(ON_THE_WINDOW)]
    gate._overrun = Overrun(at=datetime(2027, 1, 2, tzinfo=UTC), model="m", tokens=7)  # noqa: SLF001
    back = str(gate.choose(weigh(never, known, output_tokens=9))[1])
    back = back.replace("2027-01-02T00:00:00+00:00", "`<istante>`").replace(
        " to m ", " to `<modello>` "
    )
    at = [said.index(f"«{one}»") for one in (back.replace(" 7 ", " `<token>` "), *gate_cases)]

    assert at == sorted(at), "and the table is in the order they are named"
    assert f"dopo «{ON_THE_WINDOW.strip()}»" in said
    assert f"al più {NAME_CHARS} caratteri" in said


def test_every_amount_of_the_table_is_the_function_s() -> None:
    rows = AMOUNT.findall(text())

    assert len(rows) == 6
    for said, name, counted, output, amount, window in rows:
        model, tokens = MODELS[name], int(output)
        assert number(amount) == worst_cost(
            model, input_tokens=int(counted), output_tokens=tokens
        ), said
        assert number(window) == worst_cost(model, output_tokens=tokens), said
        weighed = re.search(r"un corpo di (\d+) byte", said)
        if weighed is not None:
            assert int(counted) == int(weighed.group(1)) + MARGIN_TOKENS, said


async def test_the_input_of_each_example_is_the_one_ela_counts() -> None:
    provider, client = make_provider()
    router, providers = routing_for(provider)
    tool = ModelCompleteTool(router, providers, FakeClock(), FakeIdGenerator())
    seen = 0
    for said, name, counted, output, *_ in AMOUNT.findall(text()):
        if not said.startswith("`docs/examples/"):
            continue
        ((step,),) = [json.loads((ROOT / said.strip("`")).read_text(encoding="utf-8"))["steps"]]
        found = await tool.worst_case({**step["arguments"], "model_hint": name})
        assert isinstance(found, WorstCases)
        assert (found.counted.input_tokens, found.counted.output_tokens) == (
            int(counted),
            int(output),
        ), said
        seen += 1
    assert seen == 4
    assert client is not None and client.messages.calls == []


def test_how_much_could_be_crossed_is_worked_out_from_the_table() -> None:
    rows = {(row[1], int(row[3])): row for row in AMOUNT.findall(text())}
    plan = rows[(OPUS_5_6, 16384)]
    more = number(plan[5]) - number(plan[4])
    counted, window = (int(50 / number(plan[at])) for at in (4, 5))
    said = section(10)

    assert f"{f'{more:.2f}'.replace('.', ',')} $ un piano" in said
    assert more == Decimal("3.822552")
    for name, words in (
        (OPUS_5_6, "una chiamata a Opus"),
        (SONNET_5_6, "una chiamata a Sonnet"),
        (HAIKU_5_5, "una a Haiku"),
    ):
        row = rows[(name, 4096)]
        apart = f"{number(row[5]) - number(row[4]):.2f}".replace(".", ",")
        assert f"{apart} $ {words}" in said
    assert f"{counted} piani invece di {window}: {counted * more:.0f} $ di troppo" in said


# --------------------------------------------------------------------------------------
# What it says of the code
# --------------------------------------------------------------------------------------


def test_the_two_amounts_are_never_stored_and_never_sent() -> None:
    assert "Il tipo non si salva e non viaggia" in section(4)
    for package in ("api", "infrastructure"):
        for path in sorted((ROOT / "src" / "ela" / package).rglob("*.py")):
            assert "WorstCases" not in path.read_text(encoding="utf-8"), path


def test_the_connection_never_made_is_the_one_the_code_reads() -> None:
    said = section(11)
    names = " e ".join(f"`{one.__name__}`" for one in NEVER_CONNECTED)

    assert f"**{names} chiudono la prenotazione a zero**" in said
    for code in (PROVIDER_UNREACHABLE, PROVIDER_TIMEOUT):
        assert f"`{code}`" in said


def test_its_two_rules_bring_them_to_eighty_four() -> None:
    assert "le regole di architettura diventano **ottantaquattro**" in " ".join(text().split())
    assert len(_rules_up_to(84)) == 84 <= len(RULES)
    assert set(_rules_up_to(84)) - set(_rules_up_to(82)) == {
        "a-call-is-weighed-in-one-place",
        "only-one-function-refuses-a-decision",
    }
    assert "**regola di architettura 83**, `a-call-is-weighed-in-one-place`" in section(4)
    assert "**regola di architettura 84**, `only-one-function-refuses-a-decision`" in section(8)


def test_the_adrs_it_revises_carry_the_mark_and_are_the_ones_it_lists() -> None:
    listed = text().split("**Righe riviste**", 1)[1].split("\n**ADR 0090 §4", 1)[0]

    found = re.findall(r"^- \*\*ADR (\d{4})\*\*", listed, re.MULTILINE)
    assert found == [name[:4] for name in REVISED]
    for name, revised in REVISED.items():
        status = " ".join(status_of((ADRS / name).read_text(encoding="utf-8")).split())
        assert "**Rivista da ADR 0091 (M14.1d)** il 2026-12-29" in status, name
        assert revised in status, name
    for name, revised in REVISED_AGAIN.items():
        status = " ".join(status_of((ADRS / name).read_text(encoding="utf-8")).split())
        assert f"**Rivista da ADR 0091 (M14.1e)** il 2027-01-02: {revised}" in status, name
        row = next(one for one in listed.splitlines() if one.startswith(f"- **ADR {name[:4]}**"))
        assert f"*Dal 2027-01-02 (M14.1e)*: {revised[:2]}" in row, name
    for milestone, its in (("M14.1d", REVISED), ("M14.1e", REVISED_AGAIN)):
        mark = f"**Rivista da ADR 0091 ({milestone})**"
        marked = {
            path.name for path in ADRS.glob("[0-9]*.md") if mark in path.read_text(encoding="utf-8")
        }
        assert marked == set(its)
