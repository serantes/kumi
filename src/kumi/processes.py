"""Stop a command together with the processes it started.

Each supervised command runs as the leader of its own session, so its
descendants can be found even if they create other process groups.
"""

import os
import shutil
import signal
from pathlib import Path
from typing import List, Tuple

_PROC = Path("/proc")
_MAX_SCANS = 10


def session_command(program: str, args: List[str]) -> Tuple[str, List[str]]:
    """Return how to start ``program`` as the leader of a new session.

    Use ``setsid`` when available. Otherwise return the command unchanged,
    and only the process itself can be stopped.
    """
    setsid = shutil.which("setsid")
    if setsid is None:
        return program, args
    return setsid, [program, *args]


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
