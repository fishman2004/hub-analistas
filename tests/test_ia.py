"""Hub com Chave API IA (modo demonstração): resumo só com %, frases locais, IA falsa, chave e páginas."""

import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from hub import demo, ia
from hub.db import Database
from hub.paineis import store_for
from hub.people import list_people
from hub.telas import rotation
from hub.web.app import create_app

NOW = datetime(2026, 12, 9, 10, 0)  # quarta-feira
BASE = "http://hub-sala:8899"


class FakeClient:
    """Faz o papel do cliente da API: guarda o que recebeu e devolve uma resposta pronta."""

    def __init__(self, fail: Exception | None = None):
        self.calls = []
        self.fail = fail
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise self.fail
        if "output_config" in kw and "format" in kw["output_config"]:
            text = json.dumps({"destaques": ["Frase da IA com 50%."], "analise": "Análise da IA.",
                               "boletins": [{"equipe": "Pasta A", "texto": "Bora, pasta A!"}]})
        else:
            text = "Resposta da IA."
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=500))


@pytest.fixture
def demo_db(tmp_path, monkeypatch):
    monkeypatch.setenv("HUB_DADOS", str(tmp_path))
    monkeypatch.setenv("HUB_DEMO", "1")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(ia, "_analysts", {})
    db = Database(tmp_path / "hub.db")
    db.init()
    assert demo.prepare(db, NOW)
    return db


def test_summary_has_only_percentages(demo_db):
    s = ia.summary(store_for(demo_db).get(wait=True))
    text = json.dumps(s, ensure_ascii=False)
    assert "CLIENTE" not in text and "VENDEDOR" not in text and "R$" not in text
    assert {e["equipe"] for e in s["equipes"]} >= {"Pasta A", "Televendas", "Total"}
    for e in s["equipes"]:
        assert all(v is None or isinstance(v, int) for k, v in e.items() if k != "equipe")


def test_without_key_uses_local_phrases(demo_db):
    a = ia.Analyst(demo_db, client_factory=lambda key: pytest.fail("não devia chamar a API"), background=False)
    result = a.get(NOW)
    assert result.fonte == "local" and "Sem chave" in result.aviso
    assert any("Televendas" in f for f in result.destaques)
    assert result.boletins and all(b["equipe"] != "Total" for b in result.boletins)
    text, source = a.answer("Como está o Televendas?")
    assert source == "local" and text.startswith("Televendas:")


def test_with_key_the_ai_writes_and_only_sends_the_summary(demo_db):
    ia.save_key("sk-ant-teste-123456789")
    fake = FakeClient()
    a = ia.Analyst(demo_db, client_factory=lambda key: fake, background=False)
    result = a.get(NOW)
    assert result.fonte == "ia" and result.destaques == ["Frase da IA com 50%."]
    assert fake.calls[0]["model"] == ia.MODEL
    sent = fake.calls[0]["messages"][0]["content"]
    assert "CLIENTE" not in sent and "VENDEDOR" not in sent
    assert a.get(NOW) is result and len(fake.calls) == 1  # mesma planilha: não chama de novo
    demo.advance(demo_db, NOW)  # planilha nova: refaz a análise sozinho
    a.get(NOW)
    assert len(fake.calls) == 2
    assert a.answer("Quem está melhor?") == ("Resposta da IA.", "ia")


def test_failure_falls_back_with_a_clear_message(demo_db):
    ia.save_key("sk-ant-teste-123456789")
    a = ia.Analyst(demo_db, client_factory=lambda key: FakeClient(fail=ia.IaError("A IA respondeu vazio.")),
                   background=False)
    result = a.get(NOW)
    assert result.fonte == "local" and result.aviso == "A IA respondeu vazio."
    text, source = a.answer("Como está a pasta C?")
    assert source == "local" and "Pasta C" in text and "vazio" in text


def test_key_is_saved_only_in_the_data_folder(demo_db, tmp_path):
    ia.save_key("  sk-ant-abc1234567890xyz  ")
    assert (tmp_path / ia.KEY_FILE).read_text(encoding="utf-8") == "sk-ant-abc1234567890xyz"
    assert ia.masked(ia.read_key()) == "sk-ant-abc…0xyz"
    ia.save_key("")
    assert ia.read_key() == "" and not (tmp_path / ia.KEY_FILE).exists()


