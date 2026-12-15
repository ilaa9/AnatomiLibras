// Gráficos simples em SVG, sempre acompanhados de uma tabela com os mesmos dados (acessibilidade).
import { el } from "./common.js?v=0.8.0";

const NS = "http://www.w3.org/2000/svg";
const svg = (tag, attrs = {}, ...kids) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  kids.forEach((k) => n.append(k));
  return n;
};
const txt = (s) => document.createTextNode(s);

export function tabela(titulo, colunas, linhas) {
  const t = el("table", { class: "tabela" }, el("caption", { text: titulo }));
  t.append(el("thead", {}, el("tr", {}, ...colunas.map((c) => el("th", { scope: "col", text: c })))));
  t.append(el("tbody", {}, ...linhas.map((l) => el("tr", {}, ...l.map((c) => el("td", { text: String(c ?? "—") }))))));
  return t;
}

// Linha: valores numéricos em ordem; rotulos opcionais (um por valor). Eixo y de 0 a max.
export function graficoLinha({ titulo, descricao, valores, rotulos, max = 100, unidade = "" }) {
  const W = 560, H = 220, L = 40, R = 12, T = 12, B = 30;
  const pw = W - L - R, ph = H - T - B;
  const x = (i) => L + (valores.length === 1 ? pw / 2 : (pw * i) / (valores.length - 1));
  const y = (v) => T + ph - (ph * Math.min(v, max)) / max;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${titulo}. ${descricao}`, class: "grafico" });
  for (const g of [0, max / 2, max]) {
    s.append(svg("line", { x1: L, x2: W - R, y1: y(g), y2: y(g), class: "grade" }));
    const t = svg("text", { x: L - 6, y: y(g) + 4, "text-anchor": "end", class: "eixo" }, txt(`${Math.round(g)}${unidade}`));
    s.append(t);
  }
  if (valores.length) {
    s.append(svg("polyline", { points: valores.map((v, i) => `${x(i)},${y(v)}`).join(" "), class: "linha", fill: "none" }));
    valores.forEach((v, i) => s.append(svg("circle", { cx: x(i), cy: y(v), r: 4, class: "ponto" })));
    if (rotulos) {
      const passo = Math.ceil(valores.length / 6);
      rotulos.forEach((r, i) => { if (i % passo === 0 || i === valores.length - 1) s.append(svg("text", { x: x(i), y: H - 8, "text-anchor": "middle", class: "eixo" }, txt(r))); });
    }
  }
  return s;
}

// Barras horizontais com <progress> real (lido por leitores de tela).
export function barras(itens) {
  const ul = el("ul", { class: "barras" });
  for (const it of itens) {
    const id = `b-${Math.random().toString(36).slice(2, 8)}`;
    const pr = el("progress", { id, max: String(it.max), value: String(it.valor), "aria-label": `${it.nome}: ${it.texto}` });
    ul.append(el("li", { class: it.classe || "" }, el("label", { for: id, text: it.nome }), pr, el("span", { class: "barra-texto", text: it.texto })));
  }
  return ul;
}

export function graficoBarrasVertical({ titulo, descricao, itens }) {
  const W = 560, H = 200, L = 36, B = 34, T = 10;
  const max = Math.max(1, ...itens.map((i) => i.valor));
  const bw = (W - L - 8) / itens.length;
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${titulo}. ${descricao}`, class: "grafico" });
  s.append(svg("line", { x1: L, x2: W - 8, y1: H - B, y2: H - B, class: "grade" }));
  s.append(svg("text", { x: L - 6, y: T + 8, "text-anchor": "end", class: "eixo" }, txt(String(max))));
  s.append(svg("text", { x: L - 6, y: H - B, "text-anchor": "end", class: "eixo" }, txt("0")));
  itens.forEach((it, i) => {
    const h = ((H - B - T) * it.valor) / max;
    s.append(svg("rect", { x: L + i * bw + 3, y: H - B - h, width: Math.max(2, bw - 6), height: h, class: "barra" }));
    if (i % Math.ceil(itens.length / 7) === 0) s.append(svg("text", { x: L + i * bw + bw / 2, y: H - 12, "text-anchor": "middle", class: "eixo" }, txt(it.rotulo)));
  });
  return s;
}
