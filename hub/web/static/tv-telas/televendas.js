// Tela "Televendas por pasta" (fase 29): o que o Televendas (TLV) vendeu dos fornecedores de cada pasta, contra a
// meta dele naquela pasta, em financeiro e positivação, no mês (cor = ritmo, com a marca do esperado) e no dia.
// Só porcentagens, como os outros painéis.
(function () {
  "use strict";
  const { el } = HubTV;
  const { textoPct, cabecalho, barra, letraPasta } = HubPainel;

  HubTV.registrar("televendas", {
    desenhar(sec, dados) {
      cabecalho(sec, "Televendas por pasta", dados, true);
      const caixa = sec.querySelector(".tlv-linhas");
      caixa.replaceChildren();
      const campos = [["fin", "fin_tier", true], ["fin_dia", "fin_dia_tier", false],
                      ["pos", "pos_tier", true], ["pos_dia", "pos_dia_tier", false]];
      // cada coluna com a própria escala: um dia de 300% não esmaga as outras barras
      const escalas = campos.map(([c, , mes]) => Math.max(mes ? 120 : 150, ...dados.regioes.map((r) => (r[c] || 0) + 10)));
      for (const r of dados.regioes) {
        const linha = el("div", "tlv-linha" + (r.pasta === "TLV" ? " total" : ""));
        linha.append(letraPasta(r.pasta, r.pasta === "TLV" ? "TLV" : r.pasta));
        campos.forEach(([c, faixa, mes], i) => {
          const lado = el("div", "tlv-celula" + (r[c] === null ? " sem-meta" : ""));
          lado.append(barra(r[c], r[faixa], escalas[i], mes ? [{ valor: dados.esperado, classe: "marca-esperado" }] : []));
          lado.append(el("div", "pct", textoPct(r[c])));
          linha.append(lado);
        });
        caixa.append(linha);
      }
      sec.querySelector(".tlv-nota").textContent =
        "TLV = tudo o que o Televendas vendeu. Cada pasta = o que ele vendeu dos fornecedores dela."
        + (dados.estimada ? " Metas por pasta estimadas pelo peso de cada pasta nas metas." : "");
    },
  });

})();
