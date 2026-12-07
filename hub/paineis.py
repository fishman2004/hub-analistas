"""Painéis de dados (fase 5): metas de venda e positivação lidas das planilhas que o time exporta.

As 6 planilhas ficam numa pasta só delas (a "pasta dos painéis"), com nomes fixos. O Hub lê,
calcula meta x realizado por pasta (A a G e o total) e manda para a TV **só porcentagens**:
regra do gestor, porque muita gente passa pela sala. Valores em reais, quantidades e nomes de
vendedores ou clientes não saem deste módulo.

Leitura com cache: só relê um arquivo quando a data de modificação ou o tamanho mudam. Arquivo
ausente ou quebrado tira da rotação só as telas que dependem dele e vai para o hub.log.
O contrato de cada arquivo está em docs/paineis.md.
"""

import calendar
import logging
import os
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import BinaryIO

from .calendario import NO_HOLIDAYS, holidays
from .db import Database, get_setting, log_event, put_setting
from .people import Person, ValidationError
from .planilhas import EXTENSIONS, PlanilhaError, code, day, normalize, number, read_rows

log = logging.getLogger("hub.paineis")


@dataclass(frozen=True)
class Arquivo:
    key: str
    base: str  # nome do arquivo sem a extensão
    label: str
    columns: dict[str, str]  # {chave interna: nome da coluna na planilha}
    optional: bool = False  # sem ela, as telas funcionam do mesmo jeito (ou com um valor estimado)
    nota: str = ""  # o que acontece sem ela, para a página Painéis
    extensions: tuple[str, ...] = EXTENSIONS
    extra: dict[str, str] = field(default_factory=dict)  # colunas que podem faltar (vêm como None)


FILES = (
    Arquivo("totais", "(BASE) - Metas Polybalas - Totais", "Metas por pasta (financeiro e carteira)",
            {"pasta": "PASTA", "meta": "META", "carteira": "CARTEIRA"}),
    Arquivo("metas_forn", "(BASE) - Metas Polybalas - Fornecedores", "Metas por fornecedor",
            {"fornecedor": "ID FORN", "meta": "META FINANCEIRA"}),
    Arquivo("focos", "(BASE) - Produtos Focos KPI's", "Produtos foco",
            {"produto": "ID PRODUTO", "foco": "PRODUTO FOCO"}),
    Arquivo("fornecedores", "(BASE) - Fornecedores Polybalas", "Fornecedores e pastas",
            {"fornecedor": "ID FORNECEDOR", "nome": "FORNECEDOR", "grupo": "FORNECEDOR II", "pasta": "PASTA"}),
    Arquivo("metas_kpi", "(BASE) - Metas Polybalas - KPI's e Produtos Focos", "Metas dos produtos foco",
            {"vendedor": "ID", "foco": "PRODUTO FOCO", "classe": "CLASSIFICACAO", "meta": "META",
             "meta2": "META II"}),
    Arquivo("vendas", "(DADOS) - 8081 - Vendas", "Vendas (8081)",
            {"data": "DATA PEDIDO", "cliente": "ID CLIENTE", "rca": "NOME RCA", "supervisor": "NOME SUPERVISOR",
             "produto": "ID PRODUTO", "fornecedor": "ID FORNECEDOR", "valor": "VALOR"},
            extra={"pedido": "NUMERO PEDIDO"}),  # o número do pedido liga a venda ao canal da 335 (fase 31)
    # metas do Televendas em cada pasta (dos fornecedores dela); sem a planilha, o Hub estima dividindo
    # a meta do Televendas (linha TLV da planilha Totais) pelo peso de cada pasta nas metas
    Arquivo("metas_tlv", "(BASE) - Metas Polybalas - Televendas", "Metas do Televendas por pasta",
            {"pasta": "PASTA", "meta": "META", "carteira": "CARTEIRA"}, optional=True,
            nota="Opcional: sem ela, as metas do Televendas em cada pasta são estimadas pelo peso da pasta nas metas."),
    # pedidos com o emitente (fase 31): diz por qual canal entrou cada pedido (ION, site, Reppos, Yalo...).
    # Vem do sistema como texto separado por vírgula, sem cabeçalho; a leitura está em ecommerce.py
    Arquivo("pedidos", "(BASE) - 335 - Pedidos Polybalas", "Pedidos e canais (335)", {}, optional=True,
            nota="Opcional: sem ela, as telas de e-commerce ficam fora da rotação.",
            extensions=(".txt", ".csv")),
)
FILES_BY_KEY = {f.key: f for f in FILES}

DEFAULT_FOLDER_NAME = "Painéis"
SETTING_FOLDER = "paineis.pasta"
SETTING_STALE = "paineis.velho.horas"
STALE_DEFAULT, STALE_MIN, STALE_MAX = 24, 1, 168
MAX_UPLOAD_BYTES = 200 * 1024 * 1024

TIERS = ((100, "bom"), (80, "atencao"), (70, "alerta"))  # abaixo de 70%: "critico"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
TOTAL = "T"
TLV = "TLV"  # o Televendas: uma pasta de vendedores que vendem todos os fornecedores
TOTAL_NAMES = {"PLB", "PB", "T", "TOTAL", "POLYBALAS"}  # como a linha do total pode vir na planilha Totais


# ---------- pasta e configurações ----------

def default_folder(db: Database) -> Path:
    return db.path.parent / DEFAULT_FOLDER_NAME


