// Loads the house, assigns baked light per lighting state, and exposes named parts to the game.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { patch, ZONES, V } from './materials.js';
import { asset, json } from './assets.js';
export { V };
const ZONE = { hall: 'hall' };
const YARD_GAIN = { day: 2.1, dusk: 0.55, night: 0.5 };
export class World {
  constructor(renderer, quality) { this.r = renderer; this.q = quality; this.scene = new THREE.Scene(); this.root = new THREE.Group(); this.scene.add(this.root); this.parts = {}; this.mats = {}; this.tex = {}; this.lmCache = new Map(); this.state = null; this.time = 0; }
  async load(progress) {
    const [defs, lm, glb] = await Promise.all([json('materials.json'), json('lm.json'), asset('house.glb', 'buffer')]); this.defs = defs; this.lm = lm; progress(.35);
    const names = [...new Set(Object.values(defs).flatMap(d => [d.tex && [d.tex, true], d.nrm && [d.nrm, false]]).filter(Boolean).map(a => a.join('|')))].map(s => s.split('|')); names.push(['brick', 'true']);
    let n = 0; await Promise.all(names.map(async ([t, c]) => { this.tex[t] = await this.texture(`t_${t}.webp`, c === 'true'); progress(.35 + .3 * ++n / names.length); }));
    const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder); const g = await loader.parseAsync(glb, ''); g.scene.updateMatrixWorld(true);
    const nodes = []; g.scene.traverse(o => { if (o.userData.group) nodes.push(o); });
    for (const o of nodes) { this.root.attach(o); this.part(o); }
    this.rig(); this.yard(); this.lights(); progress(.7);
  }
  async texture(file, srgb, opts = {}) {
    const blob = await asset(file, 'blob'), o = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }; let img; if (opts.half) Object.assign(o, { resizeWidth: opts.half, resizeHeight: opts.half, resizeQuality: 'high' });
    try { img = await createImageBitmap(blob, o); } catch { img = await createImageBitmap(blob); }
    const t = new THREE.Texture(img); t.flipY = false; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = opts.clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping; t.anisotropy = opts.clamp ? 1 : this.q.aniso; t.generateMipmaps = !opts.clamp; t.minFilter = opts.clamp ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter; t.needsUpdate = true; return t;
  }
  mat(name, group) {
    const k = `${name}@${group}`; if (this.mats[k]) return this.mats[k]; const d = this.defs[name] || { col: [255, 255, 255], rough: .6, metal: 0 }; if (name === 'wall') d.nk = .13; if (name === 'doorpaint') { d.nrm = ''; d.rough = .42; } if (name === 'hair') d.col = [92, 66, 50]; const M = d.trans ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial;
    const m = new M({ name, color: d.tex ? 0xffffff : new THREE.Color().setRGB(d.col[0] / 255, d.col[1] / 255, d.col[2] / 255, THREE.SRGBColorSpace), map: d.tex ? this.tex[d.tex] : null, normalMap: d.nrm ? this.tex[d.nrm] : null, roughness: d.rough, metalness: d.metal, side: d.double ? THREE.DoubleSide : THREE.FrontSide });
    if (name === 'greycloth' && (group === 'body' || group === 'fig')) m.color.setRGB(.17, .20, .27); if (d.nrm) m.normalScale.setScalar(d.nk); if (d.emit?.[3]) { m.emissive.setRGB(d.emit[0] / 255, d.emit[1] / 255, d.emit[2] / 255, THREE.SRGBColorSpace); m.emissiveIntensity = d.emit[3]; }
    if (d.trans) { delete d.trans; m.transparent = true; m.opacity = .16; m.roughness = .06; m.color.set(0xeef4f4); m.depthWrite = false; m.side = THREE.FrontSide; m.specularIntensity = 1; }
    if (group === 'dyn' || group === 'fig' || group === 'glass') m.userData.nolm = true;
    let extra; if (name === 'blind') { extra = { key: 'blind', uniforms: { uOpen: { value: 0 }, uPeep: { value: 0 } }, vpars: 'attribute float aZ; uniform float uOpen, uPeep;', vbody: 'if ( aZ > 0.0 ) { float pe = uPeep * exp( -pow( ( position.z + 1.62 ) / 0.13, 2.0 ) ); float an = uOpen * 0.90; vec2 c = vec2( 0.045, aZ ); vec2 q = transformed.xy - c; float cs = cos( an ), sn = sin( an ); transformed.xy = c + vec2( cs * q.x + sn * q.y, -sn * q.x + cs * q.y ); if ( aZ < 1.47 ) transformed.y -= pe * 0.034 * smoothstep( 1.36, 1.46, aZ ); else transformed.y += pe * 0.026 * smoothstep( 1.60, 1.49, aZ ); }' }; this.blindU = extra.uniforms; }
    patch(m, ZONES[ZONE[group] || 'room'], extra); m.userData.group = group; return this.mats[k] = m;
  }
  part(o) {
    const g = o.userData.group; this.parts[o.name] = o; o.traverse(c => { if (!c.isMesh) return; c.material = this.mat(c.material.name, g); c.castShadow = !['glass', 'body'].includes(g) && o.name !== 'ceiling' && o.name !== 'walls'; c.receiveShadow = g !== 'glass'; if (c.geometry.attributes.uv1) c.geometry.attributes.uv1 = c.geometry.attributes.uv1; if (g === 'fig' || g === 'dyn') c.frustumCulled = false; });
    if (['dyn', 'fig', 'cover', 'body'].includes(g)) o.visible = false;
  }
  rig() {
    const P = this.parts, r = this.root; for (const [d, l] of [['closetL', 'closetL_lever'], ['closetR', 'closetR_lever'], ['beddoor', 'beddoor_lever']]) { P[d].attach(P[l]); P[l].userData.q0 = P[l].quaternion.clone(); P[d].userData.q0 = P[d].quaternion.clone(); }
    // slat ids so the vertex shader can tilt each one round its own cord
    P.slats.traverse(m => { if (!m.isMesh) return; m.updateWorldMatrix(true, false); const g = m.geometry, p = g.attributes.position, v = new THREE.Vector3(), a = new Float32Array(p.count), pos = new Float32Array(p.count * 3), nz = g.attributes.normal, nn = new Float32Array(p.count * 3), N = new THREE.Matrix3().getNormalMatrix(m.matrixWorld), pitch = (2.215 - .06 - 1.005) / 27; for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld); pos.set([v.x, v.y, v.z], i * 3); const zc = v.y - (v.x - .045) * Math.tan(57 * Math.PI / 180); a[i] = 1.005 + .02 + pitch * (Math.round((zc - 1.025) / pitch - .5) + .5); v.fromBufferAttribute(nz, i).applyMatrix3(N).normalize(); nn.set([v.x, v.y, v.z], i * 3); } g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(nn, 3)); g.setAttribute('aZ', new THREE.BufferAttribute(a, 1)); this.root.attach(m); m.position.set(0, 0, 0); m.quaternion.identity(); m.scale.set(1, 1, 1); m.frustumCulled = false; this.slats = m; });
    this.fig = new THREE.Group(); this.fig.visible = false; r.add(this.fig); for (const k in P) if (P[k].userData.group === 'fig') { P[k].visible = true; this.fig.attach(P[k]); }
    // the lying-down legs are duplicated on demand (an anomaly), so keep them grouped
    this.legs = new THREE.Group(); r.add(this.legs); for (const k of ['legs', 'shorts', 'shirt', 'leghair']) { P[k].visible = true; this.legs.attach(P[k]); } this.legs.visible = false; this.hand = P.hand; this.fingers = P.fingers; this.scene.attach(this.hand); this.longArm();
    P.mattress.position.y -= .012; this.base = new Map(); r.updateMatrixWorld(true); r.traverse(o => this.base.set(o, { v: o.visible, p: o.position.clone(), q: o.quaternion.clone(), s: o.scale.clone(), parent: o.parent, mat: o.material }));
  }
  // the forearm mesh stops near the elbow; stretch it so its end never shows inside the frame
  longArm() { this.hand.updateWorldMatrix(true, true); const inv = this.hand.matrixWorld.clone().invert(); this.hand.traverse(m => { if (!m.isMesh) return; const M = inv.clone().multiply(m.matrixWorld), I = M.clone().invert(), p = m.geometry.attributes.position, v = new THREE.Vector3(), a = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(M); if (v.z > .13) v.z = .13 + (v.z - .13) * 3.2; v.applyMatrix4(I); a.set([v.x, v.y, v.z], i * 3); } m.geometry.setAttribute('position', new THREE.BufferAttribute(a, 3)); m.frustumCulled = false; }); }
  yard() {
    const g = new THREE.BufferGeometry(), nx = 64, ny = 32, R = 15, pos = [], uv = [], ix = [], c = V(-.1, 1.9, 1.42), d2 = Math.PI / 180; for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { const u = i / nx, v = j / ny, lo = (-80 + 160 * u) * d2, la = (38 - 80 * v) * d2, p = V(-.1 - R * Math.cos(la) * Math.cos(lo), 1.9 + R * Math.cos(la) * Math.sin(lo), 1.42 + R * Math.sin(la)); pos.push(p.x, p.y, p.z); uv.push(u, v); }
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const a = j * (nx + 1) + i; ix.push(a, a + 1, a + nx + 1, a + 1, a + nx + 2, a + nx + 1); } g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(ix);
    this.yardM = new THREE.ShaderMaterial({ side: THREE.DoubleSide, uniforms: { t: { value: null }, k: { value: 1 } }, vertexShader: 'varying vec2 u; void main(){ u=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: 'varying vec2 u; uniform sampler2D t; uniform float k; void main(){ vec3 c=texture2D(t,u).rgb; c*=c; float w=smoothstep(.05,.45,(c.g-c.b)/max(c.g,1e-5)), y=dot(c,vec3(.3,.6,.1)); c=mix(mix(vec3(y),c,1.18)*vec3(.92,1.02,1.12),c*vec3(1.75,1.30,.80),w); gl_FragColor=vec4(max(c,0.)*k,1.); }' });
    this.yardMesh = new THREE.Mesh(g, this.yardM); this.yardMesh.frustumCulled = false; this.root.add(this.yardMesh);
    const bm = new THREE.MeshStandardMaterial({ map: this.tex.brick, emissiveMap: this.tex.brick, roughness: .95 }); this.brickM = bm; const mk = (w, h, p, ry) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), bm); const a = m.geometry.attributes.uv; for (let i = 0; i < a.count; i++) a.setXY(i, a.getX(i) * w / 1.7, a.getY(i) * h / 1.7); m.position.copy(p); m.rotation.y = ry; m.visible = false; m.receiveShadow = true; this.root.add(m); return m; }; this.brickWin = mk(3.4, 2.4, V(-.42, 1.9, 1.5), Math.PI / 2); this.brickDoor = mk(1.1, 2.3, V(2.77, 4.12, 1.1), 0); this.brickWin.receiveShadow = false; const cm = this.caulkM = new THREE.MeshStandardMaterial({ color: 0x3a3a38, roughness: 1 }); for (const [x, y] of [[-.055, -.055], [3.355, -.055], [-.055, 4.005], [3.355, 4.005]]) { const c = new THREE.Mesh(new THREE.BoxGeometry(.07, 2.7, .07), cm); c.position.copy(V(x, y, 1.25)); this.root.add(c); } // seals hairline cracks in the wall corners
  }
  lights() {
    const t = this.torch = new THREE.SpotLight(0xfff1de, 0, 14, .72, 1, 2); t.castShadow = true; t.shadow.mapSize.setScalar(this.q.shadow); t.shadow.camera.near = .12; t.shadow.camera.far = 9; t.shadow.bias = -.0012; t.shadow.normalBias = .012; t.shadow.radius = 3; this.scene.add(t, t.target);
    this.bounce = new THREE.PointLight(0xffe9d2, 0, 6, 1.4); this.scene.add(this.bounce);
    this.spill = new THREE.SpotLight(0xffe6b0, 0, 6, .7, 1, 1.2); this.spill.position.copy(V(2.76, 6.6, 2.0)); this.spill.target.position.copy(V(2.6, 2.2, .3)); this.scene.add(this.spill, this.spill.target);
    this.figTorch = new THREE.PointLight(0xfff6e8, 0, 6, 1.8); this.fig.add(this.figTorch); this.figTorch.position.copy(V(-.03, -.42, 1.75));
  }
  async lmTex(name) { if (!this.lmCache.has(name)) this.lmCache.set(name, this.texture(`${name}.webp`, false, { clamp: true, half: name.startsWith('lm_') && this.q.lmMax && this.lmSize(name) > this.q.lmMax ? this.q.lmMax : 0 })); return this.lmCache.get(name); }
  lmSize(n) { return /_(shell)$/.test(n) ? 2048 : /_props$/.test(n) ? 1536 : 1024; }
  async setState(st) {
    if (this.state === st) return; const G = ['shell', 'props', 'sheet', 'blind', 'hall', 'closet', 'body', 'cover'], want = [...G.map(g => `lm_${st}_${g}`), `lm_${st}_sheet_legs`, `yard_${st}`]; const T = Object.fromEntries(await Promise.all(want.map(async n => [n, await this.lmTex(n)])));
    this.lmT = this.lmT || {}; for (const g of G) this.lmT[g] = T[`lm_${st}_${g}`]; this.lmT.sheet_legs = T[`lm_${st}_sheet_legs`]; this.yardT = T[`yard_${st}`];
    for (const [k, p] of [...this.lmCache]) if (!k.includes(st)) { this.lmCache.delete(k); p.then(t => { t.image.close?.(); t.dispose(); }); }
    this.state = st; this.avg = Math.PI * this.lm[`lm_${st}_shell_m`]; this.avgHall = Math.PI * this.lm[`lm_${st}_hall_m`]; this.restoreLight(); this.probes(); this.spillBase = { day: .5, dusk: .8, night: .05 }[st];
  }
  setLM(group, tex, name) { for (const k in this.mats) { const m = this.mats[k]; if (m.userData.group !== group || m.userData.nolm) continue; const fresh = !m.lightMap; tex.channel = 1; m.lightMap = tex; m.lightMapIntensity = this.lm[name] * Math.PI; m.userData.u.uAvg.value = group === 'hall' ? this.avgHall : this.avg; if (fresh) m.needsUpdate = true; } }
  restoreLight() { const st = this.state; for (const g of ['shell', 'props', 'sheet', 'blind', 'hall', 'closet', 'body', 'cover']) this.setLM(g, this.lmT[g], `lm_${st}_${g}`); this.yardM.uniforms.t.value = this.yardT; this.yardM.uniforms.k.value = this.lm[`yard_${st}`] * YARD_GAIN[st]; { const b = { day: .26, dusk: .06, night: .005 }[st]; this.brickM.emissive.setRGB(b * .86, b * .98, b * 1.08); { const k = { day: .08, dusk: .012, night: .0003 }[st]; this.caulkM.emissive.setRGB(k, k, k); } } for (const k in this.mats) this.mats[k].userData.u.uTint.value.set(1, 1, 1); }
  lying(on) { this.legs.visible = on; const n = on ? 'sheet_legs' : 'sheet'; this.setLM('sheet', this.lmT[n], `lm_${this.state}_${n}`); }
  // someone under the covers: the flat sheet drops away beneath the draped one
  covered(on) { const P = this.parts, b = this.base.get(P.sheet); P.cover.visible = on; P.sheet.position.copy(b.p); if (on) P.sheet.position.y -= .004; }
  async variant(v, group = 'shell') { const st = this.state, n = `lm_${st}_${group}_${v}`; try { const t = await this.lmTex(n); if (this.state === st) this.setLM(group, t, n); } catch { this.lmCache.delete(n); } }
  async yardFrom(st, gain) { const t = await this.lmTex(`yard_${st}`); this.yardM.uniforms.t.value = t; this.yardM.uniforms.k.value = this.lm[`yard_${st}`] * gain; }
  probes() {
    this.pm ||= new THREE.PMREMGenerator(this.r); const vis = [this.hand.visible, this.fig.visible]; this.hand.visible = this.fig.visible = false; const old = this.env || {}; this.env = {};
    for (const z of ['room', 'hall']) { const rt = new THREE.WebGLCubeRenderTarget(this.q.probe, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }), c = new THREE.CubeCamera(.05, 30, rt); c.position.copy(ZONES[z].probe); if (z === 'hall') this.parts.beddoor.visible = false; for (const k in this.mats) this.mats[k].envMap = null; this.scene.add(c); c.update(this.r, this.scene); this.scene.remove(c); this.env[z] = this.pm.fromCubemap(rt.texture); rt.dispose(); this.parts.beddoor.visible = true; }
    for (const k in this.mats) { const m = this.mats[k]; m.envMap = this.env[ZONE[m.userData.group] || 'room'].texture; m.envMapIntensity = 1; m.needsUpdate = true; } old.room?.dispose(); old.hall?.dispose(); [this.hand.visible, this.fig.visible] = vis;
  }
  // put every prop, material and light back to the true room
  reset() { for (const [o, b] of this.base) { if (o.parent !== b.parent && b.parent) b.parent.add(o); o.visible = b.v; o.position.copy(b.p); o.quaternion.copy(b.q); o.scale.copy(b.s); if (b.mat && o.material !== b.mat) o.material = b.mat; } for (const o of this.temp || []) o.parent?.remove(o); this.temp = []; this.brickWin.visible = this.brickDoor.visible = false; this.blindU.uOpen.value = this.blindU.uPeep.value = 0; this.fig.visible = false; this.figTorch.intensity = 0; if (this.state) this.restoreLight(); for (const f of this.undo || []) f(); this.undo = []; }
  recolor(part, col, tex) { const o = this.parts[part], c = new THREE.Color().setRGB(col[0] / 255, col[1] / 255, col[2] / 255, THREE.SRGBColorSpace); o.traverse(m => { if (!m.isMesh) return; const s = m.material, n = s.clone(); patch(n, ZONES.room); Object.assign(n.userData.u, s.userData.u); n.userData.group = s.userData.group; n.onBeforeCompile = s.onBeforeCompile; n.lightMap = s.lightMap; n.lightMapIntensity = s.lightMapIntensity; if (!tex) n.map = null; n.color.copy(c); m.material = n; }); }
  clone(part) { const c = this.parts[part].clone(true); this.parts[part].parent.add(c); this.temp.push(c); return c; }
  swing(door, a) { const o = this.parts[door]; o.quaternion.copy(o.userData.q0).premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), a)); if (door === 'beddoor') this.spill.intensity = this.spillBase * Math.min(1, Math.abs(a) / 1.3) * 3; }
  turn(door, a) { const o = this.parts[door + '_lever']; o.quaternion.copy(o.userData.q0).premultiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), a)); }
  setTorch(on, cam, gain = 1) { const t = this.torch; t.intensity = on ? 6 * gain : 0; t.shadow.autoUpdate = on; if (!on) { this.bounce.intensity = 0; return; } const o = new THREE.Vector3(.018, .035, 0).applyQuaternion(cam.quaternion), f = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion); t.position.copy(cam.position).add(o); t.target.position.copy(cam.position).addScaledVector(f, 3); t.target.updateMatrixWorld(); this.bounce.position.copy(cam.position).addScaledVector(f, .9); this.bounce.intensity = .05 * gain; }
}
