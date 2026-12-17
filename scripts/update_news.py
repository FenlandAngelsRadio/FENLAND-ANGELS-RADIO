#!/usr/bin/env python3

import os
import re
import json
import html
import hashlib
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

from urllib.parse import urljoin, urlparse

from datetime import datetime, timezone
from html.parser import HTMLParser
from email.utils import parsedate_to_datetime


BASE_URL = "https://fenlandangelsradio.github.io/FENLAND-ANGELS-RADIO"
MODEL = "gemini-3.1-flash-lite"
MAX_NEW_STORIES_PER_RUN = 8
MAX_IMAGE_BACKFILL_PER_RUN = 6

SOURCES = [
    {
        "name": "Lynn News",
        "feed": "https://www.lynnnews.co.uk/_api/rss/lynn_news_news_feed.xml",
    },
    {
        "name": "Fenland Citizen",
        "feed": "https://www.fenlandcitizen.co.uk/_api/rss/fenland_citizen_news_feed.xml",
    },
    {
        "name": "March Chatteris Whittlesey News",
        "feed": "https://news.google.com/rss/search?q=March+OR+Chatteris+OR+Whittlesey+Cambridgeshire&hl=en-GB&gl=GB&ceid=GB:en",
    },
    {
        "name": "Spalding South Holland News",
        "feed": "https://news.google.com/rss/search?q=Spalding+OR+Holbeach+OR+Long+Sutton+Lincolnshire&hl=en-GB&gl=GB&ceid=GB:en",
    },
    {
        "name": "Ely East Cambridgeshire News",
        "feed": "https://news.google.com/rss/search?q=Ely+OR+Littleport+OR+East+Cambridgeshire&hl=en-GB&gl=GB&ceid=GB:en",
    },
    {
        "name": "Peterborough Fenland Edge News",
        "feed": "https://news.google.com/rss/search?q=Peterborough+OR+Eye+OR+Thorney+OR+Whittlesey&hl=en-GB&gl=GB&ceid=GB:en",
    },
]

USER_AGENT = (
    "FenlandAngelsRadio-Newsroom/1.0 "
    "(+https://fenlandangelsradio.github.io/FENLAND-ANGELS-RADIO/)"
)


class ArticleTextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.parts = []
        self.image_url = ""
        self.canonical_url = ""
        self.links = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)

        if tag == "meta":
            meta_name = (
                attrs.get("property", "")
                or attrs.get("name", "")
            ).lower()

            content = attrs.get("content", "").strip()

            if (
                meta_name in {
                    "og:image",
                    "og:image:url",
                    "twitter:image",
                    "twitter:image:src",
                }
                and content
                and not self.image_url
            ):
                self.image_url = content

            if (
                meta_name == "og:url"
                and content
                and not self.canonical_url
            ):
                self.canonical_url = content

        if tag == "link":
            rel = attrs.get("rel", "").lower()
            href = attrs.get("href", "").strip()

            if (
                "canonical" in rel
                and href
                and not self.canonical_url
            ):
                self.canonical_url = href

        if tag == "a":
            href = attrs.get("href", "").strip()

            if href:
                self.links.append(href)

        if tag in {
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "form",
            "svg",
        }:
            self.skip += 1

    def handle_endtag(self, tag):
        if (
            tag.lower()
            in {
                "script",
                "style",
                "nav",
                "footer",
                "header",
                "form",
                "svg",
            }
            and self.skip
        ):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            text = re.sub(r"\s+", " ", data).strip()

            if len(text) > 35:
                self.parts.append(text)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = dict(attrs)

        if tag == "meta":
            meta_name = (
                attrs.get("property", "")
                or attrs.get("name", "")
            ).lower()

            content = attrs.get("content", "").strip()

            if (
                meta_name in {
                    "og:image",
                    "og:image:url",
                    "twitter:image",
                    "twitter:image:src",
                }
                and content
                and not self.image_url
            ):
                self.image_url = content

        if tag in {
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "form",
            "svg",
        }:
            self.skip += 1

    def handle_endtag(self, tag):
        if (
            tag.lower()
            in {
                "script",
                "style",
                "nav",
                "footer",
                "header",
                "form",
                "svg",
            }
            and self.skip
        ):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            text = re.sub(r"\s+", " ", data).strip()

            if len(text) > 35:
                self.parts.append(text)


def fetch_bytes(url, timeout=25):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT},
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def fetch_text(url, timeout=25):
    return fetch_bytes(url, timeout).decode(
        "utf-8",
        errors="replace",
    )


def fetch_text_with_final_url(url, timeout=25):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT},
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        return (
            response.read().decode(
                "utf-8",
                errors="replace",
            ),
            response.geturl(),
        )