def test_advance_and_reset(demo_db):
    first = demo.current_day(demo_db)
    assert first == date(2026, 12, 9)
    moved, _ = demo.advance(demo_db, NOW)
    assert moved and demo.current_day(demo_db) == date(2026, 12, 10)
    before = ia.summary(store_for(demo_db).get(wait=True))["esperado_ate_hoje"]
    demo.advance(demo_db, NOW)
    assert ia.summary(store_for(demo_db).get(wait=True))["esperado_ate_hoje"] > before
    demo.reset(demo_db, NOW)
    assert demo.current_day(demo_db) == first


def test_start_day_skips_sunday_and_early_month():
    assert demo.start_day(date(2026, 12, 13)) == date(2026, 12, 12)  # domingo -> sábado
    assert demo.start_day(date(2026, 12, 3)) == date(2026, 11, 20)  # começo do mês: mês passado


def test_tv_screen_only_in_demo(demo_db, monkeypatch):
    monkeypatch.setattr(ia, "_analysts", {})
    analyst = ia.analyst_for(demo_db)
    analyst.background = False
    ids = [s["id"] for s in rotation(demo_db, NOW)["screens"]]
    assert "destaques" in ids and "metas-mes" in ids  # a demonstração não usa o modo "Início de mês"
    monkeypatch.delenv("HUB_DEMO")
    assert "destaques" not in [s["id"] for s in rotation(demo_db, NOW)["screens"]]


def test_pages(demo_db, monkeypatch):
    ia.analyst_for(demo_db).background = False
    c = TestClient(create_app(demo_db, clock=lambda: NOW), base_url=BASE)
    ana = next(p for p in list_people(demo_db) if p.name == "Ana Souza")
    r = c.post(f"/entrar/{ana.id}", data={"pin": "1234"}, follow_redirects=False)
    assert r.status_code == 303
    page = c.get("/ia").text
    assert "Hub com Chave API IA" in page and "Distribuidora Exemplo" in page and 'href="/ia"' in page
    assert "Frases prontas do Hub" in page
    r = c.post("/ia/perguntar", data={"pergunta": "Como está o Televendas?"})
    assert r.status_code == 200 and "Televendas:" in r.text
    r = c.post("/ia/avancar")
    assert r.status_code == 200 and "Avancei para 10/12" in r.text
    monkeypatch.setattr(ia, "_client", lambda key: FakeClient(fail=ia.IaError("A chave foi recusada.")))
    r = c.post("/ia/chave", data={"chave": "sk-ant-errada-000000"})
    assert r.status_code == 422 and "A chave foi recusada." in r.text
    assert "sk-ant-errada-000000" not in r.text  # a chave inteira nunca volta para a página
    monkeypatch.delenv("HUB_DEMO")
    assert c.get("/ia").status_code == 404
    assert 'href="/ia"' not in c.get("/").text


def test_usage_counter(demo_db):
    ia.save_key("sk-ant-teste-123456789")
    a = ia.Analyst(demo_db, client_factory=lambda key: FakeClient(), background=False)
    a.get(NOW)
    a.answer("Quem está melhor?")
    failing = ia.Analyst(demo_db, client_factory=lambda key: FakeClient(fail=ia.IaError("x")), background=False)
    failing.answer("De novo?")
    u = ia.usage(demo_db, date.today())
    assert u["hoje"]["chamadas"] == 3 and u["hoje"]["falhas"] == 1
    assert u["hoje"]["entrada"] == 2000 and u["hoje"]["saida"] == 1000
    assert u["hoje"]["custo"] == pytest.approx(2000 / 1e6 * 4 + 1000 / 1e6 * 20)
    assert u["mes"]["chamadas"] == 3
    assert dict(u["dias"][0]["tipos"]) == {"Análises automáticas": 1, "Perguntas": 2}


def test_usage_only_in_admin_settings(demo_db, monkeypatch):
    ia.record_usage(demo_db, datetime.now(), "teste", 100, 50)
    c = TestClient(create_app(demo_db, clock=lambda: datetime.now()), base_url=BASE)
    people = {p.name: p for p in list_people(demo_db)}
    assert c.post("/entrar", data={"nome": "Carla Dias", "pin": "1234"}, follow_redirects=False).status_code == 303
    assert "Uso da Chave API IA" not in c.get("/ia").text
    assert c.get("/configuracoes").status_code == 403  # analista não abre Configurações
    c.post("/sair")
    assert c.post("/entrar", data={"nome": "Ana Souza", "pin": "1234"}, follow_redirects=False).status_code == 303
    page = c.get("/configuracoes").text
    assert "Uso da Chave API IA" in page and "Testes da chave: 1" in page
    monkeypatch.delenv("HUB_DEMO")
    assert "Uso da Chave API IA" not in c.get("/configuracoes").text
