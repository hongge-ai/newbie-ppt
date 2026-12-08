"""Verify the checkout's launcher entry points without installing or starting a service."""

import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PS1 = ROOT / "scripts/start_windows.ps1"


class LauncherTests(unittest.TestCase):
    def test_entry_points(self):
        for path in (ROOT / "start.bat", PS1, ROOT / "start.sh"):
            with self.subTest(path=path):
                self.assertTrue(path.is_file())

    @unittest.skipUnless(os.name == "nt", "Windows PowerShell only")
    def test_powershell_syntax(self):
        script = (
            "$tokens = $errors = $null; "
            "[void][System.Management.Automation.Language.Parser]::ParseFile("
            "(Resolve-Path 'scripts/start_windows.ps1'), [ref]$tokens, [ref]$errors); "
            "if ($errors.Count) { $errors; exit 1 }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", script], cwd=ROOT, check=True)

    @unittest.skipUnless(os.name == "nt", "Windows PowerShell only")
    def test_windows_check_only(self):
        for command in (
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1)],
            [str(ROOT / "start.bat")],
        ):
            with self.subTest(command=command):
                result = subprocess.run(
                    [*command, "-CheckOnly"], capture_output=True, timeout=30, check=True
                )
                self.assertIn("环境检查完成", result.stdout.decode("utf-8"))

    @unittest.skipUnless(shutil.which("bash"), "Bash unavailable")
    def test_bash_syntax(self):
        bash = shutil.which("bash")
        if os.name == "nt" and Path(bash).parent.name.lower() == "system32":
            # A WSL forwarding stub can be present even without a Linux distribution.
            git = shutil.which("git")
            if git:
                git_bash = Path(git).resolve().parents[1] / "bin/bash.exe"
                if git_bash.is_file():
                    bash = str(git_bash)
        subprocess.run([bash, "-n", "start.sh"], cwd=ROOT, check=True)


if __name__ == "__main__":
    unittest.main()
