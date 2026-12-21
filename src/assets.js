// Assets are fetched next to the page, with a retry because phones drop requests when the network changes.
const base = () => window.__CP_BASE || './assets/';
export async function asset(name, as) {
  const inl = window.__CP_ASSETS?.[name]; // the single-file build carries everything inside the page
  if (inl) { const b = Uint8Array.from(atob(inl), c => c.charCodeAt(0)); return as === 'buffer' ? b.buffer : as === 'blob' ? new Blob([b]) : new TextDecoder().decode(b); }
  for (let k = 0; ; k++) {
    try { const r = await fetch(base() + name); if (r.ok) return await (as === 'buffer' ? r.arrayBuffer() : as === 'blob' ? r.blob() : r.text()); if (r.status === 404 || k > 2) throw Object.assign(new Error(`Could not load ${name} (${r.status})`), { stop: true }); }
    catch (e) { if (e.stop || k > 2) throw e; } await new Promise(r => setTimeout(r, 400 * 2 ** k));
  }
}
export const json = async (n) => JSON.parse(await asset(n, 'text'));
