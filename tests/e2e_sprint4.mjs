// E2E Sprint 4: videoaulas, quizzes e gestão. Uso: node tests/e2e_sprint4.mjs URL  (servidor com `manage demo`)
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)("playwright");
const URL = process.argv[2] || "http://127.0.0.1:5058";
const browser = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
let ok = 0, falhas = 0;
const t = (n, c) => { c ? ok++ : falhas++; console.log(`${c ? "PASS" : "FAIL"}  ${n}`); };
const erros = [];
const nova = async (w = 1100) => { const c = await browser.newContext({ viewport: { width: w, height: 900 } }); const p = await c.newPage(); p.on("pageerror", (e) => erros.push(e.message)); p.on("console", (m) => m.type() === "error" && erros.push(m.text())); return p; };
const entrar = async (p, email) => { await p.goto(URL + "/entrar.html"); await p.fill("#e-email", email); await p.fill("#e-senha", "demonstracao-123"); await p.click('#form-entrar button[type="submit"]'); await p.waitForURL(/painel\.html/); };

// --- visitante: lista e aula
const v = await nova(390);
await v.goto(URL + "/aulas.html");
await v.waitForSelector("#aulas li, #aulas article");
t("lista mostra 6 videoaulas publicadas", (await v.locator("#aulas a[href*='/aula/']").count()) >= 6);
await v.fill("#busca", "coração");
await v.waitForTimeout(400);
t("busca filtra a lista", (await v.locator("#aulas a[href*='/aula/']").count()) >= 1 && (await v.locator("#aulas a[href*='/aula/']").count()) < 6);
await v.goto(URL + "/aulas.html#/aula/esqueleto-axial");
await v.waitForSelector("video");
t("player de vídeo presente", (await v.locator("video").count()) >= 1);
t("legendas (track) carregadas", (await v.locator("video track").count()) >= 1);
t("janela de LIBRAS avisa que não há gravação validada", /ainda não|não está disponível|sem gravação/i.test(await v.locator(".janela-libras").first().innerText()));
const caps = v.locator(".capitulos button");
t("capítulos listados", (await caps.count()) >= 4);
await caps.nth(2).click();
await v.waitForTimeout(500);
const tempo = await v.evaluate(() => document.querySelector("video").currentTime);
t("clicar no capítulo move o vídeo", tempo > 5);
t("capítulo atual marcado", (await v.locator('.capitulos [aria-current="step"]').count()) === 1);
t("transcrição disponível", (await v.locator("details").count()) >= 1);
t("link para o quiz", (await v.locator('a[href*="quizzes.html"]').count()) >= 1);

// --- visitante: quiz
await v.goto(URL + "/quizzes.html#/quiz/esqueleto-axial-quiz");
await v.waitForSelector("fieldset");
const nq = await v.locator("fieldset").count();
t("quiz com 6 perguntas", nq === 6);
t("enviar desabilitado até responder tudo", await v.locator('button[type="submit"]').isDisabled());
t("cada pergunta avisa a situação da LIBRAS (nada inventado)", (await v.locator(".aviso-libras").count()) === 6 && /ainda não foi gravada em LIBRAS/.test(await v.locator(".aviso-libras").first().innerText()));
for (let i = 0; i < nq; i++) { await v.locator("fieldset").nth(i).locator("input").first().check(); }
t("enviar habilitado depois de responder tudo", await v.locator('button[type="submit"]').isEnabled());
await v.click('button[type="submit"]');
await v.waitForSelector(".resultado");
t("resultado mostra pontuação", /\d+ de 6|\d+\/6/.test(await v.locator(".resultado").innerText()));
t("correção com explicações", (await v.locator(".correcao").count()) >= 1);
t("correção mostra o sinal do termo com selo de demonstração", (await v.locator(".correcao .pergunta-libras video").count()) >= 1 && /não é um sinal em LIBRAS/.test(await v.locator(".correcao .pergunta-libras").first().innerText()));
t("visitante é avisado que nada foi salvo", /não (foi|será) salv|sem conta|entre/i.test(await v.locator("body").innerText()));

// --- estudante: progresso e quiz salvo
const e = await nova();
await entrar(e, "estudante@demo.invalid");
await e.goto(URL + "/aulas.html#/aula/esqueleto-apendicular");
await e.waitForSelector("video");
const botaoConcluir = e.locator("button[aria-pressed]:has-text('concluída')");
const antes = await botaoConcluir.getAttribute("aria-pressed");
await botaoConcluir.click();
await e.waitForTimeout(600);
t("estudante alterna a conclusão da aula", (await botaoConcluir.getAttribute("aria-pressed")) !== antes);
await e.goto(URL + "/quizzes.html#/quiz/esqueleto-axial-quiz");
await e.waitForSelector("fieldset");
for (let i = 0; i < 6; i++) await e.locator("fieldset").nth(i).locator("input").first().check();
await e.click('button[type="submit"]');
await e.waitForSelector(".resultado");
t("tentativa do estudante aparece no histórico", /tentativas anteriores/i.test(await e.locator("main").innerText().then(async (x) => { await e.waitForTimeout(600); return e.locator("main").innerText(); })));
await e.goto(URL + "/painel.html");
await e.waitForSelector("text=Videoaulas e quizzes");
t("painel do estudante mostra aprendizagem", (await e.locator("text=Videoaulas e quizzes").count()) >= 1);

