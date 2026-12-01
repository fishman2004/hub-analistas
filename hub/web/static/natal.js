// Tema de Natal (fase 27), usado pelo app e pela TV. Tudo aqui é um extra: sem este script o Hub funciona igual.
// - visual: neve caindo atrás dos cartões (um <canvas> só, leve) e um varal de luzinhas no topo. As cores e
//   os enfeites ficam no CSS (natal-app.css e natal-tv.css), que só valem com a classe "natal" no <html>.
// - música de fundo: melodias de Natal de domínio público (Jingle Bells, Noite Feliz, We Wish You a Merry
//   Christmas, Deck the Halls) tocadas por um "sininho de caixinha de música" gerado aqui mesmo (Web Audio),
//   com um baixo suave e um pouco de eco. Nenhum arquivo de áudio, nada de internet.
// - sinos: o som dos avisos no Natal (guizos de trenó e um sino tocando o começo de Jingle Bells).
// Com "menos movimento" ligado no Windows, a neve não cai e as luzinhas não piscam.
(function () {
  "use strict";
  const raiz = document.documentElement;
  const calmo = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- visual ----------

  let neve = null;

  const DENSIDADE_NEVE = { pouca: 0.45, media: 1, muita: 1.8 };

  function criarNeve() {
    const tela = document.createElement("canvas");
    tela.className = "natal-neve";
    tela.setAttribute("aria-hidden", "true");
    document.body.prepend(tela);
    const ctx = tela.getContext("2d");
    let flocos = [];
    // a cor vem do CSS (--natal-neve): azulada no tema claro do app, branca no escuro e na TV
    const cor = getComputedStyle(document.body).getPropertyValue("--natal-neve").trim() || "#fff";
    let largura = 0;
    let altura = 0;
    function medir() {
      const escala = Math.min(window.devicePixelRatio || 1, 2);
      largura = window.innerWidth;
      altura = window.innerHeight;
      tela.width = largura * escala;
      tela.height = altura * escala;
      ctx.setTransform(escala, 0, 0, escala, 0, 0);
      const fator = DENSIDADE_NEVE[fundoCfg.neve] || 1;
      const quantos = Math.round(Math.min(140 * fator, (largura * altura) / 16000 * fator));
      flocos = Array.from({ length: quantos }, () => novo(true));
    }
    function novo(qualquerAltura) {
      const r = 1 + Math.random() * 2.6;
      return { x: Math.random() * largura, y: qualquerAltura ? Math.random() * altura : -5, r,
               vy: 0.25 + r * 0.22, fase: Math.random() * 6.28, a: 0.35 + Math.random() * 0.5 };
    }
    let ultimo = 0;
    let parado = false;
    function quadro(t) {
      if (parado) return;
      requestAnimationFrame(quadro);
      if (t - ultimo < 33) return;  // ~30 quadros por segundo: leve para o PC da sala
      if (raiz.classList.contains("natal-cena-lareira") && t - ultimo < 1000) return;  // escondida: quase parada
      const passo = Math.min((t - ultimo) / 33, 3);
      ultimo = t;
      ctx.clearRect(0, 0, largura, altura);
      for (const f of flocos) {
        f.y += f.vy * passo;
        f.fase += 0.012 * passo;
        f.x += Math.sin(f.fase) * 0.35 * passo;
        if (f.y > altura + 5) Object.assign(f, novo(false));
        ctx.globalAlpha = f.a;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, 6.2832);
        ctx.fillStyle = cor;
        ctx.fill();
      }
    }
    medir();
    window.addEventListener("resize", medir);
    if (calmo) quadro(1000);  // um quadro só: a neve fica parada
    else requestAnimationFrame(quadro);
    if (calmo) parado = true;
    return { tela, medir, parar() { parado = true; tela.remove(); window.removeEventListener("resize", medir); } };
  }

  function criarVaral() {
    const varal = document.createElement("div");
    varal.className = "natal-varal";
    varal.setAttribute("aria-hidden", "true");
    const cores = ["vermelha", "dourada", "verde", "azul"];
    for (let i = 0; i < 40; i++) {
      const luz = document.createElement("i");
      luz.className = "luz " + cores[i % cores.length];
      luz.style.setProperty("--i", i);
      varal.append(luz);
    }
    document.body.prepend(varal);
    return varal;
  }

  let varal = null;

  // ---------- lareira (fase 27, 1º/12) ----------
  // Uma lareira de tijolos (natal-lareira.svg) com o fogo desenhado num <canvas> no buraco dela e a luz quente
  // piscando no fundo da tela. Alterna com a neve pelo relógio (todos os PCs e a TV trocam juntos).
  // Configurações → Lareira e neve → Fogo: quantas labaredas, o tamanho, a força e quanto sobem
  const FOGO = { brando: { brasas: 42, raio: 0.85, brilho: 0.75, sobe: 0.85 },
                 medio: { brasas: 70, raio: 1, brilho: 1, sobe: 1 },
                 forte: { brasas: 100, raio: 1.15, brilho: 1.1, sobe: 1.2 } };

  function criarLareira() {
    const luz = document.createElement("div");
    luz.className = "natal-lareira-luz";
    luz.setAttribute("aria-hidden", "true");
    const caixa = document.createElement("div");
    caixa.className = "natal-lareira";
    caixa.setAttribute("aria-hidden", "true");
    const img = document.createElement("img");
    img.src = "/static/natal-lareira.svg";
    img.alt = "";
    const fogo = document.createElement("canvas");
    fogo.className = "natal-fogo";
    fogo.width = 228;
    fogo.height = 198;
    caixa.append(img, fogo);
    document.body.prepend(luz, caixa);
    const c = fogo.getContext("2d");
    const brasas = [];
    function nova() {
      const x = 50 + Math.random() * 128;
      const f = FOGO[fundoCfg.fogo] || FOGO.medio;
      return { x, y: 176 + Math.random() * 8, vx: (114 - x) * 0.004 + (Math.random() - 0.5) * 0.35,
               vy: -(1.1 + Math.random() * 1.4) * f.sobe, r: (16 + Math.random() * 14) * f.raio, vida: 1,
               gasto: 0.012 + Math.random() * 0.016 };
    }
    let ultimo = 0;
    let parado = false;
    function quadro(t) {
      if (parado) return;
      requestAnimationFrame(quadro);
      if (t - ultimo < 33) return;
      const passo = Math.min((t - ultimo) / 33, 3);
      ultimo = t;
      if (!raiz.classList.contains("natal-cena-lareira")) return;  // escondida: não gasta o PC
      desenhar(passo);
    }
    function desenhar(passo) {
      const f = FOGO[fundoCfg.fogo] || FOGO.medio;
      while (brasas.length < f.brasas) brasas.push(nova());
      if (brasas.length > f.brasas) brasas.length = f.brasas;
      c.globalCompositeOperation = "source-over";
      c.clearRect(0, 0, fogo.width, fogo.height);
      const base = c.createRadialGradient(114, 186, 4, 114, 186, 110);
      base.addColorStop(0, `rgba(255,170,60,${0.8 * f.brilho})`);
      base.addColorStop(1, "rgba(255,90,20,0)");
      c.fillStyle = base;
      c.fillRect(0, 0, fogo.width, fogo.height);
      c.globalCompositeOperation = "lighter";
      for (let i = brasas.length - 1; i >= 0; i--) {
        const b = brasas[i];
        b.x += b.vx * passo;
        b.y += b.vy * passo;
        b.vida -= b.gasto * passo;
        if (b.vida <= 0) { brasas[i] = nova(); continue; }
        const r = b.r * (0.35 + b.vida * 0.65);
        const g = c.createRadialGradient(b.x, b.y, 0, b.x, b.y, r);
        const matiz = 12 + b.vida * 38;  // amarelo embaixo, laranja e vermelho subindo
        g.addColorStop(0, `hsla(${matiz},100%,${55 + b.vida * 20}%,${0.9 * f.brilho * b.vida})`);
        g.addColorStop(1, `hsla(${matiz - 10},100%,40%,0)`);
        c.fillStyle = g;
        c.beginPath();
        c.arc(b.x, b.y, r, 0, 6.2832);
        c.fill();
      }
    }
    let feito = "";
    if (calmo) {  // "menos movimento": o fogo fica parado (um desenho só, feito quando a lareira aparece)
      setInterval(() => {
        if (feito === fundoCfg.fogo || !raiz.classList.contains("natal-cena-lareira")) return;
        for (let k = 0; k < 60; k++) desenhar(1);
        feito = fundoCfg.fogo;
      }, 1000);
    } else requestAnimationFrame(quadro);
    return { parar() { parado = true; luz.remove(); caixa.remove(); } };
  }

  let lareira = null;
  const FUNDO_PADRAO = { modo: "alterna", minutos: 3, tamanho: "media", fogo: "medio", posicao: "auto", luz: true,
                         estalos: false, paineis: true, neve: "media" };
  let fundoCfg = { ...FUNDO_PADRAO };
  let timerFundo = null;

  function aplicarFundo() {
    const { modo, minutos } = fundoCfg;
    const vez = Math.floor(Date.now() / (Math.max(1, minutos) * 60000)) % 2;
    const comLareira = modo === "lareira" || (modo === "alterna" && vez === 1);
    raiz.classList.toggle("natal-cena-lareira", raiz.classList.contains("natal") && comLareira);
    // o CSS usa estes para o tamanho e o lugar da lareira, a luz do fogo e os painéis da TV
    raiz.dataset.lareiraTamanho = fundoCfg.tamanho;
    raiz.dataset.lareiraPosicao = fundoCfg.posicao;
    raiz.dataset.lareiraLuz = fundoCfg.luz ? "1" : "0";
    raiz.dataset.lareiraPaineis = fundoCfg.paineis ? "1" : "0";
    estalar();
  }

  // muda o fundo: { modo: "alterna" | "neve" | "lareira", minutos, tamanho, fogo, posicao, luz, estalos, paineis, neve }
  function configurarFundo(cfg) {
    const nevaAntes = fundoCfg.neve;
    if (cfg) {
      fundoCfg = { ...FUNDO_PADRAO };
      for (const k of Object.keys(FUNDO_PADRAO)) if (cfg[k] !== undefined && cfg[k] !== null && cfg[k] !== "") fundoCfg[k] = cfg[k];
      fundoCfg.minutos = Number(fundoCfg.minutos) || 3;
    }
    if (neve && fundoCfg.neve !== nevaAntes) neve.medir();
    aplicarFundo();
    clearInterval(timerFundo);
    timerFundo = setInterval(aplicarFundo, 5000);
  }

  // Papai Noel no trenó (natal-papai-noel.svg, desenho próprio) passando de um lado para o outro.
  // Onde passa, de quanto em quanto tempo e em que altura vêm de Configurações → Papai Noel.
  let timerNoel = null;
  let aoPassar = null;
  let noelCfg = null;  // { minutos, altura, quem } ou null (não passa aqui)
  let vezDasRenas = Math.random() < 0.5;  // revezando: quem passa da próxima vez
  const ALTURAS = { topo: [6, 14], meio: [34, 44], baixo: [60, 70], sorteada: [10, 60] };

  // qual: "noel" ou "renas"; sem ele, segue Configurações → Papai Noel → Quem passa (revezando, por padrão)
  function papaiNoel(forcar, qual) {
    if (calmo || document.querySelector(".natal-papai-noel")) return;
    if (!forcar && !raiz.classList.contains("natal")) return;
    const quem = (noelCfg && noelCfg.quem) || "alterna";
    if (!qual) {
      qual = quem === "alterna" ? (vezDasRenas ? "renas" : "noel") : quem;
      if (quem === "alterna") vezDasRenas = !vezDasRenas;
    }
    const [de, ate] = ALTURAS[(noelCfg && noelCfg.altura) || "sorteada"] || ALTURAS.sorteada;
    const voo = document.createElement("div");
    voo.className = "natal-papai-noel" + (qual === "renas" ? " so-renas" : "");
    voo.setAttribute("aria-hidden", "true");
    voo.style.top = (de + Math.random() * (ate - de)) + "vh";
    voo.style.setProperty("--dur", (11 + Math.random() * 5).toFixed(1) + "s");
    const img = document.createElement("img");
    img.alt = "";
    if (qual === "renas") {
      const r = { ...RENAS_PADRAO, ...((noelCfg && noelCfg.renas) || {}) };
      const quantas = [1, 2, 3].includes(Number(r.quantas)) ? Number(r.quantas) : 3;
      voo.style.setProperty("--renas-fator", ((RECORTES[quantas].largura / 470) * (TAMANHO_RENAS[r.tamanho] || 1)).toFixed(3));
      voo.style.setProperty("--dur", ((11 + Math.random() * 5) * (VELOCIDADE_RENAS[r.velocidade] || 1)).toFixed(1) + "s");
      desenhoDasRenas(quantas, Boolean(r.nariz)).then((src) => { img.src = src; });
    } else img.src = "/static/natal-papai-noel.svg";
    voo.append(img);
    document.body.append(voo);
    voo.addEventListener("animationend", (e) => { if (e.target === voo) voo.remove(); });
    if (aoPassar) aoPassar();
  }

  // as renas sozinhas (Configurações → Papai Noel e renas → Renas): o desenho natal-renas.svg tem três; para
  // uma ou duas, recorta o desenho e traz o rastro de brilho junto; o nariz vermelho brilha na rena da frente
  const RENAS_PADRAO = { quantas: 3, velocidade: "normal", tamanho: "medias", nariz: false };
  const VELOCIDADE_RENAS = { devagar: 1.5, normal: 1, rapida: 0.65 };
  const TAMANHO_RENAS = { pequenas: 0.75, medias: 1, grandes: 1.35 };
  const RECORTES = { 3: { caixa: "0 0 470 190", largura: 470, rastro: null },
                     2: { caixa: "140 0 330 190", largura: 330, rastro: "translate(140 -48)" },
                     1: { caixa: "290 30 180 140", largura: 180, rastro: "translate(290 -14)" } };
  const desenhosRenas = {};
  let textoRenas = null;
  function desenhoDasRenas(quantas, nariz) {
    const chave = quantas + (nariz ? "n" : "");
    if (quantas === 3 && !nariz) return Promise.resolve("/static/natal-renas.svg");
    if (desenhosRenas[chave]) return desenhosRenas[chave];
    textoRenas = textoRenas || fetch("/static/natal-renas.svg").then((r) => r.text());
    desenhosRenas[chave] = textoRenas.then((texto) => {
      const svg = new DOMParser().parseFromString(texto, "image/svg+xml").documentElement;
      const renas = [...svg.children].filter((el) => el.tagName === "g" && !el.classList.contains("rastro"));
      renas.slice(0, 3 - quantas).forEach((el) => el.remove());
      const recorte = RECORTES[quantas];
      svg.setAttribute("viewBox", recorte.caixa);
      const rastro = svg.querySelector(".rastro");
      if (rastro && recorte.rastro) rastro.setAttribute("transform", recorte.rastro);
      if (nariz) {
        const frente = renas[renas.length - 1];
        const ns = "http://www.w3.org/2000/svg";
        const focinho = [...frente.querySelectorAll("circle")].find((c) => c.getAttribute("cx") === "122");
        if (focinho) {
          focinho.setAttribute("fill", "#ff2b2b");
          focinho.setAttribute("r", "4.6");
          const brilho = document.createElementNS(ns, "circle");
          for (const [k, v] of Object.entries({ cx: 122, cy: 10, r: 11, fill: "#ff5a3c", class: "nariz-brilho" })) brilho.setAttribute(k, v);
          frente.insertBefore(brilho, focinho);
          const estilo = svg.querySelector("style");
          if (estilo) estilo.textContent += ".nariz-brilho { animation: nariz 1s ease-in-out infinite alternate; transform-box: fill-box; transform-origin: center; }" +
            "@keyframes nariz { from { opacity: .25; transform: scale(.7); } to { opacity: .75; transform: scale(1.15); } }";
        }
      }
      return URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" }));
    }).catch(() => "/static/natal-renas.svg");
    return desenhosRenas[chave];
  }

  function agendarNoel(primeiro) {
    clearTimeout(timerNoel);
    if (!noelCfg || !raiz.classList.contains("natal")) return;
    const media = noelCfg.minutos * 60;
    const espera = primeiro !== undefined ? primeiro : media * (0.7 + Math.random() * 0.6);
    timerNoel = setTimeout(() => { papaiNoel(); agendarNoel(); }, espera * 1000);
  }

  // muda onde/quando o Papai Noel passa (a TV chama a cada busca; só reagenda se mudou)
  function configurarNoel(cfg) {
    const novo = cfg && cfg.minutos
      ? { minutos: Number(cfg.minutos), altura: cfg.altura || "sorteada", quem: cfg.quem || "alterna",
          renas: cfg.renas || null } : null;
    if (JSON.stringify(novo) === JSON.stringify(noelCfg)) return;
    const antes = noelCfg;
    noelCfg = novo;
    if (!novo) { clearTimeout(timerNoel); return; }
    if (!antes || antes.minutos !== novo.minutos || !raiz.classList.contains("natal")) agendarNoel(Math.min(20 + Math.random() * 30, novo.minutos * 60));
  }

  // opcoes.noel = { minutos, altura } (sem ela, o Papai Noel não passa); opcoes.aoPassar = o que fazer quando passa
  function vestir(ligado, opcoes) {
    raiz.classList.toggle("natal", ligado);
    if (ligado && !neve) {
      neve = criarNeve();
      lareira = criarLareira();
      varal = criarVaral();
      if (opcoes && opcoes.aoPassar) aoPassar = opcoes.aoPassar;
      noelCfg = null;
      configurarNoel(opcoes && opcoes.noel);
      configurarFundo(opcoes && opcoes.fundo);
    } else if (ligado && opcoes) {
      if ("noel" in opcoes) configurarNoel(opcoes.noel);
      if (opcoes.fundo) configurarFundo(opcoes.fundo);
    }
    if (!ligado && neve) {
      neve.parar(); neve = null; varal.remove(); varal = null;
      lareira.parar(); lareira = null;
      clearInterval(timerFundo);
      raiz.classList.remove("natal-cena-lareira");
      clearTimeout(timerNoel);
      noelCfg = null;
      for (const v of document.querySelectorAll(".natal-papai-noel")) v.remove();
    }
  }

  // ---------- som ----------

  let ctx = null;
  let saida = null;   // tudo passa por aqui
  let eco = null;     // reverberação gerada (ruído que some), para soar como numa sala
  let volMusica = null;

  function audio() {
    if (ctx) return ctx;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    ctx = new AC();
    saida = ctx.createDynamicsCompressor();
    saida.connect(ctx.destination);
    eco = ctx.createConvolver();
    const n = Math.floor(ctx.sampleRate * 2.2);
    const ir = ctx.createBuffer(2, n, ctx.sampleRate);
    for (let c = 0; c < 2; c++) {
      const d = ir.getChannelData(c);
      for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3.2);
    }
    eco.buffer = ir;
    const molhado = ctx.createGain();
    molhado.gain.value = 0.28;
    eco.connect(molhado).connect(saida);
    volMusica = ctx.createGain();
    volMusica.gain.value = 0;
    volMusica.connect(saida);
    volMusica.connect(eco);
    return ctx;
  }

  // o navegador só deixa tocar depois de um clique (a TV da sala abre com a permissão: ver hub/winsys.py)
  function desbloquear() {
    const c = audio();
    if (c && c.state === "suspended") c.resume().catch(() => {});
    return c;
  }

  const NOTAS = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
  function freq(nome, transpor) {
    const m = /^([A-G])(#|b)?(\d)$/.exec(nome);
    const midi = 12 * (Number(m[3]) + 1) + NOTAS[m[1]] + (m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0) + transpor;
    return 440 * Math.pow(2, (midi - 69) / 12);
  }

  // sininho de caixinha de música: a nota e dois harmônicos que somem rápido
  // a nota soa e some sozinha, mas é abafada logo depois da seguinte começar: sem isso, as notas compridas
  // ficavam tocando por baixo das próximas e embolavam
  function caixinha(destino, f, t, dur, forca) {
    const fim = t + Math.min(Math.max(0.5, dur + 0.25), 2.6);
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(0.22 * forca, t + 0.006);
    env.gain.exponentialRampToValueAtTime(0.03 * forca, Math.max(t + 0.3, fim - 0.12));
    env.gain.exponentialRampToValueAtTime(0.0005, fim);
    env.connect(destino);
    for (const [mult, g] of [[1, 1], [2, 0.28], [3, 0.07]]) {
      const o = ctx.createOscillator();
      const v = ctx.createGain();
      o.type = "sine";
      o.frequency.value = f * mult;
      v.gain.value = g;
      o.connect(v).connect(env);
      o.start(t);
      o.stop(fim + 0.02);
    }
  }

  function baixo(destino, f, t, forca) {
    const o = ctx.createOscillator();
    const filtro = ctx.createBiquadFilter();
    const env = ctx.createGain();
    o.type = "triangle";
    o.frequency.value = f;
    filtro.type = "lowpass";
    filtro.frequency.value = 600;
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(0.16 * forca, t + 0.02);
    env.gain.exponentialRampToValueAtTime(0.0008, t + 0.7);
    o.connect(filtro).connect(env).connect(destino);
    o.start(t);
    o.stop(t + 0.75);
  }

  // piano suave: ataque rápido, harmônicos que somem antes da nota e um filtro para ficar macio
  function piano(destino, f, t, dur, forca) {
    const fim = t + Math.min(Math.max(dur + 0.7, 1.4), 4.5);
    const filtro = ctx.createBiquadFilter();
    filtro.type = "lowpass";
    filtro.frequency.value = Math.min(4200, f * 5);
    filtro.Q.value = 0.3;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(0.15 * forca, t + 0.01);
    env.gain.exponentialRampToValueAtTime(0.05 * forca, t + 0.7);
    env.gain.exponentialRampToValueAtTime(0.0004, fim);
    filtro.connect(env).connect(destino);
    for (const [mult, g, cents] of [[1, 1, 0], [1, 0.5, 4], [2, 0.32, 0], [3, 0.12, 0], [4, 0.05, 0]]) {
      const o = ctx.createOscillator();
      const v = ctx.createGain();
      o.frequency.value = f * mult;
      o.detune.value = cents;
      v.gain.value = g * 0.6;
      o.connect(v).connect(filtro);
      o.start(t);
      o.stop(fim + 0.02);
    }
  }

  // "pad": um colchão de acorde que entra e sai devagar (ondas detunadas passando por um filtro escuro)
  function pad(destino, freqs, t, dur, escuro) {
    const filtro = ctx.createBiquadFilter();
    filtro.type = "lowpass";
    filtro.frequency.value = escuro ? 650 : 1000;
    const env = ctx.createGain();
    const sobe = Math.min(1.8, dur / 3);
    env.gain.setValueAtTime(0.0001, t);
    env.gain.linearRampToValueAtTime(0.038, t + sobe);
    env.gain.setValueAtTime(0.038, t + dur);
    env.gain.linearRampToValueAtTime(0.0001, t + dur + 2.2);
    filtro.connect(env).connect(destino);
    for (const f of freqs) {
      for (const cents of [-7, 7]) {
        const o = ctx.createOscillator();
        o.type = "sawtooth";
        o.frequency.value = f;
        o.detune.value = cents;
        const v = ctx.createGain();
        v.gain.value = 0.16 / freqs.length;
        o.connect(v).connect(filtro);
        o.start(t);
        o.stop(t + dur + 2.3);
      }
    }
  }

  const hz = (midi) => 440 * Math.pow(2, (midi - 69) / 12);

  let ruido = null;
  function bufferRuido() {
    if (ruido) return ruido;
    ruido = ctx.createBuffer(1, Math.floor(ctx.sampleRate * 0.25), ctx.sampleRate);
    const d = ruido.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    return ruido;
  }

  // guizo de trenó: um chiado agudo e brilhante bem curto
  function guizo(destino, t, forca, semMetal) {
    const s = ctx.createBufferSource();
    s.buffer = bufferRuido();
    const filtro = ctx.createBiquadFilter();
    filtro.type = "bandpass";
    filtro.frequency.value = 6500 + Math.random() * 2500;
    filtro.Q.value = 3;
    const env = ctx.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(0.5 * forca, t + 0.004);
    env.gain.exponentialRampToValueAtTime(0.0008, t + 0.12);
    s.connect(filtro).connect(env).connect(destino);
    s.start(t);
    s.stop(t + 0.15);
    if (!semMetal) for (const f of [4100, 5300, 7900]) {  // um pouco de metal por cima
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.frequency.value = f * (0.97 + Math.random() * 0.06);
      g.gain.setValueAtTime(0.05 * forca, t);
      g.gain.exponentialRampToValueAtTime(0.0005, t + 0.09);
      o.connect(g).connect(destino);
      o.start(t);
      o.stop(t + 0.1);
    }
  }

  // sino de mão: parciais fora da série harmônica, cada uma sumindo no seu tempo
  function sino(destino, f, t, forca) {
    const parciais = [[1, 1, 2.4], [2, 0.55, 1.5], [3.01, 0.3, 1], [4.17, 0.22, 0.7], [5.43, 0.14, 0.45], [6.8, 0.08, 0.3]];
    for (const [mult, g, decai] of parciais) {
      const o = ctx.createOscillator();
      const v = ctx.createGain();
      o.frequency.value = f * mult;
      v.gain.setValueAtTime(0.0001, t);
      v.gain.exponentialRampToValueAtTime(0.12 * g * forca, t + 0.003);
      v.gain.exponentialRampToValueAtTime(0.0005, t + decai);
      o.connect(v).connect(destino);
      o.start(t);
      o.stop(t + decai + 0.05);
    }
  }

  // ---------- músicas (domínio público) ----------
  // melodia: "nota:tempos" ("R" é pausa); baixo: a nota de cada compasso (tocada no 1º tempo e a quinta no meio)
  const MUSICAS = [
    { id: "jingle", nome: "Jingle Bells", bpm: 132, compasso: 4, transpor: 0, guizos: true,
      melodia: "E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1.5 D5:.5 E5:4 F5:1 F5:1 F5:1.5 F5:.5 F5:1 E5:1 E5:1 E5:.5 E5:.5 "
        + "E5:1 D5:1 D5:1 E5:1 D5:2 G5:2 E5:1 E5:1 E5:2 E5:1 E5:1 E5:2 E5:1 G5:1 C5:1.5 D5:.5 E5:4 "
        + "F5:1 F5:1 F5:1.5 F5:.5 F5:1 E5:1 E5:1 E5:.5 E5:.5 G5:1 G5:1 F5:1 D5:1 C5:4",
      baixo: "C C C C F C D G C C C C F C G C" },
    { id: "noite", nome: "Noite Feliz", bpm: 84, compasso: 3, transpor: -12,
      melodia: "G5:1.5 A5:.5 G5:1 E5:3 G5:1.5 A5:.5 G5:1 E5:3 D6:2 D6:1 B5:3 C6:2 C6:1 G5:3 "
        + "A5:2 A5:1 C6:1.5 B5:.5 A5:1 G5:1.5 A5:.5 G5:1 E5:3 A5:2 A5:1 C6:1.5 B5:.5 A5:1 G5:1.5 A5:.5 G5:1 E5:3 "
        + "D6:2 D6:1 F6:1.5 D6:.5 B5:1 C6:3 E6:3 C6:1 G5:1 E5:1 G5:1.5 F5:.5 D5:1 C5:6",
      baixo: "C C C C G G C C F F C C F F C C G G C C C G C C" },
    { id: "wewish", nome: "We Wish You a Merry Christmas", bpm: 150, compasso: 3, transpor: 12, repetir: 2,
      melodia: "R:2 G4:1 C5:1 C5:.5 D5:.5 C5:.5 B4:.5 A4:1 A4:1 A4:1 D5:1 D5:.5 E5:.5 D5:.5 C5:.5 B4:1 G4:1 G4:1 "
        + "E5:1 E5:.5 F5:.5 E5:.5 D5:.5 C5:1 A4:1 G4:.5 G4:.5 A4:1 D5:1 B4:1 C5:2 R:1",
      baixo: "- C F D G A F G C" },
    { id: "deck", nome: "Deck the Halls", bpm: 120, compasso: 4, transpor: 12,
      melodia: "G4:1.5 F4:.5 E4:1 D4:1 C4:1 D4:1 E4:1 C4:1 D4:.5 E4:.5 F4:.5 D4:.5 E4:1.5 D4:.5 C4:1 B3:1 C4:2 "
        + "G4:1.5 F4:.5 E4:1 D4:1 C4:1 D4:1 E4:1 C4:1 D4:.5 E4:.5 F4:.5 D4:.5 E4:1.5 D4:.5 C4:1 B3:1 C4:2 "
        + "D4:1.5 E4:.5 F4:1 D4:1 E4:1.5 F4:.5 G4:1 D4:1 E4:.5 F#4:.5 G4:1 A4:.5 B4:.5 C5:1 B4:1 A4:1 G4:2 "
        + "G4:1.5 F4:.5 E4:1 D4:1 C4:1 D4:1 E4:1 C4:1 A4:.5 A4:.5 A4:.5 A4:.5 G4:1.5 F4:.5 E4:1 D4:1 C4:2",
      baixo: "C C G C C C G C G C D G C C F C" },
  ];
  // versões em piano suave das clássicas, mais devagar e com os acordes por baixo
  MUSICAS.push(
    { ...MUSICAS[1], id: "noite-piano", nome: "Noite Feliz (piano suave)", bpm: 62, ganho: 1.9, instrumento: "piano", acordes: true },
    { ...MUSICAS[0], id: "jingle-piano", nome: "Jingle Bells (piano suave)", bpm: 96, ganho: 1.6, instrumento: "piano", acordes: true,
      guizos: false, transpor: -12 },
    // ambientes: [baixo, notas do acorde...] em números MIDI (60 = dó central)
    { id: "neve", nome: "Pianinho de neve (ambiente)", segundos: 6, ganho: 2.3, voltas: 4,
      acordes: [[36, 55, 64, 71], [33, 52, 60, 67], [29, 57, 60, 64], [31, 55, 59, 62]],
      escala: [72, 74, 76, 79, 81, 84] },
    { id: "lareira", nome: "Lareira (ambiente)", segundos: 7, ganho: 2.3, voltas: 3, escuro: true, arpejo: true,
      acordes: [[38, 54, 57, 61, 66], [35, 54, 57, 62, 66], [31, 54, 59, 62, 66], [33, 52, 57, 62, 67]],
      escala: [] },
    { id: "sinos", nome: "Sinos ao longe (ambiente)", segundos: 8, ganho: 2.6, voltas: 3, sinos: true, escuro: true, baixo: false,
      acordes: [[41, 57, 60, 64], [38, 57, 60, 65], [46, 57, 62, 65], [48, 55, 60, 64]],
      escala: [77, 79, 81, 84] },
  );
  const QUINTA = { C: "G", D: "A", E: "B", F: "C", G: "D", A: "E", B: "F#" };

  // agenda uma música inteira a partir do instante t, num volume próprio dela; devolve quando ela termina
  function agendar(m, destino, t) {
    const seg = 60 / m.bpm;
    let beat = 0;
    for (let r = 0; r < (m.repetir || 1); r++) {
      const inicio = beat;
      for (const item of m.melodia.split(/\s+/)) {
        const [nota, tempos] = item.split(":");
        const dur = Number(tempos);
        if (nota !== "R") {
          const forte = (beat - inicio) % m.compasso === 0 ? 1 : 0.8;
          (m.instrumento === "piano" ? piano : caixinha)(destino, freq(nota, m.transpor), t + beat * seg, dur * seg, forte);
        }
        beat += dur;
      }
      m.baixo.split(" ").forEach((raizNota, i) => {
        if (raizNota === "-") return;
        const b = inicio + i * m.compasso;
        if (m.acordes) {  // versão suave: o acorde do compasso num pad e o baixo só no primeiro tempo, de leve
          const r = Math.round(12 * Math.log2(freq(raizNota + "3", 0) / 440)) + 69;
          pad(destino, [hz(r), hz(r + 4), hz(r + 7), hz(r + 12)], t + b * seg, m.compasso * seg, true);
          piano(destino, hz(r - 12), t + b * seg, m.compasso * seg, 0.4);
          return;
        }
        baixo(destino, freq(raizNota + "3", 0), t + b * seg, 1);
        if (m.compasso === 4) baixo(destino, freq(QUINTA[raizNota] + "2", 0), t + (b + 2) * seg, 0.7);
        else for (const k of [1, 2]) baixo(destino, freq(QUINTA[raizNota] + "3", 0), t + (b + k) * seg, 0.45);
        if (m.guizos) for (let k = 0; k < m.compasso; k++) guizo(destino, t + (b + k + 0.5) * seg, 0.18);
      });
    }
    return t + beat * seg;
  }

  // faixas ambientes (composição do próprio Hub): acordes num pad, o baixo de leve e notas soltas por cima,
  // sorteadas dentro do acorde e da escala, então cada vez sai um pouco diferente
  function ambiente(m, destino, t) {
    const n = m.acordes.length;
    for (let volta = 0; volta < m.voltas; volta++) {
      m.acordes.forEach((acorde, i) => {
        const t0 = t + (volta * n + i) * m.segundos;
        pad(destino, acorde.slice(1).map(hz), t0, m.segundos, m.escuro);
        if (m.baixo !== false) piano(destino, hz(acorde[0]), t0, m.segundos, 0.5);
        const notas = acorde.slice(1).map((x) => x + 12).concat(m.escala);
        if (m.arpejo) {  // arpejo subindo e descendo, no compasso
          const passo = m.segundos / 8;
          const sobe = acorde.slice(1).map((x) => x + 12);
          const ordem = sobe.concat(sobe.slice(1, -1).reverse()).concat(sobe).slice(0, 8);
          ordem.forEach((x, k) => piano(destino, hz(x), t0 + k * passo, passo * 2, k === 0 ? 0.75 : 0.5));
          return;
        }
        const quantas = 3 + Math.floor(Math.random() * 3);
        let quando = 0.4 + Math.random() * 0.6;
        for (let k = 0; k < quantas && quando < m.segundos - 0.6; k++) {
          const nota = notas[Math.floor(Math.random() * notas.length)];
          if (m.sinos) sino(destino, hz(nota), t0 + quando, 0.9);
          else piano(destino, hz(nota), t0 + quando, 1.6, 0.6 + Math.random() * 0.3);
          quando += 0.7 + Math.random() * (m.segundos / quantas);
        }
      });
    }
    return t + n * m.voltas * m.segundos + 2;
  }

  const musica = { ligada: false, volume: 25, timer: null, atual: null, fila: [], seq: 0,
                   faixas: MUSICAS.map((m) => m.id), ordem: "aleatoria", intervalo: 5, tipo: "app", cedidoAte: 0 };

  function ganhoDoVolume(v) { return Math.pow(Math.max(0, Math.min(100, v)) / 100, 1.6) * 1.4; }

  function escolher() {
    const lista = MUSICAS.filter((m) => musica.faixas.includes(m.id));
    const faixas = lista.length ? lista : MUSICAS;
    if (musica.ordem === "lista") return faixas[musica.seq++ % faixas.length];
    if (!musica.fila.length) musica.fila = faixas.slice().sort(() => Math.random() - 0.5);
    return musica.fila.shift();
  }

  function soltar(g) {  // a música que estava tocando some em 0,2 s e sai do som
    if (!g) return;
    g.gain.setTargetAtTime(0, ctx.currentTime, 0.06);
    setTimeout(() => g.disconnect(), 500);
  }

  function proxima() {
    clearTimeout(musica.timer);
    if (!musica.ligada) return;
    soltar(musica.atual);
    const m = escolher();
    const g = ctx.createGain();
    g.gain.value = m.ganho || 1;  // as faixas suaves vêm mais baixas: cada uma acerta o seu volume
    g.connect(volMusica);
    musica.atual = g;
    musica.nome = m.nome;
    const fim = (m.acordes && !m.melodia ? ambiente : agendar)(m, g, ctx.currentTime + 0.3);
    // entre uma música e outra, o silêncio escolhido em Configurações
    musica.timer = setTimeout(proxima, (fim - ctx.currentTime + 1.5 + musica.intervalo) * 1000);
  }

  // ---------- uma aba por vez no mesmo PC ----------
  // Duas abas do Hub tocando (a TV e o app, ou a TV aberta duas vezes) embolam as músicas. As abas que tocam
  // avisam as outras a cada 2 s; quem recebe para. A TV dá a vez para o app ("Ouvir a música aqui") e volta
  // sozinha uns segundos depois que ele parar; entre duas iguais, fica a que começou por último.
  const ID = Math.random().toString(36).slice(2);
  let canal = null;
  try { canal = new BroadcastChannel("hub-natal-musica"); } catch (e) { /* navegador antigo: cada aba por si */ }
  let inicio = 0;
  if (canal) {
    canal.onmessage = (e) => {
      const d = e.data || {};
      if (d.id === ID || d.tipo === undefined) return;
      musica.cedidoAte = Date.now() + 6000;
      const outraMandaMais = d.tipo === "app" && musica.tipo === "tv";
      const outraEMaisNova = d.tipo === musica.tipo && d.inicio > inicio;
      if (musica.ligada && (outraMandaMais || outraEMaisNova)) pararMusica();
      if (!musica.ligada) musica.cedidoAte = Date.now() + 6000;
    };
    setInterval(() => { if (musica.ligada) canal.postMessage({ id: ID, tipo: musica.tipo, inicio }); }, 2000);
  }

  // opcoes: { tipo: "tv" | "app", faixas, ordem, intervalo }
  function tocarMusica(volume, opcoes) {
    if (opcoes) {
      if (opcoes.tipo) musica.tipo = opcoes.tipo;
      if (Array.isArray(opcoes.faixas) && opcoes.faixas.join() !== musica.faixas.join()) {
        musica.faixas = opcoes.faixas.slice();
        musica.fila = [];
      }
      if (opcoes.ordem) musica.ordem = opcoes.ordem;
      if (Number.isFinite(Number(opcoes.intervalo))) musica.intervalo = Number(opcoes.intervalo);
    }
    if (!musica.ligada && musica.tipo === "tv" && Date.now() < musica.cedidoAte) return false;  // outra aba deste PC toca
    const c = desbloquear();
    if (!c) return false;
    const novoVolume = volume !== undefined && volume !== musica.volume;
    if (volume !== undefined) musica.volume = volume;
    // só mexe no volume quando ele muda (a TV chama a cada 5 s; não pode desfazer a baixada dos sinos)
    if (!musica.ligada || novoVolume) volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume), c.currentTime, 0.4);
    if (!musica.ligada) {
      musica.ligada = true;
      inicio = Date.now();
      if (canal) canal.postMessage({ id: ID, tipo: musica.tipo, inicio });
      proxima();
    } else if (musica.atual && !musica.faixas.includes(MUSICAS.find((m) => m.nome === musica.nome)?.id)) {
      proxima();  // a faixa que estava tocando foi desmarcada: passa para uma das marcadas
    }
    return true;
  }

  function pararMusica() {
    if (!musica.ligada) return;
    musica.ligada = false;
    clearTimeout(musica.timer);
    soltar(musica.atual);
    musica.atual = null;
  }

  // o som dos avisos: guizos de trenó e um sino tocando "Jingle bells, jingle bells" (curto: só o começo)
  function sinos(opcoes) {
    const curto = Boolean(opcoes && opcoes.curto);
    const c = desbloquear();
    if (!c || c.state !== "running") return false;
    const t0 = c.currentTime + 0.05;
    const destino = ctx.createGain();
    destino.gain.value = curto ? 0.6 : 1;
    destino.connect(saida);
    destino.connect(eco);
    // a música baixa enquanto os sinos tocam
    if (musica.ligada) {
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume) * 0.15, t0, 0.08);
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume), t0 + (curto ? 1.5 : 4.5), 0.6);
    }
    for (let i = 0; i < (curto ? 6 : 12); i++) guizo(destino, t0 + i * 0.075 + (i % 2) * 0.02, 0.9);
    const seg = 60 / 190;
    const toque = curto ? "E6:1 E6:1 E6:2" : "E6:1 E6:1 E6:2 E6:1 E6:1 E6:2 E6:1 G6:1 C6:1.5 D6:.5 E6:4";
    let beat = 0;
    for (const item of toque.split(" ")) {
      const [nota, tempos] = item.split(":");
      sino(destino, freq(nota, -12), t0 + 0.55 + beat * seg, 1);
      beat += Number(tempos);
    }
    setTimeout(() => destino.disconnect(), (0.55 + beat * seg + 3) * 1000);
    return true;
  }

  // ---------- os outros sons dos avisos (Configurações → Som dos avisos) ----------

  function preparar(segundos) {
    const c = desbloquear();
    if (!c || c.state !== "running") return null;
    const t0 = c.currentTime + 0.05;
    const destino = ctx.createGain();
    destino.connect(saida);
    destino.connect(eco);
    if (musica.ligada) {  // a música baixa enquanto o aviso toca
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume) * 0.15, t0, 0.08);
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume), t0 + segundos, 0.6);
    }
    setTimeout(() => destino.disconnect(), (segundos + 5) * 1000);
    return { destino, t0 };
  }

  // sino grande: um "hum" grave e parciais de sino que demoram a sumir
  function sinoGrande(destino, f, t, forca) {
    const parciais = [[0.5, 0.5, 5], [1, 1, 4], [1.19, 0.45, 2.6], [1.5, 0.35, 2.2], [2, 0.4, 1.8], [2.5, 0.2, 1.2], [3, 0.15, 0.9], [4.2, 0.08, 0.6]];
    for (const [mult, g, decai] of parciais) {
      const o = ctx.createOscillator();
      const v = ctx.createGain();
      o.frequency.value = f * mult;
      v.gain.setValueAtTime(0.0001, t);
      v.gain.exponentialRampToValueAtTime(0.14 * g * forca, t + 0.004);
      v.gain.exponentialRampToValueAtTime(0.0004, t + decai);
      o.connect(v).connect(destino);
      o.start(t);
      o.stop(t + decai + 0.05);
    }
  }

  const AVISOS = {
    sinos: () => sinos(),
    igreja() {  // blém... blém... blém
      const p = preparar(6);
      if (!p) return false;
      [[0, "E4"], [1.6, "C4"], [3.2, "E4"]].forEach(([t, n]) => sinoGrande(p.destino, freq(n, 0), p.t0 + t, 1));
      return true;
    },
    carrilhao() {  // o toque dos relógios de torre (Westminster, 1793, domínio público)
      const p = preparar(6);
      if (!p) return false;
      "G4 E5 D5 C5 . G4 D5 E5 C5".split(" ").forEach((n, i) => { if (n !== ".") sino(p.destino, freq(n, 0), p.t0 + i * 0.55, 1.2); });
      return true;
    },
    caixinha() {
      const p = preparar(3);
      if (!p) return false;
      "C6 E6 G6 C7 G6 E6 C7".split(" ").forEach((n, i) => caixinha(p.destino, freq(n, 0), p.t0 + i * 0.16, 0.5, i === 6 ? 1.2 : 0.9));
      return true;
    },
    guizos() {
      const p = preparar(2.5);
      if (!p) return false;
      for (let i = 0; i < 26; i++) guizo(p.destino, p.t0 + i * 0.07 + (i % 2) * 0.025 + Math.floor(i / 6) * 0.12, 1);
      return true;
    },
  };

  // toca o som escolhido para os avisos; devolve false quando é o "de sempre" (o aviso.wav) ou não deu para tocar
  function tocarAviso(tipo) {
    return Boolean(AVISOS[tipo] && AVISOS[tipo]());
  }

  // guizos de trenó baixinhos, para quando o Papai Noel passa na TV com a música ligada
  // (opcional, em Configurações → Papai Noel): chegam devagar, passam e vão embora, no compasso, só o chiado do
  // guizo (sem as notas de metal, que desafinavam com a música), e a música abaixa um pouco enquanto isso
  function guizosDoTreno() {
    if (!ctx || ctx.state !== "running") return;
    const t0 = ctx.currentTime + 0.1;
    const dur = 6;
    const destino = ctx.createGain();
    destino.gain.setValueAtTime(0.0001, t0);
    destino.gain.exponentialRampToValueAtTime(0.12, t0 + dur * 0.45);
    destino.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    destino.connect(volMusica);
    for (let i = 0; i * 0.2 < dur; i++) guizo(destino, t0 + i * 0.2, i % 2 ? 0.6 : 1, true);
    if (musica.ligada) {
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume) * 0.6, t0, 0.5);
      volMusica.gain.setTargetAtTime(ganhoDoVolume(musica.volume), t0 + dur, 0.8);
    }
    setTimeout(() => destino.disconnect(), (dur + 1) * 1000);
  }

  // estalos da lenha (Configurações → Lareira e neve, desligado por padrão): só com a lareira aparecendo e a
  // música tocando; passam pelo volume da música, então baixam com os avisos e param junto com ela
  let timerEstalo = null;
  function podeEstalar() {
    return fundoCfg.estalos && raiz.classList.contains("natal-cena-lareira") && musica.ligada && ctx && ctx.state === "running";
  }
  function estalo(t, forca) {
    const s = ctx.createBufferSource();
    s.buffer = bufferRuido();
    const filtro = ctx.createBiquadFilter();
    filtro.type = "bandpass";
    filtro.frequency.value = 1400 + Math.random() * 2600;
    filtro.Q.value = 0.9;
    const env = ctx.createGain();
    const dura = 0.008 + Math.random() * 0.03;
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(forca, t + 0.0015);
    env.gain.exponentialRampToValueAtTime(0.0001, t + dura);
    s.connect(filtro).connect(env).connect(volMusica);
    s.start(t, Math.random() * 0.2);
    s.stop(t + dura + 0.02);
  }
  function estalar() {
    if (timerEstalo || !podeEstalar()) return;
    const proximo = () => {
      timerEstalo = null;
      if (!podeEstalar()) return;
      const t0 = ctx.currentTime + 0.05;
      const quantos = 1 + Math.floor(Math.random() * (Math.random() < 0.2 ? 6 : 3));
      for (let i = 0; i < quantos; i++) estalo(t0 + i * (0.03 + Math.random() * 0.12), 0.25 + Math.random() * 0.45);
      timerEstalo = setTimeout(proximo, 350 + Math.random() * 2200);
    };
    timerEstalo = setTimeout(proximo, 300);
  }

  window.HubNatal = {
    vestir,
    papaiNoel,
    configurarNoel,
    configurarFundo,
    guizosDoTreno,
    tocarAviso,
    desbloquear,
    sinos,
    musica: { tocar: tocarMusica, parar: pararMusica, proxima: () => proxima(),
              get ligada() { return musica.ligada; }, get nome() { return musica.nome; } },
  };

  // ---------- app ----------
  // A TV chama HubNatal pelo tv.js. No app, o tema vem ligado pelo servidor (classe "natal" no <html>) e cada
  // pessoa escolhe se quer os sons no próprio PC (desligados por padrão, salvos no navegador).
  document.addEventListener("DOMContentLoaded", () => {
    if (document.body.dataset.tv !== undefined) return;
    const CHAVE = "hub-natal-sons";
    const ligado = raiz.classList.contains("natal");
    const corpo = document.body.dataset;
    // o Papai Noel passa no app só se Configurações → Papai Noel deixar (o servidor manda no <body>)
    const json = (texto) => { try { return JSON.parse(texto); } catch (e) { return null; } };
    if (ligado) {
      vestir(true, { noel: corpo.noelMinutos ? { minutos: corpo.noelMinutos, altura: corpo.noelAltura, quem: corpo.noelQuem,
                                                 renas: json(corpo.noelRenas) } : null,
                     fundo: json(corpo.fundoCfg) || { modo: corpo.fundo, minutos: corpo.fundoMinutos } });
    }

    // Configurações: ouvir a música e os sinos aqui mesmo
    const ouvir = document.getElementById("natal-ouvir");
    const pular = document.getElementById("natal-pular");
    if (pular) pular.addEventListener("click", () => proxima());
    // Configurações → Lareira e neve: "Ver a lareira aqui" troca o fundo desta página, e mexer nas opções mostra
    // na hora como fica (só aqui; a TV e os outros PCs mudam depois de Salvar)
    const fundoVer = document.getElementById("fundo-ver");
    const fundoForm = document.getElementById("fundo-natal");
    if (fundoVer && fundoForm && ligado) {
      let vendo = null;  // null: segue o que está salvo; "lareira" ou "neve": a prévia desta página
      const doFormulario = () => {
        const dados = new FormData(fundoForm);
        const cfg = { modo: vendo || dados.get("fundo"), minutos: dados.get("minutos"), tamanho: dados.get("tamanho"),
                      fogo: dados.get("fogo"), posicao: dados.get("posicao"), neve: dados.get("neve"),
                      luz: dados.has("luz"), estalos: dados.has("estalos"), paineis: dados.has("paineis") };
        configurarFundo(cfg);
      };
      fundoVer.hidden = false;
      fundoVer.addEventListener("click", () => {
        vendo = raiz.classList.contains("natal-cena-lareira") ? "neve" : "lareira";
        doFormulario();
        fundoVer.textContent = vendo === "lareira" ? "Ver a neve aqui" : "Ver a lareira aqui";
      });
      fundoForm.addEventListener("change", (e) => { if (e.target.name !== "minutos") doFormulario(); });
    }
    const renasVer = document.getElementById("renas-ver");
    const renasForm = document.getElementById("renas");
    if (renasVer && renasForm) {
      renasVer.hidden = false;
      renasVer.addEventListener("click", () => {
        const dados = new FormData(renasForm);
        const guardada = noelCfg;
        noelCfg = { minutos: 60, altura: "meio", quem: "renas",
                    renas: { quantas: dados.get("quantas"), velocidade: dados.get("velocidade"),
                             tamanho: dados.get("tamanho"), nariz: dados.has("nariz") } };
        for (const v of document.querySelectorAll(".natal-papai-noel")) v.remove();
        papaiNoel(true, "renas");
        noelCfg = guardada;
      });
    }
    const noelVer = document.getElementById("noel-ver");
    if (noelVer) {
      noelVer.hidden = false;
      noelVer.addEventListener("click", () => {
        const marcada = document.querySelector('input[name="altura"]:checked');
        const quem = document.querySelector('input[name="quem"]:checked');
        const guardada = noelCfg;
        noelCfg = { minutos: 60, altura: marcada ? marcada.value : "sorteada", quem: quem ? quem.value : "alterna",
                    renas: guardada && guardada.renas };
        papaiNoel(true);
        noelCfg = guardada;
      });
    }
    const somOuvir = document.getElementById("som-ouvir");
    if (somOuvir) {
      somOuvir.hidden = false;
      somOuvir.addEventListener("click", () => {
        let tipo = document.getElementById("som").value;
        if (tipo === "auto") tipo = raiz.classList.contains("natal") ? "sinos" : "padrao";
        desbloquear();
        setTimeout(() => {
          if (!tocarAviso(tipo)) { try { new Audio("/static/aviso.wav").play().catch(() => {}); } catch (e) { /* sem som */ } }
        }, 60);
      });
    }
    if (ouvir) {
      ouvir.hidden = false;
      ouvir.addEventListener("click", () => {
        if (musica.ligada) { pararMusica(); ouvir.textContent = "▶ Ouvir a música aqui"; if (pular) pular.hidden = true; return; }
        const v = Number(document.getElementById("natal-volume").value);
        const faixas = [...document.querySelectorAll('input[name="faixas"]:checked')].map((i) => i.value);
        const ordem = document.querySelector('input[name="ordem"]:checked');
        if (tocarMusica(Number.isFinite(v) ? v : 25, { tipo: "app", faixas, ordem: ordem ? ordem.value : "aleatoria",
                                                       intervalo: document.getElementById("natal-intervalo").value })) {
          ouvir.textContent = "■ Parar a música";
          if (pular) pular.hidden = false;
        }
      });
    }

    const botao = document.getElementById("natal-som");
    if (!ligado || !botao) return;
    let sons = false;
    try { sons = localStorage.getItem(CHAVE) === "1"; } catch (e) { /* sem armazenamento: desligado */ }
    const mostrar = () => {
      botao.textContent = sons ? "🔔 Sons de Natal" : "🔕 Sons de Natal";
      botao.setAttribute("aria-pressed", String(sons));
      botao.title = sons ? "Desligar a música e os sinos neste PC" : "Ligar a música de Natal e os sinos neste PC";
    };
    mostrar();
    botao.hidden = false;
    botao.addEventListener("click", () => {
      sons = !sons;
      try { localStorage.setItem(CHAVE, sons ? "1" : "0"); } catch (e) { /* vale até recarregar */ }
      mostrar();
      if (sons) { tocarMusica(18); setTimeout(() => sinos({ curto: true }), 80); } else pararMusica();
    });
    if (!sons) return;
    // som ligado: o navegador só deixa tocar depois do primeiro clique ou tecla na página
    const comecar = () => {
      document.removeEventListener("pointerdown", comecar, true);
      document.removeEventListener("keydown", comecar, true);
      desbloquear();  // o primeiro clique libera o som da página
      if (!musica.ligada) tocarMusica(18);
    };
    tocarMusica(18);
    if (!ctx || ctx.state !== "running") {
      document.addEventListener("pointerdown", comecar, true);
      document.addEventListener("keydown", comecar, true);
    }
    // aviso de sucesso aparecendo (hub.js): um sininho curto
    if (document.querySelector(".sucesso")) {
      const tocar = () => sinos({ curto: true });
      if (ctx && ctx.state === "running") setTimeout(tocar, 150);
      else ctx && ctx.addEventListener("statechange", function uma() {
        if (ctx.state === "running") { ctx.removeEventListener("statechange", uma); setTimeout(tocar, 150); }
      });
    }
  });
})();
