// Gestão de videoaulas e quizzes por professores e administradores (Sprint 4).
import { $, el, api, announce, quemSou, ESTATICO } from "./common.js?v=0.8.4";

let usuario = null;
let sistemas = [];
let termos = [];
let aulasLista = [];

// ----------------------------------------------------------------- rede
async function chamar(metodo, url, corpo) {
  const r = await fetch(url, {
    method: metodo,
    headers: { "X-Requested-With": "anatomilibras", ...(corpo ? { "Content-Type": "application/json" } : {}) },
    body: corpo ? JSON.stringify(corpo) : undefined,
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(dados.error || `Erro ${r.status}`);
  return dados;
}

async function enviarArquivo(url, arquivo, campos = {}) {
  const f = new FormData();
  f.append("file", arquivo);
  for (const [k, v] of Object.entries(campos)) if (v) f.append(k, v);
  const r = await fetch(url, { method: "POST", headers: { "X-Requested-With": "anatomilibras" }, body: f });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(dados.error || `Erro ${r.status}`);
  return dados;
}

function status(msg, erro = false) {
  const s = $("status-acao");
  s.textContent = msg;
  s.className = erro ? "erro" : "ok";
  s.hidden = !msg;
  if (msg) { announce(msg); s.scrollIntoView({ block: "nearest" }); }
}
const tentar = async (fn, sucesso) => {
  try { const r = await fn(); if (sucesso) status(sucesso); return r; } catch (e) { status(e.message, true); return null; }
};

// ------------------------------------------------------------- componentes
const campo = (id, rotulo, controle, ajuda) => el("div", { class: "campo" }, el("label", { for: id, text: rotulo }), controle, ajuda ? el("p", { class: "ajuda", text: ajuda }) : null);
const entrada = (id, valor = "", tipo = "text", extra = {}) => { const i = el("input", { id, type: tipo, ...extra }); i.value = valor; return i; };
const area = (id, valor = "", linhas = 4) => { const t = el("textarea", { id, rows: String(linhas) }); t.value = valor; return t; };
function escolha(id, opcoes, valor) {
  const s = el("select", { id }, ...opcoes.map(([v, t]) => el("option", { value: v, text: t })));
  s.value = valor ?? opcoes[0][0];
  return s;
}
const marcador = (id, rotulo, ligado) => { const c = el("input", { id, type: "checkbox" }); c.checked = !!ligado; return el("div", { class: "campo" }, el("label", { class: "repetir" }, c, el("span", { text: rotulo }))); };
const botao = (texto, aoClicar, classe = "mini") => { const b = el("button", { type: "button", class: classe, text: texto }); b.addEventListener("click", aoClicar); return b; };
const opcoesSistema = () => sistemas.filter((s) => s.has_model).map((s) => [s.slug, s.name]);
const seloPub = (p) => el("span", { class: `selo ${p ? "publicada" : "rascunho"}`, text: p ? "Publicado" : "Rascunho" });

// =============================================================== VIDEOAULAS
async function carregarAulas() {
  aulasLista = await chamar("GET", "api/conteudo/aulas");
  const raiz = $("painel-aulas");
  raiz.replaceChildren(
    el("p", {}, botao("Nova videoaula", () => editarAula(null), "botao")),
    el("div", { class: "rolagem" }, el("table", { class: "tabela" }, el("caption", { text: "Videoaulas que você pode ver" }),
      el("thead", {}, el("tr", {}, ...["Aula", "Sistema", "Situação", "Origem", "Ações"].map((h) => el("th", { scope: "col", text: h })))),
      el("tbody", {}, ...aulasLista.map((l) => el("tr", {},
        el("td", { text: l.title }), el("td", { text: l.system.name }), el("td", {}, seloPub(l.published)),
        el("td", { text: l.origin === "plataforma" ? "Plataforma (somente leitura)" : "Sua instituição" }),
        el("td", {}, ...(l.can_edit ? [botao("Editar", () => editarAula(l.slug)), " ", botao("Excluir", () => excluirAula(l)), " "] : []),
          el("a", { class: "mini", href: `aulas.html#/aula/${l.slug}`, text: "Abrir" }))))))),
    el("div", { id: "editor-aula" }));
}

async function excluirAula(l) {
  if (!confirm(`Excluir a videoaula "${l.title}"? Os vídeos enviados também serão apagados e isso não pode ser desfeito.`)) return;
  if (await tentar(() => chamar("DELETE", `api/conteudo/aulas/${l.slug}`), "Videoaula excluída.")) carregarAulas();
}

async function editarAula(slug) {
  let a = null;
  if (slug) a = await tentar(() => chamar("GET", `api/conteudo/aulas/${slug}`));
  if (slug && !a) return;
  const alvo = $("editor-aula");
  let caps = a ? a.chapters.map((c) => ({ titulo: c.title, texto: c.text, inicio_s: c.start_s })) : [{ titulo: "", texto: "", inicio_s: 0 }];
  const form = el("form", { class: "editor", id: "form-aula", novalidate: true });
  const listaCaps = el("div", { id: "lista-caps" });

  const lerCaps = () => { caps = [...listaCaps.querySelectorAll(".linha-item")].map((d) => ({
    titulo: d.querySelector(".cap-titulo").value, texto: d.querySelector(".cap-texto").value, inicio_s: Number(d.querySelector(".cap-inicio").value || 0) })); };
  const desenharCaps = () => {
    listaCaps.replaceChildren(...caps.map((c, i) => {
      const t = entrada(`cap-t-${i}`, c.titulo, "text", { class: "cap-titulo", maxlength: "120" });
      const s = entrada(`cap-s-${i}`, String(c.inicio_s), "number", { class: "cap-inicio", min: "0" });
      const x = area(`cap-x-${i}`, c.texto, 3); x.className = "cap-texto";
      return el("div", { class: "linha-item" }, el("h4", { text: `Capítulo ${i + 1}` }),
        campo(`cap-t-${i}`, "Título do capítulo", t), campo(`cap-s-${i}`, "Início no vídeo (segundos)", s), campo(`cap-x-${i}`, "Texto do capítulo", x),
        el("div", { class: "acoes" },
          botao("Subir", () => { lerCaps(); if (i > 0) [caps[i - 1], caps[i]] = [caps[i], caps[i - 1]]; desenharCaps(); }),
          botao("Descer", () => { lerCaps(); if (i < caps.length - 1) [caps[i + 1], caps[i]] = [caps[i], caps[i + 1]]; desenharCaps(); }),
          botao("Remover capítulo", () => { lerCaps(); if (caps.length > 1) caps.splice(i, 1); desenharCaps(); })));
    }));
  };
  desenharCaps();

  const marcados = new Set((a?.terms || []).map((t) => t.slug));
  const caixaTermos = el("div", { class: "termos-marcar" }, ...termos.map((t, i) => {
    const c = el("input", { type: "checkbox", id: `termo-${i}`, value: t.slug, class: "marca-termo" });
    c.checked = marcados.has(t.slug);
    return el("label", { for: `termo-${i}` }, c, el("span", { text: t.name }));
  }));

  form.append(
    campo("a-titulo", "Título", entrada("a-titulo", a?.title, "text", { maxlength: "140" })),
    campo("a-resumo", "Resumo (aparece na lista de aulas)", area("a-resumo", a?.summary, 3)),
    campo("a-sistema", "Sistema do corpo", escolha("a-sistema", opcoesSistema(), a?.system.slug)),
    campo("a-nivel", "Nível", escolha("a-nivel", [["introdutorio", "Introdutório"], ["intermediario", "Intermediário"], ["avancado", "Avançado"]], a?.level)),
    campo("a-duracao", "Duração aproximada (minutos)", entrada("a-duracao", String(a?.duration_min ?? 5), "number", { min: "1", max: "240" })),
    campo("a-objetivos", "Objetivos de aprendizagem", area("a-objetivos", (a?.objectives || []).join("\n"), 4), "Um objetivo por linha (de 1 a 8)."),
    el("fieldset", {}, el("legend", { text: "Capítulos" }), listaCaps,
      el("p", {}, botao("Adicionar capítulo", () => { lerCaps(); caps.push({ titulo: "", texto: "", inicio_s: 0 }); desenharCaps(); }))),
    el("fieldset", {}, el("legend", { text: "Termos do glossário relacionados" }), caixaTermos),
    campo("a-transcricao", "Transcrição (opcional)", area("a-transcricao", a ? a.transcript : "", 4), "Se ficar em branco, a transcrição é montada com o texto dos capítulos."),
    marcador("a-publicada", "Publicar para os estudantes da instituição", a?.published));
  const salvar = el("button", { type: "submit", class: "botao", text: a ? "Salvar alterações" : "Criar videoaula" });
  form.append(el("p", {}, salvar, " ", botao("Fechar editor", () => alvo.replaceChildren(), "botao secundario")));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    lerCaps();
    const corpo = {
      titulo: $("a-titulo").value, resumo: $("a-resumo").value, sistema: $("a-sistema").value, nivel: $("a-nivel").value,
      duracao_min: Number($("a-duracao").value), objetivos: $("a-objetivos").value.split("\n").map((s) => s.trim()).filter(Boolean),
      capitulos: caps, termos: [...form.querySelectorAll(".marca-termo:checked")].map((c) => c.value),
      transcricao: $("a-transcricao").value.trim() || undefined, publicada: $("a-publicada").checked,
    };
    const r = await tentar(() => (a ? chamar("PUT", `api/conteudo/aulas/${a.slug}`, corpo) : chamar("POST", "api/conteudo/aulas", corpo)),
      a ? "Videoaula salva." : "Videoaula criada. Agora você pode enviar o vídeo, as legendas e a janela de LIBRAS.");
    if (r) { await carregarAulas(); editarAula(r.slug); }
  });
  alvo.replaceChildren(el("h2", { text: a ? `Editando: ${a.title}` : "Nova videoaula" }), form);
  if (a) alvo.append(midiaAula(a));
  alvo.scrollIntoView({ behavior: "auto", block: "start" });
}

