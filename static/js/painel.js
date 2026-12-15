// Painéis do estudante, do professor e do administrador institucional (Sprint 5).
// Em servidor: dados reais da conta conectada. Na versão estática: exemplos com dados FICTÍCIOS (?demo=perfil).
import { $, el, ESTATICO, enviar, announce } from "./common.js?v=0.8.1";
import { graficoLinha, graficoBarrasVertical, barras, tabela } from "./charts.js?v=0.8.1";

const DEMO = ESTATICO ? (new URLSearchParams(location.search).get("demo") || "estudante") : null;
const raiz = $("painel");

// ------------------------------------------------------------------ acesso a dados
async function dados(chave, url) {
  const r = await fetch(DEMO ? `api/demo/${chave}.json` : url);
  if (r.status === 401) throw Object.assign(new Error("sem login"), { semLogin: true });
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(corpo.error || `Erro ${r.status}`);
  return corpo;
}

// -------------------------------------------------------------------- utilidades
const cartao = (valor, rotulo) => el("div", { class: "cartao" }, el("p", { class: "num", text: String(valor) }), el("p", { text: rotulo }));
const cartoes = (...c) => el("div", { class: "cartoes" }, ...c);
const secao = (id, titulo, ...filhos) => el("section", { class: "bloco", "aria-labelledby": id }, el("h2", { id, text: titulo }), ...filhos);
const vazio = (msg) => el("p", { class: "ajuda", text: msg });
const dataBr = (iso) => (iso ? new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) : "—");
const dataHora = (iso) => (iso ? new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "nunca");
const pct = (v) => (v === null || v === undefined ? "—" : `${v}%`);
const status = (msg, erro = false) => {
  const s = $("status-acao");
  if (!s) return;
  s.textContent = msg;
  s.className = erro ? "erro" : "ok";
  s.hidden = !msg;
  announce(msg);
};

function detalhes(titulo, tabelaEl) {
  return el("details", { class: "dados" }, el("summary", { text: titulo }), tabelaEl);
}

// ------------------------------------------------------------------- estudante
function viewEstudante(d) {
  const r = d.resumo;
  const f = el("div", {});
  f.append(secao("h-res", "Seu resumo", cartoes(
    cartao(r.termos, "termos do glossário vistos"), cartao(r.estruturas, "estruturas do atlas vistas"),
    cartao(r.atividades, "atividades concluídas"), cartao(pct(r.media), "média nas atividades"))));
  const ap = d.aprendizagem;
  if (ap) {
    const sec = secao("h-apr", "Videoaulas e quizzes", cartoes(
      cartao(`${ap.aulas_concluidas}/${ap.aulas_total}`, "videoaulas concluídas"), cartao(`${ap.quizzes_aprovados}/${ap.quizzes_total}`, "quizzes aprovados"),
      cartao(ap.tentativas, "tentativas em quizzes")));
    if (ap.continuar.length) {
      sec.append(el("h3", { text: "Continuar de onde parou" }), el("ul", { class: "links" }, ...ap.continuar.map((c) =>
        el("li", {}, el("a", { href: c.link, text: c.title }), el("span", { class: "ajuda", text: ` — parou em ${c.posicao_label}` })))));
    }
    sec.append(el("p", {}, el("a", { class: "botao", href: "aulas.html", text: "Ver videoaulas" }), " ", el("a", { class: "botao secundario", href: "quizzes.html", text: "Fazer um quiz" })));
    f.append(sec);
  }
  f.append(secao("h-atalho", "Acesso rápido", el("ul", { class: "links" },
    ...d.atalhos.map((a) => el("li", {}, a.link ? el("a", { href: a.link, text: a.nome }) : el("span", { class: "ajuda", text: a.nome }))))));
  const comTermos = d.por_sistema.filter((s) => s.termos_total > 0);
  f.append(secao("h-prog", "Progresso no glossário por sistema",
    barras(comTermos.map((s) => ({ classe: `sis-${s.slug}`, nome: s.sistema, max: s.termos_total, valor: s.termos_vistos, texto: `${s.termos_vistos} de ${s.termos_total} termos` })))));
  const evo = secao("h-evo", "Evolução nas atividades");
  if (d.evolucao.length) {
    evo.append(graficoLinha({ titulo: "Desempenho por atividade", descricao: `${d.evolucao.length} resultados, do mais antigo ao mais recente, em porcentagem de acertos.`, valores: d.evolucao, unidade: "%" }));
    evo.append(detalhes("Ver os resultados em tabela", tabela("Atividades concluídas", ["Atividade", "Tema", "Pontos", "Data"],
      d.atividades.map((a) => [a.atividade, a.tema, `${a.pontos}/${a.maximo} (${a.percentual}%)`, dataBr(a.em)]))));
  } else {
    evo.append(vazio("Você ainda não concluiu atividades. Faça um quiz e o resultado aparece aqui."), el("p", {}, el("a", { href: "quizzes.html", text: "Ir para os quizzes" })));
  }
  f.append(evo);
  const rec = secao("h-rec", "Acessados recentemente");
  if (d.recentes.length) {
    rec.append(el("ul", { class: "links" }, ...d.recentes.map((e) => el("li", {},
      e.link ? el("a", { href: e.link, text: e.nome }) : e.nome, el("span", { class: "ajuda", text: ` — ${e.tipo === "termo" ? "glossário" : "atlas 3D"}, ${dataHora(e.em)}` })))));
  } else {
    rec.append(vazio("Quando você abrir termos do glossário ou estruturas do atlas, eles aparecem aqui."));
  }
  f.append(rec);
  return f;
}

