"""Network-free regression tests for the Linux Docker Maven bootstrap policy.

Run with Python 3 on Linux (or in python:3.12-slim); no third-party packages.
The real helper runs against a temporary fake wrapper and sleep command.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "backend/.mvn/bootstrap-maven.sh"


class MavenBootstrapTest(unittest.TestCase):
    def run_bootstrap(self, failures, failure_status=7):
        with tempfile.TemporaryDirectory(prefix="platera-bootstrap-") as directory:
            work = Path(directory)
            (work / "bin").mkdir()
            wrapper = work / "mvnw"
            wrapper.write_text("""#!/bin/sh
set -eu
count=0
if [ -f attempts ]; then count=$(cat attempts); fi
count=$((count + 1))
printf '%s' "$count" > attempts
printf '%s|%s\\n' "$MVNW_VERBOSE" "$*" >> calls
if [ "$count" -le "$BOOTSTRAP_TEST_FAILURES" ]; then
  printf 'synthetic Maven download failure\\n' >&2
  exit "$BOOTSTRAP_TEST_STATUS"
fi
printf 'synthetic Maven version ready\\n'
""", encoding="utf-8")
            wrapper.chmod(0o755)
            sleep = work / "bin/sleep"
            sleep.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> sleeps\n', encoding="utf-8")
            sleep.chmod(0o755)
            environment = {
                **os.environ,
                "PATH": str(work / "bin") + os.pathsep + os.environ["PATH"],
                "MVNW_VERBOSE": "debug",
                "BOOTSTRAP_TEST_FAILURES": str(failures),
                "BOOTSTRAP_TEST_STATUS": str(failure_status),
            }
            result = subprocess.run(["sh", str(HELPER)], cwd=work, env=environment,
                                    text=True, capture_output=True, timeout=15)
            attempts = int((work / "attempts").read_text())
            calls = (work / "calls").read_text().splitlines()
            sleeps = (work / "sleeps").read_text().splitlines() if (work / "sleeps").exists() else []
            return result, attempts, calls, sleeps

    def test_success_does_not_retry_or_resolve_dependencies(self):
        result, attempts, calls, sleeps = self.run_bootstrap(0)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(attempts, 1)
        self.assertEqual(calls, ["true|-B -v"])
        self.assertEqual(sleeps, [])

    def test_download_failure_recovers_with_diagnostic_and_backoff(self):
        result, attempts, calls, sleeps = self.run_bootstrap(1)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(attempts, 2)
        self.assertEqual(calls, ["true|-B -v"] * 2)
        self.assertEqual(sleeps, ["5"])
        self.assertIn("synthetic Maven download failure", result.stderr)
        self.assertIn("retrying", result.stderr)

    def test_permanent_failure_is_bounded_and_preserves_exit_status(self):
        result, attempts, calls, sleeps = self.run_bootstrap(99)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(attempts, 3)
        self.assertEqual(calls, ["true|-B -v"] * 3)
        self.assertEqual(sleeps, ["5", "10"])
        self.assertIn("failed after 3 attempts", result.stderr)
        self.assertNotIn("version ready", result.stdout)

    def test_timeout_status_is_not_reported_as_success(self):
        result, attempts, _, _ = self.run_bootstrap(99, 124)
        self.assertEqual(result.returncode, 124)
        self.assertEqual(attempts, 3)
        self.assertIn("last exit 124", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
