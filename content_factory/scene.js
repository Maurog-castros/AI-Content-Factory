/* Dibuja los fotogramas en un worker. Recibe los datos de render.py y es determinista: el mismo segundo da la misma imagen. */
let D, W, H, G, tall, c, g;
const F = '"Segoe UI","Noto Sans",sans-serif', TEAL = '#64e3ca', WARM = '#ffd27d', TXT = '#f3f7ff', MUT = '#a9b9d3', INK = '#0b1527';
const COLORS = ['#4a6fb5', '#2f9d94', '#7a5fc0', '#d99a3c'], LIGHTS = [TEAL, '#83aaff', WARM];
const clamp = x => Math.min(1, Math.max(0, x)), p = (t, a, d) => clamp((t - a) / d), mix = (a, b, x) => a + (b - a) * x;
const ease = x => 1 - (1 - x) ** 3, back = x => x <= 0 ? 0 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2;
const rnd = n => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };

function box(x, y, w, h, r, fill, stroke, line = 4) {
  g.beginPath(); g.roundRect(x, y, w, h, r);
  if (fill) { g.fillStyle = fill; g.fill(); }
  if (stroke) { g.strokeStyle = stroke; g.lineWidth = line; g.stroke(); }
}
function alpha(a, draw) { if (a <= 0) return; g.save(); g.globalAlpha *= clamp(a); draw(); g.restore(); }
function scaled(x, y, s, draw) { if (s <= 0) return; g.save(); g.translate(x, y); g.scale(s, s); draw(); g.restore(); }
function font(size, weight) { g.font = `${weight} ${size}px ${F}`; g.textBaseline = 'middle'; g.textAlign = 'center'; }
/* Reduce el tamaño hasta que el texto quepa en el ancho y el número de líneas. */
function fit(text, width, size, weight, maxLines = 1) {
  for (; ; size -= 2) {
    font(size, weight);
    const lines = [''];
    for (const word of text.split(/\s+/)) {
      const next = lines.at(-1) ? lines.at(-1) + ' ' + word : word;
      if (g.measureText(next).width <= width || !lines.at(-1)) lines[lines.length - 1] = next; else lines.push(word);
    }
    if (size <= 18 || lines.length <= maxLines && lines.every(l => g.measureText(l).width <= width)) return { lines, size };
  }
}
function label(text, x, y, width, size, color, weight = 800) {
  const f = fit(text, width, size, weight); g.fillStyle = color; g.fillText(f.lines.join(' '), x, y);
}
function block(text, x, y, width, size, color, maxLines = 2) {
  let f = fit(text, width, size, 900, 1);
  if (f.size < size * .7) f = fit(text, width, tall ? size : 54, 900, maxLines);
  const step = f.size * 1.12; g.fillStyle = color;
  f.lines.forEach((l, i) => g.fillText(l, x, y + (i - (f.lines.length - 1) / 2) * step));
}

function sky(T) {
  const q = g.createLinearGradient(0, 0, 0, G); q.addColorStop(0, '#0a1020'); q.addColorStop(1, '#1d3157');
  g.fillStyle = q; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 70; i++) {
    g.fillStyle = `rgba(255,255,255,${.15 + .35 * rnd(i + 9) * (1 + Math.sin(T * 1.5 + i)) / 2})`;
    g.beginPath(); g.arc(rnd(i) * W, rnd(i + 50) * G * .7, 1.5 + rnd(i + 20) * 2, 0, 7); g.fill();
  }
  const count = Math.ceil(W / 92) + 6, k = tall ? 1 : .7;
  for (let L = 0; L < 2; L++) for (let i = 0; i < count; i++) {
    const w = 90 + rnd(i + L * 31) * 70, h = k * ((L ? 150 : 270) + rnd(i * 3 + L * 17) * (L ? 170 : 260)), x = i * 92 - 20 - T * (L ? 5 : 2.5);
    const r = ease(p(T, .1 + rnd(i + L) * .9, 1.1));
    box(x, G - h * r, w, h * r, [8, 8, 0, 0], L ? '#223862' : '#1a2b4d');
    if (L && r > .95) for (let n = 0; n < 4; n++) if (rnd(i * 5 + n) > .45) box(x + 18 + (n % 2) * 36, G - h + 24 + (n >> 1) * 52, 16, 22, 3, '#ffd27d55');
  }
  g.fillStyle = '#0c1426'; g.fillRect(0, G, W, H - G); g.fillStyle = '#31507f'; g.fillRect(0, G, W, 6);
}