// -------------------------------------------------------------------- professor
// Quizzes e videoaulas da turma (Sprint 4): média, aprovação e as perguntas que mais derrubam a turma.
async function carregarAtividades(alvo, turma) {
  let a;
  try {
    a = await dados("painel-professor-atividades", `api/painel/professor/atividades${turma ? `?turma=${turma}` : ""}`);
  } catch (err) {
    alvo.replaceChildren(vazio(`Não foi possível carregar as atividades: ${err.message}`));
    return;
  }
  const quizzes = secao("h-quizzes", "Quizzes da turma");
  const comDados = a.quizzes.filter((q) => q.tentativas > 0);
  if (!comDados.length) {
    quizzes.append(vazio("Ainda não há tentativas em quizzes nesta turma."));
  } else {
    quizzes.append(tabela("Desempenho por quiz", ["Quiz", "Tentativas", "Estudantes", "Média", "Aprovados"],
      comDados.map((q) => [q.titulo, q.tentativas, `${q.estudantes} de ${a.estudantes}`, pct(q.media), `${q.aprovados} (nota ${q.aprovacao}%)`])));
    for (const q of comDados) {
      const dif = q.perguntas.filter((p) => p.acertos !== null);
      quizzes.append(detalhes(`Perguntas que mais erram — ${q.titulo}`, tabela("Percentual de acertos por pergunta, da mais difícil para a mais fácil",
        ["Pergunta", "Respostas", "Acertos"], dif.map((p) => [p.enunciado, p.respostas, `${p.acertos}%${p.acertos < 60 ? " — precisa de reforço" : ""}`]))));
    }
  }
  const aulas = secao("h-aulas", "Videoaulas da turma", a.aulas.length
    ? tabela("Progresso nas videoaulas", ["Videoaula", "Concluíram", "Em andamento"], a.aulas.map((x) => [x.titulo, `${x.concluida} de ${a.estudantes}`, x.em_andamento]))
    : vazio("Nenhuma videoaula disponível."));
  alvo.replaceChildren(quizzes, aulas);
}

