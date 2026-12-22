// The phone's camera: everything between the lens and the screen.
import { frostMap } from './frost.js';
import * as THREE from 'three';
const VS = 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }';
const COMMON = `precision highp float; varying vec2 vUv;
float luma(vec3 c){ return dot(c, vec3(.2126,.7152,.0722)); }
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }`;
export class PhoneCam {
  constructor(renderer, q) {
    this.r = renderer; this.q = q; this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.s = new THREE.Scene(); this.s.add(this.quad); this.t = 0; this.scale = 1; this.ft = 16;
    const H = { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false }; this.H = H;
    this.rtS = new THREE.WebGLRenderTarget(4, 4, { ...H, depthBuffer: true, samples: q.msaa }); this.rtA = new THREE.WebGLRenderTarget(4, 4, H); this.dn = []; this.up = []; for (let i = 0; i < 6; i++) { this.dn.push(new THREE.WebGLRenderTarget(4, 4, H)); this.up.push(new THREE.WebGLRenderTarget(4, 4, H)); }
    this.ae = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { ...H, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter })); this.aeI = 0; this.aeReset = true;
    const M = (fs, u, def) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: COMMON + fs, uniforms: Object.fromEntries(Object.entries(u).map(([k, v]) => [k, { value: v }])), depthTest: false, depthWrite: false, defines: def || {} });
    this.mA = M(`uniform sampler2D t; uniform vec3 vel; uniform vec2 asp; uniform float focus, k, rs, flip, seed; void main(){
      vec2 p=vUv-.5; p.x+=rs*p.y; float r2=dot(p*asp,p*asp); p*=(1.+k*r2)/(1.+k*.25*dot(asp,asp)); if(flip>.5) p.x=-p.x; vec2 sv=vel.xy+vel.z*vec2(-p.y*asp.y/asp.x,p.x*asp.x/asp.y); if(flip>.5) sv.x=vel.x*-1.+vel.z*(-p.y*asp.y/asp.x);
      float j=h21(gl_FragCoord.xy+seed)-.5; vec3 c=vec3(0.); float a0=6.283*h21(gl_FragCoord.yx+seed*1.7);
      for(int i=0;i<N;i++){ float f=(float(i)+.5+j)/float(N)-.5; float a=a0+2.4*float(i), r=sqrt((float(i)+.5)/float(N)); c+=min(texture2D(t,p+.5+sv*f+focus*r*vec2(cos(a),sin(a))/asp).rgb,vec3(24.)); }
      gl_FragColor=vec4(c/float(N),1.); }`, { t: null, vel: new THREE.Vector3(), asp: new THREE.Vector2(1, 1), focus: 0, k: 0, rs: 0, flip: 0, seed: 0 }, { N: q.taps });
    this.mD = M('uniform sampler2D t; uniform vec2 px; void main(){ vec3 c=vec3(0.); c+=texture2D(t,vUv+px*vec2(-1,-1)).rgb+texture2D(t,vUv+px*vec2(1,-1)).rgb+texture2D(t,vUv+px*vec2(-1,1)).rgb+texture2D(t,vUv+px*vec2(1,1)).rgb; c+=texture2D(t,vUv).rgb*2.; gl_FragColor=vec4(c/6.,1.); }', { t: null, px: new THREE.Vector2() });
    this.mU = M('uniform sampler2D t, b; uniform vec2 px; uniform float w; void main(){ vec3 c=texture2D(t,vUv).rgb*4.; for(int i=0;i<4;i++){ float s=i<2?-1.:1., q=(i==0||i==2)?-1.:1.; c+=texture2D(t,vUv+px*vec2(s,q)).rgb*2.; } c+=texture2D(t,vUv+px*vec2(1.4,0.)).rgb+texture2D(t,vUv-px*vec2(1.4,0.)).rgb+texture2D(t,vUv+px*vec2(0.,1.4)).rgb+texture2D(t,vUv-px*vec2(0.,1.4)).rgb; gl_FragColor=vec4(mix(texture2D(b,vUv).rgb,c/16.,w),1.); }', { t: null, b: null, px: new THREE.Vector2(), w: .62 });
    this.mE = M(`uniform sampler2D t, p; uniform float dt, reset; uniform vec2 meter; void main(){ vec3 a=vec3(0.); float w=0.; for(int y=0;y<7;y++) for(int x=0;x<7;x++){ vec2 u=(vec2(x,y)+.5)/7.; float k=.25+exp(-dot(u-meter,u-meter)*7.); vec3 c=min(texture2D(t,u).rgb,vec3(6.)); c/=pow(max(luma(c),1e-5),.35); a+=c*k; w+=k; } a/=w; a*=pow(max(luma(a),1e-6),.35/.65);
      vec3 o=texture2D(p,vec2(.5)).rgb; float up=luma(a)>luma(o)?3.4:1.5; vec3 lo=log(max(o,1e-6)), la=log(max(a,1e-6)); vec3 chroma=mix(lo-log(max(luma(o),1e-6)),la-log(max(luma(a),1e-6)),1.-exp(-dt*.8)); float L=mix(log(max(luma(o),1e-6)),log(max(luma(a),1e-6)),1.-exp(-dt*up)); vec3 n=exp(chroma+L); gl_FragColor=vec4(reset>.5?a:n,1.); }`, { t: null, p: null, dt: 0, reset: 1, meter: new THREE.Vector2(.5, .5) });
    this.mF = M(`uniform sampler2D t, b, l, ae; uniform vec2 px, res; uniform vec3 flare; uniform float time, maxE, key, ev, frost, glitch, cover, haze, gate, sat, stillw; 
      uniform sampler2D fern;
      void main(){ vec2 u=vUv; float asp=res.x/res.y;
        if(glitch>0.){ vec2 bl=floor(u*vec2(18.,18./asp))+floor(time*19.); float g=step(1.-glitch*.55,h21(bl)); float row=step(1.-glitch*.35,h21(vec2(floor(u.y*46.),floor(time*23.)))); u+=g*(vec2(h21(bl+3.),h21(bl+7.))-.5)*.16*glitch; u.x+=row*(h21(vec2(floor(u.y*46.),1.))-.5)*.10*glitch; }
        vec2 e=vec2(u.x-.5,(u.y-.5)/asp); float ed=0., fr=0., ic=0.; vec2 fo=vec2(0.);
        if(frost>0.){ float d=texture2D(fern,u).r; vec2 h=vec2(.0015,.0015*asp); vec2 g=vec2(texture2D(fern,u+vec2(h.x,0.)).r,texture2D(fern,u+vec2(0.,h.y)).r)-d; float edge=max(abs(u.x-.5)*2.,abs(u.y-.5)*2.); ic=d; fr=smoothstep(1.25-frost*.95,1.46-frost*.72,edge+d*.62-.06); fo=g*.055*fr; ed=fr*(.22+d*1.15); }
        vec3 c=texture2D(t,u+fo).rgb; vec3 nb=(texture2D(t,u+fo+px*vec2(1.2,0.)).rgb+texture2D(t,u+fo-px*vec2(1.2,0.)).rgb+texture2D(t,u+fo+px*vec2(0.,1.2)).rgb+texture2D(t,u+fo-px*vec2(0.,1.2)).rgb)*.25;
        vec3 bl=texture2D(b,u).rgb; vec3 a=texture2D(ae,vec2(.5)).rgb; float L=max(luma(a),1e-6); float E=min(.35*key/pow(L,.94),maxE)*ev; float gn=clamp(log2(E*.5+1.)/6.,0.,1.);
        c=max(c+(c-nb)*mix(.55,.18,gn),0.); c=mix(c,bl,haze); if(fr>0.) c=mix(c,bl*.95+L*(.05+.42*ic*ic),clamp(ed,0.,1.)*.86);
        vec3 wb=mix(vec3(1.),L/max(a,1e-6),.62); wb/=luma(wb); c*=mix(vec3(1.),clamp(wb,.5,2.),.9)*vec3(.94,1.,1.085);
        float lb=luma(texture2D(l,u).rgb); float lg=clamp(pow((L+1e-6)/(lb+1e-6),.20),.55,1.45); c*=E*lg;
        c+=flare.z*vec3(.10,.42,.34)*smoothstep(.030,.0,length((u-flare.xy)*vec2(asp,1.)))*.8+flare.z*vec3(.12,.30,.42)*smoothstep(.055,.035,length((u-(.5+(flare.xy-.5)*1.45))*vec2(asp,1.)))*.10;
        float Y=luma(c); vec3 pc=1.-exp(-1.42*c); vec3 lm=c*((1.-exp(-1.42*Y))/max(Y,1e-5)); c=mix(min(lm,vec3(1.)),pc,.62);
        c=pow(max(c,0.),vec3(1./2.2)); c=mix(c,c*c*(3.-2.*c),.16); float y2=luma(c); c=mix(vec3(y2),c,sat*mix(1.08,.80,gn));
        vec2 fp=floor(vUv*res); float s1=h21(fp+fract(time*7.13)*311.)+h21(fp*1.7+fract(time*3.71)*197.)-1.; float s2=vn(fp/2.6+fract(time*5.3)*91.)-.5; vec3 cn=vec3(vn(fp/5.+fract(time*2.9)*57.),vn(fp/5.+31.+fract(time*2.9)*57.),vn(fp/5.+77.+fract(time*2.9)*57.))-.5;
        float na=mix(.006,.075,gn*gn)*(1.15-y2*.75); c+=s1*na*.55+s2*na*1.5+cn*na*mix(.5,1.5,gn);
        c=c*.965+vec3(.016,.017,.021)*(1.-gate); c*=1.-dot(e,e)*mix(.22,.55,gn);
        if(glitch>0.) c.rb=mix(c.rb,texture2D(t,u+vec2(.012*glitch,0.)).rb*E,.35*glitch*step(.6,h21(vec2(floor(time*31.),floor(u.y*90.)))));
        float cv=smoothstep(0.,1.,cover*1.7-(1.-length(e*vec2(1.,.8)))*.7); c=mix(c,vec3(.030,.010,.007)*(1.2-length(e)*1.4)*(1.+s1*.4)+s2*.006,cv); c*=gate>.99?0.:1.;
        c+=(h21(fp+time)-.5)/255.; gl_FragColor=vec4(clamp(c,0.,1.),1.); }`,
      { t: null, b: null, l: null, ae: null, fern: null, px: new THREE.Vector2(), res: new THREE.Vector2(), flare: new THREE.Vector3(), time: 0, maxE: 60, key: 1, ev: 1, frost: 0, glitch: 0, cover: 0, haze: .12, gate: 0, sat: 1, stillw: 0 });
    this.fx = { frost: 0, glitch: 0, cover: 0, gate: 0, ev: 1, maxE: 60, key: 1, flip: false, focus: 0, haze: .12, sat: 1 }; this.vel = new THREE.Vector3(); this.meter = this.mE.uniforms.meter.value;
  }
  size(w, h, dpr) {
    this.css = [w, h]; const target = Math.min(dpr, this.q.maxShort / Math.min(w, h)) * this.scale; const W = Math.max(64, Math.round(w * target)), Hh = Math.max(64, Math.round(h * target)); if (this.W === W && this.Hh === Hh) return; this.W = W; this.Hh = Hh;
    this.r.setPixelRatio(1); this.r.setSize(W, Hh, false); this.rtS.setSize(W, Hh); this.rtA.setSize(W, Hh); let a = W, b = Hh; for (let i = 0; i < 6; i++) { a = Math.max(2, Math.ceil(a / 2)); b = Math.max(2, Math.ceil(b / 2)); this.dn[i].setSize(a, b); this.up[i].setSize(a, b); }
  }
  pass(m, rt) { this.quad.material = m; this.r.setRenderTarget(rt); this.r.render(this.s, this.cam); }
  // keep the frame rate by trading resolution, never effects
  adapt(dt) { this.ft += (dt * 1000 - this.ft) * .04; this.cool = (this.cool || 2) - dt; if (this.cool > 0 || !this.q.dynamic) return; if (this.ft > 24 && this.scale > .5) { this.scale = Math.max(.5, this.scale - .1); this.cool = 1.6; this.size(...this.css, devicePixelRatio); } else if (this.ft < 17.4 && this.scale < 1) { this.scale = Math.min(1, this.scale + .05); this.cool = 5; this.size(...this.css, devicePixelRatio); } }
  render(scene, camera, dt, out = null, opt = {}) {
    const r = this.r, f = this.fx, W = this.W, H = this.Hh; this.t += dt; const u = this.mA.uniforms, F = this.mF.uniforms; r.setRenderTarget(this.rtS); r.render(scene, camera);
    const fy = 2 * Math.tan(camera.fov * Math.PI / 360), fx = fy * camera.aspect, sh = opt.still ? 0 : 1; u.t.value = this.rtS.texture; u.vel.value.set(-this.vel.x / fx, this.vel.y / fy, this.vel.z).multiplyScalar(sh); u.asp.value.set(Math.max(1, W / H), Math.max(1, H / W)); if (W < H) u.asp.value.set(1, H / W); else u.asp.value.set(W / H, 1); u.focus.value = f.focus; u.k.value = opt.k ?? this.k ?? 0; u.rs.value = sh * -this.vel.x / fx * .55; u.flip.value = f.flip ? 1 : 0; u.seed.value = (this.t * 60) % 97; this.pass(this.mA, this.rtA);
    let src = this.rtA; for (let i = 0; i < 6; i++) { this.mD.uniforms.t.value = src.texture; this.mD.uniforms.px.value.set(1 / src.width, 1 / src.height); this.pass(this.mD, this.dn[i]); src = this.dn[i]; }
    let prev = this.dn[5]; for (let i = 4; i >= 0; i--) { this.mU.uniforms.t.value = prev.texture; this.mU.uniforms.b.value = this.dn[i].texture; this.mU.uniforms.px.value.set(1 / prev.width, 1 / prev.height); this.pass(this.mU, this.up[i]); prev = this.up[i]; }
    const E = this.mE.uniforms; E.t.value = this.dn[4].texture; E.p.value = this.ae[this.aeI].texture; E.dt.value = Math.min(dt, .1); E.reset.value = this.aeReset ? 1 : 0; this.pass(this.mE, this.ae[1 - this.aeI]); this.aeI = 1 - this.aeI; this.aeReset = false;
    if (f.frost > 0 && Math.abs((this.fernA || 0) / (W / H) - 1) > .06) { this.fernA = W / H; F.fern.value?.dispose(); F.fern.value = new THREE.CanvasTexture(frostMap(W / H)); }
    F.t.value = this.rtA.texture; F.b.value = this.up[0].texture; F.l.value = this.up[3].texture; F.ae.value = this.ae[this.aeI].texture; F.px.value.set(1 / W, 1 / H); F.res.value.set(W, H); F.time.value = this.t % 100; for (const k of ['maxE', 'key', 'ev', 'frost', 'glitch', 'cover', 'haze', 'gate', 'sat']) F[k].value = f[k]; F.flare.value.copy(this.flare || new THREE.Vector3(0, 0, 0)); this.pass(this.mF, out); r.setRenderTarget(null);
  }
  // render one still from a fixed viewpoint through the same camera pipeline, in its own buffers
  async still(scene, camera, w, h) {
    const names = ['W', 'Hh', 'rtS', 'rtA', 'dn', 'up', 'ae', 'aeI', 'aeReset', 'vel', 'flare', 'fx'], live = Object.fromEntries(names.map(n => [n, this[n]])), H = this.H, T = THREE.WebGLRenderTarget;
    if (!this.alt || this.alt.W !== w) { const dn = [], up = []; let a = w, b = h; for (let i = 0; i < 6; i++) { a = Math.max(2, Math.ceil(a / 2)); b = Math.max(2, Math.ceil(b / 2)); dn.push(new T(a, b, H)); up.push(new T(a, b, H)); } this.alt = { W: w, Hh: h, rtS: new T(w, h, { ...H, depthBuffer: true, samples: this.q.msaa }), rtA: new T(w, h, H), dn, up, ae: [0, 1].map(() => new T(1, 1, { ...H, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter })), aeI: 0, out: new T(w, h, { depthBuffer: false }) }; }
    const { out, ...alt } = this.alt; Object.assign(this, alt, { aeReset: true, vel: new THREE.Vector3(), flare: null, fx: { ...live.fx, cover: 0, gate: 0, glitch: 0, focus: 0 } }); const asp = camera.aspect; camera.aspect = w / h; camera.updateProjectionMatrix(); this.render(scene, camera, 0, out); camera.aspect = asp; camera.updateProjectionMatrix(); Object.assign(this, live); return this.jpeg(out, w, h);
  }
  // copy what is on screen right now into a thumbnail: one cheap extra pass, no second scene render
  async grab(w, h) { const T = THREE.WebGLRenderTarget; if (!this.gr || this.gr.width !== w || this.gr.height !== h) { this.gr?.dispose(); this.gr = new T(w, h, { depthBuffer: false }); } const c = this.mF.uniforms.cover.value, g = this.mF.uniforms.gate.value; this.mF.uniforms.cover.value = this.mF.uniforms.gate.value = 0; this.pass(this.mF, this.gr); this.r.setRenderTarget(null); this.mF.uniforms.cover.value = c; this.mF.uniforms.gate.value = g; return this.jpeg(this.gr, w, h); }
  jpeg(rt, w, h) { const px = new Uint8Array(w * h * 4); this.r.readRenderTargetPixels(rt, 0, 0, w, h, px); const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d'), im = g.createImageData(w, h); for (let y = 0; y < h; y++) im.data.set(px.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); g.putImageData(im, 0, 0); return new Promise(res => cv.toBlob(b => res(URL.createObjectURL(b)), 'image/jpeg', .86)); }
}
