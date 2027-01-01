import re
from collections import OrderedDict
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

import anyio
from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.planning.repository import today
from app.planning.routes import encode
from fastapi import APIRouter, HTTPException, Request

from .language import clarify
from .ollama import Ollama
from .providers import Local, Provider
from .schemas import Answer, Call, Question
from .tools import TOOLS

router = APIRouter(prefix="/api/v1/assistant", tags=["Assistant"])
SECRET = re.compile(
    r"(?i)bearer\s+\S+|(?:postgres(?:ql)?(?:\+psycopg)?|https?)://\S+|(?:api[_ -]?key|password|secret|token)\s*[:=]\s*\S+|[\w.+-]+@[\w.-]+|(?:AIza|ghp_|eyJ)\S{15,}|\b\d{12,}\b"
)


class Sessions:
    def __init__(self):
        self.lock = Lock()
        self.calls = OrderedDict()
        self.rates = OrderedDict()

    def begin(self, principal, key, now):
        with self.lock:
            uid = principal[0]
            recent = [t for t in self.rates.get(uid, []) if now - t < 60]
            if len(recent) >= 30:
                raise HTTPException(429)
            self.rates[uid] = recent + [now]
            self.rates.move_to_end(uid)
            if len(self.rates) > 4096:
                self.rates.popitem(last=False)
            while self.calls and now - next(iter(self.calls.values()))[0] >= 1200:
                self.calls.popitem(last=False)
            if key:
                saved = self.calls.get((principal, key))
                if not saved:
                    raise HTTPException(409)
                return saved[1]

    def keep(self, principal, call, previous):
        key = token_urlsafe(24)
        with self.lock:
            if previous:
                self.calls.pop((principal, previous), None)
            if len(self.calls) >= 2048:
                self.calls.popitem(last=False)
            self.calls[principal, key] = (monotonic(), call)
        return key

    def forget(self, principal, key):
        with self.lock:
            self.calls.pop((principal, key), None)


sessions = Sessions()


def execute(request, owner, question, prior, provider: Provider):
    try:
        if SECRET.search(question.message):
            return clarify(
                "Remove private identifiers, credentials or links before asking."
            ), None
        parsed = provider.parse(question.message, prior)
        if isinstance(parsed, Answer):
            return parsed, None
        call = Call.model_validate(parsed.model_dump())
        with repository(request, owner, read_only=True) as repo:
            answer = TOOLS[call.tool](repo, call, today(repo))
        if isinstance(provider, Ollama) and provider.used:
            answer.provider = "Ollama + verified tools"
            answer.text = provider.intro + answer.text
        answer.tool = call.tool
        answer.assumptions = [
            SECRET.sub("[private]", note) for note in answer.assumptions
        ]
        answer.text = SECRET.sub("[private]", answer.text)
        if answer.kind != "Clarification":
            if call.tool in (
                "expenses",
                "summary",
                "rate",
                "category",
                "compare",
                "income",
            ):
                answer.follow = [
                    "Show category breakdown",
                    "Compare this month and last month",
                    "Find savings opportunities",
                ]
            elif call.tool in ("purchase", "finance"):
                answer.follow = [
                    "Compare with EMI" if not call.term else "Which is better?",
                    "Change down payment",
                    "Check emergency fund impact",
                ]
            elif call.tool == "stress" and not answer.follow:
                answer.follow = [
                    "Reduce discretionary expenses",
                    "Estimate recovery",
                ]
        for row in answer.items:
            row.label = SECRET.sub("[private]", row.label)
            row.detail = SECRET.sub("[private]", row.detail)
        answer.source = SECRET.sub("[private]", answer.source)
        return Answer.model_validate(answer.model_dump()), call
    except (ValueError, ArithmeticError):
        return clarify(
            "Check the amount, date, annual rate and duration. Please restate the question with valid inputs."
        ), None


@router.post("")
async def ask(request: Request, owner: Owner, body: Question):
    principal = (
        owner.uid,
        sha256(request.headers.get("authorization", "").encode()).digest(),
    )
    prior = sessions.begin(principal, body.context, monotonic())
    try:
        model = getattr(request.app.state, "ollama_model", None)
        with anyio.fail_after(15):
            result, call = await anyio.to_thread.run_sync(
                execute,
                request,
                owner,
                body,
                prior,
                Ollama(model) if model else Local(),
                abandon_on_cancel=True,
            )
    except TimeoutError as exc:
        raise HTTPException(504) from exc
    if call:
        result.context = sessions.keep(principal, call, body.context)
    elif result.kind == "Clarification":
        result.context = body.context
    elif body.context:
        sessions.forget(principal, body.context)
    return encode(result)


@router.delete("/{key}")
def reset(request: Request, owner: Owner, key: str):
    sessions.forget(
        (owner.uid, sha256(request.headers.get("authorization", "").encode()).digest()),
        key,
    )
