"""What Ultron does on a Linux desktop: apps, sound, clipboard, lock, power, login apps.

pc_control and assistant_tools keep the rules (what needs a yes); this only does the
action, with each desktop's standard command-line tools. Fixed programs, argument
lists, no shell. No reading or clicking of other apps' windows: that is Windows only.
"""

from __future__ import annotations

import configparser
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

LINUX = sys.platform == "linux"

# What people call an app -> names its launcher may have, in English or Spanish.
_ALSO = {
    "calc": ["calculator"],
    "calculadora": ["calculator"],
    "chrome": ["google chrome", "chromium"],
    "edge": ["microsoft edge"],
    "browser": ["firefox", "google chrome", "chromium", "brave"],
    "navegador": ["firefox", "google chrome", "chromium", "brave"],
    "vs code": ["visual studio code"],
    "vscode": ["visual studio code"],
    "notepad": ["text editor"],
    "bloc de notas": ["text editor"],
    "file explorer": ["files"],
    "explorer": ["files"],
    "explorador": ["files"],
    "explorador de archivos": ["files"],
    "archivos": ["files"],
    "settings": ["system settings"],
    "configuracion": ["settings", "system settings"],
    "configuración": ["settings", "system settings"],
    "control panel": ["settings", "system settings"],
    "panel de control": ["settings", "system settings"],
    "task manager": ["system monitor"],
    "administrador de tareas": ["system monitor"],
    "cmd": ["terminal"],
    "command prompt": ["terminal"],
    "powershell": ["terminal"],
}

# Closing one of these ends the session, or Ultron itself.
PROTECTED = re.compile(
    r"systemd|init|dbus|login|gdm|sddm|lightdm|xorg|xwayland|wayland|gnome-shell|"
    r"gnome-session|gnome-keyring|mutter|muffin|cinnamon|plasma|kwin|ksmserver|xfce4|"
    r"xfwm4|mate-|pipewire|wireplumber|pulseaudio|xdg-|gvfs|ibus|polkit|"
    r"(ba|da|z|fi)?sh$|sudo|ssh|python|npm|node|uv$|ollama|ultron"
)
# Programs that start others: their name says nothing about the app.
_STARTERS = {"env", "flatpak", "snap", "sh", "bash", "python", "python3", "java"}


def _data_dirs() -> list[Path]:
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    shared = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    dirs = [home, *map(Path, shared.split(":"))]
    dirs += [
        home / "flatpak/exports/share",
        Path("/var/lib/flatpak/exports/share"),
        Path("/var/lib/snapd/desktop"),
    ]
    return list(dict.fromkeys(dirs))


def _entry(path: Path) -> dict[str, str]:
    """The [Desktop Entry] section of a .desktop file, or {} if it can't be read."""
    ini = configparser.RawConfigParser(strict=False, delimiters=("=",))
    ini.optionxform = str  # keys are case sensitive
    try:
        ini.read_string(path.read_text(encoding="utf-8", errors="replace"))
        return dict(ini["Desktop Entry"])
    except (OSError, configparser.Error, KeyError):
        return {}


def apps() -> dict[str, Path]:
    """App name (English and Spanish, lower case) -> its launcher."""
    found: dict[str, Path] = {}
    seen: set[str] = set()
    for root in _data_dirs():
        for path in sorted((root / "applications").glob("*.desktop")):
            if path.name in seen:  # the user's copy wins over the system's
                continue
            seen.add(path.name)
            e = _entry(path)
            if e.get("Type") != "Application" or "true" in (
                e.get("NoDisplay", "").lower(),
                e.get("Hidden", "").lower(),
            ):
                continue
            for key in ("Name", "Name[es]"):
                if name := e.get(key, "").strip().lower():
                    found.setdefault(name, path)
    return found


def find(name: str) -> Path | None:
    """The launcher for what the user called *name*."""
    installed = apps()
    wanted = [name, *_ALSO.get(name, [])]
    for want in wanted:
        if want in installed:
            return installed[want]
    for want in wanted:  # whole words, then the shortest name: "code" isn't "Codecs"
        hits = [n for n in installed if re.search(rf"\b{re.escape(want)}\b", n)]
        if want and hits:
            return installed[min(hits, key=len)]
    return None


def program(path: Path) -> str:
    """The program a launcher runs ("" when it can't be told from its name)."""
    for word in _entry(path).get("Exec", "").split():
        name = os.path.basename(word.strip('"')).lower()
        if "=" in word or name in _STARTERS:
            continue
        return "" if word.startswith("-") else name
    return ""


