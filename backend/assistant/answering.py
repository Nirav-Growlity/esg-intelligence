"""Writing one answer: Claude's words as they come, its lookups between them (ADR 0038).

An answer is written after the request that opened its stream has ended, outside that request's
transaction and scope. Each step that needs the database opens a short transaction of its own
(assistant.access), so nothing is held while Claude writes, and access is checked again each time.
"""

import json
import time
from collections.abc import Generator, Iterable, Iterator
from contextlib import closing
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

import structlog
from django.db import connection
from django.db.models import F
from django.utils import timezone

from accounts.principal import Principal, request_id
from assistant import prompt, tools
from assistant.access import Identity, NoAccess, acting, own, person
from assistant.figures import Figures
from assistant.marks import Mark, Marks
from assistant.model import Interrupted, Reply, Text, ToolCall, Unreachable, model
from assistant.models import DailyUse, Message, MessageError, MessageStatus, Role
from assistant.pages import link_to, open_to
from assistant.parts import EmissionsResult, LinkPart, Part, Result, ResultPart, SiteRef, TextPart
from assistant.tools import TOOLS, Desk, ToolRefused
from assistant.wording import describe
from audit.writer import record
from core.text import storable
from operations.core import OperationError
from sites.access import reachable_sites

log = structlog.get_logger(__name__)

# ADR 0038, decision 11. Past 100,000 tokens the price is five times higher.
MAX_REQUEST_TOKENS: Final = 90_000
# What an answer starts with, so its lookups still fit.
FIRST_REQUEST_TOKENS: Final = 50_000
MAX_CALLS: Final = 8
LOOKUPS_PER_REPLY: Final = 6
# All of an answer's lookups together.
RESULT_CHARS: Final = 60_000
# The organization's tokens a day.
DAILY_TOKENS: Final = 20_000_000
HISTORY: Final = 40
# After this the next request must answer; after the second, the answer ends where it is.
ANSWER_AFTER: Final = 90.0
STOP_AFTER: Final = 150.0

Event = dict[str, Any]
# `None` says only that Claude is still working.
Events = Generator[Event | None]

NOT_FOUND = OperationError(404, "not_found", "Answer not found.")
ALREADY_ANSWERED = OperationError(409, "already_answered", "This question was already answered.")


@dataclass(frozen=True)
class Run:
    who: Identity
    answer_id: UUID
    conversation_id: UUID
    locale: str


def claim(principal: Principal, answer_id: UUID, locale: str) -> Run:
    """Takes a waiting answer for this request, so that it is written once."""
    org = person(principal)
    waiting = Message.objects.filter(pk=answer_id, role=Role.ASSISTANT)
    conversation_id = waiting.values_list("conversation_id", flat=True).first()
    if conversation_id is None:
        raise NOT_FOUND
    if not waiting.filter(status=MessageStatus.WAITING).update(
        status=MessageStatus.RUNNING, started_at=timezone.now()
    ):
        raise ALREADY_ANSWERED
    who = Identity(org_id=org.pk, user_id=principal.user.pk, request_id=request_id())
    return Run(who, answer_id, conversation_id, locale)


def stream(run: Run) -> Iterator[bytes]:
    """The answer as server-sent events. Closing it, as a closed tab does, stops the answer."""
    answer = _Answer(run)
    sent = time.monotonic()
    try:
        for event in answer.events():
            if event is not None:
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
            elif time.monotonic() - sent < 1:
                continue
            else:
                # Keeps the connection open, and a closed one is noticed on writing.
                yield b": \n\n"
            sent = time.monotonic()
    except GeneratorExit:
        answer.store(MessageStatus.STOPPED)
        raise


class _End(Exception):
    def __init__(self, status: MessageStatus, error: str = "") -> None:
        super().__init__(status)
        self.status = status
        self.error = error


def _failed(error: MessageError) -> _End:
    return _End(MessageStatus.FAILED, error)