/* Edificio que emerge del suelo. Con `lit` (0 a 1) se encienden sus ventanas. */
function building(x, w, h, color, grow, lit = 1, inside) {
  if (grow <= 0) return;
  g.save(); g.beginPath(); g.rect(0, 0, W, G); g.clip(); g.translate(x, G + h * (1 - grow));
  box(-w * .18, -h - 26, w * .36, 34, 8, color); box(-w / 2, -h, w, h + 40, [20, 20, 0, 0], color);
  box(-w / 2, -h, w * .1, h + 40, [20, 0, 0, 0], '#ffffff22');
  if (inside) inside(-w / 2, -h, w, h);
  else {
    const cols = Math.max(2, Math.round(w / 90)), rows = Math.max(1, Math.floor((h - 60) / 88)), cw = w / (cols + .6);
    for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) {
      const wx = -w / 2 + cw * (k + .42), wy = -h + 46 + r * 88;
      box(wx, wy, cw * .72, 50, 8, '#0c162a99');
      if (rnd(r * 7 + k * 3 + Math.round(x)) > .28) alpha(lit, () => box(wx, wy, cw * .72, 50, 8, WARM));
    }
  }
  g.restore();
}

/* Tres plantillas neutras: muestran las palabras clave cuando se dicen, sin inventar relaciones entre ellas. */
const TEMPLATES = [
  function tower(t, s, top) { // Un piso por palabra clave.
    const n = s.terms.length, w = Math.min(620, W * .56), h = Math.min(G - top - 40, n * 210 + 70);
    const side = i => building(W / 2 + (i ? 1 : -1) * (w / 2 + 150), 190, h * (i ? .62 : .48), COLORS[i * 2], ease(p(t, .15 + i * .15, .6)));
    alpha(.45, () => { side(0); side(1); });
    building(W / 2, w, h, COLORS[1], back(p(t, 0, .7)), 1, (x, y) => {
      box(x + 26, y + 34, w - 52, h - 34, [16, 16, 0, 0], INK);
      const floor = (h - 60) / n;
      s.terms.forEach((term, i) => {
        const cy = y + 46 + floor * (i + .5);
        box(x + 46, cy - floor / 2 + 10, w - 92, floor - 20, 16, '#ffffff0d');
        scaled(0, cy, back(p(t, term.t - .15, .45)), () => {
          box(x + 46, -floor / 2 + 10, w - 92, floor - 20, 16, LIGHTS[i % 3]);
          label(term.text, 0, 0, w - 140, Math.min(76, floor * .42), INK, 900);
        });
      });
    });
  },
  function signs(t, s, top) { // Un letrero por palabra clave.
    const n = s.terms.length, slot = Math.min(520, (W - 80) / n), w = slot * .66, room = G - top;
    s.terms.forEach((term, i) => {
      const x = W / 2 + (i - (n - 1) / 2) * slot, h = room * [.44, .62, .5][i % 3], on = p(t, term.t - .15, .35);
      building(x, w, h, COLORS[i % 4], back(p(t, i * .12, .7)), .25 + .75 * on);
      const y = G - h - 100, sw = slot - 26;
      alpha(p(t, .5 + i * .12, .3), () => {
        g.fillStyle = '#3b5078'; g.fillRect(x - sw * .3, y + 40, 10, 48); g.fillRect(x + sw * .3 - 10, y + 40, 10, 48);
        scaled(x, y, 1 + .1 * Math.sin(Math.PI * on), () => {
          if (on > 0) { g.shadowColor = LIGHTS[i % 3]; g.shadowBlur = 40 * on; }
          box(-sw / 2, -52, sw, 104, 20, '#12233f', on > 0 ? LIGHTS[i % 3] : '#3b5078', 7); g.shadowBlur = 0;
          alpha(on, () => label(term.text, 0, 2, sw - 44, 58, TXT, 900));
        });
      });
    });
  },
  function board(t, s, top) { // Panel con una línea por palabra clave.
    const n = s.terms.length, w = Math.min(860, W - 120), row = Math.min(150, (G - top) * .62 / n), h = row * n + 50, y = top + (tall ? 50 : 10);
    [.12, .32, .5, .68, .88].forEach((x, i) => building(W * x, W * .13, (G - y - h - 60) * [.7, .95, .6, .9, .75][i], COLORS[i % 4], ease(p(t, i * .1, .6))));
    scaled(W / 2, y + h / 2, back(p(t, .1, .6)), () => {
      box(-w / 2, -h / 2, w, h, 30, '#101d36f2', '#83aaff', 6);
      s.terms.forEach((term, i) => {
        const cy = -h / 2 + 25 + row * (i + .5), on = back(p(t, term.t - .15, .4)), r = row * .23;
        g.strokeStyle = '#3b5078'; g.lineWidth = 5; g.beginPath(); g.arc(-w / 2 + 90, cy, r, 0, 7); g.stroke();
        scaled(-w / 2 + 90, cy, on, () => { g.fillStyle = LIGHTS[i % 3]; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); });
        alpha(on, () => {
          const f = fit(term.text, w - 210, Math.min(72, row * .5), 900);
          g.textAlign = 'left'; g.fillStyle = TXT; g.fillText(f.lines.join(' '), -w / 2 + 150 + (1 - clamp(on)) * 40, cy);
        });
      });
    });
  },
];
function skyline(t, s, top) { // Sin palabras clave: edificios que se encienden.
  const n = tall ? 3 : 5, slot = W / n;
  for (let i = 0; i < n; i++) building(slot * (i + .5), slot * .68, (G - top) * (.45 + .4 * rnd(i + 4)), COLORS[i % 4], back(p(t, i * .15, .7)));
}

