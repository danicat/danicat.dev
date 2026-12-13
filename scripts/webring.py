#!/usr/bin/env python3
"""
Refresh data/webring.json from external DevRel blogs in the Cat-Verse webring.

Uses only the Python standard library and fails fast if any configured site
cannot be fetched or parsed, or yields zero posts.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import html
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
WEBRING_JSON_PATH = ROOT_DIR / "data" / "webring.json"
OBSOLETE_PRODUCTS_PATH = ROOT_DIR / "data" / "webring-obsolete-products.json"
JUDGE_CACHE_PATH = ROOT_DIR / "data" / "webring-judge-cache.json"
DECISIONS_MODEL = "gemini-decision-1"
DEFAULT_DECISIONS_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/decisions"
DEFAULT_DECISIONS_THRESHOLD = 0.50
DECISION_QUESTION_KEY = "is_obsolete_product_focus"
JUDGE_EXCERPT_MAX_LEN = 3000
MAX_POSTS_PER_SITE = 60

DECISION_INSTRUCTIONS_TEMPLATE = (
    "Is this external developer blog post primarily about, teaching, or promoting "
    "any of these obsolete products: {products}?"
)
DECISION_TRUE_DESCRIPTION = (
    "The article's main subject or walkthrough centers on using, configuring, integrating, "
    "teaching, or promoting one of the listed obsolete products — including tutorials, demos, "
    "or guides that build an app, MCP server, or skill inside or with that obsolete product."
)
DECISION_FALSE_DESCRIPTION = (
    "The article is primarily about a different tool, framework, or topic and only mentions "
    "the obsolete product briefly in passing, as historical context, as something being "
    "migrated away from or replaced, or inside a broad year-in-review."
)
DECISION_RUBRIC_HASH = hashlib.sha256(
    json.dumps(
        {
            "instructions": DECISION_INSTRUCTIONS_TEMPLATE,
            "true_description": DECISION_TRUE_DESCRIPTION,
            "false_description": DECISION_FALSE_DESCRIPTION,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
).hexdigest()[:16]
MAX_WORKERS = 8

HEADERS = {
    "User-Agent": "danicat.dev-webring-sync/1.0 (+https://danicat.dev)",
    "Accept": "text/markdown, text/plain, application/rss+xml, application/xml, */*;q=0.8",
}

SITES: list[dict[str, str]] = [
    {
        "id": "glaforge",
        "name": "Guillaume Laforge",
        "author": "Guillaume Laforge",
        "domain": "glaforge.dev",
        "url": "https://glaforge.dev",
        "feed_url": "https://glaforge.dev/llms.txt",
    },
    {
        "id": "atamel",
        "name": "Mete Atamel",
        "author": "Mete Atamel",
        "domain": "atamel.dev",
        "url": "https://atamel.dev",
        "feed_url": "https://atamel.dev/llms.txt",
    },
    {
        "id": "wietsevenema",
        "name": "Wietse Venema",
        "author": "Wietse Venema",
        "domain": "wietsevenema.eu",
        "url": "https://wietsevenema.eu",
        "feed_url": "https://wietsevenema.eu/llms.txt",
    },
    {
        "id": "tomgreenaway",
        "name": "Tom Greenaway",
        "author": "Tom Greenaway",
        "domain": "tomgreenaway.com",
        "url": "https://tomgreenaway.com",
        "feed_url": "https://tomgreenaway.com/llms-full.txt",
    },
]

# Map normalized author tags to canonical danicat.dev tags where appropriate.
TAG_ALIASES: dict[str, list[str]] = {
    "agy": ["antigravity"],
    "antigravity": ["antigravity"],
    "google-antigravity": ["antigravity"],
    "cloud-run": ["cloud-run", "google-cloud"],
    "gcp": ["google-cloud"],
    "google-cloud": ["google-cloud"],
    "google-cloud-platform": ["google-cloud"],
    "games": ["game-dev"],
    "game-dev": ["game-dev"],
    "gamedev": ["game-dev"],
    "video-games": ["game-dev"],
    "genai": ["generative-ai"],
    "generative-ai": ["generative-ai"],
    "vertex-ai": ["vertex-ai", "google-cloud"],
    "vibe-coding": ["vibe-coding"],
    "nano-banana": ["nano-banana"],
    "gemini-cli": ["gemini-cli"],
    "agent-skills": ["agent-skills"],
    "skills": ["agent-skills"],
    "go": ["golang"],
    "golang": ["golang"],
    "python": ["python"],
    "fastapi": ["python"],
    "a2ui": ["a2ui"],
    "a2a": ["a2a"],
    "mcp": ["mcp"],
    "adk": ["adk"],
    "genkit": ["genkit"],
    "rag": ["rag"],
    "jules": ["jules"],
    "osquery": ["osquery"],
    "code-review": ["code-review"],
    "testing": ["testing"],
    "mutation-testing": ["mutation-testing"],
    "subagents": ["subagents"],
    "swarms": ["subagents"],
}

# Phrase patterns matched against title + summary to enrich canonical tags.
CANONICAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bantigravity\b|\bagy\b", re.I), "antigravity"),
    (re.compile(r"\bgemini\s+cli\b|\bgemini-cli\b", re.I), "gemini-cli"),
    (re.compile(r"\bgemini\b", re.I), "gemini"),
    (re.compile(r"\bvertex\s+ai\b|\bvertex-ai\b", re.I), "vertex-ai"),
    (re.compile(r"\bgoogle\s+cloud\b|\bcloud\s+run\b|\bcloud\s+build\b|\bgcloud\b|\bgcp\b", re.I), "google-cloud"),
    (re.compile(r"\bcloud\s+run\b", re.I), "cloud-run"),
    (re.compile(r"\bnano\s+banana\b|\bnano-banana\b", re.I), "nano-banana"),
    (re.compile(r"\bgenkit\b", re.I), "genkit"),
    (re.compile(r"\badk\b|\bagent\s+development\s+kit\b", re.I), "adk"),
    (re.compile(r"\bmcp\b|\bmodel\s+context\s+protocol\b", re.I), "mcp"),
    (re.compile(r"\ba2ui\b", re.I), "a2ui"),
    (re.compile(r"\ba2a\b", re.I), "a2a"),
    (re.compile(r"\bvibe\s+coding\b|\bvibe-coding\b", re.I), "vibe-coding"),
    (re.compile(r"\bagent\s+skills?\b", re.I), "agent-skills"),
    (re.compile(r"\bsubagents?\b|\bswarms?\b", re.I), "subagents"),
    (re.compile(r"\brag\b", re.I), "rag"),
    (re.compile(r"\bcode\s+review\b", re.I), "code-review"),
    (re.compile(r"\bgame\s+dev\b|\bvideo\s+game|\bweb\s+games?\b|\bjs13k\b|\b3d\b.*\bgame", re.I), "game-dev"),
    (re.compile(r"\bpython\b|\bfastapi\b|\bpyproject\.toml\b", re.I), "python"),
    (re.compile(r"\bgolang\b", re.I), "golang"),
    (re.compile(r"\btesting\b|\btest\s+runners?\b|\beval(?:uation|uating|s)?\b", re.I), "testing"),
    (re.compile(r"\bjules\b", re.I), "jules"),
    (re.compile(r"\bosquery\b", re.I), "osquery"),
]

STOP_WORDS: set[str] = {
    "about", "after", "again", "against", "all", "also", "always", "and", "another",
    "any", "are", "around", "article", "back", "because", "been", "before", "being",
    "between", "blog", "both", "build", "building", "built", "but", "can", "come",
    "could", "day", "did", "does", "doing", "done", "down", "each", "even", "every",
    "few", "first", "for", "from", "get", "getting", "give", "good", "great", "had",
    "has", "have", "having", "her", "here", "his", "how", "into", "its", "just",
    "keep", "know", "last", "let", "like", "little", "long", "look", "made", "make",
    "making", "many", "may", "might", "more", "most", "much", "must", "need", "never",
    "new", "next", "not", "now", "off", "often", "old", "one", "only", "other", "our",
    "out", "over", "own", "part", "past", "people", "post", "posts", "put", "really",
    "right", "same", "see", "set", "she", "should", "show", "since", "some", "something",
    "still", "such", "take", "than", "that", "the", "their", "them", "then", "there",
    "these", "they", "thing", "things", "think", "this", "those", "three", "through",
    "time", "today", "too", "two", "under", "until", "use", "used", "using", "very",
    "want", "was", "way", "well", "were", "what", "when", "where", "which", "while",
    "who", "why", "will", "with", "without", "work", "working", "works", "would",
    "write", "writing", "year", "years", "you", "your",
}


def fetch_text(url: str, max_retries: int = 3, base_backoff_sec: float = 1.5) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    last_err: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as err:
            last_err = err
            if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                delay = base_backoff_sec * (2**attempt) + random.uniform(0.2, 0.8)
                print(
                    f"HTTP {err.code} on {url}; retrying in {delay:.1f}s "
                    f"(attempt {attempt + 1}/{max_retries})...",
                    file=sys.stderr,
                )
                time.sleep(delay)
                continue
            raise RuntimeError(
                f"HTTP {err.code} fetching '{url}': {err.reason} "
                f"(attempt {attempt + 1}/{max_retries + 1})"
            ) from err
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last_err = err
            if attempt < max_retries:
                delay = base_backoff_sec * (2**attempt) + random.uniform(0.2, 0.8)
                print(
                    f"Network error on {url} ({err}); retrying in {delay:.1f}s "
                    f"(attempt {attempt + 1}/{max_retries})...",
                    file=sys.stderr,
                )
                time.sleep(delay)
                continue
            raise RuntimeError(
                f"Network error fetching '{url}': {err} "
                f"(attempt {attempt + 1}/{max_retries + 1})"
            ) from err

    raise RuntimeError(f"Failed to fetch '{url}' after {max_retries + 1} attempts") from last_err


def clean_markdown_text(text: str, max_len: int = 280) -> str:
    """Convert a markdown/HTML snippet into plain single-line text."""
    # Remove markdown images ![alt](url)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    # Replace markdown links [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # Strip HTML tags and unescape entities
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    # Strip inline markdown emphasis/code markers
    text = re.sub(r"[`*_~]+", "", text)
    # Strip leading blockquote markers
    text = re.sub(r"^\s*>\s*", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    truncated = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(".,;:- ")
    return f"{truncated}…"


def extract_first_paragraph(body: str) -> str:
    """Return the first meaningful prose paragraph from a markdown document body."""
    paragraphs = re.split(r"\n\s*\n", body.strip())
    for para in paragraphs:
        stripped = para.strip()
        if not stripped:
            continue
        # Skip headings, images, callouts, horizontal rules, code fences, HTML figures, metadata lines
        if stripped.startswith(
            ("#", "![", "---", "```", "<figure", "<img", "<div", "<iframe", "Author:", "Published:", "Canonical:")
        ):
            continue
        if stripped.startswith("> [!"):
            continue
        cleaned = clean_markdown_text(stripped)
        if cleaned.startswith("Note: This post was published on"):
            continue
        if len(cleaned) >= 40:
            return cleaned
    return ""


GENERIC_OG_IMAGES: set[str] = {
    "https://atamel.dev/img/mete-512.jpg",
    "https://tomgreenaway.com/resources/portrait.png",
}

SKIP_IMAGE_SUBSTRINGS: tuple[str, ...] = (
    "shields.io",
    "badgen.net",
    "gravatar.com",
)


def resolve_image_url(raw_url: str, base_url: str) -> str:
    """Resolve a relative or absolute image URL to a clean https:// URL, or '' if unusable."""
    candidate = html.unescape(raw_url.strip().strip("<>\"'"))
    if not candidate or candidate.startswith("data:"):
        return ""
    resolved = urllib.parse.urljoin(base_url, candidate)
    parsed = urllib.parse.urlparse(resolved)
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    if resolved in GENERIC_OG_IMAGES:
        return ""
    lowered = resolved.lower()
    if any(skip in lowered for skip in SKIP_IMAGE_SUBSTRINGS):
        return ""
    return resolved


