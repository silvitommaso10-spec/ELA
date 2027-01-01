"""The hand of the person: every row of the table of M15.4 §1 (criterion 7; ADR 0087 §3).

A file is changed as an editor changes it, and what is read afterwards is the memory and the file.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from ela.memory import OUT_FOR, WAIT, Lasts, Memory, Source, Sure, Use
from ela.memory.written import block
from tests.memory.support import GUSTI, NOON, World, line_of

FIVE = tuple(f"Gli piace la cosa numero {one}." for one in ("uno", "due", "tre", "quattro", "sei"))
TODAY = NOON.date().isoformat()


@pytest.fixture
def world(tmp_path) -> World:  # type: ignore[no-untyped-def]
    return World(tmp_path)


# A line and nothing else ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "line", ["- Odia il coriandolo.", "Odia il coriandolo.", "-Odia il coriandolo."]
)
def test_one_line_is_a_memory_the_person_said(world: World, line: str) -> None:
    before = world.version()
    world.add(line)
    memory = world.used()["Odia il coriandolo."]

    assert (memory.source, memory.sure, memory.lasts) == (
        Source.SAID,
        Sure.KNOWN,
        Lasts.UNTIL_IT_CHANGES,
    )
    assert memory.day == NOON.date()
    assert memory.delicate  # nobody has looked at it yet
    assert memory.quote is None
    written = world.text()
    assert line_of(written, "Odia il coriandolo.") == (
        f"detto da te il {TODAY} · finché non cambia · lo so · delicato"
    )
    assert f"\n  {memory.id}\n" in written
    assert world.version() == before + 1


def test_what_the_person_wrote_around_it_stays_byte_for_byte(world: World) -> None:
    world.add("## una nota mia\n\n> che cosa volevo dire qui\n\n- Odia il coriandolo.")
    world.look()
    assert "\n## una nota mia\n\n> che cosa volevo dire qui\n\n- Odia il coriandolo.\n  detto" in (
        world.text()
    )


def test_the_view_says_which_ones_came_from_the_files(world: World) -> None:
    world.remember("Odia il coriandolo.")
    assert [one.by_file for one in world.book.in_use()] == [True]


# A phrase that changes -----------------------------------------------------------------------


def test_a_changed_phrase_is_said_today_and_delicate(world: World) -> None:
    first = world.remember("Va in palestra il martedì.")["Va in palestra il martedì."]
    world.change(
        f"detto da te il {TODAY} · finché non cambia · lo so · delicato",
        "detto da te il 2026-01-05: «vado in palestra» · finché non cambia · credo che sia così",
    )
    world.look()
    world.change("Va in palestra il martedì.", "Va in dialisi il martedì.")
    memory = world.used()["Va in dialisi il martedì."]

    assert memory.id == first.id
    assert (memory.source, memory.day, memory.sure) == (Source.SAID, NOON.date(), Sure.KNOWN)
    assert memory.delicate
    assert memory.quote is None  # those words were said of another phrase
    assert "palestra" not in world.text()
    assert world.archived() == {}


READ_LINE = (
    "letto il 2026-12-01 su mail.example.com · finché non cambia · da una fonte poco affidabile"
)
A_READ_ONE = f"- Il volo parte alle 9:40.\n  {READ_LINE}\n  trovalo con: aereo · b3x8q1zd"


def test_a_read_one_whose_phrase_changes_stays_read(world: World) -> None:
    world.add(A_READ_ONE)
    world.look()
    world.change("alle 9:40", "alle 10:40")
    memory = world.used()["Il volo parte alle 10:40."]
    assert (memory.source, memory.where, memory.sure) == (
        Source.READ,
        "mail.example.com",
        Sure.UNRELIABLE,
    )
    assert memory.delicate


def test_a_read_one_becomes_the_person_s_when_they_write_so(world: World) -> None:
    world.add(A_READ_ONE)
    world.look()
    world.change(READ_LINE, "detto da te il 2026-12-28 · finché non cambia · lo so")
    memory = world.used()["Il volo parte alle 9:40."]
    assert (memory.source, memory.where, memory.sure) == (Source.SAID, None, Sure.KNOWN)


def test_a_read_one_left_as_a_line_is_not_said(world: World) -> None:
    """Taking the lines under a phrase away makes nothing the person's: it is the one it was."""
    world.add(A_READ_ONE)
    world.look()
    whole = world.text()
    world.save(
        whole.replace(f"  {READ_LINE}\n", "").replace("  trovalo con: aereo · b3x8q1zd\n", "")
    )
    memory = world.used()["Il volo parte alle 9:40."]
    assert (memory.id, memory.source, memory.words) == ("b3x8q1zd", Source.READ, ("aereo",))


# The second and the third line ----------------------------------------------------------------


def test_the_second_and_third_line_are_worth_what_the_person_wrote(world: World) -> None:
    memory = world.remember("Odia il coriandolo.")["Odia il coriandolo."]
    world.change(
        f"detto da te il {TODAY} · finché non cambia · lo so · delicato\n  {memory.id}",
        "detto da te il 2025-03-02: «mai coriandolo» · per sempre · credo che sia così\n"
        f"  trovalo con: cena, ristorante · {memory.id}",
    )
    now = world.used()["Odia il coriandolo."]
    assert now.id == memory.id
    assert (now.day.isoformat(), now.quote) == ("2025-03-02", "mai coriandolo")
    assert (now.lasts, now.sure, now.delicate) == (Lasts.FOREVER, Sure.THINK, False)
    assert now.words == ("cena", "ristorante")


# A block taken away ---------------------------------------------------------------------------


def test_a_block_taken_away_is_not_used_and_forgotten_after_ten_minutes(world: World) -> None:
    memories = world.remember(*FIVE)
    gone = memories[FIVE[1]]
    world.take_away(FIVE[1])

    assert FIVE[1] not in world.used()
    (absent,) = world.book.overview(world.clock.now()).absent
    assert (absent.id, absent.phrase, absent.asks) == (gone.id, FIVE[1], False)
    assert absent.forgets_at == NOON + WAIT
    assert WAIT.total_seconds() == 600

    world.later(minutes=9, seconds=59)
    assert not world.book.forgotten(gone.id)
    world.later(seconds=1)
    assert world.book.forgotten(gone.id)
    assert world.book.overview(world.clock.now()).absent == ()


