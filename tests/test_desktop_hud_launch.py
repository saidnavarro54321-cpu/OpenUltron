"""Tests that ensure_services launches the HUD via python -m ultron.cli (#46)."""

from __future__ import annotations

from pathlib import Path

import pytest

ultron_desktop = pytest.importorskip("ultron.ultron_desktop")


@pytest.fixture(autouse=True)
def _nothing_built(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The same answers whether or not the panel was built in this folder."""
    monkeypatch.setattr(ultron_desktop, "ROOT", tmp_path)


def test_ensure_services_starts_hud_with_python_module_not_ultron_exe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    class _FakeProc:
        pass

    def fake_popen(cmd, **_kwargs):
        calls.append(list(cmd))
        return _FakeProc()

    monkeypatch.setattr(ultron_desktop, "HOME_DIR", tmp_path)
    monkeypatch.setattr(ultron_desktop, "ROOT", tmp_path)
    monkeypatch.setattr(ultron_desktop, "_CHILDREN", [])
    monkeypatch.setattr(ultron_desktop, "_uses_local_omniroute", lambda: False)
    monkeypatch.setattr(ultron_desktop, "_api_port", lambda: 8123)
    monkeypatch.setattr(ultron_desktop, "_pick_port", lambda *_a, **_k: 5273)
    monkeypatch.setattr(ultron_desktop, "_is_hud", lambda _port: False)
    monkeypatch.setattr(ultron_desktop, "_port_open", lambda _port: True)
    monkeypatch.setattr(ultron_desktop.subprocess, "Popen", fake_popen)

    ultron_desktop.ensure_services()

    assert len(calls) == 1
    cmd = calls[0]
    expected_py = str(tmp_path / ".venv" / "Scripts" / "python.exe")
    assert cmd[:4] == [expected_py, "-m", "ultron.cli", "gui"]
    assert cmd[4:] == [
        "--no-browser",
        "--no-server",
        "--api-port",
        "8123",
        "--frontend-port",
        "5273",
    ]
    assert not any("ultron.exe" in part.lower() for part in cmd)


def test_built_panel_needs_only_the_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The installer builds the panel; then no Node process is started at all."""
    page = tmp_path / "src/ultron/server/static/index.html"
    page.parent.mkdir(parents=True)
    page.touch()
    calls: list[list[str]] = []
    up = iter([False])  # the server is down when asked first, up afterwards

    monkeypatch.setattr(ultron_desktop, "HOME_DIR", tmp_path)
    for name in ("_CHILDREN", "API", "HUD", "HUD_PORT"):  # put back after the test
        monkeypatch.setattr(ultron_desktop, name, [])
    monkeypatch.setenv("ULTRON_HUD_PORT", "5200")
    monkeypatch.setattr(ultron_desktop, "_uses_local_omniroute", lambda: False)
    monkeypatch.setattr(ultron_desktop, "_api_port", lambda: 8123)
    monkeypatch.setattr(ultron_desktop, "_port_open", lambda _port: next(up, True))
    monkeypatch.setattr(ultron_desktop, "_is_hud", lambda port: port == 8123)
    monkeypatch.setattr(ultron_desktop, "_focus_hud", lambda: False)
    monkeypatch.setattr(ultron_desktop, "_hud_window", lambda: 1)
    monkeypatch.setattr(ultron_desktop, "EDGE", Path("msedge.exe"))
    monkeypatch.setattr(
        ultron_desktop.subprocess, "Popen", lambda cmd, **_k: calls.append(list(cmd))
    )

    ultron_desktop.ensure_services()
    assert [cmd[1:] for cmd in calls] == [
        ["-m", "ultron.cli", "serve", "--port", "8123"]
    ]
    # Without this the server answers 403 to its own page.
    assert ultron_desktop.os.environ["ULTRON_HUD_PORT"] == "8123"

    ultron_desktop.open_hud()
    _join_hud_threads()
    assert calls[1][1] == "--app=http://127.0.0.1:8123/ultron?app=1"


def test_server_that_quit_is_started_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Right after Windows starts Ollama may not be up yet, and the server quits."""

    class _Server:
        def __init__(self, cmd, **_kwargs):
            assert "serve" in cmd
            started.append(self)

        def poll(self):
            return 1 if len(started) < 3 else None  # Ollama is up for the third one

    started: list[_Server] = []
    monkeypatch.setattr(ultron_desktop, "HOME_DIR", tmp_path)
    for name in ("API", "HUD", "HUD_PORT"):  # put back after the test
        monkeypatch.setattr(ultron_desktop, name, None)
    monkeypatch.setattr(ultron_desktop, "_CHILDREN", [])
    monkeypatch.setattr(ultron_desktop, "_uses_local_omniroute", lambda: False)
    monkeypatch.setattr(ultron_desktop, "_pick_port", lambda *_a: 8123)
    monkeypatch.setattr(ultron_desktop, "_port_open", lambda _port: len(started) == 3)
    monkeypatch.setattr(ultron_desktop.time, "sleep", lambda _s: None)
    monkeypatch.setattr(ultron_desktop.subprocess, "Popen", _Server)

    ultron_desktop.ensure_services()

    assert len(started) == 3
    assert ultron_desktop._CHILDREN == [started[2]]


def _join_hud_threads() -> None:
    import threading

    for t in threading.enumerate():
        if t.name == "ultron-open-hud":
            t.join(timeout=5)


def test_open_hud_deduplicates_rapid_clicks(monkeypatch: pytest.MonkeyPatch) -> None:
    import threading

    gate = threading.Event()
    calls: list[list[str]] = []

    monkeypatch.setattr(ultron_desktop, "_hud_window", lambda: 0)
    monkeypatch.setattr(ultron_desktop, "EDGE", Path("msedge.exe"))
    monkeypatch.setattr(ultron_desktop, "_is_hud", lambda p: gate.wait(2) and p == 5173)
    monkeypatch.setattr(ultron_desktop.time, "sleep", lambda _s: None)
    monkeypatch.setattr(
        ultron_desktop.subprocess, "Popen", lambda cmd, **_k: calls.append(list(cmd))
    )

    for _ in range(5):
        ultron_desktop.open_hud()
    gate.set()
    _join_hud_threads()

    assert len(calls) == 1


def test_open_hud_rechecks_window_before_launching_edge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []
    focus_checks = iter([False, True])
    focus_count = 0

    def fake_focus() -> bool:
        nonlocal focus_count
        focus_count += 1
        return next(focus_checks, True)

    monkeypatch.setattr(ultron_desktop, "_focus_hud", fake_focus)
    monkeypatch.setattr(ultron_desktop, "EDGE", Path("msedge.exe"))
    monkeypatch.setattr(ultron_desktop, "_is_hud", lambda p: p == 5173)
    monkeypatch.setattr(
        ultron_desktop.subprocess, "Popen", lambda cmd, **_k: calls.append(list(cmd))
    )

    ultron_desktop.open_hud()
    _join_hud_threads()

    assert focus_count == 2
    assert calls == []