def extract_markdown_image(body: str, base_url: str) -> str:
    """Return the first usable image URL from markdown (![alt](url) or <img src=...>)."""
    without_code = re.sub(r"```.*?```", "", body, flags=re.S)
    for match in re.finditer(r'!\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)', without_code):
        resolved = resolve_image_url(match.group(1), base_url)
        if resolved:
            return resolved
    for match in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', without_code, re.I):
        resolved = resolve_image_url(match.group(1), base_url)
        if resolved:
            return resolved
    return ""


def fetch_og_image(page_url: str) -> str:
    """Fetch a page's HTML and extract its non-generic og:image URL, or '' if absent."""
    html_text = fetch_text(page_url)
    for pattern in (
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
    ):
        match = re.search(pattern, html_text, re.I)
        if match:
            resolved = resolve_image_url(match.group(1), page_url)
            if resolved:
                return resolved
    return ""


def extract_judge_excerpt(body: str, max_len: int = JUDGE_EXCERPT_MAX_LEN) -> str:
    """Extract cleaned headings and prose paragraphs from markdown body for LLM judging."""
    # Remove fenced code blocks so prose and section headings fit within max_len
    without_code = re.sub(r"```.*?```", "", body, flags=re.S)
    chunks: list[str] = []
    total_len = 0
    for block in re.split(r"\n\s*\n", without_code.strip()):
        stripped = block.strip()
        if not stripped:
            continue
        if stripped.startswith(
            ("![", "---", "<figure", "<img", "<div", "<iframe", "Author:", "Published:", "Canonical:")
        ):
            continue
        if stripped.startswith("#"):
            heading = re.sub(r"\s+", " ", stripped).strip()
            line = heading
        else:
            line = clean_markdown_text(stripped, max_len=max_len)
        if not line:
            continue
        if total_len + len(line) + 2 > max_len:
            remaining = max_len - total_len - 2
            if remaining > 60:
                chunks.append(line[: remaining - 1].rsplit(" ", 1)[0].rstrip(".,;:- ") + "…")
            break
        chunks.append(line)
        total_len += len(line) + 2
    return "\n\n".join(chunks)


