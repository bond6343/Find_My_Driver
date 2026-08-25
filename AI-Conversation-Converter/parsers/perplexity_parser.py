"""Parser for Perplexity JSON exports (flat conversation structure, similar to Grok)."""
import json
import os

from .base_parser import BaseParser

ROLE_ALIASES = {
    "user": "user",
    "human": "user",
    "assistant": "assistant",
    "perplexity": "assistant",
    "bot": "assistant",
    "system": "system",
}


def _message_text(message: dict) -> str:
    for key in ("content", "text", "answer", "query", "message"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _find_conversation_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("conversations", "threads", "data", "items", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


class PerplexityParser(BaseParser):
    platform_label = "Perplexity"
    platform_tag = "perplexity-chat"
    platform_key = "perplexity"

    def sniff(self, filepath: str, peek: bytes) -> bool:
        filename = os.path.basename(filepath).lower()
        if "perplexity" in filename:
            return True
        return b'"perplexity"' in peek.lower()

    def parse(self, filepath: str) -> list[dict]:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        entries = _find_conversation_list(data)
        conversations = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            raw_messages = entry.get("messages") or entry.get("turns")
            if not isinstance(raw_messages, list):
                continue

            messages = []
            for raw in raw_messages:
                if not isinstance(raw, dict):
                    continue
                role = ROLE_ALIASES.get(str(raw.get("role", "")).lower(), "user")
                text = _message_text(raw)
                if not text:
                    continue
                messages.append({
                    "role": role,
                    "text": text,
                    "create_time": raw.get("create_time") or raw.get("created_at") or raw.get("timestamp"),
                })

            if not messages:
                continue

            conversations.append({
                "id": entry.get("id") or entry.get("thread_id") or "",
                "title": entry.get("title") or entry.get("subject") or "Untitled Conversation",
                "created_at": entry.get("created_at") or entry.get("create_time"),
                "messages": messages,
            })

        return conversations
