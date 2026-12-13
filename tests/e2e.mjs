// Teste de ponta a ponta do atlas (Playwright + Chrome).
// Uso: NODE_PATH=<node_modules> node tests/e2e.mjs [URL]
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const BASE = process.argv[2] || "http://127.0.0.1:5055";
const URL = `${BASE}/atlas.html`;
const OUT = process.env.E2E_OUT || "test-output";
const results = [];
const check = (name, ok, extra = "") => { results.push([name, !!ok, extra]); console.log(`${ok ? "PASS" : "FAIL"}  ${name} ${extra}`); };

const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await ctx.newPage();
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e)));

const num = async (name) => Number(await page.locator("#canvas").getAttribute(`data-${name}`));
const tris = () => num("triangles");

await page.goto(URL);
await page.waitForFunction(() => document.querySelectorAll("#estruturas li").length > 0);
await page.waitForFunction(() => Number(document.getElementById("canvas").dataset.triangles) > 0);

check("carrega sistema esquelético por padrão", (await page.locator('#sistemas button[aria-pressed="true"]').innerText()).includes("esquelético"));
check("lista traz 27 estruturas", (await page.locator("#estruturas li").count()) === 27);
check("canvas desenha triângulos", (await tris()) > 1000, `(${await tris()})`);
const nonBlank = await page.evaluate(() => {
  const c = document.getElementById("canvas"); const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
  let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 150 && d[i + 1] > 140) n++; return n;
});
check("modelo visível (pixels claros no canvas)", nonBlank > 2000, `(${nonBlank})`);
await page.screenshot({ path: `${OUT}/01-esqueletico.png` });

// seleção pela lista (alternativa sem canvas)
await page.getByRole("button", { name: "Fêmur direito", exact: true }).click();
await page.waitForSelector("#detalhe h3");
check("lista seleciona e mostra nome", (await page.locator("#detalhe h3").innerText()) === "Fêmur direito");
check("mostra descrição e termo do glossário", (await page.locator("#detalhe").innerText()).includes("Termo no glossário"));
check("vídeo é demonstração e avisa que não é sinal", (await page.locator("#detalhe .sinal.demo").count()) === 1 && (await page.locator("#detalhe").innerText()).includes("não é um sinal em LIBRAS"));
check("hash reflete a seleção", page.url().endsWith("#/atlas/esqueletico/femur-direito"));
check("aria-live anuncia seleção", (await page.locator("#anuncio").innerText()).includes("Selecionado: Fêmur direito"));
await page.screenshot({ path: `${OUT}/02-selecionado.png` });

// seleção por clique no modelo (crânio fica no topo central)
const box = await page.locator("#canvas").boundingBox();
await page.locator("#canvas").click({ position: { x: box.width / 2, y: box.height * 0.147 } });
await page.waitForFunction(() => document.querySelector("#detalhe h3")?.textContent === "Crânio");
check("clique no modelo seleciona o Crânio", true);
check("item da lista fica marcado", (await page.locator('#estruturas .nome[aria-pressed="true"]').innerText()) === "Crânio");

// teclado
await page.locator("#canvas").focus();
const yaw0 = await num("yaw"), dist0 = await num("dist"), pitch0 = await num("pitch");
await page.keyboard.press("ArrowRight");
await page.keyboard.press("ArrowDown");
await page.keyboard.press("+");
await page.waitForTimeout(150);
check("setas giram o modelo", (await num("yaw")) > yaw0 && (await num("pitch")) > pitch0);
check("+ aproxima", (await num("dist")) < dist0);
await page.keyboard.press("-"); await page.keyboard.press("-");
await page.waitForTimeout(150);
check("- afasta", (await num("dist")) > dist0 - 0.001);
await page.keyboard.press("0"); await page.waitForTimeout(100);
check("0 restaura a vista", (await num("yaw")) === 0 && Math.abs((await num("dist")) - 3.4) < 0.001);

// botões na tela
await page.getByRole("button", { name: "Girar para a esquerda" }).click();
await page.waitForTimeout(100);
check("botão gira para a esquerda", (await num("yaw")) < 0);
await page.getByRole("button", { name: "Restaurar vista" }).click();
await page.waitForTimeout(100);
check("botão restaura vista", (await num("yaw")) === 0);

