"""Hub com Chave API IA (modo demonstração): frases sobre os números, análise automática e "Pergunte ao Hub".

Como funciona:
- O Hub calcula os painéis como sempre (paineis.py). Daqui sai para a IA só um RESUMO em porcentagens
  (pastas, Televendas, total, fornecedores por pasta e produtos foco): nunca nomes de clientes,
  vendedores ou valores em reais.
- A cada atualização das planilhas, a análise é refeita sozinha, numa linha separada: a TV nunca espera.
- Sem chave, ou se a chamada falhar, o Hub escreve frases prontas a partir dos mesmos números
  ("frases locais") e diz por que a IA não respondeu.
- Por enquanto isto só liga no modo demonstração (demo.bat, dados fictícios). Usar com dados reais
  depende de aprovação minha e do gestor.

A chave fica num arquivo do PC (chave-ia.txt na pasta de dados da demonstração) ou na variável
ANTHROPIC_API_KEY. Nunca no código, no repositório, na TV ou no celular.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .db import Database, get_setting, put_setting
from .paineis import MESES, TLV, TOTAL, store_for
from .paths import data_dir

log = logging.getLogger("hub.ia")

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.0, 20.0  # US$ por milhão de tokens (entrada, saída) do Claude Opus 5.5, tabela de nov/2026
SETTING_USAGE = "ia.uso"
USAGE_DAYS = 62  # guarda uns dois meses de contagem
KEY_FILE = "chave-ia.txt"
MAX_QUESTION = 300

SYSTEM = (
    "Você é o analista de vendas do Hub, o painel da sala dos analistas de uma distribuidora. "
    "Escreva em português do Brasil, frases curtas, diretas e positivas quando der, sem exagero. "
    "Use só os números do resumo, sempre em porcentagem; nunca invente valores em reais nem nomes. "
    "Pastas são equipes (A a G); TLV é o Televendas, que vende todos os fornecedores; T é o total da empresa. "
    "Financeiro é % da meta de vendas; positivação é % da carteira de clientes que já comprou no mês. "
    "'esperado' é quanto do mês já devia estar feito até o último dia com venda; comparar com ele diz o ritmo."
)


def is_demo() -> bool:
    return os.environ.get("HUB_DEMO") == "1"


# ---------- chave ----------

def key_path() -> Path:
    return data_dir() / KEY_FILE


def read_key() -> str:
    env = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if env:
        return env
    try:
        return key_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def save_key(key: str) -> None:
    key = key.strip()
    if key:
        key_path().write_text(key, encoding="utf-8")
    else:
        key_path().unlink(missing_ok=True)


def masked(key: str) -> str:
    return f"{key[:10]}…{key[-4:]}" if len(key) > 16 else ("definida" if key else "")


# ---------- resumo (só porcentagens) ----------

def _label(p: str) -> str:
    return {TOTAL: "Total", TLV: "Televendas"}.get(p, f"Pasta {p}")


def summary(snap) -> dict | None:
    """O que a IA recebe. Só porcentagens e nomes de pasta/produto foco (genéricos), nada de cliente."""
    if snap is None or snap.metas is None:
        return None
    m = snap.metas
    fin_mes = {c["pasta"]: c["pct"] for c in m["financeiro"]["mes"]}
    pos_mes = {c["pasta"]: c["pct"] for c in m["positivacao"]["mes"]}
    fin_dia = {c["pasta"]: c["pct"] for c in m["financeiro"]["dia"]}
    pos_dia = {c["pasta"]: c["pct"] for c in m["positivacao"]["dia"]}
    equipes = [{"equipe": _label(p), "financeiro_mes": fin_mes.get(p), "positivacao_mes": pos_mes.get(p),
                "financeiro_dia": fin_dia.get(p), "positivacao_dia": pos_dia.get(p)} for p in fin_mes]
    out = {"mes": f"{MESES[m['month'] - 1]} de {m['year']}", "ultimo_dia": m["last_day"].strftime("%d/%m"),
           "esperado_ate_hoje": m["expected"], "equipes": equipes}
    if snap.fornecedores:
        out["fornecedores_por_pasta"] = [{"pasta": _label(r["pasta"]), "mes": r["pct"], "dia": r["dia"]}
                                         for r in snap.fornecedores["pastas"]]
    if snap.focos:
        out["produtos_foco"] = [{"foco": r["nome"], "positivacao": r["pos"], "financeiro": r["fin"]}
                                for r in snap.focos["focos"]]
    return out


# ---------- frases locais (sem Chave API IA) ----------

def _rank(s: dict, key: str) -> list[dict]:
    rows = [e for e in s["equipes"] if e["equipe"] != "Total" and e.get(key) is not None]
    return sorted(rows, key=lambda e: -e[key])


def local_highlights(s: dict) -> list[str]:
    esperado = s["esperado_ate_hoje"]
    total = next((e for e in s["equipes"] if e["equipe"] == "Total"), None)
    out = []
    if total and total["financeiro_mes"] is not None:
        ritmo = "acima" if total["financeiro_mes"] >= esperado else "abaixo"
        out.append(f"A empresa já fez {total['financeiro_mes']}% da meta do mês, {ritmo} dos {esperado}% esperados até {s['ultimo_dia']}.")
    pos = _rank(s, "positivacao_mes")
    if pos:
        out.append(f"{pos[0]['equipe']} lidera a positivação: {pos[0]['positivacao_mes']}% da carteira já comprou no mês.")
    tlv = next((e for e in s["equipes"] if e["equipe"] == "Televendas"), None)
    if tlv and tlv["positivacao_mes"] is not None and pos:
        behind = sum(1 for e in pos if e["equipe"] != "Televendas" and e["positivacao_mes"] < tlv["positivacao_mes"])
        out.append(f"O Televendas está com {tlv['positivacao_mes']}% da positivação do mês, à frente de {behind} pasta(s).")
    fin_dia = _rank(s, "financeiro_dia")
    if fin_dia:
        out.append(f"Hoje, {fin_dia[0]['equipe']} é o destaque: {fin_dia[0]['financeiro_dia']}% da meta do dia.")
        low = fin_dia[-1]
        out.append(f"{low['equipe']} precisa de atenção hoje: {low['financeiro_dia']}% da meta do dia.")
    focos = [f for f in s.get("produtos_foco", []) if f["positivacao"] is not None]
    if focos:
        best = max(focos, key=lambda f: f["positivacao"])
        out.append(f"Produto foco em alta: {best['foco'].title()}, com {best['positivacao']}% da meta de positivação.")
    return out[:6]


def local_analysis(s: dict) -> str:
    fin = _rank(s, "financeiro_mes")
    esperado = s["esperado_ate_hoje"]
    if not fin:
        return "Sem números suficientes para analisar."
    acima = [e["equipe"] for e in fin if e["financeiro_mes"] >= esperado]
    abaixo = [e["equipe"] for e in fin if e["financeiro_mes"] < esperado]
    parts = [f"Até {s['ultimo_dia']} o esperado era {esperado}% do mês."]
    if acima:
        parts.append("No ritmo ou acima: " + ", ".join(acima) + ".")
    if abaixo:
        parts.append("Abaixo do ritmo: " + ", ".join(abaixo) + ".")
    parts.append(f"Maior avanço no financeiro: {fin[0]['equipe']} ({fin[0]['financeiro_mes']}%); "
                 f"menor: {fin[-1]['equipe']} ({fin[-1]['financeiro_mes']}%).")
    return " ".join(parts)


def local_bulletins(s: dict) -> list[dict]:
    esperado = s["esperado_ate_hoje"]
    out = []
    for e in s["equipes"]:
        if e["equipe"] == "Total" or e["financeiro_mes"] is None:
            continue
        ritmo = "no ritmo" if e["financeiro_mes"] >= esperado else f"abaixo do ritmo (esperado {esperado}%)"
        out.append({"equipe": e["equipe"], "texto":
                    f"Bom dia, equipe {e['equipe']}! No mês: {e['financeiro_mes']}% da meta, {ritmo}, e "
                    f"{e['positivacao_mes']}% da carteira positivada. No dia {s['ultimo_dia']}: {e['financeiro_dia']}% da meta do dia. Bora!"})
    return out


def local_answer(s: dict, question: str) -> str:
    q = question.lower()
    for e in s["equipes"]:
        names = [e["equipe"].lower()] + (["tlv", "televenda"] if e["equipe"] == "Televendas" else [])
        if e["equipe"].startswith("Pasta "):
            names.append("pasta " + e["equipe"][-1].lower())
        if any(n in q for n in names):
            return (f"{e['equipe']}: {e['financeiro_mes']}% da meta financeira do mês e {e['positivacao_mes']}% da "
                    f"positivação (esperado até agora: {s['esperado_ate_hoje']}%). No dia: {e['financeiro_dia']}% "
                    f"do financeiro e {e['positivacao_dia']}% da positivação.")
    if "foco" in q and s.get("produtos_foco"):
        return " ".join(f"{f['foco'].title()}: {f['positivacao']}% da positivação." for f in s["produtos_foco"])
    return ("Sem a IA ligada eu só respondo perguntas simples, como \"Como está o Televendas?\" ou "
            "\"Como está a pasta C?\". " + local_analysis(s))


# ---------- contador de uso (Configurações → IA, só administradores) ----------

_usage_lock = threading.Lock()


def record_usage(db: Database | None, when: datetime, kind: str, tokens_in: int = 0, tokens_out: int = 0,
                 failed: bool = False) -> None:
    """Soma uma chamada no contador do dia (na tabela settings, sem migração)."""
    if db is None:
        return
    with _usage_lock:
        raw = get_setting(db, SETTING_USAGE)
        data = json.loads(raw) if raw else {}
        day = data.setdefault(when.date().isoformat(), {})
        day["chamadas"] = day.get("chamadas", 0) + 1
        day["falhas"] = day.get("falhas", 0) + int(failed)
        day["entrada"] = day.get("entrada", 0) + tokens_in
        day["saida"] = day.get("saida", 0) + tokens_out
        day.setdefault("tipos", {})[kind] = day.get("tipos", {}).get(kind, 0) + 1
        day["ultima"] = when.strftime("%H:%M")
        data = dict(sorted(data.items())[-USAGE_DAYS:])
        with db.connect() as conn:
            put_setting(conn, SETTING_USAGE, json.dumps(data))


def cost(tokens_in: int, tokens_out: int) -> float:
    return tokens_in / 1e6 * PRICE_IN + tokens_out / 1e6 * PRICE_OUT


KIND_LABELS = {"analise": "Análises automáticas", "pergunta": "Perguntas", "teste": "Testes da chave"}


def usage(db: Database, today) -> dict:
    """O que a tela de Configurações mostra: hoje, o mês e os últimos dias com uso."""
    raw = get_setting(db, SETTING_USAGE)
    data = json.loads(raw) if raw else {}

    def total(days: list[dict]) -> dict:
        t = {k: sum(d.get(k, 0) for d in days) for k in ("chamadas", "falhas", "entrada", "saida")}
        t["custo"] = cost(t["entrada"], t["saida"])
        return t

    month = [d for k, d in data.items() if k[:7] == today.isoformat()[:7]]
    days = [{"dia": datetime.fromisoformat(k).strftime("%d/%m"), **d, "custo": cost(d.get("entrada", 0), d.get("saida", 0)),
             "tipos": [(KIND_LABELS.get(t, t), n) for t, n in d.get("tipos", {}).items()]}
            for k, d in sorted(data.items(), reverse=True)[:10]]
    return {"hoje": {**total([data.get(today.isoformat(), {})]), "ultima": data.get(today.isoformat(), {}).get("ultima", "")},
            "mes": total(month), "dias": days, "preco": (PRICE_IN, PRICE_OUT), "modelo": MODEL}


# ---------- chamada à API ----------

class IaError(Exception):
    pass


def _client(key: str):
    import anthropic

    return anthropic.Anthropic(api_key=key, max_retries=1, timeout=90)


def _explain(exc: Exception) -> str:
    try:
        import anthropic
    except ImportError:
        return "A biblioteca da API de IA não está instalada: rode o instalar.bat de novo."
    if isinstance(exc, anthropic.AuthenticationError):
        return "A chave foi recusada (vencida ou inválida). Confira a chave em Hub com Chave API IA."
    if isinstance(exc, anthropic.PermissionDeniedError):
        return "A chave não tem permissão para usar a API."
    if isinstance(exc, anthropic.RateLimitError):
        return "Limite de uso da chave atingido. Tente de novo em alguns minutos."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Sem conexão com a internet (ou o firewall bloqueou)."
    if isinstance(exc, anthropic.APIStatusError):
        return f"A API respondeu com erro {exc.status_code}."
    if isinstance(exc, IaError):
        return str(exc)
    return "Erro inesperado ao falar com a IA (detalhes no hub.log)."


def _ask(client, prompt: str, schema: dict | None = None, max_tokens: int = 4000, db: Database | None = None,
         kind: str = "analise") -> str:
    kwargs = {"output_config": {"effort": "low", **({"format": {"type": "json_schema", "schema": schema}} if schema else {})}}
    try:
        response = client.messages.create(model=MODEL, max_tokens=max_tokens, system=SYSTEM,
                                          messages=[{"role": "user", "content": prompt}], **kwargs)
    except Exception:
        record_usage(db, datetime.now(), kind, failed=True)
        raise
    used = getattr(response, "usage", None)
    record_usage(db, datetime.now(), kind, getattr(used, "input_tokens", 0) or 0, getattr(used, "output_tokens", 0) or 0)
    if response.stop_reason == "refusal":
        raise IaError("A IA não quis responder essa pergunta.")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise IaError("A IA respondeu vazio.")
    return text


ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "destaques": {"type": "array", "items": {"type": "string"}},
        "analise": {"type": "string"},
        "boletins": {"type": "array", "items": {
            "type": "object",
            "properties": {"equipe": {"type": "string"}, "texto": {"type": "string"}},
            "required": ["equipe", "texto"], "additionalProperties": False}},
    },
    "required": ["destaques", "analise", "boletins"],
    "additionalProperties": False,
}


def ai_analysis(client, s: dict, db: Database | None = None) -> dict:
    prompt = (
        "Resumo dos painéis de hoje (JSON):\n" + json.dumps(s, ensure_ascii=False) + "\n\n"
        "Escreva:\n"
        "- destaques: 5 frases de até 20 palavras para a TV da sala, cada uma com um número em %. "
        "Inclua uma sobre o Televendas comparado às pastas.\n"
        "- analise: 3 a 5 frases com o que mais chama atenção hoje e onde agir (ritmo do mês x esperado, dia, "
        "positivação, fornecedores, produtos foco).\n"
        "- boletins: um texto de WhatsApp por equipe (pastas e Televendas, sem o Total), até 50 palavras, "
        "tom de supervisor animando a equipe, com os % do mês e do dia."
    )
    data = json.loads(_ask(client, prompt, ANALYSIS_SCHEMA, db=db, kind="analise"))
    return {"destaques": [str(x) for x in data["destaques"]][:6], "analise": str(data["analise"]),
            "boletins": [{"equipe": str(b["equipe"]), "texto": str(b["texto"])} for b in data["boletins"]]}


def ai_answer(client, s: dict, question: str, db: Database | None = None) -> str:
    prompt = ("Resumo dos painéis (JSON):\n" + json.dumps(s, ensure_ascii=False) + "\n\nPergunta: " + question +
              "\n\nResponda em até 80 palavras, só com o que está no resumo. Se o resumo não tiver a resposta, diga o que falta.")
    return _ask(client, prompt, max_tokens=2000, db=db, kind="pergunta")


def test_key(key: str, db: Database | None = None) -> tuple[bool, str]:
    """Uma chamada mínima para ver se a chave funciona (custa uma fração de centavo)."""
    if not key:
        return False, "Nenhuma chave salva."
    try:
        _ask(_client(key), "Responda só: ok", max_tokens=200, db=db, kind="teste")
        return True, "A chave funcionou. A IA está ligada."
    except Exception as exc:
        log.warning("ia: teste da chave falhou: %s", type(exc).__name__)
        return False, _explain(exc)


# ---------- análise automática a cada atualização das planilhas ----------

@dataclass
class Analysis:
    summary: dict
    destaques: list[str]
    analise: str
    boletins: list[dict]
    fonte: str  # "ia" ou "local"
    quando: datetime
    aviso: str = ""
    perguntas: list[dict] = field(default_factory=list)


class Analyst:
    """Guarda a última análise. Quando o resumo muda (planilha nova, dia avançado), refaz numa linha separada."""

    def __init__(self, db: Database, client_factory=_client, background: bool = True) -> None:
        self.db = db
        self.client_factory = client_factory
        self.background = background
        self._lock = threading.Lock()
        self._current: Analysis | None = None
        self._signature: str | None = None
        self._running: str | None = None
        self._force = False

    def refresh(self) -> None:
        """Refaz mesmo sem planilha nova (por exemplo, depois de salvar a chave)."""
        self._force = True

    def get(self, now: datetime) -> Analysis | None:
        if not is_demo():
            return None
        s = summary(store_for(self.db).get())
        if s is None:
            return self._current
        signature = json.dumps(s, sort_keys=True)
        with self._lock:
            if signature == self._signature and not self._force:
                return self._current
            if self._running == signature and not self._force:
                return self._current
            self._force = False
            self._running = signature
        if self.background:
            threading.Thread(target=self._run, args=(s, signature, now), daemon=True, name="ia").start()
        else:
            self._run(s, signature, now)
        return self._current

    def _run(self, s: dict, signature: str, now: datetime) -> None:
        result = self.analyse(s, now)
        with self._lock:
            self._current, self._signature, self._running = result, signature, None

    def analyse(self, s: dict, now: datetime) -> Analysis:
        key = read_key()
        if key:
            try:
                data = ai_analysis(self.client_factory(key), s, self.db)
                return Analysis(s, data["destaques"], data["analise"], data["boletins"], "ia", now)
            except Exception as exc:
                log.warning("ia: análise caiu para as frases locais: %s", type(exc).__name__)
                aviso = _explain(exc)
        else:
            aviso = "Sem chave: frases prontas do Hub. Cole a chave em Hub com Chave API IA para a IA escrever."
        return Analysis(s, local_highlights(s), local_analysis(s), local_bulletins(s), "local", now, aviso)

    def answer(self, question: str) -> tuple[str, str]:
        """Responde uma pergunta. Devolve (texto, fonte)."""
        question = question.strip()[:MAX_QUESTION]
        s = summary(store_for(self.db).get(wait=True))
        if s is None:
            return "Os painéis ainda não têm dados para responder.", "local"
        key = read_key()
        if key:
            try:
                return ai_answer(self.client_factory(key), s, question, self.db), "ia"
            except Exception as exc:
                log.warning("ia: pergunta caiu para a resposta local: %s", type(exc).__name__)
                return local_answer(s, question) + f" ({_explain(exc)})", "local"
        return local_answer(s, question), "local"


_analysts: dict[str, Analyst] = {}
_analysts_lock = threading.Lock()


def analyst_for(db: Database) -> Analyst:
    with _analysts_lock:
        key = str(db.path.resolve())
        if key not in _analysts:
            _analysts[key] = Analyst(db)
        return _analysts[key]


def tv_destaques(db: Database, now: datetime) -> dict | None:
    """Tela "Destaque do dia" (só no modo demonstração)."""
    a = analyst_for(db).get(now)
    if a is None or not a.destaques:
        return None
    return {"frases": a.destaques, "fonte": a.fonte, "atualizado": f"{a.quando:%H:%M}",
            "mes": a.summary["mes"].capitalize(), "ate": a.summary["ultimo_dia"]}
