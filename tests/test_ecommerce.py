"""Fase 31: vendas por canal e e-commerces, com a 335 (emitente de cada pedido) ligada à 8081."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from conftest import at
from hub import paineis
from hub.access import create_pin
from hub.ecommerce import canal_do_emitente, compute_ecommerce, ecommerce_frases, parse_pedidos
from hub.paineis import TLV, Venda, find_file
from hub.people import add_person
from hub.planilhas import PlanilhaError
from hub.telas import rotation
from hub.web.app import create_app

from test_paineis import FORN, NOW, put_examples, screens, walk


def venda(pedido, cliente, forn, dia, valor, equipe="A"):
    return Venda(cliente, "p", forn, date(2026, 9, dia), valor, equipe, pedido)


def linha_335(pedido, emitente):
    # como o sistema exporta: sem cabeçalho, separado por vírgula, valores entre aspas
    return (f'{pedido},,1,1,181247,1,01/09/2026,F,155055,"CLIENTE FICTICIO LTDA","2.872,21","2.872,21",BK,2697335,13,22,'
            f'"{emitente}",4,-,"A-XX-02- VENDEDOR FICTICIO",11,28\n')


def test_channel_from_the_issuer():
    assert canal_do_emitente("E-COMMERCE POLYBALAS") == "site"
    assert canal_do_emitente("ECOM REPPOS") == "reppos"
    assert canal_do_emitente("YALO - NOVA LIZ") == "yalo"
    assert canal_do_emitente("FORCA DE VENDAS") == "ion"
    assert canal_do_emitente("Força de vendas") == "ion"
    assert canal_do_emitente("FULANA DE TAL") == "digitado"


def test_reads_the_335_without_header(tmp_path):
    f = tmp_path / "(BASE) - 335 - Pedidos Polybalas.TXT"
    f.write_text(linha_335(4011040, "FORCA DE VENDAS") + linha_335(4011041, "YALO - NOVA LIZ")
                 + linha_335(4011042, "PESSOA QUE DIGITA") + "\n4011043,cortada\n", encoding="cp1252")
    assert parse_pedidos(f) == {"4011040": "ion", "4011041": "yalo", "4011042": "digitado"}
    # o nome de quem digitou não fica guardado: só o canal
    assert "PESSOA" not in json.dumps(parse_pedidos(f))
    assert find_file(tmp_path, "(BASE) - 335 - Pedidos Polybalas", (".txt", ".csv")) == f


def test_reads_the_335_with_header_and_rejects_garbage(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("NUMERO PEDIDO;CLIENTE;EMITENTE\n10;X;ECOM REPPOS\n", encoding="utf-8")
    assert parse_pedidos(f) == {"10": "reppos"}
    bad = tmp_path / "b.txt"
    bad.write_text("PEDIDO;OUTRA\n1;2\n", encoding="utf-8")
    with pytest.raises(PlanilhaError, match="emitente"):
        parse_pedidos(bad)
    empty = tmp_path / "e.txt"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(PlanilhaError, match="vazio"):
        parse_pedidos(empty)


def test_shares_by_channel_folder_and_day():
    pedidos = {"1": "site", "2": "ion", "3": "yalo", "4": "digitado", "5": "reppos", "6": "digitado"}
    vendas = [
        venda("1", "c1", "1", 16, 100), venda("1", "c1", "2", 16, 100),  # site, pasta A: 200 em 1 pedido
        venda("2", "c1", "1", 17, 400),  # ION: o mesmo cliente
        venda("3", "c2", "3", 17, 300, equipe="B"),  # Yalo, pasta B
        venda("4", "c3", "1", 17, 50, equipe=TLV),  # digitado com vendedor do Televendas = Televendas
        venda("6", "c5", "1", 17, 30),  # digitado por outra pessoa (brinde)
        venda("9", "c4", "3", 17, 20, equipe="B"),  # pedido que não está na 335
    ]
    e = compute_ecommerce(pedidos, vendas, FORN)
    canais = {c["id"]: c for c in e["canais"]}
    assert list(canais) == ["site", "reppos", "yalo", "ion", "tlv", "digitado", "fora"]
    assert canais["reppos"]["valor"] == 0  # os e-commerces aparecem sempre, mesmo sem venda
    assert canais["site"]["valor"] == 200 and canais["site"]["pedidos"] == 1 and canais["site"]["ticket"] == 200
    assert canais["tlv"]["valor"] == 50 and canais["digitado"]["valor"] == 30 and canais["fora"]["valor"] == 20
    assert canais["ion"]["fin_pct"] == 40  # 400 de 1000
    ec = e["ecom"]
    assert ec["valor"] == 500 and ec["pedidos"] == 2 and ec["clientes"] == 2
    assert ec["fin_pct"] == 50 and ec["cli_pct"] == 40  # c1 e c2 de 5 clientes
    assert ec["exclusivos_pct"] == 50  # c2 só comprou pelo e-commerce; c1 também pelo ION
    assert ec["dia_pct"] == 38  # dia 17: 300 de 800
    pastas = {p["pasta"]: p for p in e["pastas"]}
    assert pastas["A"]["fin_pct"] == 32 and pastas["A"]["site"] == 32  # 200 de 630
    assert pastas["A"]["yalo"] is None and pastas["A"]["canais"] == ["site"]  # sem venda da Yalo na A: vazio
    assert pastas["B"]["fin_pct"] == 94 and pastas["B"]["yalo"] == 94  # 300 de 320
    assert e["fornecedores"][0]["nome"] == "GRUPO Y" and len(e["fornecedores"]) == 3 and e["fornecedores"][0]["pct"] == 94
    dia16, dia17 = e["evolucao"][15], e["evolucao"][16]
    assert dia16["total"] == 100 and dia16["site"] == 100
    assert dia17["yalo"] == 38 and e["evolucao"][17]["futuro"] is True
    assert any("não está na 335" in w for w in e["warnings"])


def test_needs_the_order_number_in_the_8081():
    sem = [Venda("c1", "p", "1", date(2026, 9, 17), 10, "A")]
    assert compute_ecommerce({"1": "site"}, sem) is None


def test_sentences_have_no_money():
    pedidos = {"1": "site", "2": "ion", "3": "yalo"}
    vendas = [venda("1", "c1", "1", 17, 1234), venda("2", "c2", "1", 17, 4321), venda("3", "c3", "3", 17, 999, "B")]
    frases = ecommerce_frases(compute_ecommerce(pedidos, vendas, FORN))
    textos = [f["destaque"] + " " + f["texto"] for f in frases]
    assert textos[0].startswith("34% de tudo o que a Polybalas vendeu no mês entrou pelos e-commerces")
    assert any(t.startswith("Site é o e-commerce que mais vende") for t in textos)
    # a Yalo só vendeu na B: ganha frase própria; o site, que todas usam, compara as pastas
    assert any(t.startswith("Yalo vende só na pasta B: responde por 100% das vendas da pasta") for t in textos)
    assert not any("mais vende pelo site" in t for t in textos)  # o site só vendeu na A: não há comparação
    for t in textos:
        for number in ("1234", "4321", "999", "1.234"):
            assert number not in t


def test_examples_reach_the_tv_with_percentages_only(db):
    assert not {"ecommerce", "ecommerce-frases"} & set(screens(db))
    put_examples(db)
    data = screens(db)
    assert {"ecommerce", "ecommerce-frases"} <= set(data)
    tela = data["ecommerce"]["data"]
    assert [c["id"] for c in tela["canais"]][:3] == ["site", "reppos", "yalo"]
    assert [p["pasta"] for p in tela["pastas"]] == list("ABCDEFG")
    assert 0 < tela["ecom"]["fin"] < 100
    # nos exemplos, como hoje: a Reppos só na B e na F, a Yalo só na C
    assert {p["pasta"] for p in tela["pastas"] if p["reppos"]} == {"B", "F"}
    assert {p["pasta"] for p in tela["pastas"] if p["yalo"]} == {"C"}
    frases = [f["destaque"] + " " + f["texto"] for f in data["ecommerce-frases"]["data"]["frases"]]
    assert any(f.startswith("Reppos vende só nas pastas B e F") for f in frases)
    assert any("mais vende pelo site" in f for f in frases)
    allowed = {"esperado", "fin", "dia", "cli", "total", "site", "reppos", "yalo"}
    for sid in ("ecommerce", "ecommerce-frases"):
        for path, value in walk(data[sid]["data"]):
            key = path.rsplit(".", 1)[-1].removesuffix("[]")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                assert key in allowed and isinstance(value, int), path
    body = json.dumps(rotation(db, NOW))
    for secret in ("VENDEDOR", "CLIENTE", "TELEVENDAS UM", "DIGITADOR", "31000", "R$"):
        assert secret not in body
    snap = paineis.store_for(db).get()
    assert snap.status("pedidos").ok and snap.ecommerce["warnings"] == []


def test_page_shows_values_and_the_panels_page_lists_the_335(db):
    kayo = add_person(db, at(7), None, "Kayo")
    create_pin(db, at(7), kayo.id, "1234", "1234")
    c = TestClient(create_app(db, clock=lambda: NOW), base_url="http://hub-sala:8800")
    c.post(f"/entrar/{kayo.id}", data={"pin": "1234"})
    html = c.get("/ecommerce").text
    assert "Ainda sem dados" in html and "335" in html
    put_examples(db)
    html = c.get("/ecommerce").text
    assert "Site Polybalas" in html and "Reppos" in html and "Yalo" in html and "R$ " in html
    assert "Por pasta" in html and "Fornecedores que mais vendem" in html
    panels = c.get("/paineis").text
    assert "Pedidos e canais (335)" in panels and 'accept=".txt,.TXT,.csv"' in panels


def test_upload_of_the_335_accepts_txt(db):
    import io

    kayo = add_person(db, at(7), None, "Kayo")
    create_pin(db, at(7), kayo.id, "1234", "1234")  # o primeiro é administrador
    c = TestClient(create_app(db, clock=lambda: NOW), base_url="http://hub-sala:8800")
    c.post(f"/entrar/{kayo.id}", data={"pin": "1234"})
    r = c.post("/paineis/enviar/pedidos", files={"arquivo": ("pedidos de hoje.TXT", io.BytesIO(
        linha_335(1, "ECOM REPPOS").encode("cp1252")))}, follow_redirects=False)
    assert r.status_code == 303
    folder = paineis.panel_folder(db)
    assert (folder / "(BASE) - 335 - Pedidos Polybalas.txt").read_text(encoding="cp1252").startswith("1,,")
    r = c.post("/paineis/enviar/pedidos", files={"arquivo": ("x.xlsx", io.BytesIO(b"x"))})
    assert r.status_code == 422
