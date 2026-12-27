"""What the pages say of a project, in their words (M14.7, ADR 0084 §9; decision 132).

One vocabulary for the two surfaces, as the pages of the tasks have one: the word of where a project
stands, what it is doing now, what an answer was taken for. Everything here is composed of what a
route answers — the closed lists and the numbers —, and **no word of a project, of a session or of
the user is in it**: those are shown apart, by who composes the page, and seen to be theirs.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from types import MappingProxyType
from typing import Final
from uuid import UUID

from ela.api.schemas import (
    AnsweredOut,
    CheckOut,
    FileDiffOut,
    GoingOut,
    NoticeOut,
    PicturedOut,
    ProjectOut,
    QuestionAnswerIn,
    ReportOut,
    WishOut,
)
from ela.domain import (
    LegTrade,
    NoticeOutcome,
    NoticeReason,
    NoticeVoice,
    NoticeWhat,
    NoticeWord,
    PictureSize,
    PlanWindow,
    QuestionCause,
    SessionChoice,
    amount,
    visible,
)
from ela.executive.answers import AnswerGesture, As
from ela.executive.moves import TRIES, Needed
from ela.executive.standing import StageState, State
from ela.executive.wishes import AN_HOUR
from ela.ports import LOGIN_EXPIRED

__all__ = [
    "ASKS",
    "AT_THE_MAC",
    "BESIDE_THE_QUESTION",
    "DID_NOT_RING",
    "ELA_ASKS_FOR",
    "GOES_WITH_THE_YES",
    "HAPPENED",
    "IN_ENGLISH",
    "LIGHTS",
    "MAY_SAY",
    "NOTHING_CHANGED",
    "NO_PROJECTS",
    "NO_ROADMAP",
    "NOT_PICTURED",
    "SIZES",
    "STARTED_WITH",
    "STAGE_WORDS",
    "STATE_WORDS",
    "TAKE_IT_BACK",
    "WHERE_WORDS_GO",
    "WHY",
    "WISHES_ARE_YOURS",
    "WORDS_ARE_NO_YES",
    "YES_WORDS",
    "YOU_SAID",
    "answer_in",
    "answered",
    "at",
    "check_said",
    "choice_said",
    "cost_said",
    "file_said",
    "hour_said",
    "inert",
    "notice_said",
    "notice_title",
    "notices_left_out",
    "now",
    "pictures_said",
    "plan_used",
    "report_said",
    "report_title",
    "reports_left_out",
    "stages_done",
    "what_it_asks",
    "wish_said",
]

AT_THE_MAC: Final = (
    "Da qui vedi, rispondi e fermi. Cominciare un progetto, il modello, il sì all'obiettivo e alla "
    "roadmap, le modifiche, che cosa vuoi dalla suoneria, «vai avanti» e «chiudi» si danno dal "
    "Mac."
)
NO_PROJECTS: Final = "Nessun progetto."
NOTHING_CHANGED: Final = "Non è cambiato niente."
NO_ROADMAP: Final = "Non c'è ancora una roadmap."

STATE_WORDS: Final[Mapping[State, str]] = MappingProxyType(
    {
        State.WORKING: "lavora",
        State.WAITS_FOR_YOU: "aspetta te",
        State.WAITS: "aspetta altro",
        State.STOPPED: "ferma",
        State.DONE: "finito",
        State.CLOSED: "chiuso",
    }
)
"""The one word, before everything else."""
LIGHTS: Final[Mapping[State, str]] = MappingProxyType(
    {
        State.WORKING: "WORKING",
        State.WAITS_FOR_YOU: "WAITING APPROVAL",
        State.WAITS: "WAITING",
        State.STOPPED: "IDLE",
        State.DONE: "IDLE",
        State.CLOSED: "OFFLINE",
    }
)
"""The state of the design system whose light a project has: its row shows the word, not the key."""
STAGE_WORDS: Final[Mapping[StageState, str]] = MappingProxyType(
    {StageState.DONE: "fatta", StageState.NOW: "adesso", StageState.TO_DO: "da fare"}
)
SIZES: Final[Mapping[PictureSize, str]] = MappingProxyType(
    {PictureSize.PHONE: "come su un telefono", PictureSize.SCREEN: "come su uno schermo"}
)
"""How wide a page was in its picture."""
GOES_WITH_THE_YES: Final = (
    "Che cosa hai chiesto. Con il tuo sì queste parole vanno ad Anthropic, al modello che scegli"
)
"""Over the user's own sentence, on the page where they choose the model (decision 148)."""
BESIDE_THE_QUESTION: Final = "Le foto sono in cima, accanto alla domanda."
NOT_PICTURED: Final = "Le foto che ELA non ha potuto fare, e perché"
STARTED_WITH: Final = "La riga avviata per fare le foto: l'ha data una sessione, e non è nel lavoro"
_NEEDS: Final[Mapping[Needed, str]] = MappingProxyType(
    {
        Needed.MODEL: "scegli il modello con cui lavorare",
        Needed.YES: "leggi l'obiettivo e la roadmap, e di' sì o che cosa cambiare",
        Needed.ANSWER: "rispondi alla domanda",
        Needed.RESUME: "ripara ciò che non va, poi di' di andare avanti",
    }
)
_DOING: Final[Mapping[LegTrade, str]] = MappingProxyType(
    {
        LegTrade.PLAN: "una sessione scrive l'obiettivo e la roadmap",
        LegTrade.WORK: "una sessione lavora alla tappa {stage} di {stages}",
        LegTrade.CHECK: "ELA controlla la tappa {stage} di {stages}",
    }
)
_ALONE: Final[Mapping[LegTrade, str]] = MappingProxyType(
    {
        LegTrade.WORK: "ELA scrive nel progetto l'obiettivo e la roadmap",
        LegTrade.CHECK: "ELA fa le foto della tappa {stage} di {stages}, che ha passato il "
        "controllo",
    }
)
"""What ELA does with no session. The goal and the roadmap are always a session's to propose."""
_STANDS: Final[Mapping[State, str]] = MappingProxyType(
    {
        State.WORKING: "sta per andare avanti",
        State.DONE: "ogni tappa è fatta",
        State.CLOSED: "l'hai chiuso, e niente va più avanti",
    }
)
HAPPENED: Final[Mapping[NoticeWhat, str]] = MappingProxyType(
    {
        NoticeWhat.STAGE: "la tappa {stage} è finita",
        NoticeWhat.QUESTION: "la sessione che lavora ti ha chiesto qualcosa",
        NoticeWhat.LOOK: "la tappa {stage} è pronta da guardare, e aspetta il tuo sì",
        NoticeWhat.STUCK: "ELA si è fermata, e ti ha chiesto che cosa fare",
        NoticeWhat.ROADMAP: "l'obiettivo e la roadmap aspettavano il tuo sì",
        NoticeWhat.MODEL: "c'era da scegliere di nuovo il modello",
        NoticeWhat.MEND: "qualcosa non lasciava andare avanti il lavoro, e lo ripari solo tu",
        NoticeWhat.LIMITS: "i limiti del tuo piano erano raggiunti",
        NoticeWhat.LOGIN: "il login era scaduto, e solo tu puoi rifarlo",
        NoticeWhat.NETWORK: "il fornitore non si raggiungeva",
        NoticeWhat.MACHINE: "il Mac non poteva andare avanti",
    }
)
"""What there was to tell, of a stage where there is one."""
WHY: Final[Mapping[NoticeReason, str]] = MappingProxyType(
    {
        NoticeReason.JUDGED: "l'ha giudicato ELA, con una sessione breve",
        NoticeReason.ASKED: "l'hai chiesto tu",
        NoticeReason.HOUR: "era già rimandato due volte",
        NoticeReason.LOGIN: "senza un login nessuno può giudicare, e solo tu lo rifai",
        NoticeReason.NO_JUDGE: "nessuno ha potuto giudicare",
        NoticeReason.NO_PHONE: "questo progetto è chiuso al telefono",
        NoticeReason.NO_BELL: "ELA non ha una campanella: manca nella sua configurazione",
        NoticeReason.ANOTHER: "era già finita anche una tappa dopo",
        NoticeReason.YOURS: "l'hai chiusa tu, con il tuo sì a ciò che hai guardato",
        NoticeReason.OVER: "è passato mentre ELA lo faceva giudicare",
        NoticeReason.NOT_ARRIVED: "una suonata non era arrivata al telefono",
    }
)
MAY_SAY: Final[Mapping[NoticeWord, str]] = MappingProxyType(
    {
        NoticeWord.COULD_WAIT: "Questa poteva aspettare",
        NoticeWord.SHOULD_HAVE_RUNG: "Questa me la dovevi dire",
    }
)
"""The one touch beside a notice (decision 77)."""
YOU_SAID: Final[Mapping[NoticeWord, str]] = MappingProxyType(
    {
        NoticeWord.COULD_WAIT: "Hai detto che poteva aspettare.",
        NoticeWord.SHOULD_HAVE_RUNG: "Hai detto che ELA te la doveva dire.",
    }
)
DID_NOT_RING: Final = "Che cosa non ha suonato, e perché."
TAKE_IT_BACK: Final = "Togli ciò che hai detto"
WISHES_ARE_YOURS: Final = (
    "Ciò che chiedi qui vince sempre, e nessuno lo giudica. ELA capisce solo frasi semplici, come "
    f"«avvisami quando la terza tappa è finita», «stanotte no» o «{AN_HOUR}»; se non capisce te lo "
    "chiede."
)
_WISHED: Final[Mapping[NoticeVoice, str]] = MappingProxyType(
    {
        NoticeVoice.STAGE_FINISHED: "suona ogni volta che una tappa è finita",
        NoticeVoice.WAITS_FOR_YOU: "suona ogni volta che il progetto ti aspetta",
        NoticeVoice.ON_HOLD: "suona ogni volta che il progetto è in attesa",
    }
)
IN_ENGLISH: Final = "Qui sotto c'è la domanda intera, con le parole di ELA: sono in inglese."
ASKS: Final[Mapping[bool, str]] = MappingProxyType(
    {
        True: f"Lo chiede ELA. {IN_ENGLISH} Una riga che comincia con «>» non è sua: viene dal "
        "progetto, o da una sessione. Qui ELA non ti chiede mai una password.",
        False: "Lo chiede la sessione che lavora su questo progetto: le parole sono sue. "
        "Qui ELA non ti chiede mai una password.",
    }
)
"""The frame of a question, by whether ELA asks it: a session can write anything in its text, and
what ELA asks may quote one."""
YES_WORDS: Final[Mapping[QuestionCause, str]] = MappingProxyType(
    {
        QuestionCause.LOOK: "Va bene così",
        QuestionCause.CHECK_FAILED: "Va bene: controllala con questi file",
        QuestionCause.PLAN_TOUCHED: "Rimetti i due file com'erano",
    }
)
"""What the button of each yes says: the causes ELA gives a choice for."""
ELA_ASKS_FOR: Final[Mapping[QuestionCause, str]] = MappingProxyType(
    {
        QuestionCause.LOOK: "{stage} ha passato il suo controllo, e ha una parte da guardare: è "
        "come la vuoi?",
        QuestionCause.CHECK_FAILED: "{stage} non ha passato il suo controllo, ed ELA non va avanti "
        "da sola.",
        QuestionCause.PLAN_TOUCHED: "{stage} ha cambiato i due file dell'obiettivo e della "
        "roadmap: non sono più quelli del tuo sì.",
        QuestionCause.STUCK: f"{{stage}} non è arrivata in fondo dopo {TRIES} tentativi.",
    }
)
"""What ELA asks, for each cause it can ask for (decision 147): the whole question is under it, in
the words of ELA the other surfaces show too, and those are in English until M17.4."""
_ITS_FILES: Final = (
    "{stage} tocca dei file che qualcos'altro avvia da sé, ed ELA si è fermata prima di "
    "controllarla."
)
"""What a failed check asks a yes for."""
_STUCK_AT_THE_GOAL: Final = (
    "ELA non è riuscita ad arrivare in fondo con l'obiettivo e la roadmap, in più tentativi."
)
WORDS_ARE_NO_YES: Final = (
    "Ciò che scrivi qui va alla sessione, e non è mai un sì: il sì è il suo bottone."
)
"""Beside the place for words, where a yes has a button of its own (decision 126)."""
WHERE_WORDS_GO: Final = "Vanno alla sessione che lavora su questo progetto."
_TAKEN_YES: Final[Mapping[QuestionCause, str]] = MappingProxyType(
    {
        QuestionCause.LOOK: "Il tuo sì: la tappa è come la vuoi, ed è fatta.",
        QuestionCause.CHECK_FAILED: (
            "Il tuo sì ai file che ELA ha nominato: la tappa si controlla con quelli."
        ),
        QuestionCause.PLAN_TOUCHED: (
            "Il tuo sì: ELA riscrive l'obiettivo e la roadmap come li avevi accettati."
        ),
    }
)


