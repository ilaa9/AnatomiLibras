// Gera as imagens ilustrativas do glossário (backend/static/demo/<termo>.jpg) a partir do atlas 3D.
// São renderizações do modelo esquemático original do projeto (CC0), com a estrutura em destaque.
// Uso: NODE_PATH=<node_modules> node scripts/make_demo_images.mjs http://127.0.0.1:5055 <pasta_de_saida>
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const URL = process.argv[2] || "http://127.0.0.1:5055";
const OUT = process.argv[3] || "backend/static/demo";
const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 760, height: 900 }, deviceScaleFactor: 1 });

const terms = await (await fetch(`${URL}/api/terms`)).json();
let n = 0;
for (const t of terms) {
  const detail = await (await fetch(`${URL}/api/terms/${t.slug}`)).json();
  const st = detail.structures[0];
  await page.goto(`${URL}/index.html#/atlas/${st.system.slug}/${st.slug}`);
  await page.reload();
  await page.waitForFunction((slug) => document.querySelector("#detalhe h3") && document.querySelector('#estruturas .nome[aria-pressed="true"]')?.dataset.slug === slug, st.slug);
  await page.evaluate((slug) => { window.anatomilibras.viewer.focus(slug); }, st.slug);
  await page.waitForTimeout(250);
  await page.locator("#canvas").screenshot({ path: `${OUT}/${t.slug}.jpg`, type: "jpeg", quality: 82 });
  n++;
}
console.log(`${n} imagens geradas em ${OUT}`);
await browser.close();
