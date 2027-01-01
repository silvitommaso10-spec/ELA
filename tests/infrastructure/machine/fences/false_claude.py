"""The provider of Claude Code, played by the test (M14.7, decision 66): the model answers what the
test wrote, the login gives tokens that are false from end to end, and the account is on a plan —
or is not. **Nothing here is a login of anybody**, and no byte leaves the Mac."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from tests.infrastructure.machine.fences.false_sites import Answer, Asked, Site

Turn = Mapping[str, Any]


def says(text: str) -> Turn:
    """A turn that ends the session's work with words."""
    return {"blocks": [{"type": "text", "text": text}]}


def uses(*tools: tuple[str, Mapping[str, Any]]) -> Turn:
    """A turn that calls ELA's tools, by their short names."""
    return {
        "blocks": [
            {
                "type": "tool_use",
                "id": f"toolu_{uuid.uuid4().hex[:20]}",
                "name": f"mcp__ela__{name}",
                "input": dict(arguments),
            }
            for name, arguments in tools
        ]
    }


@dataclass
class FalseClaude:
    """The model and the login: ``turns`` is what the model says, by how many turns it has had."""

    turns: Sequence[Turn] = ()
    plan: str | None = "claude_max"
    messages: list[tuple[Asked, dict[str, Any]]] = field(default_factory=list)
    aside: str = "ok"
    asides: list[tuple[Asked, dict[str, Any]]] = field(default_factory=list)
    """What is asked with no tool, and the one answer to it: a title, a summary, or who judges
    whether the bell rings."""
    renewed: list[str] = field(default_factory=list)
    """The renewal tokens that were given back for a new login."""
    revokes: bool = True
    """Whether the answer to a logout is the provider's own: Claude Code takes for a confirmation
    only one that carries a ``request-id`` (measured on 2026-12-26 with 2.1.358)."""
    while_renewing: Callable[[], None] = lambda: None
    """What goes on between a renewal that is asked and its answer: two sessions that are to meet
    there meet because the answer waits, and not because it is slow (M9.12)."""

    def sites(self) -> dict[str, Site]:
        return {
            "api.anthropic.com": self._api,
            "platform.claude.com": self._api,
            "claude.ai": self._api,
        }

    def _api(self, asked: Asked) -> Answer:
        path = asked.path.partition("?")[0]
        if path == "/v1/messages":
            return self._message(asked)
        if path == "/v1/oauth/token":
            if b"refresh_token" in (body := asked.body):
                self.renewed.append(body.decode())
                self.while_renewing()
            return _token()
        if path == "/v1/oauth/token/revoke":
            return _json({}, headers={"request-id": "req_false"} if self.revokes else {})
        if path == "/api/oauth/profile":
            return self._profile()
        if path == "/api/oauth/claude_cli/roles":
            return _json({"organization_role": "admin", "organization_name": "false"})
        return _json({"type": "error", "error": {"type": "not_found_error"}}, 404)

    def _profile(self) -> Answer:
        account = {"uuid": str(uuid.UUID(int=10)), "email": "false@example.invalid"}
        organization = {"uuid": str(uuid.UUID(int=11)), "organization_type": self.plan}
        return _json({"account": account, "organization": organization})

    def _message(self, asked: Asked) -> Answer:
        body = json.loads(asked.body)
        if not body.get("tools"):  # not the session's work
            self.asides.append((asked, body))
            return _streamed(body, [{"type": "text", "text": self.aside}])
        self.messages.append((asked, body))
        had = sum(one["role"] == "assistant" for one in body["messages"])
        turn = self.turns[had] if had < len(self.turns) else says("done")
        if "status" in turn:
            headers = {name: _when(value) for name, value in turn.get("headers", {}).items()}
            return _json(turn["body"], turn["status"], headers)
        headers = {name: _when(value) for name, value in turn.get("headers", {}).items()}
        return replace(_streamed(body, turn["blocks"]), headers=headers)


