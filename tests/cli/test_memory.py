"""``ela memory``: the memory from the Terminal (M15.4 §11; ADR 0087 §8)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from ela.api import create_app
from ela.cli import client
from ela.cli.errors import CONFIGURATION, REFUSED
from ela.cli.memory import FOR_NOW
from ela.composition import Ela, Settings, build
from ela.infrastructure.machine import DiskMemoryFiles
from ela.memory.the_yes import TEXT, mark_of
from ela.testing.fakes import FakeClock, FakePower
from tests.architecture.violations import PACKAGE_ROOT
from tests.cli.support import Cli, LoopTransport
from tests.composition.support import create_schema, database_url, declare
from tests.memory.support import GUSTI, NOON
from tests.memory.who_looks import who_looks, wrong_with

PHRASE = "Odia il coriandolo."


@dataclass
class Remembering:
    """The command line, the folder it opens, and what was shown."""

    cli: Cli
    ela: Ela
    folder: Path
    shown: list[Path]

    def write(self, *lines: str) -> None:
        with (self.folder / GUSTI).open("a", encoding="utf-8") as opened:
            opened.writelines(f"\n- {line}\n" for line in lines)

    async def lose(self, saved: str) -> None:
        """While ELA is off an editor left open saves what it had, and then ELA starts."""
        await self.ela.memory.close()
        (self.folder / GUSTI).write_text(saved, encoding="utf-8")
        await self.ela.memory.begin()

    async def id_of(self, words: str) -> str:
        found = await self.cli("memory", "search", words, "--json")
        identifier: str = json.loads(found.output)["items"][0]["id"]
        return identifier


@pytest.fixture
async def memory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> AsyncIterator[Remembering]:
    declare(monkeypatch, tmp_path)
    await create_schema(database_url(tmp_path))
    shown: list[Path] = []

    async def show(folder: Path) -> bool:
        shown.append(folder)
        return True

    settings = Settings.load()
    ela = await build(settings, clock=FakeClock(NOON), power=FakePower(), show_folder=show)
    application = create_app(ela)
    transport = LoopTransport(application, asyncio.get_running_loop())
    monkeypatch.setattr(
        client, "connect", lambda: client.open_client(settings.api, transport=transport)
    )
    try:
        async with application.router.lifespan_context(application):
            yield Remembering(Cli(transport), ela, settings.memory_dir, shown)
    finally:
        await ela.aclose()


async def test_alone_it_says_what_it_can_do(memory: Remembering) -> None:
    said = (await memory.cli("memory")).output
    assert "Usage" in said
    for one in ("list", "search", "show", "correct", "forget", "open", "anew", "missing"):
        assert one in said


async def test_it_opens_the_folder_and_then_there_is_a_memory(memory: Remembering) -> None:
    before = await memory.cli("memory", "list")
    assert before.exit_code == 0
    assert "ela memory open" in before.output
    opened = await memory.cli("memory", "open")
    assert opened.exit_code == 0
    assert str(memory.folder) in opened.output
    assert "changed by another application" in opened.output
    assert '"Save Anyway" («Salva comunque») keeps what you wrote.' in opened.output
    assert "nothing is lost" not in opened.output  # it can go over what somebody else wrote
    assert memory.shown == [memory.folder]
    memory.write(PHRASE)
    after = await memory.cli("memory", "list")
    assert "Gusti e ciò che non sopporti" in after.output
    assert "one place" in after.output


def _says_what_it_does_not_do_yet(output: str) -> None:
    wrong = wrong_with(FOR_NOW in output, who_looks(PACKAGE_ROOT))
    assert wrong is None, wrong


async def test_it_says_that_for_now_ela_does_not_look_at_it(memory: Remembering) -> None:
    """Decision 164: where the memory is listed — before there is one, when there is, when its
    folder is gone —, where the folder is opened, and where a new one is begun."""
    for command in (("list",), ("open",), ("list",)):
        said = await memory.cli("memory", *command)
        assert said.exit_code == 0
        _says_what_it_does_not_do_yet(said.output)
    memory.folder.rename(memory.folder.with_name("altrove"))
    gone = await memory.cli("memory", "list")
    assert "GONE" in gone.output
    _says_what_it_does_not_do_yet(gone.output)
    anew = await memory.cli("memory", "anew", "--confirm")
    assert anew.exit_code == 0
    _says_what_it_does_not_do_yet(anew.output)
    program = json.loads((await memory.cli("memory", "list", "--json")).output)
    assert FOR_NOW not in program.values()  # for a person, and not for a program


async def test_it_finds_shows_corrects_and_forgets(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE, "Il coriandolo cresce sul balcone.")
    identifier = await memory.id_of("odia")
    shown = await memory.cli("memory", "show", identifier)
    assert PHRASE in shown.output
    assert "Il coriandolo cresce sul balcone." in shown.output  # the others with the same words
    assert shown.output.startswith(PHRASE)  # for a person, and not for a program
    found = await memory.cli("memory", "search", "odia")
    assert found.output.startswith("ID ") and PHRASE in found.output
    corrected = await memory.cli("memory", "correct", identifier, "Ama il coriandolo.")
    assert corrected.exit_code == 0
    assert f"{identifier} now says: Ama il coriandolo." in corrected.output
    assert "Ama il coriandolo." in (memory.folder / GUSTI).read_text(encoding="utf-8")
    kept = await memory.cli("memory", "forget", identifier)
    assert kept.exit_code == REFUSED
    assert "nothing was forgotten" in kept.output and "(s/N)" not in kept.output
    assert identifier in (memory.folder / GUSTI).read_text(encoding="utf-8")
    gone = await memory.cli("memory", "forget", identifier, "--confirm")
    assert gone.exit_code == 0
    assert "Ama il coriandolo." not in (memory.folder / GUSTI).read_text(encoding="utf-8")
    assert (await memory.cli("memory", "show", identifier)).exit_code == REFUSED


async def test_what_is_written_over_what_it_forgot_is_kept(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE, "Ama il mare.")
    identifier = await memory.id_of("odia")
    editor = (memory.folder / GUSTI).read_text(encoding="utf-8")
    assert (await memory.cli("memory", "forget", identifier, "--confirm")).exit_code == 0
    new = editor.replace(PHRASE, "Adora il prezzemolo.")
    (memory.folder / GUSTI).write_text(new, encoding="utf-8")
    assert await memory.id_of("prezzemolo") != identifier


async def test_a_memory_ela_does_not_use_now_is_said_in_the_list(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE, "Ama il mare.")
    identifier = await memory.id_of("odia")
    whole = (memory.folder / GUSTI).read_text(encoding="utf-8")
    noted = whole.replace(f"  {identifier}\n", f"  {identifier}\n  una nota\n")
    (memory.folder / GUSTI).write_text(noted, encoding="utf-8")
    said = (await memory.cli("memory", "list")).output
    assert "scrivi la frase su una riga sola" in said
    assert "un ricordo che ELA conosce, e intanto non è in uso" in said


async def test_the_words_searched_are_in_the_body_and_never_in_the_address(
    memory: Remembering,
) -> None:
    await memory.cli("memory", "open")
    await memory.cli("memory", "search", "zafferanone", "--archive")
    transport = memory.cli.transport
    assert isinstance(transport, LoopTransport)
    assert not [one for one in transport.requests if "zafferanone" in str(one.url)]


async def test_the_archive_is_searched_only_when_it_is_asked(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    until = "detto da te il 2026-12-01 · fino al 2026-12-20 · lo so"
    memory.write(f"{PHRASE}\n  {until}\n  b3x8q1zd")
    assert PHRASE not in (await memory.cli("memory", "search", "coriandolo")).output
    assert PHRASE in (await memory.cli("memory", "search", "coriandolo", "--archive")).output


async def test_what_could_not_be_put_back_is_not_said_to_be_back(memory: Remembering) -> None:
    """Of one ELA has the words, and of the other it lost them with a restart."""
    await memory.cli("memory", "open")
    kept = ("Ama il mare.", "Vive a Milano.", "Cena alle otto.")
    memory.write(PHRASE, *kept)
    whole = {one: await memory.id_of(one) for one in (PHRASE, *kept)}
    file = memory.folder / GUSTI

    def without(phrase: str) -> str:
        blocks = file.read_text(encoding="utf-8").split("\n\n")
        return "\n\n".join(one for one in blocks if f"- {phrase}" not in one)

    await memory.lose(without(PHRASE))
    file.write_text(without(kept[0]), encoding="utf-8")
    back = await memory.cli("memory", "missing", "--put-back")
    assert back.exit_code == 0
    assert "they are back" not in back.output
    assert back.output.strip().endswith(f"still not in the files: {whole[PHRASE]}")
    assert kept[0] in file.read_text(encoding="utf-8")


async def test_what_is_missing_is_shown_and_answered(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE)
    await memory.id_of("odia")
    (memory.folder / GUSTI).unlink()
    asked = await memory.cli("memory", "missing")
    assert PHRASE in asked.output
    back = await memory.cli("memory", "missing", "--put-back")
    assert back.exit_code == 0
    assert "they are back in the files" in back.output
    assert PHRASE in (memory.folder / GUSTI).read_text(encoding="utf-8")
    (memory.folder / GUSTI).unlink()
    refused = await memory.cli("memory", "missing", "--forget")  # nobody said yes
    assert refused.exit_code == REFUSED
    assert "nothing was forgotten" in refused.output
    assert PHRASE in (await memory.cli("memory", "missing")).output
    assert (await memory.cli("memory", "missing", "--forget", "--confirm")).exit_code == 0
    assert "nothing is missing" in (await memory.cli("memory", "missing")).output


async def test_a_new_one_is_begun_only_with_a_yes_and_only_where_the_old_one_is_gone(
    memory: Remembering,
) -> None:
    await memory.cli("memory", "open")
    assert (await memory.cli("memory", "anew", "--confirm")).exit_code == REFUSED  # it is there
    memory.folder.rename(memory.folder.with_name("altrove"))
    assert "GONE: " in (await memory.cli("memory", "list")).output
    asked = await memory.cli("memory", "anew")
    assert asked.exit_code == REFUSED
    assert "put it back where it was" in asked.output
    assert not memory.folder.exists()
    begun = await memory.cli("memory", "anew", "--confirm")
    assert begun.exit_code == 0
    assert f"a new memory is in {memory.folder}" in begun.output
    assert (memory.folder / GUSTI).exists()


async def test_one_topic_is_listed_by_its_id(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE)
    whole = json.loads((await memory.cli("memory", "list", "--json")).output)
    ((gusti,),) = [[one["id"] for one in whole["topics"] if one["file"] == GUSTI]]
    inside = await memory.cli("memory", "list", gusti)
    assert PHRASE in inside.output
    assert "Gusti" not in inside.output.split("\n", 1)[0]
    assert (await memory.cli("memory", "list", "zzzz")).exit_code == REFUSED


async def test_what_is_in_the_files_and_not_used_is_said_with_its_line(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write("La carta è 4111 1111 1111 1111.", PHRASE)
    identifier = await memory.id_of("odia")
    (memory.folder / "copia.txt").write_bytes((memory.folder / GUSTI).read_bytes())
    said = (await memory.cli("memory", "list")).output
    assert f"{GUSTI}:3:" in said and "4111" not in said
    assert "copia.txt" not in said  # the memory is in its file: the copy hides nothing
    odd = (memory.folder / "copia.txt").rename(memory.folder / "co\tpia.txt")
    whole = (memory.folder / GUSTI).read_text(encoding="utf-8")
    (memory.folder / GUSTI).write_text(whole.split("\n", 1)[0] + "\n", encoding="utf-8")
    said = (await memory.cli("memory", "list")).output
    assert "co\\tpia.txt: the block of a memory, in a file ELA does not read" in said
    assert "\t" not in said
    (memory.folder / GUSTI).write_text(whole, encoding="utf-8")
    odd.rename(memory.folder / "copia.txt")
    gone = await memory.cli("memory", "forget", identifier, "--confirm")
    assert "copia.txt" in gone.output


@pytest.mark.parametrize(("answer", "code"), [("s", 0), ("", REFUSED), ("n", REFUSED)])
async def test_in_a_terminal_the_question_is_asked_and_only_a_yes_forgets(
    memory: Remembering, monkeypatch: pytest.MonkeyPatch, answer: str, code: int
) -> None:
    from ela.cli import memory as commands

    await memory.cli("memory", "open")
    memory.write(PHRASE)
    identifier = await memory.id_of("odia")
    monkeypatch.setattr(commands, "in_a_terminal", lambda: True)
    asked = await memory.cli("memory", "forget", identifier, input=f"{answer}\n")
    assert asked.exit_code == code
    assert PHRASE in asked.output and commands.OUT_OF_REACH in asked.output
    assert "Forget it? (s/N): " in asked.output
    still = PHRASE in (memory.folder / GUSTI).read_text(encoding="utf-8")
    assert still is (code == REFUSED)


async def test_a_list_says_when_ela_reads_and_does_not_write(
    memory: Remembering, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ela.cli import memory as commands

    await memory.cli("memory", "open")
    memory.write(PHRASE)
    assert commands.READS_ONLY not in (await memory.cli("memory", "list")).output
    monkeypatch.setattr(DiskMemoryFiles, "can_exchange", lambda _: False)
    await memory.ela.memory.close()
    await memory.ela.memory.begin()
    said = (await memory.cli("memory", "list")).output
    assert commands.READS_ONLY in said and "scambiare due file" in said
    assert "Gusti e ciò che non sopporti" in said


async def test_a_search_says_how_many_it_does_not_show(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    until = "detto da te il 2026-12-01 · fino al 2026-12-20 · lo so"
    memory.write(*(f"Il coriandolo numero {one}." for one in range(22)))
    memory.write(*(f"Il coriandolo di prima {one}.\n  {until}" for one in range(21)))
    said = (await memory.cli("memory", "search", "coriandolo")).output
    assert "not shown: 2 more in use" in said and "in the archive" not in said
    said = (await memory.cli("memory", "search", "coriandolo", "--archive")).output
    assert "not shown: 2 more in use, 1 more in the archive" in said
    identifier = await memory.id_of("coriandolo")
    said = (await memory.cli("memory", "show", identifier)).output
    assert "not shown: 13 more in use, 13 more in the archive" in said
    assert "not shown" not in (await memory.cli("memory", "search", "niente")).output


async def test_a_name_that_has_a_word_of_it_is_said_before_the_question(
    memory: Remembering,
) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE, "Ama il mare.", "Vive a Milano.")
    (memory.folder / "coriandolo.md").write_text("- Cena alle otto.\n", encoding="utf-8")
    identifier = await memory.id_of("odia")
    asked = await memory.cli("memory", "forget", identifier)
    assert asked.exit_code == REFUSED
    assert "coriandolo.md" in asked.output and "you gave it, and it stays" in asked.output
    whole = (memory.folder / GUSTI).read_text(encoding="utf-8")
    (memory.folder / GUSTI).write_text(
        whole.replace(whole[whole.index(f"- {PHRASE}") : whole.index("- Ama il mare.")], ""),
        encoding="utf-8",
    )
    said = (await memory.cli("memory", "missing")).output
    assert "coriandolo.md" in said and "you gave it, and it stays" in said


async def test_two_answers_together_are_none(memory: Remembering) -> None:
    refused = await memory.cli("memory", "missing", "--forget", "--put-back")
    assert refused.exit_code == CONFIGURATION


async def test_a_correction_ela_lost_the_words_of_is_said_again(memory: Remembering) -> None:
    """The Terminal finds by itself that there is nothing to give back of what was read."""
    await memory.cli("memory", "open")
    memory.write(PHRASE)
    identifier = await memory.id_of("odia")
    old = (memory.folder / GUSTI).read_text(encoding="utf-8")
    await memory.cli("memory", "correct", identifier, "Ama il coriandolo.")
    await memory.lose(old)
    said = json.loads((await memory.cli("memory", "list", "--json")).output)["strange"]
    assert [one["id"] for one in said] == [identifier]
    again = await memory.cli("memory", "correct", identifier, "Ama il coriandolo.")
    assert again.exit_code == 0, again.output
    assert "Ama il coriandolo." in (memory.folder / GUSTI).read_text(encoding="utf-8")


async def test_what_waits_to_be_learned_is_said_in_numbers(memory: Remembering) -> None:
    await memory.cli("memory", "open")
    memory.write(PHRASE)
    await memory.ela.memory.say_yes(mark_of(TEXT), "mac")
    await memory.ela.memory.learning.hears("Il martedì ho ceramica.")
    listed = await memory.cli("memory", "list")
    assert "said, and still to learn from 1" in " ".join(listed.output.split()), listed.output
    assert "ceramica" not in listed.output and "thrown away" not in listed.output
    gone = await memory.cli("memory", "forget", await memory.id_of(PHRASE), "--confirm")
    assert "ELA had still to learn from 1 of the things you said" in gone.output, gone.output
    listed = await memory.cli("memory", "list")
    assert "said, and thrown away by a forget 1" in " ".join(listed.output.split()), listed.output
