"""Tests for stopping a command and the processes it started."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from kumi.processes import kill_session, session_command

# Each command writes the PID of a long-running descendant to "$1".
CHILD = 'sh -c \'echo $$ > "$0"; exec sleep 30\' "$1"'
COMMANDS = {
    "background": f"{CHILD} & wait",
    "pipeline": f"{CHILD} | cat",
    "timeout": f"timeout 60 {CHILD}; true",
    "job control": f"set -m; {CHILD} & wait",
}


def is_running(pid):
    """Return whether ``pid`` exists and is not a zombie."""
    try:
        status = Path(f"/proc/{pid}/stat").read_bytes()
    except OSError:
        return False
    return status.rpartition(b")")[2].split()[0] != b"Z"


def wait_until(condition):
    """Wait up to three seconds for ``condition`` and return its result."""
    deadline = time.monotonic() + 3
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.02)
    return condition()


@unittest.skipUnless(
    shutil.which("setsid") and Path("/proc/self/stat").exists(),
    "requires setsid and a Linux-style /proc",
)
class KillSessionTests(unittest.TestCase):
    """Verify that descendants are stopped with their command."""

    def test_kills_descendants(self):
        """Stop children, even those in other process groups."""
        for name, command in COMMANDS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                pid_file = Path(folder) / "pid"
                program, args = session_command(
                    "/bin/bash", ["-c", command, "bash", str(pid_file)]
                )
                process = subprocess.Popen([program, *args])
                self.assertTrue(
                    wait_until(
                        lambda: pid_file.exists() and pid_file.read_text()
                    )
                )
                child = int(pid_file.read_text())
                self.assertTrue(is_running(child))
                kill_session(process.pid)
                process.wait(timeout=3)
                self.assertTrue(wait_until(lambda: not is_running(child)))


class SessionSafetyTests(unittest.TestCase):
    """Verify fallbacks and protection of the caller."""

    def test_without_setsid_the_command_is_unchanged(self):
        """Keep running commands when setsid is not installed."""
        with patch("kumi.processes.shutil.which", return_value=None):
            self.assertEqual(
                session_command("/bin/bash", ["-c", "true"]),
                ("/bin/bash", ["-c", "true"]),
            )

    def test_never_signals_invalid_or_own_session(self):
        """Send no signals for PID 0 or the current session."""
        with patch("kumi.processes.os.kill") as kill:
            with patch("kumi.processes.os.killpg") as killpg:
                for pid in (0, -1, os.getsid(0)):
                    kill_session(pid)
        kill.assert_not_called()
        killpg.assert_not_called()


if __name__ == "__main__":
    unittest.main()