def test_a_block_that_comes_back_elsewhere_was_moved(world: World) -> None:
    memories = world.remember(*FIVE)
    block = next(one for one in world.text().split("\n\n") if FIVE[1] in one)
    world.take_away(FIVE[1])
    world.look()
    world.later(minutes=5)
    world.add(block, "obiettivi.md")
    assert world.used()[FIVE[1]] == memories[FIVE[1]]
    world.later(minutes=20)
    assert not world.book.forgotten(memories[FIVE[1]].id)
    assert world.used()[FIVE[1]].id == memories[FIVE[1]].id


def test_a_block_that_is_in_two_places_is_used_once_and_shown(world: World) -> None:
    memories = world.remember(*FIVE)
    block = next(one for one in world.text().split("\n\n") if FIVE[1] in one)
    world.add(block, "obiettivi.md")
    assert len(world.used()) == 5
    assert [one.file for one in world.book.overview(NOON).strange] == ["obiettivi.md"]
    # and the one that stays is the same memory, not a second one
    world.take_away(FIVE[1])
    assert world.used()[FIVE[1]] == memories[FIVE[1]]
    assert world.book.overview(NOON).absent == ()


def test_a_copied_block_with_another_phrase_is_another_memory(world: World) -> None:
    memories = world.remember(*FIVE)
    block = next(one for one in world.text().split("\n\n") if FIVE[1] in one)
    world.add(block.replace(FIVE[1], "Gli piace il mare."), "obiettivi.md")
    now = world.used()
    assert now[FIVE[1]].id == memories[FIVE[1]].id
    assert now["Gli piace il mare."].id not in {one.id for one in memories.values()}


def test_an_id_in_a_file_ela_does_not_read_is_not_missing(world: World) -> None:
    """The rename of a file is not a «forget»: the id is looked for in every file first."""
    memories = world.remember(*FIVE)
    (world.folder / GUSTI).rename(world.folder / "gusti.txt")
    assert world.used() == {}
    seen = world.book.overview(NOON)
    assert seen.absent == ()
    assert {one.id for one in seen.elsewhere} == {one.id for one in memories.values()}
    assert {one.file for one in seen.elsewhere} == {"gusti.txt"}
    world.later(minutes=30)
    assert not any(world.book.forgotten(one.id) for one in memories.values())
    (world.folder / "gusti.txt").rename(world.folder / GUSTI)
    assert world.used() == memories


# What may be a mistake ------------------------------------------------------------------------


def test_more_than_three_blocks_together_ask(world: World) -> None:
    ten = tuple(f"Una cosa che sa, la numero {one}." for one in range(10, 20))
    world.remember(*ten)
    world.take_away(*ten[:4])
    assert len(world.used()) == 6
    absent = world.book.overview(NOON).absent
    assert [one.asks for one in absent] == [True] * 4
    assert {one.forgets_at for one in absent} == {None}
    world.later(hours=5)
    assert not any(world.book.forgotten(one.id) for one in absent)


def test_three_blocks_of_ten_do_not_ask(world: World) -> None:
    ten = tuple(f"Una cosa che sa, la numero {one}." for one in range(10, 20))
    world.remember(*ten)
    world.take_away(*ten[:3])
    world.look()
    assert [one.asks for one in world.book.overview(NOON).absent] == [False] * 3


def test_half_a_file_asks(world: World) -> None:
    world.remember(*FIVE[:4])
    world.take_away(*FIVE[:2])
    world.look()
    assert [one.asks for one in world.book.overview(NOON).absent] == [True, True]


@pytest.mark.parametrize("what", ["a file", "the folder"])
def test_a_whole_file_or_the_folder_ask_and_are_put_back(world: World, what: str) -> None:
    memories = world.remember(*FIVE)
    if what == "a file":
        (world.folder / GUSTI).unlink()
    else:
        world.folder.rename(world.folder.with_name("altrove"))
    assert world.used() == {}
    absent = world.book.overview(NOON).absent
    assert {one.phrase for one in absent} == set(FIVE)
    assert all(one.asks and one.kept for one in absent)
    world.later(days=2)
    world.book.put_back([one.id for one in absent], world.clock.now())
    assert world.used() == memories


def test_after_a_restart_what_is_gone_cannot_be_put_back_and_ela_says_so(world: World) -> None:
    memories = world.remember(*FIVE)
    (world.folder / GUSTI).unlink()
    world.look()
    world.restart()
    absent = world.book.overview(NOON).absent
    assert {one.id for one in absent} == {one.id for one in memories.values()}
    assert not any(one.kept or one.phrase for one in absent)
    with pytest.raises(Exception, match="non ho più le sue parole"):
        world.book.put_back([absent[0].id], NOON)


# What ELA does not understand ------------------------------------------------------------------


@pytest.mark.parametrize(
    "strange",
    [
        "- Un volo.\n  detto da te il 2026-13-45 · per sempre · lo so",
        "- Un volo.\n  letto il 2026-12-01 su example.com · per sempre · lo so",
        "- Un volo.\n  qualcosa che non è una riga di ELA",
        f"- {'lunga ' * 41}",
        "- Un volo\u200b nascosto.",
        "- Un volo.\nattaccato senza spazi",
        "- Un volo.\n  detto da te\u200b il 2026-12-01 · per sempre · lo so",
        "due righe\nuna sotto l'altra",
        "```\ncodice\n```",
        "Cose che odio:",
        "- Un volo.\n  detto da te il 2026-12-01 · per sempre · lo so\n  trovalo con: "
        "a1, b2, c3, d4, e5, f6, g7, h8, i9 · b3x8q1zd",
    ],
)
def test_what_ela_does_not_understand_stays_and_is_shown(world: World, strange: str) -> None:
    world.add(strange)
    assert world.used() == {}
    assert f"\n{strange}\n" in world.text()
    shown = world.book.overview(NOON).strange
    assert shown
    assert all(one.why for one in shown)
    assert {one.file for one in shown} == {GUSTI}


@pytest.mark.parametrize(
    "strange",
    ["* Ama il mare.", "Cose che odio:", "  Ama il mare.", "Ama il mare.\n- Vive a Roma."],
)
def test_what_is_not_written_as_a_memory_is_told_how_one_is(world: World, strange: str) -> None:
    """A person who writes ``*`` for a point has written a point: what they are told is what a
    memory begins with."""
    world.add(strange)
    world.look()
    (shown,) = world.book.overview(NOON).strange
    assert "«- »" in shown.why
    assert "né un punto" not in shown.why