def clean_html(value):
    return re.sub(
        r"\s+",
        " ",
        re.sub(
            r"<[^>]+>",
            " ",
            html.unescape(value or ""),
        ),
    ).strip()


def child_text(node, names):
    for child in list(node):
        tag = child.tag.split("}")[-1].lower()

        if tag in names and child.text:
            return child.text.strip()

    return ""


def item_link(node):
    for child in list(node):
        if child.tag.split("}")[-1].lower() == "link":
            if child.text and child.text.strip():
                return child.text.strip()

            if child.attrib.get("href"):
                return child.attrib["href"].strip()

    return ""


def is_blocked_image_url(url):
    image_lower = (url or "").lower()

    blocked_image_parts = [
        "news.google.com",
        "gstatic.com",
        "googleusercontent.com",
        "google.com/images",
        "google-news",
        "googlenews",
    ]

    return any(
        blocked in image_lower
        for blocked in blocked_image_parts
    )


def item_image(node):
    for child in node.iter():
        tag = child.tag.split("}")[-1].lower()

        if tag in {
            "thumbnail",
            "content",
            "enclosure",
            "image",
        }:
            candidate = (
                child.attrib.get("url", "")
                or child.attrib.get("href", "")
                or (child.text or "")
            ).strip()

            media_type = child.attrib.get("type", "").lower()

            if (
                candidate.startswith(("http://", "https://"))
                and (
                    not media_type
                    or media_type.startswith("image/")
                    or tag in {"thumbnail", "image"}
                )
                and not is_blocked_image_url(candidate)
            ):
                return candidate

    return ""


def parse_feed(source):
    root = ET.fromstring(fetch_bytes(source["feed"]))
    items = []

    for node in root.iter():
        if node.tag.split("}")[-1].lower() not in {
            "item",
            "entry",
        }:
            continue

        title = clean_html(
            child_text(
                node,
                {"title"},
            )
        )

        link = item_link(node)

        description = clean_html(
            child_text(
                node,
                {
                    "description",
                    "summary",
                    "content",
                    "encoded",
                },
            )
        )

        guid = (
            child_text(
                node,
                {"guid", "id"},
            )
            or link
            or title
        )

        date_text = child_text(
            node,
            {
                "pubdate",
                "published",
                "updated",
                "date",
            },
        )

        published = ""

        if date_text:
            try:
                published = (
                    parsedate_to_datetime(date_text)
                    .astimezone(timezone.utc)
                    .isoformat()
                )
            except Exception:
                published = date_text

        if title and link:
            items.append(
                {
                    "source": source["name"],
                    "title": title,
                    "link": link,
                    "description": description,
                    "guid": guid,
                    "published": published,
                    "image_url": item_image(node),
                }
            )

    return items

def is_google_news_url(url):
    try:
        host = urlparse(url).netloc.lower()

        return (
            host == "news.google.com"
            or host.endswith(".news.google.com")
        )
    except Exception:
        return False


def is_external_publisher_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            return False

        host = parsed.netloc.lower()

        blocked_hosts = (
            "google.com",
            "google.co.uk",
            "news.google.com",
            "gstatic.com",
            "googleusercontent.com",
            "youtube.com",
            "facebook.com",
            "twitter.com",
            "x.com",
        )

        return not any(
            host == blocked
            or host.endswith("." + blocked)
            for blocked in blocked_hosts
        )

    except Exception:
        return False


def find_publisher_url(parser, base_url):
    candidates = []

    if parser.canonical_url:
        candidates.append(
            urljoin(
                base_url,
                parser.canonical_url,
            )
        )

    for link in parser.links:
        candidates.append(
            urljoin(
                base_url,
                link,
            )
        )

    for candidate in candidates:
        if is_external_publisher_url(candidate):
            return candidate

    return ""
    
def article_details(url):
    try:
        page_html, final_url = fetch_text_with_final_url(url)

        parser = ArticleTextParser()
        parser.feed(page_html)

        if is_google_news_url(final_url):
            publisher_url = find_publisher_url(
                parser,
                final_url,
            )

            if publisher_url:
                try:
                    page_html, final_url = fetch_text_with_final_url(
                        publisher_url
                    )

                    parser = ArticleTextParser()
                    parser.feed(page_html)

                except Exception as error:
                    print(
                        f"Publisher page lookup failed: "
                        f"{error}"
                    )

        article_text = re.sub(
            r"\s+",
            " ",
            " ".join(parser.parts),
        ).strip()[:10000]

        image_url = parser.image_url.strip()

        if image_url:
            image_url = urljoin(
                final_url,
                image_url,
            )

            if is_blocked_image_url(image_url):
                image_url = ""

        return article_text, image_url

    except Exception:
        return "", ""
        
