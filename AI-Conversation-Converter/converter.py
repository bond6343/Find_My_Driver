"""Orchestrates: input files -> platform detection -> parsing -> markdown output."""
import os
from pathlib import Path

from parsers.detector import detect_platform
from utils import parse_timestamp, format_date, sanitize_filename, unique_filepath, render_markdown


class ConversionCancelled(Exception):
    pass


def detect_and_parse(filepaths, log=lambda msg: None):
    """Detect platform and parse every input file. Returns a list of
    (filepath, parser, conversations) tuples; files that fail detection or parsing are
    logged and skipped."""
    results = []
    for filepath in filepaths:
        filename = os.path.basename(filepath)
        parser = detect_platform(filepath)
        if parser is None:
            log(f"⚠ Could not detect platform for '{filename}' — skipping.")
            continue

        try:
            conversations = parser.parse(filepath)
        except Exception as exc:
            log(f"✗ Failed to parse '{filename}' as {parser.platform_label}: {exc}")
            continue

        log(f"Detected: {parser.platform_label} — {len(conversations)} conversation(s) found in '{filename}'")
        results.append((filepath, parser, conversations))
    return results


def write_conversations(all_conversations, settings, progress_callback=None, log_callback=None, should_cancel=None):
    """Render and write a list of (parser, conversation) pairs to markdown files.

    Returns a summary dict: {"total": int, "converted": int, "skipped": int, "failed": int}.
    """
    log = log_callback or (lambda msg: None)
    progress = progress_callback or (lambda done, total: None)
    should_cancel = should_cancel or (lambda: False)

    total = len(all_conversations)
    converted = 0
    skipped = 0
    failed = 0

    base_output_dir = Path(settings.get("output_dir") or ".")
    date_format = settings.get("date_format") or "%Y-%m-%d"
    skip_short = bool(settings.get("skip_short_conversations", True))
    use_subfolder = bool(settings.get("create_platform_subfolder", True))

    progress(0, total)

    for index, (parser, conv) in enumerate(all_conversations, start=1):
        if should_cancel():
            log("Conversion cancelled by user.")
            raise ConversionCancelled()

        title = conv.get("title") or "Untitled Conversation"
        message_count = len(conv.get("messages", []))

        if skip_short and message_count <= 1:
            skipped += 1
            progress(index, total)
            continue

        try:
            out_dir = base_output_dir / f"{parser.platform_label}-Conversations" if use_subfolder else base_output_dir
            out_dir.mkdir(parents=True, exist_ok=True)

            dt = parse_timestamp(conv.get("created_at"))
            date_prefix = format_date(dt, date_format)
            safe_title = sanitize_filename(title)
            base_name = f"{date_prefix} - {safe_title}"

            target_path = unique_filepath(out_dir, base_name, ".md")
            markdown = render_markdown(conv, parser.platform_label, parser.platform_tag, date_format)

            with open(target_path, "w", encoding="utf-8") as f:
                f.write(markdown)

            log(f"✓ {target_path.name}")
            converted += 1
        except Exception as exc:
            failed += 1
            log(f"✗ Failed to write '{title}': {exc}")

        progress(index, total)

    log(f"Converted {converted} / {total} conversations ({skipped} skipped, {failed} failed).")
    return {"total": total, "converted": converted, "skipped": skipped, "failed": failed}


def convert_files(filepaths, settings, progress_callback=None, log_callback=None, should_cancel=None):
    """Convenience wrapper: detect + parse + write in one call (used when no cached
    parse results are available, e.g. outside the GUI)."""
    log = log_callback or (lambda msg: None)
    detected = detect_and_parse(filepaths, log=log)
    all_conversations = [(parser, conv) for _, parser, conversations in detected for conv in conversations]
    return write_conversations(all_conversations, settings, progress_callback, log_callback, should_cancel)