def _run(package: str, *cmd: str, check: bool = True) -> str:
    """Run a desktop tool. The error says what to install when it is missing."""
    if not shutil.which(cmd[0]):
        raise RuntimeError(
            f"this needs {cmd[0]}. Install it with: sudo apt install {package}"
        )
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    if check and r.returncode:
        raise RuntimeError(
            f"{cmd[0]}: {(r.stderr or r.stdout).strip()[:200] or 'failed'}"
        )
    return r.stdout


def launch(path: Path) -> None:
    if not shutil.which("gio"):
        raise RuntimeError(
            "this needs gio. Install it with: sudo apt install libglib2.0-bin"
        )
    # No pipes: the app inherits them, and reading them would wait until it closes.
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if subprocess.run(["gio", "launch", str(path)], timeout=15, **quiet).returncode:
        raise RuntimeError(f"{path.stem} refused to start.")


_PLAYER = {
    "play_pause": "play-pause",
    "next": "next",
    "previous": "previous",
    "stop": "stop",
}


def media(action: str, level: int = 0) -> str:
    if action in _PLAYER:
        _run("playerctl", "playerctl", _PLAYER[action])
        return f"Done: {action.replace('_', ' ')}."
    if action == "mute":
        _run("pulseaudio-utils", "pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle")
        return "Done: mute."
    if action in ("volume_up", "volume_down"):
        now = _run("pulseaudio-utils", "pactl", "get-sink-volume", "@DEFAULT_SINK@")
        m = re.search(r"(\d+)%", now)
        level = (int(m[1]) if m else 50) + (10 if action == "volume_up" else -10)
    elif action != "set_volume":
        return f"Unknown media action {action}."
    level = max(0, min(level, 100))
    _run("pulseaudio-utils", "pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{level}%")
    return f"Volume set to {level}%."


def brightness(level: int) -> str:
    try:
        _run("brightnessctl", "brightnessctl", "--class=backlight", "set", f"{level}%")
    except RuntimeError as exc:
        if "sudo apt" in str(exc):
            raise
        return "This screen doesn't allow brightness control."
    return f"Brightness set to {level}%."


def clipboard() -> str:
    # Both exit with an error when there is nothing copied.
    if os.environ.get("WAYLAND_DISPLAY"):
        return _run(
            "wl-clipboard", "wl-paste", "--no-newline", "--type", "text", check=False
        )
    return _run("xclip", "xclip", "-o", "-selection", "clipboard", check=False)


def lock() -> None:
    # Ultron runs as a service, outside the desktop session, so name that session.
    show = ("loginctl", "show-user", str(os.getuid()), "--property=Display", "--value")
    session = _run("systemd", *show).strip()
    if not session:
        raise RuntimeError("I can't find your desktop session.")
    _run("systemd", "loginctl", "lock-session", session)


def power(action: str) -> None:
    verb = {"sleep": "suspend", "restart": "reboot", "shut down": "poweroff"}[action]
    _run("systemd", "systemctl", verb)


def user_dir(home: Path, name: str) -> Path:
    """The user's "Downloads" folder, which a Spanish desktop calls "Descargas"."""
    key = {"Documents": "DOCUMENTS", "Downloads": "DOWNLOAD"}.get(name, name.upper())
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    try:
        text = (config / "user-dirs.dirs").read_text(encoding="utf-8")
    except OSError:
        return home / name
    m = re.search(rf'^XDG_{key}_DIR="\$HOME/([^"\n]+)"', text, re.M)
    return home / m[1] if m else home / name  # "$HOME/" alone means the folder is off


def _autostart() -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "autostart"


def startup_entries() -> list[dict[str, Any]]:
    out, seen = [], set()
    for root in (_autostart(), Path("/etc/xdg/autostart")):
        for path in sorted(root.glob("*.desktop")):
            if path.name in seen:
                continue
            seen.add(path.name)
            e = _entry(path)
            if e.get("Name"):
                enabled = (
                    e.get("Hidden", "").lower() != "true"
                    and e.get("X-GNOME-Autostart-enabled", "").lower() != "false"
                )
                out.append(
                    {
                        "name": e["Name"],
                        "enabled": enabled,
                        "scope": "user",
                        "file": str(path),
                    }
                )
    return out


def set_startup(file: str, enabled: bool) -> None:
    """Turn a login app on or off in the user's own copy; the system's file stays."""
    source = Path(file)
    lines = [
        line
        for line in source.read_text(encoding="utf-8").splitlines()
        if not re.match(r"(Hidden|X-GNOME-Autostart-enabled)\s*=", line)
    ]
    at = lines.index("[Desktop Entry]") + 1
    lines[at:at] = [f"Hidden={'false' if enabled else 'true'}"]
    target = _autostart() / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
