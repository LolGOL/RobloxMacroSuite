"""GitHub Releases update checker and verified executable downloader."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from http.client import HTTPException
import json
import logging
from pathlib import Path
import re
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
CHECKSUM_ASSET_NAME = "RobloxMacroSuite.exe.sha256"
STAGED_EXE_FILENAME = "RobloxMacroSuite.exe.new"
STAGING_PREFIX = ".rms-update-"
MIN_UPDATE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_UPDATE_SIZE_BYTES = 250 * 1024 * 1024  # 250 MB
REQUEST_TIMEOUT_SEC = 8
USER_AGENT = "RobloxMacroSuite"
_MAX_CHECKSUM_BYTES = 1024

_SEMVER_CORE_RE = re.compile(r"^[vV]?\s*(\d+(?:\.\d+)*)(.*)$")
_GITHUB_DIGEST_RE = re.compile(r"sha256:([0-9a-f]{64})", re.IGNORECASE | re.ASCII)
_CHECKSUM_FILE_RE = re.compile(
    rf"([0-9a-f]{{64}})(?:[ \t]+\*?{re.escape(TARGET_ASSET_NAME)})?", re.IGNORECASE,
)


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


@dataclass(frozen=True)
class VerifiedUpdate:
    path: Path
    sha256: str

    def is_staging_path(self) -> bool:
        directory = self.path.parent
        return (
            self.path.name == STAGED_EXE_FILENAME
            and directory.name.startswith(STAGING_PREFIX)
            and not directory.is_symlink()
            and not directory.is_junction()
        )

    def discard(self) -> None:
        if not self.is_staging_path():
            return
        try:
            self.path.unlink(missing_ok=True)
            self.path.parent.rmdir()
        except OSError:
            logger.warning("Could not clean update staging at %s", self.path.parent, exc_info=True)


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
                checksum_name = (
                    CHECKSUM_ASSET_NAME if asset_name == TARGET_ASSET_NAME else f"{found_name}.sha256"
                ).casefold()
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
        except (HTTPException, ValueError, OSError) as exc:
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
    download_finished = Signal(object)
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
        self.target_dir = Path(target_dir) if target_dir is not None else Path(sys.executable).resolve().parent
        self.timeout = float(timeout)
        self.min_size_bytes = int(min_size_bytes)
        self.max_size_bytes = int(max_size_bytes)
        self._lock = threading.Lock()
        self._active_response: Any = None
        self._pending_update: VerifiedUpdate | None = None

    def cancel(self) -> None:
        self.requestInterruption()
        with self._lock:
            resp = self._active_response
            pending = self._pending_update
            self._pending_update = None
        if pending is not None:
            pending.discard()
        if resp is not None:
            try:
                resp.close()
            except Exception as exc:
                logger.debug("Error closing update download response on cancel: %s", exc)

    def take_verified_update(self, update: VerifiedUpdate) -> bool:
        """Transfer cleanup responsibility from the worker to the installer."""
        with self._lock:
            if self._pending_update is not update:
                return False
            self._pending_update = None
            return True

    def _resolve_staged_path(self) -> Path:
        try:
            self.target_dir.mkdir(parents=True, exist_ok=True)
            directory = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=self.target_dir))
        except OSError as exc:
            raise OSError(tr("set.upd_stage_failed", err=exc)) from exc
        return directory / STAGED_EXE_FILENAME

    def _expected_sha256(self) -> str:
        if self.asset_digest is not None:
            match = _GITHUB_DIGEST_RE.fullmatch(self.asset_digest)
        elif self.checksum_url is not None:
            _require_https(self.checksum_url)
            request = urllib.request.Request(self.checksum_url, headers={"User-Agent": USER_AGENT})
            with _HTTPS_OPENER.open(request, timeout=self.timeout) as response:
                with self._lock:
                    self._active_response = response
                try:
                    if self.isInterruptionRequested():
                        raise InterruptedError("Download cancelled")
                    raw = response.read(_MAX_CHECKSUM_BYTES + 1)
                    length = response.headers.get("Content-Length") if response.headers else None
                    if length and length.isdecimal() and len(raw) != int(length):
                        raise ValueError(tr("set.upd_bad_checksum"))
                finally:
                    with self._lock:
                        self._active_response = None
            match = (
                _CHECKSUM_FILE_RE.fullmatch(raw.decode("ascii").strip())
                if len(raw) <= _MAX_CHECKSUM_BYTES and raw.isascii()
                else None
            )
        else:
            raise ValueError(tr("set.upd_missing_checksum"))

        if match is None:
            raise ValueError(tr("set.upd_bad_checksum"))
        return match[1].lower()

    def run(self) -> None:
        update: VerifiedUpdate | None = None
        try:
            _require_https(self.download_url)
            self.progress_changed.emit(0)
            expected_sha256 = self._expected_sha256()
            if self.isInterruptionRequested():
                return
            if self.expected_size > self.max_size_bytes:
                raise ValueError(tr("set.upd_too_large"))
            sha256 = hashlib.sha256()
            request = urllib.request.Request(self.download_url, headers={"User-Agent": USER_AGENT})
            staged_path = self._resolve_staged_path()
            update = VerifiedUpdate(staged_path, expected_sha256)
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

                    with staged_path.open("xb") as fh:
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
                            sha256.update(chunk)
                            if total_size > 0:
                                pct = min(99, downloaded * 100 // total_size)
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
            if sha256.hexdigest() != expected_sha256:
                raise ValueError(tr("set.upd_bad_checksum"))
            with self._lock:
                if self.isInterruptionRequested():
                    return
                self._pending_update = ready = update
                update = None

            self.progress_changed.emit(100)
            self.download_finished.emit(ready)
        except (HTTPException, OSError, ValueError) as exc:
            if not self.isInterruptionRequested():
                self.download_failed.emit(str(exc) or type(exc).__name__)
        finally:
            if update is not None:
                update.discard()
