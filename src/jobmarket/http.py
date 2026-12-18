"""Small HTTP client: project User-Agent, polite delay, retry on 429/5xx."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "CSJob/0.1 (student research project; Thai tech job market)"


class HttpError(Exception):
    def __init__(self, status: int | None, url: str, message: str = ""):
        super().__init__(f"HTTP {status} for {url} {message}".strip())
        self.status = status
        self.url = url


class HttpClient:
    def __init__(
        self, delay: float = 1.0, retries: int = 3, backoff: float = 10.0, timeout: float = 30
    ):
        self.delay = delay
        self.retries = retries
        self.backoff = backoff
        self.timeout = timeout
        self._last = 0.0

    def _wait(self) -> None:
        gap = time.monotonic() - self._last
        if gap < self.delay:
            time.sleep(self.delay - gap)
        self._last = time.monotonic()

    def request(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> str:
        if params:
            url = f"{url}?{urllib.parse.urlencode(params, doseq=True)}"
        hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html"}
        hdrs.update(headers or {})
        for attempt in range(self.retries + 1):
            self._wait()
            req = urllib.request.Request(url, data=data, headers=hdrs)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return resp.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                retryable = e.code == 429 or e.code >= 500
                if not retryable or attempt == self.retries:
                    raise HttpError(e.code, url) from e
            except urllib.error.URLError as e:
                if attempt == self.retries:
                    raise HttpError(None, url, str(e.reason)) from e
            time.sleep(self.backoff * (attempt + 1))
        raise HttpError(None, url, "retries exhausted")

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        return json.loads(self.request(url, params=params))

    def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        return self.request(url, params=params)

    def post_form_json(self, url: str, form: dict[str, str]) -> Any:
        body = urllib.parse.urlencode(form).encode()
        ctype = {"Content-Type": "application/x-www-form-urlencoded"}
        return json.loads(self.request(url, data=body, headers=ctype))
