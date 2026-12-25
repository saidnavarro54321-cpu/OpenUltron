"""Ultron's PC actions on a Linux desktop, and the installer that sets it up there."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ultron.server import assistant_tools, linux_pc, pc_control

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux only")
REPO = Path(__file__).resolve().parents[1]


def _app(folder, file, name, exec_="prog", **extra):
    folder.mkdir(parents=True, exist_ok=True)
    keys = {"Type": "Application", "Name": name, "Exec": exec_, **extra}
    path = folder / f"{file}.desktop"
    path.write_text(
        "[Desktop Entry]\n" + "".join(f"{k}={v}\n" for k, v in keys.items()),
        encoding="utf-8",
    )
    return path


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    """An empty Linux desktop: no apps, home in tmp_path."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "usr"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(
        linux_pc, "_data_dirs", lambda: [tmp_path / "data", tmp_path / "usr"]
    )
    return tmp_path


@pytest.fixture
def ran(monkeypatch):
    """Desktop tools are recorded, not run. Set ran.out to choose what they print."""
    calls = SimpleNamespace(cmds=[], out="", code=0)

    def fake(cmd, **kwargs):
        calls.cmds.append(list(cmd))
        return SimpleNamespace(returncode=calls.code, stdout=calls.out, stderr="")

    monkeypatch.setattr(linux_pc.subprocess, "run", fake)
    monkeypatch.setattr(linux_pc.shutil, "which", lambda name: f"/bin/{name}")
    return calls


def test_opens_apps_by_english_or_spanish_name(desktop, ran):
    apps = desktop / "usr/applications"
    calc = _app(apps, "calc", "Calculator", **{"Name[es]": "Calculadora"})
    code = _app(apps, "code", "Visual Studio Code")
    _app(apps, "codecs", "Codecs")
    _app(apps, "hidden", "Secret Helper", NoDisplay="true")

    for name, launcher in (("Calculadora", calc), ("VS Code", code), ("code", code)):
        assert pc_control.run("open_app", {"name": name}, "abre") == f"Opened {name}."
        assert ran.cmds[-1] == ["gio", "launch", str(launcher)]

    count = len(ran.cmds)
    out = pc_control.run("open_app", {"name": "Secret Helper"}, "abre")
    assert out.startswith("I couldn't find an app") and len(ran.cmds) == count


def test_an_app_that_does_not_start_is_not_reported_as_opened(desktop, ran):
    _app(desktop / "usr/applications", "x", "Spotify")
    ran.code = 1
    with pytest.raises(RuntimeError):
        pc_control.run("open_app", {"name": "Spotify"}, "abre spotify")


def test_program_behind_a_launcher(desktop):
    for exec_, program in (
        ("/usr/bin/gnome-calculator %U", "gnome-calculator"),
        ("env GDK=x11 spotify %U", "spotify"),
        ("/usr/bin/flatpak run --branch=stable org.x.App", "run"),
    ):
        assert linux_pc.program(_app(desktop, "a", "A", exec_)) in (program, "")


def test_close_never_touches_the_desktop_or_ultron(desktop, monkeypatch):
    names = [
        "gnome-shell",
        "systemd",
        "Xwayland",
        "bash",
        "python3.13",
        "ollama",
        "gnome-calculator",
    ]
    procs = [SimpleNamespace(info={"name": n, "username": "u"}) for n in names]
    monkeypatch.setattr(pc_control.psutil, "process_iter", lambda attrs: procs)
    _app(desktop / "usr/applications", "c", "Calculator", "gnome-calculator")

    def matched(name):
        return [p.info["name"] for p in pc_control._match_processes(name)]

    assert matched("calculator") == ["gnome-calculator"]
    for name in (
        "gnome",
        "gnome-shell",
        "systemd",
        "xwayland",
        "bash",
        "python",
        "ollama",
    ):
        assert not set(matched(name)) - {"gnome-calculator"}, name


def test_temp_cleaning_never_walks_the_current_folder(monkeypatch):
    # Path("") is the current folder: with no TEMP, Ultron would have offered to
    # delete its own files.
    monkeypatch.delenv("TEMP", raising=False)
    assert pc_control._temp_dirs() == []
    out = pc_control.run("clean_temp_files", {}, "clean temp files")
    assert isinstance(out, str)


def test_system_status_works():
    assert "disk_free_gb" in str(pc_control.run("system_status", {}, "how is my pc"))


def test_login_apps_are_switched_in_the_users_copy(desktop):
    original = _app(desktop / "config/autostart", "s", "Spotify", Hidden="false")
    out = pc_control.run(
        "set_startup_app",
        {"name": "Spotify", "enabled": False},
        "stop spotify at startup",
    )
    assert "Windows" not in out["confirm"]
    pc_control.execute(out["action"], out["args"])

    assert "Hidden=true" in original.read_text()
    listed = pc_control.run("startup_apps", {}, "startup apps")["startup_apps"]
    spotify = next(e for e in listed if e["name"] == "Spotify")
    assert spotify["enabled"] is False and "file" not in spotify


