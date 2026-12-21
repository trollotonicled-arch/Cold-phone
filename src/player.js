// A person holding a phone: position, look, hand-shake and collisions. Angles in radians, Blender-plan coords (x, y) for the floor.
import * as THREE from 'three';
import { V } from './materials.js';
const R = .17, cl = (v, a, b) => Math.min(b, Math.max(a, v)), ease = t => t * t * (3 - 2 * t);
// x0,y0,x1,y1 obstacles on the floor plan
export const SOLIDS = { bed: [.72, 0, 2.16, 1.99], ball: [0, 2.62, .66, 3.3], chair: [.12, .1, .88, .90], bedside: [2.68, 0, 3.3, .62], suit: [2.2, 0, 2.63, .33], bag: [2.36, 1.12, 2.80, 1.74], closet: [-1, 3.3, 2.2, 5], side1: [-1, 3.95, 2.34, 9], side2: [3.2, 3.95, 5, 4.06], door: [2.2, 3.95, 3.4, 4.0] };
export class Player {
  constructor(shake) { this.cam = new THREE.PerspectiveCamera(66, 1, .02, 60); this.cam.rotation.order = 'YXZ'; this.shake = shake; this.p = { x: 1.45, y: .42, z: 1.02 }; this.yaw = 0; this.pitch = -.12; this.ty = 0; this.tp = -.12; this.roll = 0; this.v = { x: 0, y: 0 }; this.move = { x: 0, y: 0 }; this.walk = 0; this.mode = 'bed'; this.t = 0; this.amp = 1; this.vel = new THREE.Vector3(); this.zoom = 1; this.zoomT = 1; this.solids = { ...SOLIDS }; this.hall = false; this.lim = null; this.gyro = null; this.nudge = { x: 0, y: 0, r: 0 }; this.onStep = () => { }; this.last = new THREE.Quaternion(); this.first = true; }
  // yaw 0 looks at the wardrobe (+Y); positive yaw turns left
  look(dx, dy) { const k = 1 / Math.max(.6, this.zoom); this.ty += dx * k; this.tp = cl(this.tp + dy * k, -1.35, 1.25); if (this.lim) { this.ty = cl(this.ty, this.lim.yaw[0], this.lim.yaw[1]); this.tp = cl(this.tp, this.lim.pitch[0], this.lim.pitch[1]); } }
  aim(x, y, z) { const dx = x - this.p.x, dy = y - this.p.y, dz = z - this.p.z; let w = Math.atan2(-dx, dy); while (w - this.ty > Math.PI) w -= 2 * Math.PI; while (w - this.ty < -Math.PI) w += 2 * Math.PI; return [w, Math.atan2(dz, Math.hypot(dx, dy))]; }
  // scripted move: keys = [{t, x, y, z, yaw, pitch, roll}]
  tween(keys, done) { this.fold?.(); const s = { t: 0, x: this.p.x, y: this.p.y, z: this.p.z, yaw: this.ty, pitch: this.tp, roll: 0 }; this.anim = { keys: [s, ...keys.map(k => ({ ...s, ...k }))], t: 0, done }; for (let i = 1; i < this.anim.keys.length; i++) for (const c of ['x', 'y', 'z', 'yaw', 'pitch', 'roll']) if (keys[i - 1][c] === undefined) this.anim.keys[i][c] = this.anim.keys[i - 1][c]; return new Promise(r => { this.anim.res = r; }); }
  hit(x, y) { for (const k in this.solids) { const b = this.solids[k]; if (!b) continue; const cx = cl(x, b[0], b[2]), cy = cl(y, b[1], b[3]); if ((x - cx) ** 2 + (y - cy) ** 2 < R * R) return true; } return x < R || x > 3.3 - R + (this.hall ? .02 : 0) || y < R; }
  update(dt) {
    this.t += dt; const L = this.look; let bob = 0, sway = 0, br = 0;
    if (this.anim) {
      const a = this.anim; a.t += dt; const K = a.keys; let i = 1; while (i < K.length - 1 && a.t > K[i].t) i++; const A = K[i - 1], B = K[i], u = cl((a.t - A.t) / Math.max(1e-4, B.t - A.t), 0, 1), P = K[Math.max(0, i - 2)], N = K[Math.min(K.length - 1, i + 1)]; const cr = (p, q, r, s) => { const v = .5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3); return K.length > 3 ? v : q + (r - q) * ease(u); };
      for (const c of ['x', 'y', 'z']) this.p[c] = cr(P[c], A[c], B[c], N[c]); this.ty = this.yaw = cr(P.yaw, A.yaw, B.yaw, N.yaw); this.tp = this.pitch = cr(P.pitch, A.pitch, B.pitch, N.pitch); br = cr(P.roll, A.roll, B.roll, N.roll); if (a.t >= K[K.length - 1].t) { this.anim = null; a.done?.(); a.res(); }
    } else {
      const free = this.mode === 'walk', m = this.move, l = Math.hypot(m.x, m.y), s = l > 1 ? 1 / l : 1, sp = (this.run ? 2.0 : 1.28) * (free ? 1 : 0), hd = this.yaw + (this.gyro?.yaw || 0), cy = Math.cos(hd), sy = Math.sin(hd), wx = (m.x * cy - m.y * sy) * s * sp, wy = (m.x * sy + m.y * cy) * s * sp, k = 1 - Math.exp(-dt * 8); this.v.x += (wx - this.v.x) * k; this.v.y += (wy - this.v.y) * k;
      const nx = this.p.x + this.v.x * dt, ny = this.p.y + this.v.y * dt; if (!this.hit(nx, this.p.y)) this.p.x = nx; else this.v.x *= .2; if (!this.hit(this.p.x, ny)) this.p.y = ny; else this.v.y *= .2;
      // the phone lags the wrist slightly
      const q = 1 - Math.exp(-dt * 17); const dy = this.ty - this.yaw; this.yaw += dy * q; this.pitch += (this.tp - this.pitch) * q; this.roll += (cl(-dy * .35, -.10, .10) - this.roll) * (1 - Math.exp(-dt * 6));
    }
    const sp = Math.hypot(this.v.x, this.v.y); this.w = (this.w || 0) + ((sp > .15 && !this.anim ? sp / 1.28 : 0) - (this.w || 0)) * (1 - Math.exp(-dt * 6)); const pw = this.walk; this.walk += dt * Math.PI * (1.25 + .55 * this.w) * (this.w > .05 ? 1 : 0); if (Math.floor(this.walk / Math.PI) !== Math.floor(pw / Math.PI)) this.onStep(this.w); bob = -Math.abs(Math.sin(this.walk)) * .026 * this.w; sway = Math.sin(this.walk) * .013 * this.w;
    // measured hand-shake, sampled from the reference clips at 30 fps
    const S = (a, t) => { const f = t * 30 % a.length, i = Math.floor(f), u = f - i, A = a[i], B = a[(i + 1) % a.length]; return [A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u, A[2] + (B[2] - A[2]) * u]; }, D = Math.PI / 180, a = S(this.shake.still, this.t * .8), b = S(this.shake.move, this.t), g = .55 * this.amp, h = .34 * this.w; const nx = Math.sin(this.t * .43) * .006 + Math.sin(this.t * 1.13 + 1) * .0025, ny = Math.sin(this.t * .37 + 2) * .005 + Math.sin(this.t * 1.31) * .002; const breathe = Math.sin(this.t * 1.55) * .0045;
    for (const n of ['x', 'y', 'r']) this.nudge[n] *= Math.exp(-dt * 7);
    const c = this.cam; c.position.copy(V(this.p.x + sway * Math.cos(this.yaw), this.p.y + sway * Math.sin(this.yaw), this.p.z + bob + breathe)); let ex = this.pitch + (a[1] * g + b[1] * h) * D + ny + this.nudge.y, ey = this.yaw + (a[0] * g + b[0] * h) * D + nx + this.nudge.x, ez = this.roll + br + (a[2] * g + b[2] * h) * D + Math.sin(this.walk) * .011 * this.w + this.nudge.r + Math.sin(this.t * .29) * .012;
    if (this.gyro) { ex += this.gyro.pitch; ey += this.gyro.yaw; ez += this.gyro.roll; if (this.lim) { ey = cl(ey, this.lim.yaw[0], this.lim.yaw[1]); ex = cl(ex, this.lim.pitch[0], this.lim.pitch[1]); } }
    c.rotation.set(ex, ey, ez); this.zoom += (this.zoomT - this.zoom) * (1 - Math.exp(-dt * 9)); const base = this.baseFov * Math.PI / 180, f = 2 * Math.atan(Math.tan(base / 2) / this.zoom) * 180 / Math.PI; if (Math.abs(f - c.fov) > .005) { c.fov = Math.min(112, f); c.updateProjectionMatrix(); } c.updateMatrixWorld();
    // angular velocity over a 1/60 s exposure drives motion blur and rolling shutter
    const d = this.last.clone().invert().multiply(c.quaternion); if (d.w < 0) { d.x *= -1; d.y *= -1; d.z *= -1; d.w *= -1; } const e = cl(this.exposure / Math.max(dt, .004), 0, 1.6); if (this.first) this.vel.set(0, 0, 0); else this.vel.set(cl(d.y * 2 * e, -.16, .16), cl(d.x * 2 * e, -.16, .16), cl(d.z * 2 * e, -.12, .12)); this.first = false; this.last.copy(c.quaternion);
  }
}
Player.prototype.exposure = 1 / 48; Player.prototype.baseFov = 66;