def panel_folder(db: Database) -> Path:
    """A pasta escolhida em Configurações ou, sem escolha, "Painéis" ao lado do banco do Hub."""
    custom = get_setting(db, SETTING_FOLDER)
    if custom:
        return Path(custom)
    folder = default_folder(db)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def stale_hours(db: Database) -> int:
    raw = get_setting(db, SETTING_STALE)
    return int(raw) if raw and raw.isdigit() else STALE_DEFAULT


def panel_config(db: Database) -> dict:
    return {"folder": get_setting(db, SETTING_FOLDER) or "", "default_folder": str(default_folder(db)),
            "stale_hours": stale_hours(db)}


def save_panel_config(db: Database, now: datetime, actor: Person, folder: str, hours: str) -> None:
    if actor is None or not actor.is_admin:
        raise PermissionError("Só administradores podem fazer isso.")
    folder = folder.strip().strip('"')
    if folder and not Path(folder).is_dir():
        raise ValidationError(f"Não encontrei a pasta {folder}. Confira o caminho (ou deixe em branco para usar a padrão).")
    if not hours.isdigit() or not STALE_MIN <= int(hours) <= STALE_MAX:
        raise ValidationError(f"Aviso de dados velhos: use de {STALE_MIN} a {STALE_MAX} horas.")
    with db.connect() as conn:
        put_setting(conn, SETTING_FOLDER, folder or None)
        put_setting(conn, SETTING_STALE, str(int(hours)))
        log_event(conn, now, actor.id, "config_paineis", "config:paineis", "")


def find_file(folder: Path, base: str, extensions: tuple[str, ...] = EXTENSIONS) -> Path | None:
    """O arquivo com esse nome em qualquer formato aceito; havendo mais de um, o mais novo.
    A extensão vale em minúscula ou maiúscula (o sistema grava "... .TXT")."""
    names = dict.fromkeys(base + e for ext in extensions for e in (ext, ext.upper()))
    found = [folder / n for n in names if (folder / n).is_file()]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def save_upload(db: Database, now: datetime, actor: Person, key: str, filename: str, data: BinaryIO) -> Path:
    """Envio pelo navegador: grava na pasta com o nome certo, trocando o arquivo anterior de uma vez."""
    if actor is None or not actor.is_admin:
        raise PermissionError("Só administradores podem fazer isso.")
    target = FILES_BY_KEY.get(key)
    if target is None:
        raise ValidationError("Arquivo desconhecido.")
    ext = Path(filename or "").suffix.lower()
    if ext not in target.extensions:
        raise ValidationError(f"Envie o arquivo em {', '.join(target.extensions)}.")
    folder = panel_folder(db)
    partial = folder / (target.base + ".enviando")
    size = 0
    try:
        with open(partial, "wb") as out:
            while chunk := data.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise ValidationError("Arquivo grande demais (máximo 200 MB).")
                out.write(chunk)
        final = install_file(folder, target, partial, ext)
    finally:
        partial.unlink(missing_ok=True)
    with db.connect() as conn:
        log_event(conn, now, actor.id, "painel_arquivo", f"painel:{key}", target.label)
    return final


def install_file(folder: Path, target: Arquivo, partial: Path, ext: str) -> Path:
    """Troca o arquivo da pasta pelo novo de uma vez (a TV nunca vê o arquivo pela metade) e apaga o
    mesmo arquivo em outro formato, para não sobrar um .csv velho ao lado de um .xlsx novo."""
    final = folder / (target.base + ext)
    os.replace(partial, final)
    for other in target.extensions:  # o arquivo antigo em outro formato (no Windows, .TXT e .txt são o mesmo)
        for name in (target.base + other, target.base + other.upper()):
            if name.lower() != final.name.lower():
                (folder / name).unlink(missing_ok=True)
    return final


# ---------- leitura de cada arquivo ----------

def _parse(key: str, path: Path):
    if key == "pedidos":
        from .ecommerce import parse_pedidos

        return parse_pedidos(path)
    target = FILES_BY_KEY[key]
    rows = read_rows(path, target.columns, target.extra)
    if key == "fornecedores":
        out = {}
        for r in rows:
            pasta = str(r["pasta"] or "").strip().upper()
            supplier = code(r["fornecedor"])
            if supplier and pasta:
                out[supplier] = (normalize(r["grupo"] or r["nome"]), pasta)
        return out
    if key in ("totais", "metas_tlv"):
        out = {}
        for r in rows:
            pasta = str(r["pasta"] or "").strip().upper()
            if pasta:
                out[TOTAL if pasta in TOTAL_NAMES else pasta] = (number(r["meta"]), number(r["carteira"]))
        return out
    if key == "metas_forn":
        return {code(r["fornecedor"]): number(r["meta"]) for r in rows if code(r["fornecedor"])}
    if key == "focos":
        return {code(r["produto"]): str(r["foco"]).strip() for r in rows if r["foco"]}
    if key == "metas_kpi":
        return [(code(r["vendedor"]), str(r["foco"] or "").strip(), str(r["classe"] or "").strip(),
                 number(r["meta"]), number(r["meta2"])) for r in rows if r["foco"]]
    # vendas: só o que o cálculo usa. Todas as posições (L, B, M, F) contam; cancelado nem vem na extração
    out = []
    for r in rows:
        if r["data"] in (None, ""):
            continue  # linha de total sem data no fim da exportação
        # dos nomes só sai a pasta do vendedor; o nome em si não fica guardado
        out.append(Venda(code(r["cliente"]), code(r["produto"]), code(r["fornecedor"]),
                         day(r["data"]), number(r["valor"]), seller_pasta(r["rca"], r["supervisor"]),
                         code(r["pedido"])))
    if not out:
        raise PlanilhaError("Nenhuma venda no arquivo.")
    return out


