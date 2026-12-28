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
    GitHubOut,
    GoingOut,
    NoticeOut,
    PicturedOut,
    ProjectOut,
    QuestionAnswerIn,
    ReportOut,
    RepositoryPage,
    SentOut,
    WishOut,
    WorkflowOut,
    YesOut,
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
    RemoteSays,
    SessionChoice,
    amount,
    visible,
)
from ela.executive.answers import AnswerGesture, As
from ela.executive.moves import TRIES, Needed
from ela.executive.remote import (
    CHOICES,
    GO_ON_WITHOUT,
    LOOK_AT_THEM_AGAIN,
    TRY_AGAIN,
    WITHOUT_GITHUB,
)
from ela.executive.standing import StageState, State
from ela.executive.wishes import AN_HOUR
from ela.ports import LOGIN_EXPIRED, NOT_ANSWERED, Starts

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
    "REMOTE_SAYS",
    "STARTS",
    "WAYS",
    "WHAT_GOES_THERE",
    "WHERE_WORDS_GO",
    "WHY",
    "WISHES_ARE_YOURS",
    "WORDS_ARE_A_CHANGE",
    "WORDS_ARE_NO_YES",
    "YES_TO_THE_WHOLE",
    "YES_WORDS",
    "YOU_SAID",
    "answer_in",
    "answered",
    "at",
    "check_said",
    "choice_said",
    "cost_said",
    "file_said",
    "github_said",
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
    "repository_said",
    "sent_said",
    "stages_done",
    "what_it_asks",
    "wish_said",
    "workflow_said",
]