def at(moment: datetime) -> str:
    """A moment that may be days away: the day and the hour of this Mac."""
    return moment.astimezone().strftime("%d/%m alle %H:%M")


def now(project: ProjectOut) -> str:
    """What it is doing now, or what it waits for: ELA's sentence, in the language of the pages."""
    if project.needs is Needed.RESUME and project.state is State.STOPPED:
        return "l'hai fermato tu, e non va avanti finché non lo dici tu"
    if project.needs is not None:
        return _NEEDS[project.needs]
    if project.state is State.STOPPED:
        return "ELA non lo sa leggere, e non ne tocca niente"
    if project.state is State.WAITS:
        if project.until is not None:
            return f"va avanti da sé dopo il {at(project.until)}"
        if project.reason == LOGIN_EXPIRED:
            return "va avanti da sé dopo un login nuovo: al Mac, `ela project login`"
        return "va avanti da sé quando è passato"
    if project.going is not None:
        return _doing(project.going, project.stages)
    return _STANDS[project.state]


def _doing(going: GoingOut, stages: int) -> str:
    said = _DOING[going.trade] if going.session else _ALONE[going.trade]
    return said.format(stage=going.stage, stages=stages)


def stages_done(project: ProjectOut) -> str:
    """How far it got; nothing before there is a roadmap."""
    return "" if not project.stages else f"{project.done} di {project.stages} tappe fatte"


