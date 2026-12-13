// Teste de ponta a ponta dos painéis, contas e suporte (Sprint 5).
// Servidor:  NODE_PATH=... node tests/e2e_paineis.mjs http://127.0.0.1:5055 servidor   (banco com `python -m backend.manage demo`)
// Estático:  node tests/e2e_paineis.mjs http://127.0.0.1:5072/AnatomiLibras estatico
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const URL = process.argv[2] || "http://127.0.0.1:5055";
const MODO = process.argv[3] || "servidor";
const OUT = process.env.E2E_OUT || "test-output";
const SENHA = "demonstracao-123";
const results = [];
const check = (name, ok, extra = "") => { results.push([name, !!ok, extra]); console.log(`${ok ? "PASS" : "FAIL"}  ${name} ${extra}`); };

const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const errors = [];
async function novaPagina(largura = 1100) {
  const ctx = await browser.newContext({ viewport: { width: largura, height: 900 } });
  const p = await ctx.newPage();
  p.on("console", (m) => { if (m.type() === "error" && !/status of (400|401|403|404|409)/.test(m.text())) errors.push(m.text()); });
  p.on("pageerror", (e) => errors.push(String(e)));
  p.on("dialog", (d) => d.accept());
  return p;
}
async function entrar(p, email) {
  await p.goto(`${URL}/entrar.html`);
  await p.fill("#e-email", email);
  await p.fill("#e-senha", SENHA);
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForURL("**/painel.html");
  await p.waitForSelector("#titulo");
}
const semOverflow = (p) => p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);