def normalize_tag(raw: str) -> str:
    cleaned = raw.strip().strip('"\'').lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return cleaned


def build_tags_and_keywords(
    raw_tags: list[str], title: str, summary: str
) -> tuple[list[str], list[str]]:
    tags: set[str] = set()
    for raw in raw_tags:
        norm = normalize_tag(raw)
        if not norm:
            continue
        if norm in TAG_ALIASES:
            tags.update(TAG_ALIASES[norm])
        else:
            tags.add(norm)

    combined = f"{title} {summary}"
    for pattern, canonical in CANONICAL_PATTERNS:
        if pattern.search(combined):
            tags.add(canonical)

    keywords: set[str] = set(tags)
    for token in re.findall(r"[a-z0-9][a-z0-9+-]{2,}", combined.lower()):
        token = token.strip("+-")
        if len(token) < 3 or token in STOP_WORDS or token.isdigit():
            continue
        keywords.add(token)

    return sorted(tags), sorted(keywords)


def parse_markdown_twin(
    site: dict[str, str],
    md_url: str,
    fallback_title: str,
    date_from_url_re: re.Pattern[str],
) -> dict[str, Any]:
    md = fetch_text(md_url)
    lines = md.splitlines()

    title = fallback_title
    blockquote_summary = ""
    date_str = ""
    canonical_url = ""
    raw_tags: list[str] = []
    body_start_idx = 0

    for idx, line in enumerate(lines[:20]):
        stripped = line.strip()
        if stripped.startswith("# ") and idx < 5:
            title = clean_markdown_text(stripped[2:], max_len=200) or fallback_title
            body_start_idx = max(body_start_idx, idx + 1)
        elif stripped.startswith("> ") and not blockquote_summary and not stripped.startswith("> [!"):
            blockquote_summary = clean_markdown_text(stripped[2:])
            body_start_idx = max(body_start_idx, idx + 1)
        elif stripped.startswith("Author:") and "Published:" in stripped:
            if m_pub := re.search(r"Published:\s*(\d{4}-\d{2}-\d{2})", stripped):
                date_str = m_pub.group(1)
            if m_top := re.search(r"Topics:\s*([^|]+)", stripped):
                raw_tags = [t.strip() for t in m_top.group(1).split(",") if t.strip()]
            if m_can := re.search(r"Canonical:\s*(https://\S+)", stripped):
                canonical_url = m_can.group(1).strip()
            body_start_idx = max(body_start_idx, idx + 1)

    if not date_str:
        if m_dt := date_from_url_re.search(md_url):
            date_str = f"{m_dt.group(1)}-{m_dt.group(2)}-{m_dt.group(3)}"
    if not canonical_url:
        canonical_url = re.sub(r"\.md$", "/", md_url)

    body = "\n".join(lines[body_start_idx:])
    summary = blockquote_summary or extract_first_paragraph(body)
    if not title or not canonical_url or not date_str:
        raise RuntimeError(
            f"Incomplete metadata for {md_url}: title={title!r}, url={canonical_url!r}, date={date_str!r}"
        )

    tags, keywords = build_tags_and_keywords(raw_tags, title, summary)
    image = extract_markdown_image(body, canonical_url)
    return {
        "site_id": site["id"],
        "author": site["author"],
        "domain": site["domain"],
        "title": title,
        "url": canonical_url,
        "date": date_str,
        "summary": summary,
        "image": image,
        "tags": tags,
        "keywords": keywords,
        "_judge_excerpt": extract_judge_excerpt(body),
    }