def test_a_line_broken_inside_a_phrase_leaves_it_in_use(world: World) -> None:
    """What was left of a correction in TextEdit on 2026-12-29: a full stop by itself, under the
    phrase. The file stays as it is until something else asks to write that block."""
    memory = world.remember("Odia il finocchio.", "Vive a Milano.")["Odia il finocchio."]
    world.change("Odia il finocchio.", "Odia il finocchio\n.")
    assert world.used()["Odia il finocchio."] == memory
    broken = f"- Odia il finocchio\n.\n  {line_of(world.text(), 'Vive a Milano.')}\n  {memory.id}\n"
    assert broken in world.text()
    seen = world.book.overview(NOON)
    assert (seen.strange, seen.absent) == ((), ())
    assert [one.memory for one in world.book.search("finocchio", archive=False).items] == [memory]
    world.restart()
    assert world.used()["Odia il finocchio."] == memory
    assert broken in world.text()
    world.book.correct(memory.id, "Ama il finocchio.", NOON)
    assert "- Ama il finocchio.\n  detto" in world.text() and "\n.\n" not in world.text()


@pytest.mark.parametrize(
    "broken",
    [
        "Odia il finoc\nchio crudo.",
        "Odia il\nfinocchio\n  crudo.",
        "Odia  \n\t il finoc\n chio crudo\n.",
        "\n  Odia il finocchio crudo.",
    ],
)
@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_wherever_a_phrase_is_broken_it_is_the_one_ela_knows(
    world: World, broken: str, ending: str
) -> None:
    """Between two words or inside one, up to three times: the print of the phrase says it."""
    memory = world.remember("Odia il finocchio crudo.")["Odia il finocchio crudo."]
    written = world.text().replace("Odia il finocchio crudo.", broken).replace("\n", ending)
    for _ in range(2):
        world.save(written)
        assert world.used() == {memory.phrase: memory}
        assert world.book.overview(NOON).strange == ()
        world.restart()


def test_a_phrase_broken_before_a_dash_is_a_phrase_and_not_two(world: World) -> None:
    """A dash right before a letter begins a point, and here it does not: ELA knows the phrase."""
    memory = world.remember("Odia il finocchio -crudo o cotto.")[
        "Odia il finocchio -crudo o cotto."
    ]
    world.change("finocchio -crudo", "finocchio\n-crudo")
    assert world.used() == {memory.phrase: memory}
    assert world.book.overview(NOON).strange == ()


def test_a_broken_phrase_in_two_files_is_shown_where_it_is(world: World) -> None:
    memory = world.remember("Odia il finocchio.")["Odia il finocchio."]
    world.change("Odia il finocchio.", "Odia il finocchio\n.")
    copied = world.text().split("\n", 2)[2]
    world.save(f"# Cibo\n\nCose:\n\n{copied}", "cibo.md")
    assert world.used() == {memory.phrase: memory}
    shown = [one for one in world.book.overview(NOON).strange if "se ne usa uno solo" in one.why]
    assert [(one.file, one.line) for one in shown] == [("cibo.md", 5)]


def test_a_block_moved_in_from_the_edge_is_not_a_broken_phrase(world: World) -> None:
    """Nothing is broken in it: it is written as no memory is, and is shown as it was before."""
    world.remember("Odia il finocchio.")
    first, _, block = world.text().split("\n", 2)
    for more in ("", "Non più vere:\n\n"):
        moved = "".join(f"  {one}\n" for one in block.splitlines())
        world.save(f"{first}\n\n{more}{moved}")
        assert world.used() == {}
        assert NOT_USED in world.book.overview(NOON).strange[-1].why


@pytest.mark.parametrize("under", ["trovalo con: Rialto, cena · {id}", "a quote"])
def test_what_is_new_under_a_phrase_of_before_is_not_lost(world: World, under: str) -> None:
    """An editor of before still has the phrase ELA has corrected since. **The phrase is not said
    now, and what the person writes under it is**: ELA had never read it."""
    memory = world.remember("Odia il pesce.")["Odia il pesce."]
    editor = world.text()
    world.book.correct(memory.id, "Odia il pesce crudo.", NOON)
    if under == "a quote":
        world.save(editor.replace(f"{NOON.date()} ·", f"{NOON.date()}: «mai a Rialto» ·"))
    else:
        world.save(editor.replace(memory.id, under.format(id=memory.id)))
    now = world.used()["Odia il pesce crudo."]
    assert now.id == memory.id
    assert (now.quote, now.words) == (
        ("mai a Rialto", ()) if under == "a quote" else (None, ("Rialto", "cena"))
    )
    assert "Rialto" in world.text()


def test_a_phrase_broken_four_times_is_not_put_together(world: World) -> None:
    world.remember("Odia il finocchio crudo.")
    world.change("Odia il finocchio crudo.", "Odia\n  il\n  finocchio\n  crudo\n.")
    assert world.used() == {}
    assert len(world.book.overview(NOON).strange) == 1


def test_a_phrase_of_before_that_is_broken_is_the_one_of_before(world: World) -> None:
    """It is as if it were on one line: in an editor of before it is what ELA has corrected since,
    in one of now it is a correction."""
    memory = world.remember("Odia il finocchio.")["Odia il finocchio."]
    editor = world.text()
    world.book.correct(memory.id, "Ama il finocchio.", NOON)
    broken = "Odia il finoc\nchio."
    world.save(editor.replace("Odia il finocchio.", broken) + "\n- Vive a Milano.\n")
    assert set(world.used()) == {"Ama il finocchio.", "Vive a Milano."}
    world.change("Ama il finocchio.", broken)
    assert set(world.used()) == {"Odia il finocchio.", "Vive a Milano."}


def test_a_note_under_a_phrase_is_a_note(world: World) -> None:
    """It is not a phrase the memory ever had, so nobody makes one of the two: the file stays to the
    byte, with the words the person had said, and the view says what to do."""
    quote = "«mai, nemmeno a Natale»"
    world.add(f"- Odia il finocchio.\n  detto da te il 2026-12-20: {quote} · per sempre · lo so")
    assert world.used()["Odia il finocchio."].quote == quote[1:-1]
    written = world.text().replace(
        "- Odia il finocchio.\n", "- Odia il finocchio.\n  E anche il sedano.\n"
    )
    world.save(written)
    for _ in range(2):
        assert world.used() == {}
        assert (
            f"- Odia il finocchio.\n  E anche il sedano.\n  detto da te il 2026-12-20: {quote}"
            in (world.text())
        )
        (shown,) = world.book.overview(NOON).strange
        assert "scrivi la frase su una riga sola" in shown.why and shown.why.endswith(
            "lì c'è un ricordo che ELA conosce, e intanto non è in uso"
        )
        world.restart()
    world.change("  E anche il sedano.\n", "")
    assert world.used()["Odia il finocchio."].quote == quote[1:-1]


