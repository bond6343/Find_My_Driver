"""Parser for ChatGPT's conversations.json export (nested 'mapping' tree)."""
import json
import os

from .base_parser import BaseParser


def _extract_text(content) -> str:
    """Pull plain text out of a ChatGPT message 'content' object, skipping non-string
    parts (image references, tool-call payloads, etc.)."""
    if not content:
        return ""
    parts = content.get("parts")
    if isinstance(parts, list):
        return "\n".join(p for p in parts if isinstance(p, str)).strip()
    text = content.get("text")
    if isinstance(text, str):
        return text.strip()
    return ""


def extract_messages(mapping: dict, root_id: str, current_node: str | None) -> list[dict]:
    """Walk a ChatGPT mapping tree and return an ordered list of {role, text, create_time}.

    If `current_node` is present, the path from root to that node is used (this matches
    exactly what the ChatGPT UI shows, including only the "kept" side of any edited
    branches). Otherwise the tree is walked greedily, following the most-recently-created
    child at each step.
    """
    ordered_nodes = []

    if current_node and current_node in mapping:
        node_id = current_node
        chain = []
        seen = set()
        while node_id is not None and node_id not in seen:
            seen.add(node_id)
            chain.append(node_id)
            node_id = mapping.get(node_id, {}).get("parent")
        ordered_nodes = list(reversed(chain))
    else:
        node_id = root_id
        seen = set()
        while node_id is not None and node_id not in seen:
            seen.add(node_id)
            ordered_nodes.append(node_id)
            children = mapping.get(node_id, {}).get("children") or []
            if not children:
                break

            def child_sort_key(cid):
                msg = mapping.get(cid, {}).get("message") or {}
                return msg.get("create_time") or 0

            children_sorted = sorted(children, key=child_sort_key)
            node_id = children_sorted[-1]

    messages = []
    for node_id in ordered_nodes:
        node = mapping.get(node_id) or {}
        message = node.get("message")
        if not message:
            continue
        author = message.get("author") or {}
        role = author.get("role")
        if role not in ("user", "assistant"):
            continue
        text = _extract_text(message.get("content"))
        if not text:
            continue
        messages.append({
            "role": role,
            "text": text,
            "create_time": message.get("create_time"),
        })
    return messages


class ChatGPTParser(BaseParser):
    platform_label = "ChatGPT"
    platform_tag = "chatgpt-chat"
    platform_key = "chatgpt"

    def sniff(self, filepath: str, peek: bytes) -> bool:
        filename = os.path.basename(filepath).lower()
        if filename.startswith("conversations") and filename.endswith(".json"):
            return True
        return b'"mapping"' in peek

    def parse(self, filepath: str) -> list[dict]:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list):
            return []

        conversations = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            mapping = entry.get("mapping")
            if not isinstance(mapping, dict) or not mapping:
                continue

            root_id = None
            for node_id, node in mapping.items():
                if isinstance(node, dict) and node.get("parent") is None:
                    root_id = node_id
                    break
            if root_id is None:
                continue

            messages = extract_messages(mapping, root_id, entry.get("current_node"))
            if not messages:
                continue

            conversations.append({
                "id": entry.get("conversation_id") or entry.get("id") or "",
                "title": entry.get("title") or "Untitled Conversation",
                "created_at": entry.get("create_time"),
                "messages": messages,
            })

        return conversations
