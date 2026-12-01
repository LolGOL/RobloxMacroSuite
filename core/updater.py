"""GitHub Releases update checker, downloader, and Windows self-replacing updater."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any
import urllib.error
from urllib.parse import urlparse
import urllib.request

from PySide6.QtCore import QObject, QThread, Signal

from core.version import APP_VERSION, GITHUB_REPO

TARGET_ASSET_NAME = "RobloxMacroSuite.exe"
STAGED_EXE_FILENAME = "RobloxMacroSuite.exe.new"
MIN_UPDATE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
REQUEST_TIMEOUT_SEC = 8
USER_AGENT = "RobloxMacroSuite"

_SEMVER_CORE_RE = re.compile(r"^[vV]?\s*(\d+(?:\.\d+)*)(.*)$")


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
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            raw = response.read().decode("utf-8")
        payload = json.loads(raw)
        return parse_github_release(payload, asset_name=self.asset_name)

    def run(self) -> None:
        try:
            info = self.fetch_latest_release()
        except urllib.error.HTTPError as exc:
            self.check_failed.emit(f"HTTP {exc.code}: {exc.reason}")
            return
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError) as exc:
            self.check_failed.emit(str(exc) or type(exc).__name__)
            return

        if self.isInterruptionRequested():
            return

        if is_newer_version(info.tag_name, self.current_version):
            if not info.download_url:
                self.check_failed.emit(f"Asset '{self.asset_name}' not found in release {info.tag_name}")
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
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.download_url = str(download_url or "").strip()
        self.expected_size = max(0, int(expected_size or 0))
        self.target_dir = Path(target_dir) if target_dir is not None else Path(sys.executable).resolve().parent
        self.timeout = float(timeout)
        self.min_size_bytes = int(min_size_bytes)

    def run(self) -> None:
        parsed = urlparse(self.download_url)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            self.download_failed.emit("Invalid update download URL")
            return

        staged_path = self.target_dir / STAGED_EXE_FILENAME
        request = urllib.request.Request(
            self.download_url,
            headers={"User-Agent": USER_AGENT},
            method="GET",
        )

        self.progress_changed.emit(0)
        try:
            self.target_dir.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                header_len = response.headers.get("Content-Length") if response.headers else None
                total_size = int(header_len) if header_len and header_len.isdigit() else self.expected_size
                downloaded = 0
                last_pct = 0

                with staged_path.open("wb") as fh:
                    while True:
                        if self.isInterruptionRequested():
                            raise InterruptedError("Download cancelled")
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        fh.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            pct = min(100, int((downloaded * 100) / total_size))
                            if pct != last_pct:
                                last_pct = pct
                                self.progress_changed.emit(pct)

            actual_size = staged_path.stat().st_size if staged_path.is_file() else 0
            if actual_size <= self.min_size_bytes:
                staged_path.unlink(missing_ok=True)
                self.download_failed.emit(
                    f"Downloaded file is too small ({actual_size} bytes <= {self.min_size_bytes} bytes)"
                )
                return

            self.progress_changed.emit(100)
            self.download_finished.emit(str(staged_path))
        except InterruptedError as exc:
            staged_path.unlink(missing_ok=True)
            self.download_failed.emit(str(exc))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            staged_path.unlink(missing_ok=True)
            self.download_failed.emit(str(exc) or type(exc).__name__)


def build_update_batch_script(
    current_exe: str | Path,
    staged_exe: str | Path,
    pid: int,
) -> str:
    """Generate a self-deleting Windows batch script to swap executables and relaunch."""
    current_str = str(current_exe).replace('"', "")
    staged_str = str(staged_exe).replace('"', "")
    return (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        f"rem Wait ~2 seconds for PID {int(pid)} to exit\r\n"
        "ping -n 3 127.0.0.1 >nul\r\n"
        f'move /Y "{staged_str}" "{current_str}" >nul\r\n'
        "if errorlevel 1 (\r\n"
        "    ping -n 3 127.0.0.1 >nul\r\n"
        f'    move /Y "{staged_str}" "{current_str}" >nul\r\n'
        ")\r\n"
        f'start "" "{current_str}"\r\n'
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
    subprocess.Popen(
        ["cmd.exe", "/c", str(bat_path)],
        creationflags=creationflags,
        close_fds=True,
    )
    return True