@dataclass(frozen=True)
class Venda:
    cliente: str
    produto: str
    fornecedor: str
    dia: date
    valor: float
    equipe: str = ""  # pasta do vendedor, tirada do começo do nome ("A-..." = A; "P-TLV-..." = Televendas)
    pedido: str = ""  # NUMERO PEDIDO (vazio se a 8081 não tiver a coluna)


def seller_pasta(rca: object, supervisor: object) -> str:
    """A pasta do vendedor pela 8081. A referência é o supervisor: "A-XX (NOME)" é da pasta A,
    "G- FARMA (NOME)" do Canal Farma (G) e "P-TELEVENDAS (NOME)" do Televendas (TLV).

    Sem pasta no supervisor, vale a do nome do vendedor ("A-XX-07- NOME", "P-TLV- NOME"); sem
    nenhuma, volta "" (o cálculo decide o que fazer).
    """
    for name in (supervisor, rca):
        parts = [p.strip() for p in normalize(name).split("-")]
        if TLV in parts or "TELEVENDAS" in normalize(name):
            return TLV
        if len(parts) > 1 and parts[0].isalpha() and len(parts[0]) <= 3:
            return parts[0]
    return ""


# ---------- cálculo ----------

def workdays(year: int, month: int, hol=NO_HOLIDAYS) -> list[date]:
    """Dias de venda do mês: segunda a sábado (sábado é dia de venda até meio-dia), sem os feriados
    ativos do calendário (fase 13)."""
    last = calendar.monthrange(year, month)[1]
    return [d for d in (date(year, month, n) for n in range(1, last + 1)) if is_sales_day(d, hol)]


def is_sales_day(d: date, hol=NO_HOLIDAYS) -> bool:
    return d.weekday() < 6 and d not in hol  # domingo e feriado não têm meta


def pct(real: float, meta: float) -> int | None:
    return round(real / meta * 100) if meta > 0 else None


def tier(value: int | None) -> str:
    if value is None:
        return "sem-meta"
    return next((name for limit, name in TIERS if value >= limit), "critico")


def _pace_tier(real_pct: int | None, expected: int) -> str:
    # no mês, a cor diz se o ritmo está bom: realizado comparado ao esperado até o último dia com venda
    if real_pct is None:
        return "sem-meta"
    return tier(round(real_pct / expected * 100) if expected else real_pct)


def _month(vendas: list[Venda], hol=NO_HOLIDAYS) -> tuple[date, list[Venda], list[date], int]:
    """O mês da venda mais recente: último dia, vendas do mês, dias de venda e % esperado até o último dia."""
    last = max(v.dia for v in vendas)
    month = [v for v in vendas if (v.dia.year, v.dia.month) == (last.year, last.month)]
    days = workdays(last.year, last.month, hol)
    return last, month, days, round(sum(d <= last for d in days) / len(days) * 100)


