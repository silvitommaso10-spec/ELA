"""An effect verified where it happened: the node's verdict, and the Core that records it (M13.3).

Form B of the SPEC, ADR 0048. A verifier that reads the machine proves an effect only on the
machine it reads, so for a node's result it runs **on the node**, with the plan's conditions, and
the Core records the verdict and where it was taken — never verifying on its own disk, not at the
delivery and not on a resume. What the Core still proves is that the verdict names exactly the
plan's conditions and speaks the verifier's vocabulary; anything else is ``verification.missing``.

The capability here is the world's echo with its verifier declared to read the machine and the set
the composition hands in naming it: the protocol under test is the same for ``fs.*``, whose real
tools and verifiers the conformance story and ``tests/node`` drive.
"""

from __future__ import annotations

from typing import Any

import pytest

from ela.domain import (
    AuditEventType,
    ErrorMetadata,
    ExecutionStatus,
    PrivacyLevel,
    StepState,
    TaskState,
)
from ela.executive import (
    RECOVERED,
    RESULT_NOT_TEXT,
    UNSEEN,
    VERDICT,
    VERIFICATION_EXCEPTION,
    VERIFICATION_FAILED,
    VERIFICATION_MISSING,
    DeliveryConflictError,
    RunOutcome,
    Verdict,
    check_envelope,
)
from ela.ports import Prospect, Target
from tests.executive.support import BAD, OK, World, audit_of, crashing_world, world
from tests.executive.test_executor_remote import answered
from tests.permissions.support import ECHO

E = AuditEventType


def verified_there(w: World) -> World:
    """The echo, as a capability whose verifier reads the machine and that a node carries."""
    w.verifier(ECHO.id).reads_the_machine = True
    return w


def a_world(**options: Any) -> World:
    return verified_there(world(carried=frozenset({ECHO.id}), **options))


async def claimed(w: World, *, conditions: tuple[str, ...] = (OK,)) -> tuple[Any, Any, Any, Any]:
    """A step of a TRUSTED task, offered to a node and taken by it."""
    remote = await w.remote()
    task, (step,) = await w.queued(ECHO.id, conditions=conditions, max_privacy=PrivacyLevel.TRUSTED)
    run = await w.runner.run(task.id)
    assert run.outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None
    taken = await w.executor.begin(stand.assignment.id, remote.id)
    return task, step, taken, remote