def test_a_correction_with_a_broken_line_waits_for_it_to_be_one(world: World) -> None:
    """ELA has not that phrase, and does not make one: it is in use from when it is on one line."""
    memory = world.remember("Odia il finocchio.")["Odia il finocchio."]
    world.change("Odia il finocchio.", "Ama il\n  finocchio.")
    for _ in range(2):
        assert world.used() == {}
        (shown,) = world.book.overview(NOON).strange
        assert "scrivi la frase su una riga sola" in shown.why and "non è in uso" in shown.why
        assert "- Ama il\n  finocchio.\n" in world.text()
        world.restart()
    world.change("Ama il\n  finocchio.", "Ama il finocchio.")
    assert world.used()["Ama il finocchio."].id == memory.id
    assert world.book.overview(NOON).strange == ()


@pytest.mark.parametrize("broken", ["finocchio\n.", "finoc\nchio."])
def test_a_broken_phrase_that_was_forgotten_goes_away(world: World, broken: str) -> None:
    memory = world.remember("Odia il finocchio.", "Vive a Milano.")["Odia il finocchio."]
    editor = world.text()
    world.book.forget([memory.id], NOON)
    world.save(editor.replace("finocchio.", broken))
    assert set(world.used()) == {"Vive a Milano."}
    assert "fino" not in world.text()


def test_a_broken_phrase_nobody_can_tell_was_forgotten_is_shown(world: World) -> None:
    """After a restart ELA has the id, and not the prints: whether a line of theirs is in there only
    the person knows."""
    memory = world.remember("Odia il finocchio.", "Vive a Milano.")["Odia il finocchio."]
    editor = world.text()
    world.book.forget([memory.id], NOON)
    world.restart()
    world.save(editor.replace("Odia il finocchio.", "Odia il finocchio\n."))
    assert set(world.used()) == {"Vive a Milano."}
    assert "- Odia il finocchio\n.\n" in world.text()
    (shown,) = world.book.overview(NOON).strange
    assert shown.why.startswith("lì c'è ancora un ricordo che hai dimenticato")


def test_a_broken_phrase_is_not_in_the_way_of_a_late_save(world: World) -> None:
    """ELA understands it: it is not a note of the person's that the late save would take away."""
    world.remember("Odia il finocchio.")
    (out,) = [one.name for one in world.folder.iterdir() if one.name.startswith(".uscito")]
    path = world.folder / out
    late = path.read_text(encoding="utf-8")
    world.change("Odia il finocchio.", "Odia il finocchio\n.")
    world.look()
    path.write_text(f"{late}\n- Vive a Milano.\n", encoding="utf-8")
    for _ in range(4):
        world.later(seconds=1)
    assert set(world.used()) == {"Odia il finocchio.", "Vive a Milano."}
    assert world.holding(["Vive a Milano."]) == [GUSTI]


def test_a_secret_broken_in_two_lines_is_not_used(world: World) -> None:
    under = "  detto da te il 2026-12-28 · per sempre · lo so\n  b3x8q1zd"
    world.add(f"- La password del wifi\n  è Girasole_77.\n{under}")  # pragma: allowlist secret
    assert world.used() == {}
    seen = world.book.overview(NOON)
    assert (len(seen.strange), seen.stopped) == (1, ())


# What was there, and is not used meanwhile ------------------------------------------------------


NOT_USED = "non è in uso"


def test_the_lines_ela_does_not_know_are_told_how_to_be_put_right(world: World) -> None:
    world.add("- Un volo.\n  qualcosa che non è una riga di ELA")
    world.look()
    (shown,) = world.book.overview(NOON).strange
    assert "scrivi la frase su una riga sola" in shown.why
    assert "lascia le righe di ELA com'erano" in shown.why
    assert "se non le hai più, togli" in shown.why
    assert NOT_USED not in shown.why  # there was no memory there


@pytest.mark.parametrize("again", [False, True], ids=["now", "after a start"])
def test_doing_what_it_says_puts_it_right(world: World, again: bool) -> None:
    """With the lines of ELA as they were, also after a start, when only the file has them."""
    quoted = "detto da te il 2026-12-20: «il volo è alle 9 e 40» · fino al 2027-01-10 · lo so"
    whole = f"- Il volo parte alle 9:40.\n  {quoted}\n  trovalo con: aereo · b3x8q1zd\n"
    world.save(whole)
    memory = world.used()["Il volo parte alle 9:40."]
    before = world.text()
    world.change("b3x8q1zd\n", "b3x8q1zd\n  una nota\n")
    assert world.used() == {}
    if again:
        world.restart()
    world.save(before)
    assert world.used() == {memory.phrase: memory}
    assert (memory.told.quote, memory.words) == ("il volo è alle 9 e 40", ("aereo",))
    assert world.book.overview(NOON).strange == ()


REST = (
    "; se è il resto di una frase spezzata, riscrivila qui intera, su una riga sola che comincia "
    "con «- », subito sopra le righe di ELA, e togli il pezzo rimasto più su"
)


