"""Feeds PreToolUse JSON to guard.py and checks the decision."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parents[1] / "scripts" / "guard.py"


class Guard(unittest.TestCase):
    def setUp(self):
        # Under home, because the guard ignores the OS temp directory.
        temp = tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rules = self.root / "AGENTS.md"
        self.rules.write_text("# Rules\n\n- Keep one.\n- Keep two.\n")

    def run_guard(self, tool, **given):
        event = {"session_id": "s", "cwd": str(self.root), "tool_name": tool, "tool_input": given}
        env = {**os.environ, "CLAUDE_PLUGIN_DATA": str(self.root / "data")}
        result = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(event), capture_output=True, text=True, env=env, check=True)
        if not result.stdout:
            return "pass", ""
        output = json.loads(result.stdout)["hookSpecificOutput"]
        return output["permissionDecision"], output["permissionDecisionReason"]

    def edit(self, old, new, path=None):
        return self.run_guard("Edit", file_path=str(path or self.rules), old_string=old, new_string=new)

    def test_criteria_first_then_owner_sees_exact_wording(self):
        decision, reason = self.edit("- Keep two.", "- Keep two.\n- Never use subagents.")
        self.assertEqual(decision, "deny")
        self.assertIn("The owner asked in chat", reason)
        decision, reason = self.edit("- Keep two.", "- Keep two.\n- Never use subagents.")
        self.assertEqual(decision, "ask")
        self.assertIn("+ - Never use subagents.", reason)
        self.assertNotIn("Keep one", reason)

    def test_deleting_or_moving_lines_passes(self):
        self.assertEqual(self.edit("- Keep one.\n", "")[0], "pass")
        self.assertEqual(self.edit("- Keep one.\n- Keep two.", "- Keep two.\n- Keep one.")[0], "pass")

    def test_write_shows_only_new_lines_and_says_when_cut(self):
        body = self.rules.read_text() + "\n".join(f"- Added rule number {i}." for i in range(200))
        self.run_guard("Write", file_path=str(self.rules), content=body)
        decision, reason = self.run_guard("Write", file_path=str(self.rules), content=body)
        self.assertEqual(decision, "ask")
        self.assertIn("200 new lines in all", reason)

    def test_which_files_count(self):
        for name in ["CLAUDE.md", "claude.md", "sub/AGENTS.md", "skills/x/SKILL.md", "skills/x/MECHANICS.md", ".claude/rules/a.md"]:
            self.assertEqual(self.run_guard("Write", file_path=str(self.root / name), content="new")[0], "deny", name)
        for name in ["README.md", "docs/plan.md", "skills/x/README.md", "skills/x/run.py", "node_modules/a/AGENTS.md"]:
            self.assertEqual(self.run_guard("Write", file_path=str(self.root / name), content="new")[0], "pass", name)
        self.assertEqual(self.run_guard("Write", file_path="/tmp/CLAUDE.md", content="new")[0], "pass")

    def test_symlink_to_an_instruction_file(self):
        link = self.root / "notes.md"
        link.symlink_to(self.rules)
        self.assertEqual(self.edit("- Keep two.", "- New.", link)[0], "deny")

    def test_shell_writes_go_back_to_edit(self):
        for command in [
            "echo '- rule' >> AGENTS.md",
            "cat > ~/.claude/CLAUDE.md <<'EOF'\n- rule\nEOF",
            "cat <<EOF | tee -a sub/AGENTS.md\nrule\nEOF",
            "sed -i '' 's/a/b/' AGENTS.md",
            "sed -Ei 's/a/b/' AGENTS.md",
            "cd /x && sed --in-place 's/a/b/' claude.md",
            "cp /tmp/new.md AGENTS.md",
            "F=AGENTS.md; echo x >> $F",
            "echo x >> $HOME/.claude/CLAUDE.md",
            "cd skills/x && echo x >> NOTES.md",
            "python3 - <<'EOF'\nfrom pathlib import Path\nPath('AGENTS.md').write_text('x')\nEOF",
        ]:
            self.assertEqual(self.run_guard("Bash", command=command)[0], "deny", command)

    def test_shell_reads_pass(self):
        for command in [
            "cat AGENTS.md 2>/dev/null",
            "grep -n rule AGENTS.md > /tmp/out.txt",
            "sed -n '1,20p' CLAUDE.md",
            "cp AGENTS.md /tmp/backup.md",
            "git commit -m 'write > AGENTS.md' AGENTS.md",
            "git checkout main -- AGENTS.md",
            "rm sub/AGENTS.md",
            "cat > notes.txt <<'EOF'\necho x > AGENTS.md\nEOF",
            "python3 -c \"print(open('AGENTS.md').read())\"",
            "ls skills/ > $OUT/list.txt",
            "wc -l AGENTS.md && echo done > out.txt",
        ]:
            self.assertEqual(self.run_guard("Bash", command=command)[0], "pass", command)

    def test_a_broken_guard_asks(self):
        event = json.dumps({"tool_name": "Edit", "tool_input": "AGENTS.md"})
        result = subprocess.run([sys.executable, str(GUARD)], input=event, capture_output=True, text=True)
        self.assertIn('"ask"', result.stdout)


if __name__ == "__main__":
    unittest.main()
