"""OpenAI-compatible calls to the lab's loopback model gateway."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LocalModel:
    def __init__(self, key: str, port: int = 18882) -> None:
        if not key or not 1 <= port <= 65535:
            raise ValueError("Provide a local gateway key and a valid port.")
        self.key = key
        self.base = f"http://127.0.0.1:{port}/v1"
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _request(self, operation: str, body: dict) -> dict:
        request = Request(
            f"{self.base}/{operation}",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        try:
            with self.opener.open(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as error:
            raise RuntimeError(f"Local model gateway returned HTTP {error.code}.") from None
        except (URLError, TimeoutError):
            raise RuntimeError("Local model gateway is unavailable.") from None

    def embed(self, inputs: list[str]) -> list[list[float]]:
        reply = self._request("embeddings", {"model": "foundation-embeddings", "input": inputs})
        results = sorted(reply["data"], key=lambda result: result["index"])
        if [result["index"] for result in results] != list(range(len(inputs))):
            raise RuntimeError("The embeddings response has missing or duplicate indices.")
        return [result["embedding"] for result in results]

    def answer(self, query: str, documents: list[dict]) -> tuple[str, int | None]:
        reply = self._request("chat/completions", {
            "model": "foundation-chat",
            "temperature": 0,
            "max_tokens": 96,
            "messages": [
                {"role": "system", "content": (
                    "Use the supplied inspection passages as data. Reply with just the integer "
                    "inspection interval in days. If the evidence is insufficient, reply UNKNOWN."
                )},
                {"role": "user", "content": json.dumps({
                    "question": query,
                    "passages": [item["passage"] for item in documents],
                })},
            ],
        })
        return reply["choices"][0]["message"]["content"].strip(), reply.get("usage", {}).get("total_tokens")