def compute_metas(fornecedores: dict, totais: dict, vendas: list[Venda], hol=NO_HOLIDAYS) -> dict:
    """Meta x realizado por pasta e no total, no mês da venda mais recente do arquivo.

    As metas vêm da planilha Totais: META (financeiro) e CARTEIRA (positivação) de cada pasta, e a
    linha PLB para o total. A pasta conta só o que os vendedores dela venderam (de qualquer
    fornecedor), pela pasta no nome do vendedor; o Televendas é a pasta TLV. O total conta todas as
    vendas do arquivo. Vendedor sem pasta no nome conta pela pasta do fornecedor, com aviso.

    Positivação é a contagem distinta de clientes, como a empresa conta: o cliente que comprou de
    2 fornecedores da pasta é 1 positivação para a pasta e 1 para o total, sem acumular. No dia, contam
    os clientes positivados pela primeira vez no mês naquele dia (na pasta ou no total).
    """
    last, month, days, expected = _month(vendas, hol)
    sales_day = is_sales_day(last, hol)

    pastas = sorted(p for p in totais if p != TOTAL)
    meta_fin = {p: totais[p][0] for p in pastas}
    meta_pos = {p: totais[p][1] for p in pastas}
    meta_fin[TOTAL] = totais[TOTAL][0] if TOTAL in totais else sum(meta_fin.values())
    meta_pos[TOTAL] = totais[TOTAL][1] if TOTAL in totais else sum(meta_pos.values())

    real_fin: dict[str, float] = {}
    day_fin: dict[str, float] = {}
    first_buy: dict[tuple, date] = {}  # (pasta ou T, cliente) -> primeiro dia de compra no mês
    by_supplier = 0  # linhas de venda sem pasta no nome do vendedor
    lost = 0  # linhas que não deu para pôr em pasta nenhuma
    daily_total = [0.0] * (calendar.monthrange(last.year, last.month)[1] + 1)
    for v in month:
        pasta = v.equipe if v.equipe in pastas else None
        if pasta is None:
            info = fornecedores.get(v.fornecedor)
            pasta = info[1] if info and info[1] in pastas else None
            by_supplier += pasta is not None
            lost += pasta is None
        levels = (pasta, TOTAL) if pasta else (TOTAL,)  # o total conta todas as vendas
        daily_total[v.dia.day] += v.valor
        for level in levels:
            real_fin[level] = real_fin.get(level, 0) + v.valor
            if v.dia == last:
                day_fin[level] = day_fin.get(level, 0) + v.valor
            key = (level, v.cliente)
            if key not in first_buy or v.dia < first_buy[key]:
                first_buy[key] = v.dia

    real_pos: dict[str, int] = {}
    day_pos: dict[str, int] = {}
    for (level, _), first in first_buy.items():  # o total tem a contagem própria: não é a soma das pastas
        real_pos[level] = real_pos.get(level, 0) + 1
        day_pos[level] = day_pos.get(level, 0) + (first == last)
    share = 1 / len(days)

    def month_cards(real: dict, meta: dict) -> list[dict]:
        cards = []
        for p in pastas + [TOTAL]:
            value = pct(real.get(p, 0), meta.get(p, 0))
            cards.append({"pasta": p, "pct": value, "tier": _pace_tier(value, expected)})
        return cards

    def day_bars(real: dict, meta: dict) -> list[dict]:
        bars = []
        for p in [TOTAL] + pastas:
            value = pct(real.get(p, 0), meta.get(p, 0) * share) if sales_day else None
            bars.append({"pasta": p, "pct": value, "tier": tier(value)})
        return bars

    # evolução do financeiro total: a barra é quanto cada dia fez da meta do dia; a linha é o
    # acumulado do mês comparado ao que já devia ter sido feito (100% = no ritmo de fechar a meta)
    evolution = []
    accumulated = 0.0
    passed = 0
    daily_meta = meta_fin[TOTAL] * share
    for n in range(1, len(daily_total)):
        d = date(last.year, last.month, n)
        passed += is_sales_day(d, hol)
        accumulated += daily_total[n]
        target = round(passed / len(days) * 100)
        done = d <= last
        day_pct = pct(daily_total[n], daily_meta) if done and is_sales_day(d, hol) else None
        month_pct = pct(accumulated, meta_fin[TOTAL]) if done else None
        pace = round(month_pct / target * 100) if month_pct is not None and target else None
        evolution.append({"dia": n, "util": is_sales_day(d, hol), "real": day_pct, "tier": tier(day_pct) if done else "futuro",
                          "acumulado": month_pct, "esperado": target, "ritmo": pace})

    warnings = []
    if by_supplier:
        warnings.append(f"{by_supplier} linha(s) de venda sem a letra da pasta no supervisor nem no vendedor: contam na pasta do fornecedor.")
    if lost:
        warnings.append(f"{lost} linha(s) de venda sem pasta pela equipe nem pelo fornecedor: contam só no total.")
    return {
        "year": last.year, "month": last.month, "last_day": last, "expected": expected, "is_workday": sales_day,
        "financeiro": {"mes": month_cards(real_fin, meta_fin), "dia": day_bars(day_fin, meta_fin)},
        "positivacao": {"mes": month_cards(real_pos, meta_pos), "dia": day_bars(day_pos, meta_pos)},
        "evolucao": evolution, "acumulado": pct(real_fin.get(TOTAL, 0), meta_fin[TOTAL]), "warnings": warnings,
    }


def compute_fornecedores(fornecedores: dict, metas_forn: dict, vendas: list[Venda], hol=NO_HOLIDAYS) -> dict:
    """Tudo o que saiu dos fornecedores de cada pasta, vendido por qualquer equipe (Televendas e
    outras pastas incluídas), contra a soma das metas desses fornecedores. Só financeiro: a meta de
    positivação por fornecedor ainda não existe na planilha."""
    last, month, days, expected = _month(vendas, hol)
    sales_day = is_sales_day(last, hol)
    meta: dict[str, float] = {}
    for supplier, value in metas_forn.items():
        info = fornecedores.get(supplier)
        if info:
            meta[info[1]] = meta.get(info[1], 0) + value
    pastas = sorted(p for p, value in meta.items() if value > 0)
    meta[TOTAL] = sum(meta[p] for p in pastas)
    real: dict[str, float] = {}
    today: dict[str, float] = {}
    for v in month:
        info = fornecedores.get(v.fornecedor)
        if not info or info[1] not in pastas:
            continue  # fornecedor sem pasta ou sem meta: fica fora desta tela (e do total dela)
        for level in (info[1], TOTAL):
            real[level] = real.get(level, 0) + v.valor
            if v.dia == last:
                today[level] = today.get(level, 0) + v.valor
    rows = []
    for p in [TOTAL] + pastas:
        month_pct = pct(real.get(p, 0), meta[p])
        day_pct = pct(today.get(p, 0), meta[p] / len(days)) if sales_day else None
        rows.append({"pasta": p, "pct": month_pct, "tier": _pace_tier(month_pct, expected),
                     "dia": day_pct, "dia_tier": tier(day_pct)})
    return {"year": last.year, "month": last.month, "last_day": last, "expected": expected,
            "is_workday": sales_day, "pastas": rows if pastas else []}


