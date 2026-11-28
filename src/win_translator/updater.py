"""Application auto-updater supporting GitHub Releases and custom JSON manifests."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from win_translator import __version__

DEFAULT_UPDATE_URL = os.environ.get(
    "WIN_TRANSLATOR_UPDATE_URL", "LevRybakov/win-translator"
).strip()
_USER_AGENT = "WinTranslator-Updater/1.0"


class UpdateError(RuntimeError):
    """Raised when checking or downloading an update fails."""


@dataclass(frozen=True)
class UpdateInfo:
    """Metadata for an available application update."""

    version: str
    download_url: str
    release_notes: str = ""
    html_url: str = ""
    asset_name: str = "WinTranslatorSetup.exe"


def parse_version(version: str) -> tuple[int, ...]:
    """Parse a semantic version string (e.g. 'v1.2.3') into a comparable tuple."""
    clean = version.strip().lstrip("vV")
    parts = [int(part) for part in re.findall(r"\d+", clean)]
    return tuple(parts) if parts else (0,)


def is_newer_version(remote_version: str, current_version: str = __version__) -> bool:
    """Return True if remote_version is strictly newer than current_version."""
    remote_parts = list(parse_version(remote_version))
    current_parts = list(parse_version(current_version))
    max_len = max(len(remote_parts), len(current_parts))
    remote_parts.extend([0] * (max_len - len(remote_parts)))
    current_parts.extend([0] * (max_len - len(current_parts)))
    return tuple(remote_parts) > tuple(current_parts)


def resolve_update_url(configured_url: str = "") -> str:
    """Return configured update URL or fall back to DEFAULT_UPDATE_URL."""
    return configured_url.strip() or DEFAULT_UPDATE_URL.strip()


def normalize_update_url(raw_url: str) -> str:
    """Convert shorthand 'owner/repo' or GitHub repo URL to the latest release API URL."""
    url = raw_url.strip()
    if not url:
        return ""
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", url):
        return f"https://api.github.com/repos/{url}/releases/latest"
    github_repo = re.match(r"^https?://github\.com/([^/]+/[^/]+)/?$", url)
    if github_repo:
        return f"https://api.github.com/repos/{github_repo.group(1)}/releases/latest"
    return url


def _parse_update_payload(payload: dict) -> UpdateInfo:
    # GitHub Releases API format
    if "tag_name" in payload:
        version = str(payload.get("tag_name") or payload.get("name") or "").strip()
        assets = payload.get("assets") or []
        download_url = ""
        asset_name = "WinTranslatorSetup.exe"
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name", ""))
            url = str(asset.get("browser_download_url", ""))
            if name.lower().endswith(".exe") and url:
                download_url = url
                asset_name = name
                if "setup" in name.lower():
                    break
        if not version or not download_url:
            raise UpdateError("В релизе на GitHub не найден установщик (.exe).")
        return UpdateInfo(
            version=version.lstrip("vV"),
            download_url=download_url,
            release_notes=str(payload.get("body") or "").strip(),
            html_url=str(payload.get("html_url") or "").strip(),
            asset_name=asset_name,
        )

    # Custom JSON manifest format: {"version": "1.0.1", "download_url": "..."}
    version = str(payload.get("version") or "").strip()
    download_url = str(payload.get("download_url") or payload.get("url") or "").strip()
    if not version or not download_url:
        raise UpdateError("Некорректный формат манифеста обновлений.")
    return UpdateInfo(
        version=version.lstrip("vV"),
        download_url=download_url,
        release_notes=str(payload.get("release_notes") or payload.get("notes") or "").strip(),
        html_url=str(payload.get("html_url") or "").strip(),
        asset_name=str(payload.get("asset_name") or "WinTranslatorSetup.exe"),
    )


def check_for_updates(
    feed_url: str,
    current_version: str = __version__,
    timeout: float = 10.0,
) -> UpdateInfo | None:
    """Check feed_url for a newer release; return UpdateInfo or None if up to date."""
    normalized = normalize_update_url(feed_url)
    if not normalized:
        return None

    req = urllib.request.Request(
        normalized,
        headers={
            "Accept": "application/vnd.github+json, application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Не удалось проверить обновления: {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise UpdateError("Сервер вернул некорректный JSON при проверке обновлений.") from exc

    if not isinstance(payload, dict):
        raise UpdateError("Ожидался JSON-объект от сервера обновлений.")

    info = _parse_update_payload(payload)
    if is_newer_version(info.version, current_version):
        return info
    return None


def download_update(
    download_url: str,
    asset_name: str = "WinTranslatorSetup.exe",
    dest_dir: Path | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    timeout: float = 60.0,
) -> Path:
    """Download the installer executable and return its local path."""
    target_dir = dest_dir or (Path(tempfile.gettempdir()) / "WinTranslatorUpdates")
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = os.path.basename(asset_name) or "WinTranslatorSetup.exe"
    target_path = target_dir / safe_name
    part_path = target_dir / f"{safe_name}.part"

    req = urllib.request.Request(download_url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total_size = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            with part_path.open("wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback is not None:
                        progress_callback(downloaded, total_size)
        if downloaded <= 0 or (total_size > 0 and downloaded != total_size):
            raise UpdateError("Загруженный файл обновления повреждён или неполный.")
        os.replace(part_path, target_path)
    except UpdateError:
        part_path.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        part_path.unlink(missing_ok=True)
        raise UpdateError(f"Не удалось скачать обновление: {exc}") from exc

    return target_path


def _clean_installer_env() -> dict[str, str]:
    """Return environment without PyInstaller _PYI_*/_MEIPASS* variables."""
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("_PYI_") or key.startswith("_MEIPASS"):
            env.pop(key, None)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and "PATH" in env:
        meipass_norm = os.path.normcase(os.path.abspath(str(meipass)))
        env["PATH"] = os.pathsep.join(
            entry
            for entry in env["PATH"].split(os.pathsep)
            if entry and os.path.normcase(os.path.abspath(entry)) != meipass_norm
        )
    return env


def launch_installer(installer_path: Path, silent: bool = True) -> None:
    """Start the downloaded Inno Setup installer to update the application."""
    args = [str(installer_path)]
    if silent:
        args.extend(
            [
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
            ]
        )
    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    subprocess.Popen(
        args,
        close_fds=True,
        creationflags=creationflags,
        env=_clean_installer_env(),
    )