function midiaAula(a) {
  const recarregar = async (fn, ok) => { const r = await tentar(fn, ok); if (r) { await carregarAulas(); editarAula(a.slug); } };
  const arquivo = (id, aceita) => el("input", { type: "file", id, accept: aceita });
  const sec = el("section", { class: "editor", "aria-labelledby": "h-midia" }, el("h3", { id: "h-midia", text: "Vídeos e legendas" }),
    el("p", { class: "ajuda", text: "Vídeos MP4 de até 100 MB. Legendas em WebVTT (.vtt). Todo vídeo da janela de LIBRAS entra como provisório." }));

  const v = el("div", { class: "midia-estado" }, el("p", {}, el("strong", { text: "Vídeo da aula: " }), a.video.label));
  const fv = arquivo("f-video", "video/mp4");
  v.append(campo("f-video", "Enviar ou trocar o vídeo da aula", fv),
    botao("Enviar vídeo", () => fv.files[0] ? recarregar(() => enviarArquivo(`api/conteudo/aulas/${a.slug}/video`, fv.files[0]), "Vídeo da aula enviado.") : status("Escolha um arquivo MP4.", true), "botao"));
  if (a.video.video_url) v.append(" ", botao("Remover vídeo (e legendas)", () => recarregar(() => chamar("DELETE", `api/conteudo/aulas/${a.slug}/video`), "Vídeo removido.")));
  sec.append(v);

  const l = el("div", { class: "midia-estado" }, el("p", {}, el("strong", { text: "Legendas: " }), a.video.captions_url ? "enviadas." : "ainda não enviadas."));
  const fl = arquivo("f-legendas", ".vtt,text/vtt");
  l.append(campo("f-legendas", "Enviar legendas (WebVTT)", fl),
    botao("Enviar legendas", () => fl.files[0] ? recarregar(() => enviarArquivo(`api/conteudo/aulas/${a.slug}/legendas`, fl.files[0]), "Legendas enviadas.") : status("Escolha um arquivo .vtt.", true), "botao"));
  if (a.video.captions_url) l.append(" ", botao("Remover legendas", () => recarregar(() => chamar("DELETE", `api/conteudo/aulas/${a.slug}/legendas`), "Legendas removidas.")));
  if (!a.video.video_url) l.append(el("p", { class: "ajuda", text: "Envie o vídeo da aula antes das legendas." }));
  sec.append(l);

  const admin = usuario.perfil === "administrador";
  const j = el("div", { class: "midia-estado" }, el("p", {}, el("strong", { text: "Janela de LIBRAS: " }), a.libras.label,
    a.libras.status === "validado" ? ` (validado por ${a.libras.validated_by}, ${a.libras.validator_label})` : ""));
  const fj = arquivo("f-libras", "video/mp4");
  j.append(campo("f-libras", "Enviar ou trocar o vídeo da janela de LIBRAS", fj),
    botao("Enviar como provisório", () => fj.files[0] ? recarregar(() => enviarArquivo(`api/conteudo/aulas/${a.slug}/libras`, fj.files[0], { estado: "provisorio" }), "Janela de LIBRAS enviada como provisória.") : status("Escolha um arquivo MP4.", true), "botao"));
  if (a.libras.video_url) {
    if (admin) {
      const por = entrada("v-por", "", "text", { maxlength: "120" });
      const perfil = escolha("v-perfil", [["pessoa_surda", "Pessoa surda"], ["especialista_libras", "Especialista em LIBRAS"], ["ambos", "Pessoa surda e especialista em LIBRAS"]]);
      j.append(el("fieldset", {}, el("legend", { text: "Registrar validação (somente administrador)" }),
        campo("v-por", "Nome de quem validou", por), campo("v-perfil", "Perfil de quem validou", perfil),
        botao("Marcar como validada", () => recarregar(() => chamar("PUT", `api/conteudo/aulas/${a.slug}/libras`,
          { estado: "validado", validado_por: por.value, perfil_validador: perfil.value }), "Validação registrada."), "botao")));
      if (a.libras.status === "validado") j.append(botao("Voltar para provisório", () => recarregar(() => chamar("PUT", `api/conteudo/aulas/${a.slug}/libras`, { estado: "provisorio" }), "Janela marcada como provisória.")));
    } else {
      j.append(el("p", { class: "ajuda", text: "Só o administrador da instituição registra que a janela de LIBRAS foi validada por pessoas surdas e especialistas." }));
    }
    j.append(" ", botao("Remover janela de LIBRAS", () => recarregar(() => chamar("DELETE", `api/conteudo/aulas/${a.slug}/libras`), "Janela de LIBRAS removida.")));
  }
  sec.append(j);
  return sec;
}