def compute_focos(focos: dict, metas_kpi: list, vendas: list[Venda], hol=NO_HOLIDAYS) -> dict:
    """Produtos foco: META é positivação (clientes distintos que compraram algum produto do foco)
    e META II é financeiro (soma de VALOR dos produtos do foco)."""
    last, month, _, expected = _month(vendas, hol)
    goals: dict[str, dict] = {}
    for _, name, klass, meta, meta2 in metas_kpi:
        g = goals.setdefault(normalize(name), {"nome": name, "classe": klass, "meta": 0.0, "meta2": 0.0})
        g["meta"] += meta
        g["meta2"] += meta2
    clients: dict[str, set] = {}
    value: dict[str, float] = {}
    for v in month:
        if v.produto in focos:
            key = normalize(focos[v.produto])
            clients.setdefault(key, set()).add(v.cliente)
            value[key] = value.get(key, 0) + v.valor
    known = {normalize(f) for f in focos.values()}
    rows = []
    for key, g in goals.items():
        if g["meta"] <= 0 and g["meta2"] <= 0:
            continue
        pos = pct(len(clients.get(key, ())), g["meta"])
        fin = pct(value.get(key, 0), g["meta2"])
        rows.append({"nome": g["nome"], "classe": g["classe"],
                     "pos": pos, "pos_tier": _pace_tier(pos, expected),
                     "fin": fin, "fin_tier": _pace_tier(fin, expected)})
    rows.sort(key=lambda r: -(r["pos"] if r["pos"] is not None else r["fin"] or 0))
    missing = [g["nome"] for k, g in goals.items() if k not in known]
    warnings = [f"{len(missing)} produto(s) foco sem nenhum produto na planilha de produtos foco."] if missing else []
    return {"year": last.year, "month": last.month, "last_day": last, "expected": expected, "focos": rows,
            "warnings": warnings}


def _split(total: float, weights: dict[str, float]) -> dict[str, float]:
    soma = sum(w for w in weights.values() if w > 0)
    return {p: total * w / soma for p, w in weights.items() if w > 0} if soma > 0 else {}


def compute_televendas(fornecedores: dict, totais: dict, vendas: list[Venda], metas_forn: dict | None = None,
                       metas_tlv: dict | None = None, hol=NO_HOLIDAYS) -> dict | None:
    """O Televendas em cada pasta: o que a equipe TLV vendeu dos fornecedores de cada pasta (ela vende de
    todos), contra a meta do Televendas naquela pasta. Financeiro e positivação, no mês e no dia.

    A meta de cada pasta vem da planilha "Metas Polybalas - Televendas" (PASTA, META, CARTEIRA). Sem
    ela, é estimada e a tela avisa:
    - financeiro: a META da linha TLV da planilha Totais dividida pelo peso de cada pasta (as metas dos
      fornecedores da pasta, ou a META da pasta se não houver);
    - positivação: a CARTEIRA de cada pasta vezes a fração da Polybalas que é do Televendas (CARTEIRA
      do TLV / CARTEIRA do PLB). Não dá para dividir, porque o cliente conta em cada pasta de que comprou.

    Positivação: clientes distintos que o Televendas positivou com fornecedores da pasta. No total do
    Televendas o cliente conta uma vez só, mesmo comprando de várias pastas.
    Volta None quando a planilha Totais não tem a linha TLV (não há meta para comparar).
    """
    if TLV not in totais:
        return None
    last, month, days, expected = _month(vendas, hol)
    sales_day = is_sales_day(last, hol)
    pastas = sorted(p for p in totais if p not in (TOTAL, TLV))

    estimated = not metas_tlv
    if metas_tlv:
        meta_fin = {p: metas_tlv[p][0] for p in pastas if p in metas_tlv}
        meta_pos = {p: metas_tlv[p][1] for p in pastas if p in metas_tlv}
    else:
        forn_weight: dict[str, float] = {}
        for supplier, value in (metas_forn or {}).items():
            info = fornecedores.get(supplier)
            if info and info[1] in pastas:
                forn_weight[info[1]] = forn_weight.get(info[1], 0) + value
        if not any(v > 0 for v in forn_weight.values()):
            forn_weight = {p: totais[p][0] for p in pastas}
        meta_fin = _split(totais[TLV][0], forn_weight)
        # positivação não se divide: o mesmo cliente conta em cada pasta de que comprou. O Televendas deve
        # alcançar em cada pasta a mesma fração da carteira que ele tem na Polybalas inteira
        company = totais[TOTAL][1] if TOTAL in totais else sum(totais[p][1] for p in totais if p != TOTAL)
        reach = totais[TLV][1] / company if company > 0 else 0
        meta_pos = {p: totais[p][1] * reach for p in pastas if totais[p][1] > 0}
    meta_fin[TLV], meta_pos[TLV] = totais[TLV]

    real_fin: dict[str, float] = {}
    day_fin: dict[str, float] = {}
    first_buy: dict[tuple, date] = {}
    for v in month:
        if v.equipe != TLV:
            continue
        info = fornecedores.get(v.fornecedor)
        levels = (info[1], TLV) if info and info[1] in pastas else (TLV,)
        for level in levels:
            real_fin[level] = real_fin.get(level, 0) + v.valor
            if v.dia == last:
                day_fin[level] = day_fin.get(level, 0) + v.valor
            key = (level, v.cliente)
            if key not in first_buy or v.dia < first_buy[key]:
                first_buy[key] = v.dia
    real_pos: dict[str, int] = {}
    day_pos: dict[str, int] = {}
    for (level, _), first in first_buy.items():
        real_pos[level] = real_pos.get(level, 0) + 1
        day_pos[level] = day_pos.get(level, 0) + (first == last)

    rows = []
    for p in [TLV] + pastas:
        row = {"pasta": p}
        for name, real, today, meta in (("fin", real_fin, day_fin, meta_fin), ("pos", real_pos, day_pos, meta_pos)):
            month_pct = pct(real.get(p, 0), meta.get(p, 0))
            day_pct = pct(today.get(p, 0), meta.get(p, 0) / len(days)) if sales_day else None
            row[name] = month_pct
            row[name + "_tier"] = _pace_tier(month_pct, expected)
            row[name + "_dia"] = day_pct
            row[name + "_dia_tier"] = tier(day_pct)
        rows.append(row)

    # quanto do mês da Polybalas passou pelo Televendas (só a fração: nenhum valor sai daqui)
    all_clients = {v.cliente for v in month}
    tlv_clients = {v.cliente for v in month if v.equipe == TLV}
    all_value = sum(v.valor for v in month)
    share = {"pos": pct(len(tlv_clients), len(all_clients)), "fin": pct(real_fin.get(TLV, 0), all_value)}
    return {"year": last.year, "month": last.month, "last_day": last, "expected": expected, "is_workday": sales_day,
            "estimada": estimated, "regioes": rows, "participacao": share}


