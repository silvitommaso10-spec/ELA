"""What a session hands over to ELA, with the tools that are not the hands' (M14.7, ADR 0084 §3).

Each trade has its own. The one that brings a project into the world asks and **proposes**; the one
that works asks, says what it **chose** and when it is **done**; the one that checks gives its
**verdict**. The tool answers the session, what was handed over is in the end of the leg, and the
turn stops there: nothing is said after a question, a proposal, a «done» or a verdict.

Whatever comes is content from outside: cut, with no character one cannot see, and refused with its
reason when it is not what was asked for.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, Final

from pydantic import ValidationError

from ela.domain import (
    LINE_CHARS,
    LOOKS_MOST,
    ErrorMetadata,
    LegTrade,
    ProjectPlan,
    ProjectStage,
    QuestionCause,
    SessionChoice,
)
from ela.infrastructure.machine.fences import fetcher
from ela.infrastructure.machine.fences.gestures import Gesture, Shown
from ela.infrastructure.machine.fences.legs import ASK, QUESTIONS_MOST, asked, inert
from ela.ports import QUESTION_NOT_KEPT, KeepsQuestion, ProjectLeg, Verdict

__all__ = ["HANDED_OVER", "Desk", "chosen", "judged", "proposed"]

RECORDED: Final = "The question is recorded. The answer will come as the next message."
NOT_RECORDED: Final = (
    "The question could NOT be recorded: nobody will read it. Your work stops here for now."
)
NAMED_SECONDS: Final = 5.0
"""How long a question waits for the name of its session, which is in the session's first message:
before every tool, and read by another task. One without a name could not have its answer."""
CHOICES_KEPT: Final = 60
"""How many choices one leg may write down: past them it is a diary."""
WORDS_MOST: Final = 20_000
"""How much of one text is read before it is measured: past its own cap it is refused, and not cut
in silence."""

_TEXT: Final = {"type": "string"}
_TEXTS: Final = {"type": "array", "items": _TEXT}


def _object(required: tuple[str, ...], **properties: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": dict(properties),
        "required": list(required),
        "additionalProperties": False,
    }


ASK_FREELY: Final = Gesture(
    "ask",
    "Ask the person what you must know to write the goal and the roadmap. Ask only what changes "
    "what you would write, and with choices when you can. You may ask more than once in one turn. "
    "You stop here, and go on when the answers come, maybe days later. Never ask for a password.",
    _object(("question",), question=_TEXT, choices=_TEXTS),
)
PROPOSE: Final = Gesture(
    "propose",
    "Hand over the goal and the roadmap: ELA writes the two files and shows them to the person. "
    "`criterion` is a sentence one answers with yes or no by looking at the result; a stage "
    "without one is refused. `tests` is one line of zsh that proves the stage, run by ELA on a new "
    "copy of your last commit: leave it out only if there is nothing to run. `pages` are the parts "
    "a person must look at. `after` are the numbers of the stages it needs. `managers` are the "
    "package managers the work will download with.",
    _object(
        ("goal", "stages"),
        goal=_TEXT,
        managers={"type": "array", "items": {"type": "string", "enum": list(fetcher.MANAGERS)}},
        stages={
            "type": "array",
            "items": _object(
                ("title", "does", "criterion"),
                title=_TEXT,
                does=_TEXT,
                criterion=_TEXT,
                tests=_TEXT,
                pages=_TEXTS,
                after={"type": "array", "items": {"type": "integer"}},
            ),
        },
    ),
)
CHOSE: Final = Gesture(
    "chose",
    "Write down something you decided by yourself: what, why, and what you left. The person reads "
    "it afterwards. Your work goes on.",
    _object(("what", "why"), what=_TEXT, why=_TEXT, instead_of=_TEXT),
)
DONE: Final = Gesture(
    "done",
    "Say that this stage is finished, with everything in a commit. `did` tells the person what you "
    "did, in two or three plain sentences. ELA then checks the stage by itself, on a new copy. If "
    "the stage has something one looks at, `look` says where each part is, and ELA takes its "
    "pictures there: a file of the project, like `index.html` or `site/page.html#section`, opened "
    "as a file and with no network; or a path that begins with `/`, on the server you started last "
    "in this turn with `start`.",
    _object(("did",), did=_TEXT, look=_TEXTS),
)
VERDICT: Final = Gesture(
    "verdict",
    "Say whether the stage does what its criterion says. `passed` is true only if you saw in the "
    "files that it does. `why` says what you looked at and, for a no, what is missing: the one who "
    "wrote the code will read it. `broken` are the numbers of the stages done before whose "
    "criterion does not hold any more.",
    _object(
        ("passed", "why"),
        passed={"type": "boolean"},
        why=_TEXT,
        broken={"type": "array", "items": {"type": "integer"}},
    ),
)
_OF_THE_TRADE: Final = {
    LegTrade.PLAN: (ASK_FREELY, PROPOSE),
    LegTrade.WORK: (ASK, CHOSE, DONE),
    LegTrade.CHECK: (VERDICT,),
}
HANDED_OVER: Final = frozenset(one.name for one in (ASK, PROPOSE, DONE, VERDICT))
"""The tools after which the turn may end."""


class Desk:
    """What one leg can hand over, and what it has."""

    def __init__(
        self,
        leg: ProjectLeg,
        keep: KeepsQuestion,
        uncommitted: Callable[[], Awaitable[str]],
        shows: Callable[[Sequence[str]], Awaitable[Shown | str]],
    ) -> None:
        """``uncommitted`` says what of the copy is in no commit, and ``shows`` whether the places
        the session names are there to be looked at."""
        self.tools = _OF_THE_TRADE[leg.trade]
        self._leg = leg
        self._keep = keep
        self._uncommitted = uncommitted
        self._shows = shows
        self.shown = Shown((), None)
        self._session: str | None = None
        self._named = asyncio.Event()
        self._one_at_a_time = asyncio.Lock()
        self._kept = 0
        self._plan: ProjectPlan | None = None
        self._did: str | None = None
        self.lost: ErrorMetadata | None = None
        self.choices: list[SessionChoice] = []
        self.verdict: Verdict | None = None

    def named(self, session: str) -> None:
        self._session = session
        self._named.set()

    def _asked(self) -> bool:
        return self._kept > 0 or self.lost is not None

    @property
    def plan(self) -> ProjectPlan | None:
        """What was proposed, if nothing was asked beside it: an answer may change it."""
        return None if self._asked() else self._plan

    @property
    def did(self) -> str | None:
        """What the session says it did, if it is done and asked nothing."""
        return None if self._asked() else self._did

    def over(self) -> bool:
        """Whether the turn ends here."""
        handed = (self._plan, self._did, self.verdict)
        return self._asked() or any(one is not None for one in handed)

    async def take(self, name: str, arguments: Mapping[str, Any]) -> str:
        """What the session handed over with its tool ``name``, and what it is told."""
        if name == ASK.name:
            return await self._ask(arguments)
        if name == PROPOSE.name:
            plan = proposed(arguments, self._leg.kept)
            if isinstance(plan, str):
                return plan
            self._plan = plan
            return "Handed over. The person will read it."
        if name == CHOSE.name:
            choice = chosen(arguments)
            if isinstance(choice, str) or len(self.choices) >= CHOICES_KEPT:
                return choice if isinstance(choice, str) else "not written: there are enough"
            self.choices.append(choice)
            return "written"
        if name == DONE.name:
            return await self._done(arguments)
        verdict = judged(arguments)
        if isinstance(verdict, str):
            return verdict
        # A no is not taken back, whatever is said after it in the same breath.
        if self.verdict is None or self.verdict.passed:
            self.verdict = verdict
        return "Heard."

    async def _ask(self, arguments: Mapping[str, Any]) -> str:
        """**A question is written before the session hears that it is** (decision 94 of M14.7): one
        that could not be is said to be lost, to the session and by the leg."""
        freely = QuestionCause.TO_BEGIN if self._leg.trade is LegTrade.PLAN else None
        question = asked(arguments, freely)
        if isinstance(question, str):
            return question
        async with self._one_at_a_time:
            if self._kept >= QUESTIONS_MOST:
                return f"not asked: {QUESTIONS_MOST} questions are waiting already"
            try:
                await asyncio.wait_for(self._named.wait(), NAMED_SECONDS)
                await self._keep(str(self._session), question)
            except Exception as error:  # whatever it was, nobody will read it
                why = f"a question of the session could not be written: {type(error).__name__}"
                self.lost = ErrorMetadata(code=QUESTION_NOT_KEPT, message=why)
                return NOT_RECORDED
            self._kept += 1
        return RECORDED

    async def _done(self, arguments: Mapping[str, Any]) -> str:
        did = inert(str(arguments.get("did", "")), WORDS_MOST)
        if not did:
            return "not done: say what you did"
        left = await self._uncommitted()
        if left:
            return f"not done yet: this is in no commit, and ELA checks only commits.\n{left}"
        if self._leg.pages:
            looks = places(arguments.get("look"))
            shown = await self._shows(looks) if not isinstance(looks, str) else looks
            if isinstance(shown, str):
                parts = ", ".join(self._leg.pages)
                return f"not done yet: {shown}. What one looks at in this stage: {parts}"
            self.shown = shown
        self._did = did
        return "Heard. ELA checks it now."


def places(given: Any) -> tuple[str, ...] | str:
    """Where the session says that one looks, or what is wrong with how it says it."""
    named = [" ".join(_words(one).split()) for one in _list(given)]
    looks = tuple(dict.fromkeys(one for one in named if one))
    if not looks:
        return "this stage has something one looks at, and `look` does not say where it is"
    if len(looks) > LOOKS_MOST or any(len(one) > LINE_CHARS for one in looks):
        return f"`look` has {LOOKS_MOST} places at most, each of {LINE_CHARS} characters at most"
    return looks


def proposed(arguments: Mapping[str, Any], kept: Sequence[ProjectStage]) -> ProjectPlan | str:
    """The goal and the roadmap of one call of :data:`PROPOSE`, or why they are not. The stages that
    are ``kept`` are done: ELA puts them first, and the ones proposed come after them."""
    stages = _list(arguments.get("stages"))
    try:
        plan = ProjectPlan.model_validate(
            {
                "goal": _words(arguments.get("goal")),
                "stages": (*kept, *(_stage(one) for one in stages)),
                "managers": tuple(dict.fromkeys(_words(one) for one in _managers(arguments))),
            }
        )
    except ValidationError as error:
        return f"not proposed: {_wrong(error)}"
    unknown = [one for one in plan.managers if one not in fetcher.MANAGERS]
    if unknown:
        known = ", ".join(fetcher.MANAGERS)
        return f"not proposed: `managers` are among {known}, and not {', '.join(unknown)}"
    return plan


def _managers(arguments: Mapping[str, Any]) -> Sequence[Any]:
    return _list(arguments.get("managers"))


def _stage(given: Any) -> object:
    if not isinstance(given, Mapping):
        return given
    one: dict[str, Any] = {name: _words(given.get(name)) for name in ("title", "does", "criterion")}
    one["title"] = " ".join(one["title"].split())
    one["tests"] = _words(given.get("tests")) or None
    one["pages"] = tuple(" ".join(_words(page).split()) for page in _list(given.get("pages")))
    one["after"] = tuple(_list(given.get("after")))
    return one


def _words(given: Any) -> str:
    return inert(given, WORDS_MOST) if isinstance(given, str) else ""


def _list(given: Any) -> Sequence[Any]:
    return given if isinstance(given, Sequence) and not isinstance(given, str) else ()


def _wrong(error: ValidationError) -> str:
    """What is not right, by its place and in words that carry nothing of what was given."""
    said = []
    for one in error.errors()[:5]:
        place = [str(part) for part in one["loc"]]
        if place[:1] == ["stages"] and len(place) > 1:
            place[:2] = [f"stage {int(place[1]) + 1}"]
        said.append(f"{', '.join(place)}: {one['msg']}" if place else one["msg"])
    return "; ".join(said)


def chosen(arguments: Mapping[str, Any]) -> SessionChoice | str:
    """The choice of one call of :data:`CHOSE`, or why it is not one."""
    words = {name: _words(arguments.get(name)) for name in ("what", "why", "instead_of")}
    try:
        return SessionChoice.model_validate({**words, "what": " ".join(words["what"].split())})
    except ValidationError as error:
        return f"not written: {_wrong(error)}"


def judged(arguments: Mapping[str, Any]) -> Verdict | str:
    """The verdict of one call of :data:`VERDICT`, or why it is not one. **Only the word true is a
    yes**, and a stage of before that is broken makes it a no."""
    why = _words(arguments.get("why"))
    if not why:
        return "not heard: say why"
    given = arguments.get("broken")
    broken = tuple(one for one in _list(given) if type(one) is int)
    return Verdict(arguments.get("passed") is True and not given, why, broken)