def story_key(item):
    raw = item["source"] + "|" + item["guid"]

    return hashlib.sha256(
        raw.encode()
    ).hexdigest()[:24]


def load_json(path, fallback):
    try:
        with open(
            path,
            encoding="utf-8",
        ) as file:
            return json.load(file)

    except Exception:
        return fallback


def gemini_rewrite(item, article_text, api_key):
    evidence = (
        article_text
        if len(article_text) >= 200
        else item.get("description", "")
    )

    prompt = f"""
You are the automated local-news desk for
Fenland Angels Radio — The Sound of the Fens.

Write a factual local radio news brief using ONLY
the evidence supplied below.

RULES:

- Do not copy sentences from the source.
- Do not invent facts.
- Do not infer unsupported facts.
- Preserve names, places, dates, numbers and outcomes
  only when supported by the evidence.
- Use neutral UK radio-news style.
- Do not sensationalise.
- Do not claim Fenland Angels Radio witnessed,
  investigated, confirmed or exclusively discovered
  the story.
- Make the story easy to read aloud on radio.
- Focus on information useful to people living
  across the Fens.
- If the evidence is too thin or unclear,
  return exactly:

SKIP

Output plain text exactly as:

HEADLINE: <headline, maximum 90 characters>

BRIEF: <70-130 words, 1-2 short paragraphs>

Source publication:
{item['source']}

Original headline:
{item['title']}

Original URL:
{item['link']}

Evidence:
{evidence[:10000]}
"""

    endpoint = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{MODEL}:generateContent"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt,
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 400,
            "thinkingConfig": {
                "thinkingBudget": 0,
            },
        },
    }

    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )

    with urllib.request.urlopen(
        request,
        timeout=45,
    ) as response:
        result = json.loads(
            response.read().decode()
        )

    text = (
        result["candidates"][0]["content"]["parts"][0]["text"]
        .strip()
    )

    if text == "SKIP":
        return None

    headline_match = re.search(
        r"HEADLINE:\s*(.+)",
        text,
    )

    brief_match = re.search(
        r"BRIEF:\s*(.+)",
        text,
        re.S,
    )

    if headline_match and brief_match:
        return (
            headline_match.group(1).strip(),
            brief_match.group(1).strip(),
        )

    return None


def rss_escape(value):
    return html.escape(
        value or "",
        quote=False,
    )


def retain_news_archive(stories, now=None):
    now = now or datetime.now(timezone.utc)
    retained = []
    for story in stories:
        try:
            published = datetime.fromisoformat(str(story.get("published", "")).replace("Z", "+00:00"))
            if published.tzinfo is not None and 0 <= (now - published).total_seconds() < 30 * 86400:
                retained.append(story)
        except (ValueError, TypeError):
            continue
    return retained


def select_current_news(stories, now=None):
    now = now or datetime.now(timezone.utc)
    candidates = []
    for story in stories:
        try:
            published = datetime.fromisoformat(str(story.get("published", "")).replace("Z", "+00:00"))
            if published.tzinfo is None:
                continue
            age = (now - published).total_seconds() / 3600
            if 0 <= age <= 48:
                candidates.append((published, age, story))
        except (ValueError, TypeError):
            continue
    candidates.sort(key=lambda item: item[0], reverse=True)
    recent = [item[2] for item in candidates if item[1] <= 24]
    return recent or [item[2] for item in candidates]


def build_rss(stories):
    now = datetime.now(timezone.utc)

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        '<channel>',
        '<title>Fenland Angels Radio Local News</title>',
        f'<link>{BASE_URL}/news.html</link>',
        (
            '<description>'
            'Local news briefs from Fenland Angels Radio '
            '— The Sound of the Fens.'
            '</description>'
        ),
        '<language>en-gb</language>',
        (
            f'<lastBuildDate>'
            f'{now.strftime("%a, %d %b %Y %H:%M:%S +0000")}'
            f'</lastBuildDate>'
        ),
    ]

    for story in select_current_news(stories, now)[:30]:
        facebook_text = (
            "📰 FENLAND ANGELS RADIO | LOCAL NEWS\n\n"
            f"{story['headline']}\n\n"
            f"{story['brief']}\n\n"
            f"🔗 More details: {story['original_url']}\n\n"
            "Fenland Angels Radio — The Sound of the Fens\n\n"
            "#FenlandAngelsRadio "
            "#TheSoundOfTheFens "
            "#LocalNews "
            "#Fenland"
        )

        safe_facebook_text = facebook_text.replace(
            "]]>",
            "]]>&gt;",
        )

        parts += [
            "<item>",
            f'<title>{rss_escape(story["headline"])}</title>',
            f'<link>{rss_escape(story["original_url"])}</link>',
            (
                '<guid isPermaLink="false">'
                f'{rss_escape(story["id"])}'
                '</guid>'
            ),
            f'<pubDate>{story["rss_date"]}</pubDate>',
            (
                '<description><![CDATA['
                f'{safe_facebook_text}'
                ']]></description>'
            ),
            "</item>",
        ]

    parts += [
        "</channel>",
        "</rss>",
    ]

    return "\n".join(parts) + "\n"


