// Tela "Televendas × pastas" (fase 29): o Televendas lado a lado com as pastas e o total, do melhor para o pior em
// positivação do mês, e quanto da Polybalas passou por ele. Só porcentagens.
(function () {
  "use strict";
  const { el } = HubTV;
  const { svg, textoPct, cabecalho, barra, letraPasta } = HubPainel;

  function rotulo(p) { return p === "TLV" ? "TLV" : p === "T" ? "Total" : p; }

  function rosca(valor, titulo) {
    const caixa = el("div", "tlv-rosca");
    const r = 46, volta = 2 * Math.PI * r;
    const g = svg("svg", { viewBox: "0 0 120 120", role: "img", "aria-label": titulo + ": " + textoPct(valor) });
    g.append(svg("circle", { cx: 60, cy: 60, r, class: "rosca-fundo" }));
    g.append(svg("circle", { cx: 60, cy: 60, r, class: "rosca-cheia", transform: "rotate(-90 60 60)",
      "stroke-dasharray": `${volta * Math.min(100, valor || 0) / 100} ${volta}` }));
    g.append(svg("text", { x: 60, y: 60, class: "rosca-pct", "text-anchor": "middle", "dominant-baseline": "central" }, textoPct(valor)));
    caixa.append(g, el("p", "", titulo));
    return caixa;
  }

  function barrasEquipe(caixa, lista, campo, faixa, esperado) {
    caixa.replaceChildren();
    const escala = Math.max(120, ...lista.map((b) => (b[campo] || 0) + 10));
    for (const b of lista) {
      const linha = el("div", "linha-pasta" + (b.pasta === "T" ? " total-fim" : "") + (b.pasta === "TLV" ? " tlv-linha-destaque" : ""));
      linha.append(letraPasta(b.pasta, rotulo(b.pasta)));
      linha.append(barra(b[campo], b[faixa], escala, [{ valor: esperado, classe: "marca-esperado" }]));
      linha.append(el("div", "pct", textoPct(b[campo])));
      caixa.append(linha);
    }
  }

  HubTV.registrar("televendas-comparativo", {
    desenhar(sec, dados) {
      cabecalho(sec, "Televendas × pastas", dados, true);
      barrasEquipe(sec.querySelector('[data-serie="pos"]'), dados.equipes, "pos", "pos_tier", dados.esperado);
      barrasEquipe(sec.querySelector('[data-serie="fin"]'), dados.equipes, "fin", "fin_tier", dados.esperado);
      const roscas = sec.querySelector(".tlv-roscas");
      roscas.replaceChildren(
        rosca(dados.participacao.pos, "dos clientes positivados no mês compraram pelo Televendas"),
        rosca(dados.participacao.fin, "do financeiro do mês saiu pelo Televendas"));
    },
  });

})();