// ================================================================== QUIZZES
async function carregarQuizzes() {
  const lista = await chamar("GET", "api/conteudo/quizzes");
  $("painel-quizzes").replaceChildren(
    el("p", {}, botao("Novo quiz", () => editarQuiz(null), "botao")),
    el("div", { class: "rolagem" }, el("table", { class: "tabela" }, el("caption", { text: "Quizzes que você pode ver" }),
      el("thead", {}, el("tr", {}, ...["Quiz", "Sistema", "Perguntas", "Situação", "Origem", "Ações"].map((h) => el("th", { scope: "col", text: h })))),
      el("tbody", {}, ...lista.map((q) => el("tr", {},
        el("td", { text: q.title }), el("td", { text: q.system.name }), el("td", { text: String(q.question_count) }), el("td", {}, seloPub(q.published)),
        el("td", { text: q.origin === "plataforma" ? "Plataforma (somente leitura)" : "Sua instituição" }),
        el("td", {}, ...(q.can_edit ? [botao("Editar", () => editarQuiz(q.slug)), " ", botao("Excluir", () => excluirQuiz(q)), " "] : []),
          el("a", { class: "mini", href: `quizzes.html#/quiz/${q.slug}`, text: "Abrir" }))))))),
    el("div", { id: "editor-quiz" }));
}

