"""The memory on its three surfaces: the routes, the Command Center and the phone (M15.4 §11;
criteria 4 and 13; ADR 0087 §8).

What is proved: a memory is seen, found, corrected and forgotten from everywhere; the folder is
opened and begun **only from this machine**, by the socket; what the person says reaches no log, no
row of the database and no event; and the words of a memory are inert in a page.
"""

from __future__ import annotations

import errno
import json
import logging
import sqlite3
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from ela.api import companion_memory, console_memory, create_app, memory_words
from ela.api.schemas import MemoryOut
from ela.composition import Ela, Settings, build
from ela.infrastructure.machine import DiskMemoryFiles
from ela.memory import WAIT, Standing
from ela.memory.the_yes import TEXT, mark_of
from ela.testing.fakes import FakeClock, FakePower
from tests.api.support import AUTHORIZED
from tests.api.test_companion import DECLARED as ON_THE_PHONE
from tests.api.test_console import (
    DECLARED,
    FORGED_PEER,
    LOOPBACK,
    PHONE_PEER,
    TAILNET,
    code_for,
    opened,
    origin,
)
from tests.architecture.violations import PACKAGE_ROOT
from tests.composition.support import create_schema, database_url, declare
from tests.design import markup
from tests.memory.support import GUSTI, NOON, answer, proposed
from tests.memory.who_looks import who_looks, wrong_with

HERE = ("127.0.0.1", 50123)
WORD = "zafferanone"
PHRASE = f"Non sopporta lo {WORD}."


@dataclass
class Kept:
    """An ELA with a memory in a folder of the test's, and who reaches it from where."""

    ela: Ela
    app: FastAPI
    clock: FakeClock
    folder: Path
    database: Path
    shown: list[Path] = field(default_factory=list)

    def core(self, base: str = LOOPBACK, peer: tuple[str, int] = HERE) -> AsyncClient:
        """The Core's token — the one the Terminal has — from a socket of the test's."""
        return AsyncClient(
            transport=ASGITransport(app=self.app, client=peer), base_url=base, headers=AUTHORIZED
        )

    @asynccontextmanager
    async def browser(
        self, role: str = "CONSOLE", *, away: bool = False
    ) -> AsyncIterator[AsyncClient]:
        base, peer = (TAILNET, PHONE_PEER) if away or role == "COMPANION" else (LOOPBACK, HERE)
        surface = "companion" if role == "COMPANION" else "console"
        async with opened(self.app, base, peer) as one, self.core() as core:
            who = ON_THE_PHONE if role == "COMPANION" else DECLARED
            said = {"code": await code_for(core, role), **who}
            answered = await one.post(f"/{surface}/enroll", data=said, headers=origin(base))
            assert answered.status_code == 303, answered.text
            one.headers.update(origin(base))
            yield one

    async def begun(self, *lines: str, file: str = GUSTI) -> None:
        """The first gesture, and what the person writes in a file."""
        async with self.core() as core:
            answered = await core.post("/memory/open")
            assert answered.status_code == 200, answered.text
        with (self.folder / file).open("a", encoding="utf-8") as opened_file:
            opened_file.writelines(f"\n- {line}\n" for line in lines)

    async def id_of(self, phrase: str) -> str:
        async with self.core() as core:
            found = await core.post("/memory/search", json={"words": phrase, "archive": True})
        return next(one["id"] for one in found.json()["items"] if one["phrase"] == phrase)


@pytest.fixture
async def kept(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Kept]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    shown: list[Path] = []

    async def show(folder: Path) -> bool:
        shown.append(folder)
        return True

    settings, clock = Settings.load(), FakeClock(NOON)
    ela = await build(settings, clock=clock, power=FakePower(), show_folder=show)
    app = create_app(ela)
    try:
        async with app.router.lifespan_context(app):
            yield Kept(ela, app, clock, settings.memory_dir, tmp_path / "ela.db", shown)
    finally:
        await ela.aclose()


def _fields(page: Response, name: str) -> list[str]:
    """What the page gives back of what it showed: the value of a field nobody sees, in each of its
    forms."""
    return [
        one.get("value") or ""
        for one in markup.parse(page.text).walk()
        if one.tag == "input" and one.get("name") == name
    ]


def _field(page: Response, name: str) -> str:
    return _fields(page, name)[0]


def _said(page: Response) -> str:
    return " ".join(markup.parse(page.text).text().split())


SURFACES = {"CONSOLE": "/console", "COMPANION": "/companion"}


# What ELA does not do with it yet --------------------------------------------------------------


@pytest.mark.parametrize("role", SURFACES)
@pytest.mark.parametrize("standing", Standing)
async def test_the_first_page_says_that_for_now_ela_does_not_look_at_it(
    kept: Kept, monkeypatch: pytest.MonkeyPatch, standing: Standing, role: str
) -> None:
    """Decision 164: whatever there is of a memory, the page says what ELA does not do with it yet.
    It has to be there for as long as it is true, and who looks at the memory says until when."""

    async def answered(_: Ela) -> MemoryOut:
        why = None if standing is Standing.OPEN else "non si apre"
        return MemoryOut(standing=standing, why=why, one_place=memory_words.ONE_PLACE)

    for surface in (console_memory, companion_memory):
        monkeypatch.setattr(surface, "the_memory", answered)
    async with kept.browser(role) as browser:
        said = _said(await browser.get(f"{SURFACES[role]}/memory"))

    assert memory_words.STANDS[standing] in said
    wrong = wrong_with(memory_words.FOR_NOW in said, who_looks(PACKAGE_ROOT))
    assert wrong is None, wrong


