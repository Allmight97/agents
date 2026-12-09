import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "link-skills.sh"
SKILLS = ROOT / "plugins" / "personal-skills" / "skills"


def snapshot(path: Path) -> dict[str, tuple]:
    entries = {}
    for child in path.iterdir():
        info = child.lstat()
        target = os.readlink(child) if stat.S_ISLNK(info.st_mode) else None
        entries[child.name] = (stat.S_IFMT(info.st_mode), info.st_ino, info.st_mtime_ns, target)
    return entries


class LinkSkillsTests(unittest.TestCase):
    def run_script(self, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            env={**os.environ, "HOME": str(home)},
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

    def skill_names(self) -> list[str]:
        return sorted(p.name for p in SKILLS.iterdir() if p.is_dir())

    def test_dry_run_creates_nothing_then_real_run_is_idempotent(self):
        names = self.skill_names()
        self.assertIn("whathappened", names)
        self.assertIn("cua-driver-setup", names)
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            agents = home / ".agents"
            dest = agents / "skills"
            lock = agents / ".skill-lock.json"
            agents.mkdir()
            dest.mkdir()
            lock.write_text('{"keep": true}\n')
            (dest / "cua-driver").mkdir()
            (dest / "cua-driver" / "SKILL.md").write_text("vendor\n")
            (dest / "rex").mkdir()
            (dest / "good-css").write_text("stale\n")

            dry = self.run_script(home, "--dry-run")
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertTrue(dry.stdout)
            self.assertEqual(lock.read_text(), '{"keep": true}\n')
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ["cua-driver", "good-css", "rex"])
            self.assertFalse((dest / names[0]).exists())

            first = self.run_script(home)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertEqual(lock.read_text(), '{"keep": true}\n')
            self.assertTrue((dest / "cua-driver" / "SKILL.md").is_file())
            self.assertTrue((dest / "rex").is_dir())
            self.assertEqual((dest / "good-css").read_text(), "stale\n")
            for name in names:
                link = dest / name
                self.assertTrue(link.is_symlink(), name)
                self.assertEqual(os.readlink(link), str(SKILLS / name))

            before = snapshot(dest)
            lock_stat = lock.stat()
            second = self.run_script(home)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(second.stdout, "")
            self.assertEqual(snapshot(dest), before)
            self.assertEqual(lock.stat().st_mtime_ns, lock_stat.st_mtime_ns)
            self.assertEqual(lock.read_text(), '{"keep": true}\n')

    def test_real_directory_is_left_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            dest = home / ".agents" / "skills"
            dest.mkdir(parents=True)
            blocker = dest / "whathappened"
            blocker.mkdir()
            marker = blocker / "do-not-delete"
            marker.write_text("keep\n")
            (dest / "cua-driver").mkdir()

            result = self.run_script(home)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("warning:", result.stderr)
            self.assertTrue(blocker.is_dir())
            self.assertFalse(blocker.is_symlink())
            self.assertEqual(marker.read_text(), "keep\n")
            self.assertTrue((dest / "cua-driver").is_dir())
            self.assertFalse((dest / "cua-driver").is_symlink())
            setup = dest / "cua-driver-setup"
            self.assertTrue(setup.is_symlink())
            self.assertEqual(os.readlink(setup), str(SKILLS / "cua-driver-setup"))

    def test_wrong_symlink_is_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            dest = home / ".agents" / "skills"
            dest.mkdir(parents=True)
            elsewhere = home / "elsewhere"
            elsewhere.mkdir()
            link = dest / "whathappened"
            link.symlink_to(elsewhere)
            result = self.run_script(home)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), str(SKILLS / "whathappened"))
            self.assertTrue(elsewhere.is_dir())


if __name__ == "__main__":
    unittest.main()
