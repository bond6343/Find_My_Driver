"""Parser for Gemini exports: a Google Takeout ZIP containing 'Gemini Apps' (or 'Bard')
activity, as either JSON or an HTML activity log.

Google Takeout's HTML activity format is not a stable, documented schema and changes
over time, so this parser is intentionally best-effort: each activity entry in the log
becomes one conversation (the prompt as the "user" message, and the reply -- when the
export includes one -- as the "assistant" message). It also supports the case where the
Takeout data happens to contain structured JSON conversations, using the same flat
{title, messages: [{role, content}]} shape the other flat-JSON parsers accept.
"""
import json
import re
import zipfile
from html.parser import HTMLParser

from .base_parser import BaseParser

BLOCK_TAGS = {"div", "br", "p", "li"}
GEMINI_PATH_HINT = re.compile(r"(gemini|bard)", re.IGNORECASE)
DATE_HINT = re.compile(
    r"[A-Z][a-z]{2} \d{1,2}, \d{4},? \d{1,2}:\d{2}:\d{2}\s?[AP]M [A-Z]{2,5}"
)
# Takeout prefixes each activity entry with a lead-in verb block ("Asked Gemini",
# "Prompted Gemini with", "Chatted with Gemini", ...) before the actual prompt text.
# Matched only as a *whole* short block so real prompt text that merely mentions
# these words isn't discarded.
BOILERPLATE_LEADIN = re.compile(
    r"^(asked|prompted|chatted with|used|visited)\s+(gemini|bard)(\s+with)?\.?$",
    re.IGNORECASE,
)


class _ActivityTextExtractor(HTMLParser):
    """Strips tags from a Takeout activity HTML fragment into newline-separated blocks."""

    def __init__(self):
        super().__init__()
        self._chunks = []
        self._current = []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCK_TAGS and self._current:
            self._flush()

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        text = data.strip()
        if text:
            self._current.append(text)

    def _flush(self):
        if self._current:
            self._chunks.append(" ".join(self._current))
            self._current = []

    def get_blocks(self):
        self._flush()
        return [c for c in self._chunks if c]


def _split_activity_entries(html_text: str) -> list[str]:
    """Split a full Takeout MyActivity.html document into per-entry fragments using the
    'outer-cell' container Takeout wraps each activity record in."""
    entries = re.split(r'(?=<div class="outer-cell)', html_text)
    return [e for e in entries if "outer-cell" in e or len(entries) == 1]


def _parse_html_activity(html_text: str) -> list[dict]:
    conversations = []
    for index, entry_html in enumerate(_split_activity_entries(html_text)):
        extractor = _ActivityTextExtractor()
        try:
            extractor.feed(entry_html)
        except Exception:
            continue
        blocks = extractor.get_blocks()
        if not blocks:
            continue

        timestamp = None
        content_blocks = []
        for block in blocks:
            match = DATE_HINT.search(block)
            if match:
                timestamp = match.group(0)
                block = (block[:match.start()] + block[match.end():]).strip()
            if block and not BOILERPLATE_LEADIN.match(block):
                content_blocks.append(block)

        if not content_blocks:
            continue

        prompt = content_blocks[0]
        title = prompt[:80] if prompt else f"Gemini Conversation {index + 1}"
        messages = [{"role": "user", "text": prompt, "create_time": None}]
        if len(content_blocks) > 1:
            reply = " ".join(content_blocks[1:])
            messages.append({"role": "assistant", "text": reply, "create_time": None})

        conversations.append({
            "id": f"gemini-activity-{index}",
            "title": title,
            "created_at": timestamp,
            "messages": messages,
        })
    return conversations


def _parse_json_conversations(data) -> list[dict]:
    entries = data if isinstance(data, list) else data.get("conversations", []) if isinstance(data, dict) else []
    conversations = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        raw_messages = entry.get("messages")
        if not isinstance(raw_messages, list):
            continue
        messages = []
        for raw in raw_messages:
            if not isinstance(raw, dict):
                continue
            role = str(raw.get("role", "user")).lower()
            role = "assistant" if role in ("assistant", "gemini", "bard", "model") else "user" if role in ("user", "human") else "system"
            text = raw.get("text") or raw.get("content") or ""
            if isinstance(text, str) and text.strip():
                messages.append({"role": role, "text": text.strip(), "create_time": raw.get("create_time")})
        if messages:
            conversations.append({
                "id": entry.get("id", ""),
                "title": entry.get("title") or "Untitled Conversation",
                "created_at": entry.get("created_at"),
                "messages": messages,
            })
    return conversations


class GeminiParser(BaseParser):
    platform_label = "Gemini"
    platform_tag = "gemini-chat"
    platform_key = "gemini"

    def sniff(self, filepath: str, peek: bytes) -> bool:
        if not filepath.lower().endswith(".zip"):
            return False
        if not peek.startswith(b"PK"):
            return False
        try:
            with zipfile.ZipFile(filepath) as zf:
                return any(GEMINI_PATH_HINT.search(name) for name in zf.namelist())
        except zipfile.BadZipFile:
            return False

    def parse(self, filepath: str) -> list[dict]:
        conversations = []
        with zipfile.ZipFile(filepath) as zf:
            relevant = [n for n in zf.namelist() if GEMINI_PATH_HINT.search(n)]
            for name in relevant:
                if name.endswith("/"):
                    continue
                try:
                    raw_bytes = zf.read(name)
                except (KeyError, zipfile.BadZipFile):
                    continue

                if name.lower().endswith(".json"):
                    try:
                        data = json.loads(raw_bytes.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    conversations.extend(_parse_json_conversations(data))
                elif name.lower().endswith((".html", ".htm")):
                    try:
                        html_text = raw_bytes.decode("utf-8")
                    except UnicodeDecodeError:
                        html_text = raw_bytes.decode("utf-8", errors="ignore")
                    conversations.extend(_parse_html_activity(html_text))

        return conversations