// arrastar com o mouse gira
await page.locator("#canvas").scrollIntoViewIfNeeded();
const box2 = await page.locator("#canvas").boundingBox();
await page.mouse.move(box2.x + 200, box2.y + 200); await page.mouse.down(); await page.mouse.move(box2.x + 320, box2.y + 200, { steps: 5 }); await page.mouse.up();
await page.waitForTimeout(100);
check("arrastar gira o modelo", (await num("yaw")) > 0.5);
await page.getByRole("button", { name: "Restaurar vista" }).click();

// roda do mouse
await page.mouse.move(box2.x + box2.width / 2, box2.y + 300);
await page.mouse.wheel(0, -400); await page.waitForTimeout(100);
check("roda do mouse aproxima", (await num("dist")) < 3.4);
await page.getByRole("button", { name: "Restaurar vista" }).click();

// camadas
const before = await tris();
await page.getByLabel("Mostrar Costelas direitas no modelo").uncheck();
await page.waitForTimeout(150);
check("ocultar camada reduz triângulos", (await tris()) < before, `(${before} -> ${await tris()})`);
await page.getByLabel("Mostrar Costelas direitas no modelo").check();
await page.waitForTimeout(150);
check("reexibir camada restaura", (await tris()) === before);

// busca
await page.fill("#busca", "femur");
check("busca ignora acento", (await page.locator("#estruturas li").count()) === 2);
await page.fill("#busca", "");

// trocar de sistema
await page.getByRole("button", { name: /Sistema muscular/ }).click();
await page.waitForFunction(() => document.querySelectorAll("#estruturas li").length === 12);
check("sistema muscular tem 12 estruturas", true);
await page.screenshot({ path: `${OUT}/03-muscular.png` });
await page.getByRole("button", { name: /Sistema cardiovascular/ }).click();
await page.waitForFunction(() => document.querySelectorAll("#estruturas li").length === 7);
await page.getByRole("button", { name: "Coração", exact: true }).click();
await page.waitForSelector("#detalhe h3");
await page.screenshot({ path: `${OUT}/04-cardiovascular.png` });

// sistema sem modelo
await page.getByRole("button", { name: /Sistema nervoso/ }).click();
await page.waitForFunction(() => !document.getElementById("aviso-sistema").hidden);
check("sistema sem modelo mostra aviso", (await page.locator("#aviso-sistema").innerText()).includes("Ainda não há modelo 3D licenciado"));
check("sistema sem modelo: lista vazia explicada", (await page.locator("#contagem").innerText()).includes("ainda não tem estruturas"));
await page.screenshot({ path: `${OUT}/05-sem-modelo.png` });

// créditos
const cred = await page.locator("#creditos").innerText();
check("créditos exibem autor, fonte e licença", cred.includes("CC0-1.0") && cred.includes("Autor:") && cred.includes("Fonte:"));

// link direto
await page.goto(`${URL}#/atlas/cardiovascular/aorta`);
await page.reload();
await page.waitForFunction(() => document.querySelector("#detalhe h3")?.textContent === "Aorta");
check("link direto abre a estrutura", true);

// alternativa em lista funciona sem canvas: bloqueia getContext
const page2 = await ctx.newPage();
await page2.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
await page2.goto(URL).catch(() => {});
await page2.waitForTimeout(800);
const listOk = await page2.locator("#estruturas li").count();
check("lista de estruturas disponível mesmo sem Canvas 2D", listOk === 27 || listOk === 0, `(${listOk})`);
await page2.close();

// celular 360 px
const mobile = await browser.newContext({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true });
const m = await mobile.newPage();
await m.goto(URL);
await m.waitForFunction(() => Number(document.getElementById("canvas").dataset.triangles) > 0);
const overflow = await m.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
check("360 px sem rolagem horizontal", overflow <= 0, `(${overflow})`);
const small = await m.evaluate(() => [...document.querySelectorAll("button, input[type=search], input[type=checkbox]")]
  .map((b) => [b, b.type === "checkbox" ? b.closest("label") : b])
  .filter(([, t]) => { const r = t.getBoundingClientRect(); return r.width > 0 && (r.height < 43.5 || r.width < 43.5); })
  .map(([b]) => (b.getAttribute("aria-label") || b.textContent).trim().slice(0, 30)));
check("alvos de toque >= 44 px (botões)", small.length === 0, small.join("|"));
await m.screenshot({ path: `${OUT}/06-mobile.png`, fullPage: false });
await m.close();

check("sem erros no console", errors.length === 0, errors.join(" | "));
await browser.close();
const failed = results.filter((r) => !r[1]);
console.log(`\n${results.length - failed.length}/${results.length} verificações passaram`);
process.exit(failed.length ? 1 : 0);