# Before the first gesture ----------------------------------------------------------------------


async def test_before_the_first_gesture_there_is_nothing_and_it_is_said(kept: Kept) -> None:
    async with kept.core() as core:
        seen = (await core.get("/memory")).json()
    assert (seen["standing"], seen["topics"], seen["total"]) == ("NOT_YET", [], 0)
    assert (seen["waiting"], seen["lost"], seen["thrown"], seen["kept_out"]) == (0, 0, 0, 0)
    assert not kept.folder.exists()
    async with kept.browser() as console:
        page = await console.get("/console/memory")
    assert page.status_code == 200
    assert "Apri la cartella" in page.text


# Where ELA is, and elsewhere --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("base", "peer"), [(TAILNET, PHONE_PEER), (TAILNET, FORGED_PEER), (LOOPBACK, PHONE_PEER)]
)
@pytest.mark.parametrize("route", ["/memory/open", "/memory/anew"])
async def test_the_folder_is_opened_only_from_this_machine(
    kept: Kept, base: str, peer: tuple[str, int], route: str
) -> None:
    """**The socket says it**, and not the level of who asks: the Core's token has none."""
    async with kept.core(base, peer) as core:
        answered = await core.post(route)
    assert answered.status_code == 403
    said = answered.json()["error"]
    assert (said["code"], said["message"]) == ("memory.refused", memory_words.AT_THE_MAC)
    assert kept.shown == []
    assert not kept.folder.exists()


async def test_the_terminal_of_this_machine_opens_it(kept: Kept) -> None:
    async with kept.core() as core:
        answered = await core.post("/memory/open", json={"folder": "/etc"})
    assert answered.status_code == 200
    assert answered.json() == {"folder": str(kept.folder)}
    assert kept.shown == [kept.folder]  # nothing of the request says which one


async def test_the_button_is_only_for_who_is_at_the_mac(kept: Kept) -> None:
    async with kept.browser() as console:
        page = await console.get("/console/memory")
        assert "/console/memory/open" in page.text
        assert memory_words.WHOSE_CHANGE in _said(page)
        opened_ = await console.post("/console/memory/open")
        assert opened_.status_code == 303
    assert kept.shown == [kept.folder]
    for role in ("CONSOLE", "COMPANION"):
        surface = "/console" if role == "CONSOLE" else "/companion"
        async with kept.browser(role, away=True) as away:
            page = await away.get(f"{surface}/memory")
            assert "memory/open" not in page.text
            assert memory_words.WHOSE_CHANGE not in _said(page)
            refused = await away.post(f"{surface}/memory/open")
            assert refused.status_code in (403, 404)
    assert kept.shown == [kept.folder]


# See, find, correct, forget ----------------------------------------------------------------------


async def test_the_view_says_what_the_spec_asks_of_a_memory(kept: Kept) -> None:
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    async with kept.core() as core:
        seen = (await core.get("/memory")).json()
        one = (await core.get(f"/memory/items/{identifier}")).json()
    assert (seen["standing"], seen["total"], seen["fresh"], seen["by_file"]) == ("OPEN", 1, 1, 1)
    assert seen["one_place"] == memory_words.ONE_PLACE
    assert (one["phrase"], one["source"], one["sure"]) == (PHRASE, "detto da te", "lo so")
    assert (one["day"], one["lasts"], one["delicate"], one["by_file"]) == (
        "2026-12-28",
        "finché non cambia",
        True,
        True,
    )
    assert one["topic"]["file"] == GUSTI


@pytest.mark.parametrize("role", ["CONSOLE", "COMPANION"])
async def test_every_gesture_from_both_surfaces(kept: Kept, role: str) -> None:
    """The phone sees and does the same: only the folder is the Mac's (T7)."""
    surface = "/console" if role == "CONSOLE" else "/companion"
    await kept.begun(PHRASE, "Ama il mare.")
    identifier = await kept.id_of(PHRASE)
    async with kept.browser(role) as browser:
        home = await browser.get(f"{surface}/memory")
        assert home.headers["cache-control"] == "no-store"
        found = await browser.post(f"{surface}/memory/search", data={"words": WORD})
        assert found.status_code == 200
        assert PHRASE in markup.parse(found.text).text()
        assert identifier in found.text
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        assert PHRASE in markup.parse(page.text).text()
        seen = _field(page, "seen")
        corrected = await browser.post(
            f"{surface}/memory/correct",
            data={"id": identifier, "phrase": "Adora il prezzemolo.", "seen": seen},
        )
        assert corrected.status_code == 303
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        seen = _field(page, "seen")
        forgotten = await browser.post(
            f"{surface}/memory/forget", data={"id": identifier, "seen": seen}
        )
        assert forgotten.status_code == 303
        assert (
            await browser.get(f"{surface}/memory/one", params={"id": identifier})
        ).status_code == 404
    async with kept.core() as core:
        assert (await core.get("/memory")).json()["total"] == 1


async def test_a_page_read_before_a_change_changes_nothing(kept: Kept) -> None:
    """Who corrects or forgets names what they read: a memory that changed in between is shown
    again."""
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    async with kept.core() as core:
        old = (await core.get(f"/memory/items/{identifier}")).json()["seen"]
        said = {"phrase": "Adora il prezzemolo.", "seen": old}
        assert (
            await core.post(f"/memory/items/{identifier}/correct", json=said)
        ).status_code == 200
        for route, body in (
            ("correct", {"phrase": "Un'altra.", "seen": old}),
            ("forget", {"seen": old}),
        ):
            refused = await core.post(f"/memory/items/{identifier}/{route}", json=body)
            assert refused.status_code == 409
            assert refused.json()["error"]["code"] == "memory.refused"
        now = (await core.get(f"/memory/items/{identifier}")).json()
    assert now["phrase"] == "Adora il prezzemolo."