def what_it_asks(cause: QuestionCause, stage: int | None, a_yes: bool) -> str:
    """What ELA asks and how one answers, over its own words (decision 147): made of the cause, of
    the ``stage`` it is about, and of whether there is a yes to give."""
    asked = _ITS_FILES if a_yes and cause is QuestionCause.CHECK_FAILED else ELA_ASKS_FOR[cause]
    if stage is None and cause is QuestionCause.STUCK:
        asked = _STUCK_AT_THE_GOAL
    asked = asked.format(stage="Una tappa" if stage is None else f"La tappa {stage}")
    if a_yes:
        return (
            f"{asked} Per dire di sì tocca «{YES_WORDS[cause]}»; se vuoi altro, scrivi che cosa "
            "cambiare."
        )
    return f"{asked} Qui non c'è un sì: scrivi che cosa fare, ed ELA riprova da lì."


def answered(given: AnsweredOut) -> str:
    """What ELA took the answer for (decision 115): a yes and to what, a choice, or words — and
    where a yes was waited for, that they were not one."""
    if given.taken is As.YES:
        return _TAKEN_YES[given.cause]
    if given.taken is As.CHOICE:
        return "La scelta che hai toccato: la sessione la sente."
    if given.by_ela and given.choices:
        return (
            "Parole tue per la sessione, e non un sì: ci lavora, e se cambia qualcosa la tappa si "
            "ricontrolla intera."
        )
    return "Parole tue: la sessione le sente."