def fetch_llms_txt_site(
    site: dict[str, str],
    link_re: re.Pattern[str],
    date_from_url_re: re.Pattern[str],
) -> list[dict[str, Any]]:
    index_txt = fetch_text(site["feed_url"])
    matches = link_re.findall(index_txt)
    if not matches:
        raise RuntimeError(f"Zero post links matched in {site['feed_url']}")

    targets = matches[:MAX_POSTS_PER_SITE]
    posts: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(parse_markdown_twin, site, md_url, title, date_from_url_re): md_url
            for title, md_url in targets
        }
        for future in as_completed(futures):
            posts.append(future.result())

    return posts


def parse_wietsevenema_post(
    site: dict[str, str], md_url: str, fallback_title: str
) -> dict[str, Any]:
    md = fetch_text(md_url)
    lines = md.splitlines()

    title = fallback_title
    date_str = ""
    canonical_url = ""
    raw_tags: list[str] = []
    body_start_idx = 0

    for idx, line in enumerate(lines[:15]):
        stripped = line.strip()
        if stripped.startswith("# ") and idx < 5:
            title = clean_markdown_text(stripped[2:], max_len=200) or fallback_title
            body_start_idx = max(body_start_idx, idx + 1)
        elif stripped.startswith("Published:"):
            if m_pub := re.search(r"Published:\s*([A-Z][a-z]+\s+\d{1,2},\s+\d{4})", stripped):
                date_str = datetime.strptime(m_pub.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
            if m_top := re.search(r"Topics:\s*([^|]+)", stripped):
                topics_plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", m_top.group(1))
                raw_tags = [t.strip() for t in topics_plain.split(",") if t.strip()]
            body_start_idx = max(body_start_idx, idx + 1)
        elif stripped.startswith("Canonical:"):
            if m_can := re.search(r"Canonical:\s*(https://\S+)", stripped):
                canonical_url = m_can.group(1).strip()
            body_start_idx = max(body_start_idx, idx + 1)

    if not canonical_url:
        canonical_url = re.sub(r"/index\.md$", "/", md_url)
    if not title or not canonical_url or not date_str:
        raise RuntimeError(
            f"Incomplete metadata for {md_url}: title={title!r}, url={canonical_url!r}, date={date_str!r}"
        )

    body = "\n".join(lines[body_start_idx:])
    summary = extract_first_paragraph(body)
    image = fetch_og_image(canonical_url) or extract_markdown_image(body, canonical_url)
    tags, keywords = build_tags_and_keywords(raw_tags, title, summary)
    return {
        "site_id": site["id"],
        "author": site["author"],
        "domain": site["domain"],
        "title": title,
        "url": canonical_url,
        "date": date_str,
        "summary": summary,
        "image": image,
        "tags": tags,
        "keywords": keywords,
        "_judge_excerpt": extract_judge_excerpt(body),
    }


def fetch_wietsevenema(site: dict[str, str]) -> list[dict[str, Any]]:
    llms_txt = fetch_text(site["feed_url"])
    m_archive = re.search(
        r"\[Archive\]\((https://wietsevenema\.eu/archive/index\.md)\)", llms_txt
    )
    if not m_archive:
        raise RuntimeError(f"Could not find Archive link in {site['feed_url']}")

    archive_url = m_archive.group(1)
    archive_md = fetch_text(archive_url)
    matches = re.findall(
        r"^- .+?\[(.+?)\]\((https://wietsevenema\.eu/blog/.+?/index\.md)\)",
        archive_md,
        re.M,
    )
    if not matches:
        raise RuntimeError(f"Zero blog post links matched in {archive_url}")

    targets = matches[:MAX_POSTS_PER_SITE]
    posts: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(parse_wietsevenema_post, site, md_url, title): md_url
            for title, md_url in targets
        }
        for future in as_completed(futures):
            posts.append(future.result())

    return posts


