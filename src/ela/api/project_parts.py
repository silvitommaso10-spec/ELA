"""The parts of the pages of a project that the two surfaces share (M14.7, ADR 0084 §9).

The Command Center and the phone show the same things of a project, and say whose the words are in
the same way: that lives here, once, and each surface keeps its own templates, with its own
addresses in them. Every function takes the surface and what a route answered; nothing here is
given ELA, and nothing here serves a page.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from types import MappingProxyType
from typing import Any, Final
from uuid import UUID

from ela.api import pages, project_words
from ela.api.project_words import inert
from ela.api.schemas import (
    CheckOut,
    FileDiffOut,
    GitHubOut,
    NoticeOut,
    NoticeWordIn,
    PicturedOut,
    PictureOut,
    ProjectDetail,
    ProjectOut,
    QuestionOut,
    ReportOut,
    StageOut,
    WishOut,
)
from ela.domain import NoticeWord, PictureSize, QuestionCause, visible
from ela.executive.remote import CHOICES
from ela.executive.standing import StageState

__all__ = [
    "NOTHING",
    "NOTICES_MOST",
    "REPORTS_MOST",
    "ROWS",
    "bell",
    "changed",
    "choices",
    "file_of",
    "has_pictures",
    "lines_of",
    "on_github",
    "pair",
    "pictures",
    "question",
    "reports",
    "rows",
    "stage",
    "text_field",
    "theirs",
    "uses",
    "whole",
    "word_in",
]

NOTICES_MOST: Final = 10
REPORTS_MOST: Final = 10
"""How many notices and how many reports a page has: a project of many days has many, and the last
ones are read."""
ROWS: Final = 24
"""How many lines of a text are seen at once, at most: the field scrolls."""
NOTHING: Final = pages.joined(())


def _row(here: str, one: ProjectOut) -> pages.Markup:
    """A project in a list: its word first, what it is doing now, and the user's own sentence."""
    return pages.fragment(
        here,
        "row-project",
        light=project_words.LIGHTS[one.state],
        id=one.id,
        what=visible(one.phrase, lines=False),
        now=project_words.now(one),
        word=project_words.STATE_WORDS[one.state],
    )


def rows(here: str, projects: Iterable[ProjectOut]) -> pages.Markup:
    return pages.joined(_row(here, one) for one in projects)


def whole(here: str, found: ProjectDetail) -> Mapping[str, Any]:
    """What the page of a project says on both surfaces: the word and what it does now, before
    anything else, then what it asks, its goal, its stages with their checks, and what the sessions
    chose by themselves."""
    return MappingProxyType(
        {
            "light": project_words.LIGHTS[found.state],
            "word": project_words.STATE_WORDS[found.state],
            "now": project_words.now(found),
            "why": theirs(here, "Che cosa ha detto chi l'ha fermato", found.why),
            "hour": NOTHING
            if found.hour is None
            else pages.fragment(here, "notice", text=project_words.hour_said(found.hour)),
            "phrase": theirs(here, "Che cosa hai chiesto", found.phrase),
            "pairs": uses(here, found),
            "questions": pages.joined(question(here, found, one) for one in found.questions),
            "goal": theirs(here, "L'obiettivo", found.goal or ""),
            "roadmap": pages.joined(stage(here, found, one) for one in found.roadmap)
            if found.roadmap
            else pages.fragment(here, "empty", text=project_words.NO_ROADMAP),
            "choices": choices(here, found),
            "reports": reports(here, found),
            "github": NOTHING if found.github is None else on_github(here, found.github),
        }
    )


def changed(here: str, found: Sequence[FileDiffOut], whole: bool) -> Mapping[str, Any]:
    """What the page of a diff says on both surfaces, file by file."""
    return MappingProxyType(
        {
            "title": "Fino all'ultimo lavoro che ha passato il controllo"
            if whole
            else "In questa tappa",
            "files": pages.joined(file_of(here, place, one) for place, one in enumerate(found, 1))
            if found
            else pages.fragment(here, "empty", text=project_words.NOTHING_CHANGED),
        }
    )


def theirs(here: str, whose: str, words: str) -> pages.Markup:
    """Words that are not ELA's, in the frame that says whose they are; nothing for none."""
    lines = inert(words)
    if not lines:
        return NOTHING
    return pages.fragment(here, "project-words", whose=whose, lines=lines_of(here, lines))


