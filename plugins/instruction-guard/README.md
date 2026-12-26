# instruction-guard

A command hook for Claude Code that keeps wording the owner did not ask for out
of the files agents read as instructions.

When an edit adds wording to one of those files:

1. The first time in a session for that file, the edit goes back to the model
   with `criteria.txt`. The model drops wording the owner did not ask for, or
   resends it.
2. After that, every edit that adds wording asks the owner, and the prompt shows
   only the added lines.

Edits that only delete or move lines pass. Shell commands that write one of
these files (`>>`, `tee`, `sed -i`, `cp`, an inline script) go back to Edit or
Write, because a shell command does not show the resulting text.

Covered: `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, `AGENTS.override.md`,
`SKILL.md`, other `.md` files inside a skill folder, and `.claude/rules`,
`commands`, `agents` and `output-styles`.

Not covered:

- Auto memory. Claude writes it often, and a prompt each time would train the
  owner to approve without reading.
- Files in the OS temp directory or `node_modules`.
- `git checkout`, `git merge` and scripts whose command line does not name the
  file.
- Codex, and MCP tools that write files.

To change what the model checks, edit `criteria.txt`. In a non-interactive run
(`claude -p`) nobody can answer the prompt, so the edit is refused.

Test: `python3 plugins/instruction-guard/tests/test_guard.py`.
