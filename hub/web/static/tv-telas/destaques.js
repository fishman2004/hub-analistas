// Tela "Destaque do dia" (Hub com Chave API IA, modo demonstração): frases curtas sobre os números do dia,
// escritas pela IA a cada atualização das planilhas (ou frases prontas do Hub, sem chave).
// Só entra na rotação no modo demonstração e com os painéis carregados (o servidor decide).
(function () {
  "use strict";
  const { el } = HubTV;

  HubTV.registrar("destaques", {
    desenhar(sec, dados) {
      const topo = sec.querySelector(".painel-topo");
      topo.replaceChildren();
      const esq = el("div", "painel-titulo");
      esq.append(el("h1", "tela-titulo", "Destaque do dia"),
                 el("span", "painel-info", dados.mes + " · até " + dados.ate + " · atualizado às " + dados.atualizado));
      topo.append(esq, el("span", "destaque-fonte", dados.fonte === "ia" ? "✦ escrito pela IA" : "frases do Hub"));
      const area = sec.querySelector(".destaques");
      area.replaceChildren();
      dados.frases.slice(0, 6).forEach((frase, i) => {
        const item = el("div", "destaque");
        item.style.setProperty("--atraso", (i * 0.35) + "s");
        item.append(el("span", "destaque-num", String(i + 1)), el("p", "destaque-texto", frase));
        area.append(item);
      });
    },
  });
})();