async function excluirQuiz(q) {
  if (!confirm(`Excluir o quiz "${q.title}", com todas as perguntas? Os resultados já registrados nos painéis continuam.`)) return;
  if (await tentar(() => chamar("DELETE", `api/conteudo/quizzes/${q.slug}`), "Quiz excluído.")) carregarQuizzes();
}

async function editarQuiz(slug) {
  let q = null;
  if (slug) q = await tentar(() => chamar("GET", `api/conteudo/quizzes/${slug}`));
  if (slug && !q) return;
  const alvo = $("editor-quiz");
  const form = el("form", { class: "editor", id: "form-quiz", novalidate: true },
    campo("q-titulo", "Título", entrada("q-titulo", q?.title, "text", { maxlength: "120" })),
    campo("q-descricao", "Descrição", area("q-descricao", q?.description, 3)),
    campo("q-sistema", "Sistema do corpo", escolha("q-sistema", opcoesSistema(), q?.system.slug)),
    campo("q-aula", "Videoaula relacionada (opcional)", escolha("q-aula", [["", "Nenhuma"], ...aulasLista.map((l) => [l.slug, l.title])], q?.lesson?.slug || "")),
    campo("q-aprovacao", "Nota de aprovação (%)", entrada("q-aprovacao", String(q?.pass_percent ?? 60), "number", { min: "0", max: "100" })),
    marcador("q-embaralhar", "Embaralhar a ordem das perguntas e das opções", q ? q.shuffle : true),
    marcador("q-publicado", "Publicar para os estudantes da instituição (precisa de pelo menos uma pergunta)", q?.published));
  form.append(el("p", {}, el("button", { type: "submit", class: "botao", text: q ? "Salvar quiz" : "Criar quiz" }), " ", botao("Fechar editor", () => alvo.replaceChildren(), "botao secundario")));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const corpo = { titulo: $("q-titulo").value, descricao: $("q-descricao").value, sistema: $("q-sistema").value, aula: $("q-aula").value || null,
      aprovacao: Number($("q-aprovacao").value), embaralhar: $("q-embaralhar").checked, publicado: $("q-publicado").checked };
    const r = await tentar(() => (q ? chamar("PUT", `api/conteudo/quizzes/${q.slug}`, corpo) : chamar("POST", "api/conteudo/quizzes", corpo)),
      q ? "Quiz salvo." : "Quiz criado. Agora adicione as perguntas.");
    if (r) { await carregarQuizzes(); editarQuiz(r.slug); }
  });
  alvo.replaceChildren(el("h2", { text: q ? `Editando: ${q.title}` : "Novo quiz" }), form);
  if (q) alvo.append(secaoPerguntas(q));
  alvo.scrollIntoView({ behavior: "auto", block: "start" });
}

