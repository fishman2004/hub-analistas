"""Vendas por canal e e-commerces (fase 31): por onde entrou cada pedido do mês.

A 335 ("(BASE) - 335 - Pedidos Polybalas.TXT") diz quem emitiu cada pedido. Pelo emitente sai o canal:

- "E-COMMERCE POLYBALAS" = o site da Polybalas;
- "ECOM REPPOS" = a Reppos;
- "YALO - NOVA LIZ" = a Yalo, o e-commerce da Mondelez;
- "FORCA DE VENDAS" = o ION, o app dos vendedores (não é e-commerce);
- qualquer outro nome é uma pessoa que digitou o pedido: do Televendas, quando o vendedor do pedido
  na 8081 é do Televendas, ou "Digitados" (brindes e outros).

O Hub liga a 335 à 8081 pelo número do pedido (coluna NUMERO PEDIDO da 8081). O valor, o cliente, a
pasta e o fornecedor saem da 8081, como em todos os painéis; da 335 só fica o canal de cada pedido
(o nome de quem digitou é lido e descartado na hora).

O app mostra valores; a TV recebe só porcentagens.
"""

import calendar
from datetime import date, datetime

from .calendario import NO_HOLIDAYS
from .db import Database
from .paineis import (DIAS, ECOM_NEEDS, TLV, Snapshot, Venda, _header, _month, is_sales_day, pct, store_for)
from .planilhas import PlanilhaError, code, normalize, raw_rows

# a ordem é a das telas; os três primeiros são os e-commerces
CANAIS = (
    ("site", "Site Polybalas"),
    ("reppos", "Reppos"),
    ("yalo", "Yalo · Nova Liz"),
    ("ion", "ION (vendedores)"),
    ("tlv", "Televendas"),
    ("digitado", "Digitados"),
    ("fora", "Fora da 335"),
)
NOMES = dict(CANAIS)
ECOM = ("site", "reppos", "yalo")


def nome_curto(canal: str) -> str:
    return NOMES[canal].split(" · ")[0].replace("Site Polybalas", "Site")

# a 335 vem sem cabeçalho: a 1ª coluna é o número do pedido e a 17ª o emitente
COL_PEDIDO, COL_EMITENTE = 0, 16


def canal_do_emitente(emitente: object) -> str:
    e = normalize(emitente)
    if "YALO" in e or "NOVA LIZ" in e:
        return "yalo"
    if "REPPOS" in e:
        return "reppos"
    if "COMMERCE" in e or e.startswith("ECOM"):
        return "site"
    if "FORCA DE VENDA" in e:
        return "ion"
    return "digitado"  # uma pessoa: Televendas ou brindes (o nome não fica guardado)


def parse_pedidos(path) -> dict[str, str]:
    """{número do pedido: canal} da 335. Aceita o arquivo sem cabeçalho, como o sistema exporta, ou com
    um cabeçalho que tenha NUMERO PEDIDO (ou PEDIDO) e EMITENTE."""
    rows = [r for r in raw_rows(path) if any(v not in (None, "") for v in r)]
    if not rows:
        raise PlanilhaError("O arquivo está vazio.")
    col_pedido, col_emitente = COL_PEDIDO, COL_EMITENTE
    first = code(rows[0][0]) if rows[0] else ""
    if not first.isdigit():  # tem cabeçalho
        header = [normalize(v) for v in rows[0]]
        col_pedido = next((header.index(n) for n in ("NUMERO PEDIDO", "NUM PEDIDO", "PEDIDO") if n in header), None)
        col_emitente = header.index("EMITENTE") if "EMITENTE" in header else None
        if col_pedido is None or col_emitente is None:
            raise PlanilhaError("Não achei o número do pedido (1ª coluna) e o emitente (17ª coluna).")
        rows = rows[1:]
    out = {}
    for r in rows:
        if len(r) <= max(col_pedido, col_emitente):
            continue  # linha cortada
        pedido = code(r[col_pedido])
        if pedido.isdigit():
            out[pedido] = canal_do_emitente(r[col_emitente])
    if not out:
        raise PlanilhaError("Nenhum pedido no arquivo: a 1ª coluna deve ser o número do pedido e a 17ª o emitente.")
    return out


def canal_da_venda(v: Venda, pedidos: dict[str, str]) -> str:
    canal = pedidos.get(v.pedido)
    if canal is None:
        return "fora"
    if canal in ("digitado", "ion") and v.equipe == TLV:
        return "tlv"
    return canal