if (MODO === "servidor") {
  // ---------------------------------------------------------------- sem login
  let p = await novaPagina();
  await p.goto(`${URL}/painel.html`);
  await p.waitForSelector("#sem-acesso:not([hidden])");
  check("painel sem login pede para entrar", (await p.locator("#sem-acesso").innerText()).includes("Entre na sua conta"));
  check("menu mostra Entrar", (await p.locator("#nav-conta").innerText()) === "Entrar");
  await p.goto(`${URL}/entrar.html`);
  await p.fill("#e-email", "estudante@demo.invalid");
  await p.fill("#e-senha", "senha-errada-1");
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForSelector("#erro:not([hidden])");
  check("senha errada mostra erro em região de alerta", (await p.locator("#erro").getAttribute("role")) === "alert" && (await p.locator("#erro").innerText()).includes("incorretos"));

  // --------------------------------------------------------------- cadastro novo
  await p.getByRole("button", { name: "Criar conta de estudante" }).click();
  await p.fill("#c-nome", "Marina Teste");
  await p.fill("#c-email", "marina@teste.br");
  await p.fill("#c-senha", "senha-forte-123");
  await p.fill("#c-codigo", "TURMA-DEMO22");
  await p.getByRole("button", { name: "Criar conta", exact: true }).click();
  await p.waitForSelector("#erro:not([hidden])");
  check("cadastro exige aceitar a privacidade", (await p.locator("#erro").innerText()).includes("privacidade"));
  await p.check("#c-aceite");
  await p.getByRole("button", { name: "Criar conta", exact: true }).click();
  await p.waitForURL("**/painel.html");
  await p.waitForSelector("#titulo");
  check("cadastro leva ao painel do estudante", (await p.locator("#titulo").innerText()) === "Painel do estudante");
  check("painel novo mostra estado vazio explicado", (await p.locator("#painel").innerText()).includes("ainda não concluiu atividades"));
  check("menu mostra Meu painel", (await p.locator("#nav-conta").innerText()) === "Meu painel");

  // acessos viram dados do painel
  await p.goto(`${URL}/glossario.html#/termo/femur`);
  await p.waitForSelector("#termo h1");
  await p.waitForTimeout(500);
  await p.goto(`${URL}/index.html#/atlas/esqueletico/femur-direito`);
  await p.waitForSelector("#detalhe h3");
  await p.waitForTimeout(500);
  await p.goto(`${URL}/painel.html`);
  await p.waitForSelector("#titulo");
  const txt = await p.locator("#painel").innerText();
  check("acessos ao termo e à estrutura aparecem no painel", txt.includes("Fêmur direito") && /1\s*\n?termos do glossário vistos/.test(txt) && /1\s*\n?estruturas do atlas vistas/.test(txt));
  check("progresso por sistema usa <progress> rotulado", (await p.locator("#painel progress[aria-label]").count()) >= 1);
  await p.screenshot({ path: `${OUT}/20-painel-estudante-novo.png`, fullPage: true });
  // sair
  await p.getByRole("button", { name: "Sair" }).click();
  await p.waitForURL("**/entrar.html");
  check("sair volta para entrar", true);
  await p.context().close();

  // ------------------------------------------------------------------ estudante demo
  p = await novaPagina(390);
  await entrar(p, "estudante@demo.invalid");
  check("estudante demo: gráfico de evolução com texto alternativo", (await p.locator("svg.grafico[role=img]").getAttribute("aria-label")).includes("Desempenho por atividade"));
  check("estudante demo: tabela alternativa existe", (await p.locator("details.dados table").count()) === 1);
  check("estudante demo: atalhos para atlas e glossário", (await p.locator('#painel a[href="index.html"]').count()) === 1 && (await p.locator('#painel a[href="glossario.html"]').count()) === 1);
  check("estudante não vê links de gestão", (await p.locator("#painel").innerText()).includes("Administrador") === false);
  check("celular (390px) sem rolagem horizontal", await semOverflow(p));
  await p.screenshot({ path: `${OUT}/21-painel-estudante-celular.png`, fullPage: true });
  await p.context().close();

  // ---------------------------------------------------------------------- professor
  p = await novaPagina();
  await entrar(p, "professor@demo.invalid");
  check("professor: título correto", (await p.locator("#titulo").innerText()) === "Painel do professor");
  check("professor: lista 12 estudantes", (await p.locator("table.tabela tbody tr").count()) >= 12);
  const ref = await p.locator("ul.reforco").innerText();
  check("professor: reforço aponta o sistema cardiovascular", ref.includes("Sistema cardiovascular") && ref.includes("precisa de reforço"));
  check("professor não acessa API de administrador", (await p.evaluate(async () => (await fetch("api/painel/administrador")).status)) === 403);
  await p.screenshot({ path: `${OUT}/22-painel-professor.png`, fullPage: true });
  await p.context().close();

  // ------------------------------------------------------------------ administrador
  p = await novaPagina();
  await entrar(p, "admin@demo.invalid");
  await p.waitForSelector("#h-ind");
  check("admin: título correto", (await p.locator("#titulo").innerText()) === "Painel administrativo");
  check("admin: indicadores e gráfico de acessos", (await p.locator("#h-ind").count()) === 1 && (await p.locator("svg.grafico").count()) >= 1);
  // criar usuário
  await p.fill("#nu-nome", "Professora Nova");
  await p.fill("#nu-email", "prof.nova@teste.br");
  await p.selectOption("#nu-perfil", "professor");
  await p.getByRole("button", { name: "Criar usuário" }).click();
  await p.waitForFunction(() => document.getElementById("status-acao").textContent.includes("Senha temporária"));
  const msg = await p.locator("#status-acao").innerText();
  const tmp = msg.match(/: ([A-Z2-9]{12})/)[1];
  check("admin cria usuário e vê a senha temporária uma vez", !!tmp);
  check("usuário novo aparece na tabela", (await p.locator("table.tabela", { hasText: "prof.nova@teste.br" }).count()) === 1);
  // criar turma
  await p.fill("#nt-nome", "Turma de Teste E2E");
  await p.getByRole("button", { name: "Criar turma" }).click();
  await p.waitForFunction(() => document.getElementById("status-acao").textContent.includes("Código para os estudantes"));
  check("admin cria turma e recebe o código", (await p.locator("#status-acao").innerText()).includes("TURMA-"));
  // responder mensagem
  const area = p.locator(".mensagem").first();
  await area.locator("textarea").fill("Resposta de teste.");
  await area.locator("select").selectOption("respondido");
  await area.getByRole("button", { name: /Salvar/ }).click();
  await p.waitForFunction(() => document.getElementById("status-acao").textContent.includes("Mensagem atualizada"));
  check("admin responde mensagem de suporte", true);
  check("admin: desempenho das turmas e link da gestão do glossário", (await p.locator("#h-des").count()) === 1 && (await p.locator('a[href="admin.html"]').count()) >= 1);
  await p.screenshot({ path: `${OUT}/23-painel-admin.png`, fullPage: true });
  await p.context().close();

  // professor novo precisa trocar a senha temporária
  p = await novaPagina();
  await p.goto(`${URL}/entrar.html`);
  await p.fill("#e-email", "prof.nova@teste.br");
  await p.fill("#e-senha", tmp);
  await p.getByRole("button", { name: "Entrar", exact: true }).click();
  await p.waitForURL("**/painel.html");
  await p.waitForSelector("#titulo");
  check("senha temporária obriga a trocar antes de usar o painel", (await p.locator("#titulo").innerText()).includes("Troque sua senha"));
  await p.fill("#ts-atual", tmp);
  await p.fill("#ts-nova", "nova-senha-forte-9");
  await p.getByRole("button", { name: "Trocar senha" }).click();
  await p.waitForSelector("#titulo:has-text('Painel do professor')");
  check("depois de trocar, o painel do professor abre", true);
  await p.context().close();

  // suporte: envio de feedback
  p = await novaPagina();
  await p.goto(`${URL}/suporte.html`);
  await p.selectOption("#fb-tipo", "comunidade_surda");
  await p.fill("#fb-msg", "Teste e2e: sugiro revisar o sinal de coração com a comunidade.");
  await p.getByRole("button", { name: "Enviar mensagem" }).click();
  await p.waitForSelector("#fb-ok:not([hidden])");
  check("suporte: mensagem enviada com confirmação", (await p.locator("#fb-ok").innerText()).includes("enviada"));
  check("suporte: tutoriais em seções recolhíveis", (await p.locator("details summary").count()) >= 5);
  await p.context().close();
} else {
  // ---------------------------------------------------------------- versão estática
  let p = await novaPagina();
  await p.goto(`${URL}/entrar.html`);
  check("estático: explica que é demonstração, sem formulário de login", (await p.locator("#aviso-estatico").innerText()).includes("somente leitura") && await p.locator("#area-conta").isHidden());
  check("estático: menu aponta para os painéis de demonstração", (await p.locator("#nav-conta").getAttribute("href")).includes("demo=estudante"));
  for (const [perfil, titulo] of [["estudante", "Painel do estudante"], ["professor", "Painel do professor"], ["administrador", "Painel administrativo"]]) {
    await p.goto(`${URL}/painel.html?demo=${perfil}`);
    await p.waitForSelector("#titulo");
    check(`estático: ${perfil} com faixa de dados fictícios`, (await p.locator("#faixa-demo").innerText()).includes("Dados fictícios") && (await p.locator("#titulo").innerText()) === titulo);
    await p.waitForTimeout(300);
    if (perfil === "administrador") {
      await p.waitForSelector("#h-ind");
      check("estático: admin com ações desativadas", (await p.locator("#h-usu ~ * button:disabled, #h-usu + * button:disabled").count()) > 0 || (await p.locator("button:disabled").count()) > 3);
      check("estático: admin lista usuários fictícios", (await p.locator("table.tabela", { hasText: "Usuários da instituição" }).innerText()).includes("estudante@demo.invalid"));
    }
    if (perfil === "estudante") check("estático: estudante com gráfico e progresso", (await p.locator("svg.grafico").count()) === 1 && (await p.locator("progress").count()) >= 1);
    if (perfil === "professor") check("estático: professor com reforço", (await p.locator("ul.reforco").innerText()).includes("precisa de reforço"));
    await p.screenshot({ path: `${OUT}/30-estatico-${perfil}.png`, fullPage: true });
  }
  await p.goto(`${URL}/suporte.html`);
  check("estático: formulário de suporte desativado com explicação", (await p.locator("#fb-estatico").innerText()).includes("issue") && await p.locator("#fb-msg").isDisabled());
  await p.context().close();
}

const falhas = results.filter((r) => !r[1]);
check("sem erros inesperados no console", errors.length === 0, errors.join(" | "));
await browser.close();
const bad = results.filter((r) => !r[1]).length;
console.log(`\n${results.length - bad}/${results.length} verificações passaram`);
process.exit(bad ? 1 : 0);
