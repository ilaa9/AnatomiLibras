import { $, ESTATICO, enviar, quemSou } from "./common.js?v=0.6.0";

function erro(msg) {
  const e = $("erro");
  e.textContent = msg || "";
  e.hidden = !msg;
}

function aba(cadastro) {
  $("form-entrar").hidden = cadastro;
  $("form-cadastro").hidden = !cadastro;
  $("aba-entrar").setAttribute("aria-pressed", String(!cadastro));
  $("aba-cadastro").setAttribute("aria-pressed", String(cadastro));
  erro("");
}

async function enviarForm(path, dados, botao) {
  botao.disabled = true;
  erro("");
  const r = await enviar(path, dados);
  botao.disabled = false;
  if (!r.ok) { erro(r.erro); return; }
  location.href = "painel.html";
}

if (ESTATICO) {
  $("area-conta").hidden = true;
  const aviso = $("aviso-estatico");
  aviso.hidden = false;
  aviso.innerHTML = "";
  const p = document.createElement("p");
  p.textContent = "Esta é a versão de demonstração (somente leitura): não há login nem cadastro aqui. Veja como seriam os painéis, com dados fictícios:";
  const ul = document.createElement("ul");
  for (const [k, n] of [["estudante", "Painel do estudante"], ["professor", "Painel do professor"], ["administrador", "Painel do administrador institucional"]]) {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = `painel.html?demo=${k}`;
    a.textContent = n;
    li.append(a);
    ul.append(li);
  }
  aviso.append(p, ul);
} else {
  quemSou().then((u) => { if (u) location.href = "painel.html"; });
  $("aba-entrar").addEventListener("click", () => aba(false));
  $("aba-cadastro").addEventListener("click", () => aba(true));
  $("form-entrar").addEventListener("submit", (e) => {
    e.preventDefault();
    enviarForm("api/conta/entrar", { email: $("e-email").value, senha: $("e-senha").value }, e.submitter);
  });
  $("form-cadastro").addEventListener("submit", (e) => {
    e.preventDefault();
    enviarForm("api/conta/cadastro", {
      nome: $("c-nome").value, email: $("c-email").value, senha: $("c-senha").value,
      codigo: $("c-codigo").value, aceite: $("c-aceite").checked,
    }, e.submitter);
  });
}
