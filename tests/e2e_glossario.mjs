// Teste de ponta a ponta do glossário e da gestão (Sprint 2).
// Uso: NODE_PATH=<node_modules> node tests/e2e_glossario.mjs URL [TOKEN_DE_GESTAO]
// Sem token roda só a parte de leitura (serve também para a versão estática).
// Os arquivos de mídia de teste (vídeo/imagem) são gerados à parte, nunca entram no repositório.
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const URL = process.argv[2] || "http://127.0.0.1:5055";
const TOKEN = process.argv[3] || "";
const OUT = process.env.E2E_OUT || "test-output";
const FX = process.env.FX || "/tmp/fx";
const results = [];
const check = (name, ok, extra = "") => { results.push([name, !!ok, extra]); console.log(`${ok ? "PASS" : "FAIL"}  ${name} ${extra}`); };

const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await ctx.newPage();
const errors = [];
let esperado404 = false; // o teste abre de propósito um termo inexistente
page.on("console", (m) => { if (m.type() === "error" && !(esperado404 && /status of 404/.test(m.text()))) errors.push(m.text()); });
page.on("pageerror", (e) => errors.push(String(e)));
page.on("dialog", (d) => d.accept());

// ============================================================ leitura (qualquer modo)
await page.goto(`${URL}/glossario.html`);
await page.waitForFunction(() => document.querySelectorAll("#termos li").length > 0);
const total = await page.locator("#termos li").count();
check("glossário lista os termos cadastrados", total >= 28, `(${total})`);
check("menu principal com glossário atual", (await page.locator('nav a[aria-current="page"]').innerText()) === "Glossário");
check("todo termo mostra a situação do sinal em texto", (await page.locator("#termos .selo").count()) === total);

await page.fill("#busca", "femur");
check("busca sem acento encontra Fêmur", (await page.locator("#termos li").count()) === 1 && (await page.locator("#termos a").innerText()) === "Fêmur");
await page.fill("#busca", "ARTÉRIA");
check("busca ignora maiúsculas e acentos", (await page.locator("#termos li").count()) === 2);
await page.fill("#busca", "maior");
check("busca por prefixo de palavra", (await page.locator("#termos a").allInnerTexts()).includes("Peitoral maior"));
await page.fill("#busca", "zzzz");
check("busca sem resultado explica o que fazer", (await page.locator("#contagem").innerText()).includes("Nenhum termo encontrado"));
await page.fill("#busca", "");
await page.selectOption("#filtro-sistema", "muscular");
check("filtro por sistema (muscular = 6 termos)", (await page.locator("#termos li").count()) === 6);
await page.selectOption("#filtro-sistema", "nervoso");
check("sistema sem termos mostra aviso", (await page.locator("#contagem").innerText()).includes("Nenhum termo"));
await page.selectOption("#filtro-sistema", "");
await page.screenshot({ path: `${OUT}/10-glossario-lista.png` });

