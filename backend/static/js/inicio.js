// Página inicial: mantém links antigos do atlas (index.html#/atlas/...) e ajusta o convite de acordo com a conta.
import { $, quemSou, ESTATICO } from "./common.js?v=0.8.3";

if (location.hash.startsWith("#/atlas")) location.replace(`atlas.html${location.hash}`);

quemSou().then((u) => {
  const cta = $("cta-conta");
  if (u) { cta.textContent = "Ir para o meu painel"; cta.href = "painel.html"; }
  else if (ESTATICO) { cta.textContent = "Ver painéis de exemplo"; cta.href = "painel.html?demo=estudante"; }
});
