# AI Conversation Converter

A desktop tool that converts exported conversation history from ChatGPT, Grok, Gemini,
Perplexity, and Copilot into individual Obsidian-ready Markdown files — one file per
conversation, complete with frontmatter (title, date, source, tags).

Drop your export file(s) on the app, it auto-detects the platform, and writes one
`.md` file per conversation into your Obsidian vault folder (or wherever you point it).

## Requirements

- Python 3.10+ (already installed on your machine)
- (Optional, recommended) `tkinterdnd2` for drag-and-drop support

## Setup

```
cd AI-Conversation-Converter
pip install -r requirements.txt
```

If you skip this step, the app still runs fine — you'll just use the **Browse Files...**
button instead of drag-and-drop.

## Running

```
python main.py
```

## Using the app

1. Drag your export file(s) onto the drop zone (or click **Browse Files...**).
   - ChatGPT: `conversations.json` (or `conversations-000.json`, `conversations-001.json`, ...)
   - Grok: `prod-grok-backend.json`
   - Gemini: the `Takeout.zip` from [Google Takeout](https://takeout.google.com/) (include "Gemini Apps" / "Bard" in your Takeout selection)
   - Perplexity / Copilot: their JSON export files
2. The app auto-detects the platform and shows how many conversations it found.
3. Choose (or confirm) an output folder — it defaults to your last-used folder.
4. Click **Convert**. Progress and any errors show in the log window.
5. Click **Open Output Folder** and drag the resulting `.md` files into your Obsidian
   vault (e.g. `3-Resources/ChatGPT-Conversations/`).

### Settings

Open **Options → Settings...** to change:

- Default output directory
- Whether to auto-create a platform subfolder (e.g. `ChatGPT-Conversations/`)
- Whether to skip conversations with 0 or 1 messages
- The date format used in generated filenames

Settings persist between runs (stored under your user config directory).

## Output format

Each conversation becomes `YYYY-MM-DD - Conversation Title.md`:

```markdown
---
title: "Conversation Title Here"
date: 2026-08-25
source: ChatGPT
conversation_id: abc123
tags: [chatgpt-chat]
---

# Conversation Title Here

**You**:

User message text here

**ChatGPT**:

Assistant response text here
```

Titles are sanitized for Windows filenames, truncated to 80 characters, and
deduplicated (`(2)`, `(3)`, ...) if two conversations would produce the same filename.

## Building a single .exe (optional)

To hand yourself a double-click executable instead of running `python main.py`:

```
pip install pyinstaller
pyinstaller --onefile --windowed --name "AI Conversation Converter" main.py
```

The executable will be in `dist/`.

## Project layout

```
AI-Conversation-Converter/
├── main.py              # Entry point, launches GUI
├── gui.py                # Tkinter GUI
├── parsers/
│   ├── base_parser.py    # Abstract base class
│   ├── chatgpt_parser.py # ChatGPT mapping-tree parser
│   ├── grok_parser.py    # Grok flat-array parser
│   ├── gemini_parser.py  # Gemini Takeout (JSON/HTML) parser
│   ├── perplexity_parser.py
│   ├── copilot_parser.py
│   └── detector.py       # Auto-detects platform from a file
├── converter.py          # Orchestrates parsing -> markdown output
├── utils.py               # Filename sanitizing, date formatting, markdown rendering
├── settings.py             # Persistent user settings (JSON file)
└── requirements.txt
```

## Adding another platform later

1. Add `parsers/<platform>_parser.py` implementing `BaseParser` (`sniff()` + `parse()`).
2. Register it in `parsers/__init__.py` and `parsers/detector.py`.

That's it — the GUI, converter, and markdown output work with any parser that returns
the standard conversation shape.

## Notes on the Gemini parser

Google Takeout doesn't export full Gemini conversation transcripts the way ChatGPT or
Grok do — it exports an *activity log* (HTML, occasionally JSON), and Google changes
that format from time to time. The Gemini parser does its best to turn each activity
entry into a conversation (prompt + reply where available); if Google changes the
Takeout layout, `parsers/gemini_parser.py` is the file to update.