def _share(part: float, whole: float) -> int | None:
    return round(part / whole * 100) if whole > 0 else None


def compute_ecommerce(pedidos: dict[str, str], vendas: list[Venda], fornecedores: dict | None = None,
                      hol=NO_HOLIDAYS) -> dict | None:
    """Vendas do mês (o da venda mais recente da 8081) por canal, por pasta e por dia.

    - Financeiro: soma de VALOR das linhas da 8081 de cada canal.
    - Pedidos: números de pedido distintos. Ticket médio = financeiro ÷ pedidos.
    - Clientes: contagem distinta de cliente, como a positivação. Um cliente que comprou pelo site e
      pelo ION conta nos dois canais, então as % de clientes não somam 100.
    - Pasta: a do vendedor do pedido na 8081 (o pedido do e-commerce fica com o vendedor do cliente).

    Volta None quando a 8081 não tem a coluna NUMERO PEDIDO (não dá para ligar à 335).
    """
    if not any(v.pedido for v in vendas):
        return None
    fornecedores = fornecedores or {}
    last, month, days, expected = _month(vendas, hol)
    canal_of = [canal_da_venda(v, pedidos) for v in month]

    def blank():
        return {"valor": 0.0, "pedidos": set(), "clientes": set(), "dia": 0.0}

    por_canal = {c: blank() for c, _ in CANAIS}
    ecom = blank()
    total = blank()
    pastas: dict[str, dict] = {}
    forn: dict[str, dict] = {}
    por_dia: dict[int, dict[str, float]] = {}
    canais_do_cliente: dict[str, set] = {}
    for v, c in zip(month, canal_of):
        groups = [por_canal[c], total] + ([ecom] if c in ECOM else [])
        for g in groups:
            g["valor"] += v.valor
            g["pedidos"].add(v.pedido)
            g["clientes"].add(v.cliente)
            if v.dia == last:
                g["dia"] += v.valor
        canais_do_cliente.setdefault(v.cliente, set()).add(c)
        day = por_dia.setdefault(v.dia.day, {"total": 0.0})
        day["total"] += v.valor
        if c in ECOM:
            day[c] = day.get(c, 0) + v.valor
        pasta = v.equipe or "?"
        p = pastas.setdefault(pasta, {"valor": 0.0, "ecom": 0.0, "clientes": set(), "clientes_ecom": set(),
                                      **{k: 0.0 for k in ECOM}})
        p["valor"] += v.valor
        p["clientes"].add(v.cliente)
        if c in ECOM:
            p["ecom"] += v.valor
            p[c] += v.valor
            p["clientes_ecom"].add(v.cliente)
        f = forn.setdefault(v.fornecedor, {"valor": 0.0, "ecom": 0.0, **{k: 0.0 for k in ECOM}})
        f["valor"] += v.valor
        if c in ECOM:
            f["ecom"] += v.valor
            f[c] += v.valor

    n_clientes = len(total["clientes"])

    def resumo(cid: str, nome: str, g: dict) -> dict:
        pedidos_n = len(g["pedidos"])
        return {"id": cid, "nome": nome, "ecom": cid in ECOM or cid == "ecom", "valor": g["valor"],
                "pedidos": pedidos_n, "clientes": len(g["clientes"]),
                "ticket": g["valor"] / pedidos_n if pedidos_n else 0.0,
                "fin_pct": _share(g["valor"], total["valor"]), "cli_pct": _share(len(g["clientes"]), n_clientes),
                "dia_valor": g["dia"], "dia_pct": _share(g["dia"], total["dia"])}

    canais = [resumo(c, nome, por_canal[c]) for c, nome in CANAIS if c in ECOM or por_canal[c]["valor"]]
    ecom_resumo = resumo("ecom", "E-commerces", ecom)
    so_ecom = sum(1 for cs in canais_do_cliente.values() if cs and cs <= set(ECOM))
    ecom_resumo["exclusivos_pct"] = _share(so_ecom, len(ecom["clientes"]))

    pastas_out = []
    for pasta, p in sorted(pastas.items(), key=lambda kv: (kv[0] == "?", kv[0] == TLV, kv[0])):
        if pasta in ("?", TLV) and not p["ecom"]:
            continue
        # nem todo e-commerce atende todas as pastas (em 12/2026: o site em todas, a Reppos só na B e na F, a
        # Yalo só na C). Isso muda com o tempo, então vale o que as vendas do mês mostram: sem venda = vazio
        canais_pasta = [k for k in ECOM if p[k]]
        pastas_out.append({"pasta": pasta, "valor": p["valor"], "ecom_valor": p["ecom"],
                           "fin_pct": _share(p["ecom"], p["valor"]),
                           "cli_pct": _share(len(p["clientes_ecom"]), len(p["clientes"])),
                           "clientes_ecom": len(p["clientes_ecom"]), "canais": canais_pasta,
                           **{k: _share(p[k], p["valor"]) if k in canais_pasta else None for k in ECOM}})

    # fornecedores pelo nome unificado (FORNECEDOR II), como nas outras telas: as divisões somam juntas
    grupos: dict[tuple, dict] = {}
    for fid, f in forn.items():
        info = fornecedores.get(fid)
        key = (info[0], info[1]) if info else (f"FORNECEDOR {fid}", "")
        g = grupos.setdefault(key, {"valor": 0.0, "ecom": 0.0, **{k: 0.0 for k in ECOM}})
        for k in g:
            g[k] += f[k]
    forn_out = [{"nome": nome, "pasta": pasta, "ecom_valor": g["ecom"], "pct": _share(g["ecom"], g["valor"]),
                 "parte": _share(g["ecom"], ecom["valor"]), **{k: g[k] for k in ECOM}}
                for (nome, pasta), g in grupos.items() if g["ecom"] > 0]
    forn_out.sort(key=lambda r: -r["ecom_valor"])

    evolucao = []
    for n in range(1, calendar.monthrange(last.year, last.month)[1] + 1):
        d = date(last.year, last.month, n)
        day = por_dia.get(n)
        done = d <= last
        row = {"dia": n, "util": is_sales_day(d, hol), "futuro": not done,
               "total": _share(sum(day.get(k, 0) for k in ECOM), day["total"]) if done and day else None}
        for k in ECOM:
            row[k] = _share(day.get(k, 0), day["total"]) if done and day else None
        evolucao.append(row)

    linhas = len(month)
    fora = sum(c == "fora" for c in canal_of)
    sem_numero = sum(not v.pedido for v in month)
    warnings = []
    if sem_numero:
        warnings.append(f"{sem_numero} linha(s) da 8081 sem NUMERO PEDIDO: contam como \"Fora da 335\".")
    if fora - sem_numero > 0:
        warnings.append(f"{fora - sem_numero} de {linhas} linha(s) da 8081 com pedido que não está na 335: contam como "
                        "\"Fora da 335\". Confira se a 335 cobre o mês inteiro.")
    return {"year": last.year, "month": last.month, "last_day": last, "expected": expected,
            "is_workday": is_sales_day(last, hol), "canais": canais, "ecom": ecom_resumo, "pastas": pastas_out,
            "fornecedores": forn_out, "evolucao": evolucao, "total_valor": total["valor"],
            "total_pedidos": len(total["pedidos"]), "total_clientes": n_clientes,
            "fora_pct": _share(por_canal["fora"]["valor"], total["valor"]), "warnings": warnings}


