import { $, el, api, announce, ESTATICO } from "./common.js?v=0.8.1";

let token = ""; // fica só na memória da página: não é gravado no navegador
let current = null; // termo aberto (detalhe da API)
let terms = [];

function show(id, text) {
  for (const x of ["msg", "erro"]) $(x).hidden = true;
  const box = $(id);
  box.textContent = text;
  box.hidden = false;
  announce(text);
}
const ok = (t) => show("msg", t);
const bad = (t) => show("erro", t);

async function adm(path, { method = "GET", json, form } = {}) {
  const headers = { Authorization: `Bearer ${token}` };
  let body;
  if (json) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
  if (form) body = form;
  let r;
  try {
    r = await fetch(path.replace(/^\//, ""), { method, headers, body });
  } catch (e) {
    throw new Error("Não foi possível falar com o servidor. Verifique a conexão.");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `Erro ${r.status}`);
  return data;
}

async function run(fn, success) {
  try {
    await fn();
    if (success) ok(success);
  } catch (e) {
    bad(e.message);
  }
}

// ------------------------------------------------------------------- acesso
async function login(e) {
  e.preventDefault();
  token = $("token").value;
  await run(async () => {
    await adm("/api/admin/ping");
    $("acesso").hidden = true;
    $("painel").hidden = false;
    await loadSystemsAndTerms();
    ok("Acesso liberado.");
  });
  if ($("painel").hidden) token = "";
}

async function loadSystemsAndTerms(select = "") {
  const systems = await api("/api/systems");
  if (!$("sistema").options.length) {
    for (const s of systems) $("sistema").append(el("option", { value: s.slug, text: s.name }));
  }
  terms = await api("/api/terms");
  const sel = $("sel-termo");
  sel.replaceChildren(el("option", { value: "", text: "Novo termo" }));
  for (const t of terms) sel.append(el("option", { value: t.slug, text: t.name }));
  sel.value = select;
  await openTerm(select);
}

// -------------------------------------------------------------------- termo
async function openTerm(slug) {
  $("detalhes").hidden = !slug;
  if (!slug) {
    current = null;
    $("form-termo").reset();
    $("salvar").textContent = "Criar termo";
    return;
  }
  current = await api(`/api/terms/${encodeURIComponent(slug)}`);
  $("nome").value = current.name;
  $("definicao").value = current.definition;
  $("sistema").value = current.system.slug;
  $("salvar").textContent = "Salvar alterações";
  await refreshDetails();
}

async function refreshDetails() {
  const t = current;
  const s = t.sign;
  $("situacao").textContent = `Situação atual: ${s.label}` +
    (s.status === "validado" ? `. Validado por ${s.validated_by} (${s.validator_label}).` : ".");
  $("rm-video").hidden = !s.video_url;
  $("validar").disabled = !s.video_url;
  $("provisorio").disabled = s.status !== "validado";

  const ul = $("variantes");
  ul.replaceChildren();
  if (!t.variants.length) ul.append(el("li", { text: "Nenhuma variação cadastrada." }));
  for (const v of t.variants) {
    const val = el("button", { type: "button", class: "botao" }, "Validar com os dados acima");
    val.addEventListener("click", () => run(async () => {
      current = await adm(`/api/admin/terms/${t.slug}/variants/${v.id}`, {
        method: "PUT", json: { status: "validado", validated_by: $("validador").value, validator_profile: $("perfil").value } });
      await refreshDetails();
    }, `Variação ${v.region} validada.`));
    const rm = el("button", { type: "button", class: "botao perigo" }, "Remover");
    rm.addEventListener("click", () => {
      if (!confirm(`Remover a variação ${v.region}? Isso apaga o vídeo dela.`)) return;
      run(async () => {
        current = await adm(`/api/admin/terms/${t.slug}/variants/${v.id}`, { method: "DELETE" });
        await refreshDetails();
      }, "Variação removida.");
    });
    ul.append(el("li", {}, el("strong", { text: v.region }),
      document.createTextNode(` — ${v.sign.label}`), el("span", { class: "acoes" }, val, rm)));
  }

  const hist = await adm(`/api/admin/terms/${t.slug}/history`);
  const ol = $("historico");
  ol.replaceChildren();
  for (const h of hist) ol.append(el("li", { text: `${h.at} UTC · ${h.action}: ${h.summary}` }));
}

$("form-acesso").addEventListener("submit", login);
$("sel-termo").addEventListener("change", (e) => run(() => openTerm(e.target.value)));

$("form-termo").addEventListener("submit", (e) => {
  e.preventDefault();
  const body = { name: $("nome").value, definition: $("definicao").value, system: $("sistema").value };
  run(async () => {
    const created = !current;
    const t = created
      ? await adm("/api/admin/terms", { method: "POST", json: body })
      : await adm(`/api/admin/terms/${current.slug}`, { method: "PUT", json: body });
    await loadSystemsAndTerms(t.slug);
    ok(created ? `Termo “${t.name}” criado.` : "Termo atualizado.");
  });
});

$("form-video").addEventListener("submit", (e) => {
  e.preventDefault();
  const form = new FormData();
  form.append("file", $("arq-video").files[0]);
  run(async () => {
    current = await adm(`/api/admin/terms/${current.slug}/video`, { method: "POST", form });
    $("form-video").reset();
    await refreshDetails();
  }, "Vídeo enviado. O sinal está como provisório até ser validado.");
});

$("rm-video").addEventListener("click", () => {
  if (!confirm("Remover o vídeo deste sinal? O arquivo será apagado.")) return;
  run(async () => {
    current = await adm(`/api/admin/terms/${current.slug}/video`, { method: "DELETE" });
    await refreshDetails();
  }, "Vídeo removido.");
});

$("validar").addEventListener("click", () => run(async () => {
  current = await adm(`/api/admin/terms/${current.slug}`, {
    method: "PUT", json: { sign_status: "validado", validated_by: $("validador").value, validator_profile: $("perfil").value } });
  await refreshDetails();
}, "Sinal marcado como validado."));

$("provisorio").addEventListener("click", () => run(async () => {
  current = await adm(`/api/admin/terms/${current.slug}`, { method: "PUT", json: { sign_status: "provisorio" } });
  await refreshDetails();
}, "Sinal voltou para provisório."));

$("form-imagem").addEventListener("submit", (e) => {
  e.preventDefault();
  const form = new FormData();
  form.append("file", $("arq-imagem").files[0]);
  form.append("alt", $("alt").value);
  run(async () => {
    current = await adm(`/api/admin/terms/${current.slug}/image`, { method: "POST", form });
    $("form-imagem").reset();
  }, "Imagem enviada.");
});

$("form-variante").addEventListener("submit", (e) => {
  e.preventDefault();
  const form = new FormData();
  form.append("file", $("arq-variante").files[0]);
  form.append("region", $("regiao").value);
  form.append("notes", $("obs").value);
  run(async () => {
    current = await adm(`/api/admin/terms/${current.slug}/variants`, { method: "POST", form });
    $("form-variante").reset();
    await refreshDetails();
  }, "Variação regional adicionada como provisória.");
});

if (ESTATICO) {
  $("aviso-estatico").hidden = false;
  $("acesso").hidden = true;
}