def fetch_tomgreenaway(site: dict[str, str]) -> list[dict[str, Any]]:
    corpus = fetch_text(site["feed_url"])
    block_re = re.compile(
        r"={10,}\nARTICLE:\s*(.+?)\nCanonical URL:\s*(https://\S+)\nMarkdown URL:\s*(https://\S+)\n"
        r"Published:\s*.*?\((\d{4}-\d{2}-\d{2})\)\n(?:Tags:\s*(.*?)\n)?={10,}\n(.*?)(?=\n={10,}\n(?:ARTICLE|PAGE):|\Z)",
        re.S,
    )
    matches = block_re.findall(corpus)
    if not matches:
        raise RuntimeError(f"Zero ARTICLE blocks parsed from {site['feed_url']}")

    posts: list[dict[str, Any]] = []
    for raw_title, canonical_url, _md_url, date_str, raw_tags_str, body in matches:
        if "/blog/" not in canonical_url:
            continue
        title = clean_markdown_text(raw_title, max_len=200)
        raw_tags = [t.strip() for t in raw_tags_str.split(",") if t.strip()]
        # Strip optional YAML frontmatter block at top of body
        stripped_body = re.sub(r"^\s*---\n.*?\n---\s*", "", body, count=1, flags=re.S)
        summary = extract_first_paragraph(stripped_body)
        tags, keywords = build_tags_and_keywords(raw_tags, title, summary)
        image = extract_markdown_image(stripped_body, canonical_url.strip())
        posts.append(
            {
                "site_id": site["id"],
                "author": site["author"],
                "domain": site["domain"],
                "title": title,
                "url": canonical_url.strip(),
                "date": date_str,
                "summary": summary,
                "image": image,
                "tags": tags,
                "keywords": keywords,
                "_judge_excerpt": extract_judge_excerpt(stripped_body),
            }
        )
    if not posts:
        raise RuntimeError(f"Zero /blog/ articles found in {site['feed_url']}")

    posts = posts[:MAX_POSTS_PER_SITE]
    missing_img = [p for p in posts if not p["image"]]
    if missing_img:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(fetch_og_image, p["url"]): p for p in missing_img}
            for future in as_completed(futures):
                post = futures[future]
                post["image"] = future.result()

    return posts