function viewProfessor(d, aoMudarTurma, titulo = "Painel da turma") {
  const f = el("div", {});
  if (!d.turmas.length) {
    f.append(vazio("Você ainda não é responsável por nenhuma turma. O administrador da instituição pode vincular você a uma turma."));
  } else {
    const sel = el("select", { id: "sel-turma" }, ...d.turmas.map((t) => el("option", { value: String(t.id), text: `${t.nome} (código ${t.codigo})` })));
    sel.value = String(d.turma.id);
    sel.addEventListener("change", () => aoMudarTurma(Number(sel.value)));
    f.append(el("div", { class: "campo" }, el("label", { for: "sel-turma", text: "Turma" }), sel));
    const r = d.resumo;
    f.append(secao("h-tres", titulo, cartoes(cartao(r.estudantes, "estudantes"), cartao(r.ativos_7_dias, "ativos nos últimos 7 dias"),
      cartao(r.atividades, "atividades concluídas"), cartao(pct(r.media), "média da turma"))));
    const ref = secao("h-ref", "Conteúdos que precisam de reforço");
    if (d.reforco.length) {
      ref.append(el("ul", { class: "reforco" }, ...d.reforco.map((x) => el("li", {},
        el("strong", { text: x.tema }), ` — média ${x.media}% em ${x.resultados} resultados `,
        el("span", { class: x.precisa_reforco ? "selo reforco-sim" : "selo ok-selo", text: x.precisa_reforco ? "precisa de reforço" : "adequado" })))));
      ref.append(el("p", { class: "ajuda", text: "Reforço = média abaixo de 60%." }));
    } else {
      ref.append(vazio("Ainda não há resultados de atividades nesta turma."));
    }
    f.append(ref);
    f.append(secao("h-menos", "Sistemas menos acessados no glossário", el("ol", {},
      ...d.menos_acessados.slice(0, 4).map((x) => el("li", { text: `${x.sistema}: ${x.acessos_termos} acessos a termos` })))));
    f.append(secao("h-est", "Estudantes", d.estudantes.length
      ? tabela("Acompanhamento individual", ["Estudante", "Acessos", "Termos vistos", "Estruturas vistas", "Atividades", "Média", "Último acesso"],
        d.estudantes.map((e) => [e.nome, e.acessos, e.termos, e.estruturas, e.atividades, pct(e.media), dataHora(e.ultimo_acesso)]))
      : vazio("Nenhum estudante nesta turma ainda. Compartilhe o código da turma para que eles se cadastrem.")));
  }
  if (d.turma) {
    const alvoAtv = el("div", {});
    f.append(alvoAtv);
    carregarAtividades(alvoAtv, d.turma.id);
  }
  f.append(secao("h-mat", "Materiais disponíveis na plataforma",
    tabela("Conteúdos por sistema", ["Sistema", "Termos no glossário", "Estruturas no atlas"], d.materiais.map((m) => [m.sistema, m.termos, m.estruturas])),
    el("p", {}, el("a", { href: "atlas.html", text: "Abrir o atlas 3D" }), " · ", el("a", { href: "glossario.html", text: "Abrir o glossário" }), " · ",
      el("a", { href: "aulas.html", text: "Ver as videoaulas" }), " · ", el("a", { href: "conteudo.html", text: "Criar aulas e quizzes" }))));
  return f;
}

