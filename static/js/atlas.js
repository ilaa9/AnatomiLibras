import { AtlasViewer } from "./viewer.js";

const $ = (id) => document.getElementById(id);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    if (k === "text") node.textContent = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children) node.append(c);
  return node;
}

// Modo estático (GitHub Pages): os dados vêm de arquivos JSON gerados por scripts/build_static.py.
const ESTATICO = document.querySelector('meta[name="anatomilibras-modo"]')?.content === "estatico";

async function api(path) {
  // caminhos relativos funcionam na raiz do servidor e em subcaminhos como /AnatomiLibras/
  const rel = path.replace(/^\//, "");
  const r = await fetch(ESTATICO ? `${rel}.json` : rel);
  if (!r.ok) throw new Error(`Falha ao carregar ${path} (${r.status})`);
  return r.json();
}

const state = { systems: [], system: null, atlas: null, selected: null, filter: "" };
const viewer = new AtlasViewer($("canvas"), {
  onSelect: (slug) => selectStructure(slug, { fromViewer: true }),
  onHover: (name, x, y) => {
    const dica = $("dica");
    if (!name) { dica.hidden = true; return; }
    dica.textContent = name;
    dica.hidden = false;
    dica.style.transform = `translate(${Math.round(x + 14)}px, ${Math.round(y + 14)}px)`;
  },
});

function announce(msg) { $("anuncio").textContent = msg; }

// ------------------------------------------------------------------ rotas
function parseHash() {
  const [, , system, structure] = location.hash.split("/");
  return { system: system || null, structure: structure || null };
}
function setHash(system, structure) {
  const next = `#/atlas/${system}${structure ? "/" + structure : ""}`;
  if (location.hash !== next) history.replaceState(null, "", next);
}

// --------------------------------------------------------------- sistemas
function renderSystems() {
  const ul = $("sistemas");
  ul.replaceChildren();
  for (const s of state.systems) {
    const b = el("button", { type: "button", "data-slug": s.slug, "aria-pressed": "false" }, s.name);
    if (!s.has_model) b.append(el("span", { class: "tag", text: "(sem modelo)" }));
    b.addEventListener("click", () => loadSystem(s.slug));
    ul.append(el("li", {}, b));
  }
}

async function loadSystem(slug, { keepStructure = null } = {}) {
  $("carregando").hidden = false;
  $("carregando").textContent = "Carregando o modelo…";
  for (const b of $("sistemas").querySelectorAll("button")) {
    b.setAttribute("aria-pressed", String(b.dataset.slug === slug));
  }
  let atlas;
  try {
    atlas = await api(`/api/systems/${encodeURIComponent(slug)}/atlas`);
  } catch (err) {
    $("carregando").textContent = "Não foi possível carregar este sistema. Tente novamente.";
    announce("Erro ao carregar o sistema.");
    return;
  }
  state.system = slug;
  state.atlas = atlas;
  state.selected = null;
  state.filter = "";
  $("busca").value = "";
  viewer.setStructures(atlas.structures);
  viewer.resetView();

  const aviso = $("aviso-sistema");
  if (atlas.model) {
    aviso.hidden = true;
    $("carregando").hidden = true;
    announce(`${atlas.system.name} carregado: ${atlas.structures.length} estruturas.`);
  } else {
    aviso.hidden = false;
    aviso.textContent = `${atlas.system.name}: ${atlas.message} Use outro sistema por enquanto.`;
    $("carregando").hidden = false;
    $("carregando").textContent = "Sem modelo 3D para este sistema.";
    announce(aviso.textContent);
  }
  $("canvas").setAttribute("aria-label", `Modelo 3D: ${atlas.system.name}`);
  renderList();
  renderDetail(null);
  setHash(slug, null);
  if (keepStructure) selectStructure(keepStructure);
}

// ----------------------------------------------------------------- lista
function norm(t) { return t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }

function renderList() {
  const ul = $("estruturas");
  ul.replaceChildren();
  const all = state.atlas ? state.atlas.structures : [];
  const q = norm(state.filter.trim());
  const shown = all.filter((s) => !q || norm(s.name).includes(q));
  for (const s of shown) {
    const visible = viewer.items[viewer.indexOf(s.slug)]?.visible !== false;
    const nome = el("button", {
      type: "button", class: "nome", "data-slug": s.slug,
      "aria-pressed": String(state.selected === s.slug),
    }, s.name);
    nome.addEventListener("click", () => selectStructure(s.slug));
    const cb = el("input", { type: "checkbox", "aria-label": `Mostrar ${s.name} no modelo` });
    cb.checked = visible;
    cb.addEventListener("change", () => {
      viewer.setVisible(s.slug, cb.checked);
      announce(`${s.name} ${cb.checked ? "visível" : "oculto"} no modelo.`);
    });
    const label = el("label", { class: "mostrar" }, cb, el("span", { text: "Mostrar" }));
    ul.append(el("li", {}, nome, label));
  }
  $("contagem").textContent = all.length
    ? `${shown.length} de ${all.length} estruturas.`
    : "Este sistema ainda não tem estruturas cadastradas.";
}

// --------------------------------------------------------------- detalhe
function renderDetail(data) {
  const box = $("detalhe");
  box.replaceChildren();
  if (!data) {
    box.append(el("p", { class: "vazio", text: "Nenhuma estrutura selecionada. Escolha uma no modelo ou na lista." }));
    return;
  }
  box.append(
    el("h3", { text: data.name }),
    el("p", { class: "sistema-nome", text: data.system.name }),
    el("p", { text: data.description }),
  );
  if (!data.term) return;
  const { term } = data;
  box.append(
    el("h4", { text: "Termo no glossário" }),
    el("p", {}, el("strong", { text: term.name }), document.createTextNode(`: ${term.definition}`)),
    el("h4", { text: "Sinal em LIBRAS" }),
  );
  const sign = el("div", { class: `sinal ${term.sign.status === "sem_video" ? "sem-video" : ""}` });
  sign.append(el("span", { class: `selo ${term.sign.status}`, text: term.sign.label }));
  if (term.sign.video_url) {
    const video = el("video", { controls: true, preload: "metadata", "aria-label": `Sinal em LIBRAS: ${term.name}` });
    video.src = term.sign.video_url;
    sign.append(video);
    if (term.sign.status === "provisorio") {
      sign.append(el("p", { text: "Conteúdo provisório: ainda não foi validado por pessoas surdas e especialistas em LIBRAS." }));
    }
  } else {
    sign.append(el("p", {
      text: "Este sinal ainda não foi cadastrado. O AnatomiLibras não gera sinais automaticamente: " +
        "o vídeo só aparece depois do cadastro e da validação por pessoas surdas e especialistas.",
    }));
  }
  box.append(sign);
}

async function selectStructure(slug, { fromViewer = false } = {}) {
  state.selected = slug;
  if (!fromViewer) viewer.select(slug);
  for (const b of $("estruturas").querySelectorAll(".nome")) {
    b.setAttribute("aria-pressed", String(b.dataset.slug === slug));
  }
  if (!slug) {
    renderDetail(null);
    setHash(state.system, null);
    announce("Seleção removida.");
    return;
  }
  try {
    const data = await api(`/api/structures/${encodeURIComponent(slug)}`);
    if (state.selected !== slug) return; // seleção mudou enquanto carregava
    renderDetail(data);
    setHash(state.system, slug);
    announce(`Selecionado: ${data.name}. ${data.term ? data.term.sign.label + "." : ""}`);
  } catch (err) {
    renderDetail(null);
    announce("Não foi possível carregar os detalhes da estrutura.");
  }
}

// ---------------------------------------------------------------- créditos
async function renderCredits() {
  const ul = $("creditos");
  try {
    const items = await api("/api/credits");
    ul.replaceChildren();
    for (const m of items) {
      const li = el("li", {},
        el("strong", { text: m.title }),
        document.createTextNode(` (${m.system.name}, ${m.structure_count} estruturas). Autor: ${m.author}. Fonte: ${m.source}. Licença: `));
      if (m.license_url) li.append(el("a", { href: m.license_url, rel: "noopener noreferrer", text: m.license }));
      else li.append(document.createTextNode(m.license));
      li.append(document.createTextNode("."));
      ul.append(li);
    }
  } catch (err) {
    ul.replaceChildren(el("li", { text: "Não foi possível carregar os créditos." }));
  }
}

// ----------------------------------------------------------------- eventos
$("busca").addEventListener("input", (e) => { state.filter = e.target.value; renderList(); });

const ACTIONS = {
  esquerda: () => viewer.rotate(-0.2, 0),
  direita: () => viewer.rotate(0.2, 0),
  cima: () => viewer.rotate(0, -0.2),
  baixo: () => viewer.rotate(0, 0.2),
  mais: () => viewer.zoom(0.85),
  menos: () => viewer.zoom(1 / 0.85),
  restaurar: () => { viewer.resetView(); announce("Vista restaurada."); },
};
for (const b of document.querySelectorAll(".controles button")) {
  b.addEventListener("click", () => ACTIONS[b.dataset.acao]());
}

// reage ao botão voltar/avançar e a links colados na mesma página
window.addEventListener("hashchange", async () => {
  const route = parseHash();
  if (!route.system || !state.systems.some((s) => s.slug === route.system)) return;
  if (route.system !== state.system) {
    await loadSystem(route.system, { keepStructure: route.structure });
  } else if (route.structure !== state.selected) {
    await selectStructure(route.structure);
  }
});

// ------------------------------------------------------------------ início
(async function init() {
  try {
    state.systems = await api("/api/systems");
  } catch (err) {
    $("carregando").textContent = "Não foi possível carregar o atlas. Atualize a página.";
    return;
  }
  renderSystems();
  renderCredits();
  const route = parseHash();
  const first = state.systems.find((s) => s.slug === route.system) || state.systems.find((s) => s.has_model);
  await loadSystem(first.slug, { keepStructure: route.system === first.slug ? route.structure : null });
})();