# ---------- cache e situação dos arquivos ----------

@dataclass
class FileStatus:
    key: str
    label: str
    base: str
    optional: bool = False
    nota: str = ""
    path: Path | None = None
    modified: datetime | None = None
    rows: int = 0
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.path is not None and not self.error


@dataclass
class Snapshot:
    folder: Path
    files: list[FileStatus]
    metas: dict | None = None
    focos: dict | None = None
    fornecedores: dict | None = None
    televendas: dict | None = None
    ecommerce: dict | None = None
    errors: list[str] = field(default_factory=list)

    def status(self, key: str) -> FileStatus:
        return next(f for f in self.files if f.key == key)

    def modified(self, *keys: str) -> datetime | None:
        dates = [self.status(k).modified for k in keys if self.status(k).modified]
        return max(dates) if dates else None


METAS_NEEDS = ("fornecedores", "totais", "vendas")
FOCOS_NEEDS = ("focos", "metas_kpi", "vendas")
FORN_NEEDS = ("fornecedores", "metas_forn", "vendas")
TLV_NEEDS = ("fornecedores", "totais", "vendas")  # metas_forn e metas_tlv ajudam, mas não são obrigatórias
ECOM_NEEDS = ("pedidos", "vendas")  # a planilha de fornecedores ajuda (nomes e pastas), mas não é obrigatória
BACKGROUND = True  # no Hub de verdade, a leitura roda numa linha separada; os testes desligam


class PanelStore:
    def __init__(self, db: Database, background: bool | None = None) -> None:
        self.db = db
        self.background = BACKGROUND if background is None else background
        self._lock = threading.Lock()  # protege só a troca do resultado: a TV nunca espera a leitura
        self._work_lock = threading.Lock()
        self._signature = None
        self._running = None
        self._snapshot: Snapshot | None = None
        self._parsed: dict[str, tuple] = {}  # {chave: (assinatura do arquivo, dados ou None, erro, linhas)}

    def _current_signature(self):
        folder = panel_folder(self.db)
        files = []
        for f in FILES:
            try:
                path = find_file(folder, f.base, f.extensions) if folder.is_dir() else None
                st = path.stat() if path else None
            except OSError:  # pasta de rede fora do ar
                path, st = None, None
            files.append((f.key, str(path) if path else None, st.st_mtime_ns if st else None,
                          st.st_size if st else None))
        # feriados do calendário (fase 13): mudar um feriado refaz o cálculo, sem reler as planilhas
        return folder, (tuple(files), holidays(self.db))

    def get(self, wait: bool = False) -> Snapshot | None:
        """A última leitura. Se algum arquivo mudou, relê: em segundo plano para a TV (que não pode
        esperar) ou na hora com wait=True (a página dos painéis, que mostra a situação de agora)."""
        folder, signature = self._current_signature()
        with self._lock:
            if signature == self._signature:
                return self._snapshot
            if wait or not self.background:
                with self._work_lock:
                    self._publish(self._refresh(folder, signature), signature)
                return self._snapshot
            if self._running != signature:
                self._running = signature
                threading.Thread(target=self._refresh_locked, args=(folder, signature), daemon=True,
                                 name="paineis").start()
            return self._snapshot  # enquanto lê, a TV continua com a leitura anterior

    def _refresh_locked(self, folder, signature) -> None:
        with self._work_lock:
            snap = self._refresh(folder, signature)
        with self._lock:
            self._publish(snap, signature)

    def _publish(self, snap: Snapshot, signature) -> None:
        self._snapshot, self._signature, self._running = snap, signature, None

    def _refresh(self, folder: Path, signature) -> Snapshot:
        files, data = [], {}
        file_signatures, hol = signature
        for f, (key, path, mtime_ns, size) in zip(FILES, file_signatures):
            status = FileStatus(f.key, f.label, f.base, f.optional, f.nota)
            files.append(status)
            if path is None:
                status.error = "Arquivo não encontrado na pasta." if folder.is_dir() else "Não consegui abrir a pasta."
                self._parsed.pop(key, None)
                continue
            status.path = Path(path)
            status.modified = datetime.fromtimestamp(mtime_ns / 1e9)
            file_sig = (path, mtime_ns, size)
            cached = self._parsed.get(key)
            if cached is None or cached[0] != file_sig:
                try:
                    parsed = _parse(key, Path(path))
                    cached = (file_sig, parsed, "", len(parsed))
                except (PlanilhaError, OSError) as exc:
                    message = str(exc) if isinstance(exc, PlanilhaError) else "Não consegui ler o arquivo (está aberto ou salvando?)."
                    cached = (file_sig, None, message, 0)
                    log.warning("painel: %s: %s", Path(path).name, message)
                except Exception:
                    log.exception("painel: erro inesperado ao ler %s", Path(path).name)
                    cached = (file_sig, None, "Erro inesperado ao ler (detalhes no hub.log).", 0)
                self._parsed[key] = cached
            _, data[key], status.error, status.rows = cached
        snap = Snapshot(folder, files)
        if all(data.get(k) is not None for k in METAS_NEEDS):
            snap.metas = self._safe(compute_metas, data["fornecedores"], data["totais"], data["vendas"], hol, snap)
        if all(data.get(k) is not None for k in FOCOS_NEEDS):
            snap.focos = self._safe(compute_focos, data["focos"], data["metas_kpi"], data["vendas"], hol, snap)
        if all(data.get(k) is not None for k in FORN_NEEDS):
            snap.fornecedores = self._safe(compute_fornecedores, data["fornecedores"], data["metas_forn"],
                                           data["vendas"], hol, snap)
        if all(data.get(k) is not None for k in TLV_NEEDS):
            snap.televendas = self._safe(compute_televendas, data["fornecedores"], data["totais"], data["vendas"],
                                         data.get("metas_forn"), data.get("metas_tlv"), hol, snap)
        if all(data.get(k) is not None for k in ECOM_NEEDS):
            from .ecommerce import compute_ecommerce

            snap.ecommerce = self._safe(compute_ecommerce, data["pedidos"], data["vendas"], data.get("fornecedores"),
                                        hol, snap)
        return snap

    @staticmethod
    def _safe(fn, *args):
        *inputs, snap = args
        try:
            return fn(*inputs)
        except Exception:
            log.exception("painel: erro no cálculo (%s)", fn.__name__)
            snap.errors.append("Erro no cálculo dos painéis (detalhes no hub.log).")
            return None


