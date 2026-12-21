"""Opt-in local diagnostics with bounded storage."""

from contextlib import contextmanager
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import threading

from core.paths import get_appdata_dir

LOCAL = {"local_diagnostic": True}
LOG_MAX_BYTES = 256 * 1024
LOG_BACKUPS = 2
logger = logging.getLogger(__name__)


class _LocalLogHandler(RotatingFileHandler):
    def filter(self, record: logging.LogRecord) -> bool:
        # Call sites opt in with a fixed ASCII message. Reject interpolation
        # arguments and never serialize exception text, stack traces or paths.
        return (
            getattr(record, "local_diagnostic", False) is True
            and isinstance(record.msg, str)
            and record.msg.isascii()
            and record.msg.isprintable()
            and not record.args
            and len(record.msg) <= 256
        )

    def format(self, record: logging.LogRecord) -> str:
        return (
            f"{self.formatter.formatTime(record, self.formatter.datefmt)} {record.levelname} "
            f"{record.name}:{record.lineno} {record.msg}"
        )

    def handleError(self, record: logging.LogRecord) -> None:
        # Disk full, permission changes and failed rotation must not affect workers.
        pass


@contextmanager
def local_diagnostics(directory: Path | None = None):
    """Enable file logging for the application lifetime, if storage is available."""
    try:
        log_dir = get_appdata_dir() / "logs" if directory is None else directory
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = _LocalLogHandler(
            log_dir / "rms.log", maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS,
            encoding="utf-8", delay=True,
        )
    except OSError:
        yield
        return

    handler.setLevel(logging.WARNING)
    handler.setFormatter(logging.Formatter(datefmt="%Y-%m-%d %H:%M:%S"))
    root = logging.getLogger()
    root.addHandler(handler)
    previous_thread_hook = threading.excepthook

    def on_thread_exception(args):
        if args.exc_type is not SystemExit:
            logger.error("Uncaught background worker error", extra=LOCAL)
        previous_thread_hook(args)

    threading.excepthook = on_thread_exception
    try:
        yield
    finally:
        if threading.excepthook is on_thread_exception:
            threading.excepthook = previous_thread_hook
        root.removeHandler(handler)
        try:
            handler.close()
        except OSError:
            pass
