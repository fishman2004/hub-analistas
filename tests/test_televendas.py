"""Fase 29: o Televendas em cada pasta, o comparativo com as outras equipes e os destaques em frases."""

import json
from datetime import date

from hub import paineis
from hub.paineis import TLV, compute_metas, compute_televendas, televendas_frases
from hub.telas import rotation

from test_paineis import FORN, NOW, put_examples, screens, v, walk

# A e B com metas; o Televendas com META 1000 e CARTEIRA 10 na planilha Totais
TOTAIS = {"A": (3000, 30), "B": (1000, 10), TLV: (1000, 10), "T": (5000, 50)}


def tlv(cliente, forn, dia, valor):
    return v(cliente, forn, dia, valor, equipe=TLV)


def test_televendas_by_folder_with_its_own_goals():
    vendas = [tlv("c1", "1", 1, 100), tlv("c1", "3", 2, 50), tlv("c2", "2", 17, 200), tlv("c3", "77", 17, 10),
              v("c9", "1", 17, 5000)]  # venda da pasta A: não é do Televendas
    metas_tlv = {"A": (600, 6), "B": (400, 4)}
    t = compute_televendas(FORN, TOTAIS, vendas, metas_tlv=metas_tlv)
    rows = {r["pasta"]: r for r in t["regioes"]}
    assert [r["pasta"] for r in t["regioes"]] == [TLV, "A", "B"]
    assert t["estimada"] is False
    assert rows["A"]["fin"] == 50 and rows["B"]["fin"] == 12  # 300/600 e 50/400
    assert rows[TLV]["fin"] == 36  # tudo o que o TLV vendeu (até de fornecedor sem pasta): 360/1000
    assert rows["A"]["pos"] == 33 and rows["B"]["pos"] == 25  # c1 e c2 na A; c1 na B
    assert rows[TLV]["pos"] == 30  # c1, c2 e c3: o cliente conta uma vez só no Televendas
    # dia 17: meta do dia = meta do mês / 26 dias de venda
    assert rows["A"]["fin_dia"] == round(200 / (600 / 26) * 100)
    assert rows["A"]["pos_dia"] == round(1 / (6 / 26) * 100)  # c2 positivou pela 1ª vez no dia 17
    assert rows["B"]["pos_dia"] == 0
    # 3 dos 4 clientes do mês compraram pelo Televendas; 360 de 5360 do financeiro
    assert t["participacao"] == {"pos": 75, "fin": 7}


def test_estimated_goals_split_by_folder_weight():
    vendas = [tlv("c1", "1", 17, 300), tlv("c2", "3", 17, 100)]
    # sem a planilha do Televendas: META do TLV dividida pelas metas dos fornecedores (A 750, B 250)
    t = compute_televendas(FORN, TOTAIS, vendas, metas_forn={"1": 500, "2": 250, "3": 250})
    rows = {r["pasta"]: r for r in t["regioes"]}
    assert t["estimada"] is True
    assert rows["A"]["fin"] == 40 and rows["B"]["fin"] == 40  # 300/750 e 100/250
    # positivação: o TLV tem 10 de 50 da carteira da Polybalas (20%), então 20% da carteira de cada pasta
    assert rows["A"]["pos"] == 17 and rows["B"]["pos"] == 50  # 1 de 6 e 1 de 2
    # sem metas por fornecedor: pela META das pastas na planilha Totais (3000 e 1000)
    t = compute_televendas(FORN, TOTAIS, vendas)
    assert {r["pasta"]: r["fin"] for r in t["regioes"]} == {TLV: 40, "A": 40, "B": 40}


def test_no_tlv_row_means_no_screen():
    assert compute_televendas(FORN, {"A": (1000, 10)}, [tlv("c1", "1", 17, 1)]) is None