function header(t, s, first) {
  const y = tall ? 235 : 122, width = W - 140, show = first ? 2.4 : 0;
  if (first) alpha(ease(p(t, .1, .5)) * (1 - p(t, show - .3, .3)), () => block(D.title, W / 2, y, width, tall ? 104 : 80, TXT));
  const a = ease(p(t, show + .05, .45));
  alpha(a, () => { g.translate(0, (1 - a) * -36); block(s.heading, W / 2, y, width, tall ? 92 : 72, TEAL); });
}
function progress(T) {
  const n = D.scenes.length, w = Math.min(90, (W - 200) / n), y = tall ? 96 : 34;
  let at = 0;
  D.scenes.forEach((s, i) => {
    const x = W / 2 + (i - n / 2) * w + 6; box(x, y, w - 12, 8, 4, '#ffffff22');
    const v = p(T, at, s.seconds); if (v > 0) box(x, y, Math.max(8, (w - 12) * v), 8, 4, TEAL); at += s.seconds;
  });
}
function caption(t, s) {
  const i = s.captions.findLastIndex(l => l[0].t - .06 <= t);
  if (i < 0 || t > s.speech_end + .6) return;
  const line = s.captions[i], size = fit(line.map(w => w.text).join(' '), W - 110, tall ? 73 : 60, 900).size;
  font(size, 900); g.textAlign = 'left'; g.lineJoin = 'round'; g.lineWidth = size * .22; g.strokeStyle = '#070c18';
  const gap = size * .3, widths = line.map(w => g.measureText(w.text).width), total = widths.reduce((a, b) => a + b, gap * (line.length - 1));
  g.save(); g.translate(W / 2, tall ? 1530 : G + (H - G) / 2); const z = .92 + .08 * ease(p(t, line[0].t - .06, .16)); g.scale(z, z);
  let x = -total / 2;
  line.forEach((w, k) => {
    const on = t >= w.t - .04 && t < (line[k + 1]?.t ?? 1e9) - .04;
    g.strokeText(w.text, x, 0); g.fillStyle = on ? WARM : TXT; g.fillText(w.text, x, 0); x += widths[k] + gap;
  });
  g.restore();
}
function frame(T) {
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; sky(T);
  let at = 0, i = 0; while (i < D.scenes.length - 1 && T >= at + D.scenes[i].seconds - 1e-6) at += D.scenes[i++].seconds;
  const s = D.scenes[i], t = T - at, last = i === D.scenes.length - 1, top = tall ? 420 : 215;
  alpha(Math.min(i ? p(t, 0, .3) : 1, last ? 1 : p(s.seconds - t, 0, .3)), () => {
    (s.terms.length ? TEMPLATES[i % TEMPLATES.length] : skyline)(t, s, top); header(t, s, !i);
  });
  progress(T); caption(t, s);
}
onmessage = async ({ data: { data, k, base } }) => {
  D = data; W = D.width; H = D.height; tall = H > W; G = tall ? 1290 : 850;
  c = new OffscreenCanvas(W, H); g = c.getContext('2d', { alpha: false });
  try {
    for (let i = k; i < D.frames; i += D.workers) {
      frame(i / D.fps);
      await fetch(base + i, { method: 'POST', body: await c.convertToBlob({ type: 'image/jpeg', quality: .93 }) });
    }
  } catch (e) { fetch(base + 'error', { method: 'POST', body: String(e.stack || e) }); }
};