def lines_of(here: str, lines: Iterable[str]) -> pages.Markup:
    return pages.joined(pages.fragment(here, "project-line", text=one) for one in lines)


def pair(here: str, key: str, value: str) -> pages.Markup:
    return pages.fragment(here, "pair", key=key, value=value)


def uses(here: str, found: ProjectDetail) -> pages.Markup:
    """The facts of a project, one by one: the model, how far it got, the code of what happened,
    and what its sessions used."""
    pairs = [pair(here, "Modello", visible(found.model or "non ancora scelto", lines=False))]
    if found.stages:
        pairs.append(pair(here, "Tappe", project_words.stages_done(found)))
    if found.reason:
        pairs.append(pair(here, "Perché", found.reason))
    if found.folder:
        pairs.append(pair(here, "Parte da", visible(found.folder, lines=False)))
    pairs.extend(pair(here, name, said) for name, said in project_words.plan_used(found.windows))
    if found.cost is not None:
        pairs.append(pair(here, "Consumo dichiarato", project_words.cost_said(found.cost)))
    return pages.joined(pairs)


def on_github(here: str, one: GitHubOut) -> pages.Markup:
    """What became of the work on GitHub, with the names of what did not pass or said nothing in a
    frame of their own: they are the project's."""
    pairs = [pair(here, name, said) for name, said in project_words.github_said(one)]
    return pages.fragment(
        here,
        "project-github",
        pairs=pages.joined(pairs),
        **names_there(here, one),
        link=NOTHING
        if one.pull_address is None
        else pages.fragment(
            here, "project-link", name="La pull request su GitHub", url=one.pull_address
        ),
    )


def names_there(here: str, one: GitHubOut) -> dict[str, pages.Markup]:
    """What did not pass there, and what said nothing: beside a yes too."""
    return {
        "failed": theirs(here, project_words.DID_NOT_PASS, "\n".join(one.failed)),
        "absent": theirs(here, project_words.SAID_NOTHING, "\n".join(one.absent)),
    }


def has_pictures(found: ProjectDetail) -> bool:
    """Whether the page of this project shows a picture, and its policy has to let it."""
    return any(one.pictured is not None and one.pictured.pictures for one in found.roadmap)


def _asks_to_look(one: QuestionOut) -> bool:
    return one.by_ela and one.cause is QuestionCause.LOOK


def _to_look_at(here: str, found: ProjectDetail, one: QuestionOut) -> pages.Markup:
    """The pictures of the stage of now beside the question that asks whether it is as the user
    wants it, and beside no other."""
    if not _asks_to_look(one):
        return NOTHING
    return pages.joined(
        pictures(here, found, stage.pictured)
        for stage in found.roadmap
        if stage.state is StageState.NOW and stage.pictured is not None
    )


def _picture(here: str, found: ProjectDetail, one: PictureOut) -> pages.Markup:
    words = {
        "id": found.id,
        "picture": one.digest,
        "at": visible(one.at, lines=False),
        "how": project_words.SIZES[one.size],
    }
    if one.size is PictureSize.PHONE:
        return pages.fragment(here, "project-picture-phone", **words)
    return pages.fragment(here, "project-picture-screen", **words)


def pictures(here: str, found: ProjectDetail, pictured: PicturedOut) -> pages.Markup:
    """What ELA took of a stage, each picture with its place; the line ELA started for them; and
    what it could not take, in a frame that says why: the reasons are a program's words, or a
    session's."""
    shown = pages.joined(_picture(here, found, one) for one in pictured.pictures)
    said = project_words.pictures_said(pictured)
    return pages.joined(
        [
            pages.fragment(here, "project-pictures", said=said, pictures=shown)
            if pictured.pictures
            else NOTHING,
            theirs(here, project_words.STARTED_WITH, pictured.serves or ""),
            theirs(here, project_words.NOT_PICTURED, "\n".join(pictured.missing)),
        ]
    )


def question(here: str, found: ProjectDetail, one: QuestionOut) -> pages.Markup:
    """What it asks, in a frame of ELA's that says who asks it — and, of what ELA asks, a sentence
    of what it is and how one answers, before its own words —, with what there is to look at beside
    it; the yes, or the choices, each its own button; and apart from them the place for words, which
    are never a yes."""
    a_yes = one.has_a_yes
    return pages.fragment(
        here,
        "project-question",
        what=_what_ela_asks(here, found, one, a_yes) if one.by_ela else NOTHING,
        asks=project_words.ASKS[one.by_ela],
        text=lines_of(here, inert(one.text)),
        beside=_to_look_at(here, found, one),
        buttons=_buttons(here, one),
        words=_place_for_words(here, found, one, a_yes),
    )


