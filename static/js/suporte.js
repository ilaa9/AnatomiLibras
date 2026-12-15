import { $, ESTATICO, enviar } from "./common.js?v=0.8.4";

if (ESTATICO) {
  const a = $("fb-estatico");
  a.hidden = false;
  a.textContent = "Na versão de demonstração (somente leitura) o envio está desativado. Para comentar, abra uma issue no repositório do projeto: github.com/ilaa9/AnatomiLibras/issues.";
  for (const c of $("form-fb").querySelectorAll("input, select, textarea, button")) c.disabled = true;
} else {
  $("form-fb").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("fb-ok").hidden = true;
    $("fb-erro").hidden = true;
    const r = await enviar("api/feedback", { tipo: $("fb-tipo").value, mensagem: $("fb-msg").value, contato: $("fb-contato").value });
    if (!r.ok) { $("fb-erro").textContent = r.erro; $("fb-erro").hidden = false; return; }
    $("fb-ok").textContent = "Mensagem enviada. Obrigado!";
    $("fb-ok").hidden = false;
    $("fb-msg").value = "";
  });
}