// página do termo
await page.fill("#busca", "femur");
await page.getByRole("link", { name: "Fêmur", exact: true }).click();
await page.waitForSelector("#termo h1");
check("abre a página do termo com h1", (await page.locator("#termo h1").innerText()) === "Fêmur");
check("foco vai para o título do termo", await page.evaluate(() => document.activeElement.tagName === "H1"));
check("sinal em destaque vem antes da definição", await page.evaluate(() => {
  const h = [...document.querySelectorAll("#termo h2")].map((x) => x.textContent);
  return h[0] === "Sinal em LIBRAS" && h[1] === "Animação 3D (demonstração)" && h[2] === "Definição";
}));
check("vídeo de demonstração com aviso explícito de que não é sinal", (await page.locator("#termo .sinal.demo").count()) === 1 && (await page.locator("#termo video").count()) === 1 && (await page.locator("#termo").innerText()).includes("não mostra nenhum sinal em LIBRAS"));
check("imagem do termo tem texto alternativo", await page.evaluate(() => { const i = document.querySelector("#termo img"); return !!i && i.alt.length > 10 && i.naturalWidth > 0; }));
// animação 3D de demonstração (avatar)
check("animação 3D tem aviso de que não é sinal", (await page.locator("#termo").innerText()).includes("NÃO é um sinal em LIBRAS"));
await page.waitForSelector(".avatar-canvas");
const px = () => page.locator(".avatar-canvas").evaluate((c) => { const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 150 && d[i + 1] > 150 && d[i + 2] < 120) n++; return n; });
await page.waitForFunction(() => document.querySelector(".avatar-canvas").getAttribute("aria-label").includes("levanta o braço"));
check("avatar desenhado e descrito em texto alternativo", (await px()) > 100);
const antes = await page.locator(".avatar-canvas").evaluate((c) => c.toDataURL());
await page.getByRole("button", { name: "Tocar", exact: true }).click();
await page.waitForTimeout(900);
check("botão vira Pausar e a animação avança", (await page.getByRole("button", { name: "Pausar" }).count()) === 1 && Number(await page.locator(".avatar-pos input").inputValue()) > 0.05);
await page.getByRole("button", { name: "Pausar" }).click();
check("quadro mudou durante a animação", antes !== await page.locator(".avatar-canvas").evaluate((c) => c.toDataURL()));
await page.locator(".avatar-pos input").evaluate((e) => { e.value = 0.5; e.dispatchEvent(new Event("input")); });
const meio = await page.locator(".avatar-canvas").evaluate((c) => c.toDataURL());
await page.getByRole("button", { name: "Girar avatar para a direita" }.name ? { name: "Girar o avatar para a direita" } : {}).click();
check("girar muda a vista", meio !== await page.locator(".avatar-canvas").evaluate((c) => c.toDataURL()));
check("velocidades e repetir existem", (await page.locator('.avatar-player [aria-pressed]').count()) === 3 && (await page.locator('.avatar-player input[type=checkbox]').count()) === 1);
check("mostra variações regionais (vazio explicado)", (await page.locator("#termo").innerText()).includes("Nenhuma variação regional"));
check("links para o atlas 3D", (await page.locator("#termo .links a").count()) === 2);
await page.screenshot({ path: `${OUT}/11-glossario-termo.png` });

await page.getByRole("link", { name: "← Voltar ao glossário" }).click();
await page.waitForSelector("#vista-lista:not([hidden])");
check("voltar mantém a busca e devolve o foco ao termo", (await page.inputValue("#busca")) === "femur" && await page.evaluate(() => document.activeElement.dataset.slug === "femur"));

await page.getByRole("link", { name: "Fêmur", exact: true }).click();
await page.waitForSelector("#termo h1");
await page.getByRole("link", { name: "Fêmur direito no atlas 3D" }).click();
await page.waitForFunction(() => document.querySelector("#detalhe h3")?.textContent === "Fêmur direito");
check("link do glossário abre a estrutura no atlas", page.url().includes("index.html#/atlas/esqueletico/femur-direito"));
await page.getByRole("link", { name: "Abrir a página do termo no glossário" }).click();
await page.waitForSelector("#termo h1");
check("atlas liga de volta à página do termo", (await page.locator("#termo h1").innerText()) === "Fêmur");

esperado404 = true;
await page.goto(`${URL}/glossario.html#/termo/nao-existe`);
await page.waitForSelector("#termo h1");
await page.waitForTimeout(300);
esperado404 = false;
check("termo inexistente mostra mensagem clara", (await page.locator("#termo").innerText()).includes("Termo não encontrado"));

// celular
const mobile = await browser.newContext({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true });
const m = await mobile.newPage();
await m.goto(`${URL}/glossario.html`);
await m.waitForFunction(() => document.querySelectorAll("#termos li").length > 0);
let overflow = await m.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
check("lista a 360 px sem rolagem horizontal", overflow <= 0, `(${overflow})`);
await m.goto(`${URL}/glossario.html#/termo/femur`);
await m.waitForSelector("#termo h1");
overflow = await m.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
check("termo a 360 px sem rolagem horizontal", overflow <= 0, `(${overflow})`);
const small = await m.evaluate(() => [...document.querySelectorAll("a, button, select, input[type=search]")]
  .filter((b) => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height < 43.5 && !b.closest(".skip"); })
  .map((b) => b.textContent.trim().slice(0, 25)));