@pytest.mark.parametrize("again", [False, True], ids=["now", "after a start"])
@pytest.mark.parametrize(
    ("broken", "piece", "rest"),
    [
        ("- Odia il\n\nfinocchio crudo.\n", "- Odia il\n\n", "finocchio crudo.\n"),
        ("- Odia il\n\n  finocchio\n  crudo.\n", "- Odia il\n\n", "  finocchio\n  crudo.\n"),
        ("- Odia il finocchio\n\n.\n", "- Odia il finocchio\n\n", ".\n"),
    ],
    ids=["two pieces", "two lines in the second", "a sign"],
)
def test_the_rest_of_a_phrase_with_an_empty_line_in_it_is_told_how_it_is_put_right(
    world: World, broken: str, piece: str, rest: str, again: bool
) -> None:
    """What is above is a memory of its own, and what is below has the lines of the one there was.
    **Doing what the reason says brings it back**, with its id, and nothing is shown there."""
    memory = world.remember("Vive a Milano.", "Odia il finocchio crudo.")[
        "Odia il finocchio crudo."
    ]
    world.change("- Odia il finocchio crudo.\n", broken)
    if again:
        world.restart()
    assert memory.id not in {one.id for one in world.used().values()}
    (shown,) = world.book.overview(NOON).strange
    assert shown.why.endswith(f"lì c'è un ricordo che ELA conosce, e intanto {NOT_USED}{REST}")
    text = world.text()
    above = text[text.index(piece.rstrip("\n")) : text.index(f"{rest}{_lines_of(memory)}")]
    world.save(
        text.replace(above, "").replace(
            f"{rest}{_lines_of(memory)}", f"- Odia il finocchio crudo.\n{_lines_of(memory)}"
        )
    )
    assert world.used()["Odia il finocchio crudo."] == memory
    assert set(world.used()) == {"Vive a Milano.", "Odia il finocchio crudo."}
    assert world.book.overview(NOON).strange == ()


def _lines_of(memory: Memory) -> str:
    """The two lines ELA writes under a phrase."""
    return block(memory).split("\n", 1)[1]


@pytest.mark.parametrize(
    "written",
    [
        "- Odia il finocchio.\n  una nota\n{lines}",
        "finocchio.\n{lines}  una nota\n",
        "finocchio.\n  {id}\n",
        "  {id}\n",
        "```\nfinocchio.\n{lines}```\n",
        "finocchio.\n{lines}E anche:\n{lines_of_the_other}",
    ],
    ids=[
        "a point",
        "a note after",
        "one line of the two",
        "the id alone",
        "a box of code",
        "two memories",
    ],
)
def test_what_is_not_the_rest_of_a_phrase_is_not_told_so(world: World, written: str) -> None:
    used = world.remember("Odia il finocchio.", "Vive a Milano.")
    memory, other = used["Odia il finocchio."], used["Vive a Milano."]
    first = world.text().split("\n", 1)[0]
    shape = written.format(
        lines=_lines_of(memory), id=memory.id, lines_of_the_other=_lines_of(other)
    )
    world.save(f"{first}\n\n{shape}")
    assert world.used() == {}
    (shown,) = world.book.overview(NOON).strange
    assert "ELA conosce, e intanto" in shown.why and REST not in shown.why


def test_the_rest_of_a_phrase_that_is_used_elsewhere_or_was_forgotten_is_not_told_so(
    world: World,
) -> None:
    """Doing what it says would make two of the first, and bring the second back."""
    memory = world.remember("Odia il finocchio.")["Odia il finocchio."]
    world.save(f"Il resto:\n\nfinocchio.\n{_lines_of(memory)}", "copia.md")
    assert set(world.used()) == {"Odia il finocchio."}
    assert not [one for one in world.book.overview(NOON).strange if REST in one.why]
    world.book.forget([memory.id], NOON)
    shown = [one.why for one in world.book.overview(NOON).strange if "dimenticato" in one.why]
    assert shown == [
        "lì c'è ancora un ricordo che hai dimenticato: ELA non lo toglie da sé, toglilo tu"
    ]


def test_where_one_was_forgotten_too_the_reason_is_only_that(world: World) -> None:
    """What is there has to be taken away by the person first, and not written again."""
    used = world.remember("Odia il finocchio.", "Vive a Milano.")
    gone, other = used["Odia il finocchio."], used["Vive a Milano."]
    first = world.text().split("\n", 1)[0]
    world.save(f"{first}\n\nfinocchio.\n{_lines_of(gone)}E anche:\n{_lines_of(other)}")
    world.book.forget([gone.id], NOON)
    (shown,) = world.book.overview(NOON).strange
    assert "dimenticato" in shown.why and shown.why.endswith(NOT_USED)


def test_with_no_line_under_it_ela_puts_its_own(world: World) -> None:
    memory = world.remember("Ama il mare.", "Vive a Milano.")["Ama il mare."]
    world.change(f"  {memory.id}\n", "  una nota\n")
    assert set(world.used()) == {"Vive a Milano."}
    text = world.text()
    under = text[text.index("  detto") : text.index("- Vive a Milano.")]
    world.save(text.replace(under, "\n", 1))
    assert world.used()["Ama il mare."] == memory
    assert world.book.overview(NOON).strange == ()


@pytest.mark.parametrize("again", [False, True], ids=["now", "after a start"])
def test_a_memory_in_what_ela_does_not_understand_is_said_not_to_be_used(
    world: World, again: bool
) -> None:
    """It is in the file, so it is not missing; and nobody finds it."""
    memory = world.remember("Ama il mare.", "Vive a Milano.")["Ama il mare."]
    world.change(f"  {memory.id}\n", f"  {memory.id}\n  una nota\n")
    if again:
        world.restart()
    assert set(world.used()) == {"Vive a Milano."}
    seen = world.book.overview(NOON)
    (shown,) = seen.strange
    assert shown.why.endswith(f"; lì c'è un ricordo che ELA conosce, e intanto {NOT_USED}")
    assert seen.absent == ()


def test_more_than_one_in_the_same_place_are_said(world: World) -> None:
    world.remember("Ama il mare.", "Vive a Milano.")
    head, _, blocks = world.text().partition("\n\n")
    world.save(f"{head}\n\n```\n{blocks}```\n")
    assert world.used() == {}
    (shown,) = world.book.overview(NOON).strange
    assert shown.why.endswith("; lì ci sono ricordi che ELA conosce, e intanto non sono in uso")


def test_a_memory_of_a_stopped_line_is_said_not_to_be_used(world: World) -> None:
    world.remember("Ama il mare.", "Vive a Milano.")
    world.change("Ama il mare.", "La password del wifi è Girasole_77.")  # pragma: allowlist secret
    assert set(world.used()) == {"Vive a Milano."}
    (stopped,) = world.book.overview(NOON).stopped
    assert "vault" in stopped.why and stopped.why.endswith(NOT_USED)


