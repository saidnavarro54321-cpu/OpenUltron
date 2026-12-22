"""Out of the box: local model only, Ultron's own browser profile, no self-coding."""

import contextlib
import json
import sys

import pytest

from ultron.server import own_browser, pc_control, vision_mode
from ultron.server import pilot_mode as pm
from ultron.server import ultron_brain as b


@pytest.fixture
def defaults(monkeypatch):
    for name in (
        "ULTRON_PROVIDER",
        "ULTRON_MY_BROWSER",
        "ULTRON_SELF_DEV",
        "ULTRON_ENABLE_BUGBOUNTY",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def ollama(monkeypatch, defaults):
    """Ollama scripted with one tool call; records every URL and body asked."""
    asked = []

    @contextlib.contextmanager
    def stream(_method, url, json=None, **_kw):  # noqa: A002
        asked.append((url, json))

        class R:
            def raise_for_status(self):
                pass

            def iter_lines(self):
                yield dumps({"message": {"content": "On it."}})
                call = {"function": {"name": "get_weather", "arguments": {"a": 1}}}
                yield dumps({"message": {"content": "", "tool_calls": [call]}})
                yield dumps({"done": True})

        yield R()

    dumps = json.dumps
    monkeypatch.setattr(b.httpx, "stream", stream)
    return asked


def _drain(gen):
    said = []
    while True:
        try:
            said.append(next(gen))
        except StopIteration as stop:
            return said, stop.value


@pytest.mark.parametrize("value", [None, "", "local", "omnirout"])
def test_local_unless_a_cloud_is_named(monkeypatch, defaults, value):
    if value is not None:
        monkeypatch.setenv("ULTRON_PROVIDER", value)
    assert b.local_only()
    assert b._endpoint("anything")[0].startswith(b.LOCAL_URL)
    monkeypatch.setenv("ULTRON_PROVIDER", "Gemini")
    assert not b.local_only()


def test_the_local_model_gets_the_tools_and_can_call_them(ollama):
    history = [
        {
            "role": "assistant",
            "tool_calls": [{"function": {"name": "x", "arguments": '{"k": 2}'}}],
        },
        {"role": "tool", "tool_call_id": "1", "content": "result"},
        {"role": "user", "content": "hi"},
    ]
    said, msg = _drain(b._chat_stream(history, own_browser=False))
    assert said == ["On it."]
    fn = msg["tool_calls"][0]["function"]
    assert fn["name"] == "get_weather" and json.loads(fn["arguments"]) == {"a": 1}
    [(url, body)] = ollama
    assert url == f"{b.LOCAL_URL}/api/chat" and body["tools"]
    assert body["messages"][0]["tool_calls"][0]["function"]["arguments"] == {"k": 2}
    assert body["messages"][1]["content"] == "result"


def test_pilot_stays_on_this_pc(ollama):
    assert list(pm._stream([{"role": "user", "content": "hi"}])) == ["On it."]
    assert [url for url, _ in ollama] == [f"{b.LOCAL_URL}/api/chat"]


def test_pictures_stay_on_this_pc_even_with_cloud_keys(monkeypatch, defaults):
    monkeypatch.setenv("NVIDIA_API_KEY", "k")
    monkeypatch.setattr(
        vision_mode.httpx, "post", lambda *a, **k: pytest.fail("a picture was sent")
    )
    assert vision_mode.look("/9j/4AAQSkZJRg==", "what?", local=False) == ""


def test_no_self_coding_or_scanning_is_offered(defaults):
    guard = b._guard_prompt()
    assert "You can't change your own code" in guard and "bugbounty" not in guard


def test_a_yes_in_spanish_counts():
    for yes in ("sí", "Sí.", "si, ultron", "dale", "confirmo", "hazlo"):
        assert b._YES.match(yes), yes
    for other in ("sí pero no", "si puedes mañana", "no", "cancela"):
        assert not b._YES.match(other), other
    assert b._NO.match("cancela") and b._NO.match("detente")


def test_only_ultrons_own_profile_may_be_used():
    mine = [f"--user-data-dir={own_browser.PROFILE_DIR}"]
    assert not own_browser.foreign("msedge", mine)
    assert own_browser.foreign("msedge.exe", [])
    assert own_browser.foreign("chrome", ["--user-data-dir=C:/other"])
    # A longer folder name, or the path inside an address, is not our profile.
    assert own_browser.foreign("msedge", [mine[0] + "-old"])
    assert own_browser.foreign(
        "msedge", [f"https://x.example/{own_browser.PROFILE_DIR}"]
    )
    assert not own_browser.foreign("notepad", [])


def test_sites_open_in_ultrons_profile(monkeypatch, defaults, tmp_path):
    ran = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(own_browser, "PROFILE_DIR", tmp_path / "p")
    monkeypatch.setattr(own_browser, "exe", lambda: "msedge.exe")
    monkeypatch.setattr(own_browser.subprocess, "Popen", ran.append)
    monkeypatch.setattr(
        own_browser.webbrowser, "open", lambda *_: pytest.fail("the user's browser")
    )
    monkeypatch.setattr(pc_control, "_OPENED", {})
    monkeypatch.setattr(pc_control, "_showing", lambda site: False)
    monkeypatch.setattr(pc_control, "_switch_to_tab", lambda site: False)
    out = pc_control.run("open_website", {"url_or_search": "github.com"}, "github")
    assert out == "Opened github.com."
    assert ran[0][-1] == "https://github.com"
    assert f"--user-data-dir={tmp_path / 'p'}" in ran[0]


def test_no_browser_never_falls_back_to_the_users(monkeypatch, defaults):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(own_browser, "exe", lambda: "")
    with pytest.raises(RuntimeError):
        own_browser.open_url("https://example.com")