async def test_a_correction_with_the_form_of_a_secret_is_refused(kept: Kept) -> None:
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    async with kept.core() as core:
        seen = (await core.get(f"/memory/items/{identifier}")).json()["seen"]
        refused = await core.post(
            f"/memory/items/{identifier}/correct",
            json={"phrase": "La carta è 4111 1111 1111 1111.", "seen": seen},
        )
    assert refused.status_code == 409
    assert "4111" not in refused.text
    assert "vault" in refused.text


async def test_what_is_missing_is_asked_and_answered(kept: Kept) -> None:
    await kept.begun(PHRASE, "Ama il mare.")
    identifier = await kept.id_of(PHRASE)
    whole = (kept.folder / GUSTI).read_text(encoding="utf-8")
    (kept.folder / GUSTI).unlink()
    async with kept.browser() as console:
        page = markup.parse((await console.get("/console/memory")).text).text()
        assert "Ama il mare." in page
        shown = _field(await console.get("/console/memory"), "ids")
        back = await console.post("/console/memory/back", data={"what": "put back", "ids": shown})
        assert back.status_code == 303
    assert "Ama il mare." in (kept.folder / GUSTI).read_text(encoding="utf-8")
    (kept.folder / GUSTI).unlink()
    async with kept.core() as core:
        absent = [one["id"] for one in (await core.get("/memory")).json()["absent"]]
        assert len(absent) == 2
        done = await core.post("/memory/absent", json={"do": "forget", "ids": absent})
        assert done.status_code == 200
        assert (await core.get("/memory")).json()["absent"] == []
    (kept.folder / GUSTI).write_text(whole, encoding="utf-8")
    async with kept.core() as core:
        assert (await core.get(f"/memory/items/{identifier}")).status_code == 404


@pytest.mark.parametrize("do", ["forget", "put back"])
async def test_only_what_was_shown_as_missing_is_answered(kept: Kept, do: str) -> None:
    """A second file that goes away after the page was read is not in the answer: nobody has seen
    it. And one that came back in the meantime is not missing."""
    await kept.begun(PHRASE)
    await kept.begun("Fa la spesa il sabato.", "Cena alle otto.", file="giornate.md")
    seen, other = await kept.id_of(PHRASE), await kept.id_of("Cena alle otto.")
    gusti = (kept.folder / GUSTI).read_text(encoding="utf-8")
    (kept.folder / GUSTI).unlink()
    async with kept.browser() as console:
        shown = _field(await console.get("/console/memory"), "ids")
        assert shown == seen
        (kept.folder / "giornate.md").unlink()
        answered = await console.post("/console/memory/back", data={"what": do, "ids": shown})
        assert answered.status_code == 303
    async with kept.core() as core:
        absent = {one["id"] for one in (await core.get("/memory")).json()["absent"]}
        assert other in absent and seen not in absent
        assert (await core.get(f"/memory/items/{seen}")).status_code == (
            404 if do == "forget" else 200
        )
        if do == "put back":
            assert (kept.folder / GUSTI).read_text(encoding="utf-8").count(PHRASE) == 1
            again = await core.post("/memory/absent", json={"do": do, "ids": [seen]})
            assert again.json() == {"left_in": [], "thrown": 0}
            back = await core.post("/memory/absent", json={"do": "forget", "ids": [seen]})
            assert back.status_code == 200
            assert (await core.get(f"/memory/items/{seen}")).status_code == 200
        else:
            (kept.folder / GUSTI).write_text(gusti, encoding="utf-8")
            assert (await core.get(f"/memory/items/{seen}")).status_code == 404


async def test_an_answer_that_names_nothing_is_not_one(kept: Kept) -> None:
    await kept.begun(PHRASE)
    async with kept.core() as core:
        for body in ({"do": "forget"}, {"do": "forget", "ids": []}, {"do": "all", "ids": ["x"]}):
            assert (await core.post("/memory/absent", json=body)).status_code == 422


# What the other pages say -------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["CONSOLE", "COMPANION"])
async def test_the_page_of_a_topic_says_its_file_and_what_is_in_it(kept: Kept, role: str) -> None:
    surface = "/console" if role == "CONSOLE" else "/companion"
    await kept.begun(PHRASE)
    async with kept.core() as core:
        topics = {one["file"]: one for one in (await core.get("/memory")).json()["topics"]}
        gusti = (await core.get(f"/memory/topics/{topics[GUSTI]['id']}")).json()
        assert [one["phrase"] for one in gusti["items"]] == [PHRASE]
        assert {one["file"]: one["total"] for one in topics.values()} == {
            one: int(one == GUSTI) for one in topics
        }
        for length, code in ((4, 404), (64, 404), (65, 422)):
            assert (await core.get(f"/memory/topics/{'z' * length}")).status_code == code
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory/topic", params={"id": topics[GUSTI]["id"]})
        said = markup.parse(page.text).text()
        assert PHRASE in said and GUSTI in said
        empty = topics["giornate.md"]["id"]
        page = await browser.get(f"{surface}/memory/topic", params={"id": empty})
        assert memory_words.NOTHING_HERE in markup.parse(page.text).text()