def never(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("the Core verified on its own disk an effect that happened on a node")


async def verified_event(w: World, task_id: Any) -> Any:
    return [e for e in await w.events(task_id) if e.event_type is E.EXECUTION_VERIFIED][-1]


# ----------------------------------------------------------------------------------------
# The order asks, the node answers, the Core records (criteria 1, 2)
# ----------------------------------------------------------------------------------------


async def test_the_order_carries_the_plan_s_conditions_only_for_work_the_node_verifies() -> None:
    w = a_world()
    _, step, taken, _ = await claimed(w)
    echo = world()
    _, _, plain, _ = await claimed(echo)

    assert taken.conditions == step.success_conditions == (OK,)
    assert plain.conditions is None


async def test_a_verdict_that_passed_completes_the_step_and_says_where_it_was_taken() -> None:
    w = a_world()
    task, step, taken, remote = await claimed(w)
    w.verifier(ECHO.id).verify = never  # type: ignore[method-assign]

    delivered = await w.executor.deliver(
        taken.assignment.id, remote.id, answered(verdict=Verdict((OK,)))
    )

    assert delivered.step_state is StepState.COMPLETED
    event = await verified_event(w, task.id)
    assert event.payload["passed"] is True
    assert event.payload["verified_on"] == str(remote.id)
    (result,) = await w.results.for_step(task.id, step.id)
    assert result.metadata[VERDICT] == {"conditions": (OK,), "failed": (), "exception": None}


async def test_a_verdict_that_failed_fails_the_step_and_the_task_in_the_core_s_words() -> None:
    w = a_world()
    task, step, taken, remote = await claimed(w, conditions=(OK, BAD))
    w.verifier(ECHO.id).verify = never  # type: ignore[method-assign]

    await w.executor.deliver(
        taken.assignment.id,
        remote.id,
        answered(verdict=Verdict((OK, BAD), failed=((BAD, "fake.mismatch"),))),
    )

    assert (await w.task(task.id)).state is TaskState.FAILED
    error = (await verified_event(w, task.id)).error
    assert error is not None and error.code == VERIFICATION_FAILED
    (failure,) = error.details["failures"]  # type: ignore[misc]
    assert failure["code"] == "fake.mismatch"  # type: ignore[index]
    assert failure["message"] == f"{BAD} did not hold on the node {remote.id} (fake.mismatch)"  # type: ignore[index]


async def test_a_verifier_that_raised_on_the_node_is_the_exception_it_is_here() -> None:
    w = a_world()
    task, _, taken, remote = await claimed(w)

    await w.executor.deliver(
        taken.assignment.id, remote.id, answered(verdict=Verdict((OK,), exception="OSError"))
    )

    error = (await verified_event(w, task.id)).error
    assert error is not None
    assert [f["code"] for f in error.details["failures"]] == [VERIFICATION_EXCEPTION]  # type: ignore[index, union-attr]
    assert "OSError" in error.message + str(error.details)


# ----------------------------------------------------------------------------------------
# What the Core still proves: exactly the plan's conditions, in the verifier's words (crit. 3)
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("verdict", "why"),
    [
        (None, "delivered no verdict"),
        (Verdict((BAD,)), "other conditions than the plan's"),
        (Verdict(()), "other conditions than the plan's"),
        (Verdict((OK,), failed=((OK, "made.up"),)), "outside the verifier's vocabulary"),
        (Verdict((OK,), failed=(("elsewhere", "fake.mismatch"),)), "the plan did not name"),
        (
            Verdict((OK,), failed=((OK, "fake.mismatch"), (OK, "fake.mismatch"))),
            "one condition twice",
        ),
        (Verdict((OK,), failed=((OK, "fake.mismatch"),), exception="OSError"), "shape"),
        (Verdict((OK,), exception="not a name"), "not a name"),
    ],
    ids=[
        "none",
        "other-conditions",
        "no-conditions",
        "code-out-of-vocabulary",
        "condition-not-named",
        "twice",
        "exception-and-failures",
        "exception-not-a-name",
    ],
)
async def test_a_verdict_the_core_cannot_read_as_the_plan_s_is_verification_missing(
    verdict: Verdict | None, why: str
) -> None:
    w = a_world()
    task, _, taken, remote = await claimed(w)
    w.verifier(ECHO.id).verify = never  # type: ignore[method-assign]

    delivered = await w.executor.deliver(taken.assignment.id, remote.id, answered(verdict=verdict))

    assert delivered.step_state is StepState.FAILED
    assert (await w.task(task.id)).state is TaskState.FAILED
    error = (await verified_event(w, task.id)).error
    assert error is not None and error.code == VERIFICATION_FAILED
    (failure,) = error.details["failures"]  # type: ignore[misc]
    assert failure["code"] == VERIFICATION_MISSING  # type: ignore[index]
    assert why in failure["message"]  # type: ignore[index, operator]


async def test_a_result_that_did_not_succeed_asks_for_no_verdict_and_may_carry_none() -> None:
    w = a_world()
    task, step, taken, remote = await claimed(w)

    delivered = await w.executor.deliver(
        taken.assignment.id, remote.id, answered(status=ExecutionStatus.FAILED)
    )

    assert delivered.step_state is StepState.FAILED
    assert E.EXECUTION_VERIFIED not in await w.event_types(task.id)
    with pytest.raises(ValueError, match="a verdict is about a result that succeeded"):
        check_envelope(answered(status=ExecutionStatus.FAILED, verdict=Verdict((OK,))))


async def test_a_verdict_about_work_the_core_verifies_is_refused_before_any_write() -> None:
    w = world()
    task, _, taken, remote = await claimed(w)
    before = len(await w.events(task.id))

    with pytest.raises(ValueError, match="verified here, by the Core"):
        await w.executor.deliver(taken.assignment.id, remote.id, answered(verdict=Verdict((OK,))))

    assert len(await w.events(task.id)) == before


async def test_two_envelopes_that_differ_only_in_the_verdict_are_a_conflict() -> None:
    w = a_world()
    _, _, taken, remote = await claimed(w)
    await w.executor.deliver(taken.assignment.id, remote.id, answered(verdict=Verdict((OK,))))

    with pytest.raises(DeliveryConflictError):
        await w.executor.deliver(
            taken.assignment.id,
            remote.id,
            answered(verdict=Verdict((OK,), failed=((OK, "fake.mismatch"),))),
        )


async def test_an_envelope_without_a_verdict_keeps_the_digest_it_had() -> None:
    """The verdict enters the digest only when there is one: a replay of a delivery made before
    M13.3 is still the same answer."""
    assert answered().digest != answered(verdict=Verdict((OK,))).digest
    assert answered().digest == answered(verdict=None).digest


