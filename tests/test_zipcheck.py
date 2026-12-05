import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ZipcheckTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.directory = Path(temp_dir.name)

    def make_zip(self, name, entries):
        path = self.directory / name
        with zipfile.ZipFile(path, "w") as archive:
            for entry in entries:
                archive.writestr(entry, b"")
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "zipcheck", *map(str, args)],
            cwd=PROJECT_ROOT, capture_output=True, text=True, check=False,
        )

    def test_clean_zip_with_repeated_required_paths(self):
        archive = self.make_zip("release.zip", ["README.md", "app/config.json"])
        result = self.run_cli(archive, "--require", "README.md", "--require", "app/config.json")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_forbidden_paths_at_different_depths(self):
        archive = self.make_zip(
            "release.zip", ["z/app/.git/config", "app/deep/.env", ".git", ".env"]
        )
        result = self.run_cli(archive)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.splitlines(), [
            "violation: '.env': contains a .env path component",
            "violation: '.git': contains a .git path component",
            "violation: 'app/deep/.env': contains a .env path component",
            "violation: 'z/app/.git/config': contains a .git path component",
        ])

    def test_example_names_are_allowed(self):
        archive = self.make_zip(
            "release.zip", ["app/.env.example", ".env.local", "app/.gitignore", "app/.github/"]
        )
        result = self.run_cli(archive)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_directories_do_not_satisfy_required_files(self):
        unix_dir = zipfile.ZipInfo("app/unix-dir")
        unix_dir.create_system = 3
        unix_dir.external_attr = (stat.S_IFDIR | 0o755) << 16
        dos_dir = zipfile.ZipInfo("app/dos-dir")
        dos_dir.create_system = 0
        dos_dir.external_attr = 0x10
        archive = self.make_zip("release.zip", ["app/slash-dir/", unix_dir, dos_dir])
        result = self.run_cli(
            archive, "--require", "app/unix-dir", "--require", "app/slash-dir",
            "--require", "app/dos-dir",
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.splitlines(), [
            "violation: 'app/dos-dir': required file is missing",
            "violation: 'app/slash-dir': required file is missing",
            "violation: 'app/unix-dir': required file is missing",
        ])

    def test_required_path_must_match_exactly(self):
        archive = self.make_zip("release.zip", ["app/config.json", "docs/README.md"])
        result = self.run_cli(archive, "--require", "config.json", "--require", "docs/readme.md")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.splitlines(), [
            "violation: 'config.json': required file is missing",
            "violation: 'docs/readme.md': required file is missing",
        ])

    def test_comparison_differences_alone_succeed(self):
        baseline = self.make_zip("baseline.zip", ["z-old", "a-old", "same", ".env"])
        archive = self.make_zip("release.zip", ["z-new", "a-new/", "same"])
        result = self.run_cli(archive, "--against", baseline)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout.splitlines(), [
            "added: 'a-new/'",
            "added: 'z-new'",
            "removed: '.env'",
            "removed: 'a-old'",
            "removed: 'z-old'",
        ])

    def test_comparison_with_violation_returns_one(self):
        baseline = self.make_zip("baseline.zip", ["main.py"])
        archive = self.make_zip("release.zip", ["main.py", ".git/"])
        result = self.run_cli(archive, "--against", baseline)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "added: '.git/'\n")
        self.assertEqual(result.stderr, "violation: '.git/': contains a .git path component\n")

    def test_corrupt_target_and_baseline(self):
        corrupt = self.directory / "broken.zip"
        corrupt.write_bytes(b"not a ZIP archive")
        archive = self.make_zip("release.zip", [".env"])
        for args in [(corrupt,), (archive, "--against", corrupt)]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 3)
                self.assertEqual(result.stdout, "")
                self.assertIn(f"cannot read ZIP {ascii(str(corrupt))}", result.stderr)
                self.assertNotIn("violation:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_missing_archive_and_argument_errors(self):
        result = self.run_cli(self.directory / "missing\x1b.zip")
        self.assertEqual(result.returncode, 3)
        self.assertIn("missing\\x1b.zip", result.stderr)
        self.assertNotIn("\x1b", result.stderr)

        result = self.run_cli("release.zip", "--unknown\x1b")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--unknown\\x1b", result.stderr)
        self.assertNotIn("\x1b", result.stderr)

    def test_control_characters_are_escaped(self):
        name = "folder\x1b[31m\n/.env"
        baseline = self.make_zip("baseline.zip", [])
        archive = self.make_zip("release.zip", [name])
        result = self.run_cli(archive, "--against", baseline)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, f"added: {ascii(name)}\n")
        self.assertEqual(result.stderr, f"violation: {ascii(name)}: contains a .env path component\n")

    def test_checks_list_even_when_member_payload_fails_crc(self):
        archive = self.directory / "release.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("main.py", b"original payload")
        damaged_bytes = archive.read_bytes().replace(b"original payload", b"modified payload")
        archive.write_bytes(damaged_bytes)
        with zipfile.ZipFile(archive) as damaged:
            self.assertEqual(damaged.testzip(), "main.py")

        result = self.run_cli(archive, "--require", "main.py")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
