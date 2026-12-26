"""The bell of a project on its surfaces (M14.7, ADR 0084 §10; decisions 77, 85, 134): the user asks
something of it in a plain sentence, sees what ELA understood and takes it back; sees what rang,
what did not and why; and says of a notice, with one touch, how it was."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from ela.api import project_parts, project_words
from ela.api.schemas import NoticeOut, ProjectDetail, WishOut
from ela.domain import (
    ErrorMetadata,
    Noticed,
    NoticeOutcome,
    NoticeReason,
    NoticeSaid,
    NoticeVoice,
    NoticeWhat,
    NoticeWished,
    NoticeWord,
    ProjectId,
)
from ela.executive.wishes import AN_HOUR, wish_in
from ela.ports import PROJECT_NOT_NOW, PROVIDER_BUSY, WISH_UNCLEAR, ShortAnswer
from tests.api.projects import Served, serving
from tests.api.test_companion_projects import iphone
from tests.api.test_console_projects import (
    console,
    fields,
    forms,
    found,
    framed,
    page,
    reports_in,
    send,
    text_of,
)
from tests.api.test_projects import MODEL, agreed, born, facts, proposed, refused, says, shown
from tests.composition.support import create_schema, database_url, declare
from tests.design import markup
from tests.executive.rig import done, judged, planned

pytestmark = pytest.mark.anyio

BAD = "<script>x</script>\u202e"


@pytest.fixture
async def served(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Served]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    async with serving(monkeypatch) as one:
        yield one


@pytest.fixture
async def mac(served: Served) -> AsyncIterator[AsyncClient]:
    async with console(served) as one:
        yield one


def later(hours: float = 3) -> str:
    """What who judges says to put a notice off, on the clock of this Mac."""
    at = datetime.now().astimezone() + timedelta(hours=hours)
    return f"AT {at:%Y-%m-%d %H:%M} - it is late {BAD}"


async def put_off(served: Served) -> str:
    """A project that waits for the user, of which ELA did not call them yet."""
    served.sessions.answers = [ShortAnswer(later(), "0.01")]
    return await proposed(served)


# What the user wants of the bell ----------------------------------------------------------------


async def test_a_wish_is_written_with_what_ela_understood_and_is_taken_back(served: Served) -> None:
    project = await put_off(served)
    said = await says(served, project, "wish", words="  Avvisami quando mi aspetti ")
    assert said.status_code == 200
    (wish,) = (await shown(served, project))["wishes"]
    assert (wish["words"], wish["rings"]) == ("Avvisami quando mi aspetti", "WAITS_FOR_YOU")
    # It wins over the hour of who judged, at once and with nobody judging again.
    assert served.bell.said == ["project_waits_for_you"] and len(served.sessions.questioned) == 1
    assert (await says(served, project, "unwish", wish=wish["id"])).status_code == 200
    assert (await shown(served, project))["wishes"] == []
    for gone in (wish["id"], str(uuid4())):
        assert (await says(served, project, "unwish", wish=gone)).status_code == 404


async def test_words_that_are_not_one_wish_are_not_guessed(served: Served) -> None:
    project = await proposed(served)
    before = await facts(served, project)
    why = refused(await says(served, project, "wish", words="fai come credi"), WISH_UNCLEAR)
    offered = why.partition("Say one of: ")[2].split("; ")
    assert AN_HOUR in offered and "avvisami quando la tappa 2 è finita" in offered
    now = datetime.now().astimezone()
    assert all(wish_in(one, now) for one in offered)
    for words in ("", " ", "x" * 301):
        assert (await says(served, project, "wish", words=words)).status_code == 422
    assert await facts(served, project) == before


async def test_a_stage_that_is_not_to_come_cannot_be_asked_for(served: Served) -> None:
    young = await born(served)
    asked = "avvisami quando la tappa {} è finita"
    refused(await says(served, young, "wish", words=asked.format(1)), PROJECT_NOT_NOW)
    project = await agreed(served, done(), judged(), done("second"), judged())
    for number in (1, 3):  # one is finished, and the other is not there
        said = await says(served, project, "wish", words=asked.format(number))
        assert f"stage {number}" in refused(said, PROJECT_NOT_NOW)
    assert (await says(served, project, "wish", words=asked.format(2))).status_code == 200


async def test_of_a_closed_project_nothing_is_asked_and_nothing_holds(served: Served) -> None:
    project = await proposed(served)
    await says(served, project, "wish", words="avvisami a ogni tappa")
    await says(served, project, "close")
    assert (await shown(served, project))["wishes"] == []
    refused(await says(served, project, "wish", words="stanotte no"), PROJECT_NOT_NOW)
    refused(await says(served, project, "unwish", wish=str(uuid4())), PROJECT_NOT_NOW)


# What became of each notice ---------------------------------------------------------------------


async def test_the_hour_of_a_question_is_beside_it_everywhere(
    served: Served, mac: AsyncClient
) -> None:
    project = await put_off(served)
    whole = await shown(served, project)
    (notice,) = whole["notices"]
    assert notice["outcome"] == "LATER" and notice["pending"] and whole["hour"] == notice["until"]
    assert served.bell.said == []
    hour = project_words.at(datetime.fromisoformat(whole["hour"]))
    line = f"decide di nuovo se suonare il {hour}"
    seen = text_of(await page(mac, "/console/project", id=project))
    assert line in seen and seen.index(line) < seen.index("Le tappe")
    async with iphone(served) as phone:
        assert line in text_of(await page(phone, "/companion/project", id=project))
    # Once they answered there is nothing to call them for, and the page does not say there is.
    await says(served, project, "stop")
    whole = await shown(served, project)
    assert whole["hour"] is None and whole["notices"][0]["pending"] is False
    seen = text_of(await page(mac, "/console/project", id=project))
    assert line not in seen and f"era rimandato al {hour}" in seen


async def test_the_hour_of_a_question_is_with_the_questions(served: Served) -> None:
    served.sessions.answers = [
        ShortAnswer("NOW - the roadmap", None),
        ShortAnswer("REPORT - the first stage", None),
        ShortAnswer(later(), None),
    ]
    project = await agreed(served, done(), judged(), done("second"), judged())
    answer = (await served.client.get("/questions")).json()
    (question,) = answer["questions"]
    assert question["project_id"] == project
    hour = (await shown(served, project))["hour"]
    assert hour is not None and answer["hours"] == {project: hour}
    (question,) = (await served.client.get("/questions")).json()["questions"]
    said = {"gesture": "yes"}
    await served.client.post(f"/questions/{question['id']}/answer", json=said)
    await served.still(ProjectId(UUID(project)))
    assert (await served.client.get("/questions")).json()["hours"] == {}


async def test_what_did_not_ring_is_in_the_report_with_why(
    served: Served, mac: AsyncClient
) -> None:
    """Of the session it happened in, and the sentence of who judged is seen to be a session's."""
    served.sessions.answers = [ShortAnswer("NOW - a", None), ShortAnswer(f"REPORT - b{BAD}", None)]
    project = await agreed(served, done(), judged(), done("second"), judged())
    whole = await shown(served, project)
    kept = [one for one in whole["notices"] if one["outcome"] == "KEPT"]
    assert [(one["what"], one["stage"], one["reason"]) for one in kept] == [("STAGE", 1, "JUDGED")]
    second, first, plan = whole["reports"]
    assert first["quiet"] == kept and second["quiet"] == plan["quiet"] == []
    seen = await page(mac, "/console/project", id=project)
    (report,) = [one for one in reports_in(seen) if project_words.DID_NOT_RING in one]
    for one in ("Tappa 1", "La tappa 1 è finita", "l'ha giudicato ELA"):
        assert one in report
    said = [one for one in framed(seen) if "chi ha giudicato" in one]
    assert any("<script>x</script>\\u202e" in one for one in said) and found(seen, "script") == []


