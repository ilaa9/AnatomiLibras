// Quizzes (Sprint 4): lista, resolução com correção no servidor, explicações e histórico.
import { AtlasViewer } from "./viewer.js?v=0.8.4";
import { makeAvatarPlayer } from "./avatar.js?v=0.8.4";
import { $, el, api, announce, enviar, quemSou, ESTATICO } from "./common.js?v=0.8.4";

const state = { quizzes: [], systems: [], system: "", lastOpened: null, user: null };

// -------------------------------------------------------------------- lista
function resumoMeu(q) {
  if (!q.mine) return null;
  if (!q.mine.attempts) return el("p", { class: "meta", text: "Você ainda não fez este quiz." });
  return el("p", { class: "meta" }, `Seu melhor resultado: ${q.mine.best_percent}% `,
    el("span", { class: q.mine.passed ? "selo ok-selo" : "selo provisorio", text: q.mine.passed ? "✓ aprovado" : "ainda abaixo da nota de aprovação" }),
    ` · ${q.mine.attempts} ${q.mine.attempts === 1 ? "tentativa" : "tentativas"}`);
}

function renderList() {
  const items = state.quizzes.filter((q) => !state.system || q.system.slug === state.system);
  const ul = $("quizzes");
  ul.replaceChildren();
  for (const q of items) {
    const href = `#/quiz/${encodeURIComponent(q.slug)}`;
    const link = el("a", { href, "data-slug": q.slug, text: q.title });
    link.addEventListener("click", (e) => { e.preventDefault(); location.hash = href; route(); window.scrollTo(0, 0); });
    ul.append(el("li", { class: `sis-${q.system.slug}` },
      el("h2", { class: "termo-nome" }, link),
      el("p", { class: "meta" }, el("span", { class: "chip-sistema", text: q.system.name }),
        ` · ${q.question_count} perguntas · aprovação a partir de ${q.pass_percent}%`, q.origin === "instituicao" ? " · da sua instituição" : ""),
      el("p", { class: "previa", text: q.description }),
      q.lesson ? el("p", { class: "meta" }, "Aula relacionada: ", el("a", { href: `aulas.html#/aula/${encodeURIComponent(q.lesson.slug)}`, text: q.lesson.title })) : null,
      resumoMeu(q)));
  }
  $("contagem").textContent = items.length ? `${items.length} ${items.length === 1 ? "quiz" : "quizzes"}.` : "Nenhum quiz encontrado para este filtro.";
}

// ------------------------------------------------------------------- quiz
const embaralhar = (lista) => {
  const a = [...lista];
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
};