def test_one_that_is_used_elsewhere_or_is_of_nobody_is_not_said(world: World) -> None:
    memory = world.remember("Ama il mare.")["Ama il mare."]
    note = "  detto da te il 2026-12-28 · per sempre · lo so\n  {}\n  una nota\n"
    world.save("- Ama il mare.\n" + note.format(memory.id), "copia.md")
    world.save("- Vive a Roma.\n" + note.format("k7m2q9xa"), "altro.md")
    assert set(world.used()) == {"Ama il mare."}
    shown = world.book.overview(NOON).strange
    assert {one.file for one in shown} == {"copia.md", "altro.md"}
    assert not [one for one in shown if NOT_USED in one.why]


def test_a_line_that_is_stopped_is_told_where_a_secret_goes(world: World) -> None:
    world.add("- La password del wifi è Girasole_77.")  # pragma: allowlist secret
    world.look()
    (stopped,) = world.book.overview(NOON).stopped
    assert "vault" in stopped.why and "Girasole" not in stopped.why


def test_a_line_with_the_form_of_a_secret_stays_and_is_not_used(world: World) -> None:
    said = "- La password del wifi è Girasole_77."  # pragma: allowlist secret
    world.add(said)
    assert world.used() == {}
    assert said in world.text()
    seen = world.book.overview(NOON)
    assert [(one.file, one.line) for one in seen.stopped] == [(GUSTI, 3)]
    assert "Girasole" not in repr(seen)


@pytest.mark.parametrize("field", ["phrase", "quote", "words", "where"])
def test_a_secret_is_stopped_in_every_field(world: World, field: str) -> None:
    card = "4111 1111 1111 1111"
    said = {
        "phrase": f"- Paga con {card}.",
        "quote": f"- Paga così.\n  detto da te il 2026-12-28: «{card}» · per sempre · lo so",
        "words": "- Paga così.\n  detto da te il 2026-12-28 · per sempre · lo so\n"
        f"  trovalo con: {card} · b3x8q1zd",
        "where": f"- Paga così.\n  letto il 2026-12-28 su {card} · per sempre · "
        "da una fonte poco affidabile",
    }[field]
    world.add(said)
    assert world.used() == {}
    assert len(world.book.overview(NOON).stopped) == 1


# An editor opened before -----------------------------------------------------------------------


def test_a_save_from_an_editor_opened_before_brings_nothing_back_and_loses_nothing(
    world: World,
) -> None:
    """The row of the table, whole: a memory born since comes back, one forgotten since goes again,
    and the phrase ELA knows as the one of before does not take the place of the correction."""
    ids = {phrase: one.id for phrase, one in world.remember(*FIVE).items()}
    editor = world.text()
    world.change(FIVE[0], "Gli piace il mare.")
    world.look()
    world.book.forget([ids[FIVE[1]]], world.clock.now())
    world.book.correct(ids[FIVE[2]], "Gli piace la montagna.", world.clock.now())
    known = world.version()

    world.save(editor + "\n- Questa l'ha scritta adesso.\n")
    now = world.used()

    assert set(now) == {
        "Gli piace il mare.",
        "Gli piace la montagna.",
        FIVE[3],
        FIVE[4],
        "Questa l'ha scritta adesso.",
    }
    assert now["Gli piace il mare."].id == ids[FIVE[0]]
    assert world.version() > known  # the version goes up when ELA puts an old save right, too
    world.later(seconds=1)
    assert world.holding([FIVE[1]]) == []


def test_the_same_editor_that_saves_again_makes_no_double(world: World) -> None:
    """It never saw the id ELA gave to its line: the line is the same memory, not another."""
    editor = world.text() + "\n- Odia il coriandolo.\n"
    world.save(editor)
    first = world.used()["Odia il coriandolo."]
    world.save(editor + "\n- Ama il mare.\n")
    now = world.used()
    assert set(now) == {"Odia il coriandolo.", "Ama il mare."}
    assert now["Odia il coriandolo."].id == first.id


def test_the_same_editor_takes_back_a_line_it_had_written(world: World) -> None:
    before = world.text()
    world.save(before + "".join(f"\n- {one}\n" for one in FIVE))
    world.look()
    world.save(before + "".join(f"\n- {one}\n" for one in FIVE[1:]))
    assert set(world.used()) == set(FIVE[1:])
    assert [one.asks for one in world.book.overview(NOON).absent] == [False]


def test_a_correction_lost_while_ela_was_off_is_said_and_not_used(world: World) -> None:
    memories = world.remember(*FIVE)
    editor = world.text()
    world.book.correct(memories[FIVE[0]].id, "Gli piace il mare.", world.clock.now())
    world.save(editor)  # and ELA was not there to see it
    world.restart()
    assert set(world.used()) == set(FIVE[1:])
    (shown,) = world.book.overview(NOON).strange
    assert "una correzione più recente" in shown.why
    world.book.correct(memories[FIVE[0]].id, "Gli piace il mare.", world.clock.now())
    assert "Gli piace il mare." in world.used()
    assert world.book.overview(NOON).strange == ()


def test_a_phrase_changed_while_ela_was_off_is_a_correction(world: World) -> None:
    """ELA has only its prints: the second line is the one it had written, so it is of the phrase of
    before; one the person rewrote is theirs."""
    world.add(A_READ_ONE)
    memories = world.remember(*FIVE)
    first, second = (f"{one}\n  detto da te il {TODAY} · finché" for one in FIVE[:2])
    text = world.text().replace(first, first.replace("la cosa numero uno", "il mare"))
    text = text.replace(
        second, second.replace("la cosa numero due", "il sale").replace(TODAY, "2026-01-05")
    )
    world.save(text.replace(f"  {READ_LINE}\n", ""))
    world.clock.advance(timedelta(days=1))
    world.restart()
    now = world.used()
    assert now["Gli piace il mare."].id == memories[FIVE[0]].id
    assert now["Gli piace il mare."].day == NOON.date() + timedelta(days=1)
    assert now["Gli piace il sale."].day.isoformat() == "2026-01-05"
    read = now["Il volo parte alle 9:40."]
    assert (read.source, read.sure, read.where) == (
        Source.READ,
        Sure.UNRELIABLE,
        "una fonte che ELA non sa più dire",
    )


def test_a_phrase_left_alone_while_ela_was_off_is_the_same_memory(world: World) -> None:
    """ELA has not the lines that were under it: it is said, today, and delicate."""
    memory = world.remember(FIVE[0])[FIVE[0]]
    world.save(f"{world.text().split(f'- {FIVE[0]}')[0]}- {FIVE[0]}\n")
    world.clock.advance(timedelta(days=1))
    world.restart()
    (now,) = world.used().values()
    assert (now.id, now.phrase, now.day) == (memory.id, FIVE[0], NOON.date() + timedelta(days=1))
    assert (now.source, now.delicate) == (Source.SAID, True)


