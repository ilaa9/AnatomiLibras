// Funções compartilhadas pelas páginas do AnatomiLibras (atlas, glossário e gestão).

export const $ = (id) => document.getElementById(id);

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    if (k === "text") node.textContent = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children) if (c !== null && c !== undefined && c !== false) node.append(c);
  return node;
}

// Modo estático (GitHub Pages): os dados vêm de arquivos JSON gerados por scripts/build_static.py.
export const ESTATICO = document.querySelector('meta[name="anatomilibras-modo"]')?.content === "estatico";

export async function api(path) {
  // caminhos relativos funcionam na raiz do servidor e em subcaminhos como /AnatomiLibras/
  const rel = path.replace(/^\//, "");
  const r = await fetch(ESTATICO ? `${rel}.json` : rel);
  if (!r.ok) throw new Error(`Falha ao carregar ${path} (${r.status})`);
  return r.json();
}

export const norm = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export function announce(msg) {
  const box = $("anuncio");
  if (box) box.textContent = msg;
}

// Link relativo para a mesma origem; vídeos enviados ficam em /media/ (somente no servidor).
export function mediaUrl(url) {
  return url && url.startsWith("/") ? url.slice(1) : url;
}

// Player de vídeo com velocidade e repetição (útil para ver o sinal com calma).
export function makePlayer(url, label) {
  const video = el("video", { controls: true, preload: "metadata", playsinline: true, "aria-label": label });
  video.src = mediaUrl(url);
  const speeds = [["0,5×", 0.5], ["0,75×", 0.75], ["1×", 1]];
  const group = el("div", { class: "velocidade", role: "group", "aria-label": `Velocidade do vídeo: ${label}` });
  const buttons = speeds.map(([text, rate]) => {
    const b = el("button", { type: "button", "aria-pressed": String(rate === 1) }, text);
    b.addEventListener("click", () => {
      video.playbackRate = rate;
      buttons.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    return b;
  });
  group.append(...buttons);
  const loop = el("input", { type: "checkbox" });
  loop.addEventListener("change", () => { video.loop = loop.checked; });
  group.append(el("label", { class: "repetir" }, loop, el("span", { text: "Repetir" })));
  return el("div", { class: "player" }, video, group);
}

// Caixa do sinal em LIBRAS: vídeo em destaque, selo de situação e aviso quando provisório.
export function renderSignBox(sign, name) {
  const cls = sign.status === "sem_video" ? "sem-video" : sign.status === "demonstracao" ? "demo" : "";
  const box = el("div", { class: `sinal ${cls}` });
  box.append(el("span", { class: `selo ${sign.status}`, text: sign.label }));
  if (sign.video_url) {
    box.append(makePlayer(sign.video_url, `Sinal em LIBRAS: ${name}`));
    if (sign.status === "demonstracao") {
      box.append(el("p", { class: "validacao",
        text: "Atenção: este vídeo é só uma demonstração do player. Ele não mostra nenhum sinal em LIBRAS. " +
          "O sinal real aparecerá aqui depois de gravado e validado por pessoas surdas e especialistas." }));
    }
    if (sign.status === "validado" && sign.validated_by) {
      box.append(el("p", { class: "validacao",
        text: `Validado por ${sign.validated_by} (${sign.validator_label}).` }));
    }
    if (sign.status === "provisorio") {
      box.append(el("p", { class: "validacao",
        text: "Conteúdo provisório: ainda não foi validado por pessoas surdas e especialistas em LIBRAS." }));
    }
  } else {
    box.append(el("p", {
      text: "Este sinal ainda não foi cadastrado. O AnatomiLibras não gera sinais automaticamente: " +
        "o vídeo só aparece depois do cadastro e da validação por pessoas surdas e especialistas.",
    }));
  }
  return box;
}

// ------------------------------------------------------------------ conta (Sprint 5)
export async function enviar(path, dados, metodo = "POST") {
  const r = await fetch(path.replace(/^\//, ""), {
    method: metodo,
    headers: { "Content-Type": "application/json", "X-Requested-With": "anatomilibras" },
    body: dados === undefined ? undefined : JSON.stringify(dados),
  });
  let corpo = null;
  try { corpo = await r.json(); } catch { /* resposta sem corpo */ }
  return { ok: r.ok, status: r.status, dados: corpo, erro: corpo?.error || (r.ok ? null : `Erro ${r.status}`) };
}

let quemPromise = null;
// Quem está conectado (null quando ninguém ou no modo estático). Também ajusta o item de menu da conta.
export function quemSou() {
  if (!quemPromise) {
    quemPromise = ESTATICO ? Promise.resolve(null)
      : fetch("api/conta/eu").then((r) => r.json()).then((u) => (u.autenticado ? u : null)).catch(() => null);
    quemPromise.then((u) => {
      const link = document.getElementById("nav-conta");
      if (!link) return;
      if (ESTATICO) { link.textContent = "Painéis (demonstração)"; link.href = "painel.html?demo=estudante"; }
      else if (u) { link.textContent = "Meu painel"; link.href = "painel.html"; }
      else { link.textContent = "Entrar"; link.href = "entrar.html"; }
    });
  }
  return quemPromise;
}

// Registra o acesso a um conteúdo para o painel do estudante (só quando há conta conectada).
export async function registrar(tipo, ref) {
  const u = await quemSou();
  if (u) enviar("api/eventos", { tipo, ref }).catch(() => {});
}
quemSou();
