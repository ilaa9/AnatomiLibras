// Player de avatar 3D em Canvas 2D (sem WebGL e sem dependências).
// Toca animações por quadros-chave (JSON). A animação incluída é só uma DEMONSTRAÇÃO: não é um sinal em LIBRAS.
// Sinais reais entrarão neste mesmo formato depois de capturados e validados por pessoas surdas e especialistas.
import { el, mediaUrl } from "./common.js?v=0.7.0";

const BG = "#16202c";
const rad = (d) => (d * Math.PI) / 180;
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

// ------------------------------------------------------------ animação
export function pose(anim, t) {
  const q = anim.quadros;
  if (t <= q[0].t) return q[0];
  if (t >= q[q.length - 1].t) return q[q.length - 1];
  let i = 0;
  while (q[i + 1].t < t) i++;
  const a = q[i], b = q[i + 1];
  let f = (t - a.t) / (b.t - a.t);
  f = f * f * (3 - 2 * f); // suavização
  const out = {};
  for (const c of anim.canais) out[c] = a[c] + (b[c] - a[c]) * f;
  return out;
}

// ------------------------------------------------------------ esqueleto
// Eixos: y para cima, +z para a frente do avatar. O braço direito do avatar fica em x negativo (como no atlas).
function arm(side, p) {
  const sign = side; // -1 direito, +1 esquerdo
  const shoulder = [sign * 0.2, 1.4, 0];
  // braço pendente (0,-1,0): a flexão leva o braço para a frente (+z) e a abdução o afasta do tronco
  const ab = rad(p.abd), fl = rad(p.flex);
  const down = [0, -Math.cos(fl), Math.sin(fl)];
  const u = unit([sign * Math.sin(ab), down[1] * Math.cos(ab), down[2] * Math.cos(ab)]);
  const elbow = add(shoulder, mul(u, 0.28));
  // cotovelo: dobra o antebraço para cima em torno do eixo x (o braço pendente leva o antebraço para a frente)
  const ce = rad(-p.cot);
  const v = unit([u[0], u[1] * Math.cos(ce) - u[2] * Math.sin(ce), u[1] * Math.sin(ce) + u[2] * Math.cos(ce)]);
  const wrist = add(elbow, mul(v, 0.26));
  // mão: eixo lateral e normal da palma, com giro do punho em torno do antebraço
  let l0 = cross(v, [0, 1, 0]);
  if (Math.hypot(...l0) < 0.2) l0 = cross(v, [1, 0, 0]);
  l0 = unit(l0);
  const r = rad(p.giro);
  const l = unit(add(mul(l0, Math.cos(r)), mul(cross(v, l0), Math.sin(r))));
  const pn = unit(cross(v, l));
  const palm = add(wrist, mul(v, 0.05));
  const fingers = [];
  const lens = [0.06, 0.075, 0.08, 0.075, 0.06];
  for (let i = 0; i < 5; i++) {
    const base = add(add(palm, mul(v, 0.045)), mul(l, (i - 2) * 0.022));
    const c1 = rad(p.curl * 80), c2 = rad(p.curl * 110);
    const d1 = unit(add(mul(v, Math.cos(c1)), mul(pn, Math.sin(c1))));
    const k1 = add(base, mul(d1, lens[i] * 0.55));
    const d2 = unit(add(mul(v, Math.cos(c1 + c2)), mul(pn, Math.sin(c1 + c2))));
    fingers.push([base, k1, add(k1, mul(d2, lens[i] * 0.45))]);
  }
  return { shoulder, elbow, wrist, palm, fingers };
}

function scene(p) {
  const prims = []; // { a, b, r, color }
  const body = "#b9c7da", skin = "#e9c6a6", accent = "#ffd23f";
  prims.push({ a: [0, 0.92, 0], b: [0, 1.38, 0], r: 0.11, color: body });          // tronco
  prims.push({ a: [-0.2, 1.4, 0], b: [0.2, 1.4, 0], r: 0.045, color: body });      // ombros
  prims.push({ a: [0, 1.46, 0], b: [0, 1.52, 0], r: 0.04, color: skin });          // pescoço
  prims.push({ a: [0, 1.64, 0], b: [0, 1.66, 0], r: 0.115, color: skin });         // cabeça
  prims.push({ a: [-0.09, 0.92, 0], b: [-0.09, 0.0, 0], r: 0.055, color: body });  // pernas
  prims.push({ a: [0.09, 0.92, 0], b: [0.09, 0.0, 0], r: 0.055, color: body });
  const right = arm(-1, p);
  const left = arm(1, { flex: 4, abd: 8, cot: 8, giro: 0, curl: 0.5 });
  for (const [a, c] of [[right, accent], [left, body]]) {
    prims.push({ a: a.shoulder, b: a.elbow, r: 0.04, color: body });
    prims.push({ a: a.elbow, b: a.wrist, r: 0.032, color: body });
    prims.push({ a: a.wrist, b: add(a.palm, mul(unit([a.palm[0] - a.wrist[0], a.palm[1] - a.wrist[1], a.palm[2] - a.wrist[2]]), 0.04)), r: 0.04, color: c === accent ? accent : skin });
    for (const f of a.fingers) {
      prims.push({ a: f[0], b: f[1], r: 0.011, color: c === accent ? accent : skin });
      prims.push({ a: f[1], b: f[2], r: 0.01, color: c === accent ? accent : skin });
    }
  }
  return prims;
}

// ------------------------------------------------------------ renderização
function shade(hex, k) {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.max(0, Math.min(255, Math.round(v * k))));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