@pytest.mark.parametrize("role", ["CONSOLE", "COMPANION"])
async def test_what_ela_does_not_use_is_said_by_file_and_by_line(kept: Kept, role: str) -> None:
    """The words stay in the file: a line with the form of a secret is on no page."""
    surface = "/console" if role == "CONSOLE" else "/companion"
    await kept.begun("La carta è 4111 1111 1111 1111.", PHRASE)
    identifier = await kept.id_of(PHRASE)
    (kept.folder / "copia.txt").write_text(
        (kept.folder / GUSTI).read_text(encoding="utf-8"), encoding="utf-8"
    )
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory")
        said = markup.parse(page.text).text()
        assert "4111" not in page.text
        assert f"{GUSTI}, riga 3" in said
        assert "Ferme, con la forma di un segreto 1 riga" in said
        # and «dimentica» says where the same block still is
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        left = await browser.post(
            f"{surface}/memory/forget", data={"id": identifier, "seen": _field(page, "seen")}
        )
        assert left.status_code == 200
        assert "copia.txt" in markup.parse(left.text).text()


async def test_the_page_says_the_words_of_the_person_and_where_it_was_written(kept: Kept) -> None:
    quoted = "detto da te il 2026-12-01: «mai coriandolo» · per sempre · credo che sia così"
    await kept.begun(f"{PHRASE}\n  {quoted}\n  trovalo con: cena · b3x8q1zd")
    async with kept.browser() as console:
        page = await console.get("/console/memory/one", params={"id": "b3x8q1zd"})
    said = markup.parse(page.text).text()
    assert "«mai coriandolo»" in said
    assert "01/12/2026" in said and "per sempre" in said
    assert memory_words.DELICATE not in said


async def test_the_pages_say_every_fact_and_no_other(kept: Kept) -> None:
    """What is zero, or is not so, is not said."""
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    async with kept.browser() as console:
        home = markup.parse((await console.get("/console/memory")).text).text()
        assert "Gusti e ciò che non sopporti" in home
        assert "Negli ultimi sette giorni" in home and "Vengono dai file" in home
        for nothing in ("Che ELA non ha capito", "Ferme, con la forma", "ELA non legge"):
            assert nothing not in home
        page = await console.get("/console/memory/one", params={"id": identifier})
        said = markup.parse(page.text).text()
        assert "Delicato" in said and memory_words.DELICATE in said
        assert "Dove sta" in said and f"Gusti e ciò che non sopporti · {GUSTI}" in said
        assert "Chi l'ha scritto" in said and "è nato o cambiato nel file" in said
        assert "Altri" not in said and "row-memory" not in page.text
        await console.post(
            "/console/memory/correct",
            data={"id": identifier, "phrase": "Ama il mare.", "seen": _field(page, "seen")},
        )
        page = await console.get("/console/memory/one", params={"id": identifier})
        assert "Chi l'ha scritto" not in markup.parse(page.text).text()
        kept.clock.advance(timedelta(days=8))
        (kept.folder / "copia.txt").write_text(f"  {identifier}\n", encoding="utf-8")
        (kept.folder / GUSTI).write_text("> Una nota.\n", encoding="utf-8")
        home = markup.parse((await console.get("/console/memory")).text).text()
        assert "Negli ultimi sette giorni" not in home and "Vengono dai file" not in home
        assert "Che ELA non ha capito" in home and "1 riga" in home
        assert "In un file che ELA non legge" in home


async def test_the_archive_is_searched_only_when_it_is_asked(kept: Kept) -> None:
    until = "detto da te il 2026-12-01 · fino al 2026-12-20 · lo so"
    await kept.begun(f"{PHRASE}\n  {until}\n  b3x8q1zd", f"Un piatto con lo {WORD}.")
    async with kept.browser() as console:
        for archive, there in (({}, False), ({"archive": "no"}, False), ({"archive": "yes"}, True)):
            found = await console.post("/console/memory/search", data={"words": WORD, **archive})
            page = markup.parse(found.text).text()
            assert f"Un piatto con lo {WORD}." in page
            assert (PHRASE in page) is there
            assert page.count("nell'archivio") == int(there)


@pytest.mark.parametrize("role", ["CONSOLE", "COMPANION"])
async def test_what_breaks_a_line_is_seen_in_a_page(kept: Kept, role: str) -> None:
    """The names of a file and of a topic are the person's, and the words they search: a tab in them
    is shown, as the Terminal shows it. A phrase that has one is no memory."""
    surface = "/console" if role == "CONSOLE" else "/companion"
    await kept.begun()
    (kept.folder / "co\tse.md").write_text(
        f"# Cose\tmie\n\n- {PHRASE}\n  b3x8q1zd\n\n- Con una\ttabulazione.\n", encoding="utf-8"
    )
    (kept.folder / "co\tpia.txt").write_text("c4y9r2ae b3x8q1zd", encoding="utf-8")
    async with kept.core() as core:
        found = (await core.get("/memory")).json()
        (topic,) = [one for one in found["topics"] if one["file"] == "co\tse.md"]
    async with kept.browser(role) as browser:
        home = (await browser.get(f"{surface}/memory")).text
        assert "Cose\\tmie" in home and "co\\tse.md, riga" in home
        inside = await browser.get(f"{surface}/memory/topic", params={"id": topic["id"]})
        assert "Cose\\tmie" in inside.text and "co\\tse.md" in inside.text
        one = (await browser.get(f"{surface}/memory/one", params={"id": "b3x8q1zd"})).text
        assert "Cose\\tmie · co\\tse.md" in one
        words = await browser.post(f"{surface}/memory/search", data={"words": "lo\tzafferanone"})
        assert "lo\\tzafferanone" in words.text
        (kept.folder / "co\tse.md").write_text("# Cose\tmie\n", encoding="utf-8")
        gone = (await browser.get(f"{surface}/memory")).text
        assert "co\\tpia.txt" in gone
    for page in (home, inside.text, one, words.text, gone):
        assert "e\tm" not in page and "o\t" not in page