function secaoPerguntas(q) {
  const raiz = el("section", { class: "editor", "aria-labelledby": "h-perg" }, el("h3", { id: "h-perg", text: `Perguntas (${q.questions.length})` }));
  const recarregar = async (fn, ok) => { const r = await tentar(fn, ok); if (r) { await carregarQuizzes(); editarQuiz(q.slug); } };
  if (!q.questions.length) raiz.append(el("p", { class: "ajuda", text: "Este quiz ainda não tem perguntas." }));
  const ol = el("ol", {});
  for (const p of q.questions) {
    const certas = p.options.filter((o) => p.correct.includes(o.id)).map((o) => (p.option_names ? p.option_names[String(o.id)] : o.text)).join("; ");
    ol.append(el("li", { class: "linha-item" }, el("strong", { text: p.prompt }), el("br"), el("span", { class: "ajuda", text: `${p.media_mode ? "Sinal, termo e 3D" : p.kind_label} · Correta: ${certas} · LIBRAS: ${p.libras.status === "sem_video" ? "não gravada" : p.libras.status === "validado" ? "validada" : "provisória"}${p.show_sign ? " · reconhecer o sinal" : ""}` }),
      el("div", { class: "acoes" }, botao("Editar pergunta", () => formPergunta(q, p, raiz)),
        botao("Excluir pergunta", () => { if (confirm("Excluir esta pergunta?")) recarregar(() => chamar("DELETE", `api/conteudo/quizzes/${q.slug}/perguntas/${p.id}`), "Pergunta excluída."); }))));
  }
  raiz.append(ol, el("p", {}, botao("Nova pergunta", () => formPergunta(q, null, raiz), "botao")), el("div", { id: "editor-pergunta" }));
  return raiz;
}

