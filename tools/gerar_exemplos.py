"""Gera as planilhas de exemplo dos painéis em tools/exemplos/, com dados 100% FICTÍCIOS.

Mesmas colunas e formatos das planilhas de verdade (docs/paineis.md), para testar o Hub e
apresentar os painéis sem expor números da empresa:

    .venv\\Scripts\\python -m tools.gerar_exemplos

O resultado é sempre o mesmo (sorteio com semente fixa): os testes contam com isso.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from hub.paineis import FILES_BY_KEY

OUT = Path(__file__).parent / "exemplos"
MONTH_START = date(2026, 9, 1)
LAST_DAY = date(2026, 9, 17)  # uma quinta-feira: o mês "em andamento"
PASTAS = "ABCDEFG"
# quanto cada pasta já fez da meta do mês até o último dia (fictício, para os gráficos variarem)
PACE = {"A": .68, "B": .52, "C": .61, "D": .40, "E": .57, "F": .33, "G": .63, "TLV": .49}
# quanto da carteira (meta de positivação) cada pasta já positivou
POS_PACE = {"A": .62, "B": .48, "C": .71, "D": .39, "E": .55, "F": .45, "G": .66, "TLV": .52, "PLB": .58}
# meta financeira do mês por pasta (fictícia); TLV é um canal sem fornecedor próprio, como na planilha real
META_PASTA = {"A": 535000, "B": 618000, "C": 900000, "D": 615000, "E": 430000, "F": 417000, "G": 55000, "TLV": 30000}


def _xlsx(path: Path, header: list[str], rows: list[list]) -> None:
    book = Workbook()
    sheet = book.active
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="000000")
    for row in rows:
        sheet.append(row)
    book.save(path)


def generate(out: Path = OUT, month_start: date = MONTH_START, last_day: date = LAST_DAY,
             full_month: bool = False) -> None:
    """Grava as 6 planilhas. Com full_month (o modo demonstração), sorteia o mês inteiro e grava as vendas
    só até last_day: assim "avançar o dia" mostra mais vendas sem mudar as dos dias que já passaram, e as
    porcentagens crescem como num mês de verdade (o ritmo de PACE vale para o fim do mês)."""
    rnd = random.Random(2026)
    out.mkdir(parents=True, exist_ok=True)
    name = lambda key, ext: out / (FILES_BY_KEY[key].base + ext)

    # vendedores como aparecem na 8081: a pasta é a letra do começo do nome ("A-XX-01- ...")
    sellers = []  # (id, nome, supervisor, pasta da equipe)
    for k, pasta in enumerate(PASTAS):
        for n in range(1, 3):
            sellers.append((str(10 + 2 * k + n), f"{pasta}-XX-{n:02d}- VENDEDOR {pasta}{n}",
                            f"{pasta}- FARMA (SUPERVISOR G)" if pasta == "G" else f"{pasta}-XX (SUPERVISOR {pasta})", pasta))
    # Televendas: aparece como "P-TLV- ..." com o supervisor "P-TELEVENDAS (...)"
    sellers += [(str(60 + i), f"P-TLV- VENDEDOR {60 + i}", "P-TELEVENDAS (SUPERVISOR T)", "TLV") for i in range(1, 3)]
    suppliers = []  # (id, nome, grupo, pasta)
    next_id = 1001
    for pasta in PASTAS:
        for n in range(1, 4):
            group = f"FORNECEDOR {pasta}{n}"
            parts = 2 if n == 1 else 1  # o primeiro de cada pasta tem duas divisões unificadas
            for k in range(parts):
                label = group + (f" DIV {k + 1}" if parts > 1 else "")
                suppliers.append((str(next_id), label, group + (" UNIFICADA" if parts > 1 else ""), pasta))
                next_id += 1
    _xlsx(name("fornecedores", ".xlsx"), ["ID FORNECEDOR", "FORNECEDOR", "FORNECEDOR II", "PASTA"],
          [[int(s[0]), s[1], s[2], s[3]] for s in suppliers])

    products = []  # (id, nome, fornecedor)
    for i in range(1, 161):
        supplier = suppliers[i % len(suppliers)]
        products.append((str(5000 + i), f"PRODUTO {i:03d}", supplier))
    focos = ["FOCO PILHAS", "FOCO SANDÁLIAS", "FOCO HIGIENE", "FOCO ESPONJAS", "FOCO CABELOS", "FOCO FARMA"]
    foco_of = {p[0]: focos[i % len(focos)] for i, p in enumerate(products[:60])}
    _xlsx(name("focos", ".xlsx"), ["ID PRODUTO", "PRODUTO", "PRODUTO FOCO"],
          [[int(p[0]), p[1], foco_of[p[0]]] for p in products[:60]])

    # meta financeira por fornecedor: a meta da pasta dividida entre os fornecedores dela
    by_pasta = {p: [s for s in suppliers if s[3] == p] for p in PASTAS}
    _xlsx(name("metas_forn", ".xlsx"), ["ID FORN", "NOME FORNECEDOR", "META FINANCEIRA"],
          [[int(s[0]), s[1], round(META_PASTA[s[3]] / len(by_pasta[s[3]]), -3)] for s in suppliers])

    kpis = []
    for sid, sname, sup, _ in sellers:
        for i, foco in enumerate(focos):
            meta = rnd.randint(20, 36) + 12 * i
            # META = positivação (clientes); META II = financeiro (só em alguns focos, como na planilha real)
            kpis.append([int(sid), sname, sup, foco, "VAREJO" if i < 4 else "FARMA", meta,
                         round(rnd.uniform(3000, 7000) * (1 + i / 2), 2) if i % 2 == 0 else None])
    _xlsx(name("metas_kpi", ".xlsx"), ["ID", "VENDEDOR", "SUPERVISOR", "PRODUTO FOCO", "CLASSIFICACAO", "META",
                                       "META II"], kpis)

    # vendas: pedidos sorteados e depois escalados para cada pasta chegar no ritmo de PACE
    clients = [(str(200000 + i), f"CLIENTE {i:04d}") for i in range(1, 2501)]
    end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1) if full_month else last_day
    days = [month_start + timedelta(n) for n in range((end - month_start).days + 1)]
    own_products = {p: [x for x in products if x[2][3] == p] for p in PASTAS}
    lines = []
    order = 31000000
    for d in days:
        if d.weekday() == 6:
            continue
        for sid, sname, sup, team in sellers:
            # a equipe vende mais os fornecedores da pasta dela, mas pode vender de qualquer um
            own = own_products.get(team, products)
            for _ in range(rnd.randint(2, 5) if d.weekday() == 5 else rnd.randint(6, 12)):
                order += 1
                client = rnd.choice(clients)
                status = rnd.choice("FFFFFFLMB")  # cancelado não vem na extração
                for product in rnd.sample(own if rnd.random() < .85 else products, rnd.randint(2, 6)):
                    qty = rnd.randint(1, 24)
                    lines.append([sid, sname, sup, team, order, status, d, client, product, qty,
                                  rnd.uniform(5, 40) * qty])
    group_of = lambda line: line[3]  # a pasta conta o que a equipe dela vendeu
    sold = {p: 0.0 for p in [*PASTAS, "TLV"]}
    reached = {p: set() for p in [*PASTAS, "TLV", "PLB"]}
    for line in lines:
        sold[group_of(line)] += line[10]
        reached[group_of(line)].add(line[7][0])
        reached["PLB"].add(line[7][0])
    # no mês inteiro (demonstração), o ritmo vira o quanto cada pasta fecha da meta no último dia
    month_end, pos_end = (1.9, 1.6) if full_month else (1, 1)
    factor = {p: META_PASTA[p] * PACE[p] * month_end / sold[p] for p in sold}
    carteira = {p: round(len(reached[p]) / min(.98, POS_PACE[p] * pos_end)) for p in reached}
    _xlsx(name("totais", ".xlsx"), ["PASTA", "META", "CARTEIRA"],
          [[p, META_PASTA[p], carteira.get(p, 120)] for p in META_PASTA] + [["PLB", sum(META_PASTA.values()), carteira["PLB"]]])
    with open(name("vendas", ".csv"), "w", newline="", encoding="cp1252") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["ID RCA", "NOME RCA", "NOME SUPERVISOR", "NUMERO PEDIDO", "POSICAO PED", "DATA PEDIDO",
                    "ID CLIENTE", "CLIENTE", "ID PRODUTO", "NOME PRODUTO", "ID FORNECEDOR", "NOME FORNECEDOR",
                    "QTDE CX", "QTDE UND", "VALOR", "QTDE CX VENDIDA"])
        for sid, sname, sup, team, order, status, d, client, product, qty, value in lines:
            if d > last_day:
                continue  # demonstração: o resto do mês ainda "não aconteceu"
            value *= factor[team]
            br = lambda x: f"{x:.2f}".replace(".", ",")
            w.writerow([sid, sname, sup, order, status, d.strftime("%d/%m/%Y"), client[0], client[1], product[0],
                        product[1], product[2][0], product[2][1], 12, qty, br(value), br(qty / 12)])
    generate_335(out)


# emitentes da 335: o ION (app dos vendedores), os três e-commerces e pessoas que digitam pedidos (fictícias)
EMITENTES = [("FORCA DE VENDAS", 70), ("E-COMMERCE POLYBALAS", 9), ("ECOM REPPOS", 14), ("YALO - NOVA LIZ", 25),
             ("DIGITADOR BRINDES", 3)]
ONDE = {"ECOM REPPOS": "BF", "YALO - NOVA LIZ": "C"}  # pastas que cada e-commerce atende
# quanto cada pasta puxa para o e-commerce (fictício, para as barras variarem)
ECOM_PESO = {"A": 1.4, "B": .8, "C": 1.1, "D": .5, "E": 1.0, "F": .7, "G": 1.6}


def generate_335(out: Path = OUT) -> None:
    """A 335 de exemplo, a partir da 8081 de exemplo: um pedido por linha, sem cabeçalho e separada por
    vírgula, com as mesmas 22 colunas do sistema. Só o número do pedido (1ª) e o emitente (17ª) importam."""
    rnd = random.Random(335)
    pedidos = {}
    with open(out / (FILES_BY_KEY["vendas"].base + ".csv"), encoding="cp1252", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        next(reader)
        for r in reader:
            p = pedidos.setdefault(r[3], {"rca": r[0], "nome": r[1], "pos": r[4], "data": r[5], "cliente": r[6],
                                          "nome_cliente": r[7], "valor": 0.0})
            p["valor"] += float(r[14].replace(",", "."))
    br = lambda x: f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    with open(out / (FILES_BY_KEY["pedidos"].base + ".TXT"), "w", newline="", encoding="cp1252") as f:
        w = csv.writer(f, delimiter=",", quoting=csv.QUOTE_MINIMAL)
        for numero, p in sorted(pedidos.items()):
            pasta = p["nome"][0]
            if "TLV" in p["nome"]:
                emitente = rnd.choice(["TELEVENDAS UM", "TELEVENDAS DOIS"])
            else:
                peso = ECOM_PESO.get(pasta, 1)
                # como hoje: o site em todas as pastas, a Reppos só na B e na F, a Yalo só na C
                nomes = [n for n, _ in EMITENTES if pasta in ONDE.get(n, pasta)]
                pesos = [k * (peso if n not in ("FORCA DE VENDAS", "DIGITADOR BRINDES") else 1)
                         for n, k in EMITENTES if n in nomes]
                emitente = rnd.choices(nomes, pesos)[0]
            hora = rnd.randint(7, 18)
            w.writerow([numero, "", 1, 1, 181000 + rnd.randint(0, 400), 1, p["data"], p["pos"], p["cliente"],
                        p["nome_cliente"], br(p["valor"]), br(p["valor"]), "BK", 2690000 + int(numero) % 10000,
                        hora, rnd.randint(0, 59), emitente, p["rca"], "-", p["nome"], 5, 28])


if __name__ == "__main__":
    generate()
    print(f"Exemplos gravados em {OUT}")
