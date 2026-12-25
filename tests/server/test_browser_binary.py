from ultron.server import browser_control as bc


def _install(tmp_path, monkeypatch, relative):
    monkeypatch.setattr(bc.sys, "platform", "win32")
    for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        monkeypatch.setenv(key, str(tmp_path))
    if relative:
        exe = tmp_path / relative
        exe.parent.mkdir(parents=True)
        exe.touch()
    return exe if relative else None


def test_edge_is_preferred(tmp_path, monkeypatch):
    _install(tmp_path, monkeypatch, "Microsoft/Edge/Application/msedge.exe")
    assert bc._browser_binary() == {"channel": "msedge"}


def test_brave_when_edge_is_missing(tmp_path, monkeypatch):
    exe = _install(
        tmp_path, monkeypatch, "BraveSoftware/Brave-Browser/Application/brave.exe"
    )
    assert bc._browser_binary() == {"executable_path": str(exe)}


def test_nothing_installed_keeps_the_default(tmp_path, monkeypatch):
    _install(tmp_path, monkeypatch, None)
    assert bc._browser_binary() == {"channel": "msedge"}


def test_linux_uses_an_installed_browser_or_playwrights_own(monkeypatch):
    monkeypatch.setattr(bc.sys, "platform", "linux")
    monkeypatch.setattr(bc.shutil, "which", lambda name: None)
    assert bc._browser_binary() == {}
    monkeypatch.setattr(
        bc.shutil, "which", lambda name: "/bin/x" if "chrome" in name else None
    )
    assert bc._browser_binary() == {"executable_path": "/bin/x"}
