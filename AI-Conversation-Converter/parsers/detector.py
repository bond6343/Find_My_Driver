"""Auto-detects which platform an exported file came from, per the brief's priority order:

1. Exact/near filename matches (prod-grok-backend.json, conversations*.json, *perplexity*, *copilot*)
2. Structural signals (Takeout zip layout, ChatGPT's 'mapping' tree)
3. Generic fallback: a flat 'messages' array with no strong hint defaults to Grok, since
   Grok and Perplexity share the same shape and Grok is xAI's more common single-file export.
"""
import json
import os

from .chatgpt_parser import ChatGPTParser
from .copilot_parser import CopilotParser
from .gemini_parser import GeminiParser
from .grok_parser import GrokParser
from .perplexity_parser import PerplexityParser

PEEK_BYTES = 65536

_CHATGPT = ChatGPTParser()
_GROK = GrokParser()
_GEMINI = GeminiParser()
_PERPLEXITY = PerplexityParser()
_COPILOT = CopilotParser()

# Order matters: most specific/reliable checks first.
_ORDERED_PARSERS = [_GEMINI, _CHATGPT, _GROK, _PERPLEXITY, _COPILOT]


def _read_peek(filepath: str) -> bytes:
    try:
        with open(filepath, "rb") as f:
            return f.read(PEEK_BYTES)
    except OSError:
        return b""


def detect_platform(filepath: str):
    """Return the matching parser instance for `filepath`, or None if no platform could
    be confidently identified."""
    filename = os.path.basename(filepath).lower()

    if filename.lower().endswith(".zip"):
        peek = _read_peek(filepath)
        return _GEMINI if _GEMINI.sniff(filepath, peek) else None

    if not filename.endswith(".json"):
        return None

    peek = _read_peek(filepath)

    for parser in _ORDERED_PARSERS:
        try:
            if parser.sniff(filepath, peek):
                return parser
        except Exception:
            continue

    # Generic fallback: load enough of the JSON to see if it has a flat messages array.
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None

    sample = data[0] if isinstance(data, list) and data else data if isinstance(data, dict) else None
    if isinstance(sample, dict) and isinstance(sample.get("messages"), list):
        return _GROK

    return None
