// Videoaulas (Sprint 4): lista, player com legendas e capítulos, janela de LIBRAS e progresso.
import { $, el, api, announce, norm, mediaUrl, enviar, quemSou, ESTATICO } from "./common.js?v=0.8.0";

const state = { lessons: [], systems: [], q: "", system: "", level: "", lastOpened: null, user: null };

// Rótulos curtos dos selos (o texto completo vem da API e aparece na própria aula).
const SELO_VIDEO = { sem_video: "Vídeo ainda não disponível", demonstracao: "Vídeo de demonstração", publicado: "Videoaula publicada" };
const SELO_LIBRAS = {
  sem_video: "Janela de LIBRAS: ainda não gravada", demonstracao: "LIBRAS: demonstração (não é sinal)",
  provisorio: "LIBRAS provisória", validado: "LIBRAS validada",
};
const CLASSE_LIBRAS = { sem_video: "sem_video", demonstracao: "demonstracao", provisorio: "provisorio", validado: "validado" };
const CLASSE_VIDEO = { sem_video: "sem_video", demonstracao: "demonstracao", publicado: "validado" };

export const tempo = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// ---------------------------------------------------------------- progresso
// Com conta de estudante o progresso fica no servidor; na versão estática, só neste navegador (localStorage).
const CHAVE = "anatomilibras:progresso";
function lerLocal() {
  try { return JSON.parse(localStorage.getItem(CHAVE) || "{}"); } catch { return {}; }
}
function gravarLocal(slug, p) {
  try { const todos = lerLocal(); todos[slug] = p; localStorage.setItem(CHAVE, JSON.stringify(todos)); } catch { /* armazenamento indisponível */ }
}
const guarda = () => ESTATICO || (state.user && state.user.perfil === "estudante");

function progressoDe(lesson) {
  if (ESTATICO) return lerLocal()[lesson.slug] || { posicao_s: 0, concluida: false };
  return lesson.progress || null;
}

async function salvarProgresso(slug, corpo) {
  if (ESTATICO) {
    const atual = lerLocal()[slug] || { posicao_s: 0, concluida: false };
    const novo = { posicao_s: corpo.posicao_s ?? atual.posicao_s, concluida: "concluida" in corpo ? corpo.concluida : atual.concluida };
    gravarLocal(slug, novo);
    return novo;
  }
  if (!guarda()) return null;
  const r = await enviar(`api/aulas/${encodeURIComponent(slug)}/progresso`, corpo);
  return r.ok ? r.dados : null;
}

// --------------------------------------------------------------------- lista
function visiveis() {
  const q = norm(state.q.trim());
  return state.lessons.filter((l) =>
    (!state.system || l.system.slug === state.system) && (!state.level || l.level === state.level) &&
    (!q || norm(`${l.title} ${l.summary}`).includes(q)));
}

function selos(l) {
  return el("p", { class: "meta selos" },
    el("span", { class: `selo ${CLASSE_VIDEO[l.video.status]}`, text: SELO_VIDEO[l.video.status] }),
    el("span", { class: `selo ${CLASSE_LIBRAS[l.libras.status]}`, text: SELO_LIBRAS[l.libras.status] }),
    l.has_captions ? el("span", { class: "selo validado", text: "Com legendas" }) : el("span", { class: "selo sem_video", text: "Sem legendas" }));
}

function estadoProgresso(l) {
  const p = progressoDe(l);
  if (!p) return null;
  if (p.concluida) return el("span", { class: "selo ok-selo", text: "✓ Concluída" });
  if (p.posicao_s > 0) return el("span", { class: "selo provisorio", text: `Em andamento, parou em ${tempo(p.posicao_s)}` });
  return null;
}