def _place_for_words(
    here: str, found: ProjectDetail, one: QuestionOut, a_yes: bool
) -> pages.Markup:
    """Where one writes what a session reads. **With every stage done there is none to read it**:
    beside two ways on there is no place for words then, and a change is asked for as such."""
    ways = one.by_ela and one.cause in CHOICES
    if ways and all(stage.state is StageState.DONE for stage in found.roadmap):
        return pages.fragment(here, "project-asks", text=project_words.WORDS_FOR_NOBODY)
    helps = project_words.WORDS_ARE_NO_YES if a_yes else project_words.WHERE_WORDS_GO
    return pages.fragment(
        here,
        "project-question-words",
        id=one.id,
        label="Che cosa cambiare" if a_yes or ways else "Rispondi con parole tue",
        help=project_words.WORDS_ARE_A_CHANGE if ways else helps,
    )


def _what_ela_asks(here: str, found: ProjectDetail, one: QuestionOut, a_yes: bool) -> pages.Markup:
    """The stage it is about is the one of now. ELA may be stuck at the goal and the roadmap while
    the ones of before are still here: then what the last session wrote was those."""
    of_now = [stage.number for stage in found.roadmap if stage.state is StageState.NOW]
    at_the_goal = one.cause is QuestionCause.STUCK and found.reports[0].stage is None
    stage = None if at_the_goal or not of_now else of_now[0]
    said = project_words.what_it_asks(one.cause, stage, a_yes)
    return pages.fragment(here, "project-asks", text=said)


def _buttons(here: str, one: QuestionOut) -> pages.Markup:
    if one.has_a_yes:
        yes = project_words.YES_WORDS[one.cause]
        return pages.fragment(here, "project-yes", id=one.id, label=yes)
    ways = project_words.WAYS if one.by_ela else {}
    return pages.joined(
        pages.fragment(
            here,
            "project-choice",
            id=one.id,
            number=number,
            text=visible(ways.get(choice, choice), lines=False),
        )
        for number, choice in enumerate(one.choices, 1)
    )


def stage(here: str, found: ProjectDetail, one: StageOut) -> pages.Markup:
    """A stage with its last check and its pictures: once in the page, and beside the question when
    there is one about them."""
    asked = one.state is StageState.NOW and any(map(_asks_to_look, found.questions))
    if one.pictured is None:
        looks = NOTHING
    elif asked:
        looks = lines_of(here, [project_words.BESIDE_THE_QUESTION])
    else:
        looks = pictures(here, found, one.pictured)
    return pages.fragment(
        here,
        "project-stage",
        number=one.number,
        title=visible(one.title, lines=False),
        state=project_words.STAGE_WORDS[one.state],
        does=lines_of(here, inert(one.does)),
        criterion=visible(one.criterion, lines=False),
        check=NOTHING if one.checked is None else _check(here, one.checked),
        pictures=looks,
    )


def _check(here: str, checked: CheckOut) -> pages.Markup:
    """What the last check of a stage found: what was run, what there was none of — named, and
    never as something that passed —, and what who did not write it says."""
    pairs = [pair(here, name, said) for name, said in project_words.check_said(checked)]
    return pages.joined(
        [
            pages.fragment(here, "project-pairs", pairs=pages.joined(pairs)),
            theirs(here, "Con le parole di chi ha controllato", checked.why or checked.judged),
        ]
    )


def choices(here: str, found: ProjectDetail) -> pages.Markup:
    """What the sessions chose by themselves; nothing for none."""
    said = [project_words.choice_said(one) for one in found.choices]
    if not said:
        return NOTHING
    return pages.fragment(here, "project-choices", lines=lines_of(here, said))


def reports(here: str, found: ProjectDetail) -> pages.Markup:
    """The last sessions that are over, the last first; nothing for none. The facts are ELA's; what
    a session chose and what it wrote are in frames of their own, which say whose they are."""
    shown = found.reports[:REPORTS_MOST]
    if not shown:
        return NOTHING
    left = len(found.reports) - len(shown)
    return pages.fragment(
        here,
        "project-reports",
        reports=pages.joined(_report(here, one) for one in shown),
        left=lines_of(here, [project_words.reports_left_out(len(shown), len(found.reports))])
        if left
        else NOTHING,
    )