def test_sentences_use_only_percentages():
    vendas = [tlv("c1", "1", 1, 100), tlv("c2", "3", 17, 900), v("c3", "1", 17, 1000), v("c4", "3", 17, 100)]
    t = compute_televendas(FORN, TOTAIS, vendas, metas_tlv={"A": (600, 6), "B": (400, 4)})
    m = compute_metas(FORN, TOTAIS, vendas)
    frases = televendas_frases(t, paineis._comparativo(paineis.Snapshot(None, [], metas=m)))
    textos = [f["destaque"] + " " + f["texto"] for f in frases]
    assert textos[0].startswith("20% da meta de positivação do mês já feita pelo Televendas")
    assert any(x.startswith("B é a pasta onde o Televendas mais avança: 25%") for x in textos)
    assert any(x.startswith("A é a maior oportunidade do Televendas") for x in textos)
    assert any("1 em cada 2" in x for x in textos)  # 2 de 4 clientes
    assert any(x.startswith("1º lugar do Televendas") for x in textos)  # 20% contra A 3% e B 10%
    for f in frases:
        assert set(f) == {"destaque", "texto", "tier"}
        for number in ("900", "1000", "1100", "600", "400"):  # valores em reais nunca aparecem
            assert number not in f["texto"] and number not in f["destaque"]


def test_examples_reach_the_tv_with_percentages_only(db):
    assert not {"televendas", "televendas-comparativo", "televendas-frases"} & set(screens(db))
    put_examples(db)
    data = screens(db)
    assert {"televendas", "televendas-comparativo", "televendas-frases"} <= set(data)
    por_pasta = data["televendas"]["data"]
    assert [r["pasta"] for r in por_pasta["regioes"]] == [TLV] + list("ABCDEFG")
    assert por_pasta["estimada"] is True  # os exemplos não têm a planilha do Televendas
    comp = data["televendas-comparativo"]["data"]
    assert comp["equipes"][-1]["pasta"] == "T" and TLV in {e["pasta"] for e in comp["equipes"]}
    pos = [e["pos"] for e in comp["equipes"][:-1]]
    assert pos == sorted(pos, reverse=True)
    assert data["televendas-frases"]["data"]["frases"]
    allowed = {"pct", "esperado", "pos", "fin", "pos_dia", "fin_dia", "pos_ritmo", "fin_ritmo"}
    for sid in ("televendas", "televendas-comparativo", "televendas-frases"):
        for path, value in walk(data[sid]["data"]):
            key = path.rsplit(".", 1)[-1].removesuffix("[]")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                assert key in allowed and isinstance(value, int), path
    body = json.dumps(rotation(db, NOW))
    for secret in ("VENDEDOR", "CLIENTE", "SUPERVISOR", "FORNECEDOR", "PRODUTO 0", "31000"):
        assert secret not in body


def test_own_goals_sheet_is_read_when_present(db):
    folder = put_examples(db)
    (folder / "(BASE) - Metas Polybalas - Televendas.csv").write_text(
        "PASTA;META;CARTEIRA\n" + "".join(f"{p};10.000,00;50\n" for p in "ABCDEFG"), encoding="cp1252")
    data = screens(db)["televendas"]["data"]
    assert data["estimada"] is False
    snap = paineis.store_for(db).get()
    assert snap.status("metas_tlv").ok and snap.status("metas_tlv").rows == 7


def test_panels_page_explains_the_optional_sheet(db):
    from fastapi.testclient import TestClient
    from hub.access import create_pin
    from hub.people import add_person
    from hub.web.app import create_app
    from conftest import at

    kayo = add_person(db, at(7), None, "Kayo")
    create_pin(db, at(7), kayo.id, "1234", "1234")
    c = TestClient(create_app(db, clock=lambda: NOW), base_url="http://hub-sala:8800")
    c.post(f"/entrar/{kayo.id}", data={"pin": "1234"})
    html = c.get("/paineis").text
    assert "Metas do Televendas por pasta" in html and "estimadas pelo peso da pasta" in html