function renderList() {
  const items = visiveis();
  const ul = $("aulas");
  ul.replaceChildren();
  for (const l of items) {
    const href = `#/aula/${encodeURIComponent(l.slug)}`;
    const link = el("a", { href, "data-slug": l.slug, text: l.title });
    link.addEventListener("click", (e) => { e.preventDefault(); location.hash = href; route(); window.scrollTo(0, 0); });
    const meta = el("p", { class: "meta" },
      el("span", { class: "chip-sistema", text: l.system.name }),
      ` · ${l.level_label} · ${l.duration_min} min · ${l.chapters} capítulos`,
      l.origin === "instituicao" ? " · da sua instituição" : "");
    const prog = estadoProgresso(l);
    ul.append(el("li", { class: `sis-${l.system.slug}` },
      el("h2", { class: "termo-nome" }, link), meta, el("p", { class: "previa", text: l.summary }), selos(l), prog ? el("p", { class: "meta" }, prog) : null));
  }
  $("contagem").textContent = !items.length
    ? "Nenhuma videoaula encontrada. Tente outra palavra ou limpe os filtros."
    : items.length === state.lessons.length ? `${items.length} videoaulas.` : `${items.length} de ${state.lessons.length} videoaulas encontradas.`;
}

// ---------------------------------------------------------------------- aula
const bloco = (titulo, ...conteudo) => el("section", { class: "bloco" }, el("h2", { text: titulo }), ...conteudo);

function botaoToggle(rotulo, aoAlternar, ligado = false) {
  const b = el("button", { type: "button", "aria-pressed": String(ligado) }, rotulo);
  b.addEventListener("click", () => {
    const novo = b.getAttribute("aria-pressed") !== "true";
    b.setAttribute("aria-pressed", String(novo));
    aoAlternar(novo);
  });
  return b;
}

// Player da aula: velocidade, legendas e tamanho da legenda. Devolve o <video> e os controles.
function montarPlayer(aula) {
  const video = el("video", { controls: true, preload: "metadata", playsinline: true, "aria-label": `Videoaula: ${aula.title}` });
  video.src = mediaUrl(aula.video.video_url);
  let trilha = null;
  if (aula.video.captions_url) {
    trilha = el("track", { kind: "captions", srclang: "pt-BR", label: "Português (legendas)", src: mediaUrl(aula.video.captions_url), default: true });
    video.append(trilha);
  }
  const controles = el("div", { class: "velocidade", role: "group", "aria-label": "Controles da videoaula" });
  const botoes = [["0,5×", 0.5], ["0,75×", 0.75], ["1×", 1], ["1,25×", 1.25]].map(([rotulo, taxa]) => {
    const b = el("button", { type: "button", "aria-pressed": String(taxa === 1) }, rotulo);
    b.addEventListener("click", () => { video.playbackRate = taxa; botoes.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); });
    return b;
  });
  controles.append(el("span", { class: "rotulo-grupo", text: "Velocidade:" }), ...botoes);
  if (trilha) {
    controles.append(
      botaoToggle("Legendas", (on) => { if (video.textTracks[0]) video.textTracks[0].mode = on ? "showing" : "hidden"; }, true),
      botaoToggle("Legenda grande", (on) => video.classList.toggle("legenda-grande", on)));
    video.addEventListener("loadedmetadata", () => { if (video.textTracks[0]) video.textTracks[0].mode = "showing"; }, { once: true });
  }
  return { video, controles };
}

// Mantém a janela de LIBRAS sincronizada com o vídeo da aula (tocar, pausar, avançar, velocidade).
function sincronizar(principal, janela) {
  janela.muted = true;
  const alinhar = () => { if (Math.abs(janela.currentTime - principal.currentTime) > 0.4) janela.currentTime = principal.currentTime; };
  principal.addEventListener("play", () => { alinhar(); janela.play().catch(() => {}); });
  principal.addEventListener("pause", () => janela.pause());
  principal.addEventListener("seeked", alinhar);
  principal.addEventListener("waiting", () => janela.pause());
  principal.addEventListener("ratechange", () => { janela.playbackRate = principal.playbackRate; });
  principal.addEventListener("timeupdate", alinhar);
}