async def test_a_verdict_that_is_not_text_is_a_result_that_cannot_be_kept() -> None:
    w = a_world()
    task, step, taken, remote = await claimed(w)

    await w.executor.deliver(
        taken.assignment.id, remote.id, answered(verdict=Verdict((OK,), exception="x\ud800"))
    )

    (result,) = await w.results.for_step(task.id, step.id)
    assert result.error is not None and result.error.code == RESULT_NOT_TEXT
    assert "verdict" in result.error.message and VERDICT not in result.metadata


# ----------------------------------------------------------------------------------------
# A resume reads the verdict it kept, and never the Core's disk (criterion 2)
# ----------------------------------------------------------------------------------------


async def test_a_death_before_the_verification_is_repaired_with_the_kept_verdict() -> None:
    w, crashes = crashing_world(carried=frozenset({ECHO.id}))
    verified_there(w)
    w.tool(ECHO.id).relocatable = False  # as fs.* is: a STARTED record at the claim, beside it
    task, step, taken, remote = await claimed(w)
    assert len(await w.results.for_step(task.id, step.id)) == 1
    crashes.audit.arm("append", audit_of(E.EXECUTION_VERIFIED))
    with pytest.raises(Exception, match="never happened"):
        await w.executor.deliver(taken.assignment.id, remote.id, answered(verdict=Verdict((OK,))))
    crashes.disarm()
    w.verifier(ECHO.id).verify = never  # type: ignore[method-assign]

    run = await w.runner.run(task.id)

    assert run.outcome is RunOutcome.COMPLETED
    event = await verified_event(w, task.id)
    assert event.payload[RECOVERED] is True
    assert event.payload["verified_on"] == str(remote.id)
    assert await w.step_state(task.id, step.id) is StepState.COMPLETED


# ----------------------------------------------------------------------------------------
# The question: what the plan asserts, on which machine, and that ELA has not looked (form D)
# ----------------------------------------------------------------------------------------

ASSERTED = Target(resolved="ELA/prova.md", exists=False, does="CIÒ-CHE-IL-PIANO-AFFERMA", label="f")
LOOKED = Target(resolved="/Users/tu/ELA/prova.md", exists=False, does="looked", label="file")
THE_CORE_S_DISK = Prospect(
    refusal=ErrorMetadata(code="fs.overwrite_mismatch", message="what the Core's disk says")
)


async def asked_on(w: World, device_id: Any, *, looked: Prospect = THE_CORE_S_DISK) -> Any:
    """A question about the echo, placed on ``device_id`` (``None``: this machine), with the
    Core's disk answering ``looked`` and the plan asserting :data:`ASSERTED`."""
    task, step = await w.running(
        ECHO.id, requires_authorization=True, max_privacy=PrivacyLevel.TRUSTED
    )
    w.tool(ECHO.id).prospects = looked
    w.tool(ECHO.id).assertions = Prospect(target=ASSERTED)
    placement = await w.placement(
        task.id, step.id, device_id=device_id, max_privacy=PrivacyLevel.TRUSTED
    )
    return task, step, await w.execute(task.id, step.id, placement=placement)


async def test_the_question_of_a_step_on_a_node_names_the_machine_and_what_the_plan_asserts() -> (
    None
):
    """Criterion 6. The Core's disk is the wrong one to look at, so the tool is not asked what it
    holds — here it would have refused — but what the call asserts; and the question names the
    machine by the node's name and the start of its id, and says ELA has not looked."""
    w = a_world()
    remote = await w.remote("pc-casa")

    _, _, execution = await asked_on(w, remote.id)

    assert execution.approval is not None
    asked = execution.approval.metadata["asked"]
    assert asked["machine"] == f"pc-casa ({str(remote.id)[:8]})"
    assert asked["unseen"] == UNSEEN
    assert (asked["target"], asked["does"]) == ("ELA/prova.md", "CIÒ-CHE-IL-PIANO-AFFERMA")


async def test_the_question_of_a_gesture_on_a_node_speaks_of_a_page_and_not_of_a_disk() -> None:
    """M13.11, «Ciò che vale per tutti», 9 (ADR 0075 §6): a call that visits a site, placed on a
    node, names the machine, the address in full, the fields and the click — what the plan asserts
    —, and says ELA has not opened that page on that machine."""
    from ela.executive import UNSEEN_PAGE
    from ela.ports import Visit

    w = a_world()
    remote = await w.remote("pc-casa")
    task, step = await w.running(
        ECHO.id, requires_authorization=True, max_privacy=PrivacyLevel.TRUSTED
    )
    w.tool(ECHO.id).assertions = Prospect(
        visit=Visit(
            site="httpbin.org",
            label="site",
            does="fills fields on a page of the site and clicks",
            address="https://httpbin.org/forms/post?x=1",
            gestures=("fills #nome", "clicks form button"),
            expect="grazie",
            timeout_seconds=30,
        )
    )
    placement = await w.placement(
        task.id, step.id, device_id=remote.id, max_privacy=PrivacyLevel.TRUSTED
    )

    execution = await w.execute(task.id, step.id, placement=placement)

    assert execution.approval is not None
    asked = execution.approval.metadata["asked"]
    assert asked["machine"] == f"pc-casa ({str(remote.id)[:8]})"
    assert asked["unseen"] == UNSEEN_PAGE
    assert asked["address"] == "https://httpbin.org/forms/post?x=1"
    assert list(asked["gestures"]) == ["fills #nome", "clicks form button"]


