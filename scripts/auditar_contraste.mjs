// Auditoria automática de contraste de texto (WCAG 1.4.3) nas páginas do AnatomiLibras.
// Uso: NODE_PATH=<node_modules> node scripts/auditar_contraste.mjs http://127.0.0.1:5055
// Requer servidor com dados de demonstração (python -m backend.manage demo). Sai com código 1 se houver falhas.
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
const URL = process.argv[2] || "http://127.0.0.1:5055";
const SENHA = "demonstracao-123";

const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });

function medir() {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const [r, g, b, a = 1] = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r, g, b, a }; };
  const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
  const mix = (top, bottom) => ({ r: top.r * top.a + bottom.r * (1 - top.a), g: top.g * top.a + bottom.g * (1 - top.a), b: top.b * top.a + bottom.b * (1 - top.a), a: 1 });
  // fundos possíveis atrás de um elemento: lista (gradientes dão várias cores, vale a pior)
  function fundos(node) {
    let camadas = [];
    for (let el = node; el; el = el.parentElement) {
      const cs = getComputedStyle(el);
      const bg = parse(cs.backgroundColor);
      const img = cs.backgroundImage;
      if (img && img !== "none" && /gradient/.test(img)) {
        const cores = [...img.matchAll(/rgba?\([^)]+\)/g)].map((m) => parse(m[0])).filter(Boolean);
        if (cores.length) return cores.map((c) => mix(c, { r: 255, g: 255, b: 255, a: 1 }));
      }
      if (bg && bg.a > 0) { camadas.push(bg); if (bg.a >= 1) break; }
    }
    let base = { r: 246, g: 243, b: 255, a: 1 };
    for (const c of camadas.reverse()) base = mix(c, base);
    return [base];
  }
  const falhas = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const vistos = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode;
    if (!t.textContent.trim()) continue;
    const el = t.parentElement;
    if (!el || vistos.has(el)) continue;
    vistos.add(el);
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || el.closest("[hidden]") || el.closest(".sr-only") || el.closest("canvas, svg, script, style")) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const fg = parse(cs.color);
    const grande = parseFloat(cs.fontSize) >= 24 || (parseFloat(cs.fontSize) >= 18.66 && parseInt(cs.fontWeight) >= 700);
    const minimo = grande ? 3 : 4.5;
    const disabled = el.closest(":disabled");
    if (disabled) continue; // componentes desativados são isentos (WCAG 1.4.3)
    for (const bg of fundos(el)) {
      const c = ratio(mix(fg, bg), bg);
      if (c < minimo) { falhas.push(`${el.tagName.toLowerCase()}.${el.className} "${t.textContent.trim().slice(0, 40)}" ${c.toFixed(2)}:1 (mín. ${minimo})`); break; }
    }
  }
  return falhas;
}

let total = 0;
async function auditar(nome, page, largura) {
  const falhas = await page.evaluate(medir);
  total += falhas.length;
  console.log(`${falhas.length ? "FAIL" : "PASS"}  ${nome} (${largura}px)${falhas.length ? "\n  " + falhas.slice(0, 8).join("\n  ") : ""}`);
}

for (const largura of [1100, 390]) {
  const ctx = await browser.newContext({ viewport: { width: largura, height: 900 } });
  const p = await ctx.newPage();
  for (const [nome, url] of [["início", "index.html"], ["atlas", "atlas.html"], ["glossário", "glossario.html"], ["termo", "glossario.html#/termo/aorta"], ["suporte", "suporte.html"], ["privacidade", "privacidade.html"], ["entrar", "entrar.html"], ["admin glossário", "admin.html"], ["videoaulas", "aulas.html"], ["videoaula", "aulas.html#/aula/esqueleto-axial"], ["quizzes", "quizzes.html"], ["quiz", "quizzes.html#/quiz/esqueleto-axial-quiz"], ["quiz sinal e imagem", "quizzes.html#/quiz/sinais-imagens-esqueleto"], ["gestão (visitante)", "conteudo.html"]]) {
    await p.goto(`${URL}/${url}`);
    await p.waitForTimeout(600);
    await p.evaluate(() => document.querySelectorAll("details").forEach((d) => { d.open = true; }));
    await auditar(nome, p, largura);
  }
  // formulários alternativos de entrar
  await p.goto(`${URL}/entrar.html`);
  await p.click("#aba-cadastro"); await p.waitForTimeout(150); await auditar("entrar: cadastro", p, largura);
  await p.click("#aba-entrar"); await p.click("#abrir-recuperar"); await p.waitForTimeout(150); await auditar("entrar: recuperar", p, largura);
  await p.evaluate(() => document.querySelectorAll("#erro").forEach((e) => { e.hidden = false; e.textContent = "Mensagem de erro de exemplo"; }));
  await auditar("entrar: erro", p, largura);
  // resultado de um quiz
  await p.goto(`${URL}/quizzes.html#/quiz/esqueleto-axial-quiz`);
  await p.waitForSelector("fieldset");
  for (let i = 0; i < await p.locator("fieldset").count(); i++) await p.locator("fieldset").nth(i).locator("input").first().check();
  await p.click('button[type="submit"]'); await p.waitForSelector(".resultado"); await p.waitForTimeout(300);
  await auditar("quiz: resultado", p, largura);
  // atlas com seleção
  await p.goto(`${URL}/atlas.html#/atlas/esqueletico/femur-direito`);
  await p.waitForTimeout(900);
  await auditar("atlas: estrutura selecionada", p, largura);
  await ctx.close();
  for (const [email, nome] of [["estudante@demo.invalid", "painel estudante"], ["professor@demo.invalid", "painel professor"], ["admin@demo.invalid", "painel administrador"]]) {
    const c2 = await browser.newContext({ viewport: { width: largura, height: 900 } });
    const q = await c2.newPage();
    await q.goto(`${URL}/entrar.html`);
    await q.evaluate(async ([e, s]) => { await fetch("api/conta/entrar", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "anatomilibras" }, body: JSON.stringify({ email: e, senha: s }) }); }, [email, SENHA]);
    await q.goto(`${URL}/painel.html`);
    await q.waitForSelector("#titulo");
    await q.waitForTimeout(700);
    await q.evaluate(() => document.querySelectorAll("details").forEach((d) => { d.open = true; }));
    await auditar(nome, q, largura);
    if (email.startsWith("professor")) {
      await q.goto(`${URL}/conteudo.html`); await q.waitForSelector("#area:not([hidden])");
      await q.click('button:has-text("Nova videoaula")'); await q.waitForTimeout(300); await auditar("gestão: editor de aula", q, largura);
      await q.click("#aba-quizzes"); await q.waitForTimeout(200); await auditar("gestão: quizzes", q, largura);
    }
    await c2.close();
  }
}
await browser.close();
console.log(total ? `\n${total} problema(s) de contraste` : "\nSem problemas de contraste de texto");
process.exit(total ? 1 : 0);
