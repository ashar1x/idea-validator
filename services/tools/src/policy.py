"""Domain allow-list and robots.txt enforcement for M5 Tool Layer."""

from __future__ import annotations

import ipaddress
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

USER_AGENT = "IdeaValidatorScout/1.0 (+https://github.com/ashar1x/idea-validator)"

DEFAULT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "hacker-news.firebaseio.com",
        "hn.algolia.com",
        "api.github.com",
        "oauth.reddit.com",
        "www.reddit.com",
        "api.producthunt.com",
    }
)


def extract_host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"unsupported or invalid url: {url!r}")
    return parsed.hostname.lower()


def is_private_host(host: str) -> bool:
    if host in {"localhost", "127.0.0.1", "::1"}:
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
    except ValueError:
        return False


def validate_allowed_url(url: str, allowlist: frozenset[str] = DEFAULT_ALLOWLIST) -> str:
    host = extract_host(url)
    if is_private_host(host):
        raise PermissionError(f"private or loopback host blocked: {host}")
    if host not in allowlist:
        raise PermissionError(f"domain not in allow-list: {host}")
    return host


@dataclass
class _RobotsEntry:
    parser: RobotFileParser
    expires_at: float


class RobotsPolicy:
    """Fetches and caches robots.txt per origin."""

    def __init__(
        self,
        fetcher: Callable[[str], tuple[int, str]] | None = None,
        ttl_s: int = 3600,
    ) -> None:
        self._fetcher = fetcher
        self.ttl_s = ttl_s
        self._cache: dict[str, _RobotsEntry] = {}

    def allowed(self, url: str, user_agent: str = USER_AGENT) -> bool:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        now = time.monotonic()
        entry = self._cache.get(origin)
        if entry is None or entry.expires_at <= now:
            parser = RobotFileParser()
            robots_url = f"{origin}/robots.txt"
            parser.set_url(robots_url)
            if self._fetcher is not None:
                status, body = self._fetcher(robots_url)
                if status == 200:
                    parser.parse(body.splitlines())
                elif status in {401, 403}:
                    parser.parse(["User-agent: *", "Disallow: /"])
                else:
                    parser.parse([])
            else:
                try:
                    parser.read()
                except Exception:
                    # Official API endpoints often do not serve robots.txt; fail open
                    # only when unreadable after host allow-list validation.
                    parser.parse([])
            entry = _RobotsEntry(parser=parser, expires_at=now + self.ttl_s)
            self._cache[origin] = entry
        return bool(entry.parser.can_fetch(user_agent, url))