def load_obsolete_product_patterns(path: Path = OBSOLETE_PRODUCTS_PATH) -> list[tuple[str, re.Pattern[str]]]:
    """Load obsolete product names from JSON and compile boundary-aware regexes."""
    if not path.exists():
        raise RuntimeError(
            f"Missing obsolete products config: '{path}'. "
            "Create it with an 'obsolete_products' string list before running scripts/webring.py."
        )
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise RuntimeError(f"Failed to read or parse '{path}': {err}") from err

    if not isinstance(doc, dict) or not isinstance(doc.get("obsolete_products"), list):
        raise RuntimeError(
            f"Invalid schema in '{path}': expected JSON object with an 'obsolete_products' list."
        )

    patterns: list[tuple[str, re.Pattern[str]]] = []
    for idx, entry in enumerate(doc["obsolete_products"]):
        if not isinstance(entry, str) or not entry.strip():
            raise RuntimeError(
                f"Invalid entry at obsolete_products[{idx}] in '{path}': expected non-empty string."
            )
        parts = [p for p in re.split(r"[\s._-]+", entry.strip()) if p]
        if not parts:
            raise RuntimeError(
                f"Invalid entry at obsolete_products[{idx}] in '{path}': '{entry}' has no alphanumeric tokens."
            )
        regex_str = r"(?<![a-z0-9])" + r"[\s._-]+".join(re.escape(p) for p in parts) + r"(?![a-z0-9])"
        patterns.append((entry.strip(), re.compile(regex_str, re.I)))
    return patterns


def find_obsolete_mentions(
    post: dict[str, Any], patterns: list[tuple[str, re.Pattern[str]]]
) -> list[str]:
    """Return all listed obsolete product names mentioned in title, summary, tags, or URL."""
    haystack_parts = [
        str(post.get("title") or ""),
        str(post.get("summary") or ""),
        str(post.get("url") or ""),
        " ".join(str(t) for t in (post.get("tags") or [])),
    ]
    haystack = "\n".join(haystack_parts)
    return [product_name for product_name, pattern in patterns if pattern.search(haystack)]