function formPergunta(q, p, raiz) {
  const alvo = raiz.querySelector("#editor-pergunta");
  const ehVF = () => tipo.value === "verdadeiro_falso";
  let ops = p && p.kind !== "verdadeiro_falso" && !p.media_mode ? p.options.map((o) => ({ texto: o.text, correta: p.correct.includes(o.id) })) : [{ texto: "", correta: true }, { texto: "", correta: false }];
  const listaOps = el("div", { id: "lista-ops" });
  const lerOps = () => { ops = [...listaOps.querySelectorAll(".linha-item")].map((d) => ({ texto: d.querySelector(".op-texto").value, correta: d.querySelector(".op-certa").checked })); };
  const desenhar = () => listaOps.replaceChildren(...ops.map((o, i) => {
    const t = entrada(`op-t-${i}`, o.texto, "text", { class: "op-texto", maxlength: "200" });
    const c = el("input", { type: "checkbox", id: `op-c-${i}`, class: "op-certa" }); c.checked = o.correta;
    return el("div", { class: "linha-item" }, campo(`op-t-${i}`, `Opção ${i + 1}`, t), el("label", { class: "repetir", for: `op-c-${i}` }, c, el("span", { text: "Esta opção está correta" })),
      botao("Remover opção", () => { lerOps(); if (ops.length > 2) ops.splice(i, 1); desenhar(); }));
  }));
  desenhar();
  const vf = el("fieldset", { id: "grupo-vf" }, el("legend", { text: "A afirmação do enunciado é:" }),
    el("label", { class: "repetir" }, el("input", { type: "radio", name: "vf", id: "vf-v", value: "v" }), el("span", { text: "Verdadeira" })),
    el("label", { class: "repetir" }, el("input", { type: "radio", name: "vf", id: "vf-f", value: "f" }), el("span", { text: "Falsa" })));
  const blocoOps = el("fieldset", { id: "grupo-ops" }, el("legend", { text: "Opções de resposta" }), listaOps,
    el("p", {}, botao("Adicionar opção", () => { lerOps(); if (ops.length < 8) ops.push({ texto: "", correta: false }); desenhar(); })));
  const tipo = escolha("p-tipo", [["unica", "Escolha uma resposta"], ["multipla", "Marque todas as corretas"], ["verdadeiro_falso", "Verdadeiro ou falso"],
    ["sinal_termo", "Sinal e termo: vê o sinal em LIBRAS, escolhe o termo"], ["termo_sinal", "Sinal e termo: lê o termo, escolhe o sinal em LIBRAS"],
    ["avatar_termo", "Avatar 3D: vê o avatar indicar uma região, escolhe o termo"], ["avatar_modelo", "Avatar 3D: vê o avatar, escolhe o modelo 3D com a estrutura destacada"],
    ["modelo_avatar", "Modelo 3D: vê a estrutura destacada, escolhe a animação do avatar"],
    ["modelo_termo", "Modelo 3D: vê a estrutura destacada, escolhe o termo"], ["modelo_sinal", "Modelo 3D: vê a estrutura destacada, escolhe o sinal em LIBRAS"],
    ["sinal_imagem", "Imagem: vê o sinal em LIBRAS, escolhe a imagem"], ["imagem_sinal", "Imagem: vê a imagem, escolhe o sinal em LIBRAS"]], p?.media_mode || p?.kind);
  const ehAssoc = () => !["unica", "multipla", "verdadeiro_falso"].includes(tipo.value);
  const nomes = new Set(p?.option_names ? Object.values(p.option_names) : []);
  const dist = el("fieldset", { id: "grupo-dist" }, el("legend", { text: "Alternativas erradas (termos do glossário)" }),
    el("p", { class: "ajuda", text: "O termo escolhido acima é a resposta certa. Marque de 1 a 7 termos para as alternativas erradas. Cada termo precisa ter o que a pergunta usa: sinal, imagem ou estrutura no atlas 3D." }),
    el("div", { class: "termos-marcar" }, ...termos.map((t, i) => {
      const c = el("input", { type: "checkbox", id: `dist-${i}`, value: t.slug, class: "marca-dist" });
      c.checked = nomes.has(t.name) && t.slug !== p?.term?.slug;
      return el("label", { for: `dist-${i}` }, c, el("span", { text: t.name }));
    })));
  const mostrar = () => { vf.hidden = !ehVF(); blocoOps.hidden = ehVF() || ehAssoc(); dist.hidden = !ehAssoc(); };
  tipo.addEventListener("change", mostrar);
  const form = el("form", { class: "editor", id: "form-pergunta", novalidate: true }, el("h4", { text: p ? "Editar pergunta" : "Nova pergunta" }),
    campo("p-tipo", "Tipo de pergunta", tipo), campo("p-enunciado", "Enunciado", area("p-enunciado", p?.prompt, 3)), vf, blocoOps, dist,
    campo("p-explicacao", "Explicação da resposta (aparece depois da correção)", area("p-explicacao", p?.explanation, 3)),
    campo("p-termo", "Termo do glossário (revisão e sinal)", escolha("p-termo", [["", "Nenhum"], ...termos.map((t) => [t.slug, t.name])], p?.term?.slug || ""),
      "Depois de responder, o estudante vê o sinal deste termo em LIBRAS, com a situação do sinal."),
    marcador("p-mostrar-sinal", "Mostrar o sinal do termo no enunciado (pergunta de reconhecer o sinal)", p?.show_sign));
  form.querySelector("#p-mostrar-sinal").closest(".campo").append(el("p", { class: "ajuda", text: "Só funciona se o termo tiver um sinal provisório ou validado no glossário. Vídeo de demonstração não pode ser usado. Escreva no enunciado algo como “Qual termo este sinal representa?” e não cite o nome do termo." }));
  form.append(el("p", {}, el("button", { type: "submit", class: "botao", text: "Salvar pergunta" }), " ", botao("Cancelar", () => alvo.replaceChildren(), "botao secundario")));
  if (p?.kind === "verdadeiro_falso") (p.correct[0] === p.options[0].id ? form.querySelector("#vf-v") : form.querySelector("#vf-f")).checked = true;
  mostrar();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    lerOps();
    const corpo = { tipo: $("p-tipo").value, enunciado: $("p-enunciado").value, explicacao: $("p-explicacao").value, termo: $("p-termo").value || null, mostrar_sinal: $("p-mostrar-sinal").checked };
    if (ehAssoc()) { corpo.midia = tipo.value; corpo.tipo = "unica"; corpo.distratores = [...form.querySelectorAll(".marca-dist:checked")].map((c) => c.value); }
    else if (ehVF()) corpo.verdadeiro = form.querySelector("#vf-v").checked ? true : form.querySelector("#vf-f").checked ? false : null;
    else corpo.opcoes = ops;
    const r = await tentar(() => (p ? chamar("PUT", `api/conteudo/quizzes/${q.slug}/perguntas/${p.id}`, corpo) : chamar("POST", `api/conteudo/quizzes/${q.slug}/perguntas`, corpo)), "Pergunta salva.");
    if (r) { await carregarQuizzes(); editarQuiz(q.slug); }
  });
  alvo.replaceChildren(form);
  if (p) alvo.append(midiaPergunta(q, p));
  form.scrollIntoView({ block: "nearest" });
}

