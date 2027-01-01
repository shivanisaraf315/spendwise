"""Optional loopback-only intent recovery. No generated prose reaches the UI."""

import re
from typing import Literal

import httpx
from pydantic import Field

from .language import PERIOD, recognize
from .schemas import Answer, Call, Strict


class Selection(Strict):
    intent: Literal[
        "income",
        "expenses",
        "balances",
        "category",
        "top",
        "improve",
        "drivers",
        "unsupported",
    ]
    period: str = Field(max_length=40)
    category: str = Field(max_length=60)
    explanation: Literal["brief", "explain"]


class Ollama:
    def __init__(self, model, transport=None):
        self.model = model
        self.transport = transport
        self.used = False
        self.intro = ""

    def parse(self, message, prior=None):
        self.used = False
        self.intro = ""
        fallback = recognize(message, prior)
        if not isinstance(fallback, Answer) or not fallback.text.startswith(
            "What would you like to review?"
        ):
            return fallback
        if self.model not in {"qwen2.5:0.5b", "qwen2.5:1.5b"} or re.search(
            r"\d|@|://", message
        ):
            return fallback
        try:
            with httpx.Client(
                transport=self.transport,
                trust_env=False,
                timeout=4,
                follow_redirects=False,
            ) as client:
                response = client.post(
                    "http://127.0.0.1:11434/api/chat",
                    json={
                        "model": self.model,
                        "stream": False,
                        "format": Selection.model_json_schema(),
                        "options": {
                            "temperature": 0,
                            "num_predict": 100,
                            "num_ctx": 2048,
                        },
                        "messages": [
                            {
                                "role": "system",
                                "content": "Classify a read-only financial question. top = largest spending category, improve = savings opportunities, drivers = rising spending. Select unsupported for any action or uncertain request. Extract period and category verbatim or empty strings. Choose explain for users asking how or why. Never produce financial values.",
                            },
                            {"role": "user", "content": message},
                        ],
                    },
                )
                response.raise_for_status()
                result = Selection.model_validate_json(
                    response.json()["message"]["content"]
                )
            q = message.casefold()
            intent = result.intent
            period = result.period.casefold()
            category = result.category.casefold()
            if (
                intent == "unsupported"
                or (period and (period not in q or not re.fullmatch(PERIOD, period)))
                or category
                and (category not in q or intent != "category")
            ):
                return fallback
            focus = intent if intent in ("top", "improve", "drivers") else "standard"
            tool = "category" if focus != "standard" else intent
            call = Call(
                tool=tool,
                focus=focus,
                period=period,
                query=category or ("category breakdown" if tool == "category" else q),
            )
            self.used = True
            if result.explanation == "explain":
                self.intro = {
                    "expenses": "Net spending includes refunds and excludes loan principal. ",
                    "income": "Transfers between your accounts are excluded. ",
                    "balances": "Account balances reflect opening amounts and subsequent movements. ",
                }.get(tool, "")
            return call
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            return fallback