function caixaLibras(aula) {
  const lib = aula.libras;
  const caixa = el("div", { class: `sinal janela-libras ${lib.status === "sem_video" ? "sem-video" : lib.status === "demonstracao" ? "demo" : ""}`, id: "janela-libras" },
    el("h3", { text: "Janela de LIBRAS" }), el("span", { class: `selo ${CLASSE_LIBRAS[lib.status]}`, text: lib.label }));
  let video = null;
  if (lib.video_url) {
    video = el("video", { preload: "metadata", playsinline: true, muted: true, "aria-label": `Interpretação em LIBRAS da videoaula: ${aula.title}` });
    video.src = mediaUrl(lib.video_url);
    caixa.append(video);
    if (lib.status === "provisorio") caixa.append(el("p", { class: "validacao", text: "Conteúdo provisório: ainda não foi validado por pessoas surdas e especialistas em LIBRAS." }));
    if (lib.status === "validado") caixa.append(el("p", { class: "validacao", text: `Validado por ${lib.validated_by} (${lib.validator_label}).` }));
    if (lib.status === "demonstracao") caixa.append(el("p", { class: "validacao", text: "Atenção: este vídeo é só uma demonstração e não mostra nenhum sinal em LIBRAS." }));
  } else {
    caixa.append(el("p", { text: "A interpretação desta aula em LIBRAS ainda não foi gravada. O AnatomiLibras não gera sinais automaticamente: a janela só será preenchida com uma gravação feita e validada por pessoas surdas e especialistas." }),
      el("p", { class: "ajuda", text: "Enquanto isso, use as legendas, a transcrição e o texto de cada capítulo, logo abaixo." }));
  }
  return { caixa, video };
}