AT_THE_MAC: Final = (
    "Da qui vedi, rispondi e fermi. Cominciare un progetto, il modello, il sì all'obiettivo e alla "
    "roadmap, il repository, il sì a tutto il lavoro, le modifiche, che cosa vuoi dalla suoneria, "
    "«vai avanti» e «chiudi» si danno dal Mac."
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
        Needed.SENDING: "di' sì o no a ciò che andrebbe su GitHub",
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
        LegTrade.PUSH: "ELA manda il lavoro su GitHub",
        LegTrade.PULL_REQUEST: "ELA scrive la pull request su GitHub",
        LegTrade.CHECKS: "ELA legge che cosa dicono i controlli su GitHub",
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
        NoticeWhat.SENDING: "c'era qualcosa da mandare su GitHub, e aspettava il tuo sì",
        NoticeWhat.MODEL: "c'era da scegliere di nuovo il modello",
        NoticeWhat.MEND: "qualcosa non lasciava andare avanti il lavoro, e lo ripari solo tu",
        NoticeWhat.LIMITS: "i limiti del tuo piano erano raggiunti",
        NoticeWhat.LOGIN: "il login era scaduto, e solo tu puoi rifarlo",
        NoticeWhat.NETWORK: "il fornitore, o GitHub, non si raggiungeva",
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
        QuestionCause.BRANCH_MOVED: "Su GitHub il branch di ELA non è più dove lei l'aveva "
        "lasciato: ci ha scritto qualcun altro. ELA non prende, non fonde e non forza niente, e "
        "{work} non parte. Rimettilo a posto, o cancellalo, e tocca «Riprova»; oppure tocca «Vai "
        "avanti senza GitHub».",
        QuestionCause.CHECKS_SILENT: "Su GitHub i controlli non hanno detto né sì né no, e {work} "
        "non va avanti. Guardali là, poi tocca «Vai avanti senza», e varrà per questo lavoro "
        "soltanto, o «Riguardali».",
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
WAYS: Final[Mapping[str, str]] = MappingProxyType(
    {
        GO_ON_WITHOUT: "Vai avanti senza",
        LOOK_AT_THEM_AGAIN: "Riguardali",
        TRY_AGAIN: "Riprova",
        WITHOUT_GITHUB: "Vai avanti senza GitHub",
    }
)
"""What the button of each way on says, where ELA offers two and neither is a yes."""
_TAKEN_WAYS: Final[Mapping[str, str]] = MappingProxyType(
    {
        GO_ON_WITHOUT: "La tua scelta: si va avanti senza quei controlli, per questo lavoro e per "
        "nessun altro.",
        LOOK_AT_THEM_AGAIN: "La tua scelta: ELA riguarda i controlli.",
        TRY_AGAIN: "La tua scelta: ELA riprova a mandarlo.",
        WITHOUT_GITHUB: "La tua scelta: su GitHub non va più niente, finché non nomini di nuovo il "
        "repository.",
    }
)
WORDS_ARE_A_CHANGE: Final = (
    "Ciò che scrivi qui va alla sessione, come un cambiamento da fare. Per una delle due strade "
    "tocca il suo bottone."
)
"""Beside the place for words, where ELA offers two ways on."""
WORDS_ARE_NO_YES: Final = (
    "Ciò che scrivi qui va alla sessione, e non è mai un sì: il sì è il suo bottone."
)
"""Beside the place for words, where a yes has a button of its own (decision 126)."""
WORDS_FOR_NOBODY: Final = (
    "Ogni tappa è fatta, e non c'è una sessione che legga parole tue: scegli una delle due strade. "
    "Per cambiare qualcosa chiedi un cambiamento, qui sotto."
)
"""In place of the place for words, once every stage is done."""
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


def _in_which_year(moment: datetime) -> str:
    """One that may be a year away, as the end of a key is."""
    return moment.astimezone().strftime("%d/%m/%Y alle %H:%M")


def now(project: ProjectOut) -> str:
    """What it is doing now, or what it waits for: ELA's sentence, in the language of the pages."""
    if project.needs is Needed.RESUME and project.state is State.STOPPED:
        return "l'hai fermato tu, e non va avanti finché non lo dici tu"
    if project.needs is not None:
        return _NEEDS[project.needs]
    if project.state is State.STOPPED:
        return "ELA non lo sa leggere, e non ne tocca niente"
    if project.state is State.WAITS:
        if project.yes is not None:
            return yes_said(project.yes)
        if project.reason == NOT_ANSWERED:
            return "nessuno ha risposto in tempo a ciò che ELA ha chiesto su GitHub"
        if project.until is not None:
            return f"va avanti da sé dopo il {at(project.until)}"
        if project.reason == LOGIN_EXPIRED:
            return "va avanti da sé dopo un login nuovo: al Mac, `ela project login`"
        return "va avanti da sé quando è passato"
    if project.going is not None:
        return _doing(project.going, project.stages)
    return _STANDS[project.state]


def yes_said(yes: YesOut) -> str:
    """The yes the user gave, while the Mac holds the work: until when it lasts, or that it is over,
    and what ELA does when the Mac can go on (decision 215). What holds it stands beside, as for
    every other wait."""
    if yes.over:
        return (
            f"il tuo sì a ciò che andrebbe su GitHub è scaduto il {at(yes.until)}. Il Mac adesso "
            "non può andare avanti: quando può, ELA te lo richiede"
        )
    return (
        f"hai detto di sì a ciò che andrebbe su GitHub, e il tuo sì vale fino al {at(yes.until)}. "
        "Il Mac adesso non può andare avanti: quando può, ELA va avanti da sé"
    )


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
    asked = asked.format(
        stage="Una tappa" if stage is None else f"La tappa {stage}",
        work="il lavoro" if stage is None else f"la tappa {stage}",
    )
    if cause in CHOICES:
        return f"{asked} Se invece vuoi un cambiamento, scrivilo: va alla sessione."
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
    if given.taken is As.CHOICE and given.by_ela:
        return _TAKEN_WAYS[given.answer or ""]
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
    if one.there is not None:
        said.extend(sent_said(one.there))
    if one.yes is not None:
        said.append(("Il tuo sì", yes_said(one.yes)))
    said.append(("Da scegliere", _to_choose(one)))
    said.extend(plan_used(one.windows))
    if one.cost is not None:
        said.append(("Consumo dichiarato", cost_said(one.cost)))
    return tuple(said)


# GitHub ------------------------------------------------------------------------------------------

REMOTE_SAYS: Final[Mapping[RemoteSays, str]] = MappingProxyType(
    {
        RemoteSays.PASSED: "passati",
        RemoteSays.FAILED: "non passati",
        RemoteSays.ABSENT: "non ci sono: là nessuno ha detto un sì o un no",
        RemoteSays.NOT_STARTED: "non sono comparsi, e non è né un sì né un no",
        RemoteSays.NOT_FINISHED: "non sono finiti in un'ora, e non è né un sì né un no",
        RemoteSays.UNDECIDED: "finiti senza un sì e senza un no",
    }
)
"""What the checks there said: **only the first is a yes**."""
DID_NOT_PASS: Final = "Che cosa non è passato là, coi nomi del progetto"
SAID_NOTHING: Final = "Che cosa là non ha detto né sì né no, coi nomi del progetto"
"""Over the names of a project's jobs and workflows, beside what the checks said."""
STARTS: Final[Mapping[Starts, str]] = MappingProxyType(
    {Starts.YES: "parte", Starts.PERHAPS: "forse parte", Starts.NO: "non parte"}
)
WHAT_GOES_THERE: Final = (
    "ELA manda là un branch suo, e solo il lavoro che ha passato il suo controllo. Prima di ogni "
    "cosa che scrive te lo chiede, salvo una tua policy per questo progetto, questo repository e "
    "questo branch, e solo se il repository è privato. Non fonde mai: il merge lo fai tu. I "
    "controlli di GitHub eseguono là il codice delle sessioni, con ciò che i workflow gli danno."
)
"""On the page where the user says to which repository the work goes."""
YES_TO_THE_WHOLE: Final = (
    "Il tuo sì è a tutto il lavoro fino al commit {commit}, e a niente che venga dopo. ELA toglie "
    "«[in lavoro]» dal titolo della pull request e ne riscrive il testo, con le parole qui sotto: "
    "per farlo ti chiede il permesso, come per ogni cosa che scrive là. Il merge lo fai tu, su "
    "GitHub."
)
NO_WORKFLOWS: Final = "nessuno: là non parte niente, e i controlli di GitHub non ci sono"
NO_WORK_YET: Final = "non c'è ancora un lavoro in cui leggerli: torna qui quando ELA ha cominciato"


def _short(commit: str) -> str:
    return commit[:12]


def _open_or_not(private: bool) -> str:
    return "privato" if private else "PUBBLICO: chiunque lo legge"


def github_said(one: GitHubOut) -> tuple[tuple[str, str], ...]:
    """Where the work stands on GitHub, fact by fact."""
    said = [("Repository", one.repository), ("Branch di ELA", one.branch)]
    if one.pushed is not None:
        how = "" if one.private is None else f"; il repository era {_open_or_not(one.private)}"
        said.append(("Mandato", f"fino al commit {_short(one.pushed)}{how}"))
    if one.off:
        said.append(("Adesso", "non va niente là, finché non nomini di nuovo il repository"))
    elif one.pushed is None:
        said.append(("Mandato", "ancora niente"))
    if one.pull_request is not None:
        said.append(("Pull request", _pull_said(one)))
    if one.says is not None:
        said.append(("Controlli su GitHub", REMOTE_SAYS[one.says]))
    if one.key_until is not None:
        said.append(("La tua chiave", f"vale fino al {_in_which_year(one.key_until)}"))
    return tuple(said)


def _pull_said(one: GitHubOut) -> str:
    """**A yes is said only of the work it was to**: a title without the word that work goes on may
    be of before, or somebody else's."""
    if not one.pull_open:
        return f"n. {one.pull_request}, non è più aperta"
    if one.theirs:
        return f"n. {one.pull_request}, aperta: {_NOT_ELA_S}"
    if not one.ready:
        return f"n. {one.pull_request}, aperta, con «[in lavoro]» nel titolo"
    if one.approved:
        return f"n. {one.pull_request}, aperta: hai detto di sì, e il merge lo fai tu"
    return (
        f"n. {one.pull_request}, aperta, senza «[in lavoro]» nel titolo, e a questo lavoro il tuo "
        "sì non c'è"
    )


_NOT_ELA_S: Final = "l'ha aperta qualcun altro, e ELA non ci scrive niente"


def to_be_written(one: GitHubOut) -> tuple[str, ...]:
    """What ELA writes on the pull request with a yes to all the work, whole, line by line."""
    text = (one.approve_text or "").split("\n\n")
    return (f"Il titolo: «{one.approve_title}»", "Il testo:", *text)


def checks_said(one: GitHubOut) -> str:
    """Above the yes to the whole: at the end a no of GitHub stops nothing."""
    says = "non li ha ancora guardati" if one.says is None else REMOTE_SAYS[one.says]
    return f"I controlli di GitHub su questo lavoro: {says}."


def goes_with_it(page: RepositoryPage) -> str:
    """The commits of the user's that leave with the command that puts there where the work began:
    everything that is under it (decision 155)."""
    if page.first is None or page.last is None:
        return ""
    if page.yours == 1:
        return f"Con quel comando parte un commit tuo: {_short(page.first)}."
    ends = f"dal {_short(page.first)} al {_short(page.last)}"
    return f"Con quel comando partono {page.yours} commit tuoi, {ends}."


def sent_said(one: SentOut) -> tuple[tuple[str, str], ...]:
    """What went to GitHub of the work of a session, and what became of it (decision 160)."""
    did = []
    if one.commit is not None:
        yours = "un commit tuo" if one.yours == 1 else f"{one.yours} commit tuoi"
        too = f", con {yours}" if one.yours else ""
        did.append(f"mandato il lavoro fino al commit {_short(one.commit)}{too}")
    if one.opened:
        place = f", al posto della n. {one.before}, che non era più aperta" if one.before else ""
        did.append(f"aperta la pull request n. {one.pull_request}{place}")
    elif one.pull_request is not None and not one.pull_open:
        did.append(f"la pull request n. {one.pull_request} non è più aperta")
    elif one.theirs:
        did.append(f"la pull request n. {one.pull_request} {_NOT_ELA_S}")
    if one.ready:
        did.append("tolto «[in lavoro]» dal titolo della pull request")
    if one.refused is not None:
        what = (
            "alla pull request" if one.refused is LegTrade.PULL_REQUEST else "a mandare il lavoro"
        )
        did.append(f"hai detto di no {what}")
    said = [("Su GitHub", "; ".join(did))] if did else []
    if one.says is not None:
        said.append(("Controlli su GitHub", REMOTE_SAYS[one.says]))
    if one.absent:
        said.append(("Là non hanno detto niente", _titles(one.absent, "")))
    return tuple(said)


def repository_said(page: RepositoryPage) -> tuple[tuple[str, str], ...]:
    """What GitHub says of a repository, before the work goes there."""
    said = [("Branch di ELA", page.branch)]
    if page.named is not None:
        said.append(("Hai nominato", page.named))
    if page.proposed is not None:
        said.append(("La tua cartella dice", page.proposed))
    if page.repository is None or page.private is None or page.into is None:
        return tuple(said)  # GitHub says the three of them together, or none
    said.append(("Repository", page.repository))
    said.append(("Chi lo legge", _open_or_not(page.private)))
    said.append(("La pull request va verso", page.into))
    if page.workflows is None:
        said.append(("Workflow che partono", NO_WORK_YET))
    elif not page.workflows:
        said.append(("Workflow che partono", NO_WORKFLOWS))
    if page.key_until is not None:
        said.append(("La tua chiave", f"vale fino al {_in_which_year(page.key_until)}"))
    return tuple(said)


def workflow_said(one: WorkflowOut) -> str:
    """A workflow, whether it starts there, and which secrets it is given: its names are the
    project's."""
    named = ", ".join("tutti" if name == "*" else name for name in one.secrets)
    secrets = f"nomina dei segreti: {named}" if named else "non nomina segreti"
    return (
        f"{one.path}: al push {STARTS[one.push]}, alla pull request {STARTS[one.pull_request]}; "
        f"{secrets}"
    )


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