def test_what_an_editor_says_of_ela_s_lines_is_explained() -> None:
    """The name of the button is the one of AppKit in Italian (``Document.loctable``, «Save
    Anyway»), read on macOS 26.6 on 2026-12-29."""
    said = memory_words.WHOSE_CHANGE
    assert "modificato da un'altra applicazione" in said
    assert said.endswith("«Salva comunque» tiene ciò che hai scritto.")
    assert "perde" not in said  # it can go over what somebody else wrote meanwhile


@pytest.mark.parametrize("role", SURFACES)
async def test_a_memory_ela_does_not_use_now_is_said_in_the_page(kept: Kept, role: str) -> None:
    await kept.begun(PHRASE, "Ama il mare.")
    identifier = await kept.id_of(PHRASE)
    whole = (kept.folder / GUSTI).read_text(encoding="utf-8")
    noted = whole.replace(f"  {identifier}\n", f"  {identifier}\n  una nota\n")
    (kept.folder / GUSTI).write_text(noted, encoding="utf-8")
    async with kept.browser(role) as browser:
        said = _said(await browser.get(f"{SURFACES[role]}/memory"))
    assert "scrivi la frase su una riga sola" in said
    assert "un ricordo che ELA conosce, e intanto non è in uso." in said


@pytest.mark.parametrize("role", SURFACES)
async def test_what_is_written_over_what_a_page_forgot_is_kept(kept: Kept, role: str) -> None:
    surface = SURFACES[role]
    await kept.begun(PHRASE, "Ama il mare.")
    identifier = await kept.id_of(PHRASE)
    editor = (kept.folder / GUSTI).read_text(encoding="utf-8")
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        gone = {"id": identifier, "seen": _field(page, "seen")}
        assert (await browser.post(f"{surface}/memory/forget", data=gone)).status_code == 303
        new = editor.replace(PHRASE, "Adora il prezzemolo.")
        (kept.folder / GUSTI).write_text(new, encoding="utf-8")
        found = await browser.post(f"{surface}/memory/search", data={"words": "prezzemolo"})
        assert "Adora il prezzemolo." in _said(found)
    assert await kept.id_of("Adora il prezzemolo.") != identifier


@pytest.mark.parametrize("role", SURFACES)
async def test_each_wait_is_said_by_itself_and_answered_by_itself(kept: Kept, role: str) -> None:
    """Two that ELA forgets, each at its hour, and one it asks about: what is true of one is not
    said of another, and the answer to one is not the answer to another."""
    surface = SURFACES[role]
    supper = "Cena alle otto."
    await kept.begun("Ama il mare.", "Vive a Milano.", "Va in bici.", supper, PHRASE)
    await kept.begun("La sorella si chiama Marta.", file="persone-importanti.md")
    ids = {one: await kept.id_of(one) for one in (PHRASE, supper, "La sorella si chiama Marta.")}
    whole = (kept.folder / GUSTI).read_text(encoding="utf-8")
    async with kept.browser(role) as browser:
        (kept.folder / GUSTI).write_text(whole[: whole.index(f"- {PHRASE}")], encoding="utf-8")
        await browser.get(f"{surface}/memory")
        kept.clock.advance(timedelta(minutes=3))
        (kept.folder / GUSTI).write_text(whole[: whole.index(f"- {supper}")], encoding="utf-8")
        (kept.folder / "persone-importanti.md").unlink()
        page = await browser.get(f"{surface}/memory")
        said = _said(page)
        first, second = _fields(page, "ids")
        assert set(first.split()) == {ids[PHRASE], ids[supper]}
        assert second == ids["La sorella si chiama Marta."]
        pressed = [one for one in markup.parse(page.text).walk() if one.get("name") == "what"]
        assert [one.get("value") for one in pressed] == ["put back", "forget"] * 2
        for phrase, after in ((PHRASE, WAIT), (supper, WAIT + timedelta(minutes=3))):
            hour = (NOON + after).astimezone().strftime("%H:%M")
            assert f"{phrase} ELA lo dimentica alle {hour}." in said
        assert said.count("ELA lo dimentica alle") == 2
        going, asking = (
            said.index(memory_words.TAKEN_AWAY),
            said.index(memory_words.MAY_BE_AN_ERROR),
        )
        assert going < said.index(PHRASE) < asking < said.index("La sorella si chiama Marta.")
        done = await browser.post(
            f"{surface}/memory/back", data={"what": "put back", "ids": second}
        )
        assert done.status_code == 303
        page = await browser.get(f"{surface}/memory")
        assert _fields(page, "ids") == [first]
        assert memory_words.MAY_BE_AN_ERROR not in _said(page)


async def test_what_was_taken_away_on_purpose_is_said_with_its_hour(kept: Kept) -> None:
    """Nothing to decide: at that hour ELA forgets it, unless it is put back."""
    await kept.begun("Ama il mare.", "Vive a Milano.", PHRASE)
    identifier = await kept.id_of(PHRASE)
    whole = (kept.folder / GUSTI).read_text(encoding="utf-8")
    (kept.folder / GUSTI).write_text(whole[: whole.index(f"- {PHRASE}")], encoding="utf-8")
    async with kept.browser("COMPANION") as phone:
        page = await phone.get("/companion/memory")
        ends = (NOON + WAIT).astimezone().strftime("%H:%M")
        assert f"ELA lo dimentica alle {ends}." in _said(page)
        back = await phone.post(
            "/companion/memory/back", data={"what": "put back", "ids": _field(page, "ids")}
        )
        assert (back.status_code, back.headers["location"]) == (303, "/companion/memory")
        assert (
            await phone.get("/companion/memory/one", params={"id": identifier})
        ).status_code == 200


