"""Parser for Microsoft Copilot JSON exports (flat conversation/turn structure)."""
import json
import os

from .base_parser import BaseParser

ROLE_ALIASES = {
    "user": "user",
    "human": "user",
    "1": "user",
    "bot": "assistant",
    "assistant": "assistant",
    "copilot": "assistant",
    "2": "assistant",
    "system": "system",
}


def _message_text(message: dict) -> str:
    for key in ("text", "content", "message"):
        value = message.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _find_conversation_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("conversations", "chats", "data", "items"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def _find_message_list(entry: dict):
    for key in ("messages", "turns", "exchanges"):
        value = entry.get(key)
        if isinstance(value, list):
            return value
    return []


class CopilotParser(BaseParser):
    platform_label = "Copilot"
    platform_tag = "copilot-chat"
    platform_key = "copilot"

    def sniff(self, filepath: str, peek: bytes) -> bool:
        filename = os.path.basename(filepath).lower()
        if "copilot" in filename:
            return True
        return b'"copilot"' in peek.lower()

    def parse(self, filepath: str) -> list[dict]:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        entries = _find_conversation_list(data)
        conversations = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            raw_messages = _find_message_list(entry)
            if not raw_messages:
                continue

            messages = []
            for raw in raw_messages:
                if not isinstance(raw, dict):
                    continue
                role_raw = raw.get("author") or raw.get("role") or raw.get("from") or ""
                role = ROLE_ALIASES.get(str(role_raw).lower(), "user")
                text = _message_text(raw)
                if not text:
                    continue
                messages.append({
                    "role": role,
                    "text": text,
                    "create_time": raw.get("create_time") or raw.get("timestamp") or raw.get("createdAt"),
                })

            if not messages:
                continue

            conversations.append({
                "id": entry.get("id") or entry.get("conversationId") or "",
                "title": entry.get("title") or entry.get("name") or "Untitled Conversation",
                "created_at": entry.get("createdAt") or entry.get("created_at"),
                "messages": messages,
            })

        return conversations
