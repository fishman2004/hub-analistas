"""Atalho com ícone na Área de Trabalho. O instalar.bat cria e o desinstalar.bat remove.

Um .bat não aceita ícone próprio no Windows, mas um atalho aceita. O atalho abre o Hub do mesmo
jeito que o iniciar.bat. Só usa a biblioteca padrão e não precisa de administrador.

    python -m hub.atalho criar
    python -m hub.atalho remover
"""

import os
import subprocess
import sys
from pathlib import Path

from .desinstalar import desktop_dir

NAME = "Hub dos Analistas.lnk"
PROJECT = Path(__file__).resolve().parent.parent
ICON = Path(__file__).resolve().parent / "web" / "static" / "hub.ico"

# Os caminhos vão por variáveis de ambiente: acento, espaço e aspas não quebram o comando.
SCRIPT = (
    "$ErrorActionPreference = 'Stop'; "
    "$a = (New-Object -ComObject WScript.Shell).CreateShortcut($env:ATALHO_ARQUIVO); "
    "$a.TargetPath = $env:ATALHO_PROGRAMA; $a.Arguments = '-m hub'; "
    "$a.WorkingDirectory = $env:ATALHO_PASTA; $a.IconLocation = $env:ATALHO_ICONE + ',0'; "
    "$a.Description = 'Presenca da equipe e quadro de demandas'; $a.Save()"
)


def shortcut_path() -> Path:
    return desktop_dir() / NAME


def create() -> Path:
    """Cria (ou atualiza) o atalho e devolve o caminho dele."""
    target = shortcut_path()
    env = dict(
        os.environ,
        ATALHO_ARQUIVO=str(target),
        ATALHO_PROGRAMA=str(PROJECT / ".venv" / "Scripts" / "pythonw.exe"),
        ATALHO_PASTA=str(PROJECT),
        ATALHO_ICONE=str(ICON),
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", SCRIPT], env=env, check=True, timeout=60)
    return target


def remove() -> bool:
    """Apaga o atalho. False = não havia atalho."""
    target = shortcut_path()
    if not target.exists():
        return False
    target.unlink()
    return True


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    cmd = args[0] if args else ""
    try:
        if cmd == "criar":
            print(f"  Atalho criado em: {create()}")
            return 0
        if cmd == "remover":
            if remove():
                print("  Atalho da Area de Trabalho removido.")
            return 0
    except Exception as exc:  # sem atalho o programa funciona igual: só avisa
        print(f"  Nao consegui mexer no atalho ({exc}). Use o iniciar.bat.")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
