---
name: cua-surfaces
description: "Map every Cua control surface on a machine before operating it. Use when a task means operating a computer: driving a desktop or native app, clicking, typing, screenshots, windows or menus, browser automation, or running work on another computer, a sandbox, or a Space."
---

# Cua surfaces

Cua ships two CLIs. Their own guidance outranks this file.

- `cua-driver` drives the GUI of the machine it runs on (macOS, Windows, Linux): apps, windows, menus, accessibility trees, browser tabs, clipboard, screenshots, and recordings.
- `cua` runs sandboxes, Spaces, the shared Cua Volume, other computers, and one-shot actions on a selected target.

1. Check which CLIs exist: `command -v cua-driver cua`. If neither does, this skill is done.
2. Load Cua's guidance for the surface the task needs, from the first source that exists:
   - installed skills: `cua-driver`, `cua-sandboxes`, `cua-spaces`, `cua-volume`, `supercomputer`;
   - the `get_guide` tool on the cua-driver MCP server;
   - the pack at `cua-driver skills path` (its `SKILL.md` and linked files), and `cua --help` with `cua <command> --help`.
3. List the live tools with `cua-driver list-tools` and `cua --help`. Choose each step's tool from that list. When a Cua tool and a generic screenshot or keystroke tool can both do a step, use the Cua tool.
4. When this harness has no `cua-driver` skill, tell the user what `cua-driver skills status` reports; `cua-driver skills install` links the pack for every detected agent.

Done when Cua's guidance for the task's surface is loaded and every step uses a tool from the live list.
