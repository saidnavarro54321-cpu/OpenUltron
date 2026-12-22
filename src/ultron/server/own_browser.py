"""Pilot's own everyday browser: a separate profile, without the user's accounts.

Clicking and typing in a browser signed in to the user's mail, bank and shops is the
biggest thing that can go wrong with an AI that uses the mouse. So by default sites
open in a profile of Ultron's own, and the desktop tools refuse any other browser
window. The user signs in there, by hand, only to what Ultron may use.

ULTRON_MY_BROWSER=1 goes back to the user's own browser.

This is not browser_control's profile: that one is driven by Playwright, which
desktop_control deliberately can't see, and one profile can't be open in both.
"""

from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from ultron.core.paths import get_config_dir

PROFILE_DIR = get_config_dir() / "ultron-web-profile"
BROWSERS = {
    "msedge",
    "chrome",
    "firefox",
    "brave",
    "opera",
    "vivaldi",
    "chromium",
    "arc",
    "zen",
    "librewolf",
}
REFUSED = (
    "That's the user's own browser, signed in to their accounts, so I don't read or "
    "use it. Open the site with open_website: it opens in Ultron's own browser profile."
)


def enabled() -> bool:
    """Windows only: elsewhere there is no desktop control to keep away."""
    return (
        sys.platform == "win32"
        and os.environ.get("ULTRON_MY_BROWSER", "").strip() != "1"
    )


def exe() -> str:
    """Edge if installed, else Brave or Chrome; "" if none."""
    for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(key)
        for rel in (
            "Microsoft/Edge/Application/msedge.exe",
            "BraveSoftware/Brave-Browser/Application/brave.exe",
            "Google/Chrome/Application/chrome.exe",
        ):
            if root and Path(root, rel).exists():
                return str(Path(root, rel))
    return ""


def foreign(name: str, cmdline: list[str]) -> bool:
    """Is this process a browser that isn't on Ultron's profile? *name* without .exe."""
    if name.lower().removesuffix(".exe") not in BROWSERS:
        return False
    want = os.path.normcase(str(PROFILE_DIR))
    return not any(
        os.path.normcase(a.partition("=")[2].strip('"')) == want
        for a in cmdline
        if a.startswith("--user-data-dir=")
    )


def open_url(url: str) -> None:
    """Open *url* in Ultron's profile; in the user's browser when that is chosen."""
    if not enabled():
        webbrowser.open(url)
        return
    program = exe()
    if not program:  # never fall back to the user's signed-in browser
        raise RuntimeError("I need Edge, Brave or Chrome installed to open websites.")
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(  # fixed program path, arg list, no shell
        [
            program,
            f"--user-data-dir={PROFILE_DIR}",
            "--no-first-run",
            "--no-default-browser-check",
            "--new-window" if url == "about:blank" else "--start-maximized",
            "--",  # what follows is an address, never a switch
            url,
        ]
    )