async def test_the_question_of_a_step_on_this_machine_is_the_one_it_always_was() -> None:
    """Criterion 6's other half: on ``local`` the tool looks at the disk, as since M13.1 — a disk
    that refuses means nobody is asked — and no key of a node enters the bag."""
    refused = a_world()
    task, step, execution = await asked_on(refused, None)
    assert execution.approval is None
    assert await refused.step_state(task.id, step.id) is StepState.FAILED

    _, _, execution = await asked_on(a_world(), None, looked=Prospect(target=LOOKED))

    assert execution.approval is not None
    asked = execution.approval.metadata["asked"]
    assert not {"machine", "unseen"} & set(asked)
    assert asked["target"] == LOOKED.resolved


async def test_what_the_grammar_refuses_on_a_node_is_refused_before_the_question() -> None:
    """The one thing that needs no disk: a path no machine reads the same way fails the step where
    the question would have been, and nobody is woken."""
    w = a_world()
    remote = await w.remote()
    task, step = await w.running(
        ECHO.id, requires_authorization=True, max_privacy=PrivacyLevel.TRUSTED
    )
    w.tool(ECHO.id).assertions = Prospect(
        refusal=ErrorMetadata(code="path.invalid", message="'a.md:x' is not a relative path")
    )

    placement = await w.placement(
        task.id, step.id, device_id=remote.id, max_privacy=PrivacyLevel.TRUSTED
    )

    execution = await w.execute(task.id, step.id, placement=placement)

    assert execution.approval is None
    assert await w.step_state(task.id, step.id) is StepState.FAILED
    assert E.APPROVAL_REQUESTED not in await w.event_types(task.id)


async def test_the_order_of_a_read_carries_the_declared_sites_and_no_other_order_does() -> None:
    """M13.11, answer 273 (ADR 0075 §5): ``begin`` composes the boundary of a read from the sites
    the Core's own tool is built with — the same tuple, so the two roads are the same —, for
    ``browser.read`` alone. The capability here is the echo under that id, with a schema that takes
    the empty arguments of this world: what is proved is where the key is born, not the read."""
    from ela.domain import CapabilityId as Id
    from ela.permissions import BROWSER_READ
    from ela.testing.fakes import FakeTool, FakeVerifier
    from tests.permissions.support import CATALOGUE

    read_like = ECHO.model_copy(update={"id": Id(BROWSER_READ), "input_schema": {"type": "object"}})
    w = world(carried=frozenset({BROWSER_READ}), browser_sites=("a.it", "b.it"))
    w = verified_there(
        world(
            catalogue=(*CATALOGUE, read_like),
            tools=[FakeTool(BROWSER_READ, w.clock, w.ids, name="browser-read")],
            verifiers=[FakeVerifier(BROWSER_READ, reads_the_machine=True)],
            carried=frozenset({BROWSER_READ}),
            browser_sites=("a.it", "b.it"),
        )
    )
    remote = await w.remote()
    task, (step,) = await w.queued(BROWSER_READ, max_privacy=PrivacyLevel.TRUSTED)
    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    stand = await w.assignments.standing(task.id, step.id)
    assert stand.assignment is not None

    taken = await w.executor.begin(stand.assignment.id, remote.id)
    _, _, plain, _ = await claimed(a_world(browser_sites=("a.it", "b.it")))

    assert taken.sites == ("a.it", "b.it")
    assert plain.sites is None


