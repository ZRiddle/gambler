
import logging
import threading
import time
from subprocess import Popen

from typing import Optional, List

from src.book.betonline import core as bo
from src.book.sbetting import core as sb

logger = logging.getLogger(__name__)

MAX_CONCURRENT_SUBPROCESSES = 6

_ACTIVE_PROCESSES: dict[int, tuple[Popen, str, float]] = {}  # pid -> (proc, label, start_time)
_LOCK = threading.Lock()


def _register_process(proc: Popen, label: str) -> Popen:
    """Register a new subprocess and reap finished ones."""
    _cleanup_finished()
    with _LOCK:
        if len(_ACTIVE_PROCESSES) >= MAX_CONCURRENT_SUBPROCESSES:
            logger.warning(
                f"Max subprocesses ({MAX_CONCURRENT_SUBPROCESSES}) reached. "
                f"Waiting for a slot before starting '{label}'..."
            )
            # Wait for any process to finish
            _wait_for_slot()
        _ACTIVE_PROCESSES[proc.pid] = (proc, label, time.time())
        logger.info(f"Started subprocess [{proc.pid}] '{label}' (active: {len(_ACTIVE_PROCESSES)})")
    return proc


def _wait_for_slot():
    """Wait until at least one subprocess slot is available."""
    while True:
        _cleanup_finished_unlocked()
        if len(_ACTIVE_PROCESSES) < MAX_CONCURRENT_SUBPROCESSES:
            return
        time.sleep(0.5)


def _cleanup_finished():
    """Reap finished subprocesses (thread-safe)."""
    with _LOCK:
        _cleanup_finished_unlocked()


def _cleanup_finished_unlocked():
    """Reap finished subprocesses (caller must hold _LOCK)."""
    finished = []
    for pid, (proc, label, start_time) in _ACTIVE_PROCESSES.items():
        ret = proc.poll()
        if ret is not None:
            elapsed = time.time() - start_time
            if ret != 0:
                logger.warning(f"Subprocess [{pid}] '{label}' exited with code {ret} after {elapsed:.1f}s")
            finished.append(pid)
    for pid in finished:
        del _ACTIVE_PROCESSES[pid]


def cleanup_all():
    """Terminate all active subprocesses. Called at shutdown."""
    with _LOCK:
        for pid, (proc, label, _) in list(_ACTIVE_PROCESSES.items()):
            try:
                proc.terminate()
                logger.info(f"Terminated subprocess [{pid}] '{label}'")
            except Exception:
                pass
        # Wait up to 5s for graceful termination
        deadline = time.time() + 5
        for pid, (proc, label, _) in list(_ACTIVE_PROCESSES.items()):
            remaining = max(0, deadline - time.time())
            try:
                proc.wait(timeout=remaining)
            except Exception:
                try:
                    proc.kill()
                    logger.warning(f"Force-killed subprocess [{pid}] '{label}'")
                except Exception:
                    pass
        _ACTIVE_PROCESSES.clear()


def get_active_count() -> int:
    """Return number of active subprocesses."""
    _cleanup_finished()
    with _LOCK:
        return len(_ACTIVE_PROCESSES)


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        proc = Popen(["poetry", "run", "gm", "scrape", "-s", sitename.lower(), "-a"])
    else:
        proc = Popen(["poetry", "run", "gm", "scrape", "-s", sitename.lower()])
    return _register_process(proc, f"scrape-{sitename}")


def auth(sitename: Optional[str] = None):
    """Authenticate in a subprocess."""
    if sitename.lower() == "betonline":
        bo.clear_auth_data()
    elif sitename.lower() == "sbetting":
        sb.clear_auth_data()
    if sitename:
        proc = Popen(["poetry", "run", "gm", "auth", "-s", sitename.lower()])
    else:
        proc = Popen(["poetry", "run", "gm", "auth"])
    return _register_process(proc, f"auth-{sitename or 'all'}")


def sync(sitename: str, n_pages: int = 3):
    """Sync the bets in a subprocess."""
    proc = Popen(["poetry", "run", "gm", "sync", "-s", sitename.lower(), "-n", str(n_pages)])
    return _register_process(proc, f"sync-{sitename}")


def place_bets(line_ids: List[int], alert_ids: List[int]):
    """Place bets async."""
    proc = Popen([
        "poetry", "run", "gm", "bet",
        "-l", ",".join(map(str, line_ids)),
        "-a", ",".join(map(str, alert_ids))
    ])
    return _register_process(proc, f"bet-{','.join(map(str, line_ids))}")
