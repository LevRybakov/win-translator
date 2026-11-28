"""Unit tests for the application auto-updater."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from win_translator import updater


def test_version_comparison() -> None:
    assert updater.is_newer_version("1.0.1", "1.0.0") is True
    assert updater.is_newer_version("v1.2.0", "1.1.9") is True
    assert updater.is_newer_version("1.0.0", "1.0.0") is False
    assert updater.is_newer_version("0.9.9", "1.0.0") is False


def test_normalize_update_url() -> None:
    assert (
        updater.normalize_update_url("user/win-translator")
        == "https://api.github.com/repos/user/win-translator/releases/latest"
    )
    assert (
        updater.normalize_update_url("https://github.com/user/win-translator/")
        == "https://api.github.com/repos/user/win-translator/releases/latest"
    )
    assert (
        updater.normalize_update_url("https://example.com/update.json")
        == "https://example.com/update.json"
    )


def test_check_for_updates_github_release(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "tag_name": "v1.2.0",
        "body": "Bug fixes and tray improvements",
        "html_url": "https://github.com/user/win-translator/releases/tag/v1.2.0",
        "assets": [
            {
                "name": "WinTranslator.exe",
                "browser_download_url": "https://example.com/WinTranslator.exe",
            },
            {
                "name": "WinTranslatorSetup.exe",
                "browser_download_url": "https://example.com/WinTranslatorSetup.exe",
            },
        ],
    }

    fake_resp = MagicMock()
    fake_resp.read.return_value = json.dumps(payload).encode("utf-8")
    fake_resp.__enter__.return_value = fake_resp

    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda req, timeout=10.0: fake_resp)

    info = updater.check_for_updates("user/win-translator", current_version="1.0.0")
    assert info is not None
    assert info.version == "1.2.0"
    assert info.asset_name == "WinTranslatorSetup.exe"
    assert info.download_url == "https://example.com/WinTranslatorSetup.exe"

    assert updater.check_for_updates("user/win-translator", current_version="1.2.0") is None


def test_download_update_writes_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = b"MZ_FAKE_INSTALLER"

    class _FakeStream(io.BytesIO):
        def __init__(self, content: bytes) -> None:
            super().__init__(content)
            self.headers = {"Content-Length": str(len(content))}

        def __enter__(self) -> "_FakeStream":
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    monkeypatch.setattr(
        updater.urllib.request,
        "urlopen",
        lambda req, timeout=60.0: _FakeStream(data),
    )

    progress_events: list[tuple[int, int]] = []
    out_path = updater.download_update(
        "https://example.com/WinTranslatorSetup.exe",
        dest_dir=tmp_path,
        progress_callback=lambda done, total: progress_events.append((done, total)),
    )

    assert out_path == tmp_path / "WinTranslatorSetup.exe"
    assert out_path.read_bytes() == data
    assert not (tmp_path / "WinTranslatorSetup.exe.part").exists()
    assert progress_events == [(len(data), len(data))]


def test_download_update_rejects_incomplete_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _TruncatedStream(io.BytesIO):
        def __init__(self) -> None:
            super().__init__(b"abc")
            self.headers = {"Content-Length": "100"}

        def __enter__(self) -> "_TruncatedStream":
            return self

        def __exit__(self, *args: object) -> None:
            self.close()

    monkeypatch.setattr(
        updater.urllib.request,
        "urlopen",
        lambda req, timeout=60.0: _TruncatedStream(),
    )

    with pytest.raises(updater.UpdateError):
        updater.download_update("https://example.com/WinTranslatorSetup.exe", dest_dir=tmp_path)

    assert not (tmp_path / "WinTranslatorSetup.exe").exists()
    assert not (tmp_path / "WinTranslatorSetup.exe.part").exists()


def test_resolve_update_url_and_launch_installer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(updater, "DEFAULT_UPDATE_URL", "owner/default-repo")
    assert updater.resolve_update_url("") == "owner/default-repo"
    assert updater.resolve_update_url("other/repo") == "other/repo"

    popen_calls: list[tuple[list[str], dict[str, object]]] = []

    def _fake_popen(args: list[str], **kwargs: object) -> MagicMock:
        popen_calls.append((args, kwargs))
        return MagicMock()

    monkeypatch.setenv("_MEIPASS2", str(tmp_path / "_MEI12345"))
    monkeypatch.setenv("_MEIPASS", str(tmp_path / "_MEI12345"))
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", str(tmp_path / "_MEI12345"))
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", str(tmp_path / "WinTranslator.exe"))
    monkeypatch.setenv("_PYI_PARENT_PROCESS_LEVEL", "1")
    monkeypatch.setattr(updater.sys, "_MEIPASS", str(tmp_path / "_MEI12345"), raising=False)
    monkeypatch.setenv("PATH", f"{tmp_path / '_MEI12345'};C:\\Windows\\System32")

    monkeypatch.setattr(updater.subprocess, "Popen", _fake_popen)
    installer = tmp_path / "WinTranslatorSetup.exe"
    updater.launch_installer(installer, silent=True)

    assert len(popen_calls) == 1
    args, kwargs = popen_calls[0]
    assert args[0] == str(installer)
    for flag in (
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
        "/RESTARTAPPLICATIONS",
    ):
        assert flag in args
    assert kwargs["close_fds"] is True
    env = kwargs["env"]
    assert isinstance(env, dict)
    assert "_MEIPASS2" not in env
    assert "_MEIPASS" not in env
    assert "_PYI_APPLICATION_HOME_DIR" not in env
    assert "_PYI_ARCHIVE_FILE" not in env
    assert "_PYI_PARENT_PROCESS_LEVEL" not in env
    assert "_MEI12345" not in env["PATH"]