def answer_in(fields: Mapping[str, str]) -> tuple[UUID, QuestionAnswerIn]:
    """The answer a form of a page sent, and to which question: the button of the yes, the number of
    a choice, or what was written in the place for words — **the page says which it was**, and what
    is written there is never a yes (decision 126)."""
    question, gesture = UUID(fields.get("id", "")), fields.get("gesture")
    said = None if gesture is None else AnswerGesture(gesture)
    return question, QuestionAnswerIn(answer=fields.get("answer"), gesture=said)


# Words that are not ELA's, and what is said of them ----------------------------------------------


def inert(words: str) -> tuple[str, ...]:
    """Words of a project, of a session or of the user, line by line, with every character that
    deceives a reader made into one they can see. An empty line is not one: with enough of them,
    what is under would leave the frame that says whose the words are."""
    return tuple(visible(one, lines=False) for one in words.splitlines() if one.strip())


def choice_said(one: SessionChoice) -> str:
    """Something a session chose by itself, in its words: what, why, and what it left."""
    parts = [one.what, one.why, f"invece di: {one.instead_of}" if one.instead_of else ""]
    return visible("; ".join(part for part in parts if part), lines=False)


def report_title(one: ReportOut) -> str:
    """What the session was about."""
    if one.stage is None:
        return "L'obiettivo e la roadmap"
    title = (*one.done, *one.left)[one.stage - 1 : one.stage]
    return visible(f"Tappa {one.stage}: {''.join(title)}", lines=False)