def main():
    api_key = os.environ.get(
        "GEMINI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY is not available."
        )

    state = load_json(
        "news-state.json",
        {
            "processed": [],
        },
    )

    processed = set(
        state.get(
            "processed",
            [],
        )
    )

    existing = load_json(
        "news-data.json",
        {
            "stories": [],
        },
    )

    stories = existing.get(
        "stories",
        [],
    )

    stories = retain_news_archive(stories)

    candidates = []

    for source in SOURCES:
        try:
            source_items = parse_feed(source)
            candidates.extend(source_items)

            print(
                f"{source['name']}: "
                f"{len(source_items)} feed items found."
            )

        except Exception as error:
            print(
                f"Feed error for "
                f"{source['name']}: "
                f"{error}"
            )

    new_items = []

    for item in candidates:
        key = story_key(item)

        if key not in processed:
            item["_key"] = key
            new_items.append(item)

    # Apply freshness at import time, not by deleting the published archive.
    # Reject missing/future dates and never import reports older than 48 hours.
    new_items = select_current_news(new_items)

    by_source = {}

    for item in new_items:
        by_source.setdefault(
            item["source"],
            [],
        ).append(item)

    selected_items = []

    while len(selected_items) < MAX_NEW_STORIES_PER_RUN:
        added_any = False

        for source in SOURCES:
            source_name = source["name"]

            source_queue = by_source.get(
                source_name,
                [],
            )

            if source_queue:
                selected_items.append(
                    source_queue.pop(0)
                )

                added_any = True

                if len(selected_items) >= MAX_NEW_STORIES_PER_RUN:
                    break

        if not added_any:
            break

    for item in selected_items:
        print(
            f"Processing: "
            f"{item['source']} | "
            f"{item['title']}"
        )

        try:
            article_text, article_image = article_details(
                item["link"]
            )

            rewritten = gemini_rewrite(
                item,
                article_text,
                api_key,
            )

            processed.add(
                item["_key"]
            )

            if not rewritten:
                print(
                    "Skipped by editorial filter."
                )
                continue

            headline, brief = rewritten

            now = datetime.now(
                timezone.utc
            )

            stories.insert(
                0,
                {
                    "id": (
                        "fenland-news-"
                        + item["_key"]
                    ),
                    "headline": headline,
                    "brief": brief,
                    "original_url": item["link"],
                    "source": item["source"],
                    "image_url": (
                        article_image
                        or (
                            ""
                            if is_blocked_image_url(
                                item.get("image_url", "")
                            )
                            else item.get("image_url", "")
                        )
                    ),
                    "published": item.get(
                        "published",
                        "",
                    ),
                    "generated_at": now.isoformat(),
                    "rss_date": now.strftime(
                        "%a, %d %b %Y %H:%M:%S +0000"
                    ),
                },
            )

        except Exception as error:
            print(
                f"Error processing story: "
                f"{error}"
            )

    image_backfills = 0

    for story in stories:
        existing_image = story.get(
            "image_url",
            "",
        ).strip()

        if (
            existing_image
            and is_blocked_image_url(existing_image)
        ):
            story["image_url"] = ""
            existing_image = ""

        if image_backfills >= MAX_IMAGE_BACKFILL_PER_RUN:
            continue

        if existing_image:
            continue

        original_url = story.get(
            "original_url",
            "",
        ).strip()

        if not original_url:
            continue

        try:
            _, image_url = article_details(original_url)

            if image_url:
                story["image_url"] = image_url
                image_backfills += 1

                print(
                    f"Added image for: "
                    f"{story.get('headline', 'story')}"
                )

        except Exception as error:
            print(
                f"Image lookup failed for "
                f"{story.get('headline', 'story')}: "
                f"{error}"
            )

    stories = retain_news_archive(stories)

    with open(
        "news-data.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                "updated_at": (
                    datetime.now(
                        timezone.utc
                    ).isoformat()
                ),
                "stories": stories,
            },
            file,
            ensure_ascii=False,
            indent=2,
        )

    with open(
        "news-state.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            {
                "processed": list(
                    processed
                )[-1000:]
            },
            file,
            indent=2,
        )

    with open(
        "news.xml",
        "w",
        encoding="utf-8",
    ) as file:
        file.write(
            build_rss(stories)
        )

    print(
        f"Newsroom complete. "
        f"Stored {len(stories)} stories."
    )


if __name__ == "__main__":
    main()
