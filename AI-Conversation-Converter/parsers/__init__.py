from .chatgpt_parser import ChatGPTParser
from .grok_parser import GrokParser
from .gemini_parser import GeminiParser
from .perplexity_parser import PerplexityParser
from .copilot_parser import CopilotParser

ALL_PARSERS = [
    ChatGPTParser(),
    GrokParser(),
    GeminiParser(),
    PerplexityParser(),
    CopilotParser(),
]

__all__ = [
    "ChatGPTParser",
    "GrokParser",
    "GeminiParser",
    "PerplexityParser",
    "CopilotParser",
    "ALL_PARSERS",
]