// --------------------------------------------------------------- administrador
function viewAdmin(d, ctx) {
  const f = el("div", {});
  f.append(el("p", { class: "ajuda" }, "Código de cadastro da instituição: ", el("strong", { text: d.instituicao.codigo }),
    " (estudantes podem usá-lo na criação da conta; o código de cada turma é mais específico)."));
  f.append(el("nav", { "aria-label": "Seções do painel administrativo" }, el("ul", { class: "links lado" },
    ...[["h-ind", "Indicadores"], ["h-usu", "Usuários"], ["h-tur", "Turmas"], ["h-des", "Desempenho"], ["h-msg", "Mensagens"], ["h-con", "Conteúdos"]]
      .map(([id, t]) => el("li", {}, el("a", { href: `#${id}`, text: t }))))));
  // indicadores
  const u = d.usuarios;
  const ind = secao("h-ind", "Indicadores de utilização", cartoes(
    cartao(u.estudantes, "estudantes"), cartao(u.professores, "professores"), cartao(u.administradores, "administradores"),
    cartao(u.ativos_30_dias, "usuários ativos em 30 dias"), cartao(d.total_acessos, "acessos em 14 dias")));
  ind.append(graficoBarrasVertical({ titulo: "Acessos por dia", descricao: `Total de ${d.total_acessos} acessos nos últimos 14 dias.`,
    itens: d.acessos_por_dia.map((x) => ({ valor: x.acessos, rotulo: dataBr(x.dia) })) }));
  ind.append(detalhes("Ver acessos por dia em tabela", tabela("Acessos por dia", ["Dia", "Acessos"], d.acessos_por_dia.map((x) => [dataBr(x.dia), x.acessos]))));
  ind.append(el("h3", { text: "Termos mais acessados" }));
  ind.append(d.mais_acessados.length ? el("ol", {}, ...d.mais_acessados.map((t) => el("li", {}, el("a", { href: t.link, text: t.termo }), ` — ${t.acessos} acessos`))) : vazio("Ainda não há acessos registrados."));
  f.append(ind);
  // usuários
  const usu = secao("h-usu", "Usuários e permissões");
  usu.append(ctx.areaUsuarios, ctx.areaUsuarios2);
  f.append(usu);
  // turmas
  const tur = secao("h-tur", "Instituição e turmas");
  tur.append(ctx.areaTurmas);
  f.append(tur);
  f.append(secao("h-des", "Desempenho das turmas", ctx.areaDesempenho));
  f.append(secao("h-msg", "Mensagens e suporte", d.feedback_pendente ? el("p", { text: `${d.feedback_pendente} mensagem(ns) aguardando resposta.` }) : el("p", { class: "ajuda", text: "Nenhuma mensagem pendente." }), ctx.areaMensagens));
  const c = d.conteudo;
  f.append(secao("h-con", "Conteúdos", el("p", { text: `${c.termos} termos no glossário: ${c.com_sinal_validado} com sinal validado, ${c.com_sinal_provisorio} com sinal provisório e ${c.apenas_demonstracao} apenas com vídeo de demonstração ou sem vídeo.` }),
    el("p", {}, el("a", { href: "admin.html", text: "Abrir a gestão do glossário" }), " (cadastro de termos, envio de vídeos e validação por pessoas surdas e especialistas; exige o token de gestão do servidor).")));
  return f;
}

// ---- áreas de gestão (somente servidor)
function ocultarSeDemo(node, motivo = "Na demonstração as ações estão desativadas.") {
  if (!DEMO) return node;
  node.querySelectorAll("button, input, select, textarea").forEach((x) => { x.disabled = true; });
  node.prepend(el("p", { class: "ajuda", text: motivo }));
  return node;
}

function montarRecuperacoes(pedidos, recarregar) {
  const area = el("div", {}, el("h3", { text: "Pedidos de recuperação de senha" }));
  if (!pedidos.length) { area.append(vazio("Nenhum pedido pendente.")); return area; }
  const ul = el("ul", { class: "mensagens" });
  for (const p of pedidos) {
    const b = el("button", { type: "button", class: "mini", text: "Gerar link", "aria-label": `Gerar link de redefinição para ${p.nome}` });
    b.addEventListener("click", async () => {
      const r = await enviar(`api/gestao/recuperacoes/${p.id}/link`, {});
      if (!r.ok) return status(r.erro, true);
      const url = new URL(r.dados.caminho, location.href).href;
      status(`Link para ${p.nome} (vale ${r.dados.validade_horas} h, uso único; entregue só a ela): ${url}`);
    });
    ul.append(el("li", { class: "mensagem" }, el("p", {}, el("strong", { text: p.nome }), ` — ${p.email}, pediu em ${dataHora(p.em)}`), b));
  }
  area.append(ul);
  return area;
}