// Vídeo em LIBRAS (pergunta interpretada, sinal da pergunta ou sinal do termo na correção), sempre com a situação dele.
const rel = (u) => u.replace(/^\//, "");
function blocoLibras(titulo, info, legenda) {
  const box = el("div", { class: "janela-libras pergunta-libras" }, el("h4", { text: titulo }),
    el("p", { class: "selo-libras" }, el("span", { class: `selo ${info.status === "validado" ? "ok-selo" : "provisorio"}`, text: info.label })));
  if (info.status === "validado" && info.validated_by) box.append(el("p", { class: "ajuda", text: `Validado por ${info.validated_by}${info.validator_label ? ` (${info.validator_label})` : ""}.` }));
  if (info.status === "demonstracao") box.append(el("p", { class: "ajuda", text: "Vídeo de demonstração: não é um sinal em LIBRAS." }));
  box.append(el("video", { controls: true, preload: "metadata", playsinline: true, src: rel(info.video_url), "aria-label": legenda }));
  return box;
}

// Sinal ou imagem usados nas perguntas de associação (sinal ↔ imagem).
// Modelo 3D do atlas com a estrutura da pergunta destacada (nomes anonimizados pelo servidor). Gira, aproxima e funciona com teclado.
function modelo3d(m, rotulo) {
  const canvas = el("canvas", { tabindex: "0", role: "img", "aria-label": `${rotulo}: modelo 3D com uma estrutura destacada. Use as setas para girar.` });
  const viewer = new AtlasViewer(canvas);
  const box = el("div", { class: "assoc-3d" }, canvas);
  const b = (txt, fn, aria) => { const x = el("button", { type: "button", class: "mini", "aria-label": aria, text: txt }); x.addEventListener("click", fn); return x; };
  box.append(el("div", { class: "assoc-3d-botoes", role: "group", "aria-label": "Controles do modelo 3D" },
    b("↶", () => viewer.rotate(-0.3, 0), "Girar para a esquerda"), b("↷", () => viewer.rotate(0.3, 0), "Girar para a direita"),
    b("+", () => viewer.zoom(0.8), "Aproximar"), b("−", () => viewer.zoom(1.25), "Afastar"), b("Restaurar", () => viewer.resetView(), "Restaurar a vista")));
  canvas.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: () => viewer.rotate(-0.2, 0), ArrowRight: () => viewer.rotate(0.2, 0), ArrowUp: () => viewer.rotate(0, -0.2), ArrowDown: () => viewer.rotate(0, 0.2), "+": () => viewer.zoom(0.85), "-": () => viewer.zoom(1.18) }[e.key];
    if (k) { e.preventDefault(); k(); }
  });
  api("/" + m.url.replace(/^\//, "")).then((d) => { viewer.setStructures(d.structures); viewer.resetView(); viewer.select(d.target); })
    .catch(() => box.prepend(el("p", { class: "erro", text: "Não foi possível carregar o modelo 3D." })));
  return box;
}

function midia(m, rotulo) {
  if (!m) return el("p", { class: "ajuda", text: "Mídia indisponível." });
  if (m.type === "modelo") return modelo3d(m, rotulo);
  if (m.type === "avatar") return el("div", { class: "assoc-avatar" }, makeAvatarPlayer(ESTATICO ? `${m.url}.json` : m.url, `${rotulo}: avatar 3D indicando uma região do corpo (demonstração, não é um sinal em LIBRAS)`));
  if (m.type === "video") {
    const box = el("div", { class: "assoc-midia" }, el("video", { controls: true, preload: "metadata", playsinline: true, src: rel(m.url), "aria-label": rotulo }));
    if (m.status && m.status !== "validado") box.append(el("p", { class: "ajuda", text: m.label }));
    return box;
  }
  return el("div", { class: "assoc-midia" }, el("img", { src: rel(m.url), alt: m.label || rotulo, loading: "lazy" }));
}

// Na versão estática (GitHub Pages) as respostas vêm junto dos dados e a correção acontece no navegador, só para praticar.
function corrigirLocal(quiz, respostas) {
  let pontos = 0;
  const questions = quiz.questions.map((q) => {
    const marcadas = respostas[String(q.id)] || [];
    const certas = [...q.correct].sort((x, y) => x - y);
    const ok = marcadas.length > 0 && marcadas.length === certas.length && certas.every((id) => marcadas.includes(id));
    if (ok) pontos++;
    return { id: q.id, correct: ok, blank: !marcadas.length, chosen: [...marcadas].sort((x, y) => x - y), right: certas, explanation: q.explanation, term: q.term, sign: q.term_sign || null, option_names: q.option_names, image: q.term_image || null };
  });
  const percent = Math.round((100 * pontos) / quiz.questions.length);
  return { summary: { score: pontos, max: quiz.questions.length, percent, passed: percent >= quiz.pass_percent, pass_percent: quiz.pass_percent, saved: false,
    not_saved_reason: "Nesta versão de demonstração o resultado não é guardado. Você pode praticar à vontade." }, questions };
}

async function corrigir(quiz, respostas) {
  if (ESTATICO) return corrigirLocal(quiz, respostas);
  const r = await enviar(`api/quizzes/${encodeURIComponent(quiz.slug)}/responder`, { respostas });
  if (!r.ok) throw new Error(r.erro);
  return r.dados;
}

function pergunta(q, indice, total) {
  const tipo = q.kind === "multipla" ? "checkbox" : "radio";
  const opcoes = q.kind === "verdadeiro_falso" || q.media_mode ? q.options : embaralhar(q.options);
  const fs = el("fieldset", { class: "pergunta", "data-id": String(q.id) },
    el("legend", {}, el("span", { class: "num-pergunta", text: `Pergunta ${indice} de ${total}` }), el("span", { class: "tipo-pergunta", text: q.kind_label }), el("span", { class: "enunciado", text: q.prompt })));
  if (q.sign_prompt) fs.append(blocoLibras("Assista ao sinal", q.sign_prompt, `Sinal em LIBRAS da pergunta ${indice}`));
  if (q.libras && q.libras.video_url) fs.append(blocoLibras("Esta pergunta em LIBRAS", q.libras, `Pergunta ${indice} interpretada em LIBRAS`));
  else if (q.libras) fs.append(el("p", { class: "ajuda aviso-libras", text: `LIBRAS: ${q.libras.label}.` }));
  if (q.media_mode) {
    fs.append(el("p", { class: "ajuda", text: q.media_label }));
    if (q.prompt_media) fs.append(el("div", { class: "assoc-enunciado" }, midia(q.prompt_media, `Enunciado da pergunta ${indice}`)));
    const grade = el("div", { class: "assoc-opcoes" });
    for (const o of opcoes) {
      const id = `q${q.id}-o${o.id}`;
      const input = el("input", { type: tipo, name: `q${q.id}`, id, value: String(o.id) });
      const escolher = o.media ? `Escolher a ${o.text.toLowerCase()}` : o.text;
      grade.append(el("div", { class: o.media ? "assoc-opcao" : "assoc-opcao assoc-texto" }, o.media ? midia(o.media, o.text) : null, el("div", { class: "opcao" }, input, el("label", { for: id, text: escolher }))));
    }
    fs.append(grade);
    return fs;
  }
  for (const o of opcoes) {
    const id = `q${q.id}-o${o.id}`;
    const input = el("input", { type: tipo, name: `q${q.id}`, id, value: String(o.id) });
    fs.append(el("div", { class: "opcao" }, input, el("label", { for: id, text: o.text })));
  }
  return fs;
}

function lerRespostas(form, quiz) {
  const out = {};
  for (const q of quiz.questions) {
    const marcadas = [...form.querySelectorAll(`input[name="q${q.id}"]:checked`)].map((i) => Number(i.value));
    if (marcadas.length) out[String(q.id)] = marcadas;
  }
  return out;
}

function mostrarResultado(box, quiz, res) {
  const s = res.summary;
  const sel = el("section", { class: `resultado ${s.passed ? "aprovado" : "reprovado"}`, "aria-labelledby": "h-resultado" },
    el("h2", { id: "h-resultado", tabindex: "-1", text: `${s.passed ? "✓ Aprovado" : "✗ Ainda não foi desta vez"}: ${s.score} de ${s.max} (${s.percent}%)` }),
    el("p", { text: `A nota de aprovação é ${s.pass_percent}%. ${s.passed ? "Muito bem!" : "Revise os termos indicados abaixo e tente de novo, sem pressa."}` }),
    el("p", { class: s.saved ? "ok" : "ajuda", text: s.saved ? "Seu resultado foi guardado no seu painel." : s.not_saved_reason }));
  const detalhe = el("ol", { class: "correcao" });
  quiz.questions.forEach((q, i) => {
    const r = res.questions.find((x) => x.id === q.id);
    const textoOpcao = (qq, id) => {
      const o = qq.options.find((x) => x.id === id);
      return qq.media_mode && r.option_names && o?.media ? `${o.text} (${r.option_names[String(id)]})` : o?.text;
    };
    const marca = r.blank ? "– Em branco" : r.correct ? "✓ Acertou" : "✗ Errou";
    const item = el("li", { class: r.correct ? "certa" : "errada" },
      el("h3", {}, el("span", { class: "marca", text: marca }), ` — Pergunta ${i + 1}`), el("p", { class: "enunciado", text: q.prompt }),
      el("p", {}, el("strong", { text: "Sua resposta: " }), r.chosen.length ? r.chosen.map((id) => textoOpcao(q, id)).join("; ") : "nenhuma"),
      r.correct ? null : el("p", {}, el("strong", { text: "Resposta correta: " }), r.right.map((id) => textoOpcao(q, id)).join("; ")),
      el("p", { class: "explicacao", text: r.explanation }));
    if (r.image) item.append(el("div", { class: "assoc-midia" }, el("img", { src: rel(r.image.url), alt: r.image.alt, loading: "lazy" })));
    if (r.sign) item.append(blocoLibras(`Sinal de ${r.term ? r.term.name : "o termo"} em LIBRAS`, r.sign, `Sinal em LIBRAS do termo da pergunta ${i + 1}`));
    if (r.term) item.append(el("p", {}, "Revise o termo: ", el("a", { href: `glossario.html#/termo/${encodeURIComponent(r.term.slug)}`, text: r.term.name })));
    detalhe.append(item);
  });
  const acoes = el("p", { class: "acoes-quiz" });
  const outra = el("button", { type: "button", class: "botao", id: "btn-refazer", text: "Tentar de novo" });
  outra.addEventListener("click", () => abrirQuiz(quiz.slug));
  acoes.append(outra, " ", el("a", { class: "botao secundario", href: "#/", id: "btn-lista", text: "Voltar aos quizzes" }));
  if (quiz.lesson) acoes.append(" ", el("a", { class: "botao secundario", href: `aulas.html#/aula/${encodeURIComponent(quiz.lesson.slug)}`, text: "Rever a videoaula" }));
  box.replaceChildren(sel, detalhe, acoes);
  box.hidden = false;
  $("h-resultado").focus();
  if (s.saved) historico(quiz).then((h) => { if (h) { $("quiz").querySelector("details.dados")?.remove(); acoes.after(h); } });
  announce(`${s.passed ? "Aprovado" : "Não aprovado"}: ${s.score} de ${s.max} respostas certas.`);
}

async function historico(quiz) {
  if (ESTATICO || !state.user || state.user.perfil !== "estudante") return null;
  const r = await fetch(`api/quizzes/${encodeURIComponent(quiz.slug)}/tentativas`);
  if (!r.ok) return null;
  const itens = await r.json();
  if (!itens.length) return null;
  const quando = (iso) => new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const tabela = el("table", { class: "tabela" }, el("caption", { text: "Suas tentativas anteriores" }),
    el("thead", {}, el("tr", {}, ...["Data", "Pontos", "Resultado"].map((h) => el("th", { scope: "col", text: h })))),
    el("tbody", {}, ...itens.map((t) => el("tr", {}, el("td", { text: quando(t.at) }), el("td", { text: `${t.score}/${t.max} (${t.percent}%)` }), el("td", { text: t.passed ? "✓ aprovado" : "não aprovado" })))));
  return el("details", { class: "dados" }, el("summary", { text: `Ver suas tentativas anteriores (${itens.length})` }), el("div", { class: "rolagem" }, tabela));
}

async function abrirQuiz(slug) {
  $("vista-lista").hidden = true;
  $("vista-quiz").hidden = false;
  const box = $("quiz");
  box.replaceChildren(el("p", { text: "Carregando o quiz…" }));
  let quiz;
  try {
    quiz = await api(`/api/quizzes/${encodeURIComponent(slug)}`);
  } catch {
    box.replaceChildren(el("h1", { text: "Quiz não encontrado" }), el("p", { text: "Não encontramos esse quiz. Volte à lista e tente de novo." }));
    return;
  }
  document.title = `${quiz.title} — Quizzes — AnatomiLibras`;
  box.className = `sis-${quiz.system.slug} sis-card`;
  const titulo = el("h1", { tabindex: "-1", text: quiz.title });
  const total = quiz.questions.length;
  const form = el("form", { id: "quiz-form", novalidate: true });
  const perguntas = quiz.shuffle ? embaralhar(quiz.questions) : quiz.questions;
  perguntas.forEach((q, i) => form.append(pergunta(q, i + 1, total)));
  const contador = el("p", { id: "contador", class: "ajuda", role: "status" });
  const enviarBtn = el("button", { type: "submit", class: "botao", id: "btn-corrigir", text: "Corrigir minhas respostas", disabled: true });
  const resultado = el("div", { id: "resultado", hidden: true });
  const atualizar = () => {
    const feitas = Object.keys(lerRespostas(form, quiz)).length;
    contador.textContent = feitas === total ? `Todas as ${total} perguntas respondidas. Você pode corrigir.` : `${feitas} de ${total} perguntas respondidas. Responda todas para corrigir.`;
    enviarBtn.disabled = feitas !== total;
  };
  form.addEventListener("change", atualizar);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    enviarBtn.disabled = true;
    try {
      const res = await corrigir(quiz, lerRespostas(form, quiz));
      form.hidden = true;
      mostrarResultado(resultado, { ...quiz, questions: quiz.questions }, res);
      const q = state.quizzes.find((x) => x.slug === quiz.slug);
      if (q && res.summary.saved) { q.mine = null; api("/api/quizzes").then((l) => { state.quizzes = l; renderList(); }).catch(() => {}); }
    } catch (err) {
      contador.textContent = `Não foi possível corrigir: ${err.message}`;
      enviarBtn.disabled = false;
    }
  });
  form.append(contador, el("p", {}, enviarBtn));
  box.replaceChildren(titulo,
    el("p", { class: "sistema-nome" }, el("span", { class: "chip-sistema", text: quiz.system.name }), ` · ${total} perguntas · aprovação a partir de ${quiz.pass_percent}% · sem limite de tempo`),
    el("p", { text: quiz.description }),
    quiz.shuffle ? el("p", { class: "ajuda", text: "A ordem das perguntas e das opções muda a cada tentativa." }) : null);
  if (!ESTATICO && !state.user) {
    box.append(el("p", { class: "aviso" }, "Você pode praticar sem conta, mas o resultado só é guardado para estudantes conectados. ", el("a", { href: "entrar.html", text: "Entrar" }), "."));
  }
  if (ESTATICO) box.append(el("p", { class: "aviso", text: "Versão de demonstração: a correção acontece no seu navegador e o resultado não é guardado." }));
  box.append(form, resultado);
  const hist = await historico(quiz);
  if (hist) box.append(hist);
  atualizar();
  titulo.focus({ preventScroll: false });
  announce(`${quiz.title}. ${total} perguntas.`);
}