def test_sound_brightness_lock_and_power(ran):
    def media(**args):
        return assistant_tools.run("media_control", args, "music")

    assert media(action="play_pause") == "Done: play pause."
    assert ran.cmds[-1] == ["playerctl", "play-pause"]
    ran.out = "Volume: front-left: 62259 /  95% / -1.34 dB"
    assert media(action="volume_up") == "Volume set to 100%."
    assert media(action="set_volume", level=30) == "Volume set to 30%."
    assert ran.cmds[-1][-1] == "30%"

    out = assistant_tools.run("set_brightness", {"level": 40}, "brightness 40")
    assert out == "Brightness set to 40%."
    ran.out = "3\n"
    assert assistant_tools.run("lock_pc", {}, "lock") == "PC locked."
    assert ran.cmds[-1] == ["loginctl", "lock-session", "3"]

    # Power still waits for a yes.
    count = len(ran.cmds)
    out = assistant_tools.run("power", {"action": "restart"}, "restart the pc")
    assert "confirm" in out and len(ran.cmds) == count
    assistant_tools.execute(out["action"], out["args"])
    assert ran.cmds[-1] == ["systemctl", "reboot"]


def test_missing_tool_says_what_to_install(monkeypatch):
    monkeypatch.setattr(linux_pc.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="sudo apt install playerctl"):
        linux_pc.media("next")


def test_finds_files_in_a_spanish_desktop(desktop, monkeypatch):
    monkeypatch.setattr(assistant_tools, "_HOME", desktop)
    (desktop / "config").mkdir()
    (desktop / "config/user-dirs.dirs").write_text(
        'XDG_DOWNLOAD_DIR="$HOME/Descargas"\nXDG_MUSIC_DIR="$HOME/"\n'
    )
    (desktop / "Descargas").mkdir()
    (desktop / "Descargas/plano.pdf").touch()

    found = assistant_tools.find_files(kind="pdf", folder="Downloads")
    assert [p.name for p in found] == ["plano.pdf"]
    assert linux_pc.user_dir(desktop, "Music") == desktop / "Music"  # "$HOME/" = off


# -- the installer ---------------------------------------------------------------------

_FAKE = """#!/bin/bash
echo "$(basename "$0") $*" >> "$LOG"
case "$(basename "$0") $*" in
    "sudo "*|"npm "*|"playwright "*) ;;
    "ollama pull"*) exit ${OLLAMA_PULL:-0} ;;
    "uv sync"*) mkdir -p .venv/bin
        cp "$0" .venv/bin/ultron; cp "$0" .venv/bin/playwright ;;
    "ultron init"*) mkdir -p ~/.openjarvis; echo nueva > ~/.openjarvis/config.toml ;;
esac
"""


@pytest.mark.skipif(
    not shutil.which("git") or os.geteuid() == 0, reason="needs git, not root"
)
def test_installer_runs_twice_and_keeps_the_users_choices(tmp_path):
    home, tools, log = tmp_path / "home", tmp_path / "bin", tmp_path / "log"
    own = home / ".local/share/ultron"
    script = REPO / "deploy/linux/instalar-ultron.sh"
    node = re.search(r"local node=(\S+)", script.read_text())[1]
    for folder in (tools, own / "uv/bin", own / f"node-{node}/bin"):
        folder.mkdir(parents=True)
    fakes = [tools / n for n in ("sudo", "apt-get", "systemctl", "ollama")]
    fakes += [
        own / "uv/bin/uv",
        own / f"node-{node}/bin/node",
        own / f"node-{node}/bin/npm",
    ]
    for fake in fakes:
        fake.write_text(_FAKE)
        fake.chmod(0o755)

    source = tmp_path / "source"
    shutil.copytree(REPO / "deploy/linux", source / "deploy/linux")
    (source / "frontend").mkdir()
    (source / "frontend/package.json").write_text("{}")
    git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@t"]
    for args in (["init", "-qb", "prueba"], ["add", "."], ["commit", "-qm", "x"]):
        subprocess.run([*git, *args], check=True)

    env = {
        "HOME": str(home), "LOG": str(log), "PATH": f"{tools}:{os.environ['PATH']}",
        "ULTRON_REPO": str(source), "ULTRON_RAMA": "prueba",
    }  # fmt: skip

    def install(**extra):
        cmd = ["bash", str(script)]
        return subprocess.run(cmd, env=env | extra, capture_output=True, text=True)

    first = install()
    assert first.returncode == 0 and "LISTO" in first.stdout, (
        first.stdout + first.stderr
    )
    unit = (home / ".config/systemd/user/ultron.service").read_text()
    assert f'"{home}/OpenUltron/.venv/bin/ultron" serve --host 127.0.0.1' in unit
    # Without it the server refuses the panel it serves itself.
    assert "Environment=ULTRON_HUD_PORT=8000" in unit
    assert "@DESTINO@" not in unit.split("[Service]")[1]
    login = home / ".config/autostart/ultron.desktop"
    assert "--fondo" in login.read_text()
    assert (
        "--fondo" not in (home / ".local/share/applications/ultron.desktop").read_text()
    )

    config = home / ".openjarvis/config.toml"
    config.write_text("mia")
    login.write_text("quitado")
    assert install().returncode == 0
    assert (config.read_text(), login.read_text()) == ("mia", "quitado")

    broken = install(OLLAMA_PULL="1")
    assert broken.returncode == 1 and "LISTO" not in broken.stdout
    assert broken.stderr.count("SE DETUVO") == 1
