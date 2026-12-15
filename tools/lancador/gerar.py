"""Compila os lançadores com ícone da pasta principal (Hub.exe, Instalar.exe, Demo.exe, Desinstalar.exe).

Só é preciso rodar de novo se o lancador.c, os ícones ou a versão mudarem:

    python -m pip install ziglang
    python tools/lancador/gerar.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
from hub import __version__  # noqa: E402

NAME = "Hub dos Analistas"
MODULE = "hub"
# arquivo: (ícone, script da pasta scripts/ ou None para abrir o programa, descrição)
LAUNCHERS = {
    "Hub": ("abrir.ico", None, NAME),
    "Instalar": ("instalar.ico", "instalar.bat", f"Instalar {NAME}"),
    "Demo": ("demo.ico", "demo.bat", f"{NAME}: demonstração"),
    "Desinstalar": ("desinstalar.ico", "desinstalar.bat", f"Desinstalar {NAME}"),
}

# asInvoker: nunca pede administrador, nem com "Instalar" no nome
MANIFEST = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges>
    <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
  </requestedPrivileges></security></trustInfo>
</assembly>
"""

RC = """1 ICON "{icon}"
1 24 "app.manifest"
1 VERSIONINFO
FILEVERSION {nums}
PRODUCTVERSION {nums}
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "041604B0"
    BEGIN
      VALUE "CompanyName", "Kayo Ibiapino"
      VALUE "FileDescription", "{desc}"
      VALUE "FileVersion", "{version}"
      VALUE "LegalCopyright", "(c) 2026 Kayo Ibiapino. Licença MIT."
      VALUE "OriginalFilename", "{exe}.exe"
      VALUE "ProductName", "{name}"
      VALUE "ProductVersion", "{version}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x0416, 1200
  END
END
"""


def build(exe: str, icon: str, script: str | None, desc: str) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / icon).write_bytes((HERE / icon).read_bytes())
        (work / "app.manifest").write_text(MANIFEST, encoding="utf-8")
        (work / "app.rc").write_text(RC.format(icon=icon, nums=",".join((__version__.split(".") + ["0"])[:4]), desc=desc,
                                               version=__version__, exe=exe, name=NAME), encoding="utf-8")
        zig = [sys.executable, "-m", "ziglang"]
        subprocess.run([*zig, "rc", "/:auto-includes", "none", "/c", "65001", "app.rc", "app.res"], cwd=work, check=True)
        defs = [f'-DNOME="{NAME}"', f'-DMODULO="{MODULE}"'] + ([f'-DSCRIPT="{script}"'] if script else [])
        subprocess.run([*zig, "cc", "-target", "x86_64-windows-gnu", "-Os", "-s", "-municode", "-Wl,--subsystem,windows",
                        *defs, str(HERE / "lancador.c"), "app.res", "-o", "app.exe", "-luser32"], cwd=work, check=True)
        target = ROOT / f"{exe}.exe"
        target.write_bytes((work / "app.exe").read_bytes())
        return target


if __name__ == "__main__":
    for exe, (icon, script, desc) in LAUNCHERS.items():
        out = build(exe, icon, script, desc)
        print(f"{out.name}: {out.stat().st_size // 1024} KB")