async function abrirAula(slug) {
  $("vista-lista").hidden = true;
  $("vista-aula").hidden = false;
  const box = $("aula");
  box.replaceChildren(el("p", { text: "Carregando a videoaula…" }));
  let a;
  try {
    a = await api(`/api/aulas/${encodeURIComponent(slug)}`);
  } catch {
    box.replaceChildren(el("h1", { text: "Videoaula não encontrada" }), el("p", { text: "Não encontramos essa videoaula. Volte à lista e tente de novo." }));
    return;
  }
  document.title = `${a.title} — Videoaulas — AnatomiLibras`;
  box.className = `sis-${a.system.slug} sis-card`;
  const titulo = el("h1", { tabindex: "-1", text: a.title });
  box.replaceChildren(titulo,
    el("p", { class: "sistema-nome" }, el("span", { class: "chip-sistema", text: a.system.name }), ` · ${a.level_label} · ${a.duration_min} min`),
    el("p", { text: a.summary }), selos(a));

  // 1) vídeo da aula e janela de LIBRAS lado a lado
  const area = el("div", { class: "aula-video", id: "aula-video" });
  let principal = null;
  const prog = progressoDe(a) || { posicao_s: 0, concluida: false };
  if (a.video.video_url) {
    const { video, controles } = montarPlayer(a);
    principal = video;
    const colVideo = el("div", { class: "col-video" }, video, controles);
    if (a.video.status === "demonstracao") {
      colVideo.prepend(el("p", { class: "aviso-demo", text: "Atenção: este é um vídeo de demonstração do player. Não é a aula gravada, não tem narração e não mostra sinais em LIBRAS." }));
    }
    area.append(colVideo);
  } else {
    area.append(el("div", { class: "sinal sem-video col-video" }, el("span", { class: "selo sem_video", text: a.video.label }),
      el("p", { text: "O vídeo desta aula ainda não foi enviado. Você pode estudar pelo texto dos capítulos e pela transcrição." })));
  }
  const libras = caixaLibras(a);
  area.append(libras.caixa);
  if (principal && libras.video) sincronizar(principal, libras.video);
  const secVideo = bloco("Assista à aula", area);
  if (principal) {
    const ampliar = botaoToggle("Ampliar a janela de LIBRAS", (on) => area.classList.toggle("libras-grande", on));
    ampliar.className = "mini";
    secVideo.append(el("p", {}, ampliar));
  }
  box.append(secVideo);

  // 2) capítulos (também saltam no vídeo)
  const lista = el("ol", { class: "capitulos" });
  const botoes = a.chapters.map((c) => {
    const b = el("button", { type: "button", class: "mini capitulo", "data-inicio": String(c.start_s) }, `${c.start_label} · ${c.title}`);
    if (principal) {
      b.addEventListener("click", () => { principal.currentTime = c.start_s; principal.play().catch(() => {}); announce(`Capítulo ${c.position}: ${c.title}`); });
    } else {
      b.disabled = true;
    }
    lista.append(el("li", {}, b));
    return b;
  });
  box.append(bloco("Capítulos", lista, principal ? null : el("p", { class: "ajuda", text: "Os botões funcionam quando a aula tem vídeo. O texto de cada capítulo está logo abaixo." })));

  // 3) objetivos e conteúdo em texto (alternativa completa ao vídeo)
  box.append(bloco("O que você vai aprender", el("ul", {}, ...a.objectives.map((o) => el("li", { text: o })))));
  box.append(bloco("Conteúdo da aula em texto", ...a.chapters.map((c) =>
    el("div", { class: "capitulo-texto" }, el("h3", { id: `cap-${c.position}`, text: `${c.position}. ${c.title}` }), el("p", { text: c.text })))));

  // 4) termos do glossário
  if (a.terms.length) {
    box.append(bloco("Termos desta aula no glossário", el("ul", { class: "links" }, ...a.terms.map((t) =>
      el("li", {}, el("a", { href: `glossario.html#/termo/${encodeURIComponent(t.slug)}`, text: t.name }), el("span", { class: "ajuda", text: ` — ${t.sign_label}` }))))));
  }
  box.append(el("section", { class: "bloco" }, el("h2", { text: "Transcrição completa" }),
    el("details", { class: "dados" }, el("summary", { text: "Abrir a transcrição" }), ...a.transcript.split("\n\n").map((p) => el("p", { text: p })))));

  // 5) progresso e próximo passo
  const proximo = el("section", { class: "bloco" }, el("h2", { text: "Seu progresso" }));
  const msg = el("p", { class: "ajuda", id: "msg-progresso", role: "status" });
  const concluir = el("button", { type: "button", class: "botao secundario", id: "btn-concluir", "aria-pressed": String(!!prog.concluida) });
  const rotuloConcluir = (feita) => { concluir.textContent = feita ? "✓ Aula concluída (toque para desmarcar)" : "Marcar aula como concluída"; concluir.setAttribute("aria-pressed", String(feita)); };
  rotuloConcluir(!!prog.concluida);
  let concluida = !!prog.concluida;
  concluir.addEventListener("click", async () => {
    const nova = !concluida;
    const r = await salvarProgresso(a.slug, { posicao_s: Math.floor(principal?.currentTime || 0), concluida: nova });
    if (r === null) { msg.textContent = "Entre na sua conta de estudante para guardar o progresso."; return; }
    concluida = nova;
    rotuloConcluir(concluida);
    msg.textContent = concluida ? "Aula marcada como concluída." : "Aula desmarcada.";
    announce(msg.textContent);
  });
  proximo.append(el("p", {}, concluir), msg);
  if (!guarda()) {
    proximo.append(el("p", { class: "ajuda" }, "Sem conta, o progresso não é guardado. ", el("a", { href: "entrar.html", text: "Entre como estudante" }), " para continuar de onde parou em qualquer aparelho."));
  } else if (ESTATICO) {
    proximo.append(el("p", { class: "ajuda", text: "Nesta versão de demonstração, o progresso fica guardado só neste navegador." }));
  }
  if (a.quiz) proximo.append(el("p", {}, el("a", { class: "botao", href: `quizzes.html#/quiz/${encodeURIComponent(a.quiz.slug)}`, text: "Fazer o quiz desta aula" })));
  box.append(proximo);

  // comportamento do vídeo: capítulo atual, retomada e gravação do progresso
  if (principal) {
    let ultimoEnvio = 0;
    principal.addEventListener("timeupdate", () => {
      const t = principal.currentTime;
      let atual = 0;
      a.chapters.forEach((c, i) => { if (t >= c.start_s) atual = i; });
      botoes.forEach((b, i) => (i === atual ? b.setAttribute("aria-current", "step") : b.removeAttribute("aria-current")));
      if (guarda() && t - ultimoEnvio >= 10) { ultimoEnvio = t; salvarProgresso(a.slug, { posicao_s: Math.floor(t) }); }
    });
    principal.addEventListener("pause", () => { if (guarda() && principal.currentTime > 0 && !principal.ended) salvarProgresso(a.slug, { posicao_s: Math.floor(principal.currentTime) }); });
    principal.addEventListener("ended", async () => {
      const r = await salvarProgresso(a.slug, { posicao_s: 0, concluida: true });
      concluida = true;
      rotuloConcluir(true);
      msg.textContent = r ? "Você chegou ao fim da aula. Ela foi marcada como concluída." : "Você chegou ao fim da aula.";
      announce(msg.textContent);
    });
    if (!prog.concluida && prog.posicao_s > 0) {
      const retomar = el("button", { type: "button", class: "mini", id: "btn-recomecar" }, "Começar do início");
      const aviso = el("p", { class: "ajuda", id: "msg-retomada", role: "status" }, `Retomando de ${tempo(prog.posicao_s)}. `, retomar);
      area.before(aviso);
      retomar.addEventListener("click", () => { principal.currentTime = 0; aviso.remove(); });
      principal.addEventListener("loadedmetadata", () => { if (principal.currentTime === 0) principal.currentTime = prog.posicao_s; }, { once: true });
    }
  }
  titulo.focus({ preventScroll: false });
  announce(`${a.title}. ${a.video.label}. ${a.libras.label}.`);
}