# The version ------------------------------------------------------------------------------------


def test_the_version_goes_up_at_every_hand_and_at_every_writing_of_ela(world: World) -> None:
    seen = [world.version()]

    def goes_up() -> None:
        world.look()
        seen.append(world.version())
        assert seen[-1] > seen[-2]

    world.add("- Odia il coriandolo.")
    goes_up()
    world.add("una riga\nche non capisce")  # nothing of ELA's to add, and still the hand
    goes_up()
    world.book.correct(world.used()["Odia il coriandolo."].id, "Ama il mare.", NOON)
    goes_up()
    world.save(world.text().replace(f" · {seen[-1]}\n", " · 1\n", 1))  # an older number
    goes_up()
    world.save(world.text().replace(f" · {seen[-1]}\n", f" · {seen[-1] + 40}\n", 1))  # a newer one
    goes_up()


def test_what_nobody_changed_is_not_written(world: World) -> None:
    world.remember(*FIVE)
    before = (world.text(), (world.folder / GUSTI).stat().st_ino)
    world.look()
    (world.folder / GUSTI).touch()
    world.look()
    world.restart()
    assert (world.text(), (world.folder / GUSTI).stat().st_ino) == before


# The first line ----------------------------------------------------------------------------------


def test_a_file_without_its_first_line_gets_it_back(world: World) -> None:
    memories = world.remember(*FIVE)
    first, rest = world.text().split("\n", 1)
    world.save(rest)
    assert world.used() == memories
    name, topic, version = world.text().split("\n", 1)[0].rsplit(" · ", 2)
    assert first.startswith(f"{name} · {topic} · ")
    assert int(version) > int(first.rsplit(" · ", 1)[1])


def test_a_file_the_person_makes_is_a_topic(world: World) -> None:
    (world.folder / "Il giardino.md").write_text("Le rose si potano a marzo.\n", encoding="utf-8")
    assert "Le rose si potano a marzo." in world.used()
    assert world.text("Il giardino.md").startswith("# Il giardino · ")
    assert "Il giardino" in {one.name for one in world.book.overview(NOON).topics}


def test_a_copy_of_a_file_adds_nothing(world: World) -> None:
    memories = world.remember(*FIVE)
    (world.folder / "gusti copia.md").write_text(world.text(), encoding="utf-8")
    assert world.used() == memories
    topics = [one.id for one in world.book.overview(NOON).topics]
    assert len(topics) == len(set(topics))


def test_a_file_saved_over_another_is_the_topic_it_says(world: World) -> None:
    """The memories of the one that was covered are missing, and ELA asks."""
    world.remember(FIVE[0])
    world.remember(FIVE[1], name="obiettivi.md")
    (world.folder / GUSTI).replace(world.folder / "obiettivi.md")
    assert set(world.used()) == {FIVE[0]}
    seen = world.book.overview(NOON)
    assert [(one.phrase, one.asks) for one in seen.absent] == [(FIVE[1], True)]
    assert {one.file: one.name for one in seen.topics}[
        "obiettivi.md"
    ] == "Gusti e ciò che non sopporti"
    world.book.put_back([seen.absent[0].id], NOON)  # in a file of its own: its name is taken
    assert set(world.used()) == {FIVE[0], FIVE[1]}
    (where,) = [one.file for one in world.book.in_use() if one.memory.phrase == FIVE[1]]
    assert where.startswith("argomento-")
    known = world.remember("Un argomento da evitare è la politica.", name=where)
    said = world.book.one(known["Un argomento da evitare è la politica."].id, NOON)
    assert said.named == ()  # a name of ELA's, and it says nothing of anybody


def test_a_copy_over_a_file_that_was_there_keeps_whose_it_is(world: World) -> None:
    """``cp chi-sei.md gusti.md``: two files with the same first line, and two topics."""
    world.remember(FIVE[0], name="chi-sei.md")
    before = {one.file: one.id for one in world.book.overview(NOON).topics}
    world.save(world.text("chi-sei.md"))
    world.look()
    topics = {one.file: one.id for one in world.book.overview(NOON).topics}
    assert topics == before
    assert topics[GUSTI] in world.text().split("\n", 1)[0]
    assert set(world.used()) == {FIVE[0]}


def test_a_new_file_does_not_take_the_place_of_one_that_goes_away(world: World) -> None:
    """In the same moment: one is a file ELA asks about, and the other is another topic."""
    world.remember(FIVE[0])
    before = {one.id for one in world.book.overview(NOON).topics}
    (world.folder / GUSTI).unlink()
    world.save(f"- {FIVE[1]}\n", "viaggi.md")
    assert set(world.used()) == {FIVE[1]}
    seen = world.book.overview(NOON)
    assert [one.phrase for one in seen.absent] == [FIVE[0]]
    assert {one.file: one.id for one in seen.topics}["viaggi.md"] not in before
    world.book.put_back([seen.absent[0].id], NOON)
    assert FIVE[0] in world.text()


def test_a_first_line_of_nobody_is_kept(world: World) -> None:
    """A file of another day of this memory, or written by hand like the others."""
    world.save(f"# Viaggi · v1ag · 41\n\n- {FIVE[0]}\n", "viaggi.md")
    assert set(world.used()) == {FIVE[0]}
    assert world.text("viaggi.md").startswith("# Viaggi · v1ag · 42\n")


@pytest.mark.parametrize("first", ["#   \n", "", "\n\n"])
def test_a_file_without_a_name_has_the_one_of_its_file(world: World, first: str) -> None:
    world.save(f"{first}- {FIVE[0]}\n", "viaggi.md")
    world.look()
    head = world.text("viaggi.md").split("\n", 1)[0]
    assert head.startswith("# viaggi · ")
    assert head.endswith(" · 1")


def test_one_taken_away_by_mistake_goes_back_in_its_file(world: World) -> None:
    """Four at once ask; the file is there, with what the person wrote in the meantime."""
    memories = world.remember(*FIVE)
    world.take_away(*FIVE[:4])
    world.look()
    world.add("- Questa l'ha scritta adesso.")
    absent = world.book.overview(NOON).absent
    assert {one.phrase for one in absent} == set(FIVE[:4])
    world.book.put_back([one.id for one in absent], NOON)
    now = world.used()
    assert {one: now[one] for one in FIVE} == memories
    assert set(now) == {*FIVE, "Questa l'ha scritta adesso."}