class _Answer:
    def __init__(self, run: Run) -> None:
        self.run = run
        self.figures = Figures(run.locale)
        self.started = time.monotonic()
        self.parts: list[Part] = []
        self.steps: list[dict[str, Any]] = []
        self.marks = Marks()
        self.results: dict[str, Result] = {}
        # The texts a figure in the answer may come from.
        self.given: list[str] = []
        self.room = RESULT_CHARS
        self.system: list[dict[str, Any]] = []
        self.messages: list[dict[str, Any]] = []
        self.places: list[SiteRef] = []
        self.pages: list[str] = []
        self.input_tokens = 0
        self.output_tokens = 0
        # The most tokens the next request can have: its bytes, until Claude has counted it.
        self.size = 0
        self.counted = False
        # What a request under way costs if the answer ends before its usage is known.
        self.under_way = 0

    def events(self) -> Events:
        try:
            self._prepare()
            yield from self._converse()
            status, error = MessageStatus.DONE, ""
        except _End as end:
            status, error = end.status, end.error
        except NoAccess:
            status, error = MessageStatus.FAILED, MessageError.NO_ACCESS
        except Interrupted, Unreachable:
            status, error = MessageStatus.FAILED, MessageError.UNAVAILABLE
        except Exception:
            log.exception("assistant_answer_failed", answer_id=str(self.run.answer_id))
            status, error = MessageStatus.FAILED, MessageError.FAILED
        yield {
            "type": "end",
            "status": str(status),
            "error": str(error),
            "unverified": self.store(status, error),
        }

    # Asking

    def _prepare(self) -> None:
        with acting(self.run.who) as caller:
            sites = list(reachable_sites(caller.user).order_by("name", "pk"))
            self.places = [SiteRef(id=site.pk, name=site.name) for site in sites]
            self.pages = open_to(caller.user, caller.org)
            about = prompt.about(caller.user, caller.org, sites, self.pages)
            past = list(
                Message.objects.filter(
                    conversation_id=self.run.conversation_id, pk__lt=self.run.answer_id
                ).order_by("-pk")[:HISTORY]
            )[::-1]
            turns = prompt.turns(past, caller.org)
        self.system = prompt.system(about)
        self.given = [about]
        # An earlier answer vouches for a figure only when all of its own were found.
        self.given += [prompt.written(m) for m in past if not m.unverified]
        self.messages = self._fitting(turns)

    def _fitting(self, turns: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """The turns the first request has room for, the newest ones."""
        while True:
            messages = [message for turn in turns for message in turn]
            # A token is at least one byte, so a short request needs no count.
            self.size = _bytes([self.system, messages, tools.specs()])
            self.counted = False
            if self.size <= FIRST_REQUEST_TOKENS or len(turns) == 1:
                return messages
            self.size = model().count(system=self.system, messages=messages, tools=tools.specs())
            self.counted = True
            if self.size <= FIRST_REQUEST_TOKENS:
                return messages
            turns = turns[(len(turns) + 1) // 2 :]

    def _converse(self) -> Events:
        for n in range(MAX_CALLS):
            answer_now = n == MAX_CALLS - 1 or self.room <= 0 or self._seconds() > ANSWER_AFTER
            before = self._place_now()
            reply, used_today = yield from self._ask(answer_now)
            match reply.stop_reason:
                case "tool_use" if reply.calls and not answer_now:
                    if used_today >= DAILY_TOKENS:
                        raise _failed(MessageError.DAILY_LIMIT)
                    yield from self._look_up(reply)
                case "refusal":
                    yield self._rewind(before)
                    raise _failed(MessageError.DECLINED)
                case "max_tokens" | "model_context_window_exceeded":
                    raise _failed(MessageError.TOO_LONG)
                case _:
                    return

    def _ask(self, answer_now: bool) -> Generator[Event | None, None, tuple[Reply, int]]:
        """One request, sent again once when its reply breaks off."""
        self._check_size()
        before = self._place_now()
        try:
            reply = yield from self._listen(answer_now)
        except Interrupted:
            self._spend(self.under_way, 0)
            if self._seconds() > ANSWER_AFTER:
                raise
            yield self._rewind(before)
            reply = yield from self._listen(answer_now)
        used_today = self._spend(reply.input_tokens, reply.output_tokens)
        self.size, self.counted = reply.input_tokens + reply.output_tokens, True
        return reply, used_today

    def _listen(self, answer_now: bool) -> Generator[Event | None, None, Reply]:
        let_go()
        self.under_way = self.size if self.counted else self.size // 3
        pieces = model().stream(
            system=self.system,
            messages=self.messages,
            tools=tools.specs(),
            answer_now=answer_now,
        )
        with closing(pieces):  # type: ignore[type-var]
            for piece in pieces:
                if self._seconds() > STOP_AFTER:
                    raise _failed(MessageError.TOO_LONG)
                match piece:
                    case Text():
                        self.under_way += len(piece.text) // 3 + 1
                        yield from self._show(self.marks.feed(storable(piece.text)))
                    case Reply():
                        yield from self._show(self.marks.flush())
                        return piece
                    case _:
                        yield None
        raise Interrupted

    def _check_size(self) -> None:
        if self.size <= MAX_REQUEST_TOKENS:
            return
        self.size = model().count(system=self.system, messages=self.messages, tools=tools.specs())
        if self.size > MAX_REQUEST_TOKENS:
            raise _failed(MessageError.TOO_LONG)

    def _seconds(self) -> float:
        return time.monotonic() - self.started

    def _spend(self, input_tokens: int, output_tokens: int) -> int:
        """Counts a request's tokens and returns the organization's for today."""
        self.under_way = 0
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        return count_tokens(self.run.who, input_tokens + output_tokens)

    # Looking up

    def _look_up(self, reply: Reply) -> Events:
        answers = []
        for n, call in enumerate(reply.calls):
            index, name = len(self.steps), call.name if call.name in TOOLS else ""
            yield {"type": "step", "index": index, "tool": name, "state": "running"}
            if n < LOOKUPS_PER_REPLY:
                text, ok = self._run(call)
            else:
                text, ok = "Too many lookups at once. Ask for this one again.", False
            self.steps.append({"tool": name, "ok": ok})
            state = "done" if ok else "refused"
            yield {"type": "step", "index": index, "tool": name, "state": state}
            answers.append(
                {"type": "tool_result", "tool_use_id": call.id, "content": text}
                | ({} if ok else {"is_error": True})
            )
        # All results in one message, and the reply's own blocks unchanged before it.
        self.messages += [
            {"role": "assistant", "content": reply.content},
            {"role": "user", "content": answers},
        ]
        self.size += _bytes(answers)

    def _run(self, call: ToolCall) -> tuple[str, bool]:
        try:
            with acting(self.run.who) as caller:
                self._check_running()
                result = tools.run(Desk(caller, self.places), call.name, call.input)
        except ToolRefused as refused:
            return str(refused), False
        except _End, NoAccess:
            raise
        except Exception:
            log.exception("assistant_lookup_failed", tool=call.name)
            return "This lookup failed. Tell the person it could not be looked up.", False
        ref = f"r{len(self.results) + 1}"
        self.results[ref] = result
        text = describe(result, ref, self.figures)
        if len(text) > self.room:
            text = text[: max(self.room, 0)] + "\n(the rest was left out: no more room)"
        self.room -= len(text)
        self.given.append(text)
        return text, True

    def _check_running(self) -> None:
        """A newer question, or deleting the conversation, stops this answer."""
        if not Message.objects.filter(pk=self.run.answer_id, status=MessageStatus.RUNNING).exists():
            raise _End(MessageStatus.STOPPED)

    # Showing

    def _show(self, pieces: Iterable[str | Mark]) -> Iterator[Event]:
        for piece in pieces:
            if isinstance(piece, Mark):
                if part := self._part(piece):
                    self.parts.append(part)
                    yield {"type": "part", "part": part.model_dump(mode="json", by_alias=True)}
                continue
            last = self.parts[-1] if self.parts else None
            if isinstance(last, TextPart):
                self.parts[-1] = TextPart(text=last.text + piece)
            elif piece := piece.lstrip():
                self.parts.append(TextPart(text=piece))
            if piece:
                yield {"type": "text", "text": piece}

    def _part(self, mark: Mark) -> Part | None:
        if mark.kind == "page":
            return LinkPart(page=mark.name) if mark.name in self.pages else None
        result = self.results.get(mark.name)
        if result is None:
            return None
        if mark.kind == "link":
            return link_to(result, self.pages)
        drawn = isinstance(result, EmissionsResult) and result.group_by != "none"
        return ResultPart(
            view="chart" if mark.kind == "chart" and drawn else "table", result=result
        )

    def _place_now(self) -> tuple[int, int]:
        last = self.parts[-1] if self.parts else None
        return len(self.parts), len(last.text) if isinstance(last, TextPart) else 0

    def _rewind(self, to: tuple[int, int]) -> Event:
        """Takes back what a reply showed since `to`."""
        count, length = to
        del self.parts[count:]
        if self.parts and isinstance(last := self.parts[-1], TextPart):
            self.parts[-1] = TextPart(text=last.text[:length])
        self.marks = Marks()
        return {"type": "rewind", "parts": count, "length": length}

    # Keeping

    def store(self, status: MessageStatus, error: str = "") -> list[str]:
        """Saves the answer as it stands and returns its figures that no source holds."""
        if self.under_way:
            self._spend(self.under_way, 0)
        text = "\n".join(part.text for part in self.parts if isinstance(part, TextPart))
        try:
            unverified = self.figures.unknown(text, self.given)
        except Exception:
            # The answer is kept whatever happens to its check.
            log.exception("assistant_figures_failed", answer_id=str(self.run.answer_id))
            unverified = []
        with own(self.run.who):
            message = Message.objects.select_for_update().filter(pk=self.run.answer_id).first()
            # Its conversation was deleted meanwhile.
            if message is None:
                return unverified
            # A newer question already stopped it; what it wrote is still kept.
            if message.status == MessageStatus.RUNNING:
                message.status, message.error = status, error
            message.finished_at = timezone.now()
            message.parts = [part.model_dump(mode="json", by_alias=True) for part in self.parts]
            message.steps = self.steps
            message.unverified = unverified
            message.input_tokens, message.output_tokens = self.input_tokens, self.output_tokens
            message.save()
            record(
                action="update",
                module="assistant",
                object_type="answers",
                object_id=message.pk,
                summary="Assistant answered",
                before={"status": MessageStatus.RUNNING},
                after={
                    "status": message.status,
                    "error": message.error,
                    "lookups": len(self.steps),
                    "unverified": len(unverified),
                },
            )
        return unverified


def _bytes(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False).encode())


def count_tokens(who: Identity, tokens: int) -> int:
    """Adds to the organization's tokens of today and returns them."""
    with own(who):
        day, _ = DailyUse.objects.get_or_create(org_id=who.org_id, day=timezone.localdate())
        DailyUse.objects.filter(pk=day.pk).update(tokens=F("tokens") + tokens)
        day.refresh_from_db()
    return day.tokens


def let_go() -> None:
    """Gives the database connection back while Claude writes. Inside a transaction (a test, a
    caller that wraps the answer) it is not ours to close."""
    if not connection.in_atomic_block:
        connection.close()
