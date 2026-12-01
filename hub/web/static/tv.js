// TV da sala: busca o estado a cada 5 s e passa de uma tela para a outra sozinha (sem recarregar).
// Nunca rola. Se o servidor cair, mantém a última tela e avisa "sem atualização desde HH:MM".
// Todo texto vindo do servidor entra por textContent (nunca innerHTML).
//
// Telas são módulos: cada arquivo em static/tv-telas/ chama HubTV.registrar("id", { desenhar, aoMostrar })
// e tem um <section class="tela" data-tela="id"> em tv.html. O servidor diz quais entram na rotação
// e por quanto tempo (hub/telas.py). Uma tela nova não mexe nas outras.
//
// Aviso das rotinas (fase 7): o /api/tv manda as rotinas de hoje com o horário. Quando o horário
// chega, a TV toca o som uma vez e mostra uma faixa por cima de qualquer tela por ~20 s. As rotinas
// já tocadas ficam guardadas (na memória e no localStorage), para recarregar a página não tocar de novo.
//
// Pausa (fase 10): um clique ou a tecla Espaço pausa na tela atual (← → trocam de tela, ↑ ↓ passam as
// páginas do Quadro) e ela volta sozinha depois do tempo padrão. A pausa feita pelo app (página "TV da
// sala") chega no /api/tv e vence a local. Com ?tela=<id>&fixa=1, a aba é "a TV no meu PC": nasce
// pausada naquela tela, não obedece à pausa da sala, não toca aviso e não conta como a TV da sala.
//
// Modos (fase 14): o servidor já manda a rotação do modo que vale agora; a TV só mostra o nome do
// modo no topo (o Padrão não aparece) e não toca o som quando o aviso vem "mudo". Com ?modo=<id>, a
// aba é a pré-visualização de um modo no PC de alguém: passa as telas daquele modo, sem mexer na sala.
//
// Exportar em PDF (fase 15): na página /tv/exportar, o corpo tem a classe "exportar". A TV desenha uma
// vez, com os mesmos dados do /api/tv, numa folha de 1920x1080 fora da tela; cada tela (e cada página
// dela) é copiada como uma folha estática e a janela de impressão abre ("Salvar como PDF").
//
// Natal (fase 27): o /api/tv diz se o tema está ligado, se a música toca e o volume. A TV veste o tema
// (natal.js: neve, luzinhas, Papai Noel passando), mostra quantos dias faltam para o Natal e, só na TV da
// sala, toca a música; os avisos tocam sinos em vez do som de sempre. A tecla M liga e desliga a música
// nesta TV até recarregar a página. O PDF exportado sai sem o tema.
(function () {
  "use strict";
  const INTERVALO_MS = 5000;
  const DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
  const CLASSE_STATUS = { "Na sala": "st-sala", "Em reunião": "st-reuniao", "Pausa": "st-pausa", "Fora da empresa": "st-fora" };
  const CADEADO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a5 5 0 0 0-5 5v3H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8a2 2 0 0 0-2-2h-1V7a5 5 0 0 0-5-5zm-3 8V7a3 3 0 0 1 6 0v3z"/></svg>';
  const RELOGIO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2a8 8 0 1 1 0 16 8 8 0 0 1 0-16zm-1 3v5.4l4.3 2.6 1-1.7-3.3-2V7z"/></svg>';
  const SINO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 22a2.5 2.5 0 0 0 2.4-2h-4.8a2.5 2.5 0 0 0 2.4 2zm7-6V11a7 7 0 0 0-5.5-6.8V3.5a1.5 1.5 0 0 0-3 0v.7A7 7 0 0 0 5 11v5l-2 2v1h18v-1z"/></svg>';
  const AVISO_MS = 20000;  // quanto tempo a faixa do aviso fica na tela
  const ATRASO_MAX_MS = 10 * 60 * 1000;  // TV ligada depois disso: o aviso não toca atrasado
  const GUARDADOS = "hub.avisos.tocados";
  const modulos = {};
  let ultimaAtualizacao = null;
  let ultimoEstado = null;
  let rotacao = [{ id: "quadro", label: "Quadro", seconds: 30 }];
  let atual = "quadro";
  let inicioTela = Date.now();
  const PARAMS = new URLSearchParams(location.search);
  const ESPIAR = PARAMS.get("fixa") === "1";
  const PREVIA = /^\d+$/.test(PARAMS.get("modo") || "") ? PARAMS.get("modo") : null;
  const EXPORTAR = document.body.classList.contains("exportar");
  const NO_PC = ESPIAR || Boolean(PREVIA) || EXPORTAR;  // não é a TV da sala: não toca aviso nem obedece à pausa da sala
  let pedida = ESPIAR ? PARAMS.get("tela") : null;  // a tela que a aba "no meu PC" abre primeiro
  let pausaLocal = ESPIAR || EXPORTAR ? { ate: Infinity } : null;
  let pausaRemota = null;  // { tela, ate, iniciais, pagina }, do /api/tv
  let paginaRemota;  // contador de "página seguinte" pelo app; undefined até a primeira busca
  let minutosPausa = 15;

  // ---------- peças que as telas reaproveitam ----------

  function el(tag, cls, texto) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (texto !== undefined) e.textContent = texto;
    return e;
  }

  function dataCurta(iso) {  // "2026-10-20" -> "20/10"
    return iso.slice(8, 10) + "/" + iso.slice(5, 7);
  }

  function cartao(c) {
    const r = c.routine;  // rotina (fase 7): horário, prazo, pastas e espera; nunca vem em reservada
    const card = el("div", "cartao" + (c.reserved ? " reservada" : "") + (c.overdue ? " atrasada" : "") + (r ? " rotina" : ""));
    card.style.setProperty("--cor", c.color);
    const ini = el("div", "ini", c.initials);
    card.append(ini);
    for (const o of (r && r.others) || []) {  // rotina com vários responsáveis: as outras iniciais ao lado
      const outro = el("span", "ini-outro", o.initials);
      outro.style.setProperty("--cor", o.color);
      ini.append(outro);
    }
    const titulo = el("div", "titulo");
    if (c.reserved) titulo.innerHTML = CADEADO;  // só o ícone fixo; o texto entra abaixo por textContent
    titulo.append(document.createTextNode(c.title));
    card.append(titulo);
    const meta = el("div", "meta");
    if (r) {
      const atrasada = r.late && c.overdue;
      const hora = el("span", "rotina-hora" + (atrasada ? " atraso" : ""));
      hora.innerHTML = RELOGIO;
      hora.append(document.createTextNode(atrasada ? "atrasada · até " + r.deadline
        : "rotina " + r.time + (r.deadline ? " · até " + r.deadline : "")));
      meta.append(hora);
    }
    if (c.folder) meta.append(el("span", "", "Pasta " + (c.folder === "G" ? "G (Canal Farma)" : c.folder)));
    if (c.requested_by) meta.append(el("span", "", "Pedido por " + c.requested_by));
    // rotina de hoje: o prazo já está junto do horário; a data só aparece se ela ficou de outro dia
    if (c.overdue && !(r && r.late)) meta.append(el("span", "atraso", "atrasada · prazo " + dataCurta(c.due)));
    else if (c.due && !r) meta.append(el("span", "", "prazo " + dataCurta(c.due)));
    if (r && r.waiting.length) meta.append(el("span", "aguardando", "Aguardando: " + r.waiting.join(", ")));
    if (meta.childElementCount) card.append(meta);
    if (r && r.folders.length) {
      // uma letra por pasta: cheia (com a cor da pasta) quando já marcou, apagada quando falta
      const pastas = el("div", "pastas-rotina");
      for (const f of r.folders) {
        const chip = el("span", "pasta-chip" + (r.checked.includes(f) ? " marcada" : ""), f);
        chip.dataset.pasta = f;
        pastas.append(chip);
      }
      pastas.append(el("span", "pastas-conta", r.checked.length + "/" + r.folders.length));
      card.append(pastas);
    }
    return card;
  }

  const cabe = (caixa) => caixa.scrollHeight <= caixa.clientHeight;

  function paginar(caixa, cartoes) {
    // divide os cartões em páginas que cabem na caixa, medindo de verdade (as telas fora do ar
    // ficam invisíveis mas continuam ocupando espaço, então a medida vale para todas)
    const paginas = [];
    let i = 0;
    while (i < cartoes.length) {
      caixa.replaceChildren();
      const pagina = [];
      while (i < cartoes.length) {
        caixa.append(cartao(cartoes[i]));
        if (!cabe(caixa) && pagina.length) { caixa.lastChild.remove(); break; }
        pagina.push(cartoes[i]);
        i++;
      }
      paginas.push(pagina);
    }
    return paginas;
  }

  function encaixar(caixa, cartoes, vazio) {
    // acrescenta enquanto cabe; o que sobrar vira "+ N demandas"
    caixa.replaceChildren();
    if (!cartoes.length) { caixa.append(el("div", "vazio", vazio || "Nada aqui.")); return; }
    let mostrados = 0;
    for (const c of cartoes) {
      caixa.append(cartao(c));
      if (!cabe(caixa)) { caixa.lastChild.remove(); break; }
      mostrados++;
    }
    if (mostrados === cartoes.length) return;
    const mais = el("div", "mais");
    caixa.append(mais);
    while (true) {
      mais.textContent = "+ " + (cartoes.length - mostrados) + (cartoes.length - mostrados === 1 ? " demanda" : " demandas");
      if (cabe(caixa) || mostrados === 0) break;
      mais.previousSibling.remove();
      mostrados--;
    }
  }

  // ---------- partes fixas: relógio, presença, avisos ----------

  function relogio() {
    const agora = new Date();
    document.getElementById("data").textContent =
      DIAS[agora.getDay()] + ", " + String(agora.getDate()).padStart(2, "0") + "/" + String(agora.getMonth() + 1).padStart(2, "0");
    document.getElementById("hora").textContent =
      String(agora.getHours()).padStart(2, "0") + ":" + String(agora.getMinutes()).padStart(2, "0");
  }

  let presencaAntes = null;  // fase 21: quem muda de status pisca suavemente
  function desenharPresenca(pessoas) {
    const faixa = document.getElementById("presenca");
    faixa.replaceChildren();
    const agora = {};
    for (const p of pessoas) {
      // ausência marcada no calendário (fase 13): só "Ausente" e a data de volta, nunca o motivo
      const classe = p.ausente_ate ? "st-ausente" : CLASSE_STATUS[p.status] || "st-fora";
      const chave = p.initials + "|" + p.name;
      agora[chave] = classe;
      const mudou = presencaAntes && presencaAntes[chave] !== undefined && presencaAntes[chave] !== classe;
      const card = el("div", "pessoa " + classe + (mudou && !EXPORTAR ? " mudou" : ""));
      card.style.setProperty("--cor", p.color);
      card.append(el("div", "ini", p.initials), el("div", "nome", p.name));
      const st = el("div", "status");
      if (p.ausente_ate) st.append(el("b", "", "Ausente"), el("span", "", "até " + p.ausente_ate));
      else st.append(el("b", "", p.status), el("span", "", "desde " + p.since));
      card.append(st);
      faixa.append(card);
    }
    presencaAntes = agora;
  }

  function desenharModo(modo) {
    const selo = document.getElementById("modo");
    const mostrar = modo && (modo.previa || !modo.padrao);
    selo.hidden = !mostrar;
    if (mostrar) selo.textContent = (modo.previa ? "Pré-visualização · " : "") + modo.nome;
  }

  function avisoAtrasadas(n) {
    const aviso = document.getElementById("atrasadas");
    aviso.hidden = !n;
    aviso.textContent = n === 1 ? "1 demanda atrasada" : n + " demandas atrasadas";
  }

  function semConexao() {
    const aviso = document.getElementById("sem-conexao");
    const quando = ultimaAtualizacao
      ? String(ultimaAtualizacao.getHours()).padStart(2, "0") + ":" + String(ultimaAtualizacao.getMinutes()).padStart(2, "0")
      : "--:--";
    aviso.textContent = "Sem atualização desde " + quando;
    aviso.hidden = false;
  }

  // ---------- aviso sonoro das rotinas ----------

  let avisos = [];
  let desvio = 0;  // relógio do servidor menos o deste navegador (a TV pode estar em outro PC)
  let hoje = "";
  let timerAviso = null;
  const som = new Audio("/static/aviso.wav");
  const tocados = new Set(lerTocados());

  function lerTocados() {
    try { return JSON.parse(localStorage.getItem(GUARDADOS) || "[]"); } catch (e) { return []; }
  }

  function guardarTocados() {
    // a chave termina com a data ("rotina-5-2026-10-20"): guarda só as de hoje, para não crescer
    try { localStorage.setItem(GUARDADOS, JSON.stringify([...tocados].filter((k) => k.endsWith(hoje)))); } catch (e) { /* sem armazenamento: fica só na memória */ }
  }

  function mostrarAviso(lista) {
    const faixa = document.getElementById("aviso-rotina");
    faixa.replaceChildren();
    const icone = el("div", "aviso-icone");
    icone.innerHTML = SINO;
    const textos = el("div", "aviso-textos");
    textos.append(el("div", "aviso-rotulo", lista.length === 1 ? "Hora da rotina" : "Hora das rotinas"));
    for (const a of lista) {
      const linha = el("div", "aviso-linha");
      linha.append(el("b", "", a.time), document.createTextNode(" " + a.name));
      if (a.deadline) linha.append(el("span", "aviso-prazo", "até " + a.deadline));
      textos.append(linha);
    }
    faixa.append(icone, textos);
    faixa.hidden = false;
    clearTimeout(timerAviso);
    timerAviso = setTimeout(() => { faixa.hidden = true; }, AVISO_MS);
    if (lista.every((a) => a.mudo)) return;  // modo sem som (ex.: Reunião na sala): só a faixa
    // o som escolhido em Configurações (sinos no Natal, por padrão); "padrao" ou sem Web Audio: o aviso.wav
    if (somAviso !== "padrao" && window.HubNatal && window.HubNatal.tocarAviso(somAviso)) return;
    try {
      som.currentTime = 0;
      const tocando = som.play();
      // o navegador bloqueou o som: a faixa aparece igual, com a dica (ver o roteiro da fase 7)
      if (tocando) tocando.catch(() => textos.append(el("div", "aviso-mudo", "Som bloqueado pelo navegador: veja o roteiro da fase 7.")));
    } catch (e) { /* sem som: fica só a faixa */ }
  }

  function conferirAvisos() {
    if (NO_PC || !avisos.length) return;  // a TV aberta no PC de alguém não toca aviso
    const agora = Date.now() + desvio;
    const novos = [];
    let mudou = false;
    for (const a of avisos) {
      if (tocados.has(a.key)) continue;
      const quando = new Date(a.at).getTime();
      if (agora < quando) continue;
      tocados.add(a.key);
      mudou = true;
      if (agora - quando <= ATRASO_MAX_MS) novos.push(a);  // TV desligada no horário: não toca atrasado
    }
    if (mudou) guardarTocados();
    if (novos.length) mostrarAviso(novos);
  }

  // ---------- tema de Natal (fase 27) ----------

  let natalLigado = false;
  let somAviso = "padrao";
  let noelComSom = false;
  let noelPedido = null;  // o último "Passar agora na TV" visto
  let musicaPedida = false;
  let musicaMutada = false;  // tecla M nesta TV

  function textoNatal(faltam) {
    const [, mes, dia] = hoje.split("-").map(Number);
    if ((mes === 12 && dia > 25) || mes === 1) return "✨ Feliz Ano Novo!";
    if (faltam === 0) return "🎄 Feliz Natal!";
    if (faltam === 1) return "🎄 Amanhã é Natal!";
    return "🎄 Natal em " + faltam + " dias";
  }

  function natal(n) {
    if (!window.HubNatal || EXPORTAR) return;
    n = n || {};
    natalLigado = Boolean(n.ligado);
    noelComSom = Boolean(n.noel && n.noel.som);
    window.HubNatal.vestir(natalLigado, {
      noel: n.noel || null,  // quem passa, onde, de quanto em quanto tempo e em que altura: Configurações → Papai Noel
      fundo: n.fundo,  // neve e lareira alternando (pelo relógio), só a neve ou só a lareira
      // guizos só se ligados em Configurações → Papai Noel (padrão: ele passa em silêncio)
      aoPassar: () => { if (noelComSom && window.HubNatal.musica.ligada) window.HubNatal.guizosDoTreno(); },
    });
    document.body.classList.toggle("natal-preto", natalLigado && n.estilo === "preto");
    // "Passar agora na TV": passa quando o pedido muda (não na primeira busca, para recarregar não repetir)
    if (noelPedido !== null && n.noel_agora && n.noel_agora !== noelPedido && natalLigado && !NO_PC) window.HubNatal.papaiNoel();
    noelPedido = n.noel_agora || "";
    const contagem = document.getElementById("natal-contagem");
    contagem.hidden = !natalLigado;
    if (natalLigado) contagem.textContent = textoNatal(n.faltam);
    musicaPedida = natalLigado && Boolean(n.musica) && !NO_PC;  // a TV aberta no PC de alguém não toca
    if (musicaPedida && !musicaMutada) {
      window.HubNatal.musica.tocar(n.volume, { tipo: "tv", faixas: n.faixas, ordem: n.ordem, intervalo: n.intervalo });
    }
    else window.HubNatal.musica.parar();
  }

  function alternarMusica() {
    musicaMutada = !musicaMutada;
    if (musicaPedida && !musicaMutada) window.HubNatal.musica.tocar();
    else if (window.HubNatal) window.HubNatal.musica.parar();
  }

  // ---------- rotação ----------

  function secao(id) {
    return document.querySelector('.tela[data-tela="' + id + '"]');
  }

  function desenharIndicador() {
    const caixa = document.getElementById("rotacao");
    caixa.replaceChildren();
    if (rotacao.length < 2) return;  // uma tela só: nada a indicar
    for (const t of rotacao) {
      const item = el("div", "rot-item" + (t.id === atual ? " ativa" : ""));
      item.append(el("span", "rot-nome", t.label));
      const barra = el("span", "rot-barra");
      barra.append(el("span", "rot-progresso"));
      item.append(barra);
      caixa.append(item);
    }
  }

  // fase 21: a tela que entra traz os itens em cascata, as barras crescendo do zero e as porcentagens contando
  const LISTAS = ".cartoes, .prazos, .agenda, .prio-itens, .cartoes-pasta, .barras-pasta, .focos, .envios";
  const calmo = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let timerEntrada = null;

  function contarPct(sec) {
    for (const e of sec.querySelectorAll("*")) {
      if (e.childElementCount || !/^\d{1,3}%$/.test(e.textContent.trim())) continue;
      const alvo = parseInt(e.textContent, 10);
      const t0 = performance.now();
      const passo = (t) => {
        const p = Math.min(1, (t - t0) / 1100);
        e.textContent = Math.round(alvo * (1 - Math.pow(1 - p, 3))) + "%";
        if (p < 1) requestAnimationFrame(passo);
      };
      requestAnimationFrame(passo);
    }
  }

  function entrar(sec) {
    if (EXPORTAR || calmo || !sec) return;
    for (const s of document.querySelectorAll(".tela.entrando")) s.classList.remove("entrando");
    for (const lista of sec.querySelectorAll(LISTAS)) [...lista.children].forEach((c, i) => c.style.setProperty("--i", Math.min(i, 14)));
    void sec.offsetWidth;
    sec.classList.add("entrando");
    contarPct(sec);
    clearTimeout(timerEntrada);
    timerEntrada = setTimeout(() => sec.classList.remove("entrando"), 2600);
  }

  function mostrar(id) {
    atual = id;
    inicioTela = Date.now();
    for (const s of document.querySelectorAll(".tela")) s.classList.toggle("ativa", s.dataset.tela === id);
    const m = modulos[id];
    if (m && m.aoMostrar) m.aoMostrar(secao(id));
    entrar(secao(id));
    desenharIndicador();
  }

  // ---------- pausa ----------

  const remota = () => !NO_PC && pausaRemota;
  const pausada = () => Boolean(remota() || pausaLocal);
  const horaCurta = (d) => String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");

  function desenharPausa() {
    const selo = document.getElementById("pausa");
    selo.hidden = !pausada();
    document.getElementById("rotacao").hidden = pausada();  // o selo fica no lugar do indicador da rotação
    if (ESPIAR) selo.textContent = "⏸ No seu PC · ← → trocam a tela";
    else if (pausaRemota) selo.textContent = "⏸ Pausada" + (pausaRemota.iniciais ? " por " + pausaRemota.iniciais : "")
      + " · volta às " + pausaRemota.ate.slice(11, 16);
    else if (pausaLocal) selo.textContent = "⏸ Pausada · volta às " + horaCurta(new Date(pausaLocal.ate));
  }

  function alternarPausa() {
    if (ESPIAR) return;  // a aba no meu PC fica sempre parada
    if (remota()) {  // pausa do app vence: quem retoma é o app (ou o prazo)
      const selo = document.getElementById("pausa");
      selo.classList.remove("piscar"); void selo.offsetWidth; selo.classList.add("piscar");
      return;
    }
    pausaLocal = pausaLocal ? null : { ate: Date.now() + minutosPausa * 60000 };
    if (!pausaLocal) inicioTela = Date.now();  // volta à rotação com o tempo cheio da tela
    desenharPausa();
  }

  function trocarTela(direcao) {
    if (remota() || rotacao.length < 2) return;
    if (!pausaLocal) pausaLocal = { ate: Date.now() + minutosPausa * 60000 };
    const i = rotacao.findIndex((t) => t.id === atual);
    mostrar(rotacao[(i + direcao + rotacao.length) % rotacao.length].id);
    desenharPausa();
  }

  function trocarPagina(direcao) {
    const m = modulos[atual];
    if (m && m.pagina) m.pagina(secao(atual), direcao);
  }

  function passo() {
    if (pausaLocal && pausaLocal.ate <= Date.now()) {  // o prazo da pausa passou: volta sozinha
      pausaLocal = null;
      inicioTela = Date.now();
      desenharPausa();
    }
    if (pedida && rotacao.some((t) => t.id === pedida)) { mostrar(pedida); pedida = null; return; }
    if (remota()) {
      // pausada pelo app: fica na tela pedida (ou na primeira, se ela saiu da rotação)
      const alvo = rotacao.some((t) => t.id === pausaRemota.tela) ? pausaRemota.tela : rotacao[0].id;
      if (alvo !== atual) mostrar(alvo);
      return;
    }
    const tela = rotacao.find((t) => t.id === atual);
    if (!tela) { mostrar(rotacao[0].id); return; }  // a tela atual saiu da rotação
    if (pausaLocal) return;  // parada: nem troca de tela nem anda a barra
    const passou = Date.now() - inicioTela;
    if (passou >= tela.seconds * 1000 && rotacao.length > 1) {
      const i = rotacao.findIndex((t) => t.id === atual);
      mostrar(rotacao[(i + 1) % rotacao.length].id);
      return;
    }
    const progresso = document.querySelector(".rot-item.ativa .rot-progresso");
    if (progresso) progresso.style.width = Math.min(100, (passou / (tela.seconds * 1000)) * 100) + "%";
  }

  function desenharTelas(dados) {
    const telas = (dados.screens || []).filter((t) => modulos[t.id] && secao(t.id));
    for (const t of telas) modulos[t.id].desenhar(secao(t.id), t.data, dados);
    const antes = rotacao.map((t) => t.id).join();
    rotacao = telas.length ? telas : [{ id: "quadro", label: "Quadro", seconds: 30 }];
    if (rotacao.map((t) => t.id).join() !== antes) desenharIndicador();
  }

  async function atualizar() {
    relogio();
    try {
      // servidor travado (aceita a conexão mas não responde) também conta como "sem atualização"
      // conta qual tela está aparecendo, para a página "TV da sala" do app saber
      const url = "/api/tv?tela=" + encodeURIComponent(atual) + "&pausada=" + (pausada() ? 1 : 0) + (NO_PC ? "&espiar=1" : "") + (PREVIA ? "&modo=" + PREVIA : "");
      const r = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(4000) });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const dados = await r.json();
      ultimaAtualizacao = new Date();
      document.getElementById("sem-conexao").hidden = true;
      ultimoEstado = dados;
      desvio = new Date(dados.now).getTime() - Date.now();
      hoje = dados.now.slice(0, 10);
      avisos = dados.avisos || [];
      minutosPausa = dados.pausa_minutos || 15;
      const antes = pausaRemota;
      pausaRemota = dados.pausa || null;
      if (antes && !pausaRemota) inicioTela = Date.now();  // o app retomou: a tela começa com o tempo cheio
      const pagina = pausaRemota && pausaRemota.tela === "quadro" ? pausaRemota.pagina : 0;
      if (paginaRemota !== undefined && pagina > paginaRemota && remota()) trocarPagina(1);
      paginaRemota = pagina;
      desenharPausa();
      desenharModo(dados.modo);
      somAviso = dados.som_aviso || "padrao";
      natal(dados.natal);
      conferirAvisos();
      desenharPresenca(dados.people);
      avisoAtrasadas(dados.overdue || 0);
      desenharTelas(dados);
    } catch (e) {
      semConexao();  // mantém a última tela (e a rotação continua com o último estado)
    }
  }

  // ---------- exportar em PDF (fase 15) ----------

  const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));

  function paginasDe(sec) {  // "2/3" no título de uma coluna ou tela: quantas páginas ela tem
    let n = 1;
    for (const e of sec.querySelectorAll(".pagina")) {
      const m = /\/(\d+)/.exec(e.textContent);
      if (m) n = Math.max(n, Number(m[1]));
    }
    return n;
  }

  function retrato(rotulo, pagina, total) {
    // copia a folha desenhada como está: elementos estáticos, sem id, com o nome da tela no topo e o rodapé
    const copia = document.getElementById("ao-vivo").cloneNode(true);
    copia.removeAttribute("id");
    for (const e of copia.querySelectorAll("[id]")) e.removeAttribute("id");
    for (const e of copia.querySelectorAll(".sem-conexao, .aviso-rotina, .selo-pausa, .selo-modo")) e.remove();
    const rot = copia.querySelector(".rotacao");
    rot.hidden = false;
    rot.replaceChildren(el("div", "rot-titulo", rotulo));
    const corpo = document.body.dataset;
    copia.append(el("div", "folha-rodape", corpo.rodape.replace("{tela}", rotulo)
      + (total > 1 ? " · página " + (pagina + 1) + " de " + total : "")));
    return copia;
  }

  async function exportar() {
    const aviso = document.getElementById("exportar-aviso");
    relogio();
    let dados;
    try {
      const r = await fetch("/api/tv?espiar=1", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      dados = await r.json();
    } catch (e) {
      aviso.textContent = "Não deu para buscar os dados da TV. Feche esta aba e tente de novo.";
      return;
    }
    desenharPresenca(dados.people);
    avisoAtrasadas(dados.overdue || 0);
    desenharTelas(dados);
    const pedido = document.body.dataset.exportar;
    const alvo = pedido === "todas" ? rotacao : rotacao.filter((t) => t.id === pedido);
    if (!alvo.length) {
      aviso.textContent = "Essa tela não tem nada para mostrar agora (ela está fora da rotação da TV).";
      return;
    }
    const folhas = [];
    for (const t of alvo) {
      mostrar(t.id);
      await esperar(80);
      const sec = secao(t.id);
      const total = paginasDe(sec);
      for (let p = 0; p < total; p++) {
        if (p) { trocarPagina(1); await esperar(650); }  // depois do fade das colunas
        folhas.push(retrato(t.label, p, total));
      }
    }
    document.getElementById("folhas").replaceChildren(...folhas);
    aviso.textContent = folhas.length === 1 ? "1 folha pronta." : folhas.length + " folhas prontas.";
    document.body.classList.add("pronta");
    if (!PARAMS.has("sem_imprimir")) setTimeout(() => window.print(), 300);
  }

  window.HubTV = {
    registrar(id, modulo) { modulos[id] = modulo; },
    pausada,
    exportando: EXPORTAR,
    el, cartao, paginar, encaixar, dataCurta,
  };

  window.addEventListener("load", () => {
    if (EXPORTAR) {
      document.getElementById("imprimir").addEventListener("click", () => window.print());
      exportar();
      return;
    }
    // a TV pode mudar de tamanho (quiosque abrindo): redesenha com o último estado
    window.addEventListener("resize", () => { if (ultimoEstado) desenharTelas(ultimoEstado); });
    document.addEventListener("click", alternarPausa);
    document.addEventListener("keydown", (e) => {
      const teclas = { " ": () => alternarPausa(), ArrowLeft: () => trocarTela(-1), ArrowRight: () => trocarTela(1),
                       ArrowUp: () => trocarPagina(-1), ArrowDown: () => trocarPagina(1),
                       m: () => alternarMusica(), M: () => alternarMusica() };
      if (teclas[e.key]) { e.preventDefault(); teclas[e.key](); }
    });
    atualizar();
    setInterval(atualizar, INTERVALO_MS);
    setInterval(passo, 250);
    setInterval(conferirAvisos, 1000);  // o aviso toca na hora, sem esperar a próxima busca
  });
})();
