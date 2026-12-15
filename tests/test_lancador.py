"""Os .exe com ícone da pasta principal só abrem os scripts: confere se tudo o que eles chamam existe."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("exe, script", [("Hub", "iniciar"), ("Instalar", "instalar"), ("Demo", "demo"),
                                         ("Desinstalar", "desinstalar")])
def test_launcher_and_script_exist(exe, script):
    assert (ROOT / f"{exe}.exe").read_bytes()[:2] == b"MZ"
    raw = (ROOT / "scripts" / f"{script}.bat").read_bytes()
    raw.decode("ascii")  # o cmd.exe lê na página de código OEM: nada de acentos
    assert b"\n" not in raw.replace(b"\r\n", b"")
    assert b'cd /d "%~dp0.."' in raw  # trabalha na pasta principal, não em scripts
