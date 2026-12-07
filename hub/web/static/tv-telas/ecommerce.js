// Tela "E-commerces" (fase 30): por onde entrou o financeiro do mês e do dia (site, Reppos, Yalo, ION,
// Televendas e digitados), quanto o e-commerce pesa em cada pasta e a evolução do mês. Não há meta:
// as barras são a parte de cada canal no total. Só porcentagens.
(function () {
  "use strict";
  const { el } = HubTV;
  const { svg, textoPct, cabecalho, letraPasta } = HubPainel;
  const LOJAS = [["site", "Site"], ["reppos", "Reppos"], ["yalo", "Yalo"]];
  let ultimo = null;

  // barra simples de 0 a "escala"% na cor do canal (as outras telas pintam pela faixa da meta; aqui não há meta)
  function barraCanal(valor, canal, escala) {
    const trilho = el("div", "trilho");
    const cheio = el("div", "cheio canal-" + canal);
    cheio.style.width = Math.min(100, ((valor || 0) / escala) * 100) + "%";
    trilho.append(cheio);
    return trilho;
  }

  function celula(valor, canal, escala) {
    const c = el("div", "ecom-celula");
    c.append(barraCanal(valor, canal, escala), el("div", "pct", textoPct(valor)));
    return c;
  }

  function canais(caixa, dados) {
    caixa.replaceChildren();
    const linhas = [{ id: "ecom", nome: "E-commerces", fin: dados.ecom.fin, dia: dados.ecom.dia, cli: dados.ecom.cli }]
      .concat(dados.canais);
    for (const c of linhas) {
      const linha = el("div", "ecom-linha" + (c.id === "ecom" ? " ecom-soma" : "") + (c.ecom || c.id === "ecom" ? "" : " ecom-outro"));
      const nome = el("div", "ecom-nome");
      nome.append(el("i", "canal-" + c.id), document.createTextNode(c.nome));
      linha.append(nome, celula(c.fin, c.id, 100), celula(dados.is_workday ? c.dia : null, c.id, 100), celula(c.cli, c.id, 100));
      caixa.append(linha);
    }
  }

  // uma barra por pasta, empilhando site, Reppos e Yalo: a parte das vendas da pasta que veio de cada e-commerce.
  // Nem todo e-commerce atende todas as pastas (a Reppos e a Yalo, só algumas): a barra mostra só os que venderam lá
  function pastas(caixa, lista) {
    caixa.replaceChildren();
    const escala = Math.max(20, ...lista.map((p) => (p.fin || 0) + 8));
    for (const p of lista) {
      const linha = el("div", "linha-pasta ecom-pasta");
      linha.append(letraPasta(p.pasta));
      const trilho = el("div", "trilho ecom-pilha");
      for (const [k] of LOJAS) {
        if (!p[k]) continue;
        const parte = el("div", "cheio canal-" + k);
        parte.style.width = (p[k] / escala) * 100 + "%";
        trilho.append(parte);
      }
      // o site é o e-commerce que todas as pastas usam: é ele que compara as pastas de igual para igual
      const site = el("div", "ecom-site");
      site.append(el("i", "canal-site"), document.createTextNode("site " + textoPct(p.site)));
      linha.append(trilho, el("div", "pct", textoPct(p.fin)), site);
      caixa.append(linha);
    }
  }

  // colunas empilhadas por dia: quanto das vendas daquele dia entrou por cada e-commerce
  function evolucao(caixa, dias) {
    caixa.replaceChildren();
    const w = caixa.clientWidth, h = caixa.clientHeight;
    if (!w || !h) return;
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    const esq = 3.6 * rem, baixo = 2.2 * rem, topo = 2.2 * rem;
    const maximo = Math.max(10, ...dias.map((d) => d.total || 0)) * 1.15;
    const y = (v) => topo + (h - topo - baixo) * (1 - v / maximo);
    const passo = (w - esq) / dias.length;
    const g = svg("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}`, role: "img",
      "aria-label": "Parte das vendas de cada dia que entrou pelo site, pela Reppos e pela Yalo, em porcentagem" });
    const grade = maximo > 60 ? 20 : maximo > 30 ? 10 : 5;
    for (let v = grade; v < maximo; v += grade) {
      g.append(svg("line", { x1: esq, x2: w, y1: y(v), y2: y(v), class: "grade" }));
      g.append(svg("text", { x: esq - .6 * rem, y: y(v), class: "eixo", "text-anchor": "end", "dominant-baseline": "middle" }, v + "%"));
    }
    const largura = Math.max(2, passo * .6);
    const x = (i) => esq + passo * (i + .5);
    let ultimoDia = null;
    dias.forEach((d, i) => {
      let base = 0;
      for (const [k] of LOJAS) {
        const v = d[k] || 0;
        if (!v) continue;
        const y1 = y(base + v), y0 = y(base);
        // 2 px de folga entre as partes, para cada uma aparecer separada
        g.append(svg("rect", { x: x(i) - largura / 2, y: y1, width: largura, height: Math.max(0, y0 - y1 - 2), rx: 3,
          class: "ecom-dia canal-" + k }));
        base += v;
      }
      if (d.total !== null) ultimoDia = { cx: x(i), cy: y(d.total), d };
      g.append(svg("text", { x: x(i), y: h - .7 * rem, class: "eixo" + (d.util ? "" : " eixo-fds"), "text-anchor": "middle" }, String(d.dia)));
    });
    if (ultimoDia) {
      g.append(svg("text", { x: ultimoDia.cx, y: ultimoDia.cy - .6 * rem, class: "rotulo", "text-anchor": "middle" },
        textoPct(ultimoDia.d.total)));
    }
    caixa.append(g);
  }

  function legenda(sec) {
    const leg = sec.querySelector(".legenda");
    leg.replaceChildren();
    for (const [k, nome] of LOJAS) {
      const item = el("span", "legenda-item");
      item.append(el("i", "canal-" + k), document.createTextNode(nome));
      leg.append(item);
    }
  }

  HubTV.registrar("ecommerce", {
    desenhar(sec, dados) {
      ultimo = dados;
      cabecalho(sec, "E-commerces", dados, false);
      legenda(sec);
      canais(sec.querySelector(".ecom-canais"), dados);
      pastas(sec.querySelector(".ecom-pastas"), dados.pastas);
      evolucao(sec.querySelector(".grafico"), dados.evolucao);  // por último: mede o espaço que sobrou
    },
    aoMostrar(sec) {
      if (ultimo) evolucao(sec.querySelector(".grafico"), ultimo.evolucao);
    },
  });
})();