@pytest.mark.parametrize("role", ["CONSOLE", "COMPANION"])
async def test_a_correction_that_was_lost_is_given_again_from_the_page(
    kept: Kept, role: str
) -> None:
    """The block of before came back while ELA was off: the page asks which one is right. And a
    memory that is only in a file ELA does not read is said with the file."""
    surface = "/console" if role == "CONSOLE" else "/companion"
    name = "co\tse.md"  # and what a page cannot say of a name is seen here too
    await kept.begun(PHRASE, "Ama il mare.", "Vive a Milano.", file=name)
    identifier = await kept.id_of(PHRASE)
    old = (kept.folder / name).read_text(encoding="utf-8")
    async with kept.core() as core:
        seen = (await core.get(f"/memory/items/{identifier}")).json()["seen"]
        said = {"phrase": "Adora il prezzemolo.", "seen": seen}
        await core.post(f"/memory/items/{identifier}/correct", json=said)
    await kept.ela.memory.close()
    sea = old[old.index("- Ama il mare.") : old.index("- Vive a Milano.")]
    (kept.folder / name).write_text(old.replace(sea, ""), encoding="utf-8")
    (kept.folder / "altrove.txt").write_text(sea, encoding="utf-8")
    await kept.ela.memory.begin()
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory")
        text = markup.parse(page.text).text()
        assert "c'è una correzione più recente" in text
        assert "co\\tse.md, riga" in text and name not in page.text
        assert "altrove.txt" in text
        assert _field(page, "id") == identifier
        done = await browser.post(
            f"{surface}/memory/correct",
            data={"id": identifier, "seen": "", "phrase": "Adora il prezzemolo."},
        )
        assert done.status_code == 303, done.text
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        assert "Adora il prezzemolo." in markup.parse(page.text).text()


def _presses(page: Response, surface: str) -> set[str]:
    """What the page lets who reads it do."""
    return {
        (one.get("action") or "").removeprefix(f"{surface}/memory/")
        for one in markup.parse(page.text).walk()
        if one.tag == "form"
    }


