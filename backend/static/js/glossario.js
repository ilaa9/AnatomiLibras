import { makeAvatarPlayer } from "./avatar.js?v=0.8.1";
import { $, el, api, announce, norm, renderSignBox, mediaUrl, registrar } from "./common.js?v=0.8.1";

const state = { terms: [], systems: [], q: "", system: "", lastOpened: null };

// --------------------------------------------------------------------- lista
function rank(name, q) {
  const n = norm(name);
  if (n.startsWith(q)) return 0;
  if (n.split(/\s+/).some((w) => w.startsWith(q))) return 1;
  return n.includes(q) ? 2 : -1;
}

function filtered() {
  const q = norm(state.q.trim());
  return state.terms
    .filter((t) => !state.system || t.system.slug === state.system)
    .map((t) => [q ? rank(t.name, q) : 0, norm(t.name), t])
    .filter(([r]) => r >= 0)
    .sort((a, b) => a[0] - b[0] || a[1].localeCompare(b[1]))
    .map(([, , t]) => t);
}

function renderList() {
  const items = filtered();
  const ul = $("termos");
  ul.replaceChildren();
  for (const t of items) {
    const link = el("a", { href: `#/termo/${encodeURIComponent(t.slug)}`, "data-slug": t.slug, text: t.name });
    // não depende só do evento hashchange (alguns navegadores embutidos não o disparam ao tocar)
    link.addEventListener("click", (e) => {
      e.preventDefault();
      location.hash = `#/termo/${encodeURIComponent(t.slug)}`;
      route();
      window.scrollTo(0, 0);
    });
    const meta = el("p", { class: "meta" },
      el("span", { class: `selo ${t.sign_status}`, text: t.sign_label }),
      el("span", { class: "chip-sistema", text: t.system.name }));
    if (t.variant_count) meta.append(document.createTextNode(` · ${t.variant_count} variação(ões) regional(is)`));
    ul.append(el("li", { class: `sis-${t.system.slug}` }, el("h2", { class: "termo-nome" }, link), meta, el("p", { class: "previa", text: t.definition })));
  }
  $("contagem").textContent = items.length === state.terms.length && !state.q && !state.system
    ? `${items.length} termos.`
    : items.length
      ? `${items.length} de ${state.terms.length} termos encontrados.`
      : "Nenhum termo encontrado. Tente outra palavra ou escolha “Todos os sistemas”.";
}

// -------------------------------------------------------------------- termo
function section(title, ...content) {
  const h = el("h2", { text: title });
  return el("section", { class: "bloco" }, h, ...content);
}

async function showTerm(slug) {
  $("vista-lista").hidden = true;
  $("vista-termo").hidden = false;
  const box = $("termo");
  box.replaceChildren(el("p", { text: "Carregando o termo…" }));
  let t;
  try {
    t = await api(`/api/terms/${encodeURIComponent(slug)}`);
  } catch (err) {
    box.replaceChildren(el("h1", { text: "Termo não encontrado" }),
      el("p", { text: "Não encontramos esse termo. Volte ao glossário e tente buscar de novo." }));
    return;
  }
  document.title = `${t.name} — Glossário em LIBRAS — AnatomiLibras`;
  const title = el("h1", { tabindex: "-1", text: t.name });
  box.className = `sis-${t.system.slug} sis-card`;
  box.replaceChildren(title, el("p", { class: "sistema-nome" }, el("span", { class: "chip-sistema", text: t.system.name })));

  // 1) o sinal em LIBRAS, em destaque
  box.append(section("Sinal em LIBRAS", renderSignBox(t.sign, t.name)));

  // 1b) animação 3D de demonstração (formato que receberá os sinais reais depois de validados)
  box.append(section("Animação 3D (demonstração)", el("p", { class: "aviso-demo",
    text: "Atenção: esta animação é genérica e NÃO é um sinal em LIBRAS. Ela só demonstra como os sinais serão animados em 3D." }),
    makeAvatarPlayer("/static/demo/animacao-demonstracao.json", `Animação 3D de demonstração, não é um sinal em LIBRAS: ${t.name}`)));

  // 2) definição e imagem
  box.append(section("Definição", el("p", { text: t.definition })));
  if (t.image) {
    box.append(el("figure", { class: "ilustracao" }, el("img", { src: mediaUrl(t.image.url), alt: t.image.alt, loading: "lazy" }),
      el("figcaption", { text: t.image.alt })));
  }

  // 3) variações regionais
  const reg = section("Variações regionais");
  if (t.variants.length) {
    for (const v of t.variants) {
      const item = el("div", { class: "regiao" }, el("h3", { text: v.region }));
      item.append(renderSignBox(v.sign, `${t.name} (${v.region})`));
      if (v.notes) item.append(el("p", { class: "ajuda", text: v.notes }));
      reg.append(item);
    }
  } else {
    reg.append(el("p", { class: "ajuda", text: "Nenhuma variação regional cadastrada para este termo." }));
  }
  box.append(reg);

  // 4) ligação com o atlas
  if (t.structures.length) {
    const ul = el("ul", { class: "links" });
    for (const s of t.structures) {
      ul.append(el("li", {}, el("a", { href: `atlas.html#/atlas/${s.system.slug}/${s.slug}`, text: `${s.name} no atlas 3D` })));
    }
    box.append(section("No atlas 3D", ul));
  }
  title.focus({ preventScroll: false });
  registrar("termo", t.slug);
  announce(`${t.name}. ${t.sign.label}.`);
}

// --------------------------------------------------------------------- rotas
function route() {
  const m = location.hash.match(/^#\/termo\/([^/]+)/);
  if (m) {
    const slug = decodeURIComponent(m[1]);
    state.lastOpened = slug;
    showTerm(slug);
    return;
  }
  $("vista-termo").hidden = true;
  $("vista-lista").hidden = false;
  document.title = "Glossário anatômico em LIBRAS — AnatomiLibras";
  if (state.lastOpened) {
    const link = $("termos").querySelector(`a[data-slug="${CSS.escape(state.lastOpened)}"]`);
    if (link) link.focus();
  }
}

// ------------------------------------------------------------------- início
$("form-busca").addEventListener("submit", (e) => e.preventDefault());
$("busca").addEventListener("input", (e) => { state.q = e.target.value; renderList(); });
$("filtro-sistema").addEventListener("change", (e) => { state.system = e.target.value; renderList(); });
window.addEventListener("hashchange", route);
window.addEventListener("popstate", route);

(async function init() {
  try {
    [state.terms, state.systems] = await Promise.all([api("/api/terms"), api("/api/systems")]);
  } catch (err) {
    $("contagem").textContent = "Não foi possível carregar o glossário. Atualize a página.";
    return;
  }
  const sel = $("filtro-sistema");
  for (const s of state.systems) sel.append(el("option", { value: s.slug, text: s.name }));
  renderList();
  route();
})();