async function montarUsuarios(turmas, usuarios, recarregar) {
  const area = el("div", {});
  const novo = el("form", { class: "form", novalidate: true },
    el("h3", { text: "Novo usuário" }),
    el("div", { class: "campo" }, el("label", { for: "nu-nome", text: "Nome" }), el("input", { id: "nu-nome", type: "text", required: true })),
    el("div", { class: "campo" }, el("label", { for: "nu-email", text: "E-mail" }), el("input", { id: "nu-email", type: "email", required: true })),
    el("div", { class: "campo" }, el("label", { for: "nu-perfil", text: "Perfil" }),
      el("select", { id: "nu-perfil" }, el("option", { value: "estudante", text: "Estudante" }), el("option", { value: "professor", text: "Professor" }), el("option", { value: "administrador", text: "Administrador institucional" }))),
    el("div", { class: "campo" }, el("label", { for: "nu-turma", text: "Turma (só estudantes)" }),
      el("select", { id: "nu-turma" }, el("option", { value: "", text: "Sem turma" }), ...turmas.map((t) => el("option", { value: String(t.id), text: t.nome })))),
    el("button", { class: "botao", type: "submit", text: "Criar usuário" }));
  novo.addEventListener("submit", async (e) => {
    e.preventDefault();
    const r = await enviar("api/gestao/usuarios", { nome: $("nu-nome").value, email: $("nu-email").value, perfil: $("nu-perfil").value, turma_id: $("nu-turma").value ? Number($("nu-turma").value) : null });
    if (!r.ok) return status(r.erro, true);
    await recarregar(`Usuário criado. Senha temporária de ${r.dados.nome}: ${r.dados.senha_temporaria} (aparece só agora; a pessoa deverá trocá-la no primeiro acesso).`);
  });
  const linhas = usuarios.map((x) => {
    const acoes = el("td", {},
      el("button", { type: "button", class: "mini", text: x.ativo ? "Desativar" : "Ativar", "aria-label": `${x.ativo ? "Desativar" : "Ativar"} ${x.nome}` }),
      " ", el("button", { type: "button", class: "mini", text: "Senha temporária", "aria-label": `Gerar senha temporária para ${x.nome}` }));
    const [bAtivo, bSenha] = acoes.querySelectorAll("button");
    bAtivo.addEventListener("click", async () => {
      const r = await enviar(`api/gestao/usuarios/${x.id}`, { ativo: !x.ativo }, "PUT");
      if (!r.ok) return status(r.erro, true);
      recarregar(`${x.nome} ${x.ativo ? "desativado(a)" : "ativado(a)"}.`);
    });
    bSenha.addEventListener("click", async () => {
      const r = await enviar(`api/gestao/usuarios/${x.id}/senha-temporaria`, {});
      if (!r.ok) return status(r.erro, true);
      status(`Senha temporária de ${x.nome}: ${r.dados.senha_temporaria} (aparece só agora).`);
    });
    return el("tr", {}, el("td", { text: x.nome }), el("td", { text: x.email }), el("td", { text: x.perfil_nome }), el("td", { text: x.turma || "—" }),
      el("td", { text: x.ativo ? "ativo" : "desativado" }), el("td", { text: dataHora(x.ultimo_acesso) }), acoes);
  });
  const t = el("table", { class: "tabela" }, el("caption", { text: "Usuários da instituição" }),
    el("thead", {}, el("tr", {}, ...["Nome", "E-mail", "Perfil", "Turma", "Situação", "Último acesso", "Ações"].map((c) => el("th", { scope: "col", text: c })))),
    el("tbody", {}, ...linhas));
  area.append(el("div", { class: "rolagem" }, t), novo);
  return area;
}