function draw(ctx, W, H, prims, view) {
  ctx.fillStyle = BG;
  ctx.fillRect(0, 0, W, H);
  const cy = Math.cos(view.yaw), sy = Math.sin(view.yaw);
  const cp = Math.cos(view.pitch), sp = Math.sin(view.pitch);
  const focal = H * 1.5;
  const proj = (pt) => {
    let x = pt[0] - view.target[0], y = pt[1] - view.target[1], z = pt[2] - view.target[2];
    const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
    const y2 = y * cp - z1 * sp, z2 = y * sp + z1 * cp;
    const d = view.dist - z2; // câmera à frente do avatar (+z)
    const s = focal / d;
    return { x: W / 2 + x1 * s, y: H / 2 - y2 * s, d, s };
  };
  const items = prims.map((q) => {
    const a = proj(q.a), b = proj(q.b);
    return { a, b, r: q.r, color: q.color, depth: (a.d + b.d) / 2 };
  }).sort((m, n) => n.depth - m.depth);
  ctx.lineCap = "round";
  for (const it of items) {
    const k = 0.62 + 0.55 * Math.max(0, Math.min(1, (view.dist + 0.9 - it.depth) / 1.8));
    ctx.strokeStyle = shade(it.color, k);
    ctx.lineWidth = Math.max(2, it.r * 2 * (it.a.s + it.b.s) / 2);
    ctx.beginPath();
    ctx.moveTo(it.a.x, it.a.y);
    ctx.lineTo(it.b.x, it.b.y);
    ctx.stroke();
  }
}

// ------------------------------------------------------------ player
export function makeAvatarPlayer(url, label) {
  const canvas = el("canvas", { class: "avatar-canvas", tabindex: "0", role: "img", "aria-label": label });
  const wrap = el("div", { class: "avatar-tela" }, canvas);
  const root = el("div", { class: "avatar-player" }, wrap);
  const view = { yaw: 0.3, pitch: 0.05, dist: 2.1, target: [-0.05, 1.3, 0.1] };
  const st = { anim: null, t: 1.5, playing: false, rate: 1, loop: false, last: 0 };
  const ctx = canvas.getContext("2d");

  const render = () => {
    if (!st.anim) return;
    const dpr = window.devicePixelRatio || 1;
    const w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    draw(ctx, w, h, scene(pose(st.anim, st.t)), view);
  };

  const status = el("p", { class: "ajuda", role: "status" });
  const btn = (text, onClick, attrs = {}) => {
    const b = el("button", { type: "button", ...attrs }, text);
    b.addEventListener("click", onClick);
    return b;
  };
  const slider = el("input", { type: "range", min: "0", max: "1", step: "0.01", value: "0", "aria-label": "Posição da animação" });
  const play = btn("Tocar", () => toggle());
  const group = el("div", { class: "velocidade", role: "group", "aria-label": `Controles da animação: ${label}` });
  const rates = [["0,5×", 0.5], ["0,75×", 0.75], ["1×", 1]].map(([text, rate]) => {
    const b = btn(text, () => { st.rate = rate; rates.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); }, { "aria-pressed": String(rate === 1) });
    return b;
  });
  const loop = el("input", { type: "checkbox" });
  loop.addEventListener("change", () => { st.loop = loop.checked; });
  const girar = (d) => { view.yaw += d; render(); };
  group.append(play, ...rates, el("label", { class: "repetir" }, loop, el("span", { text: "Repetir" })),
    btn("↶ Girar", () => girar(-0.35), { "aria-label": "Girar o avatar para a esquerda" }),
    btn("Girar ↷", () => girar(0.35), { "aria-label": "Girar o avatar para a direita" }));
  const sliderBox = el("label", { class: "avatar-pos" }, el("span", { text: "Posição" }), slider);
  root.append(group, sliderBox, status);

  const stop = () => { st.playing = false; play.textContent = "Tocar"; };
  function frame(ts) {
    if (!st.playing) return;
    const dt = Math.min(0.1, (ts - st.last) / 1000);
    st.last = ts;
    const dur = st.anim.quadros[st.anim.quadros.length - 1].t;
    st.t += dt * st.rate;
    if (st.t >= dur) {
      if (st.loop) st.t %= dur; else { st.t = dur; stop(); }
    }
    slider.value = String(st.t / dur);
    render();
    if (st.playing) requestAnimationFrame(frame);
  }
  function toggle() {
    if (!st.anim) return;
    if (st.playing) { stop(); return; }
    const dur = st.anim.quadros[st.anim.quadros.length - 1].t;
    if (st.t >= dur) st.t = 0;
    st.playing = true;
    play.textContent = "Pausar";
    st.last = performance.now();
    requestAnimationFrame(frame);
  }
  slider.addEventListener("input", () => {
    if (!st.anim) return;
    stop();
    st.t = Number(slider.value) * st.anim.quadros[st.anim.quadros.length - 1].t;
    render();
  });

  // arrastar para girar; setas giram com o teclado
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag) return;
    view.yaw += (e.clientX - drag.x) * 0.01;
    view.pitch = Math.max(-0.5, Math.min(0.6, view.pitch + (e.clientY - drag.y) * 0.005));
    drag = { x: e.clientX, y: e.clientY };
    render();
  });
  canvas.addEventListener("pointerup", () => { drag = null; });
  canvas.addEventListener("pointercancel", () => { drag = null; });
  canvas.addEventListener("keydown", (e) => {
    const k = { ArrowLeft: -0.2, ArrowRight: 0.2 }[e.key];
    if (k) { e.preventDefault(); girar(k); }
  });
  if (typeof ResizeObserver !== "undefined") new ResizeObserver(render).observe(canvas);

  fetch(mediaUrl(url)).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((anim) => {
    st.anim = anim;
    canvas.setAttribute("aria-label", `${label}. ${anim.descricao}`);
    status.textContent = anim.aviso;
    render();
  }).catch(() => { status.textContent = "Não foi possível carregar a animação 3D."; });
  return root;
}