// ------------------------------------------------------------------- rotas
function route() {
  const m = location.hash.match(/^#\/quiz\/([^/]+)/);
  if (m) {
    state.lastOpened = decodeURIComponent(m[1]);
    abrirQuiz(state.lastOpened);
    return;
  }
  $("vista-quiz").hidden = true;
  $("vista-lista").hidden = false;
  document.title = "Quizzes — AnatomiLibras";
  if (state.lastOpened) $("quizzes").querySelector(`a[data-slug="${CSS.escape(state.lastOpened)}"]`)?.focus();
}

$("form-busca").addEventListener("submit", (e) => e.preventDefault());
$("filtro-sistema").addEventListener("change", (e) => { state.system = e.target.value; renderList(); });
window.addEventListener("hashchange", route);
window.addEventListener("popstate", route);

(async function init() {
  try {
    state.user = await quemSou();
    [state.quizzes, state.systems] = await Promise.all([api("/api/quizzes"), api("/api/systems")]);
  } catch {
    $("contagem").textContent = "Não foi possível carregar os quizzes. Atualize a página.";
    return;
  }
  const aviso = $("aviso-conta");
  if (!ESTATICO && !state.user) {
    aviso.hidden = false;
    aviso.replaceChildren("Você pode praticar sem conta. Para guardar seus resultados e acompanhar a evolução, ", el("a", { href: "entrar.html", text: "entre como estudante" }), ".");
  } else if (ESTATICO) {
    aviso.hidden = false;
    aviso.textContent = "Versão de demonstração: a correção acontece no seu navegador e os resultados não são guardados.";
  }
  const comQuiz = new Set(state.quizzes.map((q) => q.system.slug));
  for (const s of state.systems) if (comQuiz.has(s.slug)) $("filtro-sistema").append(el("option", { value: s.slug, text: s.name }));
  renderList();
  route();
})();