async function montarTurmas(turmas, professores, recarregar) {
  const area = el("div", {});
  const linhas = turmas.map((t) => {
    const selProf = el("select", { "aria-label": `Professor da turma ${t.nome}` }, el("option", { value: "", text: "Sem professor" }),
      ...professores.map((p) => el("option", { value: String(p.id), text: p.nome })));
    const atual = professores.find((p) => p.nome === t.professor);
    selProf.value = atual ? String(atual.id) : "";
    selProf.addEventListener("change", async () => {
      const r = await enviar(`api/gestao/turmas/${t.id}`, { professor_id: selProf.value ? Number(selProf.value) : null }, "PUT");
      r.ok ? recarregar(`Professor da turma ${t.nome} atualizado.`) : status(r.erro, true);
    });
    const b = el("button", { type: "button", class: "mini", text: t.ativa ? "Encerrar turma" : "Reativar", "aria-label": `${t.ativa ? "Encerrar" : "Reativar"} a turma ${t.nome}` });
    b.addEventListener("click", async () => {
      const r = await enviar(`api/gestao/turmas/${t.id}`, { ativa: !t.ativa }, "PUT");
      r.ok ? recarregar(`Turma ${t.nome} ${t.ativa ? "encerrada" : "reativada"}.`) : status(r.erro, true);
    });
    return el("tr", {}, el("td", { text: t.nome }), el("td", { text: t.codigo }), el("td", {}, selProf), el("td", { text: t.estudantes }), el("td", { text: t.ativa ? "ativa" : "encerrada" }), el("td", {}, b));
  });
  area.append(el("div", { class: "rolagem" }, el("table", { class: "tabela" }, el("caption", { text: "Turmas" }),
    el("thead", {}, el("tr", {}, ...["Turma", "Código", "Professor", "Estudantes", "Situação", "Ações"].map((c) => el("th", { scope: "col", text: c })))), el("tbody", {}, ...linhas))));
  const form = el("form", { class: "form", novalidate: true }, el("h3", { text: "Nova turma" }),
    el("div", { class: "campo" }, el("label", { for: "nt-nome", text: "Nome da turma" }), el("input", { id: "nt-nome", type: "text", required: true })),
    el("div", { class: "campo" }, el("label", { for: "nt-prof", text: "Professor" }),
      el("select", { id: "nt-prof" }, el("option", { value: "", text: "Definir depois" }), ...professores.map((p) => el("option", { value: String(p.id), text: p.nome })))),
    el("button", { class: "botao", type: "submit", text: "Criar turma" }));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const r = await enviar("api/gestao/turmas", { nome: $("nt-nome").value, professor_id: $("nt-prof").value ? Number($("nt-prof").value) : null });
    r.ok ? recarregar(`Turma criada. Código para os estudantes: ${r.dados.codigo}`) : status(r.erro, true);
  });
  area.append(form);
  return area;
}

function montarMensagens(msgs, recarregar) {
  if (!msgs.length) return vazio("Nenhuma mensagem recebida.");
  const ul = el("ul", { class: "mensagens" });
  for (const m of msgs) {
    const resp = el("textarea", { id: `rs-${m.id}`, rows: "2", maxlength: "2000" });
    resp.value = m.resposta || "";
    const sit = el("select", { id: `ss-${m.id}` }, ...[["aberto", "Aberta"], ["em_andamento", "Em andamento"], ["respondido", "Respondida"]].map(([v, t]) => el("option", { value: v, text: t })));
    sit.value = m.status;
    const b = el("button", { type: "button", class: "mini", text: "Salvar", "aria-label": `Salvar resposta da mensagem ${m.id}` });
    b.addEventListener("click", async () => {
      const r = await enviar(`api/gestao/feedback/${m.id}`, { status: sit.value, resposta: resp.value || undefined }, "PUT");
      r.ok ? recarregar("Mensagem atualizada.") : status(r.erro, true);
    });
    ul.append(el("li", { class: "mensagem" }, el("p", {}, el("strong", { text: `${m.tipo_nome}` }), ` — ${m.autor || "visitante"}, ${dataHora(m.em)}`),
      el("p", { text: m.mensagem }), m.contato ? el("p", { class: "ajuda", text: `Contato: ${m.contato}` }) : "",
      el("div", { class: "campo" }, el("label", { for: `rs-${m.id}`, text: "Resposta" }), resp),
      el("div", { class: "campo" }, el("label", { for: `ss-${m.id}`, text: "Situação" }), sit), b));
  }
  return ul;
}

