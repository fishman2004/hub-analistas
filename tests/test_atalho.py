"""Atalho da Área de Trabalho: criado pelo instalar.bat e removido pelo desinstalar.bat."""

import subprocess

import pytest

from hub import atalho


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(atalho, "desktop_dir", lambda: tmp_path)
    return tmp_path


def test_icon_is_a_real_ico():
    assert atalho.ICON.read_bytes()[:4] == b"\x00\x00\x01\x00"


def test_create_points_to_the_program_and_icon(desk, monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw)))
    assert atalho.main(["criar"]) == 0
    cmd, kw = calls[0]
    assert cmd[0] == "powershell" and "-m hub" in cmd[-1]
    assert kw["env"]["ATALHO_ARQUIVO"] == str(desk / atalho.NAME)
    assert kw["env"]["ATALHO_PROGRAMA"].endswith("pythonw.exe")
    assert kw["env"]["ATALHO_ICONE"] == str(atalho.ICON)


def test_failure_only_warns(desk, monkeypatch, capsys):
    def blocked(*args, **kwargs):
        raise OSError("bloqueado")

    monkeypatch.setattr(subprocess, "run", blocked)
    assert atalho.main(["criar"]) == 1
    assert "iniciar.bat" in capsys.readouterr().out


def test_remove_only_the_shortcut(desk):
    other = desk / "Outro.lnk"
    other.write_text("x")
    (desk / atalho.NAME).write_text("x")
    assert atalho.main(["remover"]) == 0
    assert not (desk / atalho.NAME).exists() and other.exists()
    assert atalho.main(["remover"]) == 0
