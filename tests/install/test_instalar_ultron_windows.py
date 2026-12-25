"""Run deploy/windows/instalar-ultron.ps1 with stand-ins for everything it installs."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_PWSH = os.environ.get("OPENJARVIS_TEST_PWSH") or shutil.which("pwsh")
pytestmark = [
    pytest.mark.skipif(not _PWSH, reason="PowerShell is not installed"),
    pytest.mark.skipif(not shutil.which("git"), reason="needs git"),
    pytest.mark.skipif(os.name == "nt", reason="its stand-ins are shell scripts"),
]

_TOOL = """#!/bin/bash
name=$(basename "$0")
echo "$name ${*//$HOME/~}" >> "$LOG"
case "$name $*" in
    "winget install"*) cp "$0" "$(dirname "$0")/ollama" ;;
    "ollama list"*) echo "could not connect" >&2
        [ "$(grep -c '^ollama list' "$LOG")" -gt 2 ] ;;
    "uv.exe sync"*) mkdir -p .venv/Scripts; cp "$0" .venv/Scripts/python.exe ;;
    *"ultron.cli init"*) mkdir -p ~/.openjarvis; echo new > ~/.openjarvis/config.toml ;;
    "node.exe"*"run build") exit ${BUILD:-0} ;;
esac
"""

# Windows' own commands, then the installer the way `irm ... | iex` runs it.
_WINDOWS = r"""
function Note { Add-Content $env:LOG (($args | ForEach-Object { $_ }) -join ' ') }
function Invoke-WebRequest {
    param([switch]$UseBasicParsing, $Uri, $OutFile)
    Note download $Uri
    Copy-Item "$env:DOWNLOADS/$(($Uri -split '/')[-1])" $OutFile
}
function Get-CimInstance {
    if (-not $env:RUNNING) { return }
    $ultron = 'C:\Users\x\OpenUltron\.venv\Scripts\pythonw.exe'
    [pscustomobject]@{ Name = 'pythonw.exe'; ProcessId = 1
        CommandLine = "`"$ultron`" -m ultron.ultron_desktop --child" }
    [pscustomobject]@{ Name = 'node.exe'; ProcessId = 2; CommandLine = 'node n8n' }
}
function Stop-Process { param($Id, [switch]$Force, $ErrorAction) Note stop $Id }
function Start-Process {
    param($FilePath, $ArgumentList, $WindowStyle, $WorkingDirectory)
    Note start (Split-Path $FilePath -Leaf) $ArgumentList
}
function Start-Sleep { }
function New-Object {
    param($ComObject)
    $shell = [pscustomobject]@{}
    $shell | Add-Member ScriptMethod CreateShortcut {
        param($file)
        $link = [pscustomobject]@{ TargetPath = ''; Arguments = ''
            WorkingDirectory = ''; IconLocation = ''; File = $file }
        $link | Add-Member ScriptMethod Save {
            $file, $target = $this.File, $this.TargetPath | Split-Path -Leaf
            Note shortcut $file $target $this.Arguments
        }
        $link
    }
    $shell
}
$before = "$PWD $env:PATH"
Get-Content -Raw $env:INSTALLER | Invoke-Expression
if ("$PWD $env:PATH" -ne $before) { 'LEFT CHANGED' }
"""


class _Pc:
    """A pretend Windows PC: its home, its programs and what was run on it."""

    def __init__(self, tmp_path: Path):
        self.home, self.log = tmp_path / "home", tmp_path / "log"
        self.own = self.home / "AppData/Local/Ultron"
        self.config = self.home / ".openjarvis/config.toml"
        self.downloads = tmp_path / "downloads"
        tools, source = tmp_path / "bin", tmp_path / "source"
        for folder in (self.home / "Desktop", tools, self.downloads):
            folder.mkdir(parents=True)
        (tools / "winget").write_text(_TOOL)
        (tools / "winget").chmod(0o755)

        (source / "frontend").mkdir(parents=True)
        (source / "frontend/package.json").write_text("{}")
        git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-qb", "prueba"], ["add", "."], ["commit", "-qm", "x"]):
            subprocess.run([*git, *args], check=True)

        # Zips like the official ones, and the installer expecting their checksums.
        script = (REPO / "deploy/windows/instalar-ultron.ps1").read_text("ascii")
        pinned = re.findall(r"'https://\S+/(\S+\.zip)' `\s+'([0-9a-f]{64})'", script)
        for (name, checksum), program in zip(
            pinned, ("uv.exe", "node-v26.15.1-win-x64/node.exe"), strict=True
        ):
            entry = zipfile.ZipInfo(program)
            entry.external_attr = 0o755 << 16
            with zipfile.ZipFile(self.downloads / name, "w") as archive:
                archive.writestr(entry, _TOOL)
            real = hashlib.sha256((self.downloads / name).read_bytes()).hexdigest()
            script = script.replace(checksum, real)
        self.uv_zip = self.downloads / pinned[0][0]
        installer = tmp_path / "installer.ps1"
        installer.write_text(script)
        self.env = {
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "LOCALAPPDATA": str(self.home / "AppData/Local"),
            "PATH": f"{tools}:{os.environ['PATH']}",
            "LOG": str(self.log),
            "DOWNLOADS": str(self.downloads),
            "INSTALLER": str(installer),
            "ULTRON_REPO": str(source),
            "ULTRON_RAMA": "prueba",
            "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
            "POWERSHELL_TELEMETRY_OPTOUT": "1",
        }

    def install(self, **extra: str) -> tuple[str, list[str]]:
        self.log.write_text("")
        done = subprocess.run(
            [_PWSH, "-NoProfile", "-NonInteractive", "-Command", _WINDOWS],
            env=self.env | extra,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert "LEFT CHANGED" not in done.stdout
        return done.stdout + done.stderr, self.log.read_text().splitlines()


def _steps(ran: list[str], *wanted: str) -> None:
    """Every wanted step ran, in this order."""
    at = -1
    for step in wanted:
        found = [i for i, line in enumerate(ran) if i > at and step in line]
        assert found, f"{step!r} missing after line {at} of {ran}"
        at = found[0]


def test_installs_then_updates_and_keeps_the_users_choices(tmp_path):
    pc = _Pc(tmp_path)

    said, ran = pc.install()

    assert "LISTO" in said and "SE DETUVO" not in said, said
    _steps(
        ran,
        "winget install --id Ollama.Ollama",
        "uv-x86_64-pc-windows-msvc.zip",
        "node-v26.15.1-win-x64.zip",
        # The full version: with 3.13 alone pythonw.exe opens a console window.
        "uv.exe sync --locked --no-dev --managed-python --python 3.13.14 ",
        "npm-cli.js ci",
        "npm-cli.js run build",
        "start ollama serve",
        "ollama pull qwen3.5:2b",
        "python.exe -m ultron.cli init --engine ollama",
        "set_autostart(True)",
        "shortcut Ultron.lnk pythonw.exe -m ultron.ultron_desktop --open",
        "start pythonw.exe -m ultron.ultron_desktop --open",
    )
    assert ran.count("start ollama serve") == 1

    pc.config.write_text("mine")
    said, ran = pc.install(RUNNING="1")

    assert "LISTO" in said, said
    _steps(ran, "stop 1", "uv.exe sync", "run build", "start pythonw.exe")
    assert "stop 2" not in ran  # n8n's Node is not Ultron's
    assert not [x for x in ran if re.search("download|winget|init|autostart", x)]
    assert pc.config.read_text() == "mine"

    said, ran = pc.install(BUILD="1")
    assert "SE DETUVO" in said and "LISTO" not in said
    assert not [x for x in ran if x.startswith(("shortcut", "start pythonw"))]


def test_a_changed_or_cut_download_is_never_used(tmp_path):
    pc = _Pc(tmp_path)
    good = pc.uv_zip.read_bytes()
    pc.uv_zip.write_bytes(good + b"x")

    said, ran = pc.install()

    assert "SE DETUVO: La descarga de uv-0.11.32" in said and "LISTO" not in said
    assert not [x for x in ran if x.startswith("uv.exe")]

    # One that was cut while being unpacked is downloaded again.
    pc.uv_zip.write_bytes(good)
    (pc.own / "uv-0.11.32").mkdir()
    (pc.own / "uv-0.11.32/uv.exe").write_text("half")
    said, _ = pc.install()
    assert "LISTO" in said, said
