"""Ways an action could run without the user's yes, found by review."""

import sys
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import pytest

from tests.test_desktop_risky_keys import d  # loads it off Windows too
from ultron.server import browser_control, risk_words
from ultron.server import ultron_brain as b


@pytest.fixture
def screen(monkeypatch):
    """A window of program *exe* with *focused* focused; records what really ran."""
    ran = []
    auto = MagicMock()
    monkeypatch.setitem(sys.modules, "uiautomation", auto)
    monkeypatch.setattr(d, "execute", lambda action, a: ran.append(action) or "Ran")
    monkeypatch.setattr(d, "_not_ours_to_use", lambda w: False)
    monkeypatch.setattr(d, "type_text", lambda *a, **k: ran.append("typed"))
    monkeypatch.setattr(d, "focus", lambda h: True)

    def show(exe, focused=None, under=None):
        win = NS(Name=exe, ClassName="x", NativeWindowHandle=1)
        monkeypatch.setattr(d, "_window", lambda app: win)
        monkeypatch.setattr(d, "_exe", lambda w: exe)
        auto.GetFocusedControl.return_value = focused
        auto.ControlFromPoint.return_value = under
        return win

    return show, ran


def _control(name, kind):
    return NS(Name=name, ControlTypeName=kind, IsPassword=False)


@pytest.mark.parametrize("combo", ["ctrl+m", "ctrl+j", "ctrl+v", "shift+insert"])
def test_other_ways_to_run_a_terminal_line_ask_first(screen, combo):
    show, ran = screen
    show("powershell")
    assert "confirm" in d.run("desktop_keys", {"keys": combo}, "") and not ran


def test_the_editor_terminal_is_a_terminal(screen):
    show, ran = screen
    show("code", focused=_control("Terminal 1, powershell", "EditControl"))
    out = d.run("desktop_type", {"text": "rm -rf ."}, "")
    assert out.startswith("I won't") and not ran


@pytest.mark.parametrize("key", ["enter", "space"])
def test_pressing_a_focused_pay_button_asks_first(screen, key):
    show, ran = screen
    show("msedge", focused=_control("Pagar ahora", "ButtonControl"))
    assert "confirm" in d.run("desktop_keys", {"keys": key}, "") and not ran


@pytest.mark.parametrize("text", ["cmd /c del /s /q C:\\x", "powershell -c ls"])
def test_commands_are_not_typed_into_explorer(screen, text):
    show, ran = screen
    show("explorer")
    assert d.run("desktop_type", {"text": text}, "").startswith("I won't") and not ran


def test_pointing_checks_what_is_really_there(screen, monkeypatch):
    show, ran = screen
    win = show("msedge", under=_control("Enviar", "ButtonControl"))
    monkeypatch.setattr(d, "_snapshot", lambda w, fresh=False: [])
    monkeypatch.setattr(d, "_locate", lambda w, t: (5, 5))
    out = d._point(win, "Edge", {"target": "the blue arrow"})
    assert "Enviar" in out["confirm"] and not ran


class _Page:
    def __init__(self, focused):
        self.focused = focused

    def evaluate(self, _js):
        return self.focused


@pytest.mark.parametrize(
    ("focused", "asks"),
    [
        (["TEXTAREA", "textarea", False, "Escribe un mensaje"], True),
        (["DIV", "", True, "Post text"], True),
        (["BUTTON", "submit", False, "Comprar"], True),
        (["INPUT", "search", False, ""], False),
        (["INPUT", "text", False, "Buscar en Amazon"], False),
        (["BODY", "", False, "Comprar"], False),
    ],
)
def test_browser_enter(focused, asks):
    assert bool(browser_control._enter_would(_Page(focused))) is asks


@pytest.mark.parametrize(
    "said", ["ha", "ok espera", "ok para", "yes, mejor no", "dale pero no"]
)
def test_not_taken_as_a_yes(said):
    assert not b._says_yes(said)
    assert not b._restates(said, "I'm about to click “Send”.")


@pytest.mark.parametrize(
    "command",
    [
        "powershell -en SQBFAFgA",
        "find . -delete",
        "git reset --hard",
        "git clean -fdx",
        "git push --force",
        "shred secretos.txt",
    ],
)
def test_more_destructive_commands(command):
    assert risk_words.destructive_command(command)


@pytest.mark.parametrize(
    "command", ["git status", "git push", "find . -name x", "echo enter"]
)
def test_ordinary_commands_still_pass(command):
    assert not risk_words.destructive_command(command)


def test_stop_said_twice_still_stops():
    desktop = pytest.importorskip("ultron.ultron_desktop")
    for said in ("pará, pará", "No, pará", "stop stop", "ya basta, callate"):
        assert desktop._STOP.match(said), said
    assert not desktop._STOP.match("no para mañana")
