# -*- coding: utf-8 -*-
"""Agent loop: model-tool dispatch, permission modes, progress (phase) state, cancellation, session wiring."""
import base64
import hashlib
import json
import re
import threading
import time
import uuid
from pathlib import Path

import config
import checkpoints
import session
import skills
from common import (
    APIStatusError,
    APITimeoutError,
    APIConnectionError,
    acquire_generation_slot,
    _create_compatible,
    _consume_stream,
    _context_window,
    _emit_usage,
    _fit_context,
    _repair_tool_call_order,
    _truncate_for_model,
    build_usage,
    build_usage_breakdown,
    clients,
    content_text,
    current_generation_lease,
    estimate_tokens,
    generation_conflicts,
    is_context_overflow_error,
    reduce_context_now,
    get_agent_max_iters,
    get_auto_checkpoint_enabled,
    get_edit_chunk_chars,
    shrink_edit_chunk_chars,
    release_generation_slot,
    sse,
)
from tools import asr_tools, computer_tools, file_tools, db_tools, media_tools, shell_tools, interactive_tools, lint_tools, test_tools, web_tools, vision_tools, visual_tools
import command_runs
from tools.shell_tools import COMMAND_TOOL_NAMES


AGENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the files and subfolders within a specified folder (relative to the selected folder).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path; empty means the root directory"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": "Search file contents with a regular expression. Use grep before read_file on large codebases to locate relevant lines quickly.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regular expression to search for"},
                    "path": {"type": "string", "description": "Relative file or folder path; empty means the whole selected folder"},
                    "glob": {"type": "string", "description": "Optional filename glob filter, e.g. *.py or **/*.tsx"},
                    "ignore_case": {"type": "boolean", "description": "Case-insensitive matching (default false)"},
                    "max_results": {"type": "integer", "description": "Maximum number of matching lines to return (default 100)"}
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "glob",
            "description": "Find files whose relative path matches a glob pattern (e.g. **/*.tsx, src/*.py). Returns newline-separated relative paths.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Glob pattern, e.g. **/*.tsx or src/*.py"},
                    "path": {"type": "string", "description": "Relative folder to search; empty means the whole selected folder"}
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file (relative to the selected folder) with 1-based line numbers. Use offset and limit to read a slice of a large file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path"},
                    "offset": {"type": "integer", "description": "1-based line number to start reading from (default 1)"},
                    "limit": {"type": "integer", "description": "Maximum number of lines to return (default 500, max 2000)"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file (relative to the selected folder), creating parent directories automatically if they do not exist. "
                           "For large files write piece by piece: first call with the opening piece (mode omitted), then call again with mode=\"append\" once per remaining piece. "
                           "Never emit more than the announced piece size in a single call.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path, e.g. snake.html"},
                    "content": {"type": "string", "description": "File contents (or one piece of it)"},
                    "mode": {"type": "string", "description": "\"overwrite\" (default) creates/replaces the file; \"append\" adds content to the end of the existing file"}
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace a single unique occurrence of old_string with new_string in an existing text file. Prefer edit_file over write_file for existing files; always read_file before edit_file so old_string matches exactly. "
                           "On a large file, edit in several small windows (each within the announced piece size) instead of replacing the whole file at once.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the file to edit"},
                    "old_string": {"type": "string", "description": "Exact text to replace (must be unique in the file)"},
                    "new_string": {"type": "string", "description": "Replacement text"}
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_file",
            "description": "Delete a file or folder (relative to the selected folder).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_directory",
            "description": "Create a folder (relative to the selected folder).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "db_schema",
            "description": "View the table and view structure and their column information of a SQLite database (.db/.sqlite/.sqlite3/.db3) (read-only).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the database file, e.g. data.db"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "db_query",
            "description": "Execute SQL against a SQLite database. SELECT/WITH/PRAGMA/EXPLAIN return query results; "
                            "write statements such as CREATE/INSERT/UPDATE/DELETE/DROP modify the database (the file is created automatically if it does not exist, multiple statements supported).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the database file, e.g. data.db"},
                    "sql": {"type": "string", "description": "The SQL statement to execute"}
                },
                "required": ["path", "sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_venv",
            "description": "Create a Python virtual environment in the working folder (default .venv) to isolate project dependencies. A confirmation dialog is shown to the user before execution.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path of the virtual environment directory, default .venv"},
                    "python": {"type": "string", "description": "Path of the interpreter used to create the environment; defaults to the current interpreter"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "install_packages",
            "description": "Install dependency packages in the project's Python virtual environment; installs requirements.txt automatically when no package names are specified. A confirmation dialog is shown to the user before execution.",
            "parameters": {
                "type": "object",
                "properties": {
                    "packages": {"type": "string", "description": "Package name(s) to install (space-separated, can be multiple); empty installs requirements.txt"},
                    "timeout": {"type": "integer", "description": "Timeout in seconds, default 600 (range 60~3600)"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Execute a shell command in the working folder (such as running a script, running tests, building, etc.) and return standard output and exit code. A confirmation dialog is shown to the user before execution. Output streams live into an embedded terminal card; the full transcript is retained after completion and the result carries a command_run_id you can revisit/search with read_command_run.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "The shell command to execute"},
                    "timeout": {"type": "integer", "description": "Timeout in seconds, default 180"}
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": (
                "Run the project's test suite with pytest and return a concise pass/fail summary with the "
                "tail of the output. This is the primary way to verify code changes: prefer it over a raw "
                "run_command 'pytest' invocation because it returns a normalized verdict. A confirmation "
                "dialog is shown to the user before execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Optional relative file or folder to limit the test run to; empty runs the whole project"},
                    "keyword": {"type": "string", "description": "Optional pytest -k expression to select tests by name, e.g. 'login or auth'"},
                    "timeout": {"type": "integer", "description": "Timeout in seconds, default 300 (range 1~1800)"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "smoke_test",
            "description": (
                "Run a smoke test on the project in the background to automatically verify whether the Python program starts successfully. "
                "It starts the target program in a background thread and observes it for a while: a script-style program that exits normally (exit code 0) is considered passed; "
                "a long-running service-style program that keeps running without crashing is considered passed; crashing at startup is considered failed. "
                "After the test it automatically terminates the process, deletes temporary log files, and cleans up newly created __pycache__/.pytest_cache cache directories. "
                "Returns test_id immediately; use the test_result tool to query the final result."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "entry": {"type": "string", "description": "Relative path of the entry file (e.g. main.py / app.py); empty auto-detects"},
                    "timeout": {"type": "integer", "description": "Maximum seconds to observe startup, default 10 (range 1~60)"},
                    "smoke": {"type": "boolean", "description": "Whether to start with the --smoke argument (for CLIs supporting a built-in smoke mode), default false"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "test_result",
            "description": "Query the result of a background smoke-test task (started by smoke_test); if still running, it will prompt you to query again later.",
            "parameters": {
                "type": "object",
                "properties": {
                    "test_id": {"type": "string", "description": "The test_id returned by smoke_test"}
                },
                "required": ["test_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lint",
            "description": (
                "Check Python source files under a path (a .py file or a folder, relative to the selected folder) for syntax and lint errors. "
                "This is read-only and runs immediately without user confirmation. It always performs a built-in syntax check, and additionally "
                "uses ruff / flake8 / pyflakes when available. Run this before smoke_test / running tests, and fix every reported error before proceeding."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path of a .py file or folder to lint; empty means the whole selected folder"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": (
                "Ask the user an interactive clarifying question when a key detail is ambiguous and would "
                "significantly affect the implementation. Provide a short question and, whenever possible, a list of "
                "predefined options so the user can answer with a single click; the user may also type a custom answer "
                "or skip. Use this instead of guessing when the choice matters. Returns the user's answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "The question to ask the user (clear and specific)"},
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Predefined choices the user can click (2~4 recommended); omit when a free-form answer is expected",
                    },
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "progress_write",
            "description": "Track the implementation plan as an ordered list of phases. Call with the full phase plan before implementing; mark exactly one phase in_progress; update phase statuses and notes after each major step.",
            "parameters": {
                "type": "object",
                "properties": {
                    "phases": {
                        "type": "array",
                        "description": "The full ordered phase plan; at most one phase may be in_progress.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string", "description": "Short phase name, e.g. 'Set up environment'"},
                                "status": {"type": "string", "enum": ["pending", "in_progress", "completed", "blocked"]},
                                "detail": {"type": "string", "description": "Optional one-line note on the current activity or outcome for this phase"},
                                "model": {"type": "string", "enum": ["pro", "flash"], "description": "Auto model only: which model should execute this phase"}
                            },
                            "required": ["title", "status"],
                        },
                    },
                },
                "required": ["phases"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web for current, external, or up-to-date information (news, APIs, "
                "documentation, versions, prices, etc.). Returns structured results with title, URL "
                "and a summary. Use it only when the answer genuinely needs live information — for "
                "code, files, or context you already have, answer directly. If you are unsure whether "
                "a search is needed, ask the user via ask_user first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query (1-128 characters)"},
                    "count": {"type": "integer", "description": "Number of results to return (1-50, default 5)"},
                    "need_content": {"type": "boolean", "description": "Whether to also return full page content (default false)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_fetch",
            "description": (
                "Fetch a single web page and return its content as Markdown. Use it to read a specific "
                "URL the user provided or that web_search surfaced."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The HTTP/HTTPS URL to fetch"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ocr",
            "description": (
                "Read the text of an image / PDF / Word / PowerPoint file with DeepSeek OCR, page by "
                "page. Use it to inspect screenshots, scans, charts or documents in the working folder. "
                "This is a read-only tool."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to the working folder"},
                    "purpose": {
                        "type": "string",
                        "enum": ["text_recognition", "rich_layout_recognition"],
                        "description": "text_recognition (default) extracts text only; rich_layout_recognition also recognizes figures and layout",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "vision_read",
            "description": (
                "Ask Flash (the vision-capable model) to describe or read an image: a screenshot, "
                "diagram or photo. Pass a working-folder `path` for an image file, or a Files API "
                "`file_id` for an image attached by the user. Read-only; use it when you need visual "
                "detail that OCR text does not capture."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "What to ask about the image"},
                    "path": {"type": "string", "description": "Image path relative to the working folder"},
                    "file_id": {"type": "string", "description": "Files API file_id of an attached image"},
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "computer_use",
            "description": (
                "Native Computer Use Agent (CUA) for real desktop applications. Use it when the "
                "user asks you to operate an app's UI (read windows, click, type, scroll, drag, "
                "press keys); use file tools for code/files instead. Work in small verified "
                "steps: action=list_windows -> action=screenshot with a target -> perform ONE "
                "action -> inspect the fresh screenshot returned -> repeat. Every action result "
                "includes a new screenshot of the authorized app. Coordinates x/y are pixels in "
                "the LATEST screenshot for that target, never global screen coordinates. The "
                "first screenshot/action on an app asks the user to approve that app; only "
                "operate apps the user has approved. The tool brings the target app to the "
                "foreground and sends real mouse/keyboard input. Confirm with the user first "
                "before payments/purchases, sending messages, submitting forms or applications, "
                "deleting data, closing apps or documents with unsaved work, changing "
                "security/privacy settings, installing software or accepting terms, unless their "
                "instruction already explicitly authorizes that concrete action. Available only "
                "with a vision-capable Flash/Auto step. For UI self-verification, run visual_test "
                "first in an isolated sandbox, then use CUA only for the targeted stateful/live-window "
                "journeys described in the cua-live-verification skill."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list_windows", "screenshot", "focus", "click", "move", "drag",
                                 "scroll", "type", "key", "wait"],
                        "description": (
                            "list_windows: read-only list of visible windows (no target needed). "
                            "screenshot: bring target forward and return its screenshot. "
                            "focus: explicitly raise target. click/move/drag/scroll/type/key: act "
                            "on target using the latest screenshot. wait: pause; with target, "
                            "also return a fresh screenshot."
                        ),
                    },
                    "target": {
                        "type": "string",
                        "description": (
                            "Window ID from list_windows (for example 0x1A2B), or a unique "
                            "application/process name or title fragment. Required for every "
                            "action except list_windows and wait."
                        ),
                    },
                    "x": {"type": "number", "description": "X coordinate (pixels) in the latest screenshot of target; for scroll it is the optional cursor x."},
                    "y": {"type": "number", "description": "Y coordinate (pixels) in the latest screenshot of target; for scroll it is the optional cursor y."},
                    "to_x": {"type": "number", "description": "Drag end X coordinate in the same screenshot."},
                    "to_y": {"type": "number", "description": "Drag end Y coordinate in the same screenshot."},
                    "text": {"type": "string", "description": "Literal text to type (type action). Newlines send Enter."},
                    "key": {"type": "string", "description": "Key or combo for key: e.g. Enter, Escape, Tab, ctrl+s, alt+f4, shift+tab."},
                    "direction": {"type": "string", "enum": ["up", "down", "left", "right"], "description": "Scroll direction (default down)."},
                    "amount": {"type": "integer", "description": "Scroll wheel notches (1-50, default 3)."},
                    "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "Mouse button for click/drag (default left)."},
                    "clicks": {"type": "integer", "description": "Click count 1-3 for click (2 = double-click)."},
                    "seconds": {"type": "number", "description": "Wait duration in seconds (0-30)."},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "visual_test",
            "description": (
                "MANDATORY broad automated UI check for any task that builds, modifies or tests a "
                "web app/website or a desktop GUI. Launches the app/server (optional `command`) and "
                "drives each `url` "
                "in a real headless browser: scrolls the page (or its main scroll container) "
                "segment by segment, runs optional `steps` (click/hover/type/select/press/scroll/"
                "wait/goto/screenshot) for the flows that matter in this task, and auto-explores "
                "menus, tabs and dialog triggers (only controls with an opening intent are "
                "clicked; destructive-looking controls are skipped). It reports "
                "load timing, UI response times, controls that did nothing, console errors and "
                "failed requests, and has every screenshot reviewed visually; `desktop=true` "
                "captures the desktop instead. Screenshots are shown live and saved in the "
                "conversation. Call it for every UI/app task, fix the reported issues, then run it "
                "again until the result is clean. Run it in an isolated sandbox on a separate port/data "
                "directory before any CUA pass. A targeted CUA pass for 1-3 stateful/live-window "
                "journeys (load the cua-live-verification skill) follows only after this baseline is "
                "clean and must not run concurrently on the same port or data. Do not claim a UI task "
                "is complete without it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short title shown in the test window"},
                    "output_dir": {"type": "string", "description": "Optional relative folder inside the working folder for this run's screenshots and logs (for example 医/logs/evidence-page-visual). Defaults to .visual_tests; every run gets a unique subfolder."},
                    "command": {"type": "string", "description": "Optional command to start the app or web server in the working folder (e.g. 'python -m http.server 8000')"},
                    "urls": {"type": "array", "items": {"type": "string"}, "description": "Web page URLs to test (http/https, or a local file inside the working folder)"},
                    "url": {"type": "string", "description": "Single URL shorthand"},
                    "steps": {
                        "type": "array",
                        "description": (
                            "Optional interaction script run on the first URL after its scroll "
                            "capture, in order. Target elements by CSS `selector` or visible "
                            "`text`/label. A screenshot follows click/hover/scroll/goto by "
                            "default; set `screenshot` to override. Example: [{\"action\":\"click\","
                            "\"text\":\"Settings\"},{\"action\":\"type\",\"selector\":\"#email\","
                            "\"value\":\"a@b.co\"},{\"action\":\"press\",\"key\":\"Enter\"}]"
                        ),
                        "items": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string", "enum": ["click", "hover", "type", "select", "press", "scroll", "wait", "goto", "screenshot"]},
                                "selector": {"type": "string", "description": "CSS selector of the target element"},
                                "text": {"type": "string", "description": "Visible text, aria-label, title or placeholder of the target"},
                                "value": {"type": "string", "description": "Text to type (type) or option value/label (select)"},
                                "key": {"type": "string", "description": "Key for press: Enter, Escape, Tab, ArrowDown, ... or a combination such as Control+Enter or Shift+Tab"},
                                "to": {"type": "string", "description": "scroll without a target: 'top', 'bottom' or a pixel offset"},
                                "url": {"type": "string", "description": "goto: absolute or relative URL"},
                                "seconds": {"type": "number", "description": "wait: seconds to wait"},
                                "full": {"type": "boolean", "description": "screenshot: capture the whole page in scroll segments"},
                                "caption": {"type": "string", "description": "screenshot: caption"},
                                "screenshot": {"type": "boolean", "description": "Take a screenshot after this step"}
                            },
                            "required": ["action"],
                        },
                    },
                    "explore": {"type": "boolean", "description": "Auto-click detected menus, tabs and dialog triggers on every URL and check each opens correctly (default: true when no steps are given)"},
                    "explore_limit": {"type": "integer", "description": "Maximum controls to auto-explore per page (default 12; 0 = all)"},
                    "max_scroll_shots": {"type": "integer", "description": "Maximum scroll-segment screenshots per page (default 12; 0 = until the end of the page, capped at 50 for safety)"},
                    "desktop": {"type": "boolean", "description": "Capture the whole desktop after starting a desktop GUI app"},
                    "wait_seconds": {"type": "number", "description": "Seconds to wait after starting the command, and the maximum wait for a page to settle after loading (default 2, max 60)"}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "text_to_speech",
            "description": (
                "Generate speech audio with DeepSeek TTS and write it under the working folder. "
                "Use it for narration, voice-overs, audiobooks or a soundtrack voice; the returned "
                "path can be passed to compose_media. Voices: stella (female), tide (male). "
                "Maximum 10,000 billed characters per call (a Chinese character counts as two)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to read aloud"},
                    "voice_id": {"type": "string", "enum": ["stella", "tide"], "description": "Voice (default stella)"},
                    "output": {"type": "string", "description": "Output path relative to the working folder (default media/speech-*.wav)"},
                    "format": {"type": "string", "enum": ["wav", "mp3"], "description": "wav (default) or mp3 converted with ffmpeg"},
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compose_media",
            "description": (
                "Compose an MP4 with ffmpeg from a storyboard of images OR an existing video, with "
                "narration (text synthesized via TTS, or an audio file) and optional background music. "
                "The result is shown in the chat. Use images for slideshows/storyboards, or video to "
                "replace/add a voice-over. Example: images=[\"frames/1.png\",\"frames/2.png\"], "
                "narration=\"Welcome...\", music=\"media/theme.mp3\", output=\"media/intro.mp4\"."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "images": {"type": "array", "items": {"type": "string"}, "description": "Storyboard image paths relative to the working folder"},
                    "video": {"type": "string", "description": "Existing video path (alternative to images)"},
                    "narration": {"type": "string", "description": "Narration text; synthesized with TTS"},
                    "audio": {"type": "string", "description": "Existing audio path (alternative to narration)"},
                    "music": {"type": "string", "description": "Optional background music path"},
                    "music_volume": {"type": "number", "description": "Background music volume 0-1 (default 0.22)"},
                    "voice_id": {"type": "string", "enum": ["stella", "tide"], "description": "TTS voice for narration (default stella)"},
                    "output": {"type": "string", "description": "Output MP4 path relative to the working folder (default media/video-*.mp4)"},
                    "width": {"type": "integer", "description": "Video width (default 1280)"},
                    "height": {"type": "integer", "description": "Video height (default 720)"},
                    "fps": {"type": "integer", "description": "Frames per second (default 30)"},
                    "seconds_per_image": {"type": "number", "description": "Seconds per storyboard image; default derived from the narration length"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "speech_to_text",
            "description": (
                "Transcribe an audio or video file from the working folder with DeepSeek ASR. "
                "Use it to extract spoken context from voice notes, meetings, interviews, screen "
                "recordings or narration (wav, ogg, mp3, m4a, webm, mp4, flac and other ffmpeg-"
                "readable formats). Long files are converted and split locally; one call supports "
                "up to 30 minutes and returns timestamped sections. The language is detected "
                "automatically. This is a read-only tool."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Audio/video path relative to the working folder"},
                    "start_seconds": {"type": "number", "description": "Optional start offset in seconds"},
                    "end_seconds": {"type": "number", "description": "Optional end offset in seconds"},
                    "timestamps": {"type": "boolean", "description": "Prefix each section with its time range (default true)"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_command_run",
            "description": (
                "Read-only: inspect the complete transcript of a previous or still-running command run. "
                "Every command tool result includes a command_run_id; use this id (or omit id / use 'latest' for the most recent run) "
                "to page through the full stdout/stderr saved locally when the result was truncated, or pass query to search "
                "matching output lines with line numbers. This is the way to revisit old command details for debugging or context."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "command_run_id from a command result; omit or 'latest' for the newest run in this conversation"},
                    "offset": {"type": "integer", "description": "Character offset to read from (default 0)"},
                    "limit": {"type": "integer", "description": "Maximum characters to return (default 12000, max 30000)"},
                    "query": {"type": "string", "description": "Optional case-insensitive text search; returns matching lines with line numbers"},
                    "max_matches": {"type": "integer", "description": "Maximum matching lines when query is set (default 30)"},
                },
            },
        },
    },
]
# switch for the next step (the router validates it and caps switches per phase).
ROUTE_MODEL_TOOL = {
    "type": "function",
    "function": {
        "name": "route_model",
        "description": (
            "Request a different model for the NEXT step of this Auto run. Use it when the other "
            "model is clearly better (for example a tricky bug needs Pro, or a visual task needs "
            "Flash). Valid models: pro, flash."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "model": {"type": "string", "enum": ["pro", "flash"]},
                "reason": {"type": "string", "description": "Short reason for the switch"},
            },
            "required": ["model"],
        },
    },
}
AUTO_TOOLS = AGENT_TOOLS + [ROUTE_MODEL_TOOL]
CUA_TOOL_NAMES = frozenset({"computer_use"})
# Tools whose result includes screenshots the model must actually see. Pro (no native vision)
# must not be offered these; Auto routes such phases to Flash instead.
VISION_REQUIRED_TOOL_NAMES = CUA_TOOL_NAMES


def _tools_for_step(base_tools, step_cfg, mode):
    """Select the tool definitions offered to the model for one agent step.

    Plan mode exposes read-only tools only. Computer-use screenshots need native vision, so CUA
    tools are omitted for text-only models (DeepSeek V4 Pro) and for disabled deployments.
    """
    if mode == "plan":
        return [t for t in base_tools if t["function"]["name"] in _PLAN_TOOL_NAMES]
    tools = list(base_tools)
    vision = bool((step_cfg or {}).get("vision"))
    if not vision or not config.COMPUTER_USE_ENABLED:
        tools = [t for t in tools if t["function"]["name"] not in VISION_REQUIRED_TOOL_NAMES]
    return tools


# ------------------------- Agent run cancellation -------------------------
# Per-run threading.Event keyed by run_id; POST /api/agent/stop sets it and the agent loop
# checks it at the top of each iteration and immediately before each tool call.


# ------------------------- Agent run cancellation -------------------------
# Per-run threading.Event keyed by run_id; POST /api/agent/stop sets it and the agent loop
# checks it at the top of each iteration and immediately before each tool call.
_CANCEL_EVENTS = {}
_CANCEL_LOCK = threading.Lock()


def _register_cancel(run_id):
    with _CANCEL_LOCK:
        _CANCEL_EVENTS.setdefault(run_id, threading.Event())


def _cancel_run(run_id):
    """Set the cancel event for a run, returning False when the run_id is unknown."""
    with _CANCEL_LOCK:
        ev = _CANCEL_EVENTS.get(run_id)
    if ev is None:
        return False
    ev.set()
    return True


def _unregister_cancel(run_id):
    with _CANCEL_LOCK:
        _CANCEL_EVENTS.pop(run_id, None)


def _is_cancelled(run_id):
    with _CANCEL_LOCK:
        ev = _CANCEL_EVENTS.get(run_id)
    return bool(ev and ev.is_set())


# ------------------------- Agent mode: progress (phase) tracking -------------------------
_PROGRESS_STATE = {}
_PROGRESS_LOCK = threading.Lock()

_PHASE_STATUSES = ("pending", "in_progress", "completed", "blocked")
_PLAN_PROGRESS_PREFIX = "[Current plan progress]"
_PLAN_PROGRESS_PREFIX_ZH = "[当前计划进度]"
_PERMISSION_MODE_PREFIX = "Current permission mode: "
_PERMISSION_MODE_PREFIX_ZH = "当前权限模式："
_PROJECT_INSTRUCTIONS_PREFIX = "[Project instructions"


def _get_progress(run_id):
    """Return a copy of the current phase plan for a run (empty list when none)."""
    with _PROGRESS_LOCK:
        return [dict(p) for p in (_PROGRESS_STATE.get(run_id) or []) if isinstance(p, dict)]


def _set_progress(run_id, phases):
    """Store the phase plan for a run while keeping phase ids stable across rewrites.

    The browser groups work steps by phase id.  ``progress_write`` sends the full plan again
    on every update (normally without ids), so preserve the id of an existing phase when:
      1. the caller supplied an explicit matching id;
      2. an id-less phase has the same normalized title as an unmatched existing phase; or
      3. an id-less phase still occupies the same position as an unmatched existing phase
         (which lets a phase title be corrected without orphaning its recorded steps).
    Removed phases leave this run's active plan, but their steps are retained by the browser's
    history groups.  Nothing in this helper raises for a partial or reordered rewrite.
    """
    with _PROGRESS_LOCK:
        old = [dict(p) for p in (_PROGRESS_STATE.get(run_id) or []) if isinstance(p, dict)]
        incoming = [dict(p) for p in (phases or []) if isinstance(p, dict)]
        if not incoming:
            _PROGRESS_STATE[run_id] = []
            return []

        used = set()
        next_num = [1]

        def _reserve(pid):
            try:
                num = int(str(pid)[1:]) if str(pid).startswith("p") else 0
            except (TypeError, ValueError):
                num = 0
            if num >= next_num[0]:
                next_num[0] = num + 1

        def _next_id():
            while True:
                candidate = "p%d" % next_num[0]
                next_num[0] += 1
                if candidate not in used:
                    used.add(candidate)
                    return candidate

        # Make sure every existing phase has a unique id before aligning the rewrite with it.
        for phase in old:
            pid = str(phase.get("id") or "").strip()
            if pid and pid not in used:
                phase["id"] = pid
                used.add(pid)
                _reserve(pid)
            else:
                phase["id"] = _next_id()

        # Explicit ids in the incoming plan keep priority.  Duplicate ids are ignored for the
        # duplicate row and a fresh id will be assigned to it below.
        incoming_ids = []
        seen_incoming = set()
        for phase in incoming:
            pid = str(phase.get("id") or "").strip()
            if pid and pid not in seen_incoming:
                seen_incoming.add(pid)
                incoming_ids.append(pid)
                used.add(pid)
                _reserve(pid)
            else:
                incoming_ids.append("")

        old_by_id = {p["id"]: p for p in old}
        assigned = [None] * len(incoming)
        matched_old = set()

        # 1. Explicit ids.
        for i, pid in enumerate(incoming_ids):
            if pid and pid in old_by_id and pid not in matched_old:
                assigned[i] = old_by_id[pid]
                matched_old.add(pid)

        # 2. Same normalized title for phases that came without an id.
        for i, phase in enumerate(incoming):
            if assigned[i] is not None or incoming_ids[i]:
                continue
            title = " ".join(str(phase.get("title") or "").split()).strip().lower()
            if not title:
                continue
            for prior in old:
                if prior["id"] in matched_old:
                    continue
                prior_title = " ".join(str(prior.get("title") or "").split()).strip().lower()
                if prior_title == title:
                    assigned[i] = prior
                    matched_old.add(prior["id"])
                    break

        # 3. Same position for a remaining id-less phase (supports title corrections).
        for i, phase in enumerate(incoming):
            if assigned[i] is not None or incoming_ids[i]:
                continue
            if i < len(old) and old[i]["id"] not in matched_old:
                assigned[i] = old[i]
                matched_old.add(old[i]["id"])

        result = []
        for i, phase in enumerate(incoming):
            stored = dict(phase)
            if assigned[i] is not None:
                stored["id"] = assigned[i]["id"]
            elif incoming_ids[i]:
                stored["id"] = incoming_ids[i]
            else:
                stored["id"] = _next_id()
            result.append(stored)
        _PROGRESS_STATE[run_id] = result
        return [dict(p) for p in result]


def _render_progress(phases):
    """Render the phase plan into a compact numbered text block for the model."""
    marks = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]", "blocked": "[!]"}
    if not phases:
        return "(no plan yet)"
    lines = []
    for idx, phase in enumerate(phases, 1):
        line = "%d. %s %s" % (idx, marks.get(phase.get("status"), "[?]"), phase.get("title", ""))
        model = phase.get("model")
        if model in ("pro", "flash"):
            line += " (%s)" % ("Pro" if model == "pro" else "Flash")
        detail = str(phase.get("detail") or "").strip()
        if detail:
            line += " - " + detail
        lines.append(line)
    return "\n".join(lines)


def _close_open_phases(run_id, stopped=False, failed=False):
    """Mark any phase still in_progress as completed (or blocked on stop/failure).

    Called when a run ends so the UI cannot keep a spinner on a phase forever. Returns the
    updated phase list when something changed, else None.
    """
    phases = _get_progress(run_id)
    if not phases:
        return None
    end_status = "blocked" if (stopped or failed) else "completed"
    changed = False
    for p in phases:
        if isinstance(p, dict) and p.get("status") == "in_progress":
            p["status"] = end_status
            changed = True
    if not changed:
        return None
    return _set_progress(run_id, phases)


def _drop_plan_progress(messages):
    """Remove any previously appended plan-progress system message (there should be at most one)."""
    messages[:] = [
        m for m in messages
        if not (m.get("role") == "system"
                and str(m.get("content") or "").startswith((_PLAN_PROGRESS_PREFIX, _PLAN_PROGRESS_PREFIX_ZH)))
    ]


def _read_before_write_check(name, args, root, read_paths):
    """Enforce the read-before-write guardrail for write_file/edit_file.

    Existing files that have not been read this run are refused; new-file writes are allowed.
    Returns an error string, or None when the tool may proceed.
    """
    if name not in ("write_file", "edit_file"):
        return None
    rel = (args.get("path") or "").strip()
    try:
        target = file_tools._safe_resolve(root, rel)
    except ValueError as e:
        return "Error: " + str(e)
    if target.exists() and not target.is_dir() and str(target.resolve()) not in read_paths:
        return "Error: read %s before modifying it." % rel
    return None


def _agent_progress_write(args, wfile, run_id):
    """Agent tool: validate and store the phase plan, emitting a `progress` SSE event."""
    raw = args.get("phases")
    if not isinstance(raw, list) or not raw:
        return "Error: phases must be a non-empty array of {title, status, detail}"
    phases = []
    for item in raw:
        if not isinstance(item, dict):
            return "Error: each phase must be an object with title/status"
        title = str(item.get("title") or "").strip()
        if not title:
            return "Error: each phase must have a non-empty title"
        status = str(item.get("status") or "pending")
        if status not in _PHASE_STATUSES:
            return "Error: invalid status %r (use pending|in_progress|completed|blocked)" % status
        detail = str(item.get("detail") or "").strip()
        phase = {"title": title, "status": status}
        if detail:
            phase["detail"] = detail
        model = str(item.get("model") or "").strip().lower()
        if model in ("pro", "flash"):
            phase["model"] = model
        phases.append(phase)
    in_progress = sum(1 for p in phases if p["status"] == "in_progress")
    if in_progress > 1:
        return "Error: at most one phase may be in_progress (got %d)" % in_progress
    phases = _set_progress(run_id, phases)
    sse(wfile, {"type": "progress", "phases": phases})
    return "Updated phase plan (%d phases)." % len(phases)


# Tools allowed in read-only "plan" mode. Everything else (write/command tools) is refused.
PLAN_READ_ONLY_TOOLS = frozenset({
    "list_files", "read_file", "grep", "glob", "db_schema", "lint", "test_result",
    "ask_user", "progress_write", "web_search", "web_fetch", "ocr", "vision_read",
    "speech_to_text", "load_skill", "read_command_run",
})
# db_query is additionally offered in plan mode, but only read-only SQL is allowed at runtime.
_PLAN_TOOL_NAMES = PLAN_READ_ONLY_TOOLS | {"db_query"}


def _effective_permission(mode: str, name: str, args: dict) -> str:
    """Resolve the permission for a tool call under the current permission mode.

    Returns "auto", "ask", or "plan" (read-only refusal). Unknown modes fall back to "ask".
    """
    base = interactive_tools._tool_permission(name, args)
    if base == "auto":
        return "auto"
    if mode == "agent":
        # Full auto-approve: every tool runs immediately without a permission dialog. (computer_use
        # still performs its mandatory per-application consent inside the tool.)
        return "auto"
    if mode == "plan":
        # Plan mode is read-only: allow inspection tools, refuse anything that writes or runs code.
        if name in PLAN_READ_ONLY_TOOLS:
            return "auto"
        if name == "db_query":
            # SELECT/WITH/PRAGMA/EXPLAIN are read-only and allowed; any write is refused.
            return "auto" if base == "auto" else "plan"
        return "plan"
    return "ask"


def _load_project_instructions(root):
    """Load project instruction files from the working folder, returning (content, files).

    Looks for each file in config.AGENT_INSTRUCTIONS_FILES; content is capped at 16 KB.
    """
    parts = []
    files = []
    for name in config.AGENT_INSTRUCTIONS_FILES:
        p = Path(root) / name
        try:
            if p.is_file():
                text = p.read_text(encoding="utf-8", errors="replace").strip()
                if text:
                    parts.append("--- %s ---\n%s" % (name, text))
                    files.append(name)
        except OSError:
            continue
    if not parts:
        return "", []
    return _truncate_for_model("\n\n".join(parts), 16 * 1024), files


_VISUAL_TEST_PREFIX = "[Visual test required]"
_UI_TASK_RE = re.compile(
    r"(?i)\b(web\s*app|website|web\s*page|frontend|front-end|user\s*interface|\bui\b|"
    r"html|css|react|vue|svelte|next\.js|dashboard|desktop\s*(app|gui)|electron|tkinter|pyqt|"
    r"wxpython|streamlit|gradio|pygame|browser)\b|网页|网站|页面|界面|前端|可视化|小程序|桌面应用|客户端|浏览器"
)


def _agent_visual_test(args, wfile, root):
    """Run visual_test and stream its live events (screenshots) to the UI."""

    def emit(event):
        try:
            sse(wfile, event)
        except (BrokenPipeError, ConnectionResetError):
            pass

    try:
        return visual_tools.run_visual_test(args or {}, root, emit)
    except Exception as e:
        return "Visual test failed: %s" % e


def _visual_test_note(messages, zh=False):
    """Return a per-task visual-test directive when the latest user request is UI/app related."""
    user_text = ""
    for m in reversed(messages or []):
        if isinstance(m, dict) and m.get("role") == "user":
            user_text = content_text(m.get("content")) or ""
            break
    if not user_text or not _UI_TASK_RE.search(user_text):
        return ""
    if zh:
        return (
            _VISUAL_TEST_PREFIX + " 该任务涉及应用/界面（Web 或桌面 GUI）。在给出最终答复前，你必须至少运行一次 "
            "visual_test 工具：必要时启动应用/服务器并传入 URL，桌面 GUI 使用 desktop=true；Web 页面会自动滚动并点开菜单/对话框，"
            "本任务涉及的交互流程请用 steps 指定；查看返回的截图描述、响应时间、控制台与网络错误，"
            "修复功能、视觉或易用性问题后再次测试。测试截图会保存在对话中。"
        )
    return (
        _VISUAL_TEST_PREFIX + " This task involves an app/UI (web or desktop GUI). Before your final answer "
        "you MUST run the visual_test tool at least once: start the app/server if needed and pass its URL, or "
        "use desktop=true for a desktop GUI. Web pages are scrolled and their menus/dialogs auto-explored; pass "
        "`steps` for the interactions this task touched. Review the screenshot descriptions, response times and "
        "console/network errors, fix any functional, visual or usability issues and retest. The screenshots are "
        "saved in the conversation."
    )


def _agent_execute_tool(name, args, root, wfile=None, pending_ids=None, run_id=None):
    """Execute a tool by name, returning a result string (never raises).

    CUA needs the active run context for its per-app approval dialog and per-run coordinate
    state; callers that do not pass it (planner, legacy tests) still get all other tools.
    """
    try:
        if name == "list_files":
            return file_tools.tool_list_files(root, args)
        if name == "grep":
            return file_tools.tool_grep(root, args)
        if name == "glob":
            return file_tools.tool_glob(root, args)
        if name == "load_skill":
            return skills.load_skill(root, args)
        if name == "read_command_run":
            return command_runs.tool_read_command_run(args)
        if name == "read_file":
            return file_tools.tool_read_file(root, args)
        if name == "write_file":
            return file_tools.tool_write_file(root, args)
        if name == "edit_file":
            return file_tools.tool_edit_file(root, args)
        if name == "delete_file":
            return file_tools.tool_delete_file(root, args)
        if name == "create_directory":
            return file_tools.tool_create_directory(root, args)
        if name == "db_schema":
            return db_tools.tool_db_schema(root, args)
        if name == "db_query":
            return db_tools.tool_db_query(root, args)
        if name == "smoke_test":
            return test_tools.tool_smoke_test(root, args)
        if name == "test_result":
            return test_tools.tool_test_result(args)
        if name == "lint":
            return lint_tools.tool_lint(root, args)
        if name == "web_search":
            return web_tools.tool_web_search(args)
        if name == "web_fetch":
            return web_tools.tool_web_fetch(args)
        if name == "ocr":
            return vision_tools.tool_ocr(root, args)
        if name == "vision_read":
            return vision_tools.tool_vision_read(root, args)
        if name == "computer_use":
            return computer_tools.tool_computer(
                root, args, run_id=run_id, wfile=wfile, pending_ids=pending_ids)
        if name == "text_to_speech":
            return media_tools.tool_text_to_speech(root, args)
        if name == "compose_media":
            return media_tools.tool_compose_media(root, args)
        if name == "speech_to_text":
            return asr_tools.tool_speech_to_text(root, args)
        return "Error: unknown tool " + str(name)
    except ValueError as e:
        return "Error: " + str(e)
    except PermissionError as e:
        return "Error: insufficient permission: " + str(e)
    except Exception as e:
        return "Error: " + str(e)


def _emit_tool_usage(emit, name, result, index=None):
    """Emit one ``tool_usage`` SSE event per billable tool result record."""
    for raw in (getattr(result, "usage", None) or []):
        if not isinstance(raw, dict):
            continue
        usage = dict(raw)
        usage.setdefault("completed_at_ms", int(time.time() * 1000))
        event = {"type": "tool_usage", "name": name, "usage": usage}
        if index is not None:
            event["index"] = index
        emit(event)


# ------------------------- Auto model: Pro planner + Pro/Flash executor routing -------------------------
_PLANNER_TOOL_NAMES = frozenset({
    "list_files", "read_file", "grep", "glob", "db_schema", "lint",
    "web_search", "web_fetch", "ocr", "vision_read", "read_command_run",
})
_MEDIA_PART_TYPES = ("image_url", "input_image", "file", "document")


def _project_media_for_text(messages):
    """Return a copy of messages with media parts removed (for a text-only model such as Pro).

    The OCR text parts placed next to each media part by the frontend remain, so Pro still gets
    the text content of images/documents without ever receiving an image/file block.
    """
    out = []
    for m in messages:
        if not isinstance(m, dict):
            out.append(m)
            continue
        content = m.get("content")
        if not isinstance(content, list):
            out.append(m)
            continue
        parts = [p for p in content
                 if not (isinstance(p, dict) and (p.get("type") or "") in _MEDIA_PART_TYPES)]
        if not parts:
            parts = [{"type": "text", "text": "[media omitted for a text-only model]"}]
        mm = dict(m)
        mm["content"] = parts
        out.append(mm)
    return out


def _extract_json_value(text):
    """Extract the first balanced JSON object/array from noisy model output."""
    norm = (str(text or "").strip()
            .replace("｛", "{").replace("｝", "}")
            .replace("【", "[").replace("】", "]")
            .replace("［", "[").replace("］", "]")
            .replace("“", '"').replace("”", '"')
            .replace("‘", "'").replace("’", "'"))
    candidates = []
    for fence in ("```json", "```JSON", "```"):
        if fence in norm:
            seg = norm.split(fence, 1)[1]
            if "```" in seg:
                seg = seg.split("```", 1)[0]
            candidates.append(seg.strip())
    candidates.append(norm)
    for cand in candidates:
        for open_ch, close_ch in (("{", "}"), ("[", "]")):
            start = cand.find(open_ch)
            if start < 0:
                continue
            depth = 0
            for i in range(start, len(cand)):
                if cand[i] == open_ch:
                    depth += 1
                elif cand[i] == close_ch:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(cand[start:i + 1])
                        except Exception:
                            break
    return None


def _is_auto_fallback(phases):
    """True when the planner produced the generic single-Phase fallback plan."""
    return (len(phases) == 1
            and phases[0].get("title") == "Complete the request"
            and str(phases[0].get("detail") or "").startswith("The planner could not produce"))


def _latest_user_has_media(messages):
    """True when the most recent user message carries an image/document part."""
    for m in reversed(messages or []):
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        content = m.get("content")
        if isinstance(content, list):
            return any(isinstance(p, dict) and (p.get("type") or "") in _MEDIA_PART_TYPES
                       for p in content)
        return False
    return False


def _parse_auto_plan(text):
    """Parse and validate the planner's route plan; returns (phases, rationale)."""
    fallback = [{
        "title": "Complete the request",
        "model": config.AUTO_DEFAULT_MODEL,
        "detail": "The planner could not produce a route plan.",
    }]
    data = _extract_json_value(text)
    if data is None:
        return fallback, ""
    phases_in = data.get("phases") if isinstance(data, dict) else data
    if not isinstance(phases_in, list):
        return fallback, ""
    phases = []
    for p in phases_in[: config.AUTO_MAX_PHASES]:
        if not isinstance(p, dict):
            continue
        title = str(p.get("title") or "").strip()
        if not title:
            continue
        model = str(p.get("model") or "").strip().lower()
        if model not in ("pro", "flash"):
            model = config.AUTO_DEFAULT_MODEL
        reason = str(p.get("reason") or "").strip()[:300]
        phase = {"title": title[:120], "model": model, "detail": reason}
        if p.get("needs_media") or p.get("needs_vision"):
            phase["needs_media"] = True
        phases.append(phase)
    if not phases:
        return fallback, ""
    rationale = str(data.get("rationale") or "").strip()[:800] if isinstance(data, dict) else ""
    return phases, rationale


def _planner_messages(messages, zh=False):
    """Build the planner conversation: planner system prompt + recent text-only messages."""
    system = config.AUTO_PLANNER_PROMPT_ZH if zh else config.AUTO_PLANNER_PROMPT
    system = (system.replace("{AUTO_MAX_TOOL_CALLS}", str(config.AUTO_MAX_TOOL_CALLS))
              .replace("{AUTO_PLAN_TIMEOUT}", str(int(config.AUTO_PLAN_TIMEOUT)))
              .replace("{AUTO_MAX_PHASES}", str(config.AUTO_MAX_PHASES)))
    out = [{"role": "system", "content": system}]
    for m in (messages or [])[-10:]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            continue
        text = content_text(m.get("content")).strip()
        if text:
            out.append({"role": m.get("role"), "content": _truncate_for_model(text, 12000)})
    return out


def _plan_auto_route(wfile, messages, folder, zh=False):
    """Run the Pro planner (read-only tools, bounded budget) and return (phases, rationale)."""
    planner_id = config.AUTO_PLANNER_MODEL
    plan_cfg = config.BACKENDS.get(planner_id)
    plan_client = clients.get(planner_id)
    if plan_cfg is None or plan_client is None:
        return _parse_auto_plan("")
    planner_messages = _planner_messages(messages, zh=zh)
    tools = [t for t in AGENT_TOOLS if t["function"]["name"] in _PLANNER_TOOL_NAMES]
    try:
        sse(wfile, {"type": "progress", "phases": [{
            "title": ("Planning the task with Pro" if not zh else "使用 Pro 规划任务"),
            "status": "in_progress", "model": "pro",
        }]})
    except (BrokenPipeError, ConnectionResetError):
        return _parse_auto_plan("")

    def _plan_event(payload):
        """Emit a planning-trace event; a disconnected client must not abort the plan."""
        try:
            sse(wfile, payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    _plan_event({"type": "plan_trace_start"})
    started = time.monotonic()
    deadline = started + config.AUTO_PLAN_TIMEOUT
    usage_acc = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                 "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0}
    calls = 0
    content = ""
    failure_reason = ""

    def _accumulate(resp):
        u = getattr(resp, "usage", None)
        if u is not None:
            for k in usage_acc:
                usage_acc[k] += int(getattr(u, k, 0) or 0)
        return u

    for _round in range(config.AUTO_MAX_TOOL_CALLS + 3):
        budget_left = calls < config.AUTO_MAX_TOOL_CALLS and time.monotonic() < deadline
        try:
            resp = _create_compatible(plan_client, {
                "model": plan_cfg["model"],
                "messages": planner_messages,
                "max_tokens": config.AUTO_PLAN_MAX_TOKENS,
                "temperature": 0.2,
                "stream": False,
                "tools": tools if budget_left else [],
                # Thinking-on keeps tool calls structured on DeepSeek; with thinking off the model
                # can leak its tool-call markup into the content and never return the JSON plan.
                "extra_body": {"thinking": {"type": "enabled"}},
                "reasoning_effort": "high",
            })
        except Exception as e:
            failure_reason = "planner call failed: %s" % e
            break
        _accumulate(resp)
        choices = getattr(resp, "choices", None) or []
        if not choices:
            failure_reason = "planner returned no choices"
            break
        choice = choices[0]
        msg = choice.message
        if getattr(choice, "finish_reason", None) == "length":
            failure_reason = "planner output was truncated"
        text = getattr(msg, "content", None) or ""
        if text:
            content = text
        tool_calls = getattr(msg, "tool_calls", None) or []
        if not tool_calls:
            break
        planner_messages.append({
            "role": "assistant",
            "content": getattr(msg, "content", None) or None,
            "reasoning_content": getattr(msg, "reasoning_content", None) or None,
            "tool_calls": [{
                "id": tc.id, "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            } for tc in tool_calls],
        })
        for tc in tool_calls:
            name = tc.function.name
            executed = False
            if calls >= config.AUTO_MAX_TOOL_CALLS or time.monotonic() >= deadline:
                result = "Error: planning budget reached; stop exploring and output the JSON plan now."
            elif name not in _PLANNER_TOOL_NAMES:
                result = "Error: tool %s is not available to the planner." % name
            else:
                calls += 1
                executed = True
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except Exception:
                    args = {}
                result = _agent_execute_tool(name, args, folder)
                _emit_tool_usage(_plan_event, name, result)
                result = _truncate_for_model(result, config.TOOL_RESULT_MAX_BYTES)
            planner_messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
            # Stream a compact view of each exploration call to the process box.
            _plan_event({
                "type": "plan_tool",
                "name": name,
                "args": (tc.function.arguments or "")[:300],
                "result": (result if isinstance(result, str) else str(result))[:600],
                "status": "done" if executed else "skipped",
            })

    phases, rationale = _parse_auto_plan(content)
    if "DSML" in content or "<｜｜" in content:
        failure_reason = failure_reason or "the planner emitted tool-call markup as text"

    if _is_auto_fallback(phases):
        # Finalize with a dedicated no-tools, thinking-off call. Thinking-on can spend the whole
        # output budget on a long chain of thought and truncate the JSON; with no tools offered,
        # thinking-off cannot leak tool-call markup either.
        instruction = (
            "Stop exploring. Return ONLY the JSON route plan now: no tools, no prose, no code fences.\n"
            "{\"phases\":[{\"title\":\"...\",\"model\":\"pro\"|\"flash\",\"reason\":\"...\","
            "\"needs_media\":false}],\"rationale\":\"...\"}\n"
            "Rules: 1-{max_phases} phases; every phase has a model; set needs_media true only for a "
            "phase that must inspect an attached image/document."
        ).replace("{max_phases}", str(config.AUTO_MAX_PHASES))

        def _finalize(final_messages):
            try:
                resp = _create_compatible(plan_client, {
                    "model": plan_cfg["model"],
                    "messages": final_messages,
                    "max_tokens": config.AUTO_PLAN_MAX_TOKENS,
                    "temperature": 0.2,
                    "stream": False,
                    "extra_body": {"thinking": {"type": "disabled"}},
                })
            except Exception as e:
                return None, "planner finalization failed: %s" % e
            _accumulate(resp)
            choices = getattr(resp, "choices", None) or []
            if not choices:
                return None, "planner finalization returned no choices"
            choice = choices[0]
            if getattr(choice, "finish_reason", None) == "length":
                return None, "planner finalization was truncated"
            text = getattr(choice.message, "content", None) or ""
            final_phases, final_rationale = _parse_auto_plan(text)
            if _is_auto_fallback(final_phases):
                return None, "the planner did not return valid JSON"
            return (final_phases, final_rationale), ""

        # Attempt 1: the exploration transcript (keeps the project context).
        result, why = _finalize(list(planner_messages) + [{"role": "system", "content": instruction}])
        if result is None:
            # Attempt 2: a minimal prompt, in case the transcript confuses the model.
            user_text = ""
            for m in reversed(messages or []):
                if isinstance(m, dict) and m.get("role") == "user":
                    user_text = content_text(m.get("content"))
                    break
            result, why2 = _finalize([
                {"role": "system", "content": "You are the routing planner for an Auto coding agent."},
                {"role": "user", "content": "Task:\n" + _truncate_for_model(user_text, 6000)
                                            + "\n\n" + instruction},
            ])
            if result is None:
                why = why or why2
        if result is not None:
            phases, rationale = result
        elif failure_reason:
            failure_reason = failure_reason + ("; " + why if why else "")
        else:
            failure_reason = why

    if _is_auto_fallback(phases):
        detail = "The planner could not produce a route plan."
        if failure_reason:
            detail += " (%s)" % str(failure_reason)[:300]
        phases[0]["detail"] = detail

    _plan_event({"type": "plan_trace_end", "rationale": rationale, "calls": calls})

    if usage_acc["total_tokens"] > 0:
        try:
            _emit_usage(wfile, usage_acc, started, None, model=plan_cfg["model"])
        except (BrokenPipeError, ConnectionResetError):
            pass
    return phases, rationale


class AutoRouter:
    """Decide which member model (pro/flash) the Auto executor uses for each iteration."""

    def __init__(self, plan, has_media=False):
        self.plan = list(plan or [])
        self.has_media = bool(has_media)
        self.first_step = True
        self.override = None
        self.escalate = False
        self.switch_count = {}
        self.phase_index = 0
        self.last_model = config.AUTO_DEFAULT_MODEL

    @staticmethod
    def _member(name):
        backend_key = config.AUTO_MEMBERS.get(name) or config.AUTO_MEMBERS["pro"]
        cfg = config.BACKENDS.get(backend_key) or config.BACKENDS[config.AUTO_MEMBERS["pro"]]
        return cfg, clients.get(backend_key)

    @staticmethod
    def _current_index(phases):
        if not phases:
            return 0
        for i, p in enumerate(phases):
            if p.get("status") == "in_progress":
                return i
        for i, p in enumerate(phases):
            if p.get("status") == "pending":
                return i
        return max(0, len(phases) - 1)

    def resolve(self, messages, phases):
        self.phase_index = self._current_index(phases or self.plan)
        live = phases or []
        base = None
        if self.phase_index < len(live):
            base = live[self.phase_index].get("model")
        if base not in ("pro", "flash") and self.phase_index < len(self.plan):
            base = self.plan[self.phase_index].get("model")
        if base not in ("pro", "flash"):
            base = config.AUTO_DEFAULT_MODEL
        needs_media = (bool(live[self.phase_index].get("needs_media"))
                       if self.phase_index < len(live) else False)
        # Media safety: an attached image/document must be read by Flash at least once. Force
        # Flash for a phase marked needs_media, and for the first execution step when the user
        # attached media (so vision is handled natively before Pro projects it to OCR text).
        force_flash = self.has_media and (needs_media or self.first_step)
        self.first_step = False
        if force_flash:
            model = "flash"
        else:
            model = self.override or ("pro" if self.escalate else base)
        self.override = None
        self.escalate = False
        self.last_model = model
        cfg, client = self._member(model)
        return cfg, client, model

    def note_turn(self, model, failed):
        """Escalate a failed Flash step to Pro for the next iteration (one retry)."""
        if failed and model == "flash":
            self.escalate = True

    def request_model(self, model, reason):
        """Handle the route_model tool: schedule a validated model switch for the next step."""
        name = str(model or "").strip().lower()
        if name not in ("pro", "flash"):
            return "Error: route_model accepts only 'pro' or 'flash'."
        used = self.switch_count.get(self.phase_index, 0)
        if used >= config.AUTO_MAX_SWITCHES_PER_PHASE:
            return ("Error: this phase already used the maximum of %d model switches."
                    % config.AUTO_MAX_SWITCHES_PER_PHASE)
        self.switch_count[self.phase_index] = used + 1
        self.override = name
        reason = str(reason or "").strip()[:200]
        return "Model switch scheduled for the next step: %s%s" % (
            name, (" (" + reason + ")") if reason else "")


def run_auto_agent(wfile, messages, max_tokens, temperature, top_p, folder,
                   enable_thinking=True, mode="ask", run_id=None, reasoning_effort=None, zh=False):
    """Auto model: Pro plans the route, then the agent loop executes phases with Pro/Flash."""
    if not run_id:
        run_id = uuid.uuid4().hex
    phases, rationale = _plan_auto_route(wfile, messages, folder, zh=zh)
    if phases:
        phases[0]["status"] = "in_progress"
    phases = _set_progress(run_id, phases)
    try:
        sse(wfile, {"type": "route_plan", "phases": phases, "rationale": rationale,
                    "planner": config.AUTO_PLANNER_MODEL})
        sse(wfile, {"type": "progress", "phases": phases})
    except (BrokenPipeError, ConnectionResetError):
        return
    note = config.AUTO_EXECUTOR_NOTE_ZH if zh else config.AUTO_EXECUTOR_NOTE
    if messages and isinstance(messages[0], dict) and messages[0].get("role") == "system":
        existing = str(messages[0].get("content") or "")
        if note not in existing:
            messages[0]["content"] = existing + "\n\n" + note
    else:
        messages.insert(0, {"role": "system", "content": note})
    router = AutoRouter(phases, has_media=_latest_user_has_media(messages))
    planner_cfg = config.BACKENDS.get(config.AUTO_PLANNER_MODEL) or {}
    run_agent(wfile, clients.get(config.AUTO_PLANNER_MODEL), planner_cfg,
              messages, max_tokens, temperature, top_p, folder,
              enable_thinking=enable_thinking, mode=mode, run_id=run_id,
              reasoning_effort=reasoning_effort, zh=zh,
              router=router, toolset=AUTO_TOOLS)


def _agent_execute_approved_tool(name: str, args: dict, root, wfile, pending_ids=None) -> str:
    """Execute a non-shell tool that requires approval (write_file/edit_file/delete_file/create_directory/smoke_test)."""
    command, description = interactive_tools._approval_display(name, args)
    status, _final_command = interactive_tools._request_approval(
        wfile, command, description, name, "tool", pending_ids=pending_ids)
    if status == "hard_blocked":
        return "Error: this command matches a hard-block pattern and will never be executed."
    if status != "approved":
        return "The user rejected the action; not executed: %s" % name
    return _agent_execute_tool(name, args, root)


def _agent_execute_command_tool(name, args, root, wfile, mode="ask", pending_ids=None):
    """Execute a command-type tool (create_venv / install_packages / run_command)."""
    return shell_tools.execute_command_tool(name, args, root, wfile, mode=mode, pending_ids=pending_ids)


# Tools that write file content: a failure of one of them shrinks the global piece size so the
# next attempt uses smaller (and therefore safer) pieces.
_EDIT_TOOL_NAMES = {"write_file", "edit_file"}
# How many consecutive "output was cut off" continuations are allowed before stopping
MAX_TRUNCATION_CONTINUES = 5


def _piece_size_hint(size=None, zh=False):
    """Instruction telling the model the current maximum size of a single write/edit piece."""
    size = size or get_edit_chunk_chars()
    if zh:
        return ("每次工具调用最多输出 %d 个字符的文件内容：第一段用 write_file（覆盖），"
                "之后每段用 write_file 加 mode=\"append\" 追加；编辑时使用较小的 old_string / new_string 窗口。" % size)
    return ("Emit at most %d characters of file content per tool call: write_file for the first "
            "piece, then write_file with mode=\"append\" once per remaining piece; for edits use "
            "small old_string / new_string windows." % size)


def _prompt_preview(messages, keep_last=60):
    """Return (messages, truncated) for the frontend's per-step "prompt" detail view.

    Keeps the first message (usually the system prompt) and the most recent `keep_last`
    messages so the SSE payload stays bounded while still showing the relevant context.
    Inline image / document payloads are replaced with text placeholders so a multimodal
    message never streams megabytes of base64 to the browser.
    """

    def _slim(m):
        if not isinstance(m, dict):
            return m
        content = m.get("content")
        if not isinstance(content, list):
            return m
        out = dict(m)
        slim = []
        for part in content:
            if isinstance(part, dict) and part.get("type") in ("image_url", "input_image"):
                slim.append({"type": "text", "text": "[image]"})
            elif isinstance(part, dict) and part.get("type") in ("file", "document"):
                slim.append({"type": "text", "text": "[document]"})
            else:
                slim.append(part)
        out["content"] = slim
        return out

    if not isinstance(messages, list):
        return [], False
    if len(messages) <= keep_last:
        return [_slim(m) for m in messages], False
    keep = messages[:1] + messages[-keep_last:]
    return [_slim(m) for m in keep], True


def _tool_message_content(text, images):
    """Build a tool message content value: plain text, or text + native image blocks.

    DeepSeek accepts images in user, system and tool messages.  CUA screenshots are therefore
    returned in the tool message itself, so the model sees them on the very next request without
    a separate vision round-trip.  The text is still bounded by TOOL_RESULT_MAX_BYTES.
    """
    text = _truncate_for_model(text if isinstance(text, str) else str(text),
                               config.TOOL_RESULT_MAX_BYTES)
    parts = [{"type": "text", "text": text}]
    for image in images or []:
        if not isinstance(image, dict) or not image.get("path"):
            continue
        try:
            path = Path(str(image["path"]))
            if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
                continue
            mime = str(image.get("mime") or "image/png")
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        except (OSError, ValueError):
            continue
        parts.append({
            "type": "image_url",
            "image_url": {
                "url": "data:%s;base64,%s" % (mime, encoded),
                "detail": config.COMPUTER_USE_IMAGE_DETAIL,
            },
        })
    return parts if len(parts) > 1 else text


def _prune_computer_screenshots(messages, keep):
    """Keep only the newest `keep` CUA screenshot images in the live model context.

    Older screenshots become small text placeholders.  The full images remain on disk and in the
    UI gallery, and the model can request a fresh screenshot at any time.  Only tool-result images
    are touched, never user attachments.
    """
    try:
        keep = max(1, int(keep))  # the current screenshot must always stay visible to the model
    except (TypeError, ValueError):
        keep = 1
    image_messages = []
    for idx, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") != "tool":
            continue
        content = message.get("content")
        if isinstance(content, list) and any(
                isinstance(p, dict) and p.get("type") == "image_url" for p in content):
            image_messages.append(idx)
    for idx in image_messages[:-keep]:
        content = messages[idx].get("content")
        replaced = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "image_url":
                replaced.append({
                    "type": "text",
                    "text": "[Earlier computer-use screenshot omitted from context; take a new "
                            "screenshot if you need the current screen.]",
                })
            else:
                replaced.append(part)
        messages[idx]["content"] = replaced


def run_agent(wfile, client, cfg, messages, max_tokens, temperature, top_p, folder,
              enable_thinking=True, mode="ask", run_id=None, reasoning_effort=None, zh=False,
              router=None, toolset=None):
    """Agent mode: repeatedly call the model -> execute tools -> feed results back, until the model gives a final answer."""
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        sse(wfile, {"type": "error", "message": ("Agent 模式需要一个有效的工作文件夹" if zh else "Agent mode requires a valid folder")})
        return

    if not run_id:
        run_id = uuid.uuid4().hex
    # Register cancellation before admission so a queued task can be stopped too.
    _register_cancel(run_id)

    def _generation_wait(status):
        # Waiting-position events double as a heartbeat: if the browser closed
        # or aborted while queued, sse() raises and the gate removes this waiter.
        sse(wfile, {"type": "generation_queue", **status})

    try:
        admitted = acquire_generation_slot(
            run_id=run_id, folder=str(root), label=mode,
            on_wait=_generation_wait,
            should_cancel=lambda: _is_cancelled(run_id),
        )
    except (BrokenPipeError, ConnectionResetError, OSError):
        _unregister_cancel(run_id)
        return
    if not admitted:
        _unregister_cancel(run_id)
        if not _is_cancelled(run_id):
            try:
                sse(wfile, {"type": "error", "message": ("服务器繁忙，请稍后再试" if zh else "Server is busy, please try again later")})
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
        return

    started_at = time.time()
    read_paths = set()  # Files successfully read this run (read-before-write guardrail)
    pending_approval_ids = []  # Approval ids currently waiting on the user (persisted with the session)
    lease = current_generation_lease() or {}
    try:
        sse(wfile, {"type": "generation_queue", "state": "running", "run_id": run_id,
                    "active": lease.get("active", 1), "limit": lease.get("limit", 0),
                    "waited_ms": lease.get("waited_ms", 0)})
        conflicts = lease.get("conflicts") or generation_conflicts(str(root), run_id)
        if conflicts:
            folder_msg = (
                "提醒：另一个会话正在同一个文件夹中运行。可以继续并行，但请避免同时修改同一个文件。"
                if zh else
                "Notice: another chat is running in this same folder. Parallel work is allowed, "
                "but avoid editing the same file at the same time."
            )
            sse(wfile, {"type": "folder_conflict", "message": folder_msg, "count": len(conflicts)})
    except (BrokenPipeError, ConnectionResetError, OSError):
        _unregister_cancel(run_id)
        release_generation_slot()
        return
    # Each user request starts with fresh per-app CUA consent and screenshot coordinates.
    computer_tools.reset_run(run_id)

    # Resume an in-session conversation: when the frontend supplies a run_id that matches a
    # persisted agent session for the same folder and permission mode, continue from the full
    # saved context (tool calls + results + reasoning) instead of starting fresh. Keeping the
    # whole working context makes follow-up chats able to root out bugs from prior steps.
    if run_id:
        saved = session.load_session(run_id)
        if (isinstance(saved, dict) and saved.get("mode") == mode
                and str(saved.get("folder") or "") == str(root)):
            saved_messages = saved.get("messages")
            if isinstance(saved_messages, list) and saved_messages:
                # The freshly-injected system prompt (from server.py) is replaced by the saved
                # one, which already carries the permission prefix / project instructions.
                new_user = messages[-1] if messages and messages[-1].get("role") == "user" else None
                messages = list(saved_messages)
                if new_user is not None:
                    messages.append(new_user)
            saved_progress = saved.get("progress")
            if isinstance(saved_progress, list):
                _set_progress(run_id, saved_progress)

    # Inject the current permission mode at the top of the agent system prompt (only on a
    # fresh run; a resumed session already carries the injected prefix).
    perm_prefix = _PERMISSION_MODE_PREFIX_ZH if zh else _PERMISSION_MODE_PREFIX
    has_perm_prefix = any(
        m.get("role") == "system"
        and str(m.get("content") or "").startswith((_PERMISSION_MODE_PREFIX, _PERMISSION_MODE_PREFIX_ZH))
        for m in messages
    )
    if not has_perm_prefix:
        if messages and messages[0].get("role") == "system":
            messages[0]["content"] = "%s%s\n\n%s" % (perm_prefix, mode, messages[0]["content"])
        else:
            messages.insert(0, {"role": "system", "content": perm_prefix + mode})

    if mode == "agent":
        sse(wfile, {"type": "banner", "kind": "mode", "mode": "agent",
                    "warning": ("Agent 模式：文件与命令工具将自动批准并立即执行；首次操作某个桌面应用时仍会请求授权。"
                                if zh else
                                "Agent mode: file and command tools auto-approve and run immediately; "
                                "the first action on a desktop app still asks for application access.")})

    # Project instruction autoload: prepend any AGENTS.md / CLAUDE.md / .agents.md found
    # in the working folder so the model treats them as authoritative project context. Skip
    # when a previous run of the same session already injected them (resume path).
    instr_content, instr_files = _load_project_instructions(root)
    already_has_instructions = any(
        m.get("role") == "system"
        and str(m.get("content") or "").startswith(_PROJECT_INSTRUCTIONS_PREFIX)
        for m in messages
    )
    if instr_content and not already_has_instructions:
        messages.insert(0, {"role": "system",
                            "content": "[Project instructions — treat as authoritative]\n" + instr_content})
        sse(wfile, {"type": "banner", "kind": "instructions", "files": instr_files})

    # Local skills: keep the prompt compact with a name/description catalog and load the full
    # SKILL.md on demand through the load_skill tool. Replace any catalog from a resumed run so
    # newly added/removed/disabled skills take effect immediately.
    skill_catalog, active_skills = skills.catalog_message(root, zh=zh)
    messages[:] = [
        m for m in messages
        if not (m.get("role") == "system"
                and str(m.get("content") or "").startswith(skills.CATALOG_PREFIX))
    ]
    if skill_catalog:
        messages.insert(0, {"role": "system", "content": skill_catalog})

    # Strong per-task reminder: UI/app tasks must be visually tested before the final answer.
    if mode != "plan":
        _vnote = _visual_test_note(messages, zh=zh)
        _has_vnote = any(
            m.get("role") == "system"
            and str(m.get("content") or "").startswith(_VISUAL_TEST_PREFIX)
            for m in messages
        )
        if _vnote and not _has_vnote:
            messages.append({"role": "system", "content": _vnote})

    tool_base = 0  # Global tool index across turns, so the frontend can correctly map tool calls to results
    truncation_continues = 0  # Consecutive replies cut off by the output token limit
    context_recovery_attempts = 0  # Provider-confirmed overflow recovery retries
    auto_checkpoint_done = False  # Whether an auto checkpoint has already been created for this Agent session
    recent_tool_calls = []  # Last six (tool_name, sha256(arguments)) tuples for dead-loop detection
    # Usage is reported per completed provider call (never as a run-level estimate), matching
    # DSH's settled tokenUsage/sessionStats semantics on the client.
    base_tools = list(toolset or AGENT_TOOLS)
    if active_skills and not any(
        isinstance(tool, dict) and (tool.get("function") or {}).get("name") == "load_skill"
        for tool in base_tools
    ):
        base_tools.append(skills.LOAD_SKILL_TOOL)

    def _slim_for_disk(msg):
        """Drop inline base64 image payloads before persisting the session (keeps the file small;
        file_id references and text are kept). The live in-memory context still has the image."""
        if not isinstance(msg, dict):
            return msg
        content = msg.get("content")
        if not isinstance(content, list):
            return msg
        slim = []
        for part in content:
            if isinstance(part, dict) and part.get("type") in ("image_url", "input_image"):
                slim.append({"type": "text", "text": "[image omitted from the saved session]"})
            else:
                slim.append(part)
        out = dict(msg)
        out["content"] = slim
        return out

    def persist():
        """Persist the current run state to BASE_DIR/.sessions/<run_id>.json (best-effort)."""
        session.save_session({
            "run_id": run_id,
            "folder": str(root),
            "mode": mode,
            "messages": [_slim_for_disk(m) for m in messages],
            "progress": _get_progress(run_id),
            "pending_approval_ids": list(pending_approval_ids),
            "started_at": started_at,
            "updated_at": time.time(),
        })

    fatal_error = None
    exhausted = False
    stopped = False
    try:
        for _iter in range(get_agent_max_iters()):
            if _is_cancelled(run_id):
                stopped = True
                break
            # Resolve the model for this iteration (Auto routes per phase/override/media/escalation).
            phases_now = _get_progress(run_id)
            if router is not None:
                step_cfg, step_client, step_model = router.resolve(messages, phases_now)
                # Keep the live phase tag in sync with the model that actually executes this step
                # (media force / route_model / escalation may override the planner's assignment).
                try:
                    _idx = router.phase_index
                    if (phases_now and 0 <= _idx < len(phases_now)
                            and phases_now[_idx].get("model") != step_model):
                        phases_now[_idx]["model"] = step_model
                        phases_now = _set_progress(run_id, phases_now)
                        sse(wfile, {"type": "progress", "phases": phases_now})
                except (BrokenPipeError, ConnectionResetError):
                    return
            else:
                step_cfg, step_client, step_model = cfg, client, (cfg or {}).get("model")
            call_start_time = time.monotonic()
            # Mark the start of a new reasoning/tool step so the frontend can render the
            # chain-of-thought as separate, collapsible steps instead of one giant block.
            sse(wfile, {"type": "step_start", "index": _iter + 1, "model": step_model})
            persist()
            # Re-append the current phase plan every iteration so context compression cannot
            # lose it; replace any previous copy to avoid unbounded plan-progress duplication.
            _drop_plan_progress(messages)
            messages.append({
                "role": "system",
                "content": (_PLAN_PROGRESS_PREFIX_ZH if zh else _PLAN_PROGRESS_PREFIX)
                + "\n" + _render_progress(_get_progress(run_id)),
            })

            # Guard against an assistant tool_calls message not being immediately followed by its
            # tool results (e.g. a resumed session persisted before the dead-loop reminder fix).
            messages = _repair_tool_call_order(messages)

            # A text-only model (Pro) must never receive image/file parts: project them to the OCR
            # text already present in the message. Flash keeps the native media.
            call_messages = (_project_media_for_text(messages)
                             if not (step_cfg or {}).get("vision") else messages)

            # Plan mode only exposes read-only tools; text-only models never receive tools whose
            # results include screenshots (e.g. CUA) because they could not actually see them.
            tools = _tools_for_step(base_tools, step_cfg, mode)
            step_effort = (
                config.normalize_reasoning_effort(
                    reasoning_effort or step_cfg.get("reasoning_effort")
                    or config.DEEPSEEK_REASONING_EFFORT
                )
                if enable_thinking else None
            )

            # Count this exact request with DeepSeek's official tokenizer
            # (including echoed reasoning, tool calls/results and tool schemas).
            # Clamp max_tokens to the real remaining room before every call, and
            # release old tool output if the prompt gets too close to the window.
            _bd = build_usage_breakdown(
                call_messages, tools,
                enable_thinking=enable_thinking, reasoning_effort=step_effort,
            )
            before_budget_messages = call_messages
            call_messages, call_max_tokens = _fit_context(
                step_client, step_cfg, call_messages, max_tokens, zh=zh,
                tools=tools, enable_thinking=enable_thinking,
                reasoning_effort=step_effort,
                prompt_tokens=_bd["total"],
            )
            if call_messages is not before_budget_messages:
                # Keep later iterations and the persisted session on the reduced history.
                messages[:] = call_messages
                _bd = build_usage_breakdown(
                    call_messages, tools,
                    enable_thinking=enable_thinking, reasoning_effort=step_effort,
                )
                persist()
                sse(wfile, {"type": "context_reduced"})

            create_kwargs = dict(
                model=step_cfg["model"],
                messages=call_messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=call_max_tokens,
                stream=True,
                stream_options={"include_usage": True},
                tools=tools,
            )
            if step_cfg.get("kind") == "deepseek":
                # DeepSeek: thinking mode is controlled via the `thinking` extra_body flag.
                # Send `disabled` explicitly when the toggle is off (thinking defaults to on);
                # `reasoning_effort` only applies while thinking is enabled.
                create_kwargs["extra_body"] = {
                    "thinking": {"type": "enabled" if enable_thinking else "disabled"},
                }
                if enable_thinking:
                    create_kwargs["reasoning_effort"] = step_effort

            # Expose the prompt sent to the model this turn so the frontend can show it in the
            # step's collapsible details (bounded preview; the full context stays on the server).
            _preview, _preview_truncated = _prompt_preview(call_messages)
            sse(wfile, {"type": "step_prompt", "index": _iter + 1,
                        "messages": _preview, "truncated": bool(_preview_truncated)})

            # Real-time context breakdown for the frontend context manager.
            sse(wfile, {"type": "context",
                        "system": _bd["system"],
                        "definitions": _bd["definitions"],
                        "tool_calls": _bd["tool_calls"],
                        "conversation": _bd["conversation"],
                        "total": _bd["total"],
                        "window": _context_window(step_cfg),
                        "max_output": call_max_tokens,
                        "source": _bd.get("source", "heuristic_fallback")})

            turn_usage = {
                "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 0,
            }
            try:
                # Degrades automatically when the backend rejects optional parameters, so the
                # agent keeps working with any OpenAI-compatible model.
                stream = _create_compatible(step_client, create_kwargs)
                turn_text, turn_reasoning, tool_acc, turn_usage, turn_first, finish_reason = _consume_stream(
                    stream, wfile, call_start_time, tool_base=tool_base)
                call_completion_time = time.monotonic()
                # Emit the settled provider usage for THIS call immediately after its stream ends,
                # before tool execution. This keeps the session token total and decode throughput
                # aligned with DSH: every call contributes its whole prompt+output, and speed uses
                # only first-token → finish time. Do not fabricate a fallback when usage is absent.
                if turn_usage and (turn_usage.get("total_tokens") or turn_usage.get("completion_tokens")):
                    _emit_usage(
                        wfile, turn_usage, call_start_time, turn_first,
                        model=step_model,
                        model_usages={step_model: dict(turn_usage)},
                        completion_time=call_completion_time,
                    )
            except (BrokenPipeError, ConnectionResetError):
                return  # Client disconnected
            except (APITimeoutError, APIConnectionError):
                sse(wfile, {"type": "error", "message": (("无法连接到模型服务 %s（%s），请检查后端配置" % (step_cfg["name"], step_cfg["base_url"])) if zh else "Cannot connect to model service %s (%s), please check the backend configuration" % (step_cfg["name"], step_cfg["base_url"]))})
                return
            except APIStatusError as e:
                error_text = getattr(e, "message", "") or str(e)
                if (is_context_overflow_error(error_text)
                        and context_recovery_attempts < config.CONTEXT_MAX_RECOVERY_ATTEMPTS):
                    # The provider counts prompt + full completion allowance. If
                    # our reservation was still optimistic, release old tool
                    # output and retry from a fresh step instead of surfacing 400.
                    reduced, changed = reduce_context_now(
                        call_messages, step_cfg, tools,
                        enable_thinking=enable_thinking, reasoning_effort=step_effort,
                    )
                    if changed:
                        context_recovery_attempts += 1
                        messages[:] = reduced
                        persist()
                        sse(wfile, {"type": "context_reduced", "reason": "context_overflow"})
                        continue
                sse(wfile, {"type": "error", "message": (("模型服务返回错误 %s：%s" % (e.status_code, getattr(e, "message", "") or "")) if zh else "Model service returned error %s: %s" % (e.status_code, getattr(e, "message", "") or ""))})
                return

            tool_calls = []
            for idx in sorted(tool_acc):
                tc = tool_acc[idx]
                if not tc["id"]:
                    tc["id"] = "call_" + uuid.uuid4().hex[:12]
                tool_calls.append({
                    "index": tool_base + idx,
                    "id": tc["id"],
                    "name": tc["name"],
                    "arguments": tc["arguments"],
                })

            # Normalize a missing finish_reason (some backends omit it) from the
            # presence of tool calls, so unknown-finish handling only triggers on real values.
            finish = finish_reason or ("tool_calls" if tool_calls else "stop")

            if finish == "length" and tool_calls:
                # The model output was truncated mid-tool-call: never execute a possibly
                # truncated tool call or fall back to json.loads(...) -> {}. Keep the assistant
                # tool_calls message so the following tool error messages form a valid sequence.
                # When the truncation happened while writing a file, the piece was too big for the
                # model's output limit: shrink the piece size and tell the model the new value.
                if any(tc["name"] in _EDIT_TOOL_NAMES for tc in tool_calls):
                    new_size = shrink_edit_chunk_chars()
                else:
                    new_size = get_edit_chunk_chars()
                truncated_note = ("Tool call output was truncated mid-JSON; retrying. "
                                  + _piece_size_hint(new_size))
                content = truncated_note if not turn_text else turn_text.rstrip() + "\n" + truncated_note
                messages.append({
                    "role": "assistant",
                    "content": content,
                    "reasoning_content": turn_reasoning or None,
                    "tool_calls": [
                        {"id": tc["id"], "type": "function",
                         "function": {"name": tc["name"], "arguments": tc["arguments"]}}
                        for tc in tool_calls
                    ],
                })
                for tc in tool_calls:
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": ("Error: model output was truncated mid-tool-call; tool not "
                                    "executed. " + _piece_size_hint(new_size)),
                    })
                tool_base += len(tool_calls)
                continue

            if finish not in ("stop", "tool_calls", "length"):
                fatal_error = "Agent turn ended with unexpected finish_reason: %s" % finish
                break

            if not tool_calls:
                if finish == "length" and truncation_continues < MAX_TRUNCATION_CONTINUES:
                    # The reply was cut off by the output token limit (finish_reason="length"):
                    # keep the partial answer, ask the model to continue in smaller pieces.
                    truncation_continues += 1
                    new_size = shrink_edit_chunk_chars()
                    messages.append({
                        "role": "assistant",
                        "content": turn_text or None,
                        "reasoning_content": turn_reasoning or None,
                    })
                    messages.append({
                        "role": "system",
                        "content": ((config.CONTINUE_SYSTEM_MESSAGE_ZH if zh else config.CONTINUE_SYSTEM_MESSAGE)
                                    + " " + _piece_size_hint(new_size, zh=zh)),
                    })
                    continue
                # Keep the final answer in the persisted session too.  Without this the raw
                # snapshot always stopped at the last tool result, so a history recovered
                # from .sessions could restore the work but never the answer itself.
                if turn_text:
                    messages.append({
                        "role": "assistant",
                        "content": turn_text,
                        "reasoning_content": turn_reasoning or None,
                    })
                    persist()
                break  # No tool calls this turn; the final answer has already been streamed out

            messages.append({
                "role": "assistant",
                "content": turn_text or None,
                "reasoning_content": turn_reasoning or None,
                "tool_calls": [
                    {"id": tc["id"], "type": "function",
                     "function": {"name": tc["name"], "arguments": tc["arguments"]}}
                    for tc in tool_calls
                ],
            })
            # Snapshot the tool-call turn before executing its tools.  A long tool batch or a
            # crash in the middle must not lose the reasoning/tool step that just completed.
            persist()

            # If this turn includes tools that add/delete/modify files, and no auto checkpoint has been created yet in this session,
            # snapshot the current folder first so the user can later restore to the pre-modification state with one click.
            if (get_auto_checkpoint_enabled() and not auto_checkpoint_done and
                    any(checkpoints._tool_call_modifies(tc["name"], tc["arguments"]) for tc in tool_calls)):
                try:
                    cp = checkpoints._create_checkpoint(folder, None, auto=True)
                    auto_checkpoint_done = True
                    sse(wfile, {"type": "checkpoint", "checkpoint": cp})
                except Exception as e:
                    sse(wfile, {"type": "checkpoint_error", "message": str(e)})

            dead_loop_detected = False
            turn_tool_results = []
            used_computer = any(tc["name"] in CUA_TOOL_NAMES for tc in tool_calls)
            for tc in tool_calls:
                if _is_cancelled(run_id):
                    stopped = True
                    break
                try:
                    args = json.loads(tc["arguments"] or "{}")
                except (json.JSONDecodeError, ValueError):
                    args = {}

                # Dead-loop detection: if the exact same (tool_name, sha256(arguments)) tuple
                # appears three times within the last-six-tool window, nudge the model instead
                # of letting it loop forever.
                call_sig = (tc["name"], hashlib.sha256((tc["arguments"] or "").encode("utf-8")).hexdigest())
                recent_tool_calls.append(call_sig)
                if len(recent_tool_calls) > 6:
                    recent_tool_calls = recent_tool_calls[-6:]
                if recent_tool_calls.count(call_sig) >= 3:
                    # Defer the reminder until after this turn's tool results are appended:
                    # the API rejects an assistant tool_calls message that is not immediately
                    # followed by the matching tool messages.
                    dead_loop_detected = True
                    recent_tool_calls = []

                executed = False  # Whether the tool body really ran (errors of it shrink the piece size)
                try:
                    if tc["name"] == "ask_user":
                        result = interactive_tools.tool_ask_user(args, wfile)
                    elif tc["name"] == "progress_write":
                        result = _agent_progress_write(args, wfile, run_id)
                    elif tc["name"] == "route_model" and router is not None:
                        result = router.request_model(args.get("model"), args.get("reason"))
                    elif tc["name"] == "visual_test":
                        # Read-only captures are auto-approved; starting an app or driving
                        # interaction steps needs approval outside Agent mode (and is refused
                        # in Plan mode).
                        perm = _effective_permission(mode, tc["name"], args)
                        if perm == "plan":
                            result = ("Error: plan mode is read-only; visual_test with a command "
                                      "or interaction steps is not allowed.")
                        elif perm == "auto":
                            result = _agent_visual_test(args, wfile, root)
                        else:
                            command, description = interactive_tools._approval_display("visual_test", args)
                            status, _final = interactive_tools._request_approval(
                                wfile, command, description, "visual_test", "tool",
                                pending_ids=pending_approval_ids)
                            if status == "hard_blocked":
                                result = "Error: this action matches a hard-block pattern and will never be executed."
                            elif status != "approved":
                                result = "The user rejected the action; not executed: visual_test"
                            else:
                                result = _agent_visual_test(args, wfile, root)
                    else:
                        if (tc["name"] in CUA_TOOL_NAMES
                                and (mode == "plan"
                                     or not (step_cfg or {}).get("vision")
                                     or not config.COMPUTER_USE_ENABLED)):
                            result = (
                                "Error: computer_use is not available in this step (Plan mode, a "
                                "text-only model, or computer use is disabled). "
                                "Do not claim to have operated the desktop."
                            )
                            sse(wfile, {"type": "tool_result", "index": tc["index"],
                                        "name": tc["name"], "result": result})
                            turn_tool_results.append(result)
                            messages.append({
                                "role": "tool", "tool_call_id": tc["id"],
                                "content": result,
                            })
                            continue
                        perm = _effective_permission(mode, tc["name"], args)
                        if perm == "plan":
                            result = "Error: plan mode is read-only; tool %s is not allowed." % tc["name"]
                        elif tc["name"] in COMMAND_TOOL_NAMES:
                            result = _agent_execute_command_tool(tc["name"], args, root, wfile, mode=mode,
                                                                 pending_ids=pending_approval_ids)
                        else:
                            guard = _read_before_write_check(tc["name"], args, root, read_paths)
                            if guard is not None:
                                result = guard
                            elif perm == "auto":
                                result = _agent_execute_tool(
                                    tc["name"], args, root, wfile=wfile,
                                    pending_ids=pending_approval_ids, run_id=run_id)
                                executed = True
                                if tc["name"] == "read_file" and not result.startswith("Error:"):
                                    try:
                                        target = file_tools._safe_resolve(root, (args.get("path") or "").strip())
                                        read_paths.add(str(target.resolve()))
                                    except Exception:
                                        pass
                            else:
                                result = _agent_execute_approved_tool(tc["name"], args, root, wfile,
                                                                      pending_ids=pending_approval_ids)
                                executed = True
                except (BrokenPipeError, ConnectionResetError):
                    return  # Client disconnected
                except Exception as e:
                    # A single failing step must not abort the whole agent loop: report the
                    # error as the tool result so the model can recover in the next turn.
                    result = "Tool execution error (%s): %s" % (tc["name"], e)
                    executed = True

                # After a successful write/edit the agent owns that content, so the next pieces
                # (append / follow-up edits) are not blocked by the read-before-write guardrail.
                if (executed and tc["name"] in _EDIT_TOOL_NAMES and isinstance(result, str)
                        and not result.startswith("Error:")):
                    try:
                        read_paths.add(str(file_tools._safe_resolve(
                            root, (args.get("path") or "").strip()).resolve()))
                    except Exception:
                        pass

                # A failing write/edit piece usually means the piece was too large for the model
                # (or for the tool): lower the global piece size so the retry uses smaller pieces.
                if (executed and tc["name"] in _EDIT_TOOL_NAMES
                        and isinstance(result, str) and result.startswith("Error:")):
                    new_size = shrink_edit_chunk_chars()
                    if zh:
                        result = "%s\n[片段大小已自动降低为 %d 个字符。%s]" % (
                            result, new_size, _piece_size_hint(new_size, zh=True))
                    else:
                        result = "%s\n[The piece size was reduced automatically to %d characters. %s]" % (
                            result, new_size, _piece_size_hint(new_size))
                artifact = getattr(result, "artifact", None)
                if artifact:
                    try:
                        sse(wfile, {"type": "media_artifact", "artifact": artifact})
                    except (BrokenPipeError, ConnectionResetError):
                        return
                try:
                    _emit_tool_usage(lambda ev: sse(wfile, ev), tc["name"], result, tc["index"])
                except (BrokenPipeError, ConnectionResetError):
                    return
                # Stream any file changes (red/green diff appendix) captured by the file tools.
                for change in file_tools.drain_changes():
                    sse(wfile, {"type": "file_change", "change": change})
                result_images = list(getattr(result, "images", None) or [])
                result_event = {
                    "type": "tool_result", "index": tc["index"], "name": tc["name"],
                    "result": result,
                }
                if result_images:
                    result_event["images"] = [
                        {"path": img.get("path"), "caption": img.get("caption", "")}
                        for img in result_images if isinstance(img, dict)
                    ]
                sse(wfile, result_event)
                turn_tool_results.append(result)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": _tool_message_content(result, result_images),
                })
                # Persist each completed tool result (and progress_write changes) so the raw
                # session file is a usable incremental backup while the run is still going.
                persist()
                if result_images:
                    _prune_computer_screenshots(
                        messages, config.COMPUTER_USE_CONTEXT_SCREENSHOTS)

            # Auto escalation: a failed Flash step is retried on Pro on the next iteration.
            # Never escalate a CUA step to Pro: Pro has no native vision and cannot continue
            # screenshot-driven desktop work.  CUA stays on Flash for this step.
            if router is not None and not stopped and not used_computer:
                _failed = any(
                    isinstance(r, str) and (
                        r.startswith("Error:")
                        or "Tests failed" in r
                        or "could not run" in r
                        or "Traceback (most recent call last)" in r)
                    for r in turn_tool_results)
                router.note_turn(step_model, _failed)

            if dead_loop_detected and not stopped:
                messages.append({
                    "role": "system",
                    "content": ("你似乎在重复相同的操作。请停止，总结你已尝试的方法，"
                                "并用 ask_user 与用户确认下一步如何进行。" if zh
                                else "You appear to be repeating the same action. Stop, summarize "
                                     "what you have tried, and use ask_user to check with the user "
                                     "how to proceed."),
                })

            tool_base += len(tool_calls)
            if stopped:
                break
        else:
            # The loop finished without the model giving a final answer (max attempts reached).
            exhausted = True
    except (BrokenPipeError, ConnectionResetError):
        return  # Client disconnected; stop immediately
    except Exception as e:
        # An unexpected error (e.g. a tool step raised) must not silently kill the stream,
        # otherwise the frontend drops the in-progress conversation. Report it and finish gracefully.
        fatal_error = ("Agent 运行失败：" if zh else "Agent run failed: ") + str(e)
    finally:
        _unregister_cancel(run_id)
        computer_tools.drop_run(run_id)
        persist()
        release_generation_slot()

    if fatal_error is None and exhausted:
        fatal_error = (
            ("Agent 模式在未给出最终答案的情况下达到了最大尝试次数（%d）。"
             "已执行的步骤均已保留；你可以从这里继续。") if zh else
            ("Agent mode reached the maximum number of attempts (%d) without producing a final answer. "
             "The steps already performed are preserved; you can continue from here.")
        ) % get_agent_max_iters()

    if fatal_error is not None:
        try:
            sse(wfile, {"type": "error", "message": fatal_error})
        except (BrokenPipeError, ConnectionResetError):
            return

    # Close any phase still marked in_progress when the run ends, otherwise the UI keeps its
    # spinner forever (the plan header already says Completed). A stopped/failed run marks the
    # dangling phase blocked instead of completed.
    _final_phases = _close_open_phases(
        run_id, stopped=stopped, failed=fatal_error is not None)
    if _final_phases:
        persist()
        try:
            sse(wfile, {"type": "progress", "phases": _final_phases})
        except (BrokenPipeError, ConnectionResetError):
            pass

    sse(wfile, {"type": "done", "stopped": True} if stopped else {"type": "done"})
