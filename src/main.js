import * as THREE from 'three';
import { World } from './world.js';
import { PhoneCam } from './phonecam.js';
import { Player } from './player.js';
import { Audio3D } from './audio.js';
import { UI } from './ui.js';
import { Game } from './game.js';
import { bindInput } from './input.js';
import { ANOMALIES } from './anomalies.js';
import { json } from './assets.js';
const pc = window.CP_PLATFORM === 'pc', P = new URLSearchParams(location.search);
async function boot() {
  const S = { sens: 1, shake: 1, bright: 1, vol: .9, gyro: false, calm: matchMedia('(prefers-reduced-motion: reduce)').matches }; try { Object.assign(S, JSON.parse(localStorage.getItem('coldphone.set') || '{}')); } catch { } S.gyro = false;
  const ui = new UI(pc), ld = ui.full('', '<div class="load">Loading 0%</div>'), pr = (v) => { ld.firstChild.textContent = `Loading ${Math.round(v * 100)}%`; }; const cv = document.getElementById('gl'); let r;
  try { r = new THREE.WebGLRenderer({ canvas: cv, antialias: false, powerPreference: 'high-performance', alpha: false, stencil: false }); } catch { ld.innerHTML = '<div class="load">This game needs WebGL 2. Try a recent Safari, Chrome, Edge or Firefox.</div>'; return; }
  r.info.autoReset = false; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.toneMapping = THREE.NoToneMapping; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; const low = !pc && (navigator.deviceMemory || 4) <= 3, lite = P.has('lite');
  const q = pc ? { msaa: 4, taps: 13, maxShort: 1440, shadow: 1536, probe: 256, aniso: 8, dynamic: true, lmMax: 0 } : { msaa: 4, taps: 9, maxShort: low ? 720 : 1000, shadow: 1024, probe: 128, aniso: 4, dynamic: true, lmMax: low ? 1024 : 0 }; if (lite) Object.assign(q, { msaa: +P.get('ms') || 0, taps: 5, maxShort: +P.get('lite') || 400, shadow: 512, probe: 64, aniso: 1, dynamic: false });
  const world = new World(r, q), au = new Audio3D(); const [shake] = await Promise.all([json('shake.json'), world.load(pr), au.load()]); const cam = new PhoneCam(r, q), pl = new Player(shake); pr(.85); await world.setState('day'); pr(1);
  const G = new Game({ world, cam, player: pl, audio: au, ui, S, pc }); const fit = () => { const w = innerWidth, h = innerHeight; pl.cam.aspect = w / h; pl.baseFov = w > h ? (pc ? 50 : 46) : 67; pl.cam.updateProjectionMatrix(); cam.size(w, h, devicePixelRatio || 1); }; addEventListener('resize', fit); fit(); G.setZoom(1);
  const apply = (k) => { pl.amp = S.shake; cam.bright = S.bright; if (au.master) au.master.gain.value = S.vol; if (k === 'gyro') return G.setGyro?.(S.gyro); }; G.changed = apply; apply(); G.gesture = async (tap) => { apply(); if (tap && !pc && !G.askedG) { G.askedG = true; S.gyro = !!(await G.setGyro?.(true)); } }; bindInput(G, ui, pl, S, cv, pc);
  let last = performance.now(); const frame = (dt) => { pl.update(dt); G.update(dt); pl.cam.updateMatrixWorld(); au.listen(pl.cam); const f = cam.fx; f.frost += ((G.frostT || 0) - f.frost) * (1 - Math.exp(-dt)); cam.vel.copy(pl.vel); const ev = f.ev; f.ev = ev * (cam.bright || 1); r.info.reset(); cam.render(world.scene, pl.cam, dt); f.ev = ev; };
  const loop = (n) => { requestAnimationFrame(loop); if (window.__CP_STEP) return; const dt = Math.min(.1, (n - last) / 1000 * (window.CP_FAST || 1)); last = n; if (document.hidden || dt <= 0) return; if (ui.view && !pc && G.phase !== 'boot') { G.update(dt); return; } frame(dt); cam.adapt(dt); if (G.wantFrame && !G.snap) { G.wantFrame = false; const w = innerWidth, h = innerHeight, k = 240 / Math.min(w, h); cam.grab(Math.round(w * k), Math.round(h * k)).then(u => { if (G.lastFrame) URL.revokeObjectURL(G.lastFrame); G.lastFrame = u; }); } };
  document.addEventListener('visibilitychange', () => { last = performance.now(); if (!au.c) return; if (document.hidden) au.c.suspend(); else au.c.resume(); }); if (P.has('dev') || window.CP_DEV) window.CP_LIST = ANOMALIES; window.CP = { G, world, cam, pl, au, ui, S, THREE, frame, r }; requestAnimationFrame(loop); ui.drop(ld, 500); if (!P.has('nointro')) G.intro(); else { G.phase = 'boot'; window.CP_READY = true; }
}
boot().catch((e) => { console.error(e); document.querySelector('.load') && (document.querySelector('.load').textContent = 'Something went wrong while loading: ' + e.message); });
