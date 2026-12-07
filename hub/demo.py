"""Modo demonstração: o Hub com a "Distribuidora Exemplo", uma empresa fictícia.

O demo.bat abre o Hub numa pasta de dados separada (%LOCALAPPDATA%\\Hub-demo), noutra porta (8899),
com HUB_DEMO=1. Na primeira vez, prepara a equipe, as demandas e as planilhas fictícias (tools/seed_demo
e tools/gerar_exemplos). O botão "Avançar o dia" grava a 8081 fictícia com mais um dia de vendas: os
painéis, as frases e a análise da IA se atualizam sozinhos, como numa atualização de planilha de verdade.
Nada daqui toca no Hub de verdade nem usa dados da empresa.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from .calendario import NO_HOLIDAYS, holidays
from .db import Database, get_setting, put_setting
from .paineis import is_sales_day, panel_folder

COMPANY = "Distribuidora Exemplo"
SETTING_DAY = "demo.dia"
FIRST_DAY = 8  # começa no dia 8 do mês (ou hoje, se já passou), para os gráficos terem história


def _month_end(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def current_day(db: Database) -> date | None:
    raw = get_setting(db, SETTING_DAY)
    return date.fromisoformat(raw) if raw else None


def _sales_day(d: date, hol=NO_HOLIDAYS) -> date:
    """O dia de venda mais perto, para trás (domingo e feriado não têm venda)."""
    while not is_sales_day(d, hol):
        d -= timedelta(days=1)
    return d


def write_sales(db: Database, day: date, now: datetime) -> None:
    from tools.gerar_exemplos import generate

    generate(panel_folder(db), month_start=day.replace(day=1), last_day=day, full_month=True)
    with db.connect() as conn:
        put_setting(conn, SETTING_DAY, day.isoformat())


def start_day(today: date, hol=NO_HOLIDAYS) -> date:
    """Hoje, se o mês já tem uns dias de venda; no comecinho do mês, o dia 20 do mês passado."""
    if today.day >= FIRST_DAY:
        return _sales_day(today, hol)
    return _sales_day((today.replace(day=1) - timedelta(days=1)).replace(day=20), hol)


def advance(db: Database, now: datetime) -> tuple[bool, str]:
    """Mais um dia de vendas. Devolve (avançou?, mensagem)."""
    hol = holidays(db)
    day = current_day(db) or start_day(now.date(), hol)
    nxt = day + timedelta(days=1)
    while not is_sales_day(nxt, hol) and nxt <= _month_end(day):
        nxt += timedelta(days=1)
    if nxt > _month_end(day):
        return False, "O mês da demonstração acabou. Use \"Voltar ao começo\" para recomeçar."
    write_sales(db, nxt, now)
    return True, f"Avancei para {nxt:%d/%m}. Os painéis e a IA se atualizam em alguns segundos."


def reset(db: Database, now: datetime) -> str:
    day = start_day(now.date(), holidays(db))
    write_sales(db, day, now)
    return f"Voltei para {day:%d/%m}."


def prepare(db: Database, now: datetime) -> bool:
    """Primeira vez da demonstração: equipe, demandas e planilhas fictícias. Devolve True se preparou agora."""
    from .people import list_people

    if list_people(db, active_only=False):
        return False
    from tools.seed_demo import seed

    seed(now)
    write_sales(db, start_day(now.date(), holidays(db)), now)
    # os modos com regra (Início de mês etc.) escondem os painéis em certos dias: na demonstração, a TV
    # fica sempre no Padrão, com todas as telas
    from . import modos
    from .people import get_person

    admin = get_person(db, list_people(db)[0].id)
    for mode in modos.list_modes(db):
        if mode.rule_on:
            modos.set_rule_on(db, now, admin, mode.id, False)
    return True
