#!/usr/bin/env python3
"""PreToolUse guard for files that agents read as instructions.

Edit, Write, MultiEdit: the first edit per session and file that adds wording
is sent back to the model with criteria.txt; after that each one asks the
owner, with the added lines in the prompt. Deleting or moving lines passes.
Bash, Monitor: a shell write to such a file is sent back to Edit or Write,
because a shell command does not show the owner the resulting text.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path

NAMES = {"claude.md", "claude.local.md", "agents.md", "agents.override.md", "skill.md"}
NOT_GUIDANCE = {"readme.md", "third_party_notices.md", "license.md", "changelog.md"}
GUIDANCE_DIR = re.compile(r"/skills/[^/]+/|/\.claude/(rules|commands|agents|output-styles)/")
MENTION = re.compile(r"(claude(\.local)?|agents(\.override)?|skill)\.md|\bskills/|\.claude/(rules|commands|agents)", re.I)
SCRIPT_WRITE = re.compile(r"write_text|writeFile|\.write\(|File\.write|open\([^)]*['\"][wax]\+?b?['\"]")
INTERPRETER = re.compile(r"^(python[\d.]*|node|bun|deno|ruby|perl)$")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.S | re.M)
SHOWN_CHARS = 1500


def is_instruction(path: str, cwd: str) -> bool:
    full = os.path.join(cwd, os.path.expanduser(path))
    return any(_is_instruction(p) for p in {os.path.normpath(full), os.path.realpath(full)})


def _is_instruction(path: str) -> bool:
    lower = path.lower()
    name = os.path.basename(lower)
    temp_roots = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")
    if lower.startswith(temp_roots) or "/node_modules/" in lower:
        return False
    if name in NAMES:
        return True
    return name.endswith(".md") and name not in NOT_GUIDANCE and bool(GUIDANCE_DIR.search(lower))


def new_content(tool: str, given: dict, old: str) -> str:
    if tool == "Write":
        return given.get("content", "")
    text = old
    for edit in given.get("edits") or [given]:
        count = -1 if edit.get("replace_all") else 1
        text = text.replace(edit.get("old_string", ""), edit.get("new_string", ""), count)
    return text


def added_lines(old: str, new: str) -> list[str]:
    kept = {line.strip() for line in old.splitlines()}
    return [line.rstrip() for line in new.splitlines() if line.strip() and line.strip() not in kept]


def shell_target(command: str, cwd: str) -> str | None:
    """The instruction file a shell command writes, as far as its text shows."""
    if not MENTION.search(command + cwd):
        return None
    lexer = shlex.shlex(HEREDOC.sub(r"\3\n", command).replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()

    def hit(token: str) -> bool:
        for name, value in re.findall(r"\b(\w+)=['\"]?([^\s'\";]+)", command):
            token = token.replace(f"${{{name}}}", value).replace(f"${name}", value)
        return is_instruction(token.replace("$HOME", "~"), cwd)

    segment: list[str] = []
    for i, token in enumerate(tokens + [";"]):
        following = tokens[i + 1] if i + 1 < len(tokens) else ""
        if re.fullmatch(r"&?>{1,2}[|&]?", token):
            if hit(following):
                return following
        if token and set(token) <= set(";|&()"):
            target = segment_target(segment, hit, command)
            if target:
                return target
            if segment[:1] == ["cd"] and len(segment) > 1:
                cwd = os.path.join(cwd, os.path.expanduser(segment[1]))
            segment = []
        else:
            segment.append(token)
    return None


def segment_target(segment: list[str], hit, command: str) -> str | None:
    while segment and (segment[0] in {"sudo", "command", "env"} or re.match(r"^\w+=", segment[0])):
        segment = segment[1:]
    if not segment:
        return None
    program = os.path.basename(segment[0])
    args = [a for a in segment[1:] if not a.startswith("-")]
    flags = [a for a in segment[1:] if a.startswith("-")]
    in_place = any(f.startswith("--in-place") or re.match(r"^-[a-zA-Z]*i", f) for f in flags)
    if program == "tee" or (program in {"sed", "gsed", "perl", "ruby"} and in_place):
        return next((a for a in args if hit(a)), None)
    if program in {"cp", "mv", "ln", "install", "rsync"} and args and hit(args[-1]):
        return args[-1]
    if INTERPRETER.match(program) and SCRIPT_WRITE.search(command):
        found = MENTION.search(command)
        return found.group(0) if found else None
    return None


def first_time(session: str, path: str) -> bool:
    root = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(tempfile.gettempdir(), "instruction-guard")
    key = hashlib.sha256(f"{session}\0{path}".encode()).hexdigest()[:24]
    seen = Path(root) / "seen"
    seen.mkdir(parents=True, exist_ok=True)
    try:
        (seen / key).touch(exist_ok=False)
    except FileExistsError:
        return False
    return True


def decide(event: dict) -> tuple[str, str] | None:
    tool, given, cwd = event.get("tool_name", ""), event.get("tool_input") or {}, event.get("cwd") or os.getcwd()
    if tool in {"Bash", "Monitor"}:
        target = shell_target(given.get("command") or "", cwd)
        return target and ("deny", f"This shell command writes an instruction file ({target}). Make the change with Edit or Write, so the owner can see the exact wording first.")
    path = given.get("file_path") or ""
    if not path or not is_instruction(path, cwd):
        return None
    full = Path(cwd, os.path.expanduser(path))
    old = full.read_text(errors="replace") if full.is_file() else ""
    added = added_lines(old, new_content(tool, given, old))
    if not added:
        return None
    if first_time(event.get("session_id") or "", os.path.realpath(full)):
        return "deny", (Path(__file__).parents[1] / "criteria.txt").read_text().strip()
    text = "\n".join(f"+ {line}" for line in added)
    if len(text) > SHOWN_CHARS:
        text = f"{text[:SHOWN_CHARS]}\n... cut here; {len(added)} new lines in all"
    return "ask", f"New wording for {path}:\n{text}"


def main() -> None:
    raw = sys.stdin.read()
    try:
        decision = decide(json.loads(raw))
    except Exception as error:  # a broken guard must not let wording through unseen
        decision = ("ask", f"instruction-guard failed ({error!r}); check this change yourself.") if MENTION.search(raw) else None
    if decision:
        output = {"hookEventName": "PreToolUse", "permissionDecision": decision[0], "permissionDecisionReason": decision[1]}
        print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