def report_said(one: ReportOut) -> tuple[tuple[str, str], ...]:
    """The facts of a session that is over, one by one (T2): what is done, what is left, what the
    user has to choose, what it used and how long the Mac slept. They are ELA's; the titles of the
    stages are a session's."""
    slept = f"; il Mac ha dormito {_long(one.slept)}" if one.slept >= 60 else ""
    said = [
        ("Quando", f"dal {at(one.began)}: {_long(one.worked)} di lavoro{slept}"),
        ("Com'è finita", _how_it_ended(one)),
    ]
    if one.stage is not None:
        checked = "non passato" if one.checked is False else "non c'è ancora"
        said.append(("Il suo controllo", "passato" if one.checked else checked))
    if one.done or one.left:
        said.append(("Fatto", _titles(one.done, "niente ancora")))
        said.append(("Manca", _titles(one.left, "niente")))
    said.append(("Da scegliere", _to_choose(one)))
    said.extend(plan_used(one.windows))
    if one.cost is not None:
        said.append(("Consumo dichiarato", cost_said(one.cost)))
    return tuple(said)


def _how_it_ended(one: ReportOut) -> str:
    if one.reason is not None:
        return f"non come doveva: {one.reason}"
    if one.proposed:
        return "ha proposto l'obiettivo e la roadmap"
    if one.finished:
        return "ha detto che la tappa è finita"
    return "si è fermata a chiedere" if one.asked else "senza dire com'è andata"


def _titles(titles: Sequence[str], none: str) -> str:
    return "; ".join(visible(one, lines=False) for one in titles) or none


def _to_choose(one: ReportOut) -> str:
    waits, given = len(one.to_choose), one.answered
    if waits:
        return "una domanda ti aspetta" if waits == 1 else f"{waits} domande ti aspettano"
    if given:
        return "niente: alla domanda che c'era è già stato risposto"
    return "niente"


def _long(seconds: float) -> str:
    """A time in the words of a person: hours and minutes."""
    minutes = round(seconds / 60)
    if minutes < 1:
        return "meno di un minuto"
    hours, minutes = divmod(minutes, 60)
    parts = [("un'ora" if hours == 1 else f"{hours} ore") if hours else ""]
    parts.append(("un minuto" if minutes == 1 else f"{minutes} minuti") if minutes else "")
    return " e ".join(part for part in parts if part)


def reports_left_out(shown: int, there: int) -> str:
    return f"Qui ci sono gli ultimi {shown}, di {there}."


