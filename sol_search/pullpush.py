"""Reviewed public submission search. Keep only a short, plain, attributable excerpt."""

import datetime as dt
import html
import re

from .core import now
from .query import PUBLIC


def reviewed_subreddit(q, sites):
    match = (
        re.fullmatch(r"reddit\.com/r/([a-z0-9_]{1,21})", sites[0], re.I | re.ASCII)
        if len(sites) == 1
        else None
    )
    if (
        not match
        or match[1].lower().startswith("u_")
        or len(q) > 160
        or not re.fullmatch(r"[a-zA-Z]+(?: [a-zA-Z]+)*", q)
        or any(word not in PUBLIC for word in q.lower().split())
    ):
        raise ValueError("Review public terms and one reddit.com/r/<subreddit> site")
    return match[1].lower()


# Drop destinations and identifiers before selecting a window, including across its edges.
_PRIVATE = re.compile(
    r"(?:https?://|ftp://|www\.|mailto:|tel:|//)\S+"
    r"|(?<!\S)\S*@\S+"
    r"|(?<!\w)/?(?:u|user)/[\w-]+|\br/u_[\w-]+"
    r"|\b(?:[\w-]+\.)+[a-z]{2,}(?:[/?#]\S*)?"
    r"|(?:\+?\d[\s().-]*){7,}",
    re.I,
)
_MISSING = re.compile(r"\[?(?:deleted|removed|unavailable)(?: by [^\]]*)?\]?", re.I)


def _plain(value):
    value = html.unescape(value)
    value = re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\ud800-\udfff\ufeff]", " ", value)
    value = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", value, flags=re.I)
    value = re.sub(r"<[^<>]*>", " ", value)
    value = re.sub(r"!?\[([^\[\]]*)\]\([^)]*\)", r"\1", value)
    value = _PRIVATE.sub(" ", value)
    value = re.sub(r"[*_`~#<>|\[\]\\]+", " ", value)
    return " ".join(value.split())


def _excerpt(text, query):
    if len(text) <= 200:
        return text
    match = re.search(r"\b" + re.escape(query) + r"\b", text, re.I)
    if not match:
        match = re.search(r"\b(?:" + "|".join(query.split()) + r")\b", text, re.I)
    start = min(len(text) - 200, max(0, match.start() - 40)) if match else 0
    return text[start : start + 200].strip()


def submissions(payload, sub, query):
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError("Expected submissions")
    retrieved = now()
    seen = set()
    for row in rows[:20]:
        if not isinstance(row, dict) or any(
            row.get(flag)
            for flag in (
                "over_18",
                "over18",
                "nsfw",
                "is_nsfw",
                "removed_by_category",
                "removed_by",
                "deleted",
                "removed",
                "unavailable",
                "is_deleted",
                "is_removed",
                "is_unavailable",
            )
        ):
            continue
        key, community = row.get("id"), row.get("subreddit")
        title, body = row.get("title"), row.get("selftext", "")
        stamp = row.get("created_utc")
        if (
            not isinstance(community, str)
            or community.lower() != sub
            or not isinstance(key, str)
            or not re.fullmatch("[a-zA-Z0-9]{1,13}", key)
            or key.lower() in seen
            or not isinstance(title, str)
            or not isinstance(body, str)
            or len(title) > 1000
            or len(body) > 50000
            or type(stamp) not in (int, float)
            or stamp <= 0
            or _MISSING.fullmatch(str(row.get("author", "")).strip())
            or any(_MISSING.fullmatch(v.strip()) for v in (title, body))
            or re.search(r"\bnsfw\b", title, re.I)
        ):
            continue
        try:
            published = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).isoformat()
        except (OSError, ValueError, OverflowError):
            continue
        title, body = _plain(title), _plain(body)
        if not title or any(_MISSING.fullmatch(v) for v in (title, body)):
            continue
        seen.add(key.lower())
        yield dict(
            title=title[:500],
            text=_excerpt(body, query),
            url=f"https://www.reddit.com/r/{sub}/comments/{key.lower()}/",
            kind="community link",
            source="pullpush",
            publisher=f"r/{sub} · PullPush",
            coverage="snippet" if body else "link",
            published=published,
            retrieved=retrieved,
        )