// ------------------------------------------------------------------ conta
function areaConta(u) {
  const d = el("details", { class: "conta" }, el("summary", { text: "Minha conta" }));
  const forma = el("form", { class: "form", novalidate: true }, el("h3", { text: "Trocar senha" }),
    el("div", { class: "campo" }, el("label", { for: "ts-atual", text: "Senha atual" }), el("input", { id: "ts-atual", type: "password", autocomplete: "current-password" })),
    el("div", { class: "campo" }, el("label", { for: "ts-nova", text: "Nova senha (mínimo de 8 caracteres)" }), el("input", { id: "ts-nova", type: "password", autocomplete: "new-password" })),
    el("button", { class: "botao", type: "submit", text: "Trocar senha" }));
  forma.addEventListener("submit", async (e) => {
    e.preventDefault();
    const r = await enviar("api/conta/senha", { atual: $("ts-atual").value, nova: $("ts-nova").value });
    if (!r.ok) return status(r.erro, true);
    status("Senha alterada.");
    if (u.trocar_senha) location.reload();
  });
  const perfil = el("form", { class: "form", novalidate: true }, el("h3", { text: "Meus dados" }),
    el("div", { class: "campo" }, el("label", { for: "pf-nome", text: "Nome" }), el("input", { id: "pf-nome", type: "text", value: u.nome, autocomplete: "name" })),
    el("button", { class: "botao", type: "submit", text: "Salvar nome" }),
    el("p", {}, el("a", { href: "api/conta/meus-dados", download: "meus-dados-anatomilibras.json", text: "Baixar uma cópia dos meus dados" }),
      " · ", el("a", { href: "privacidade.html", text: "Aviso de privacidade" })));
  perfil.addEventListener("submit", async (e) => {
    e.preventDefault();
    const r = await enviar("api/conta", { nome: $("pf-nome").value }, "PUT");
    r.ok ? (status("Nome atualizado."), location.reload()) : status(r.erro, true);
  });
  const del = el("form", { class: "form", novalidate: true }, el("h3", { text: "Excluir minha conta" }),
    el("p", { class: "ajuda", text: "Apaga a conta e todo o histórico de acessos e resultados. Não dá para desfazer." }),
    el("div", { class: "campo" }, el("label", { for: "ex-senha", text: "Confirme com sua senha" }), el("input", { id: "ex-senha", type: "password", autocomplete: "current-password" })),
    el("button", { class: "botao perigo", type: "submit", text: "Excluir minha conta" }));
  del.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!confirm("Excluir a conta e todo o histórico? Esta ação não pode ser desfeita.")) return;
    const r = await enviar("api/conta", { senha: $("ex-senha").value }, "DELETE");
    r.ok ? (location.href = "entrar.html") : status(r.erro, true);
  });
  d.append(perfil, forma, del);
  return d;
}

// ------------------------------------------------------------------- início
function cabecalho(u, titulo) {
  const sair = el("button", { type: "button", class: "mini", text: "Sair" });
  sair.addEventListener("click", async () => { await enviar("api/conta/sair", {}); location.href = "entrar.html"; });
  return el("div", {}, el("h1", { id: "titulo", tabindex: "-1", text: titulo }),
    el("p", { class: "ajuda" }, `${u.nome} · ${u.perfil_nome} · ${u.instituicao}${u.turma ? " · " + u.turma : ""} `, DEMO ? "" : sair),
    el("p", { id: "status-acao", role: "status", hidden: true }));
}

const TITULOS = { estudante: "Painel do estudante", professor: "Painel do professor", administrador: "Painel administrativo" };