def pictures_said(pictured: PicturedOut) -> str:
    """What the pictures are of, and what they are not: ELA did not look at them."""
    return (
        f"ELA le ha fatte su una copia nuova del lavoro che ha passato il controllo "
        f"({pictured.commit[:12]}), con un browser vuoto. Si vede la prima schermata di ogni "
        "pagina, e nessuno le ha giudicate: lo fai tu."
    )


def hour_said(hour: datetime) -> str:
    """Beside what waits for the user, when no ring for it has reached them. At that hour ELA may
    decide again, or just ring."""
    return f"Per questo il telefono non ti ha ancora chiamato: ELA ci torna il {at(hour)}."


def notice_title(one: NoticeOut) -> str:
    said = HAPPENED[one.what].format(stage=one.stage)
    return said[0].upper() + said[1:]


def notice_said(one: NoticeOut) -> tuple[tuple[str, str], ...]:
    """What ELA did about something there was to tell, and why: the facts, and not the sentence of
    who judged it, which is a session's."""
    why = WHY[one.reason] + (f": {one.unjudged}" if one.unjudged else "")
    return (("Quando", at(one.since)), ("Suoneria", _became(one)), ("Perché", why))


def _became(one: NoticeOut) -> str:
    if one.outcome is NoticeOutcome.RANG:
        return "ha suonato"
    if one.until is None:
        return "non ha suonato"
    if one.pending and one.reason is NoticeReason.NOT_ARRIVED:
        return f"la suonata non è arrivata: ELA riprova il {at(one.until)}"
    if one.pending:
        return f"non ha suonato: ELA ci torna il {at(one.until)}"
    return f"non ha suonato: era rimandato al {at(one.until)}"


def wish_said(one: WishOut) -> str:
    """What ELA understood of what the user asked: whole, with every hour it put there itself."""
    if one.quiet_until is not None:
        begins = "" if one.quiet_from is None else f"dal {at(one.quiet_from)} "
        return f"non suona niente {begins}fino al {at(one.quiet_until)}"
    if one.stage is not None:
        return f"suona quando la tappa {one.stage} è finita"
    assert one.rings is not None, "a wish is that something rings, or that nothing does"
    return _WISHED[one.rings]


def notices_left_out(shown: int, there: int) -> str:
    return f"Qui ci sono gli ultimi {shown} avvisi, di {there}."


def check_said(checked: CheckOut) -> tuple[tuple[str, str], ...]:
    """The last check of a stage, fact by fact. What there was no check of is named, and never as
    something that passed."""
    said = [("Controllo", "passato" if checked.passed else "non passato")]
    said += [
        ("Prova passata" if one.passed else "Prova fallita", one.command) for one in checked.tests
    ]
    said += [("Nessun controllo di", one) for one in checked.absent]
    said += [("Ha cambiato un file di una tappa già fatta", one) for one in checked.touched]
    said += [
        ("Ha cambiato ciò che una sessione legge come istruzioni", one) for one in checked.shown
    ]
    return tuple((name, visible(one, lines=False)) for name, one in said)


def file_said(one: FileDiffOut) -> str:
    """How much of a file changed, and how much of it is not on the page."""
    if one.binary:
        return "Un file che non è testo: qui non si vede."
    said = f"+{one.added} −{one.removed}"
    if not one.left_out:
        return said
    more = amount(one.left_out, "riga che non è qui", "righe che non sono qui")
    return f"{said}, e altre {more}" if one.left_out > 1 else f"{said}, e {more}"


def plan_used(windows: Iterable[PlanWindow]) -> tuple[tuple[str, str], ...]:
    """The windows of the user's plan, the last time a session was told."""
    return tuple(
        (
            f"Piano, {visible(one.name, lines=False)}",
            "non detto" if one.used is None else f"usato al {one.used:.0%}",
        )
        for one in windows
    )


def cost_said(cost: Decimal) -> str:
    """What Claude Code says the sessions cost: a number nobody charges (decision 128)."""
    return f"circa {cost:.2f} $ se si pagasse a consumo: lo dice Claude Code, e nessuno lo addebita"
