// Visualizador 3D em Canvas 2D (sem WebGL e sem dependências).
// Geometria -> triângulos -> projeção em perspectiva -> ordenação por profundidade (algoritmo do pintor).
// Funciona em qualquer navegador com Canvas 2D e permite seleção de estruturas por clique/toque.

const FOV_FOCAL = 1.59; // distância focal relativa à altura do canvas
const DEFAULT_VIEW = { yaw: 0, pitch: 0.08, dist: 3.4, target: [0, 0.88, 0] };
const SHADE_LEVELS = 16;
const SELECT_COLOR = "#ffd23f";
const BACKGROUND = "#16202c";

// ---------------------------------------------------------------- geometria
function ellipsoidTriangles(c, r, nLat = 8, nLon = 12) {
  const ring = [];
  for (let i = 0; i <= nLat; i++) {
    const th = (Math.PI * i) / nLat;
    const row = [];
    for (let j = 0; j <= nLon; j++) {
      const ph = (2 * Math.PI * j) / nLon;
      row.push([
        c[0] + r[0] * Math.sin(th) * Math.cos(ph),
        c[1] + r[1] * Math.cos(th),
        c[2] + r[2] * Math.sin(th) * Math.sin(ph),
      ]);
    }
    ring.push(row);
  }
  const out = [];
  for (let i = 0; i < nLat; i++) {
    for (let j = 0; j < nLon; j++) {
      const a = ring[i][j], b = ring[i + 1][j], d = ring[i][j + 1], e = ring[i + 1][j + 1];
      out.push(...a, ...b, ...d, ...d, ...b, ...e);
    }
  }
  return out;
}

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (a) => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};

function catmullRom(pts, steps) {
  if (pts.length < 3) return pts.map((p) => p.slice());
  const out = [];
  const P = [pts[0], ...pts, pts[pts.length - 1]];
  for (let i = 1; i < P.length - 2; i++) {
    for (let s = 0; s < steps; s++) {
      const t = s / steps, t2 = t * t, t3 = t2 * t;
      out.push([0, 1, 2].map((k) =>
        0.5 * ((2 * P[i][k]) + (-P[i - 1][k] + P[i + 1][k]) * t +
          (2 * P[i - 1][k] - 5 * P[i][k] + 4 * P[i + 1][k] - P[i + 2][k]) * t2 +
          (-P[i - 1][k] + 3 * P[i][k] - 3 * P[i + 1][k] + P[i + 2][k]) * t3)));
    }
  }
  out.push(pts[pts.length - 1].slice());
  return out;
}

