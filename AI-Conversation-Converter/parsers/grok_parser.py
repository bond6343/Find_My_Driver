"""Parser for Grok's (xAI) prod-grok-backend.json export (flat conversation array)."""
import json
import os

from .base_parser import BaseParser

ROLE_ALIASES = {
    "user": "user",
    "human": "user",
    "you": "user",
    "assistant": "assistant",
    "grok": "assistant",
    "bot": "assistant",
    "model": "assistant",
    "system": "system",
}


def _message_text(message: dict) -> str:
    for key in ("content", "text", "message", "response"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            for subkey in ("text", "content"):
                sub = value.get(subkey)
                if isinstance(sub, str) and sub.strip():
                    return sub.strip()
    return ""


def _find_conversation_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("conversations", "data", "items", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


class GrokParser(BaseParser):
    platform_label = "Grok"
    platform_tag = "grok-chat"
    platform_key = "grok"

    def sniff(self, filepath: str, peek: bytes) -> bool:
        filename = os.path.basename(filepath).lower()
        if filename == "prod-grok-backend.json" or "grok" in filename:
            return True
        return b'"grok"' in peek.lower()

    def parse(self, filepath: str) -> list[dict]:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        entries = _find_conversation_list(data)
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
                "id": entry.get("conversation_id") or entry.get("id") or "",
                "title": entry.get("title") or entry.get("subject") or "Untitled Conversation",
                "created_at": entry.get("created_at") or entry.get("create_time"),
                "messages": messages,
            })

        return conversations