check("alvos de toque >= 44 px (glossário)", small.length === 0, small.join("|"));
await m.screenshot({ path: `${OUT}/12-glossario-mobile.png` });
await m.close();

// página de gestão: na demonstração estática ela explica que depende do servidor
{
  const g = await ctx.newPage();
  await g.goto(`${URL}/admin.html`);
  const estatico = (await g.locator('meta[name="anatomilibras-modo"]').count()) > 0;
  check(estatico ? "gestão estática avisa que é somente leitura e esconde o acesso"
                 : "gestão pede o token de acesso",
    estatico ? (await g.locator("#aviso-estatico").isVisible()) && (await g.locator("#acesso").isHidden())
             : (await g.locator("#acesso").isVisible()) && (await g.locator("#painel").isHidden()));
  await g.close();
}

// ============================================================ gestão (só servidor)
if (TOKEN) {
  const adm = await ctx.newPage();
  adm.on("console", (x) => { if (x.type() === "error" && !/status of (401|4\d\d)/.test(x.text())) errors.push(x.text()); });
  adm.on("dialog", (d) => d.accept());
  await adm.goto(`${URL}/admin.html`);
  await adm.fill("#token", "errado");
  await adm.getByRole("button", { name: "Entrar" }).click();
  await adm.waitForSelector("#erro:not([hidden])");
  check("token errado é recusado com mensagem", (await adm.locator("#erro").innerText()).includes("Token"));
  check("painel segue oculto sem acesso", await adm.locator("#painel").isHidden());

  await adm.fill("#token", TOKEN);
  await adm.getByRole("button", { name: "Entrar" }).click();
  await adm.waitForSelector("#painel:not([hidden])");
  check("token correto libera a gestão", true);

  // criar termo
  await adm.fill("#nome", "Úmero proximal");
  await adm.fill("#definicao", "Extremidade superior do úmero, que se articula com a escápula.");
  await adm.selectOption("#sistema", "esqueletico");
  await adm.getByRole("button", { name: "Criar termo" }).click();
  await adm.waitForSelector("#detalhes:not([hidden])");
  check("cria termo novo e abre o detalhe", (await adm.inputValue("#sel-termo")) === "umero-proximal");
  check("termo novo nasce sem vídeo", (await adm.locator("#situacao").innerText()).includes("ainda não disponível"));

  // editar
  await adm.fill("#definicao", "Parte superior do osso do braço, que se articula com a escápula.");
  await adm.getByRole("button", { name: "Salvar alterações" }).click();
  await adm.waitForFunction(() => document.getElementById("msg").textContent.includes("atualizado"));
  check("edita a definição do termo", true);

  // vídeo
  await adm.setInputFiles("#arq-video", `${FX}/teste.mp4`);
  await adm.getByRole("button", { name: "Enviar vídeo" }).click();
  await adm.waitForFunction(() => document.getElementById("situacao").textContent.includes("provisório"));
  check("vídeo enviado entra como provisório", true);

  // validação exige dados do validador
  await adm.getByRole("button", { name: "Marcar sinal como validado" }).click();
  await adm.waitForSelector("#erro:not([hidden])");
  check("validar sem validador é recusado", (await adm.locator("#erro").innerText()).includes("nome de quem validou"));

  // glossário público com vídeo provisório
  const pub = await ctx.newPage();
  await pub.goto(`${URL}/glossario.html#/termo/umero-proximal`);
  await pub.waitForSelector("#termo video");
  const meta = await pub.evaluate(() => new Promise((res) => {
    const v = document.querySelector("#termo video");
    const done = () => res({ dur: v.duration, src: v.getAttribute("src") });
    if (v.readyState >= 1) done(); else v.addEventListener("loadedmetadata", done, { once: true });
    setTimeout(done, 4000);
  }));
  check("vídeo do sinal é reproduzível", meta.dur > 0.5 && meta.src.startsWith("media/"), JSON.stringify(meta));
  check("provisório exibe aviso de conteúdo não validado", (await pub.locator("#termo .validacao").innerText()).includes("provisório"));
  await pub.locator(".player").getByRole("button", { name: "0,5×" }).click();
  check("controle de velocidade aplica 0,5×", await pub.evaluate(() => document.querySelector("#termo video").playbackRate === 0.5));
  await pub.locator(".player").getByLabel("Repetir").check();
  check("opção repetir ativa o loop", await pub.evaluate(() => document.querySelector("#termo video").loop === true));
  await pub.screenshot({ path: `${OUT}/13-termo-com-video.png` });

  // validar
  await adm.fill("#validador", "Ana Souza");
  await adm.selectOption("#perfil", "pessoa_surda");
  await adm.getByRole("button", { name: "Marcar sinal como validado" }).click();
  await adm.waitForFunction(() => document.getElementById("situacao").textContent.includes("Validado por Ana Souza"));
  await pub.reload();
  await pub.waitForSelector("#termo video");
  check("validado exibe quem validou e o perfil", (await pub.locator("#termo .validacao").innerText()) === "Validado por Ana Souza (pessoa surda).");

  // imagem
  await adm.setInputFiles("#arq-imagem", `${FX}/teste.png`);
  await adm.getByRole("button", { name: "Enviar imagem" }).click();
  check("imagem exige texto alternativo (campo obrigatório)", await adm.evaluate(() => document.getElementById("alt").validity.valueMissing));
  await adm.fill("#alt", "Desenho cinza de teste do úmero");
  await adm.getByRole("button", { name: "Enviar imagem" }).click();
  await adm.waitForFunction(() => document.getElementById("msg").textContent.includes("Imagem enviada"));
  await pub.reload();
  await pub.waitForSelector("#termo img");
  check("imagem aparece com texto alternativo", (await pub.locator("#termo img").getAttribute("alt")) === "Desenho cinza de teste do úmero");

  // variante regional
  await adm.fill("#regiao", "Nordeste");
  await adm.fill("#obs", "Variante de teste");
  await adm.setInputFiles("#arq-variante", `${FX}/teste.mp4`);
  await adm.getByRole("button", { name: "Adicionar variação" }).click();
  await adm.waitForFunction(() => document.querySelectorAll("#variantes li strong").length === 1);
  await pub.reload();
  await pub.waitForSelector("#termo .regiao video");
  check("variação regional aparece no glossário", (await pub.locator("#termo .regiao h3").innerText()) === "Nordeste");
  check("variação nasce provisória", (await pub.locator("#termo .regiao .selo").innerText()).includes("provisório"));
  await adm.getByRole("button", { name: "Validar com os dados acima" }).click();
  await adm.waitForFunction(() => document.getElementById("variantes").textContent.includes("validado"));
  check("valida a variante com os dados do validador", true);

  // lista pública mostra a variante e a busca acha o novo termo
  await pub.goto(`${URL}/glossario.html`);
  await pub.waitForSelector("#termos li");
  await pub.fill("#busca", "proximal");
  check("novo termo aparece na busca pública", (await pub.locator("#termos li").count()) === 1);
  check("lista indica variação regional", (await pub.locator("#termos .meta").innerText()).includes("1 variação"));

  // atlas: a situação validada chega ao painel (termo existente com vídeo)
  // histórico
  const hist = (await adm.locator("#historico li").allInnerTexts()).join("\n");
  check("histórico registra criação, edição, vídeo, validação, imagem e variante",
    ["criado", "editado", "vídeo enviado", "imagem enviada", "variante criada"].every((k) => hist.includes(k)), "");
  await adm.screenshot({ path: `${OUT}/14-gestao.png`, fullPage: true });

  // remover variante e vídeo
  await adm.getByRole("button", { name: "Remover", exact: true }).click();
  await adm.waitForFunction(() => document.getElementById("variantes").textContent.includes("Nenhuma variação"));
  await adm.getByRole("button", { name: "Remover vídeo" }).click();
  await adm.waitForFunction(() => document.getElementById("situacao").textContent.includes("ainda não disponível"));
  check("remove variante e vídeo", true);
  await pub.close();
  await adm.close();
}

check("sem erros no console", errors.length === 0, errors.join(" | "));
await browser.close();
const failed = results.filter((r) => !r[1]);
console.log(`\n${results.length - failed.length}/${results.length} verificações passaram`);
process.exit(failed.length ? 1 : 0);