@pytest.mark.parametrize("role", SURFACES)
async def test_where_ela_cannot_write_it_is_said_and_nothing_that_would_be_refused_is_there(
    kept: Kept, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    surface = SURFACES[role]
    folder = {"open"} if role == "CONSOLE" else set()
    await kept.begun(PHRASE, "Ama il mare.", "Vive a Milano.")
    identifier = await kept.id_of(PHRASE)
    old = (kept.folder / GUSTI).read_text(encoding="utf-8")
    async with kept.core() as core:
        seen = (await core.get(f"/memory/items/{identifier}")).json()["seen"]
        said = {"phrase": "Adora il prezzemolo.", "seen": seen}
        await core.post(f"/memory/items/{identifier}/correct", json=said)
    await kept.ela.memory.close()
    sea = old[old.index("- Ama il mare.") : old.index("- Vive a Milano.")]
    (kept.folder / GUSTI).write_text(old.replace(sea, ""), encoding="utf-8")
    await kept.ela.memory.begin()  # one that is missing, and one ELA has lost the words of
    await kept.begun("Una riga nuova.")
    with monkeypatch.context() as patched:
        patched.setattr(DiskMemoryFiles, "can_exchange", lambda _: False)
        await kept.ela.memory.close()
        await kept.ela.memory.begin()
        async with kept.core() as core:
            whole = (await core.get("/memory")).json()
            milan = next(iter(await _found(core, "Milano")))
            one = (await core.get(f"/memory/items/{milan}")).json()
        reason = "scambiare due file"
        assert (whole["standing"], whole["writes"], one["writes"]) == ("OPEN", False, False)
        assert reason in whole["why"]
        async with kept.browser(role) as browser:
            home = await browser.get(f"{surface}/memory")
            assert reason in _said(home) and memory_words.READS_ONLY in _said(home)
            assert _presses(home, surface) == {"search", *folder}
            assert memory_words.WAITS in _said(home)
            page = await browser.get(f"{surface}/memory/one", params={"id": milan})
            assert _presses(page, surface) == set()
            assert memory_words.NOT_NOW in _said(page)
    async with kept.browser(role) as browser:
        home = await browser.get(f"{surface}/memory")
        assert _presses(home, surface) == {"search", "back", "correct", *folder}
        assert memory_words.READS_ONLY not in _said(home)
        page = await browser.get(f"{surface}/memory/one", params={"id": milan})
        assert _presses(page, surface) == {"correct", "forget"}
        assert memory_words.NOT_NOW not in _said(page)


async def _found(core: AsyncClient, words: str) -> list[str]:
    found = (await core.post("/memory/search", json={"words": words})).json()
    return [one["id"] for one in found["items"]]


@pytest.mark.parametrize("role", SURFACES)
async def test_a_name_that_has_a_word_of_it_is_said_before_the_gesture(
    kept: Kept, role: str
) -> None:
    """Who gave it is the person, and it stays: on the page of the memory, and beside it when its
    block was taken away from the file."""
    surface = SURFACES[role]
    name = f"lo {WORD}.md"
    await kept.begun(PHRASE)
    others = "".join(f"\n- {one}\n" for one in ("Ama il mare.", "Vive a Milano."))
    (kept.folder / name).write_text(others, encoding="utf-8")
    identifier, sea = await kept.id_of(PHRASE), await kept.id_of("Ama il mare.")
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        assert memory_words.named_said((name,)) in _said(page)
        assert f"{name}. Quel nome l'hai dato tu, e resta." in _said(page)
        page = await browser.get(f"{surface}/memory/one", params={"id": sea})
        assert name not in _said(page).replace(f"lo {WORD} · {name}", "")
        whole = (kept.folder / GUSTI).read_text(encoding="utf-8")
        (kept.folder / GUSTI).write_text(whole[: whole.index(f"- {PHRASE}")], encoding="utf-8")
        page = await browser.get(f"{surface}/memory")
        assert memory_words.named_said((name,)) in _said(page)
    async with kept.core() as core:
        (absent,) = (await core.get("/memory")).json()["absent"]
        assert absent["named"] == [name]
        await core.post("/memory/absent", json={"do": "forget", "ids": [identifier]})
    assert (kept.folder / name).exists()
    two = memory_words.named_said((name, GUSTI))
    assert two.endswith(f"{name}, {GUSTI}. Quei nomi li hai dati tu, e restano.")


@pytest.mark.parametrize("role", SURFACES)
async def test_a_search_says_how_many_it_does_not_show(kept: Kept, role: str) -> None:
    surface = SURFACES[role]
    until = "detto da te il 2026-12-01 · fino al 2026-12-20 · lo so"
    await kept.begun(*(f"Lo {WORD} numero {one}." for one in range(23)))
    await kept.begun(*(f"Lo {WORD} di prima {one}.\n  {until}" for one in range(21)))
    async with kept.browser(role) as browser:
        for archive, more in (({}, (3, 0)), ({"archive": "yes"}, (3, 1))):
            found = await browser.post(f"{surface}/memory/search", data={"words": WORD, **archive})
            assert memory_words.more_said(*more) in _said(found)
            assert _said(found).count("nell'archivio") == (20 + 1 if archive else 0)
        few = await browser.post(f"{surface}/memory/search", data={"words": "niente"})
        assert "Ancora con queste parole" not in _said(few)
        async with kept.core() as core:
            identifier = (await _found(core, WORD))[0]
        page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
        assert memory_words.more_said(23 - 1 - 8, 21 - 8) in _said(page)


async def test_the_memory_of_another_ela_has_nothing_to_press(kept: Kept) -> None:
    await kept.begun(PHRASE)
    state = kept.folder / ".stato.json"
    read = json.loads(state.read_text(encoding="utf-8"))
    state.write_text(json.dumps({**read, "ela": "un'altra"}), encoding="utf-8")
    async with kept.browser() as console:
        page = await console.get("/console/memory")
    assert memory_words.STANDS[Standing.ANOTHER_S] in markup.parse(page.text).text()
    assert "/console/memory/open" not in page.text
    assert "/console/memory/anew" not in page.text


async def test_a_memory_whose_folder_is_gone_is_said_and_begun_again_from_the_mac(
    kept: Kept,
) -> None:
    await kept.begun(PHRASE)
    kept.folder.rename(kept.folder.with_name("altrove"))
    async with kept.browser("COMPANION") as phone:
        page = (await phone.get("/companion/memory")).text
        assert memory_words.STANDS[Standing.GONE] in markup.parse(page).text()
        assert "/memory/anew" not in page
    async with kept.browser() as console:
        assert "/console/memory/anew" in (await console.get("/console/memory")).text
        assert not kept.folder.exists()  # looking makes nothing
        assert (await console.post("/console/memory/anew")).status_code == 303
        assert "/console/memory/open" in (await console.get("/console/memory")).text
    async with kept.core() as core:
        assert (await core.get("/memory")).json()["total"] == 0
        assert (await core.post("/memory/anew")).status_code == 409  # there is one


@pytest.mark.parametrize("role", SURFACES)
async def test_with_no_folder_there_is_only_the_answer_that_can_be_given(
    kept: Kept, role: str
) -> None:
    """Forgetting is written in the folder: it is not offered. The blocks go back, and make it."""
    surface = SURFACES[role]
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    kept.folder.rename(kept.folder.with_name("altrove"))
    async with kept.browser(role) as browser:
        page = await browser.get(f"{surface}/memory")
        assert PHRASE in _said(page)
        assert "Sì, dimenticali" not in _said(page)
        assert "Rimettili nei file" in _said(page)
        refused = await browser.post(
            f"{surface}/memory/back", data={"ids": identifier, "what": "forget"}
        )
        assert refused.status_code == 409  # as it was
        await browser.post(f"{surface}/memory/back", data={"ids": identifier, "what": "put back"})
    async with kept.core() as core:
        seen = (await core.get("/memory")).json()
        assert (seen["standing"], seen["total"], seen["absent"]) == ("OPEN", 1, [])


# Nothing said here is written elsewhere -----------------------------------------------------------


async def test_no_gesture_writes_a_word_in_the_database_the_audit_or_a_log(
    kept: Kept, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    await kept.begun(PHRASE)
    identifier = await kept.id_of(PHRASE)
    for role in ("CONSOLE", "COMPANION"):
        surface = "/console" if role == "CONSOLE" else "/companion"
        async with kept.browser(role) as browser:
            await browser.get(f"{surface}/memory")
            await browser.post(f"{surface}/memory/search", data={"words": WORD, "archive": "yes"})
            page = await browser.get(f"{surface}/memory/one", params={"id": identifier})
            seen = _field(page, "seen")
            await browser.post(
                f"{surface}/memory/correct",
                data={"id": identifier, "phrase": f"Adora lo {WORD}, {role}.", "seen": seen},
            )
    async with kept.core() as core:
        seen = (await core.get(f"/memory/items/{identifier}")).json()["seen"]
        await core.post(f"/memory/items/{identifier}/forget", json={"seen": seen})
        trail = (await core.get("/audit", params={"limit": 500})).text
    assert WORD not in trail
    assert WORD not in caplog.text
    with sqlite3.connect(kept.database) as database:
        dump = "\n".join(database.iterdump())
    assert WORD not in dump
    assert "Gusti" not in dump
    assert identifier not in json.dumps(dump)


@pytest.mark.parametrize("how", ["the disk denies a file", "a mistake of ELA's"])
async def test_a_word_that_is_in_an_error_goes_nowhere(
    kept: Kept, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    """The name of a file is a word of the person's, and an error of the system has it in its text;
    one of ELA's could have a phrase. Neither is in what is answered, in a log, in the audit."""
    caplog.set_level(logging.DEBUG)
    name = f"{WORD}.md"
    await kept.begun("Ama il mare.")
    (kept.folder / name).write_text("- Vive a Milano.\n", encoding="utf-8")
    milan = await kept.id_of("Vive a Milano.")
    async with kept.core() as core:
        seen = (await core.get(f"/memory/items/{milan}")).json()["seen"]

    def breaks(files: DiskMemoryFiles, one: str, *_: object) -> None:
        if one != name:
            raise AssertionError(one)
        if how == "the disk denies a file":
            raise PermissionError(errno.EPERM, "Operation not permitted", str(kept.folder / one))
        raise UnicodeEncodeError("utf-8", f"{WORD}\udcff", 0, 1, WORD)

    refused: list[Response] = []
    said = {"phrase": "Vive a Roma.", "seen": seen}
    with monkeypatch.context() as patched:
        if how == "the disk denies a file":
            patched.setattr(DiskMemoryFiles, "exchange", breaks)
            async with kept.core() as core:
                for _ in range(2):
                    refused.append(await core.post(f"/memory/items/{milan}/correct", json=said))
        else:
            await kept.ela.memory.close()
            patched.setattr(DiskMemoryFiles, "read", _only(name, breaks))
            await kept.ela.memory.begin()
            async with kept.core() as core:
                refused.append(await core.post(f"/memory/items/{milan}/correct", json=said))
                refused.append(await core.get("/memory"))
        async with kept.browser() as console:
            refused.append(
                await console.post("/console/memory/correct", data={"id": milan, **said})
            )
    async with kept.core() as core:
        trail = (await core.get("/audit", params={"limit": 500})).text
    assert {one.status_code for one in refused} <= {200, 409}
    assert [one.status_code for one in refused].count(409) >= 2
    for one in refused:
        assert WORD not in one.text
    assert WORD not in caplog.text
    assert WORD not in trail
    with sqlite3.connect(kept.database) as database:
        assert WORD not in "\n".join(database.iterdump())


def _only(name: str, breaks: Callable[..., None]) -> Callable[..., bytes | None]:
    """The disk as it is, but for one file."""
    read = DiskMemoryFiles.read

    def reads(files: DiskMemoryFiles, one: str) -> bytes | None:
        if one == name:
            breaks(files, one)
        return read(files, one)

    return reads


async def test_the_words_of_a_memory_are_inert(kept: Kept) -> None:
    bad = "<script>alert(1)</script> & «altro»"
    await kept.begun(bad)
    identifier = await kept.id_of(bad)
    async with kept.browser() as console:
        page = await console.get("/console/memory/one", params={"id": identifier})
        found = await console.post("/console/memory/search", data={"words": "script alert"})
    for one in (page, found):
        assert "<script" not in one.text
        assert "&lt;script&gt;" in one.text


async def test_what_waits_to_be_learned_is_said_in_numbers(kept: Kept) -> None:
    """**No word of it**, and how many of them a «dimentica» threw away is said by who did it, too
    (ADR 0088 §9)."""
    await kept.begun("Ama il mare.")
    memory = kept.ela.memory
    await memory.say_yes(mark_of(TEXT), "mac")
    lost = await memory.learning.hears("Una prova di passaggio.")
    await memory.learning.loses(lost)
    secret = "la password è Girasole_77"  # pragma: allowlist secret
    source = await memory.learning.hears(f"Allora, {secret}.")
    await memory.learning.learns(source, answer(proposed("Ne ha una.", secret)), "end_turn")
    for one in ("Il martedì ho ceramica.", "Domani piove."):
        await memory.learning.hears(one)
    async with kept.browser() as browser, kept.core() as core:
        answered = await core.get("/memory")
        seen = answered.json()
        assert (seen["waiting"], seen["lost"], seen["thrown"], seen["kept_out"]) == (2, 1, 0, 1)
        page = _said(await browser.get("/console/memory"))
        assert "Cose che hai detto, da cui deve ancora imparare 2" in page
        assert "Cose che hai detto e non ha imparato, da quando è partita 1" in page
        assert "Ricordi che non ha scritto: avevano la forma di un segreto 1" in page
        assert "buttate via" not in page
        for word in ("passaggio", "ceramica", "piove", "Girasole"):
            assert word not in answered.text + page
        sea = await kept.id_of("Ama il mare.")
        as_read = (await core.get(f"/memory/items/{sea}")).json()["seen"]
        gone = await core.post(f"/memory/items/{sea}/forget", json={"seen": as_read})
        assert (gone.status_code, gone.json()["thrown"]) == (200, 2), gone.text
        page = _said(await browser.get("/console/memory"))
        assert "Cose che hai detto, buttate via con un «dimentica» 2" in page
        assert "deve ancora imparare" not in page
