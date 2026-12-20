"""Start commands supervised or independently of Kumi, and stop them.

Each supervised command runs as the leader of its own session, so its
descendants can be found even if they create other process groups.
Detached commands are kept apart from Kumi, so they outlive it.
"""

import functools
import os
import shutil
import signal
import stat
import subprocess
from pathlib import Path
from typing import List, Tuple

_PROC = Path("/proc")
_MAX_SCANS = 10
# Pass the command to Bash unchanged: systemd-run would otherwise expand
# "$" itself.
_SCOPE_OPTIONS = [
    "--user",
    "--scope",
    "--quiet",
    "--collect",
    "--slice=app.slice",
    "--expand-environment=no",
]


def session_command(program: str, args: List[str]) -> Tuple[str, List[str]]:
    """Return how to start ``program`` as the leader of a new session.

    Use ``setsid`` when available. Otherwise return the command unchanged,
    and only the process itself can be stopped.
    """
    setsid = shutil.which("setsid")
    if setsid is None:
        return program, args
    return setsid, [program, *args]


@functools.cache
def _systemd_run() -> str | None:
    """Return ``systemd-run`` if it can start user scopes, checked once.

    This needs systemd 254 or later and a running user service manager.
    """
    program = shutil.which("systemd-run")
    if program is None:
        return None
    try:
        probe = subprocess.run(
            [program, *_SCOPE_OPTIONS, "--", "true"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return program if probe.returncode == 0 else None


def detached_command(program: str, args: List[str]) -> Tuple[str, List[str]]:
    """Return how to start ``program`` so that it outlives Kumi.

    Run it in its own scope of the user's service manager. Otherwise it
    would stay in Kumi's unit, which stops all its processes when it stops.
    Without a usable ``systemd-run``, return the command unchanged.
    """
    systemd_run = _systemd_run()
    if systemd_run is None:
        return program, args
    return systemd_run, [*_SCOPE_OPTIONS, "--", program, *args]


def outlives_caller(fd: int) -> bool:
    """Return whether output to ``fd`` can continue after Kumi exits.

    A terminal or pipe usually closes with Kumi, and writing to it then
    fails or stops the writer. Files, sockets such as the journal's, and
    devices remain usable.
    """
    try:
        mode = os.fstat(fd).st_mode
    except OSError:
        return False
    return not (os.isatty(fd) or stat.S_ISFIFO(mode))


def _session_members(session_id: int) -> List[int]:
    """Return the live processes in a session, as listed in ``/proc``."""
    members = []
    for entry in _PROC.glob("[0-9]*"):
        try:
            status = (entry / "stat").read_bytes()
        except OSError:
            continue
        # The process name may contain spaces, so parse after its last ")".
        fields = status.rpartition(b")")[2].split()
        if fields[0] != b"Z" and int(fields[3]) == session_id:
            members.append(int(entry.name))
    return members


def _send(pid: int, signal_number: int) -> None:
    """Send a signal, ignoring processes that ended or are not ours."""
    try:
        os.kill(pid, signal_number)
    except (ProcessLookupError, PermissionError):
        pass


def kill_session(leader_pid: int) -> None:
    """Kill every process in the session led by ``leader_pid``.

    Processes that moved to another session are not affected. Do nothing for
    an invalid identifier or for the caller's own session.
    """
    if leader_pid <= 0 or leader_pid == os.getsid(0):
        return
    # Suspend all members first so they cannot start more while we look.
    stopped = set()
    for _ in range(_MAX_SCANS):
        new_members = set(_session_members(leader_pid)) - stopped
        if not new_members:
            break
        for pid in new_members:
            _send(pid, signal.SIGSTOP)
        stopped |= new_members
    for pid in stopped:
        _send(pid, signal.SIGKILL)
    # Fallback for systems without a Linux-style /proc.
    try:
        os.killpg(leader_pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
