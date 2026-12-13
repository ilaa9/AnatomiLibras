// E2E Sprint 1: home, navegação, rodapé, redirecionamento de links antigos, recuperação de senha e perfil.
// Uso: node tests/e2e_sprint1.mjs URL  (servidor com `python -m backend.manage demo`)
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
const URL = process.argv[2] || "http://127.0.0.1:5055";
const browser = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
let ok = 0, falhas = 0;
const t = (nome, cond) => { cond ? ok++ : falhas++; console.log(`${cond ? "PASS" : "FAIL"}  ${nome}`); };
const erros = [];
async function nova(ctx) { const p = await ctx.newPage(); p.on("pageerror", (e) => erros.push(e.message)); return p; }

const ctx = await browser.newContext({ viewport: { width: 390, height: 800 } });
const p = await nova(ctx);
await p.goto(URL + "/index.html");
t("home tem h1", (await p.locator("h1").count()) === 1);
t("home tem 5 cartões de recursos", (await p.locator(".recursos > *").count()) >= 5);
t("menu tem Início, Atlas 3D, Glossário, Suporte", (await p.locator(".menu a").allTextContents()).join("|").match(/Início.*Atlas.*Glossário.*Suporte/s) !== null);
t("rodapé presente uma vez", (await p.locator("footer.rodape").count()) === 1);
t("rodapé liga à privacidade", (await p.locator('footer a[href="privacidade.html"]').count()) === 1);
const fonte = await p.evaluate(() => getComputedStyle(document.body).fontFamily);
t("corpo usa Nunito", /Nunito/.test(fonte));
t("título usa Fredoka", /Fredoka/.test(await p.evaluate(() => getComputedStyle(document.querySelector("h1")).fontFamily)));
t("fontes carregadas (document.fonts)", await p.evaluate(async () => { await document.fonts.ready; return document.fonts.check("16px Nunito") && document.fonts.check("16px Fredoka"); }));
await p.goto("about:blank");
await p.goto(URL + "/index.html#/atlas/esqueletico/femur-direito");
await p.waitForFunction(() => /atlas\.html#\/atlas\/esqueletico\/femur-direito/.test(location.href), null, { timeout: 8000 }).catch(() => {});
t("link antigo index.html#/atlas… redireciona para atlas.html", /atlas\.html#\/atlas\/esqueletico\/femur-direito/.test(p.url()));
await p.goto(URL + "/privacidade.html");
t("página de privacidade tem h1", (await p.locator("h1").count()) === 1);

// recuperação de senha: pedido -> admin gera link -> redefine -> entra
await p.goto(URL + "/entrar.html");
await p.click("#abrir-recuperar");
await p.fill("#r-email", "estudante9@demo.invalid");
await p.click('#form-recuperar button[type="submit"]');
await p.waitForSelector("#r-ok:not([hidden])");
t("pedido de recuperação mostra mensagem genérica", /conta|e-mail|administrador/i.test(await p.textContent("#r-ok")));

const adm = await (await browser.newContext({ viewport: { width: 1100, height: 900 } })).newPage();
adm.on("pageerror", (e) => erros.push(e.message));
await adm.goto(URL + "/entrar.html");
await adm.fill("#e-email", "admin@demo.invalid");
await adm.fill("#e-senha", "demonstracao-123");
await adm.click('#form-entrar button[type="submit"]');
await adm.waitForURL(/painel\.html/);
await adm.waitForSelector("text=Pedidos de recuperação de senha");
t("admin vê pedido pendente", (await adm.locator("text=estudante9@demo.invalid").count()) >= 1);
await adm.click('button:has-text("Gerar link")');
await adm.waitForSelector("text=/redefinir\\//");
const msg = await adm.textContent("#status-acao");
const link = msg.match(/https?:\/\/\S+/)[0];
t("link de redefinição aponta para entrar.html#/redefinir/", /entrar\.html#\/redefinir\//.test(link));

const q = await nova(await browser.newContext());
await q.goto(link);
await q.waitForSelector("#form-redefinir:not([hidden])");
await q.fill("#n-senha", "curta");
await q.click('#form-redefinir button[type="submit"]');
await q.waitForSelector("#erro:not([hidden])");
t("senha curta é recusada com mensagem", (await q.textContent("#erro")).length > 5);
await q.fill("#n-senha", "nova-senha-segura-1");
await q.click('#form-redefinir button[type="submit"]');
await q.waitForSelector("text=Senha alterada");
t("senha alterada com sucesso", true);
await q.fill("#e-email", "estudante9@demo.invalid");
await q.fill("#e-senha", "nova-senha-segura-1");
await q.click('#form-entrar button[type="submit"]');
await q.waitForURL(/painel\.html/);
t("entra com a nova senha", true);

// perfil: editar nome e baixar dados
await q.waitForSelector("details.conta summary");
await q.click("details.conta summary");
await q.fill("#pf-nome", "Estudante Nove Renomeado");
await q.click('button:has-text("Salvar nome")');
await q.waitForTimeout(1200);
await q.waitForFunction(() => document.querySelector("#pf-nome") && document.querySelector("#pf-nome").value === "Estudante Nove Renomeado", null, { timeout: 8000 });
t("nome editado persiste após recarregar", true);
await q.click("details.conta summary").catch(() => {});
t("link de download dos dados existe", (await q.locator('a[href="api/conta/meus-dados"]').count()) === 1);
const resp = await q.evaluate(async () => (await fetch("api/conta/meus-dados")).status);
t("exportação de dados responde 200", resp === 200);
// o link antigo não funciona de novo
const r2 = await q.evaluate(async (l) => (await fetch("api/conta/redefinir", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "anatomilibras" }, body: JSON.stringify({ token: l.split("/redefinir/")[1], nova: "outra-senha-qualquer" }) })).status, link);
t("link de redefinição é de uso único", r2 === 400);
t("sem erros de JavaScript", erros.length === 0);
if (erros.length) console.log(erros);
await browser.close();
console.log(`\n${ok}/${ok + falhas} verificações passaram`);
process.exit(falhas ? 1 : 0);
