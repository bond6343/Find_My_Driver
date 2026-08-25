"""Shared helpers: filename sanitizing, date formatting, markdown rendering."""
import re
from datetime import datetime, timezone

INVALID_FILENAME_CHARS = r'<>:"/\\|?*'
MAX_TITLE_LENGTH = 80


def sanitize_filename(title: str) -> str:
    """Strip characters that are illegal in Windows filenames and trim whitespace."""
    if not title:
        title = "Untitled Conversation"
    cleaned = re.sub(f"[{re.escape(INVALID_FILENAME_CHARS)}]", "", title)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = cleaned.rstrip(" .")
    if not cleaned:
        cleaned = "Untitled Conversation"
    if len(cleaned) > MAX_TITLE_LENGTH:
        cleaned = cleaned[:MAX_TITLE_LENGTH].rstrip()
    return cleaned


def parse_timestamp(value) -> datetime:
    """Best-effort conversion of a platform timestamp (unix seconds/ms or ISO string) to a UTC datetime."""
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 10 ** 12:  # milliseconds
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (ValueError, OSError, OverflowError):
            return datetime.now(timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return datetime.now(timezone.utc)
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            try:
                return datetime.fromtimestamp(float(value), tz=timezone.utc)
            except (ValueError, OSError, OverflowError):
                return datetime.now(timezone.utc)
    return datetime.now(timezone.utc)


def format_date(dt: datetime, date_format: str = "%Y-%m-%d") -> str:
    return dt.strftime(date_format)


def unique_filepath(directory, base_name: str, extension: str = ".md"):
    """Return a Path in `directory` for base_name+extension, appending (2), (3)... on collision."""
    from pathlib import Path

    directory = Path(directory)
    candidate = directory / f"{base_name}{extension}"
    if not candidate.exists():
        return candidate
    counter = 2
    while True:
        candidate = directory / f"{base_name} ({counter}){extension}"
        if not candidate.exists():
            return candidate
        counter += 1


def yaml_escape(value: str) -> str:
    """Escape a string for safe use inside a double-quoted YAML scalar."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def render_markdown(conversation: dict, platform_label: str, platform_tag: str, date_format: str) -> str:
    """Render a single conversation dict into full Obsidian-flavored markdown text."""
    title = conversation.get("title") or "Untitled Conversation"
    created = conversation.get("created_at")
    dt = created if isinstance(created, datetime) else parse_timestamp(created)
    date_str = format_date(dt, date_format)
    conv_id = conversation.get("id", "")

    lines = [
        "---",
        f'title: "{yaml_escape(title)}"',
        f"date: {date_str}",
        f"source: {platform_label}",
        f"conversation_id: {conv_id}",
        f"tags: [{platform_tag}]",
        "---",
        "",
        f"# {title}",
        "",
    ]

    role_labels = {
        "user": "You",
        "assistant": platform_label,
        "system": "System",
    }

    for message in conversation.get("messages", []):
        role = message.get("role", "user")
        label = role_labels.get(role, role.capitalize() if role else "Unknown")
        text = (message.get("text") or "").strip()
        if not text:
            continue
        lines.append(f"**{label}**:")
        lines.append("")
        lines.append(text)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
