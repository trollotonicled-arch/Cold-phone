// window ice: fern crystals growing in from the edges over a breath of fog
export function frost(g, w, h) {
  const m = Math.min(w, h), R = Math.random, fog = g.createRadialGradient(w / 2, h / 2, m * .12, w / 2, h / 2, Math.hypot(w, h) * .56); fog.addColorStop(0, 'rgba(120,140,158,.10)'); fog.addColorStop(.55, 'rgba(142,164,184,.36)'); fog.addColorStop(1, 'rgba(188,208,224,.82)'); g.clearRect(0, 0, w, h); g.fillStyle = fog; g.fillRect(0, 0, w, h); g.lineCap = 'round';
  const fern = (x, y, a, len, wd, al, depth) => { const n = Math.max(5, len / 5 | 0), st = len / n, bend = (R() - .5) * .09, side = []; g.strokeStyle = `rgba(226,240,250,${al})`; g.lineWidth = wd; g.beginPath(); g.moveTo(x, y); for (let i = 1; i <= n; i++) { a += bend + (R() - .5) * .05; x += Math.cos(a) * st; y += Math.sin(a) * st; g.lineTo(x, y); if (depth && i < n) side.push([x, y, a, 1 - i / n]); } g.stroke(); for (const [X, Y, A, k] of side) for (const q of [-1, 1]) if (R() < .92) fern(X, Y, A + q * (.85 + R() * .3), len * (.10 + .30 * Math.sqrt(k)) * (.6 + R() * .6), Math.max(.35, wd * .55), al * .72, depth - 1); };
  const P = 2 * (w + h), N = Math.round(P / (m * .075)); for (let i = 0; i < N; i++) { let d = (i + R()) / N * P, x, y, a; if (d < w) [x, y, a] = [d, -4, Math.PI / 2]; else if ((d -= w) < h) [x, y, a] = [w + 4, d, Math.PI]; else if ((d -= h) < w) [x, y, a] = [w - d, h + 4, -Math.PI / 2]; else [x, y, a] = [-4, h - (d - w), 0]; fern(x, y, a + (R() - .5) * 1.5, m * (.16 + R() * R() * .62), 1.7, .50, 2); }
  for (let i = 0; i < 46; i++) { const a = R() * 6.28, d = .55 + R() * .5; fern(w / 2 + Math.cos(a) * w / 2 * d, h / 2 + Math.sin(a) * h / 2 * d, R() * 6.28, m * (.05 + R() * .16), 1.1, .34, 2); }
  g.fillStyle = 'rgba(240,248,255,.5)'; for (let i = 0; i < w * h / 260; i++) { const x = R() * w, y = R() * h, e = Math.max(Math.abs(x / w - .5), Math.abs(y / h - .5)) * 2; if (R() < e * e) g.fillRect(x, y, R() * 1.3 + .3, R() * 1.3 + .3); }
}
// the same ice as a height map, for the camera lens to look through
export function frostMap(asp) {
  const c = document.createElement('canvas'), L = 1024; c.width = asp >= 1 ? L : Math.round(L * asp); c.height = asp >= 1 ? Math.round(L / asp) : L; const g = c.getContext('2d'); frost(g, c.width, c.height); g.globalCompositeOperation = 'destination-over'; g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height); return c;
}