def test_a_new_file_ela_cannot_read_is_said_and_takes_nothing_from_the_others(
    world: World,
) -> None:
    world.remember(*FIVE)
    world.take_away(FIVE[0])
    (world.folder / "latino.md").write_bytes("- È già l'ora.\n".encode("latin-1"))
    assert set(world.used()) == set(FIVE[1:])
    seen = world.book.overview(NOON)
    assert [one.file for one in seen.strange] == ["latino.md"]
    assert [one.phrase for one in seen.absent] == [FIVE[0]]


@pytest.mark.parametrize("line", ["the second", "the third"])
def test_a_line_changed_in_the_file_a_block_has_left_is_shown(world: World, line: str) -> None:
    """The person moved the block, and an editor of before changes what is under its phrase where it
    was. The one that is used is the one they moved; what they wrote now is not taken away."""
    memory = world.remember("Ama il mare.", "Vive a Milano.")["Ama il mare."]
    before = world.text()
    block = before[before.index("- Ama il mare.") : before.index("- Vive a Milano.")]
    world.save(before.replace(block, ""))
    world.save(block, "cibo.md")
    world.look()
    was, now = {
        "the second": ("finché non cambia", "per sempre"),
        "the third": (f"  {memory.id}", f"  trovalo con: vacanza · {memory.id}"),
    }[line]
    world.save(before.replace(block, block.replace(was, now)))
    for _ in range(3):
        world.look()
        world.later(seconds=OUT_FOR.total_seconds())
    assert now in world.text()
    (shown,) = world.book.overview(world.clock.now()).strange
    assert (shown.file, shown.why) == (GUSTI, "è già in cibo.md: se ne usa uno solo")
    assert world.used()["Ama il mare."].id == memory.id


def test_a_line_of_before_in_the_file_a_block_has_left_goes_away(world: World) -> None:
    """An editor of before saves again what was there, and the person writes both lines again in the
    file they moved the block to: ELA knows every line of the first, and there is nothing to ask."""
    lasts = ("per sempre", "finché non cambia")
    until, now = (f"detto da te il 2026-12-27 · {one} · lo so" for one in lasts)
    world.save(f"{world.text()}\n- Ama il mare.\n  {until}\n  trovalo con: vacanza\n")
    memory = world.remember("Vive a Milano.")["Ama il mare."]
    before = world.text()
    block = before[before.index("- Ama il mare.") : before.index("- Vive a Milano.")]
    world.save(before.replace(block, ""))
    world.save(block, "cibo.md")
    world.look()
    world.change(until, now, "cibo.md")
    world.change("vacanza", "spiaggia", "cibo.md")
    world.save(before)
    found = world.used()["Ama il mare."]
    assert (found.id, found.told.lasts, found.words) == (
        memory.id,
        Lasts.UNTIL_IT_CHANGES,
        ("spiaggia",),
    )
    assert "Ama il mare." not in world.text()
    assert world.book.overview(world.clock.now()).strange == ()


def test_a_block_of_nobody_that_is_in_two_files_loses_no_line(world: World) -> None:
    """An id ELA does not know, twice, and under the same phrase two different lines: one is used,
    and the other stays where it is and is shown."""
    lasts = ("per sempre", "finché non cambia")
    for name, one in zip(("cibo.md", "mare.md"), lasts, strict=True):
        told = f"detto da te il 2026-12-27 · {one} · lo so"
        world.save(f"- Ama il mare.\n  {told}\n  k7m2q9xa\n", name)
    assert set(world.used()) == {"Ama il mare."}
    (shown,) = world.book.overview(world.clock.now()).strange
    assert "se ne usa uno solo" in shown.why
    for name, one in zip(("cibo.md", "mare.md"), lasts, strict=True):
        assert one in world.text(name)


# What a memory is for, in its third line (ADR 0088 §8) --------------------------------------------


def test_what_a_memory_is_for_is_the_person_s_to_write_and_to_take_away(world: World) -> None:
    memory = world.remember("Mangia di tutto.")["Mangia di tutto."]
    assert memory.use == Use()
    world.change(f"  {memory.id}", f"  riempie «cibo» · sempre davanti · {memory.id}")
    now = world.used()["Mangia di tutto."]
    assert now.use == Use((), "cibo", True) and now.told == memory.told
    world.remember("Ama il mare.")  # ELA writes the file again, and with it this line
    assert f"\n  riempie «cibo» · sempre davanti · {memory.id}\n" in world.text()
    world.change("riempie «cibo» · sempre davanti · ", "trovalo con: cena · sempre davanti · ")
    assert world.used()["Mangia di tutto."].use == Use(("cena",), None, True)
    world.restart()
    assert world.used()["Mangia di tutto."].use == Use(("cena",), None, True)


def test_a_window_of_before_does_not_take_away_what_a_memory_is_for(world: World) -> None:
    """The third line it has is one ELA had written: it is not what the person says now."""
    memory = world.remember("Mangia di tutto.")["Mangia di tutto."]
    window = world.text()
    world.change(f"  {memory.id}", f"  sempre davanti · {memory.id}")
    world.look()
    world.book.correct(memory.id, "Mangia quasi di tutto.", NOON)
    world.save(f"{window}\n- Vive a Milano.\n")
    used = world.used()
    assert {*used} == {"Mangia quasi di tutto.", "Vive a Milano."}
    assert used["Mangia quasi di tutto."].use == Use((), None, True)


def test_a_correction_of_the_phrase_keeps_what_the_memory_is_for(world: World) -> None:
    world.add("- Mangia di tutto.\n  trovalo con: cena · riempie «cibo» · sempre davanti")
    memory = world.used()["Mangia di tutto."]
    assert memory.use == Use(("cena",), "cibo", True)
    world.change("Mangia di tutto.", "Mangia quasi di tutto.")
    assert world.used()["Mangia quasi di tutto."].use == memory.use


def test_a_secret_in_what_a_memory_fills_is_not_used(world: World) -> None:
    """It is read like the phrase, the words and the quote: nobody says in which one it will be."""
    world.add(f"- Ha una chiave.\n  riempie «{'ghp_' + 'a1' * 18}»")
    assert world.used() == {}
    assert len(world.book.overview(NOON).stopped) == 1