def _report(here: str, one: ReportOut) -> pages.Markup:
    chose = "\n".join(project_words.choice_said(choice) for choice in one.choices)
    return pages.fragment(
        here,
        "project-report",
        title=project_words.report_title(one),
        pairs=pages.joined(pair(here, name, said) for name, said in project_words.report_said(one)),
        choices=theirs(here, "Che cosa ha scelto da sola", chose),
        says=theirs(here, "Con le parole della sessione", one.says),
        quiet=_quiet(here, one),
    )


def bell(
    here: str,
    found: ProjectDetail,
    *,
    ask: pages.Markup = NOTHING,
    drop: Callable[[WishOut], pages.Markup] = lambda _: NOTHING,
) -> pages.Markup:
    """What the bell did for this project and what the user wants of it: what they asked for, as
    ELA understood it, and the last notices, each with the one thing that can be said of it.
    ``ask`` and ``drop`` are the gestures of the Mac, where the page is there."""
    shown = found.notices[:NOTICES_MOST]
    if not shown and not found.wishes and ask == NOTHING:
        return NOTHING
    left = project_words.notices_left_out(len(shown), len(found.notices))
    return pages.fragment(
        here,
        "project-bell",
        wishes=pages.joined(
            pages.fragment(
                here,
                "project-wished",
                said=project_words.wish_said(one),
                words=theirs(here, "Come l'hai chiesto", one.words),
                drop=drop(one),
            )
            for one in found.wishes
        ),
        ask=ask,
        notices=pages.joined(_notice(here, one, _word(here, found, one)) for one in shown),
        left=lines_of(here, [left]) if len(found.notices) > len(shown) else NOTHING,
    )


def _notice(here: str, one: NoticeOut, word: pages.Markup) -> pages.Markup:
    """What there was to tell, whether it rang and why; the sentence of who judged is in a frame
    that says whose it is."""
    return pages.fragment(
        here,
        "project-notice",
        title=project_words.notice_title(one),
        pairs=pages.joined(pair(here, name, said) for name, said in project_words.notice_said(one)),
        why=theirs(here, "Con le parole di chi ha giudicato", one.why),
        word=word,
    )


def _word(here: str, found: ProjectDetail, one: NoticeOut) -> pages.Markup:
    """What the user said of a notice with the button that takes it back, or the one to say it."""
    said = one.said is not None
    return pages.fragment(
        here,
        "project-notice-word",
        id=found.id,
        notice=one.id,
        word="" if said else one.may_say.value,
        said=NOTHING if one.said is None else lines_of(here, [project_words.YOU_SAID[one.said]]),
        label=project_words.TAKE_IT_BACK if said else project_words.MAY_SAY[one.may_say],
    )


def word_in(fields: Mapping[str, str]) -> NoticeWordIn:
    """What the form of a notice sent: an empty word takes back what was said."""
    word = fields.get("word") or None
    return NoticeWordIn(
        notice=UUID(fields.get("notice", "")), word=None if word is None else NoticeWord(word)
    )


def _quiet(here: str, one: ReportOut) -> pages.Markup:
    """What did not ring of what happened in a session: it is in its report (ADR 0084 §10)."""
    if not one.quiet:
        return NOTHING
    said = lines_of(here, [project_words.DID_NOT_RING])
    return pages.joined([said, *(_notice(here, quiet, NOTHING) for quiet in one.quiet)])


def file_of(here: str, place: int, one: FileDiffOut) -> pages.Markup:
    """What changed in one file. That it is binary, and how many lines are not here, ELA says
    beside it."""
    title = visible(one.path, lines=False)
    shown = (
        text_field(here, f"diff-{place}", title, one.text) if one.text else lines_of(here, [title])
    )
    said = project_words.file_said(one)
    return pages.joined([shown, pages.fragment(here, "why", text=said)])


def text_field(here: str, name: str, title: str, text: str) -> pages.Markup:
    """A long text of somebody else's, in a field that is only read."""
    shown = visible(text, lines=True)
    rows = min(shown.count("\n") + 1, ROWS)
    return pages.fragment(here, "project-text", name=name, title=title, rows=rows, text=shown)
