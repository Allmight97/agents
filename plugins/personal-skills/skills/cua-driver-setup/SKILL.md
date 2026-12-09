---
name: cua-driver-setup
description: "Install or refresh the official cua-driver skill pack, then load that installed skill. Use when cua-driver is missing or stale, or the user asks to set up Cua Driver skills."
---

# cua-driver setup

The official pack ships with cua-driver (upstream trycua/cua
`libs/cua-driver/rust/Skills/cua-driver`). Do not vendor that pack into this
repository.

1. Check the CLI: `cua-driver --version`. Stop if the binary is missing.
2. Install with `cua-driver skills install`, or refresh with `cua-driver skills update`.
3. Load the installed `cua-driver` skill and follow it for the GUI task.

Done when the installed `cua-driver` skill is loaded.
