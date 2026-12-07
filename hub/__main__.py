"""Ponto de entrada: `python -m hub` (é o que o iniciar.bat chama no PC reserva)."""

import logging
import socket
import sys
import threading
import time
from datetime import date, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import __version__
from .db import Database
from .paths import data_dir
from .winsys import open_tv, stop_hub_on_port

PORT = 8800
DEMO_PORT = 8899  # modo demonstração (demo.bat): outra porta, para abrir junto com o Hub de verdade
BACKUP_EVERY_SECONDS = 24 * 3600
log = logging.getLogger("hub")


def acquire_port(port: int = PORT) -> socket.socket | None:
    """Reserva a porta do Hub para a rede toda. Ocupada = outra cópia já está aberta."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform == "win32":
        # sem isto, no Windows, dois programas conseguem dividir a mesma porta
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        sock.bind(("0.0.0.0", port))
    except OSError:
        sock.close()
        return None
    return sock


def running_version(port: int = PORT, tries: int = 5, wait: float = 1.0) -> str | None:
    """A versão do Hub que já está aberto na porta. None: é um Hub antigo (sem /versao) ou não responde."""
    import json
    import urllib.error
    import urllib.request

    for attempt in range(tries):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/versao", timeout=3) as r:
                return str(json.load(r).get("versao") or "") or None
        except urllib.error.HTTPError:
            return None  # respondeu, mas não conhece /versao: é de antes desta correção
        except (OSError, ValueError):
            if attempt < tries - 1:
                time.sleep(wait)  # pode estar acabando de abrir
    return None


def replace_old_hub(port: int = PORT, wait_seconds: float = 15.0) -> socket.socket | None:
    """A porta está ocupada. Se for o mesmo Hub, deixa como está (None). Se for uma versão antiga, que continuou
    aberta depois da atualização, fecha e devolve a porta para este abrir no lugar.

    Sem isto, o Hub antigo seguia servindo as páginas novas (que ele não conhece) e o Entrar dava
    "Internal Server Error" nos outros PCs, enquanto a TV parecia normal.
    """
    found = running_version(port)
    if found == __version__:
        return None
    log.warning("Hub aberto na porta %s é da versão %s, esta é %s: fechando o antigo", port, found or "antiga",
                __version__)
    stop_hub_on_port(port)
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        sock = acquire_port(port)
        if sock is not None:
            return sock
        time.sleep(0.5)
    log.error("não consegui fechar o Hub antigo na porta %s", port)
    return None


def server_config(app):
    import uvicorn

    # log_config=None: sob pythonw (iniciar.bat) não há console e o log padrão do uvicorn quebra
    return uvicorn.Config(app, log_level="warning", log_config=None)


def _backup_loop(db_path: Path) -> None:
    from .backup import make_backup

    while True:
        try:
            make_backup(db_path, data_dir() / "copias", date.today())
        except Exception:
            log.exception("falha na cópia de segurança")
        try:
            from . import anexos, notas
            from .db import Database

            # lixeiras: notas e anexos somem de vez depois de 30 dias (as notas primeiro: os arquivos vão juntos)
            notas.purge(Database(db_path), datetime.now())
            anexos.purge(Database(db_path), datetime.now())
        except Exception:
            log.exception("falha na limpeza da lixeira dos anexos")
        time.sleep(BACKUP_EVERY_SECONDS)


def main() -> None:
    from .ia import is_demo

    global PORT
    if is_demo():
        PORT = DEMO_PORT
    tv_url = f"http://127.0.0.1:{PORT}/tv"
    data = data_dir()
    handler = RotatingFileHandler(data / "hub.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])

    sock = acquire_port(PORT)
    if sock is None:
        sock = replace_old_hub(PORT)  # outra versão ficou aberta depois de atualizar: troca pela nova
    if sock is None:
        open_tv(tv_url)  # já está rodando (a mesma versão): só mostra a TV
        return

    import uvicorn

    from .drive import loop as drive_loop
    from .phd import loop as phd_loop
    from .web.app import create_app
    from .winsys import keep_awake

    keep_awake()
    db = Database(data_dir() / "hub.db")
    db.init()
    if is_demo():
        from .demo import prepare

        prepare(db, datetime.now())  # primeira vez: a Distribuidora Exemplo, com dados fictícios
    server = uvicorn.Server(server_config(create_app(db)))
    threading.Thread(target=_backup_loop, args=(db.path,), daemon=True, name="copias").start()
    if not is_demo():  # a demonstração não baixa a 8081 do Drive nem gera PHD
        threading.Thread(target=drive_loop, args=(db.path,), daemon=True, name="drive").start()
        threading.Thread(target=phd_loop, args=(db.path,), daemon=True, name="phd").start()
    threading.Timer(2.0, open_tv, args=(tv_url,)).start()
    log.info("Hub iniciado na porta %s", PORT)
    try:
        server.run(sockets=[sock])
    except Exception:
        log.exception("o servidor parou")
        raise


if __name__ == "__main__":
    main()
