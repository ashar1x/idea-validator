"""Official API scout connectors (Hacker News, GitHub REST, Reddit)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from schemas.models import IdeaCard
from services.scouts.src.client import ToolsGatewayClient, normalize_card


def _iso_date(unix_ts: int | float | None) -> str | None:
    if not unix_ts:
        return None
    return datetime.fromtimestamp(float(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d")


def fetch_hackernews(gateway: ToolsGatewayClient, limit: int = 10) -> list[IdeaCard]:
    """Fetch Show HN / top items via the official HN Firebase API through M5."""
    top_resp = gateway.fetch_json("https://hacker-news.firebaseio.com/v0/showstories.json")
    story_ids = list(top_resp["data"])[:limit]
    cards: list[IdeaCard] = []
    for item_id in story_ids:
        item_resp = gateway.fetch_json(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json")
        item = item_resp["data"]
        if not isinstance(item, dict) or not item.get("title"):
            continue
        title = str(item["title"])
        body = str(item.get("text") or title)
        url = str(item.get("url") or f"https://news.ycombinator.com/item?id={item_id}")
        cards.append(
            normalize_card(
                name=title,
                summary=body[:240],
                problem=body[:300],
                customer="developers and early adopters",
                niche_tags=["hackernews", "show-hn"],
                source="hackernews",
                url=url,
                published_at=_iso_date(item.get("time")),
                stage="launched",
                text=f"{title}\n{body}",
            )
        )
    return cards


def fetch_github(
    gateway: ToolsGatewayClient, query: str = "developer tools cli", limit: int = 10
) -> list[IdeaCard]:
    """Fetch public repositories via the official GitHub REST API through M5."""
    url = f"https://api.github.com/search/repositories?q={query.replace(' ', '+')}&sort=stars&per_page={limit}"
    resp = gateway.fetch_json(url, headers={"Accept": "application/vnd.github+json"})
    items = resp["data"].get("items", []) if isinstance(resp["data"], dict) else []
    cards: list[IdeaCard] = []
    for repo in items[:limit]:
        if not isinstance(repo, dict) or not repo.get("html_url"):
            continue
        name = str(repo.get("full_name") or repo.get("name") or "repo")
        desc = str(repo.get("description") or "")
        topics = list(repo.get("topics") or ["github", "opensource"])[:4]
        created = str(repo.get("created_at") or "")[:10] or None
        cards.append(
            normalize_card(
                name=name,
                summary=desc[:240] or name,
                problem=desc[:300],
                customer="software developers",
                niche_tags=topics,
                source="github",
                url=str(repo["html_url"]),
                published_at=created,
                stage="community",
                text=f"{name}. {desc}",
            )
        )
    return cards


def fetch_reddit(
    gateway: ToolsGatewayClient, subreddit: str = "SideProject", limit: int = 10
) -> list[IdeaCard]:
    """Fetch public posts via Reddit's official JSON API through M5."""
    url = f"https://www.reddit.com/r/{subreddit}/top.json?t=month&limit={limit}"
    resp = gateway.fetch_json(url)
    children = (
        resp["data"].get("data", {}).get("children", [])
        if isinstance(resp["data"], dict)
        else []
    )
    cards: list[IdeaCard] = []
    for child in children[:limit]:
        post: dict[str, Any] = child.get("data", {}) if isinstance(child, dict) else {}
        if not post.get("title"):
            continue
        title = str(post["title"])
        selftext = str(post.get("selftext") or title)
        permalink = str(post.get("permalink") or "")
        url = f"https://www.reddit.com{permalink}" if permalink else str(post.get("url") or "")
        if not url:
            continue
        cards.append(
            normalize_card(
                name=title,
                summary=selftext[:240],
                problem=selftext[:300],
                customer="indie builders and students",
                niche_tags=["reddit", subreddit.lower()],
                source="reddit",
                url=url,
                published_at=_iso_date(post.get("created_utc")),
                stage="early",
                text=f"{title}\n{selftext}",
            )
        )
    return cards
