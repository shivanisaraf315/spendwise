"""Local routing for signed-in sessions. The optional demo sends only fixed synthetic fixtures."""

from typing import Literal, Protocol

import httpx
from app.config import Settings

from .language import recognize
from .schemas import Answer, Call


class Provider(Protocol):
    def parse(self, message: str, prior: Call | None) -> Call | Answer: ...


class Local:
    def parse(self, message, prior=None):
        return recognize(message, prior)


# No free-form input, authenticated endpoint, database, user context or result goes to Google.
FIXTURES = {
    "spending": "How much did I spend this month?",
    "earnings": "Show income this month.",
}


class GeminiDemo:
    def __init__(self, settings: Settings, transport=None):
        self.settings = settings
        self.transport = transport

    def parse(self, message: str, prior: Call | None = None) -> Call | Answer:
        # Only constant fixture text can ever reach the HTTP client.
        if prior is None:
            for fixture, prompt in FIXTURES.items():
                if message == prompt:
                    return self.choose(fixture)[0]
        return Local().parse(message, prior)

    def choose(self, fixture: Literal["spending", "earnings"]):
        question = FIXTURES[fixture]
        local = Local().parse(question)
        s = self.settings
        if (
            s.app_env != "development"
            or not s.gemini_synthetic_demo
            or not s.gemini_api_key
        ):
            return local, "Local rules"
        try:
            with httpx.Client(
                timeout=4,
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                response = client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent",
                    headers={"x-goog-api-key": s.gemini_api_key.get_secret_value()},
                    json={
                        "contents": [{"role": "user", "parts": [{"text": question}]}],
                        "tools": [
                            {
                                "functionDeclarations": [
                                    {"name": k, "description": "Read monthly " + k}
                                    for k in ("expenses", "income")
                                ]
                            }
                        ],
                        "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
                        "generationConfig": {"maxOutputTokens": 256},
                    },
                )
                response.raise_for_status()
                parts = response.json()["candidates"][0]["content"]["parts"]
                if len(parts) == 1:
                    fn = parts[0]["functionCall"]
                    if fn["name"] == local.tool and fn.get("args", {}) == {}:
                        return Call(
                            tool=fn["name"], period=local.period
                        ), "Gemini synthetic"
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
        ):
            pass
        return local, "Local rules"


if __name__ == "__main__":
    from time import perf_counter

    start = perf_counter()
    call, provider = GeminiDemo(Settings()).choose("spending")
    print(provider, call.tool, round(perf_counter() - start, 3), "seconds")
