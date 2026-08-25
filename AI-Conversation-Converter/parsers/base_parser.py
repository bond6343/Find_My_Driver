"""Abstract base class every platform parser implements."""
from abc import ABC, abstractmethod


class BaseParser(ABC):
    #: Human-readable name shown in the GUI and written into the "source" frontmatter field.
    platform_label = "Unknown"
    #: Obsidian tag applied to every conversation produced by this parser.
    platform_tag = "unknown-chat"
    #: Short key used internally (matches the value returned by detector.detect_platform).
    platform_key = "unknown"

    @abstractmethod
    def sniff(self, filepath: str, peek: bytes) -> bool:
        """Cheap, exception-safe check of filename/leading bytes. Used by the detector
        before attempting a full parse."""
        raise NotImplementedError

    @abstractmethod
    def parse(self, filepath: str) -> list[dict]:
        """Parse the export file and return a list of conversation dicts:
        {"id": str, "title": str, "created_at": <timestamp|datetime>, "messages": [
            {"role": "user"|"assistant"|"system", "text": str, "create_time": <timestamp|None>}
        ]}
        Malformed individual conversations should be skipped rather than raising.
        """
        raise NotImplementedError