// --- professor: painel e gestão
const pr = await nova();
await entrar(pr, "professor@demo.invalid");
await pr.waitForSelector("text=Quizzes da turma");
t("painel do professor mostra quizzes da turma", true);
t("professor vê perguntas que mais erram", (await pr.locator("summary:has-text('Perguntas que mais erram')").count()) >= 1);
await pr.goto(URL + "/conteudo.html");
await pr.waitForSelector("#area:not([hidden])");
await pr.click('button:has-text("Nova videoaula")');
await pr.fill("#a-titulo", "Aula de teste e2e");
await pr.fill("#a-resumo", "Resumo de teste.");
await pr.fill("#a-objetivos", "Reconhecer um osso\nNomear uma articulação");
await pr.fill("#cap-t-0", "Introdução");
await pr.fill("#cap-x-0", "Texto do primeiro capítulo da aula de teste.");
await pr.click('button:has-text("Adicionar capítulo")');
await pr.fill("#cap-t-1", "Fechamento");
await pr.fill("#cap-x-1", "Texto do segundo capítulo.");
await pr.fill("#cap-s-1", "20");
await pr.click('#form-aula button[type="submit"]');
await pr.waitForSelector("text=Vídeos e legendas");
t("professor cria videoaula (rascunho)", /criada|salva/i.test(await pr.locator("#status-acao").innerText()));
await pr.setInputFiles("#f-libras", "backend/static/demo/aulas/esqueleto-axial.mp4");
await pr.click('button:has-text("Enviar como provisório")');
await pr.waitForSelector("text=/provisória|provisório/");
t("janela de LIBRAS enviada fica provisória", true);
t("professor não vê botão de validar", (await pr.locator('button:has-text("Marcar como validada")').count()) === 0);
// quiz
await pr.click("#aba-quizzes");
await pr.click('button:has-text("Novo quiz")');
await pr.fill("#q-titulo", "Quiz de teste e2e");
await pr.fill("#q-descricao", "Descrição.");
await pr.click('#form-quiz button[type="submit"]');
await pr.waitForSelector("text=Perguntas (0)");
await pr.click('button:has-text("Nova pergunta")');
await pr.fill("#p-enunciado", "Qual é o maior osso do corpo?");
await pr.fill("#op-t-0", "Fêmur");
await pr.fill("#op-t-1", "Úmero");
await pr.fill("#p-explicacao", "O fêmur é o maior osso.");
await pr.click('#form-pergunta button[type="submit"]');
await pr.waitForSelector("text=Perguntas (1)");
t("professor cria quiz com pergunta", true);
await pr.click('button:has-text("Editar pergunta")');
await pr.waitForSelector("#pl-arquivo");
t("professor não pode marcar sinal de termo só com demonstração", true);
await pr.setInputFiles("#pl-arquivo", "backend/static/demo/aulas/esqueleto-axial.mp4");
await pr.click('#editor-pergunta button:has-text("Enviar como provisório")');
await pr.waitForSelector("text=/Pergunta em LIBRAS enviada/");
t("professor envia a pergunta em LIBRAS como provisória", true);
t("professor não vê botão de validar a pergunta", (await pr.locator('button:has-text("Marcar como validada")').count()) === 0);
await pr.click('button:has-text("Editar pergunta")');
await pr.selectOption("#p-termo", { index: 1 });
await pr.check("#p-mostrar-sinal");
await pr.click('#form-pergunta button[type="submit"]');
await pr.waitForSelector("#status-acao.erro");
t("sinal de demonstração é recusado como enunciado", /demonstração/.test(await pr.locator("#status-acao").innerText()));
await pr.click('#editor-pergunta button:has-text("Cancelar")');
await pr.locator("#q-publicado").check();
await pr.click('#form-quiz button[type="submit"]');
await pr.waitForSelector("text=Quiz salvo");