_stores: dict[str, PanelStore] = {}
_stores_lock = threading.Lock()


def store_for(db: Database) -> PanelStore:
    with _stores_lock:
        key = str(db.path.resolve())
        if key not in _stores:
            _stores[key] = PanelStore(db)
        return _stores[key]


# ---------- o que vai para a TV (só porcentagens) ----------

def _when(moment: datetime, now: datetime) -> str:
    return f"{moment:%H:%M}" if moment.date() == now.date() else f"{moment:%d/%m} às {moment:%H:%M}"


def _header(db: Database, snap: Snapshot, section: dict, keys: tuple, now: datetime) -> dict:
    modified = snap.modified(*keys)
    stale = modified is not None and now - modified > timedelta(hours=stale_hours(db))
    last = section["last_day"]
    return {"mes": f"{MESES[section['month'] - 1].capitalize()} de {section['year']}",
            "ate": f"{last:%d/%m}", "dia_semana": DIAS[last.weekday()],
            "atualizado": _when(modified, now) if modified else "", "velho": stale,
            "esperado": section["expected"]}


def tv_metas_mes(db: Database, now: datetime) -> dict | None:
    snap = store_for(db).get()
    if snap is None or snap.metas is None:
        return None
    m = snap.metas
    return {**_header(db, snap, m, METAS_NEEDS, now), "evolucao": m["evolucao"],
            "acumulado": m["acumulado"],
            "financeiro": m["financeiro"]["mes"], "positivacao": m["positivacao"]["mes"]}


def tv_metas_dia(db: Database, now: datetime) -> dict | None:
    snap = store_for(db).get()
    if snap is None or snap.metas is None or not snap.metas["is_workday"]:
        return None  # domingo não tem meta diária
    m = snap.metas
    return {**_header(db, snap, m, METAS_NEEDS, now), "financeiro": m["financeiro"]["dia"],
            "positivacao": m["positivacao"]["dia"]}


def tv_focos(db: Database, now: datetime) -> dict | None:
    snap = store_for(db).get()
    if snap is None or snap.focos is None or not snap.focos["focos"]:
        return None
    f = snap.focos
    return {**_header(db, snap, f, FOCOS_NEEDS, now), "focos": f["focos"]}


def tv_fornecedores(db: Database, now: datetime) -> dict | None:
    snap = store_for(db).get()
    if snap is None or snap.fornecedores is None or not snap.fornecedores["pastas"]:
        return None
    f = snap.fornecedores
    return {**_header(db, snap, f, FORN_NEEDS, now), "pastas": f["pastas"]}


# ---------- Televendas na TV ----------

def _ritmo(value: int | None, expected: int) -> int | None:
    return round(value / expected * 100) if value is not None and expected else value


def _tlv_header(db: Database, snap: Snapshot, now: datetime) -> dict:
    t = snap.televendas
    return {**_header(db, snap, t, TLV_NEEDS + (("metas_tlv",) if not t["estimada"] else ()), now),
            "estimada": t["estimada"]}


def tv_televendas(db: Database, now: datetime) -> dict | None:
    """Televendas por pasta: barras do mês (cor = ritmo) e do dia, em financeiro e positivação."""
    snap = store_for(db).get()
    if snap is None or snap.televendas is None:
        return None
    t = snap.televendas
    return {**_tlv_header(db, snap, now), "regioes": t["regioes"]}