// Pergunta interpretada em LIBRAS: mesmas regras da janela de LIBRAS das aulas (provisória; só o administrador valida).
function midiaPergunta(q, p) {
  const base = `api/conteudo/quizzes/${q.slug}/perguntas/${p.id}/libras`;
  const recarregar = async (fn, ok) => { const r = await tentar(fn, ok); if (r) { await carregarQuizzes(); editarQuiz(q.slug); } };
  const admin = usuario.perfil === "administrador";
  const l = p.libras;
  const sec = el("section", { class: "editor", "aria-labelledby": "h-pl" }, el("h4", { id: "h-pl", text: "Esta pergunta em LIBRAS" }),
    el("p", {}, el("strong", { text: "Situação: " }), l.label, l.status === "validado" ? ` (validado por ${l.validated_by}, ${l.validator_label})` : ""),
    el("p", { class: "ajuda", text: "Envie um vídeo MP4 com a pergunta interpretada em LIBRAS. Ele aparece junto do enunciado. Entra sempre como provisório." }));
  const f = el("input", { type: "file", id: "pl-arquivo", accept: "video/mp4" });
  sec.append(campo("pl-arquivo", "Vídeo da pergunta em LIBRAS", f),
    botao("Enviar como provisório", () => f.files[0] ? recarregar(() => enviarArquivo(base, f.files[0], { estado: "provisorio" }), "Pergunta em LIBRAS enviada como provisória.") : status("Escolha um arquivo MP4.", true), "botao"));
  if (l.video_url) {
    if (admin) {
      const por = entrada("pl-por", "", "text", { maxlength: "120" });
      const perfil = escolha("pl-perfil", [["pessoa_surda", "Pessoa surda"], ["especialista_libras", "Especialista em LIBRAS"], ["ambos", "Pessoa surda e especialista em LIBRAS"]]);
      sec.append(el("fieldset", {}, el("legend", { text: "Registrar validação (somente administrador)" }), campo("pl-por", "Nome de quem validou", por), campo("pl-perfil", "Perfil de quem validou", perfil),
        botao("Marcar como validada", () => recarregar(() => chamar("PUT", base, { estado: "validado", validado_por: por.value, perfil_validador: perfil.value }), "Validação registrada."), "botao")));
      if (l.status === "validado") sec.append(botao("Voltar para provisória", () => recarregar(() => chamar("PUT", base, { estado: "provisorio" }), "Marcada como provisória.")));
    } else {
      sec.append(el("p", { class: "ajuda", text: "Só o administrador da instituição registra a validação por pessoas surdas e especialistas." }));
    }
    sec.append(" ", botao("Remover vídeo", () => recarregar(() => chamar("DELETE", base), "Vídeo removido.")));
  }
  return sec;
}