def used_up() -> Turn:
    """What the provider answers when the window of a plan is used up: it comes back in an hour."""
    names = "anthropic-ratelimit-unified"
    return {
        "status": 429,
        "headers": {
            f"{names}-status": "rejected",
            f"{names}-reset": 3600,
            f"{names}-representative-claim": "five_hour",
            f"{names}-5h-status": "rejected",
            f"{names}-5h-reset": 3600,
            f"{names}-5h-utilization": "1",
            f"{names}-overage-status": "rejected",
            f"{names}-overage-disabled-reason": "org_level_disabled",
        },
        "body": {"type": "error", "error": {"type": "rate_limit_error", "message": "false"}},
    }


def on_the_plan(*, five_hour: float, seven_day: float) -> dict[str, object]:
    """What the provider says beside every answer it gives inside the plan."""
    names = "anthropic-ratelimit-unified"
    return {
        f"{names}-status": "allowed",
        f"{names}-reset": 3600,
        f"{names}-representative-claim": "five_hour",
        f"{names}-5h-status": "allowed",
        f"{names}-5h-reset": 3600,
        f"{names}-5h-utilization": str(five_hour),
        f"{names}-7d-status": "allowed",
        f"{names}-7d-reset": 500_000,
        f"{names}-7d-utilization": str(seven_day),
    }


def beyond_the_plan() -> dict[str, object]:
    """What the provider says beside an answer it gives past the window, for money."""
    names = "anthropic-ratelimit-unified"
    return {
        f"{names}-status": "rejected",
        f"{names}-reset": 3600,
        f"{names}-representative-claim": "five_hour",
        f"{names}-overage-status": "allowed",
        f"{names}-overage-reset": 9000,
    }


def _when(value: object) -> str:
    return str(int(time.time()) + value) if isinstance(value, int) else str(value)


def _json(body: object, status: int = 200, headers: Mapping[str, str] | None = None) -> Answer:
    return Answer(json.dumps(body).encode(), status=status, headers=headers or {})


def _token() -> Answer:
    one = uuid.uuid4().hex
    scopes = "user:profile user:inference user:sessions:claude_code user:mcp_servers"
    return _json(
        {
            "token_type": "Bearer",
            "access_token": f"FALSE-access-{one}",
            "refresh_token": f"FALSE-renewal-{one}",
            "expires_in": 28_800,
            "scope": scopes,
            "organization": {"uuid": str(uuid.UUID(int=11)), "name": "false"},
            "account": {"uuid": str(uuid.UUID(int=10)), "email_address": "false@example.invalid"},
        }
    )


def _streamed(body: Mapping[str, Any], blocks: Sequence[Mapping[str, Any]]) -> Answer:
    begins = {
        "id": f"msg_{uuid.uuid4().hex[:20]}",
        "type": "message",
        "role": "assistant",
        "model": body.get("model"),
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 1},
    }
    events: list[tuple[str, dict[str, Any]]] = [("message_start", {"message": begins})]
    for at, block in enumerate(blocks):
        if block["type"] == "text":
            empty, delta = {"text": ""}, {"type": "text_delta", "text": block["text"]}
        else:
            told = json.dumps(block["input"])
            empty, delta = {"input": {}}, {"type": "input_json_delta", "partial_json": told}
        events += [
            ("content_block_start", {"index": at, "content_block": {**block, **empty}}),
            ("content_block_delta", {"index": at, "delta": delta}),
            ("content_block_stop", {"index": at}),
        ]
    uses_tools = any(block["type"] == "tool_use" for block in blocks)
    ended = {"stop_reason": "tool_use" if uses_tools else "end_turn", "stop_sequence": None}
    events += [
        ("message_delta", {"delta": ended, "usage": {"output_tokens": 20}}),
        ("message_stop", {}),
    ]
    text = "".join(
        f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n" for name, data in events
    )
    return Answer(text.encode(), kind="text/event-stream")