async def test_only_the_last_notices_are_on_the_page_and_it_says_how_many_there_are(
    served: Served,
) -> None:
    detail = ProjectDetail.model_validate(await shown(served, await proposed(served)))
    most = project_parts.NOTICES_MOST
    many = detail.model_copy(update={"notices": detail.notices * (most + 2)})
    for here in ("command-center", "ios"):
        seen = str(project_parts.bell(here, many))
        assert seen.count("L&#x27;obiettivo e la roadmap aspettavano") == most
        assert f"gli ultimi {most} avvisi, di {most + 2}" in seen
        assert "gli ultimi" not in str(project_parts.bell(here, detail))
        nothing = detail.model_copy(update={"notices": ()})
        assert project_parts.bell(here, nothing) == project_parts.NOTHING


# What the user says of a notice -----------------------------------------------------------------


async def test_a_notice_takes_the_one_word_that_can_be_said_of_it(served: Served) -> None:
    """Of one that rang that it could wait, of one that did not that it should have; and the next
    card says it to who judges."""
    project = await proposed(served)  # nobody judged, and it rang
    (rang,) = (await shown(served, project))["notices"]
    assert (rang["outcome"], rang["may_say"], rang["said"]) == ("RANG", "COULD_WAIT", None)
    before = await facts(served, project)
    wrong = await says(served, project, "notice", notice=rang["id"], word="SHOULD_HAVE_RUNG")
    refused(wrong, PROJECT_NOT_NOW)
    gone = await says(served, project, "notice", notice=str(uuid4()), word="COULD_WAIT")
    assert gone.status_code == 404 and await facts(served, project) == before
    said = await says(served, project, "notice", notice=rang["id"], word="COULD_WAIT")
    assert said.status_code == 200
    assert (await shown(served, project))["notices"][0]["said"] == "COULD_WAIT"
    served.sessions.ends = [planned()]
    other = await born(served)
    await says(served, other, "model", model=MODEL)
    assert "the user said that it could have waited" in served.sessions.questioned[-1][2]
    await says(served, project, "notice", notice=rang["id"], word=None)
    assert (await shown(served, project))["notices"][0]["said"] is None
    words = [one.word for one in await facts(served, project) if isinstance(one, NoticeSaid)]
    assert words == [NoticeWord.COULD_WAIT, None]