async function montar(perfil, u) {
  raiz.replaceChildren(cabecalho(u, TITULOS[perfil]));
  const conteudo = el("div", {});
  raiz.append(conteudo);
  if (!DEMO) raiz.append(areaConta(u));
  const carregar = async (aviso) => {
    try {
      if (perfil === "estudante") {
        conteudo.replaceChildren(viewEstudante(await dados("painel-estudante", "api/painel/estudante")));
      } else if (perfil === "professor") {
        const abrir = async (turma) => {
          const d = await dados("painel-professor", `api/painel/professor${turma ? `?turma=${turma}` : ""}`);
          conteudo.replaceChildren(viewProfessor(d, abrir));
        };
        await abrir(null);
      } else {
        const d = await dados("painel-administrador", "api/painel/administrador");
        const [usuarios, turmas, msgs, pedidos] = await Promise.all([
          dados("usuarios", "api/gestao/usuarios"), dados("turmas", "api/gestao/turmas"), dados("mensagens", "api/gestao/feedback"),
          DEMO ? Promise.resolve([]) : dados("recuperacoes", "api/gestao/recuperacoes")]);
        const professores = usuarios.filter((x) => x.perfil === "professor" && x.ativo);
        const areaDes = el("div", {});
        const abrirDes = async (turma) => {
          const p = await dados("painel-professor", `api/painel/professor${turma ? `?turma=${turma}` : ""}`);
          areaDes.replaceChildren(viewProfessor(p, abrirDes, "Resumo da turma"));
        };
        const ctx = {
          areaUsuarios: ocultarSeDemo((() => { const w = el("div", {}); w.append(montarRecuperacoes(pedidos, carregar)); return w; })()),
          areaUsuarios2: ocultarSeDemo(await montarUsuarios(turmas, usuarios, carregar)),
          areaTurmas: ocultarSeDemo(await montarTurmas(turmas, professores, carregar)),
          areaMensagens: ocultarSeDemo(montarMensagens(msgs, carregar)), areaDesempenho: areaDes,
        };
        await abrirDes(null);
        conteudo.replaceChildren(viewAdmin(d, ctx));
      }
      if (aviso) status(aviso);
    } catch (err) {
      conteudo.replaceChildren(el("p", { class: "erro", role: "alert", text: `Não foi possível carregar o painel: ${err.message}` }));
    }
  };
  await carregar();
}

async function iniciar() {
  $("carregando").hidden = true;
  if (DEMO) {
    const perfis = ["estudante", "professor", "administrador"];
    const perfil = perfis.includes(DEMO) ? DEMO : "estudante";
    const faixa = $("faixa-demo");
    faixa.hidden = false;
    faixa.append(el("p", {}, el("strong", { text: "Dados fictícios de demonstração. " }),
      "Nomes e números foram inventados para mostrar como os painéis funcionam; nenhuma pessoa real aparece aqui. Ver como: "),
      el("ul", { class: "links lado" }, ...perfis.map((p) => el("li", {}, el("a", { href: `painel.html?demo=${p}`, "aria-current": p === perfil ? "page" : null, text: TITULOS[p] })))));
    const u = { nome: perfil === "estudante" ? "Ana Demo" : perfil === "professor" ? "Professor Demo" : "Administradora Demo",
      perfil, perfil_nome: { estudante: "Estudante", professor: "Professor", administrador: "Administrador institucional" }[perfil],
      instituicao: "Instituição de demonstração (dados fictícios)", turma: perfil === "estudante" ? "Anatomia I — Turma A (demonstração)" : null };
    raiz.hidden = false;
    return montar(perfil, u);
  }
  let u;
  try {
    u = await (await fetch("api/conta/eu")).json();
  } catch { u = { autenticado: false }; }
  if (!u.autenticado) { $("sem-acesso").hidden = false; return; }
  raiz.hidden = false;
  if (u.trocar_senha) {
    raiz.replaceChildren(cabecalho(u, "Troque sua senha temporária"), el("p", { text: "Por segurança, defina uma nova senha antes de continuar." }));
    const c = areaConta(u);
    c.open = true;
    raiz.append(c);
    return;
  }
  const perfil = u.perfil === "administrador" ? "administrador" : u.perfil;
  await montar(perfil, u);
  $("titulo")?.focus();
}
iniciar();
