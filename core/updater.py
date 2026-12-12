"""GitHub Releases update checker, downloader, and Windows self-replacing updater."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from typing import Any
import urllib.error
from urllib.parse import urlparse
import urllib.request

from PySide6.QtCore import QObject, QThread, Signal

from core.i18n import tr
from core.version import APP_VERSION, GITHUB_REPO

logger = logging.getLogger(__name__)

TARGET_ASSET_NAME = "RobloxMacroSuite.exe"
STAGED_EXE_FILENAME = "RobloxMacroSuite.exe.new"
MIN_UPDATE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_UPDATE_SIZE_BYTES = 250 * 1024 * 1024  # 250 MB
REQUEST_TIMEOUT_SEC = 8
USER_AGENT = "RobloxMacroSuite"
_MAX_CHECKSUM_BYTES = 1024

_SEMVER_CORE_RE = re.compile(r"^[vV]?\s*(\d+(?:\.\d+)*)(.*)$")
_GITHUB_DIGEST_RE = re.compile(r"sha256:([0-9a-f]{64})", re.IGNORECASE)
_CHECKSUM_FILE_RE = re.compile(r"([0-9a-fA-F]{64})(?:[ \t]+[^\r\n]+)?")


def _require_https(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(tr("set.upd_invalid_url"))


class _HTTPSRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: urllib.request.Request, fp: Any, code: int, msg: str, headers: Any, newurl: str,
    ) -> urllib.request.Request | None:
        try:
            _require_https(newurl)
        except ValueError:
            fp.close()
            raise
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_HTTPS_OPENER = urllib.request.build_opener(_HTTPSRedirectHandler())


@dataclass(frozen=True)
class UpdateInfo:
    """Metadata describing an available GitHub release."""

    tag_name: str
    version: str
    changelog: str
    download_url: str
    asset_name: str = TARGET_ASSET_NAME
    asset_size: int = 0
    html_url: str = ""
    asset_digest: str | None = None
    checksum_url: str | None = None


def _parse_semver(version_str: str) -> tuple[tuple[int, ...], str] | None:
    """Parse a semantic version string (with optional 'v' prefix and suffix) into comparable parts."""
    raw = str(version_str or "").strip()
    if not raw:
        return None
    match = _SEMVER_CORE_RE.match(raw)
    if not match:
        return None
    core_part, suffix = match.group(1), match.group(2).strip()
    # Ignore build metadata (+...) while preserving prerelease tag (-alpha, -rc1, etc.)
    if "+" in suffix:
        suffix = suffix.split("+", 1)[0].strip()
    if suffix.startswith("-"):
        suffix = suffix[1:].strip()
    try:
        nums = tuple(int(part) for part in core_part.split("."))
    except ValueError:
        return None
    return nums, suffix.lower()


def is_newer_version(latest_tag: str, current_version: str) -> bool:
    """Return True if latest_tag represents a strictly newer semantic version than current_version."""
    latest_parsed = _parse_semver(latest_tag)
    current_parsed = _parse_semver(current_version)
    if latest_parsed is None or current_parsed is None:
        return False

    latest_nums, latest_pre = latest_parsed
    current_nums, current_pre = current_parsed

    max_len = max(len(latest_nums), len(current_nums))
    latest_padded = latest_nums + (0,) * (max_len - len(latest_nums))
    current_padded = current_nums + (0,) * (max_len - len(current_nums))

    if latest_padded != current_padded:
        return latest_padded > current_padded

    # Equal numeric cores: stable (no prerelease) is newer than prerelease.
    if current_pre and not latest_pre:
        return True
    if latest_pre and current_pre:
        return latest_pre > current_pre
    return False


def _summarize_changelog(body: str, max_lines: int = 6, max_chars: int = 360) -> str:
    """Condense GitHub release notes body into a compact tooltip/preview summary."""
    lines = [line.strip() for line in str(body or "").splitlines() if line.strip()]
    if not lines:
        return ""
    snippet = "\n".join(lines[:max_lines])
    if len(snippet) > max_chars:
        snippet = snippet[: max_chars - 1].rstrip() + "…"
    return snippet


def parse_github_release(
    payload: dict[str, Any],
    asset_name: str = TARGET_ASSET_NAME,
) -> UpdateInfo:
    """Parse GitHub Releases JSON payload and locate the target executable asset."""
    if not isinstance(payload, dict):
        raise ValueError("Invalid release JSON payload")

    tag_name = str(payload.get("tag_name") or "").strip()
    if not tag_name:
        raise ValueError("Missing tag_name in release payload")

    version = tag_name.lstrip("vV").strip()
    changelog = _summarize_changelog(str(payload.get("body") or ""))
    html_url = str(payload.get("html_url") or "").strip()

    assets = payload.get("assets") or []
    download_url = ""
    found_name = asset_name
    asset_size = 0
    asset_digest = None
    checksum_url = None

    if isinstance(assets, list):
        target_lower = asset_name.lower()
        exact_match: dict[str, Any] | None = None
        ci_match: dict[str, Any] | None = None
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name") or "").strip()
            if name == asset_name:
                exact_match = asset
                break
            if ci_match is None and name.lower() == target_lower:
                ci_match = asset

        chosen = exact_match or ci_match
        if chosen is not None:
            found_name = str(chosen.get("name") or asset_name).strip()
            download_url = str(chosen.get("browser_download_url") or "").strip()
            digest = chosen.get("digest")
            if digest is not None:
                asset_digest = str(digest)
            else:
                checksum_name = f"{found_name}.sha256".lower()
                for asset in assets:
                    if isinstance(asset, dict) and str(asset.get("name") or "").strip().lower() == checksum_name:
                        checksum_url = str(asset.get("browser_download_url") or "").strip()
                        break
            try:
                asset_size = int(chosen.get("size") or 0)
            except (TypeError, ValueError):
                asset_size = 0

    return UpdateInfo(
        tag_name=tag_name,
        version=version,
        changelog=changelog,
        download_url=download_url,
        asset_name=found_name,
        asset_size=asset_size,
        html_url=html_url,
        asset_digest=asset_digest,
        checksum_url=checksum_url,
    )


class UpdateCheckWorker(QThread):
    """Background QThread querying GitHub Releases API for newer versions."""

    update_available = Signal(object)
    up_to_date = Signal(str)
    check_failed = Signal(str)

    def __init__(
        self,
        repo: str = GITHUB_REPO,
        current_version: str = APP_VERSION,
        asset_name: str = TARGET_ASSET_NAME,
        timeout: float = REQUEST_TIMEOUT_SEC,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.current_version = current_version
        self.asset_name = asset_name
        self.timeout = float(timeout)
        self._lock = threading.Lock()
        self._active_response: Any = None

    def cancel(self) -> None:
        self.requestInterruption()
        with self._lock:
            resp = self._active_response
        if resp is not None:
            try:
                resp.close()
            except Exception as exc:
                logger.debug("Error closing update check response on cancel: %s", exc)

    def fetch_latest_release(self) -> UpdateInfo:
        """Fetch and parse latest GitHub release metadata synchronously."""
        api_url = f"https://api.github.com/repos/{self.repo}/releases/latest"
        request = urllib.request.Request(
            api_url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/vnd.github+json",
            },
            method="GET",
        )
        with _HTTPS_OPENER.open(request, timeout=self.timeout) as response:
            with self._lock:
                self._active_response = response
            try:
                raw = response.read().decode("utf-8")
            finally:
                with self._lock:
                    self._active_response = None
        payload = json.loads(raw)
        return parse_github_release(payload, asset_name=self.asset_name)

    def run(self) -> None:
        try:
            info = self.fetch_latest_release()
        except urllib.error.HTTPError as exc:
            try:
                headers = exc.headers
                remaining = headers.get("X-RateLimit-Remaining") if headers else None
                reason = str(exc.reason or "")
                is_rate_limit = exc.code == 429 or (
                    exc.code == 403 and (remaining == "0" or "rate limit" in reason.lower())
                )
            finally:
                try:
                    exc.close()
                except Exception as close_exc:
                    logger.debug("Error closing HTTPError: %s", close_exc)
            if self.isInterruptionRequested():
                return
            if is_rate_limit:
                self.check_failed.emit(f"HTTP {exc.code}: {tr('set.upd_rate_limit')}")
            else:
                self.check_failed.emit(f"HTTP {exc.code}: {reason}")
            return
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError) as exc:
            if self.isInterruptionRequested():
                return
            self.check_failed.emit(str(exc) or type(exc).__name__)
            return

        if self.isInterruptionRequested():
            return

        if is_newer_version(info.tag_name, self.current_version):
            if not info.download_url:
                self.check_failed.emit(tr("set.upd_no_asset", asset=self.asset_name, tag=info.tag_name))
                return
            self.update_available.emit(info)
        else:
            self.up_to_date.emit(info.tag_name or self.current_version)


class UpdateDownloadWorker(QThread):
    """Background QThread downloading the updated executable next to sys.executable."""

    progress_changed = Signal(int)
    download_finished = Signal(str)
    download_failed = Signal(str)

    def __init__(
        self,
        download_url: str,
        expected_size: int = 0,
        target_dir: str | Path | None = None,
        timeout: float = 30.0,
        min_size_bytes: int = MIN_UPDATE_SIZE_BYTES,
        max_size_bytes: int = MAX_UPDATE_SIZE_BYTES,
        parent: QObject | None = None,
        *,
        asset_digest: str | None = None,
        checksum_url: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.download_url = str(download_url or "").strip()
        self.expected_size = max(0, int(expected_size or 0))
        self.asset_digest = asset_digest
        self.checksum_url = checksum_url
        self._explicit_target_dir = target_dir is not None
        self.target_dir = Path(target_dir) if target_dir is not None else Path(sys.executable).resolve().parent
        self.timeout = float(timeout)
        self.min_size_bytes = int(min_size_bytes)
        self.max_size_bytes = int(max_size_bytes)
        self._lock = threading.Lock()
        self._active_response: Any = None

    def cancel(self) -> None:
        self.requestInterruption()
        with self._lock:
            resp = self._active_response
        if resp is not None:
            try:
                resp.close()
            except Exception as exc:
                logger.debug("Error closing update download response on cancel: %s", exc)

    def _resolve_staged_path(self) -> Path:
        try:
            self.target_dir.mkdir(parents=True, exist_ok=True)
            candidate = self.target_dir / STAGED_EXE_FILENAME
            with candidate.open("wb"):
                pass
            return candidate
        except PermissionError:
            if self._explicit_target_dir:
                raise
            fallback_dir = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "RobloxMacroSuite"
            fallback_dir.mkdir(parents=True, exist_ok=True)
            return fallback_dir / STAGED_EXE_FILENAME

    def _expected_sha256(self) -> str | None:
        if self.asset_digest is not None:
            match = _GITHUB_DIGEST_RE.fullmatch(self.asset_digest)
        elif self.checksum_url is not None:
            _require_https(self.checksum_url)
            request = urllib.request.Request(self.checksum_url, headers={"User-Agent": USER_AGENT})
            with _HTTPS_OPENER.open(request, timeout=self.timeout) as response:
                with self._lock:
                    self._active_response = response
                try:
                    raw = response.read(_MAX_CHECKSUM_BYTES + 1)
                finally:
                    with self._lock:
                        self._active_response = None
            match = (
                _CHECKSUM_FILE_RE.fullmatch(raw.decode("ascii").strip())
                if len(raw) <= _MAX_CHECKSUM_BYTES and raw.isascii()
                else None
            )
        else:
            logger.warning("Release has no SHA-256 checksum; checking update size and MZ header only")
            return None

        if match is None:
            raise ValueError(tr("set.upd_bad_checksum"))
        return match[1].lower()

    def run(self) -> None:
        staged_path: Path | None = None
        try:
            _require_https(self.download_url)
            self.progress_changed.emit(0)
            expected_sha256 = self._expected_sha256()
            if self.isInterruptionRequested():
                return
            sha256 = hashlib.sha256()
            request = urllib.request.Request(self.download_url, headers={"User-Agent": USER_AGENT})
            staged_path = self._resolve_staged_path()
            with _HTTPS_OPENER.open(request, timeout=self.timeout) as response:
                with self._lock:
                    self._active_response = response
                try:
                    header_len = response.headers.get("Content-Length") if response.headers else None
                    content_length = int(header_len) if header_len and header_len.isdigit() else 0
                    if content_length > self.max_size_bytes:
                        raise ValueError(tr("set.upd_too_large"))
                    total_size = content_length or self.expected_size
                    downloaded = 0
                    last_pct = 0
                    head_sample = b""

                    with staged_path.open("wb") as fh:
                        while True:
                            if self.isInterruptionRequested():
                                raise InterruptedError("Download cancelled")
                            chunk = response.read(65536)
                            if not chunk:
                                break
                            if len(head_sample) < 2:
                                head_sample += chunk[: 2 - len(head_sample)]
                            downloaded += len(chunk)
                            if downloaded > self.max_size_bytes:
                                raise ValueError(tr("set.upd_too_large"))
                            fh.write(chunk)
                            if expected_sha256 is not None:
                                sha256.update(chunk)
                            if total_size > 0:
                                pct = min(100, int((downloaded * 100) / total_size))
                                if pct != last_pct:
                                    last_pct = pct
                                    self.progress_changed.emit(pct)
                finally:
                    with self._lock:
                        self._active_response = None

            if head_sample != b"MZ":
                raise ValueError(tr("set.upd_bad_payload"))

            actual_size = staged_path.stat().st_size if staged_path.is_file() else 0
            for expected in (content_length, self.expected_size):
                if expected > 0 and actual_size != expected:
                    raise ValueError(tr("set.upd_truncated", actual=actual_size, expected=expected))
            if actual_size <= self.min_size_bytes:
                raise ValueError(
                    f"Downloaded file is too small ({actual_size} bytes <= {self.min_size_bytes} bytes)"
                )
            if expected_sha256 is not None and sha256.hexdigest() != expected_sha256:
                raise ValueError(tr("set.upd_bad_checksum"))
            if self.isInterruptionRequested():
                raise InterruptedError("Download cancelled")

            self.progress_changed.emit(100)
            self.download_finished.emit(str(staged_path))
        except (OSError, ValueError) as exc:
            if staged_path is not None:
                staged_path.unlink(missing_ok=True)
            if not self.isInterruptionRequested():
                self.download_failed.emit(str(exc) or type(exc).__name__)


def _escape_batch_path(path_value: str | Path) -> str:
    """Sanitize and escape '%' -> '%%' for safe double-quoted use inside Windows .bat."""
    return (
        str(path_value)
        .replace('"', "")
        .replace("\r", "")
        .replace("\n", "")
        .replace("%", "%%")
    )


def build_update_batch_script(
    current_exe: str | Path,
    staged_exe: str | Path,
    pid: int,
) -> str:
    """Generate a self-deleting Windows batch script to swap executables and relaunch."""
    current_path = Path(str(current_exe).replace('"', "").replace("\r", "").replace("\n", ""))
    current_str = _escape_batch_path(current_path)
    staged_str = _escape_batch_path(staged_exe)
    work_dir_str = _escape_batch_path(current_path.parent)
    return (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        f"rem Wait ~2 seconds for PID {int(pid)} to exit\r\n"
        "set /a _tries=0\r\n"
        ":_retry\r\n"
        "ping -n 3 127.0.0.1 >nul\r\n"
        f'move /Y "{staged_str}" "{current_str}" >nul 2>&1\r\n'
        "if not errorlevel 1 goto _launch\r\n"
        "set /a _tries+=1\r\n"
        "if %_tries% LSS 5 goto _retry\r\n"
        "goto _cleanup\r\n"
        ":_launch\r\n"
        f'cd /d "{work_dir_str}"\r\n'
        # The new EXE uses the same path and must unpack into its own _MEI directory.
        'set "PYINSTALLER_RESET_ENVIRONMENT=1"\r\n'
        'set "_PYI_ARCHIVE_FILE="\r\n'  # PyInstaller 6.9 predates the reset flag.
        'set "_MEIPASS2="\r\n'  # Older bootloaders use this extraction path.
        f'start "" "{current_str}"\r\n'
        ":_cleanup\r\n"
        '(goto) 2>nul & del "%~f0"\r\n'
    )


def apply_windows_update_and_restart(staged_exe_path: str) -> bool:
    """Stage a self-deleting Windows .bat updater for frozen .exe builds and launch it hidden."""
    if not getattr(sys, "frozen", False):
        return False

    staged_path = Path(staged_exe_path)
    if not staged_path.is_file():
        return False

    current_exe = Path(sys.executable).resolve()
    script_text = build_update_batch_script(
        current_exe=current_exe,
        staged_exe=staged_path.resolve(),
        pid=os.getpid(),
    )

    temp_dir = Path(os.environ.get("TEMP") or tempfile.gettempdir())
    temp_dir.mkdir(parents=True, exist_ok=True)
    fd, bat_name = tempfile.mkstemp(prefix="rms_update_", suffix=".bat", dir=str(temp_dir))
    bat_path = Path(bat_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(script_text)
    except Exception:
        bat_path.unlink(missing_ok=True)
        raise

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    bat_str = str(bat_path)
    if any(ch in bat_str for ch in "&|^()"):
        subprocess.Popen(
            ["cmd.exe", "/c", bat_path.name],
            cwd=str(bat_path.parent),
            creationflags=creationflags,
            close_fds=True,
        )
    else:
        subprocess.Popen(
            ["cmd.exe", "/c", bat_str],
            creationflags=creationflags,
            close_fds=True,
        )
    return True