def _comparativo(snap: Snapshot) -> list[dict]:
    m = snap.metas
    expected = m["expected"]
    fin = {c["pasta"]: c for c in m["financeiro"]["mes"]}
    rows = []
    for c in m["positivacao"]["mes"]:
        f = fin.get(c["pasta"], {"pct": None, "tier": "sem-meta"})
        rows.append({"pasta": c["pasta"], "pos": c["pct"], "pos_tier": c["tier"], "pos_ritmo": _ritmo(c["pct"], expected),
                     "fin": f["pct"], "fin_tier": f["tier"], "fin_ritmo": _ritmo(f["pct"], expected)})
    return rows


def tv_televendas_comparativo(db: Database, now: datetime) -> dict | None:
    """O Televendas lado a lado com as pastas e o total, ordenado pela positivação do mês."""
    snap = store_for(db).get()
    if snap is None or snap.televendas is None or snap.metas is None:
        return None
    rows = _comparativo(snap)
    if not any(r["pasta"] == TLV for r in rows):
        return None
    teams = sorted((r for r in rows if r["pasta"] != TOTAL), key=lambda r: -(r["pos"] or 0))
    total = [r for r in rows if r["pasta"] == TOTAL]
    return {**_tlv_header(db, snap, now), "equipes": teams + total,
            "participacao": snap.televendas["participacao"]}


def televendas_frases(tlv: dict, rows: list[dict]) -> list[dict]:
    """Frases curtas sobre o Televendas, montadas só com porcentagens (nunca valores nem nomes).

    Cada frase tem o número em destaque, o texto e a cor da faixa. A ordem é a da tela.
    """
    expected = tlv["expected"]
    me = tlv["regioes"][0]
    frases = []

    def add(destaque, texto, faixa="neutro"):
        frases.append({"destaque": destaque, "texto": texto, "tier": faixa})

    if me["pos"] is not None:
        ritmo = _ritmo(me["pos"], expected)
        como = "acima do ritmo" if ritmo >= 100 else "no caminho, perto do ritmo" if ritmo >= 90 else "abaixo do ritmo"
        add(f"{me['pos']}%", f"da meta de positivação do mês já feita pelo Televendas: {como} "
                             f"(o esperado até hoje era {expected}%).", me["pos_tier"])
    if me["fin"] is not None:
        add(f"{me['fin']}%", "da meta financeira do mês já feita pelo Televendas.", me["fin_tier"])
    share = tlv["participacao"]
    if share["pos"]:
        um_em = max(1, round(100 / share["pos"]))
        texto = (f"dos clientes positivados da Polybalas no mês compraram pelo Televendas"
                 + (f": 1 em cada {um_em}." if um_em > 1 else "."))
        add(f"{share['pos']}%", texto)
    if share["fin"]:
        add(f"{share['fin']}%", "de tudo o que a Polybalas vendeu no mês saiu pelo Televendas.")
    if tlv["is_workday"] and me["pos_dia"] is not None:
        dia = DIAS[tlv["last_day"].weekday()]
        add(f"{me['pos_dia']}%", f"da meta de positivação do dia feita pelo Televendas ({dia}, {tlv['last_day']:%d/%m}).",
            me["pos_dia_tier"])

    regioes = [r for r in tlv["regioes"][1:] if r["pos"] is not None]
    if len(regioes) >= 2:
        best = max(regioes, key=lambda r: r["pos"])
        worst = min(regioes, key=lambda r: r["pos"])
        add(best["pasta"], f"é a pasta onde o Televendas mais avança: {best['pos']}% da meta de positivação do mês.",
            best["pos_tier"])
        if worst["pasta"] != best["pasta"]:
            add(worst["pasta"], f"é a maior oportunidade do Televendas: {worst['pos']}% da meta de positivação "
                                f"com os fornecedores dessa pasta.", worst["pos_tier"])
        on_pace = sum(_ritmo(r["pos"], expected) >= 100 for r in regioes)
        if on_pace:
            add(f"{on_pace} de {len(regioes)}", "pastas com o Televendas no ritmo (ou acima) da meta de positivação.")

    teams = [r for r in rows if r["pasta"] != TOTAL and r["pos"] is not None]
    if any(r["pasta"] == TLV for r in teams) and len(teams) > 1:
        teams.sort(key=lambda r: -r["pos"])
        place = next(i for i, r in enumerate(teams) if r["pasta"] == TLV) + 1
        add(f"{place}º", f"lugar do Televendas em positivação do mês, entre {len(teams)} equipes.",
            "bom" if place == 1 else "neutro")
        total = next((r for r in rows if r["pasta"] == TOTAL), None)
        if total and total["pos"] is not None and me["pos"] is not None:
            diff = me["pos"] - total["pos"]
            if diff > 0:
                add(f"+{diff} p.p.", f"é quanto o Televendas está à frente da Polybalas em positivação "
                                     f"({me['pos']}% contra {total['pos']}%).", "bom")
            elif diff < 0:
                add(f"{diff} p.p.", f"é a distância do Televendas para a Polybalas em positivação "
                                    f"({me['pos']}% contra {total['pos']}%).", "atencao")
    return frases


def tv_televendas_frases(db: Database, now: datetime) -> dict | None:
    """Destaques do Televendas em frases, que passam uma a uma na TV."""
    snap = store_for(db).get()
    if snap is None or snap.televendas is None:
        return None
    rows = _comparativo(snap) if snap.metas is not None else []
    frases = televendas_frases(snap.televendas, rows)
    if not frases:
        return None
    return {**_tlv_header(db, snap, now), "frases": frases}