@pytest.mark.parametrize("who", ["the mac", "a phone"])
async def test_the_word_is_one_touch_and_another_takes_it_back(served: Served, who: str) -> None:
    project = await proposed(served)
    at = "/console/project" if who == "the mac" else "/companion/project"
    async with console(served) if who == "the mac" else iphone(served) as browser:
        (form,) = forms(await page(browser, at, id=project))[f"{at}/notice"]
        assert "Questa poteva aspettare" in text_of(form)
        assert (await send(served, browser, f"{at}/notice", **fields(form))).status_code == 303
        (form,) = forms(await page(browser, at, id=project))[f"{at}/notice"]
        assert "Hai detto che poteva aspettare." in text_of(form) and "Togli" in text_of(form)
        assert fields(form)["word"] == ""
        assert (await send(served, browser, f"{at}/notice", **fields(form))).status_code == 303
        assert "Hai detto" not in text_of(await page(browser, at, id=project))
        bad = {**fields(form), "word": "MAYBE"}
        assert (await browser.post(f"{at}/notice", data=bad)).status_code == 422


# The gestures of the Mac ------------------------------------------------------------------------


async def test_a_wish_is_asked_for_seen_and_dropped_on_the_page(
    served: Served, mac: AsyncClient
) -> None:
    project = await proposed(served)
    at = "/console/project"
    seen = await page(mac, at, id=project)
    (form,) = forms(seen)[f"{at}/wish"]
    assert "vince sempre" in text_of(form) and AN_HOUR in text_of(form)
    words = "non suonare fino alle 23:59"
    asked = await send(served, mac, f"{at}/wish", **fields(form), words=words)
    assert asked.status_code == 303
    seen = await page(mac, at, id=project)
    assert "Come hai chiesto tu, non suona niente fino al" in text_of(seen)
    assert any("Come l'hai chiesto" in one and words in one for one in framed(seen))
    (drop,) = forms(seen)[f"{at}/unwish"]
    async with iphone(served) as phone:  # seen there, and given here
        there = await page(phone, "/companion/project", id=project)
        assert "non suona niente fino al" in text_of(there)
        assert not any("wish" in one for one in forms(there))
    assert (await send(served, mac, f"{at}/unwish", **fields(drop))).status_code == 303
    assert "Come hai chiesto tu" not in text_of(await page(mac, at, id=project))


async def test_words_ela_does_not_understand_are_asked_about(
    served: Served, mac: AsyncClient
) -> None:
    """Every way that is offered is a button that says it, and it works."""
    project = await agreed(served, done(), judged(), done("second"), judged())
    before = await facts(served, project)
    sent = await mac.post("/console/project/wish", data={"id": project, "words": f"boh {BAD}"})
    seen = markup.parse(sent.text)
    assert sent.status_code == 200 and "non ha scritto niente" in text_of(seen)
    assert any("boh <script>" in one for one in framed(seen)) and found(seen, "script") == []
    assert await facts(served, project) == before
    buttons = [one for one in found(seen, "button") if one.get("name") == "words"]
    assert "avvisami quando la tappa 2 è finita" in [one.get("value") for one in buttons]
    assert "avvisami quando la tappa 1 è finita" not in sent.text
    for one in buttons:
        said = str(one.get("value"))
        assert said == text_of(one)
        answer = await send(served, mac, "/console/project/wish", id=project, words=said)
        assert answer.status_code == 303, said
    assert len((await shown(served, project))["wishes"]) == len(buttons)
    gone = await mac.post(
        "/console/project/wish",
        data={"id": project, "words": "avvisami quando la tappa 9 è finita"},
    )
    assert gone.status_code == 409


async def test_who_the_user_is_the_middleware_says(served: Served, mac: AsyncClient) -> None:
    project = await proposed(served)
    await send(served, mac, "/console/project/wish", id=project, words="stanotte no")
    (notice,) = (await shown(served, project))["notices"]
    said = {"id": project, "notice": notice["id"], "word": "COULD_WAIT"}
    await send(served, mac, "/console/project/notice", **said)
    written = [
        one.by for one in await facts(served, project) if isinstance(one, NoticeWished | NoticeSaid)
    ]
    device = await served.client.get("/devices")
    assert len(set(written)) == 1 and written[0] in device.text