# ---------- frases (só porcentagens) ----------

def ecommerce_frases(e: dict) -> list[dict]:
    """Destaques dos e-commerces em frases curtas, só com porcentagens e nomes de canais e pastas."""
    frases = []

    def add(destaque, texto, faixa="neutro"):
        frases.append({"destaque": destaque, "texto": texto, "tier": faixa})

    ec = e["ecom"]
    if ec["fin_pct"] is not None and ec["valor"] > 0:
        add(f"{ec['fin_pct']}%", "de tudo o que a Polybalas vendeu no mês entrou pelos e-commerces "
                                 "(site, Reppos e Yalo).")
    if ec["cli_pct"]:
        um_em = max(1, round(100 / ec["cli_pct"]))
        add(f"{ec['cli_pct']}%", "dos clientes positivados no mês compraram por algum e-commerce"
                                 + (f": 1 em cada {um_em}." if um_em > 1 else "."))
    lojas = [c for c in e["canais"] if c["ecom"] and c["valor"] > 0]
    if len(lojas) >= 2 and ec["valor"] > 0:
        best = max(lojas, key=lambda c: c["valor"])
        add(nome_curto(best["id"]), f"é o e-commerce que mais vende: {_share(best['valor'], ec['valor'])}% do que entrou "
                          "pelos e-commerces no mês.")
    if ec["exclusivos_pct"]:
        add(f"{ec['exclusivos_pct']}%", "dos clientes do e-commerce compraram só por ele no mês, sem pedido pelo "
                                        "vendedor ou pelo Televendas.")
    # entre pastas, a comparação justa é pelo e-commerce que todas usam (o site); os que atendem só
    # algumas pastas ganham uma frase própria, com o peso deles nessas pastas
    pastas = [p for p in e["pastas"] if p["pasta"] not in ("?", TLV)]
    comuns = [k for k in ECOM if pastas and all(p[k] for p in pastas)]
    for canal in comuns[:1]:
        best = max(pastas, key=lambda p: p[canal])
        add(best["pasta"], f"é a pasta que mais vende pelo {nome_curto(canal).lower()}: {best[canal]}% das vendas "
                           "da pasta no mês.")
    for canal in ECOM:
        partes = [p for p in pastas if p[canal]]
        if partes and canal not in comuns:
            if len(partes) == 1:
                add(nome_curto(canal), f"vende só na pasta {partes[0]['pasta']}: responde por {partes[0][canal]}% "
                                       "das vendas da pasta no mês.")
            else:
                onde = ", ".join(p["pasta"] for p in partes[:-1]) + " e " + partes[-1]["pasta"]
                pesos = ", ".join(f"{p[canal]}% da {p['pasta']}" for p in partes[:-1]) + \
                    f" e {partes[-1][canal]}% da {partes[-1]['pasta']}"
                add(nome_curto(canal), f"vende só nas pastas {onde}: responde por {pesos} no mês.")
    ion = next((c for c in e["canais"] if c["id"] == "ion"), None)
    if ion and ion["ticket"] and ec["ticket"]:
        diff = round((ec["ticket"] / ion["ticket"] - 1) * 100)
        if diff > 0:
            add(f"+{diff}%", "é quanto o pedido médio do e-commerce é maior que o pedido médio do ION.")
        elif diff < 0:
            add(f"{diff}%", "é quanto o pedido médio do e-commerce é menor que o pedido médio do ION.")
    if e["is_workday"] and ec["dia_pct"] is not None and ec["dia_valor"] > 0:
        dia = DIAS[e["last_day"].weekday()]
        add(f"{ec['dia_pct']}%", f"das vendas de {dia}, {e['last_day']:%d/%m}, entraram pelos e-commerces.")
    return frases