def compute_obsolete_products_hash(patterns: list[tuple[str, re.Pattern[str]]]) -> str:
    names = sorted(name for name, _ in patterns)
    canonical = json.dumps(names, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def compute_post_fingerprint(post: dict[str, Any], matched_products: list[str]) -> str:
    payload = {
        "title": post.get("title") or "",
        "summary": post.get("summary") or "",
        "url": post.get("url") or "",
        "tags": post.get("tags") or [],
        "excerpt": post.get("_judge_excerpt") or "",
        "matched_products": sorted(matched_products),
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def load_judge_cache(path: Path = JUDGE_CACHE_PATH) -> dict[str, dict[str, Any]]:
    """Load persisted LLM judge verdicts from JSON; fail fast if corrupt."""
    if not path.exists():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise RuntimeError(f"Failed to read or parse judge cache '{path}': {err}") from err
    if not isinstance(doc, dict) or not isinstance(doc.get("entries"), dict):
        raise RuntimeError(
            f"Invalid judge cache schema in '{path}': expected JSON object with an 'entries' dict."
        )
    return doc["entries"]


def save_judge_cache(
    entries: dict[str, dict[str, Any]],
    obsolete_products_hash: str,
    threshold: float,
    model: str = DECISIONS_MODEL,
    rubric_hash: str = DECISION_RUBRIC_HASH,
    path: Path = JUDGE_CACHE_PATH,
) -> None:
    payload = {
        "version": 1,
        "model": model,
        "threshold": threshold,
        "obsolete_products_hash": obsolete_products_hash,
        "rubric_hash": rubric_hash,
        "entries": dict(sorted(entries.items())),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def get_gemini_api_key() -> str:
    for env_name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val
    return ""


def parse_decisions_threshold() -> float:
    raw = (os.environ.get("WEBRING_DECISIONS_THRESHOLD") or "").strip()
    if not raw:
        return DEFAULT_DECISIONS_THRESHOLD
    try:
        val = float(raw)
    except ValueError as err:
        raise RuntimeError(f"Invalid WEBRING_DECISIONS_THRESHOLD={raw!r}: {err}") from err
    if math.isnan(val) or math.isinf(val) or not (0.0 < val < 1.0):
        raise RuntimeError(f"WEBRING_DECISIONS_THRESHOLD={val} must be strictly between 0.0 and 1.0")
    return val


def judge_obsolete_post(
    post: dict[str, Any],
    matched_products: list[str],
    api_key: str,
    endpoint: str = DEFAULT_DECISIONS_ENDPOINT,
    model: str = DECISIONS_MODEL,
    max_retries: int = 3,
    base_backoff_sec: float = 1.5,
) -> tuple[float, float]:
    """Call Gemini Decisions API (noul) to score P(primarily about obsolete product)."""
    excerpt = (post.get("_judge_excerpt") or "").strip()
    article_parts = [
        f"Title: {post.get('title', '')}",
        f"URL: {post.get('url', '')}",
        f"Tags: {', '.join(post.get('tags') or [])}",
        f"Summary: {post.get('summary', '')}",
    ]
    if excerpt:
        article_parts.append(f"Article excerpt:\n{excerpt}")
    article_input = "\n".join(article_parts)

    products_str = ", ".join(matched_products)
    body = json.dumps(
        {
            "model": model,
            "input": article_input,
            "questions": {
                DECISION_QUESTION_KEY: {
                    "type": "noul",
                    "instructions": DECISION_INSTRUCTIONS_TEMPLATE.format(products=products_str),
                    "criteria": {
                        "true_description": DECISION_TRUE_DESCRIPTION,
                        "false_description": DECISION_FALSE_DESCRIPTION,
                    },
                }
            },
        }
    ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    last_err: Exception | None = None
    raw_resp = ""
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw_resp = resp.read().decode("utf-8", errors="replace")
            break
        except urllib.error.HTTPError as err:
            last_err = err
            err_body = ""
            try:
                err_body = err.read().decode("utf-8", errors="replace")[:300]
            except OSError:
                pass
            if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                delay = base_backoff_sec * (2**attempt) + random.uniform(0.2, 0.8)
                print(
                    f"Decisions API HTTP {err.code} judging '{post.get('url')}'; retrying in {delay:.1f}s "
                    f"(attempt {attempt + 1}/{max_retries})...",
                    file=sys.stderr,
                )
                time.sleep(delay)
                continue
            raise RuntimeError(
                f"Decisions API HTTP {err.code} judging '{post.get('url')}': {err.reason} {err_body}"
            ) from err
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last_err = err
            if attempt < max_retries:
                delay = base_backoff_sec * (2**attempt) + random.uniform(0.2, 0.8)
                print(
                    f"Decisions API network error judging '{post.get('url')}' ({err}); "
                    f"retrying in {delay:.1f}s (attempt {attempt + 1}/{max_retries})...",
                    file=sys.stderr,
                )
                time.sleep(delay)
                continue
            raise RuntimeError(
                f"Decisions API network error judging '{post.get('url')}': {err}"
            ) from err
    else:
        raise RuntimeError(
            f"Decisions API failed judging '{post.get('url')}' after {max_retries + 1} attempts"
        ) from last_err

    try:
        decoded = json.loads(raw_resp)
        answer = decoded["answers"][DECISION_QUESTION_KEY]
        score = float(answer["noul"])
        confidence = float(answer["confidence"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as err:
        raise RuntimeError(
            f"Unexpected Decisions API response judging '{post.get('url')}': {err} | raw={raw_resp[:300]}"
        ) from err

    if math.isnan(score) or math.isinf(score) or not (0.0 <= score <= 1.0):
        raise RuntimeError(f"Invalid Decisions API noul score {score!r} for '{post.get('url')}'")
    if math.isnan(confidence) or math.isinf(confidence) or not (0.0 <= confidence <= 1.0):
        raise RuntimeError(f"Invalid Decisions API confidence {confidence!r} for '{post.get('url')}'")
    return score, confidence


def main() -> int:
    obsolete_patterns = load_obsolete_product_patterns()
    obsolete_hash = compute_obsolete_products_hash(obsolete_patterns)
    threshold = parse_decisions_threshold()
    decisions_endpoint = (
        os.environ.get("WEBRING_DECISIONS_ENDPOINT") or DEFAULT_DECISIONS_ENDPOINT
    ).strip() or DEFAULT_DECISIONS_ENDPOINT
    cache_entries = load_judge_cache()

    site_by_id = {s["id"]: s for s in SITES}
    all_posts: list[dict[str, Any]] = []

    fetchers = [
        (
            "glaforge",
            lambda: fetch_llms_txt_site(
                site_by_id["glaforge"],
                re.compile(r"^- \[(.+?)\]\((https://glaforge\.dev/posts/.+?\.md)\)", re.M),
                re.compile(r"/posts/(\d{4})/(\d{2})/(\d{2})/"),
            ),
        ),
        (
            "atamel",
            lambda: fetch_llms_txt_site(
                site_by_id["atamel"],
                re.compile(r"^- \[(.+?)\]\((https://atamel\.dev/posts/.+?\.md)\)", re.M),
                re.compile(r"/posts/(\d{4})/(\d{2})-(\d{2})_"),
            ),
        ),
        ("wietsevenema", lambda: fetch_wietsevenema(site_by_id["wietsevenema"])),
        ("tomgreenaway", lambda: fetch_tomgreenaway(site_by_id["tomgreenaway"])),
    ]

    for site_id, fn in fetchers:
        site_posts = fn()
        if not site_posts:
            raise RuntimeError(f"Fetcher for '{site_id}' returned zero posts")
        all_posts.extend(site_posts)

    # Deduplicate by canonical URL
    deduped = {p["url"]: p for p in all_posts}

    # Stage 1: candidate detection for obsolete product mentions
    candidates: list[tuple[dict[str, Any], list[str], str]] = []
    uncached_candidates: list[tuple[dict[str, Any], list[str], str]] = []
    passthrough_posts: list[dict[str, Any]] = []

    for post in sorted(deduped.values(), key=lambda p: (p["date"], p["url"]), reverse=True):
        matched = find_obsolete_mentions(post, obsolete_patterns)
        if not matched:
            passthrough_posts.append(post)
            continue
        fingerprint = compute_post_fingerprint(post, matched)
        candidates.append((post, matched, fingerprint))
        cached = cache_entries.get(post["url"])
        if not (
            isinstance(cached, dict)
            and cached.get("post_fingerprint") == fingerprint
            and cached.get("obsolete_products_hash") == obsolete_hash
            and cached.get("rubric_hash") == DECISION_RUBRIC_HASH
            and cached.get("model") == DECISIONS_MODEL
            and isinstance(cached.get("score"), (int, float))
            and isinstance(cached.get("confidence"), (int, float))
        ):
            uncached_candidates.append((post, matched, fingerprint))

    # Stage 2: Gemini Decisions API judge for uncached candidates (fail fast if API key missing)
    cache_dirty = False
    if uncached_candidates:
        api_key = get_gemini_api_key()
        if not api_key:
            sample_list = "\n".join(
                f"  - [{p['site_id']}] {p['title']} ({p['url']}) [matched: {', '.join(m)}]"
                for p, m, _ in uncached_candidates
            )
            raise RuntimeError(
                f"GEMINI_API_KEY (or GOOGLE_API_KEY) is required to call Gemini Decisions API "
                f"({DECISIONS_MODEL}) for {len(uncached_candidates)} uncached candidate webring "
                f"post(s) mentioning obsolete products:\n{sample_list}\n"
                "Set GEMINI_API_KEY and re-run `python3 scripts/webring.py`."
            )

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for post, matched, fingerprint in uncached_candidates:
            score, confidence = judge_obsolete_post(
                post,
                matched,
                api_key=api_key,
                endpoint=decisions_endpoint,
                model=DECISIONS_MODEL,
            )
            cache_entries[post["url"]] = {
                "post_fingerprint": fingerprint,
                "obsolete_products_hash": obsolete_hash,
                "rubric_hash": DECISION_RUBRIC_HASH,
                "matched_products": matched,
                "score": round(score, 4),
                "confidence": round(confidence, 4),
                "exclude": score >= threshold,
                "threshold": threshold,
                "judged_at": now_iso,
                "model": DECISIONS_MODEL,
            }
            cache_dirty = True

    if cache_dirty:
        save_judge_cache(cache_entries, obsolete_hash, threshold, DECISIONS_MODEL, DECISION_RUBRIC_HASH)

    # Apply Decisions API verdicts and print auditable decisions
    filtered_posts = list(passthrough_posts)
    excluded_count = 0
    kept_candidate_count = 0
    uncached_urls = {p["url"] for p, _, _ in uncached_candidates}

    if candidates:
        print(
            f"Gemini Decisions API ({DECISIONS_MODEL}, threshold={threshold:.2f}) "
            f"verdicts for {len(candidates)} candidate post(s):"
        )
        for post, matched, _ in candidates:
            verdict = cache_entries[post["url"]]
            score = float(verdict["score"])
            confidence = float(verdict["confidence"])
            exclude = score >= threshold
            source = "fresh" if post["url"] in uncached_urls else "cached"
            label = "EXCLUDE" if exclude else "KEEP"
            print(
                f"  [{label:7s}] ({source}) [{post['site_id']}] {post['title']} "
                f"— matched={', '.join(matched)} | P(obsolete)={score:.2f} confidence={confidence:.2f}"
            )
            if exclude:
                excluded_count += 1
            else:
                kept_candidate_count += 1
                filtered_posts.append(post)

    if not filtered_posts:
        raise RuntimeError("All fetched webring posts were excluded by the obsolete product judge")

    kept_counts: dict[str, int] = {s["id"]: 0 for s in SITES}
    for post in filtered_posts:
        kept_counts[post["site_id"]] = kept_counts.get(post["site_id"], 0) + 1

    sorted_posts = [
        {k: v for k, v in post.items() if not k.startswith("_")}
        for post in sorted(
            filtered_posts,
            key=lambda p: (p["date"], p["url"]),
            reverse=True,
        )
    ]

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sites": SITES,
        "posts": sorted_posts,
    }

    WEBRING_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    WEBRING_JSON_PATH.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    kept_parts = ", ".join(f"{sid}={cnt}" for sid, cnt in kept_counts.items())
    print(
        f"Webring obsolete-product judge summary: {len(candidates)} candidates "
        f"({excluded_count} excluded, {kept_candidate_count} kept)."
    )
    print(f"Wrote {len(sorted_posts)} webring posts to {WEBRING_JSON_PATH} ({kept_parts}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