# The words, one by one --------------------------------------------------------------------------


def notice(**what: Any) -> NoticeOut:
    bare: dict[str, Any] = {
        **{"id": uuid4(), "at": "2026-12-26T10:00:00Z", "since": "2026-12-26T10:00:00Z"},
        **{"what": NoticeWhat.STAGE, "happened": "x", "stage": 2, "outcome": NoticeOutcome.KEPT},
        **{"reason": NoticeReason.JUDGED, "until": None, "pending": False},
        **{"why": "", "unjudged": None, "said": None, "may_say": NoticeWord.SHOULD_HAVE_RUNG},
    }
    return NoticeOut(**{**bare, **what})


def test_every_word_of_the_lists_has_its_words() -> None:
    assert set(project_words.HAPPENED) == set(NoticeWhat)
    assert set(project_words.WHY) == set(NoticeReason)
    assert set(project_words.MAY_SAY) == set(project_words.YOU_SAID) == set(NoticeWord)
    for what in NoticeWhat:
        said = project_words.notice_title(notice(what=what))
        assert said[0].isupper() and "{" not in said


@pytest.mark.parametrize(
    ("what", "said"),
    [
        ({"outcome": NoticeOutcome.RANG}, "ha suonato"),
        ({}, "non ha suonato"),
        ({"unjudged": PROVIDER_BUSY, "reason": NoticeReason.NO_JUDGE}, "non ha suonato"),
    ],
)
def test_what_became_of_a_notice_is_said(what: dict[str, Any], said: str) -> None:
    told = dict(project_words.notice_said(notice(**what)))
    assert told["Suoneria"] == said
    if "unjudged" in what:
        assert told["Perché"] == f"nessuno ha potuto giudicare: {PROVIDER_BUSY}"


def test_a_ring_that_did_not_arrive_is_said_to_be_tried_again() -> None:
    """At that hour ELA rings, and decides nothing: the two hours are said in different words."""
    hour = {"outcome": NoticeOutcome.LATER, "until": "2026-12-26T10:05:00Z", "pending": True}
    lost = notice(**hour, reason=NoticeReason.NOT_ARRIVED)
    told = dict(project_words.notice_said(lost))["Suoneria"]
    assert told.startswith("la suonata non è arrivata: ELA riprova il ")
    judged = dict(project_words.notice_said(notice(**hour)))["Suoneria"]
    assert judged.startswith("non ha suonato: ELA decide di nuovo il ")


@pytest.mark.parametrize(
    ("wish", "said"),
    [
        ({"rings": NoticeVoice.STAGE_FINISHED}, "ogni volta che una tappa è finita"),
        ({"rings": NoticeVoice.STAGE_FINISHED, "stage": 3}, "quando la tappa 3 è finita"),
        ({"rings": NoticeVoice.WAITS_FOR_YOU}, "ogni volta che il progetto ti aspetta"),
        ({"rings": NoticeVoice.ON_HOLD}, "ogni volta che il progetto è in attesa"),
        (
            {"quiet_from": "2026-12-26T21:00:00Z", "quiet_until": "2026-12-27T07:00:00Z"},
            "non suona niente dal {} fino al {}",
        ),
    ],
)
def test_what_ela_understood_is_said_whole(wish: dict[str, Any], said: str) -> None:
    bare = {"rings": None, "stage": None, "quiet_from": None, "quiet_until": None}
    one = WishOut(**{"id": uuid4(), "at": "2026-12-26T10:00:00Z", "words": "x", **bare, **wish})
    hours = [project_words.at(one) for one in (one.quiet_from, one.quiet_until) if one is not None]
    assert project_words.wish_said(one).endswith(said.format(*hours))


async def test_no_word_of_the_project_or_of_the_user_goes_to_who_judges_or_to_the_audit(
    served: Served,
) -> None:
    served.sessions.answers = [ErrorMetadata(code=PROVIDER_BUSY, message="segreto")]
    project = await proposed(served)
    await says(served, project, "wish", words="avvisami quando la seconda tappa è finita")
    heard = " ".join(" ".join(one) for one in served.sessions.questioned)
    trail = (await served.client.get("/audit", params={"limit": 200})).text
    assert heard and "BELL_RUNG" in trail and "NOTICE_WISHED" in trail
    for word in ("negozio", "seconda tappa", "segreto"):
        assert word not in heard and word not in trail
    (told,) = [one for one in await facts(served, project) if isinstance(one, Noticed)]
    assert told.unjudged == PROVIDER_BUSY
    await served.still(ProjectId(UUID(project)))