# ---------- o que vai para a TV (só porcentagens) ----------

def _tv_header(db: Database, snap: Snapshot, now: datetime) -> dict:
    keys = ECOM_NEEDS
    return _header(db, snap, snap.ecommerce, keys, now)


def tv_ecommerce(db: Database, now: datetime) -> dict | None:
    """Participação de cada canal no mês e no dia, o peso do e-commerce em cada pasta e a evolução do mês."""
    snap = store_for(db).get()
    if snap is None or snap.ecommerce is None or snap.ecommerce["ecom"]["valor"] <= 0:
        return None
    e = snap.ecommerce
    ec = e["ecom"]
    canais = [{"id": c["id"], "nome": c["nome"], "ecom": c["ecom"], "fin": c["fin_pct"], "dia": c["dia_pct"],
               "cli": c["cli_pct"]} for c in e["canais"]]
    pastas = [{"pasta": p["pasta"], "fin": p["fin_pct"], "cli": p["cli_pct"], "canais": p["canais"], **{k: p[k] for k in ECOM}}
              for p in e["pastas"] if p["pasta"] not in ("?", TLV)]  # o Televendas não é pasta aqui
    evolucao = [{k: d[k] for k in ("dia", "util", "futuro", "total", *ECOM)} for d in e["evolucao"]]
    return {**_tv_header(db, snap, now), "is_workday": e["is_workday"],
            "ecom": {"fin": ec["fin_pct"], "dia": ec["dia_pct"], "cli": ec["cli_pct"]},
            "canais": canais, "pastas": pastas, "evolucao": evolucao}


def tv_ecommerce_frases(db: Database, now: datetime) -> dict | None:
    snap = store_for(db).get()
    if snap is None or snap.ecommerce is None or snap.ecommerce["ecom"]["valor"] <= 0:
        return None
    frases = ecommerce_frases(snap.ecommerce)
    if not frases:
        return None
    return {**_tv_header(db, snap, now), "frases": frases}


def ecommerce_page(db: Database) -> tuple[Snapshot | None, dict | None]:
    """Para a página E-commerces do app (com valores)."""
    snap = store_for(db).get(wait=True)
    return snap, (snap.ecommerce if snap else None)