def browsing_world(*, as_you: bool = False) -> World:
    """A world whose read and act travel — their verifier reads the machine, and a node carries
    it — under their real ids, as the echo, with a schema that takes what a step says. With
    ``as_you``, the two «with your accounts» too (rule 11 of the review, 333)."""
    from ela.domain import CapabilityId as Id
    from ela.permissions import BROWSER_ACT, BROWSER_ACT_AS_YOU, BROWSER_READ, BROWSER_READ_AS_YOU
    from ela.testing.fakes import FakeClock, FakeIdGenerator, FakeTool, FakeVerifier
    from tests.permissions.support import CATALOGUE

    clock, ids = FakeClock(), FakeIdGenerator()
    shaped = {"type": "object"}
    names = {BROWSER_READ: "browser-read", BROWSER_ACT: "browser-act"}
    if as_you:
        names |= {
            BROWSER_READ_AS_YOU: "browser-read-as-you",
            BROWSER_ACT_AS_YOU: "browser-act-as-you",
        }
    return world(
        catalogue=(
            *CATALOGUE,
            *(ECHO.model_copy(update={"id": Id(one), "input_schema": shaped}) for one in names),
        ),
        tools=[FakeTool(one, clock, ids, name=name) for one, name in names.items()],
        verifiers=[FakeVerifier(one, reads_the_machine=True) for one in names],
        carried=frozenset(names),
    )


async def selected_on(w: World, task_id: Any) -> list[Any]:
    return [e.device_id for e in await w.events(task_id) if e.event_type is E.DEVICE_SELECTED]


async def test_the_step_that_leaves_its_page_goes_where_the_weights_say() -> None:
    """M13.11, S1, 11 (ADR 0075 §6) kept the step that leaves its page, and the one that continues
    on it, on the Core — F8 —, against a node that wins on points carrying both. ***Rewritten openly
    on 2026-12-10*** (M13.11, S4; ADR 0082): **that refusal falls** — the step that leaves its page
    goes where the weights say, and the step that continues goes where its page is; the whole chain
    is held by ``tests/executive/test_pages_on_a_node.py``. Here, the first half, in a world with no
    room: the read goes to the node that wins."""
    from ela.permissions import BROWSER_ACT, BROWSER_READ

    w = browsing_world()
    remote = await w.remote()
    task, _ = await w.queued(
        BROWSER_READ,
        BROWSER_ACT,
        max_privacy=PrivacyLevel.TRUSTED,
        arguments=({}, {"continues": True}),
    )

    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    assert await selected_on(w, task.id) == [remote.id]


async def test_without_a_chain_the_read_goes_where_the_weights_say() -> None:
    """The negative case: the same two steps, neither continuing — the read goes to the node that
    wins on points."""
    from ela.permissions import BROWSER_ACT, BROWSER_READ

    w = browsing_world()
    remote = await w.remote()
    task, _ = await w.queued(
        BROWSER_READ, BROWSER_ACT, max_privacy=PrivacyLevel.TRUSTED, arguments=({}, {})
    )

    assert (await w.runner.run(task.id)).outcome is RunOutcome.ASSIGNED
    assert await selected_on(w, task.id) == [remote.id]


@pytest.mark.parametrize(
    "capability", ["browser.read", "browser.act", "browser.read_as_you", "browser.act_as_you"]
)
async def test_a_child_of_a_session_stays_on_the_core_by_its_privacy_against_a_winner(
    capability: str,
) -> None:
    """M13.11, S1, 12 (answers 237 and 278): with S1 the gestures of a guided session — the reads
    and the acts its children are — travel; **but a child is born** ``LOCAL_ONLY``, by the one
    producer of children (``create_child``, the room of the sessions' and the planner's), and a
    node that would win on points refuses it with ``PRIVACY`` — no new refusal is needed. **The
    day the privacy of a child changes, this test goes red**, and the guided sessions on a node are
    [M13.23](M13.23.md). The negative case: a task of its own, declared ``TRUSTED``, goes where the
    weights say."""
    from ela.devices import LOCAL_DEVICE_ID, Refusal
    from tests.devices.nodes import step as a_step

    w = browsing_world(as_you=True)
    remote = await w.remote()
    parent, _ = await w.queued(ECHO.id, max_privacy=PrivacyLevel.TRUSTED)
    child = await w.engine.create_child(parent.id, key="gesto", goal="un gesto della sessione")
    gesture = a_step(capabilities=(capability,), goal=f"un gesto {capability}")

    assert child.max_privacy is PrivacyLevel.LOCAL_ONLY
    placed = await w.orchestrator.place(gesture, task_id=child.id, max_privacy=child.max_privacy)
    refused = {judged.device_id: judged.refusals for judged in placed.scores}
    assert placed.device is not None and placed.device.id == LOCAL_DEVICE_ID
    assert refused[remote.id] == (Refusal.PRIVACY,)

    own = await w.orchestrator.place(gesture, task_id=parent.id, max_privacy=PrivacyLevel.TRUSTED)
    assert own.device is not None and own.device.id == remote.id