// ================================================================== início
function abrirAba(qual) {
  $("aba-aulas").setAttribute("aria-pressed", String(qual === "aulas"));
  $("aba-quizzes").setAttribute("aria-pressed", String(qual === "quizzes"));
  $("painel-aulas").hidden = qual !== "aulas";
  $("painel-quizzes").hidden = qual !== "quizzes";
  status("");
  announce(qual === "aulas" ? "Videoaulas" : "Quizzes");
}

(async function init() {
  $("carregando").hidden = false;
  usuario = ESTATICO ? null : await quemSou();
  $("carregando").hidden = true;
  if (!usuario || !["professor", "administrador"].includes(usuario.perfil)) {
    $("sem-acesso").hidden = false;
    if (ESTATICO) $("sem-acesso").querySelector("p").textContent = "A gestão de conteúdo funciona só na versão com servidor (contas de professor e administrador). Aqui você pode ver as videoaulas e os quizzes publicados.";
    return;
  }
  [sistemas, termos] = await Promise.all([api("/api/systems"), api("/api/terms")]);
  $("area").hidden = false;
  $("aba-aulas").addEventListener("click", () => abrirAba("aulas"));
  $("aba-quizzes").addEventListener("click", () => abrirAba("quizzes"));
  await carregarAulas();
  await carregarQuizzes();
})();