// --------------------------------------------------------------------- rotas
function route() {
  const m = location.hash.match(/^#\/aula\/([^/]+)/);
  if (m) {
    state.lastOpened = decodeURIComponent(m[1]);
    abrirAula(state.lastOpened);
    return;
  }
  $("vista-aula").hidden = true;
  $("vista-lista").hidden = false;
  document.title = "Videoaulas — AnatomiLibras";
  if (state.lastOpened) $("aulas").querySelector(`a[data-slug="${CSS.escape(state.lastOpened)}"]`)?.focus();
}

$("form-busca").addEventListener("submit", (e) => e.preventDefault());
$("busca").addEventListener("input", (e) => { state.q = e.target.value; renderList(); });
$("filtro-sistema").addEventListener("change", (e) => { state.system = e.target.value; renderList(); });
$("filtro-nivel").addEventListener("change", (e) => { state.level = e.target.value; renderList(); });
window.addEventListener("hashchange", route);
window.addEventListener("popstate", route);

(async function init() {
  try {
    state.user = await quemSou();
    [state.lessons, state.systems] = await Promise.all([api("/api/aulas"), api("/api/systems")]);
  } catch {
    $("contagem").textContent = "Não foi possível carregar as videoaulas. Atualize a página.";
    return;
  }
  const comAula = new Set(state.lessons.map((l) => l.system.slug));
  for (const s of state.systems) if (comAula.has(s.slug)) $("filtro-sistema").append(el("option", { value: s.slug, text: s.name }));
  renderList();
  route();
})();