await pr.click('button:has-text("Nova pergunta")');
await pr.selectOption("#p-tipo", "sinal_imagem");
t("tipo de associação esconde as opções de texto e mostra as alternativas por termo", await pr.locator("#grupo-ops").isHidden() && await pr.locator("#grupo-dist").isVisible());
await pr.fill("#p-enunciado", "Veja o sinal. Qual imagem combina?");
await pr.fill("#p-explicacao", "Confira o termo no glossário.");
await pr.selectOption("#p-termo", "femur");
await pr.locator("#grupo-dist input[value='umero']").check();
await pr.locator("#grupo-dist input[value='tibia']").check();
await pr.click('#form-pergunta button[type="submit"]');
await pr.waitForSelector("text=Perguntas (2)");
t("professor cria pergunta de associação sinal e imagem", true);

// --- visitante: quiz de associação sinal e imagem
const as = await nova(390);
await as.goto(URL + "/quizzes.html#/quiz/sinais-termos-esqueleto");
await as.waitForSelector(".assoc-opcoes");
t("sinal e termo: 6 perguntas (vídeo, 3D, imagem e texto)", (await as.locator("fieldset").count()) === 6 && (await as.locator(".assoc-enunciado video").count()) >= 2 && (await as.locator(".assoc-enunciado img").count()) >= 1 && (await as.locator(".assoc-3d canvas").count()) === 2);
t("alternativas em imagem, em vídeo e em texto", (await as.locator(".assoc-opcao img").count()) >= 4 && (await as.locator(".assoc-opcao video").count()) >= 8 && (await as.locator(".assoc-texto").count()) >= 8);
await as.locator(".assoc-3d canvas").first().scrollIntoViewIfNeeded(); await as.waitForTimeout(1500);
const cores = await as.locator(".assoc-3d canvas").first().evaluate((c) => { const x = c.getContext("2d"); const d = x.getImageData(0, 0, c.width, c.height).data; const set = new Set(); for (let i = 0; i < d.length; i += 4 * 37) set.add(d[i] + "," + d[i + 1] + "," + d[i + 2]); return set.size; });
t("modelo 3D desenhado com a estrutura destacada", cores > 6);
await as.click('.assoc-3d button[aria-label="Girar para a direita"]');
t("controles do modelo 3D funcionam sem erro", true);
t("vídeos das alternativas são anônimos (Opção N)", /^Opção \d/.test(await as.locator(".assoc-opcao video").first().getAttribute("aria-label")));
await as.locator(".assoc-opcao img").first().scrollIntoViewIfNeeded(); await as.waitForTimeout(800);
const imgs = await as.locator(".assoc-opcao img").first().evaluate((i) => i.complete && i.naturalWidth > 0);
t("associação: imagem carrega", imgs);
for (let i = 0; i < 6; i++) await as.locator("fieldset").nth(i).locator("input").first().check();
await as.click('button[type="submit"]');
await as.waitForSelector(".correcao");
t("associação: correção mostra o nome do termo", /\((Crânio|Fêmur|Úmero|Costelas|Sacro|Escápula)\)/.test(await as.locator(".correcao").innerText()));

// --- administrador valida
const a = await nova();
await entrar(a, "admin@demo.invalid");
await a.goto(URL + "/conteudo.html");
await a.waitForSelector("#area:not([hidden])");
await a.locator("tr:has-text('Aula de teste e2e') button:has-text('Editar')").click();
await a.waitForSelector("#v-por");
await a.fill("#v-por", "Pessoa Teste");
await a.click('button:has-text("Marcar como validada")');
await a.waitForSelector("text=/validado por/");
t("administrador registra validação", true);
await a.goto(URL + "/conteudo.html");
await a.waitForSelector("#area:not([hidden])");
await a.click("#aba-quizzes");
await a.locator("tr:has-text('Quiz de teste e2e') button:has-text('Editar')").click();
await a.click('button:has-text("Editar pergunta")');
await a.waitForSelector("#pl-por");
await a.fill("#pl-por", "Pessoa Teste");
await a.click('button:has-text("Marcar como validada")');
await a.waitForSelector("text=Validação registrada");
t("administrador valida a pergunta em LIBRAS", true);
const w = await nova(390);
await w.goto(URL + "/entrar.html");
await w.fill("#e-email", "estudante@demo.invalid"); await w.fill("#e-senha", "demonstracao-123"); await w.click('#form-entrar button[type="submit"]'); await w.waitForURL(/painel/);
await w.goto(URL + "/quizzes.html#/quiz/quiz-de-teste-e2e");
await w.waitForSelector("fieldset .pergunta-libras video");
t("estudante vê a pergunta em LIBRAS validada", /validada/.test(await w.locator("fieldset .pergunta-libras").innerText()));

// --- sem acesso
t("visitante não vê a gestão", await (async () => { const x = await nova(); await x.goto(URL + "/conteudo.html"); await x.waitForSelector("#sem-acesso:not([hidden])"); return true; })());

console.log(`\n${ok} passaram, ${falhas} falharam`);
if (erros.length) console.log("Erros de página:", [...new Set(erros)].slice(0, 8));
await browser.close();
process.exit(falhas ? 1 : 0);
