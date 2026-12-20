"""Tests for stopping a command and the processes it started."""

import os
import pty
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from kumi import processes
from kumi.processes import (
    detached_command,
    kill_session,
    outlives_caller,
    session_command,
)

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


class DetachedCommandTests(unittest.TestCase):
    """Verify that detached commands are kept apart from Kumi."""

    def setUp(self):
        """Check the availability of systemd-run again in each test."""
        processes._systemd_run.cache_clear()
        self.addCleanup(processes._systemd_run.cache_clear)

    def test_without_systemd_run_the_command_is_unchanged(self):
        """Run directly when systemd-run is missing or cannot start scopes."""
        failure = subprocess.CompletedProcess([], 1)
        with patch("kumi.processes.shutil.which", return_value=None):
            self.assertEqual(
                detached_command("/bin/bash", ["-c", "true"]),
                ("/bin/bash", ["-c", "true"]),
            )
        processes._systemd_run.cache_clear()
        with (
            patch(
                "kumi.processes.shutil.which",
                return_value="/usr/bin/systemd-run",
            ),
            patch("kumi.processes.subprocess.run", return_value=failure),
        ):
            self.assertEqual(
                detached_command("/bin/bash", ["-c", "true"]),
                ("/bin/bash", ["-c", "true"]),
            )

    def test_runs_outside_the_callers_unit_with_text_unchanged(self):
        """Start a scope of its own and leave "$" for Bash to expand."""
        if processes._systemd_run() is None:
            self.skipTest("requires systemd-run with a user service manager")
        program, args = detached_command(
            "/bin/bash", ["-c", 'echo "$$ ${0}"; cat /proc/self/cgroup']
        )
        result = subprocess.run(
            [program, *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        shell_pid, name, cgroup = result.stdout.split(maxsplit=2)
        self.assertTrue(shell_pid.isdigit(), result.stdout)
        self.assertEqual(name, "/bin/bash")
        self.assertNotEqual(
            cgroup.strip(), Path("/proc/self/cgroup").read_text().strip()
        )
        self.assertTrue(cgroup.strip().endswith(".scope"), cgroup)


class OutlivesCallerTests(unittest.TestCase):
    """Verify which output streams can be kept by a detached command."""

    def test_terminals_pipes_and_closed_streams_end_with_the_caller(self):
        """Reject streams that may close when Kumi exits."""
        read_end, write_end = os.pipe()
        primary, secondary = pty.openpty()
        for fd in (read_end, write_end, primary, secondary):
            self.addCleanup(os.close, fd)
        self.assertFalse(outlives_caller(write_end))
        self.assertFalse(outlives_caller(secondary))
        closed = os.dup(write_end)
        os.close(closed)
        self.assertFalse(outlives_caller(closed))

    def test_files_sockets_and_devices_remain_usable(self):
        """Keep files, sockets such as the journal's, and devices."""
        with (
            tempfile.TemporaryFile() as file,
            open(os.devnull, "wb") as device,
        ):
            first, second = socket.socketpair()
            self.addCleanup(first.close)
            self.addCleanup(second.close)
            for stream in (file, device, first):
                self.assertTrue(outlives_caller(stream.fileno()))


if __name__ == "__main__":
    unittest.main()
