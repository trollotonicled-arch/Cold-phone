// MeshStandardMaterial patched for: sqrt-encoded HDR lightmaps, normal detail under baked light, and
// box-projected reflections that are occluded by the baked light.
import * as THREE from 'three';
const { ShaderChunk } = THREE;
export const V = (x, y, z) => new THREE.Vector3(x, z, -y); // Blender coords (z up) -> three
const box = (a, b) => ({ min: V(a[0], b[1], a[2]), max: V(b[0], a[1], b[2]) });
export const ZONES = {
  room: { key: V(-0.2, 1.9, 1.6), box: box([0, 0, 0], [3.3, 3.95, 2.45]), probe: V(1.9, 1.95, 1.35) },
  hall: { key: V(3.0, 9.2, 2.1), box: box([2.2, 4.05, 0], [3.32, 7.3, 2.45]), probe: V(2.76, 5.6, 1.35) },
};
const envChunk = ShaderChunk.envmap_physical_pars_fragment.replace(
  'reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );',
  `reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );
   { vec3 a = ( uBoxMax - vWPos ) / reflectVec, b = ( uBoxMin - vWPos ) / reflectVec, m = max( a, b ); float t = max( min( min( m.x, m.y ), m.z ), 0.0 ); reflectVec = normalize( vWPos + reflectVec * t - uProbe ); }`);
const lightChunk = ShaderChunk.lights_fragment_maps
  .replace(/vec4 lightMapTexel[\s\S]*?irradiance \+= lightMapIrradiance;/, `
    vec3 lmT = texture2D( lightMap, vLightMapUv ).rgb; vec3 lmI = lmT * lmT * lightMapIntensity * uTint;
    vec3 kd = normalize( ( viewMatrix * vec4( normalize( uKey - vWPos ), 0.0 ) ).xyz );
    float rel = dot( normal, kd ) - dot( nonPerturbedNormal, kd );
    irradiance += lmI * clamp( 1.0 + 1.5 * rel, 0.45, 1.7 );
    float specOcc = clamp( dot( lmI, vec3( 0.333 ) ) / uAvg, 0.0, 1.6 );`)
  .replace('irradiance += getIBLIrradiance( geometryNormal );', `
    #ifndef USE_LIGHTMAP
      irradiance += getIBLIrradiance( geometryNormal ) * uTint;
    #endif`)
  .replace('radiance += iblRadiance;', `
    #ifdef USE_LIGHTMAP
      iblRadiance *= specOcc;
    #endif
    radiance += iblRadiance;`);
export function patch(m, zone, extra) {
  const u = m.userData.u = { uKey: { value: zone.key.clone() }, uBoxMin: { value: zone.box.min }, uBoxMax: { value: zone.box.max }, uProbe: { value: zone.probe }, uAvg: { value: 0.6 }, uTint: { value: new THREE.Color(1, 1, 1) }, ...(extra?.uniforms || {}) };
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWPos;\n' + (extra?.vpars || ''))
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n' + (extra?.vbody || ''))
      .replace('#include <project_vertex>', '#include <project_vertex>\nvWPos = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWPos; uniform vec3 uKey, uBoxMin, uBoxMax, uProbe, uTint; uniform float uAvg;')
      .replace('#include <envmap_physical_pars_fragment>', envChunk).replace('#include <lights_fragment_maps>', lightChunk);
  };
  m.customProgramCacheKey = () => 'cp' + (extra?.key || '');
  return m;
}
