// Telas de frases: "Televendas em destaque" (fase 29) e "E-commerce em destaque" (fase 30). Frases curtas,
// uma de cada vez, com fade (a TV nunca rola). As frases vêm prontas do servidor, só com porcentagens.
(function () {
  "use strict";
  const { el } = HubTV;
  const { cabecalho } = HubPainel;
  const FADE_MS = 450;

  function telaDeFrases(id, titulo) {
    let estado = { frases: [], atual: 0 };
    let secao = null;
    let segundos = 5;
    let ultimaTroca = Date.now();

    function desenharFrase() {
      const f = estado.frases[estado.atual];
      const caixa = secao.querySelector(".tlv-frase");
      caixa.replaceChildren();
      if (!f) return;
      caixa.className = "tlv-frase faixa-texto-" + f.tier;
      caixa.append(el("div", "tlv-destaque", f.destaque), el("p", "tlv-texto", f.texto));
      const pontos = secao.querySelector(".tlv-pontos");
      pontos.replaceChildren(...estado.frases.map((_, i) => el("i", i === estado.atual ? "ativo" : "")),
        el("span", "pagina", (estado.atual + 1) + "/" + estado.frases.length));
    }

    function trocar(direcao) {
      const caixa = secao.querySelector(".tlv-frase");
      caixa.classList.add("trocando");
      setTimeout(() => {
        estado.atual = (estado.atual + direcao + estado.frases.length) % estado.frases.length;
        desenharFrase();
        secao.querySelector(".tlv-frase").classList.remove("trocando");
      }, FADE_MS);
    }

    setInterval(() => {
      if (!secao || !secao.classList.contains("ativa") || estado.frases.length < 2 || HubTV.pausada()) return;
      if (Date.now() - ultimaTroca < segundos * 1000) return;
      ultimaTroca = Date.now();
      trocar(1);
    }, 500);

    HubTV.registrar(id, {
      desenhar(sec, dados, tudo) {
        secao = sec;
        cabecalho(sec, titulo, dados, false);
        sec.querySelector(".legenda").replaceChildren();  // aqui a cor vai no número; a legenda das faixas sobra
        const tela = (tudo && tudo.screens || []).find((s) => s.id === id);
        // as frases dividem o tempo da tela (nunca menos de 4 s cada)
        segundos = Math.max(4, Math.floor((tela ? tela.seconds : 20) / Math.max(1, dados.frases.length)));
        estado.frases = dados.frases;
        estado.atual = Math.min(estado.atual, dados.frases.length - 1);
        if (!sec.querySelector(".tlv-frase").classList.contains("trocando")) desenharFrase();
      },
      pagina(sec, direcao) {  // pausada: seta ↑ ↓ na TV; na exportação em PDF, cada frase vira uma folha
        ultimaTroca = Date.now();
        if (estado.frases.length < 2) return;
        estado.atual = (estado.atual + direcao + estado.frases.length) % estado.frases.length;
        desenharFrase();
      },
      aoMostrar() {
        estado.atual = 0;
        ultimaTroca = Date.now();
        if (secao) desenharFrase();
      },
    });
  }

  window.HubFrases = telaDeFrases;  // ecommerce-frases.js usa a mesma tela
  telaDeFrases("televendas-frases", "Televendas em destaque");
})();
