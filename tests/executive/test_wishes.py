"""What the user asks of the bell, in their own words (M14.7, ADR 0084 §10): whole or not at all."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from ela.domain import NoticeVoice, NoticeWish
from ela.executive.wishes import AN_HOUR, ways, wish_in

HERE = timezone(timedelta(hours=1))
EVENING = datetime(2026, 12, 26, 23, 40, 12, 5, tzinfo=HERE)
STAGE, YOU, HOLD = NoticeVoice.STAGE_FINISHED, NoticeVoice.WAITS_FOR_YOU, NoticeVoice.ON_HOLD


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=HERE)


@pytest.mark.parametrize(
    ("words", "voice", "stage"),
    [
        ("Avvisami quando la terza tappa è finita", STAGE, 3),
        ("avvisami quando la tappa 12 è fatta.", STAGE, 12),
        ("  Fammi sapere   quando finisce la tappa numero 2!", STAGE, 2),
        ("dimmelo subito quando finisci la decima tappa", STAGE, 10),
        ("avvisami a ogni tappa", STAGE, None),
        ("avvisami alla fine di ogni tappa", STAGE, None),
        ("chiamami sempre quando finisce una tappa", STAGE, None),
        ("suona quando una tappa è conclusa", STAGE, None),
        ("avvisami quando mi aspetti", YOU, None),
        ("avvisami subito quando hai una domanda", YOU, None),
        ("avvisami quando il progetto è in attesa", HOLD, None),
    ],
)
def test_a_sentence_that_asks_for_a_ring_is_one_precise_wish(
    words: str, voice: NoticeVoice, stage: int | None
) -> None:
    assert wish_in(words, EVENING) == NoticeWish(rings=voice, stage=stage)


@pytest.mark.parametrize(
    ("words", "until"),
    [
        ("stanotte no", at(27, 8)),
        ("Non svegliarmi questa notte.", at(27, 8)),
        ("stanotte non suonare", at(27, 8)),
        ("non suonare fino alle 7:30", at(27, 7, 30)),
        ("non disturbarmi prima delle 23.50", at(26, 23, 50)),
        ("non chiamarmi fino alle 23.40", at(27, 23, 40)),
        ("non avvisarmi fino alle 9 di domani", at(27, 9)),
    ],
)
def test_a_sentence_that_asks_for_quiet_has_its_hour(words: str, until: datetime) -> None:
    assert wish_in(words, EVENING) == NoticeWish(rings=None, quiet_until=until)


def test_an_hour_of_tomorrow_is_of_tomorrow_though_it_comes_today_too() -> None:
    until = NoticeWish(rings=None, quiet_until=at(27, 9))
    assert wish_in("non avvisarmi fino alle 9 di domani", at(26, 7)) == until


def test_a_night_that_is_asked_for_after_midnight_ends_the_same_morning() -> None:
    assert wish_in("stanotte no", at(27, 1)) == NoticeWish(rings=None, quiet_until=at(27, 8))


@pytest.mark.parametrize("hour", [8, 10, 21])
def test_a_night_asked_for_by_day_begins_in_the_evening_and_not_now(hour: int) -> None:
    """«Stanotte no» is not «not today»: a question at noon still rings."""
    asked = NoticeWish(rings=None, quiet_from=at(26, 22), quiet_until=at(27, 8))
    assert wish_in("stanotte no", at(26, hour)) == asked
    assert wish_in("stanotte no", at(26, 22)) == NoticeWish(rings=None, quiet_until=at(27, 8))


def test_every_way_that_is_offered_is_one_wish_and_each_another() -> None:
    offered = (*ways([2, 3]), AN_HOUR)
    read = [wish_in(one, EVENING) for one in offered]
    assert None not in read and len(set(read)) == len(offered) == 7
    assert [one.stage for one in read if one is not None and one.stage] == [2, 3]


@pytest.mark.parametrize(
    "words",
    [
        "non avvisarmi quando la terza tappa è finita",
        "avvisami quando la terza tappa è finita, ma non di notte",
        "avvisami quando la tappa zero è finita",
        "avvisami quando la tappa 0 è finita",
        "avvisami quando si ferma",
        "avvisami quando vuoi",
        "stanotte sì",
        "stanotte no, ma se mi aspetti sì",
        "forse stanotte no",
        "non suonare",
        "non suonare fino alle 25",
        "non suonare fino alle 8:75",
        "",
    ],
)
def test_what_is_not_one_precise_wish_is_none_at_all(words: str) -> None:
    """The first says the opposite of a wish ELA knows, and the second has a rider: read by halves
    they would both be one."""
    assert wish_in(words, EVENING) is None
