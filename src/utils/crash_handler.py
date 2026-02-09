"""Crash handler and logging for the gambler bot.

This module provides:
1. Signal handlers to catch crashes
2. Exception logging with full tracebacks
3. Memory and resource monitoring
4. Automatic crash reporting to a file
"""
import atexit
import datetime as dt
import gc
import logging
import os
import signal
import sys
import threading
import traceback
from pathlib import Path
from typing import Optional, Callable

# Crash log file location
CRASH_LOG_PATH = Path("/tmp/gambler_crash.log")
WATCHDOG_LOG_PATH = Path("/tmp/gambler_watchdog.log")

logger = logging.getLogger("crash_handler")


def _get_timestamp() -> str:
    """Get current timestamp string."""
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def _write_crash_log(message: str, include_traceback: bool = False):
    """Write message to crash log file."""
    try:
        with open(CRASH_LOG_PATH, "a") as f:
            f.write(f"[{_get_timestamp()}] {message}\n")
            if include_traceback:
                f.write(traceback.format_exc())
                f.write("\n")
    except Exception as e:
        print(f"Failed to write crash log: {e}", file=sys.stderr)


def _write_watchdog_log(message: str):
    """Write message to watchdog log for heartbeat tracking."""
    try:
        with open(WATCHDOG_LOG_PATH, "a") as f:
            f.write(f"[{_get_timestamp()}] {message}\n")
    except Exception:
        pass


class CrashHandler:
    """Handles crash detection and logging for the bot."""
    
    def __init__(self, process_name: str = "gambler"):
        self.process_name = process_name
        self.start_time = dt.datetime.now()
        self.iteration_count = 0
        self.last_heartbeat = dt.datetime.now()
        self._watchdog_thread: Optional[threading.Thread] = None
        self._watchdog_stop = threading.Event()
        self._original_excepthook = sys.excepthook
    
    def install(self):
        """Install all crash handlers."""
        _write_crash_log(f"=== {self.process_name} STARTED (PID: {os.getpid()}) ===")
        
        # Install signal handlers
        self._install_signal_handlers()
        
        # Install exception hook
        sys.excepthook = self._exception_hook
        
        # Install atexit handler
        atexit.register(self._on_exit)
        
        # Start watchdog thread
        self._start_watchdog()
        
        logger.info(f"Crash handlers installed for {self.process_name}")
    
    def _install_signal_handlers(self):
        """Install handlers for various termination signals."""
        signals_to_catch = [
            signal.SIGTERM,  # Termination request
            signal.SIGINT,   # Keyboard interrupt (Ctrl+C)
            signal.SIGHUP,   # Hangup
        ]
        
        for sig in signals_to_catch:
            try:
                signal.signal(sig, self._signal_handler)
            except (ValueError, OSError):
                # Some signals can't be caught in certain contexts
                pass
    
    def _signal_handler(self, signum, frame):
        """Handle termination signals."""
        sig_name = signal.Signals(signum).name
        runtime = dt.datetime.now() - self.start_time
        
        message = (
            f"SIGNAL RECEIVED: {sig_name} ({signum})\n"
            f"  Runtime: {runtime}\n"
            f"  Iterations: {self.iteration_count}\n"
            f"  Last heartbeat: {self.last_heartbeat}\n"
        )
        
        _write_crash_log(message)
        
        # Log stack trace
        if frame:
            _write_crash_log("Stack trace at signal:")
            for line in traceback.format_stack(frame):
                _write_crash_log(line.strip())
        
        # Re-raise for default handling
        sys.exit(128 + signum)
    
    def _exception_hook(self, exc_type, exc_value, exc_traceback):
        """Handle uncaught exceptions."""
        runtime = dt.datetime.now() - self.start_time
        
        message = (
            f"UNCAUGHT EXCEPTION: {exc_type.__name__}: {exc_value}\n"
            f"  Runtime: {runtime}\n"
            f"  Iterations: {self.iteration_count}\n"
        )
        
        _write_crash_log(message)
        _write_crash_log("Full traceback:")
        for line in traceback.format_exception(exc_type, exc_value, exc_traceback):
            _write_crash_log(line.rstrip())
        
        # Call original hook
        self._original_excepthook(exc_type, exc_value, exc_traceback)
    
    def _on_exit(self):
        """Called when process exits."""
        runtime = dt.datetime.now() - self.start_time
        
        message = (
            f"=== {self.process_name} EXITED ===\n"
            f"  Runtime: {runtime}\n"
            f"  Iterations: {self.iteration_count}\n"
            f"  Exit code: {getattr(sys, 'last_value', 'unknown')}\n"
        )
        
        _write_crash_log(message)
        
        # Stop watchdog
        self._watchdog_stop.set()
    
    def _start_watchdog(self):
        """Start a watchdog thread that logs heartbeats."""
        def watchdog_loop():
            while not self._watchdog_stop.wait(60):  # Log every 60 seconds
                runtime = dt.datetime.now() - self.start_time
                memory_mb = self._get_memory_usage()
                threads = threading.active_count()
                
                message = (
                    f"WATCHDOG: runtime={runtime}, "
                    f"iterations={self.iteration_count}, "
                    f"memory={memory_mb:.1f}MB, "
                    f"threads={threads}"
                )
                _write_watchdog_log(message)
        
        self._watchdog_thread = threading.Thread(target=watchdog_loop, daemon=True)
        self._watchdog_thread.start()
    
    def _get_memory_usage(self) -> float:
        """Get current memory usage in MB."""
        try:
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF)
            return usage.ru_maxrss / 1024 / 1024  # Convert to MB
        except Exception:
            return 0.0
    
    def heartbeat(self):
        """Record a heartbeat - call this in the main loop."""
        self.last_heartbeat = dt.datetime.now()
        self.iteration_count += 1
    
    def log_iteration(self, details: str = ""):
        """Log details about current iteration."""
        self.heartbeat()
        if self.iteration_count % 100 == 0:  # Log every 100 iterations
            runtime = dt.datetime.now() - self.start_time
            _write_watchdog_log(
                f"ITERATION {self.iteration_count}: runtime={runtime} {details}"
            )


# Global crash handler instance
_crash_handler: Optional[CrashHandler] = None


def install_crash_handler(process_name: str = "gambler") -> CrashHandler:
    """Install the global crash handler."""
    global _crash_handler
    _crash_handler = CrashHandler(process_name)
    _crash_handler.install()
    return _crash_handler


def get_crash_handler() -> Optional[CrashHandler]:
    """Get the global crash handler."""
    return _crash_handler


def heartbeat():
    """Record a heartbeat if crash handler is installed."""
    if _crash_handler:
        _crash_handler.heartbeat()


def log_iteration(details: str = ""):
    """Log iteration details if crash handler is installed."""
    if _crash_handler:
        _crash_handler.log_iteration(details)


def wrap_main_loop(loop_func: Callable, process_name: str = "gambler"):
    """Decorator/wrapper for the main loop function with crash handling.
    
    Usage:
        def my_main_loop():
            while True:
                do_stuff()
        
        wrap_main_loop(my_main_loop)()
    """
    def wrapped(*args, **kwargs):
        handler = install_crash_handler(process_name)
        
        try:
            return loop_func(*args, **kwargs)
        except KeyboardInterrupt:
            _write_crash_log("KEYBOARD INTERRUPT - Normal exit")
            raise
        except Exception as e:
            _write_crash_log(f"CRASH in main loop: {type(e).__name__}: {e}", include_traceback=True)
            raise
        finally:
            _write_crash_log("Main loop exited")
    
    return wrapped
