"""TASK-181: worker worktree pre-commit hook blocks forbidden files and type bypasses."""

import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DISPATCH_SCRIPT = REPO_ROOT / "scripts" / "dispatch-worker.sh"
TEST_WIRING_SCRIPT = REPO_ROOT / "scripts" / "test-wiring.sh"
START_MARKER = "# AMASE_PRECOMMIT_HOOK_START"
END_MARKER = "# AMASE_PRECOMMIT_HOOK_END"


def _extract_hook_installer() -> str:
    lines = DISPATCH_SCRIPT.read_text(encoding="utf-8").splitlines()
    capturing = False
    block: list[str] = []
    for line in lines:
        if line.strip() == START_MARKER:
            capturing = True
            continue
        if line.strip() == END_MARKER and capturing:
            break
        if capturing:
            block.append(line)
    assert block, "Could not locate pre-commit hook installer in dispatch-worker.sh"
    return "\n".join(block) + "\n"


def _extract_test_wiring_hook() -> str:
    lines = TEST_WIRING_SCRIPT.read_text(encoding="utf-8").splitlines()
    start = None
    for idx, line in enumerate(lines):
        if line.strip().startswith('cat > "$MAIN_HOOK"') and "<<'HOOK'" in line:
            start = idx + 1
            break
    assert start is not None, "Could not locate pre-commit hook heredoc in test-wiring.sh"
    block: list[str] = []
    for line in lines[start:]:
        if line.strip() == "HOOK":
            break
        block.append(line)
    assert block, "Pre-commit hook heredoc in test-wiring.sh is empty"
    return "\n".join(block) + "\n"


class TestWorkerPrecommitHook(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp(prefix="amase-precommit-test-")
        self.repo = Path(self.tmpdir) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo, check=True)
        (self.repo / "README.md").write_text("test\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo, check=True, capture_output=True)
        self._install_hook()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _install_hook(self) -> Path:
        installer = Path(self.tmpdir) / "install_hook.sh"
        installer.write_text(
            _extract_hook_installer() + '\ninstall_precommit_hook "$1"\n',
            encoding="utf-8",
        )
        result = subprocess.run(
            ["bash", str(installer), str(self.repo)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        self.assertTrue(hook.is_file())
        self.assertTrue(os.stat(hook).st_mode & stat.S_IXUSR)
        return hook

    def _stage(self, relpath: str, content: str, force: bool = False) -> None:
        target = self.repo / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        cmd = ["git", "add"]
        if force:
            cmd.append("-f")
        cmd.append(relpath)
        subprocess.run(cmd, cwd=self.repo, check=True, capture_output=True)

    def _commit(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "commit", "-m", "test commit"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_dispatcher_installs_hook_in_worktree(self) -> None:
        source = DISPATCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIn('install_precommit_hook "$WORKTREE"', source)

    def test_blocks_ts_ignore(self) -> None:
        self._stage("src/app.ts", "// @ts-ignore\nconst value: number = readValue();\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_blocks_as_any(self) -> None:
        self._stage("src/app.ts", "const value = readValue() as any;\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_blocks_env_file(self) -> None:
        self._stage(".env", "API_KEY=secret\n", force=True)
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(".env", result.stderr)

    def test_blocks_env_variant_file(self) -> None:
        self._stage(".env.production", "API_KEY=secret\n", force=True)
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_allows_clean_staged_file(self) -> None:
        self._stage("src/clean.ts", "export const answer: number = 42;\n")
        result = self._commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_blocks_large_diff_with_type_bypass(self) -> None:
        lines = ["const x = y as any;"] + [f"const v{i} = {i};" for i in range(20000)]
        self._stage("src/large.ts", "\n".join(lines) + "\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_blocks_large_diff_with_bypass_at_end(self) -> None:
        lines = [f"const v{i} = {i};" for i in range(20000)]
        lines.append("// @ts-ignore")
        self._stage("src/large-end.ts", "\n".join(lines) + "\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_blocks_whitespace_variant_of_as_any(self) -> None:
        self._stage("src/space.ts", "const value = readValue() as  any;\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_allows_has_any_false_positive(self) -> None:
        self._stage("src/word.ts", "const msg = 'has any value';\n")
        result = self._commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_blocks_additional_extensions(self) -> None:
        self._stage("src/mod.mts", "export const x = getX() as any;\n")
        result = self._commit()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("BLOCKED", result.stderr)

    def test_blocks_deletion_of_red_zone_files(self) -> None:
        for relpath in (".amase/scope.md", "package.json", ".env"):
            self._stage(relpath, "protected\n", force=True)
            subprocess.run(
                ["git", "commit", "--no-verify", "-m", f"baseline {relpath}"],
                cwd=self.repo,
                check=True,
                capture_output=True,
            )
            subprocess.run(["git", "rm", "-q", relpath], cwd=self.repo, check=True, capture_output=True)
            result = self._commit()
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("BLOCKED", result.stderr)
            self.assertIn(relpath, result.stderr)
            subprocess.run(["git", "reset", "--hard", "-q", "HEAD"], cwd=self.repo, check=True, capture_output=True)


class TestTestWiringPrecommitHook(TestWorkerPrecommitHook):
    def _install_hook(self) -> Path:
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(_extract_test_wiring_hook(), encoding="utf-8")
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
        return hook

    def test_hook_runs_after_injection_without_premature_exit(self) -> None:
        lines = TEST_WIRING_SCRIPT.read_text(encoding="utf-8").splitlines()
        terminator = next(
            idx
            for idx, line in enumerate(lines)
            if line.strip() == "HOOK"
            and any(
                prev.strip().startswith('cat > "$MAIN_HOOK"') and "<<'HOOK'" in prev
                for prev in lines[max(0, idx - 60):idx]
            )
        )
        tail = lines[terminator + 1:]
        chmod_idx = next(
            (idx for idx, line in enumerate(tail) if 'chmod +x "$MAIN_HOOK"' in line),
            None,
        )
        self.assertIsNotNone(chmod_idx, "test-wiring.sh must chmod the injected hook")
        assert chmod_idx is not None
        for line in tail[:chmod_idx]:
            self.assertNotEqual(line.strip(), "exit 0", "test-wiring.sh must not exit before chmod")
        self.assertIn("Test-wiring simulation complete.", "\n".join(tail[chmod_idx:]))

    def test_allows_removal_of_type_bypass_line(self) -> None:
        self._stage("src/old.ts", "const value = readValue() as any;\n")
        subprocess.run(
            ["git", "commit", "--no-verify", "-m", "baseline bypass"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        )
        subprocess.run(["git", "rm", "-q", "src/old.ts"], cwd=self.repo, check=True, capture_output=True)
        result = self._commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