function tubeTriangles(ctrl, radius, steps = 3, sides = 8) {
  const pts = catmullRom(ctrl, steps);
  const n = pts.length;
  const radii = [];
  for (let i = 0; i < n; i++) {
    if (!Array.isArray(radius)) { radii.push(radius); continue; }
    const f = (i / (n - 1)) * (radius.length - 1);
    const k = Math.min(Math.floor(f), radius.length - 2);
    radii.push(radius[k] + (radius[k + 1] - radius[k]) * (f - k));
  }
  const rings = [];
  let normal = null;
  for (let i = 0; i < n; i++) {
    const T = norm(sub(pts[Math.min(i + 1, n - 1)], pts[Math.max(i - 1, 0)]));
    if (!normal) {
      const helper = Math.abs(T[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
      normal = norm(cross(helper, T));
    } else {
      const d = dot(normal, T);
      normal = norm([normal[0] - T[0] * d, normal[1] - T[1] * d, normal[2] - T[2] * d]);
    }
    const B = cross(T, normal);
    const ring = [];
    for (let k = 0; k < sides; k++) {
      const a = (2 * Math.PI * k) / sides;
      const ca = Math.cos(a) * radii[i], sa = Math.sin(a) * radii[i];
      ring.push([
        pts[i][0] + normal[0] * ca + B[0] * sa,
        pts[i][1] + normal[1] * ca + B[1] * sa,
        pts[i][2] + normal[2] * ca + B[2] * sa,
      ]);
    }
    rings.push(ring);
  }
  const out = [];
  for (let i = 0; i < n - 1; i++) {
    for (let k = 0; k < sides; k++) {
      const k2 = (k + 1) % sides;
      const a = rings[i][k], b = rings[i + 1][k], d = rings[i][k2], e = rings[i + 1][k2];
      out.push(...a, ...b, ...d, ...d, ...b, ...e);
    }
  }
  for (const [idx, ring] of [[0, rings[0]], [n - 1, rings[n - 1]]]) {
    for (let k = 0; k < sides; k++) out.push(...pts[idx], ...ring[k], ...ring[(k + 1) % sides]);
  }
  return out;
}

export function buildTriangles(geometry) {
  const out = [];
  for (const g of geometry) {
    if (g.type === "ellipsoid") out.push(...ellipsoidTriangles(g.c, g.r));
    else if (g.type === "tube") out.push(...tubeTriangles(g.pts, g.r, g.sub || 3));
  }
  return out;
}

// -------------------------------------------------------------------- cores
function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function shadeTable(hex, mix = 0) {
  const base = hexToRgb(hex);
  const table = [];
  for (let l = 0; l < SHADE_LEVELS; l++) {
    const k = 0.3 + 0.7 * (l / (SHADE_LEVELS - 1));
    const c = base.map((v) => Math.min(255, Math.round(v * k + (255 - v * k) * mix)));
    table.push(`rgb(${c[0]},${c[1]},${c[2]})`);
  }
  return table;
}

// ---------------------------------------------------------------- visualizador
export class AtlasViewer {
  constructor(canvas, { onSelect = () => {}, onHover = () => {} } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelect = onSelect;
    this.onHover = onHover;
    this.view = { ...DEFAULT_VIEW, target: [...DEFAULT_VIEW.target] };
    this.items = [];
    this.selected = -1;
    this.hovered = -1;
    this.pointers = new Map();
    this.dirty = true;
    this._light = norm([-0.4, 0.6, 0.7]);
    this._bind();
    this._resize();
    this._loop();
  }

  // ---- dados
  setStructures(list) {
    this.items = list.map((s) => ({
      slug: s.slug, name: s.name, visible: true,
      tris: Float32Array.from(buildTriangles(s.geometry)),
      palette: shadeTable(s.color),
      paletteHover: shadeTable(s.color, 0.25),
      paletteSelected: shadeTable(SELECT_COLOR),
    }));
    this.total = this.items.reduce((n, it) => n + it.tris.length / 9, 0);
    this.sx = new Float32Array(this.total * 6);
    this.depth = new Float32Array(this.total);
    this.shade = new Uint8Array(this.total);
    this.owner = new Uint16Array(this.total);
    this.order = new Uint32Array(this.total);
    this.drawn = 0;
    this.selected = -1;
    this.hovered = -1;
    this.dirty = true;
  }
  indexOf(slug) { return this.items.findIndex((it) => it.slug === slug); }
  setVisible(slug, visible) {
    const i = this.indexOf(slug);
    if (i < 0) return;
    this.items[i].visible = visible;
    if (!visible && this.selected === i) { this.selected = -1; this.onSelect(null); }
    this.dirty = true;
  }
  select(slug, { notify = false } = {}) {
    const i = slug ? this.indexOf(slug) : -1;
    this.selected = i;
    this.dirty = true;
    if (notify) this.onSelect(i >= 0 ? this.items[i].slug : null);
  }

  // ---- câmera
  // Enquadra uma estrutura (usado também para gerar as imagens de demonstração do glossário).
  focus(slug) {
    const it = this.items[this.indexOf(slug)];
    if (!it) return;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < it.tris.length; i += 3) {
      for (let a = 0; a < 3; a++) {
        lo[a] = Math.min(lo[a], it.tris[i + a]);
        hi[a] = Math.max(hi[a], it.tris[i + a]);
      }
    }
    const extent = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
    this.view.target = [0, 1, 2].map((a) => (lo[a] + hi[a]) / 2);
    this.view.dist = Math.max(0.9, Math.min(6, extent * 4));
    this.dirty = true;
  }
  resetView() {
    this.view = { ...DEFAULT_VIEW, target: [...DEFAULT_VIEW.target] };
    this.dirty = true;
  }
  rotate(dYaw, dPitch) {
    this.view.yaw += dYaw;
    this.view.pitch = Math.max(-1.4, Math.min(1.4, this.view.pitch + dPitch));
    this.dirty = true;
  }
  zoom(factor) {
    this.view.dist = Math.max(0.6, Math.min(6, this.view.dist * factor));
    this.dirty = true;
  }
  pan(dx, dy) {
    // desloca o alvo no plano da tela, proporcional à distância
    const { yaw, pitch, dist } = this.view;
    const k = dist * 0.5;
    const right = [Math.cos(yaw), 0, -Math.sin(yaw)];
    const up = [Math.sin(yaw) * Math.sin(pitch), Math.cos(pitch), Math.cos(yaw) * Math.sin(pitch)];
    for (let a = 0; a < 3; a++) this.view.target[a] += (right[a] * dx + up[a] * dy) * k;
    this.view.target[1] = Math.max(0, Math.min(1.8, this.view.target[1]));
    this.dirty = true;
  }

  // ---- renderização
  _project(x, y, z) {
    const { yaw, pitch, dist, target } = this.view;
    const px = x - target[0], py = y - target[1], pz = z - target[2];
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const x1 = px * cy + pz * sy;
    const z1 = -px * sy + pz * cy;
    const y2 = py * cp - z1 * sp;
    const z2 = py * sp + z1 * cp;
    return [x1, y2, z2, dist - z2];
  }

  draw() {
    const { ctx, canvas } = this;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.fillStyle = BACKGROUND;
    ctx.fillRect(0, 0, w, h);
    if (!this.total) { this.drawn = 0; return; }

    const focal = h * FOV_FOCAL, cx = w / 2, cy0 = h / 2;
    const L = this._light;
    let n = 0;
    for (let s = 0; s < this.items.length; s++) {
      const it = this.items[s];
      if (!it.visible) continue;
      const t = it.tris;
      for (let i = 0; i < t.length; i += 9) {
        const a = this._project(t[i], t[i + 1], t[i + 2]);
        const b = this._project(t[i + 3], t[i + 4], t[i + 5]);
        const c = this._project(t[i + 6], t[i + 7], t[i + 8]);
        if (a[3] < 0.1 || b[3] < 0.1 || c[3] < 0.1) continue;
        const nrm = norm(cross(sub(b, a), sub(c, a)));
        const lit = 0.25 + 0.75 * Math.abs(dot(nrm, L));
        const o = n * 6;
        this.sx[o] = cx + (a[0] * focal) / a[3]; this.sx[o + 1] = cy0 - (a[1] * focal) / a[3];
        this.sx[o + 2] = cx + (b[0] * focal) / b[3]; this.sx[o + 3] = cy0 - (b[1] * focal) / b[3];
        this.sx[o + 4] = cx + (c[0] * focal) / c[3]; this.sx[o + 5] = cy0 - (c[1] * focal) / c[3];
        this.depth[n] = (a[3] + b[3] + c[3]) / 3;
        this.shade[n] = Math.min(SHADE_LEVELS - 1, Math.round(lit * (SHADE_LEVELS - 1)));
        this.owner[n] = s;
        this.order[n] = n;
        n++;
      }
    }
    this.drawn = n;
    const order = this.order.subarray(0, n);
    const depth = this.depth;
    order.sort((p, q) => depth[q] - depth[p]); // mais distantes primeiro

    ctx.lineWidth = 0.7;
    ctx.lineJoin = "round";
    for (let k = 0; k < n; k++) {
      const i = order[k], o = i * 6, s = this.owner[i], it = this.items[s];
      const pal = s === this.selected ? it.paletteSelected : s === this.hovered ? it.paletteHover : it.palette;
      const col = pal[this.shade[i]];
      ctx.fillStyle = col;
      ctx.strokeStyle = col;
      ctx.beginPath();
      ctx.moveTo(this.sx[o], this.sx[o + 1]);
      ctx.lineTo(this.sx[o + 2], this.sx[o + 3]);
      ctx.lineTo(this.sx[o + 4], this.sx[o + 5]);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    const d = this.canvas.dataset;
    d.yaw = this.view.yaw.toFixed(3);
    d.pitch = this.view.pitch.toFixed(3);
    d.dist = this.view.dist.toFixed(3);
    d.triangles = String(n);
  }

  pick(px, py) {
    const order = this.order;
    for (let k = this.drawn - 1; k >= 0; k--) {
      const i = order[k], o = i * 6;
      const x1 = this.sx[o], y1 = this.sx[o + 1], x2 = this.sx[o + 2], y2 = this.sx[o + 3];
      const x3 = this.sx[o + 4], y3 = this.sx[o + 5];
      const den = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3);
      if (Math.abs(den) < 1e-9) continue;
      const a = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / den;
      const b = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / den;
      if (a >= 0 && b >= 0 && 1 - a - b >= 0) return this.owner[i];
    }
    return -1;
  }

  _loop() {
    const tick = () => {
      if (this.dirty) { this.dirty = false; this.draw(); }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    this.dpr = dpr;
    this.canvas.width = Math.max(1, Math.round(w * dpr));
    this.canvas.height = Math.max(1, Math.round(h * dpr));
    this.dirty = true;
  }

  // ---- entrada (mouse, toque e teclado)
  _local(e) {
    const r = this.canvas.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  }
  _bind() {
    const c = this.canvas;
    new ResizeObserver(() => this._resize()).observe(c);

    c.addEventListener("pointerdown", (e) => {
      c.setPointerCapture(e.pointerId);
      c.focus({ preventScroll: true });
      this.pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, moved: 0 });
      this._pinch = this.pointers.size === 2 ? this._pinchState() : null;
    });
    c.addEventListener("pointermove", (e) => {
      const p = this.pointers.get(e.pointerId);
      if (!p) {
        if (e.pointerType === "mouse") this._hover(e);
        return;
      }
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      p.x = e.clientX; p.y = e.clientY;
      p.moved = Math.max(p.moved, Math.hypot(e.clientX - p.sx, e.clientY - p.sy));
      const h = c.clientHeight || 1;
      if (this.pointers.size >= 2) {
        const st = this._pinchState();
        if (this._pinch) {
          this.zoom(this._pinch.d / Math.max(st.d, 1));
          this.pan(-(st.cx - this._pinch.cx) / h, (st.cy - this._pinch.cy) / h);
        }
        this._pinch = st;
      } else if (e.shiftKey || e.buttons === 2 || e.buttons === 4) {
        this.pan(-dx / h, dy / h);
      } else {
        this.rotate(dx * 0.008, dy * 0.008);
      }
    });
    const end = (e) => {
      const p = this.pointers.get(e.pointerId);
      this.pointers.delete(e.pointerId);
      this._pinch = null;
      if (p && p.moved < 5 && e.type === "pointerup" && this.pointers.size === 0) {
        const [x, y] = this._local(e);
        const hit = this.pick(x, y);
        this.selected = hit;
        this.dirty = true;
        this.onSelect(hit >= 0 ? this.items[hit].slug : null);
      }
    };
    c.addEventListener("pointerup", end);
    c.addEventListener("pointercancel", end);
    c.addEventListener("pointerleave", () => {
      if (this.hovered !== -1) { this.hovered = -1; this.dirty = true; this.onHover(null, 0, 0); }
    });
    c.addEventListener("contextmenu", (e) => e.preventDefault());
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom(Math.exp(e.deltaY * 0.0012));
    }, { passive: false });

    c.addEventListener("keydown", (e) => {
      const step = 0.12;
      const pan = e.shiftKey;
      let handled = true;
      switch (e.key) {
        case "ArrowLeft": pan ? this.pan(-0.05, 0) : this.rotate(-step, 0); break;
        case "ArrowRight": pan ? this.pan(0.05, 0) : this.rotate(step, 0); break;
        case "ArrowUp": pan ? this.pan(0, 0.05) : this.rotate(0, -step); break;
        case "ArrowDown": pan ? this.pan(0, -0.05) : this.rotate(0, step); break;
        case "+": case "=": this.zoom(0.88); break;
        case "-": case "_": this.zoom(1 / 0.88); break;
        case "0": case "Home": this.resetView(); break;
        default: handled = false;
      }
      if (handled) e.preventDefault();
    });
  }
  _pinchState() {
    const [a, b] = [...this.pointers.values()];
    return { d: Math.hypot(a.x - b.x, a.y - b.y), cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2 };
  }
  _hover(e) {
    const [x, y] = this._local(e);
    const hit = this.pick(x, y);
    if (hit !== this.hovered) {
      this.hovered = hit;
      this.dirty = true;
      this.onHover(hit >= 0 ? this.items[hit].name : null, x, y);
    } else if (hit >= 0) {
      this.onHover(this.items[hit].name, x, y);
    }
    this.canvas.style.cursor = hit >= 0 ? "pointer" : "grab";
  }
}
