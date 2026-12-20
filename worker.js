// Gridiron Lab relay + leagues/sync API (Cloudflare Worker, modules syntax)
// Relay: GET /?url=<encoded ESPN/Open-Meteo URL>  (unchanged behavior)
// API:   /api/*  — needs a KV namespace bound as PICKS
const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type,X-Id,X-Secret', 'Access-Control-Max-Age': '86400' };
const MAX = 100 * 1024;
const json = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, 'Content-Type': 'application/json' } });
const err = (m, s = 400) => json({ error: m }, s);
const rid = (n = 16) => { const a = new Uint8Array(n); crypto.getRandomValues(a); return [...a].map(b => b.toString(16).padStart(2, '0')).join(''); };
const code6 = () => { const c = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; const a = new Uint8Array(6); crypto.getRandomValues(a); return [...a].map(b => c[b % c.length]).join(''); };
async function sha(s) { const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)); return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, '0')).join(''); }
const clean = (s, n) => String(s || '').replace(/[<>\u0000-\u001f]/g, '').trim().slice(0, n);

async function relay(req) {
  const u = new URL(req.url).searchParams.get('url');
  let t;
  try { t = new URL(u); } catch { return new Response('bad url', { status: 400, headers: CORS }); }
  if (!/(^|\.)espn\.com$|(^|\.)open-meteo\.com$/.test(t.hostname)) return new Response('host not allowed', { status: 403, headers: CORS });
  const r = await fetch(t.toString(), { headers: { 'User-Agent': 'Mozilla/5.0' }, cf: { cacheTtl: 30, cacheEverything: true } });
  const h = new Headers(r.headers);
  h.set('Access-Control-Allow-Origin', '*');
  h.delete('set-cookie');
  return new Response(r.body, { status: r.status, headers: h });
}

async function body(req) {
  const len = +(req.headers.get('Content-Length') || 0); if (len > MAX) throw new Error('too large');
  const t = await req.text(); if (t.length > MAX) throw new Error('too large');
  try { return JSON.parse(t || '{}'); } catch { throw new Error('bad json'); }
}
async function auth(req, env) {
  const id = req.headers.get('X-Id'), sec = req.headers.get('X-Secret');
  if (!id || !sec || !/^[a-f0-9]{16,64}$/.test(id)) return null;
  const p = await env.PICKS.get('u:' + id, 'json'); if (!p) return null;
  return p.h === await sha(sec) ? { id, p } : null;
}
async function limit(env, key, max, sec) { // light rate limit per IP+action
  const k = 'rl:' + key; const n = +(await env.PICKS.get(k) || 0); if (n >= max) return false;
  await env.PICKS.put(k, String(n + 1), { expirationTtl: Math.max(60, sec) }); return true;
}

async function api(req, env, path) {
  if (!env.PICKS) return err('KV namespace PICKS is not bound to this worker', 503);
  const ip = req.headers.get('CF-Connecting-IP') || 'x';
  const m = req.method, q = new URL(req.url).searchParams;
  if (path === '/api/ping') return json({ ok: true, kv: true });
  if (path === '/api/profile' && m === 'POST') {
    if (!await limit(env, 'p:' + ip, 20, 3600)) return err('slow down', 429);
    const id = rid(12), secret = rid(24);
    await env.PICKS.put('u:' + id, JSON.stringify({ h: await sha(secret), t: Date.now(), leagues: [] }));
    return json({ id, secret });
  }
  if (path === '/api/picks') {
    const a = await auth(req, env); if (!a) return err('unauthorized', 401);
    if (m === 'PUT') {
      if (!await limit(env, 'w:' + a.id, 120, 3600)) return err('slow down', 429);
      const b = await body(req); const season = +b.season; if (!(season > 2000 && season < 2100)) return err('bad season');
      const picks = {}; let n = 0;
      for (const [gid, v] of Object.entries(b.picks || {})) { if (++n > 400) break; if (!/^[\w-]{1,24}$/.test(gid) || !v || !/^[A-Z]{2,4}$/.test(v.team || '')) continue; picks[gid] = { team: v.team, t: +v.t || 0, src: v.src === 'ai' ? 'ai' : 'me', kick: +v.kick || 0, conf: v.conf != null ? Math.max(0, Math.min(32, +v.conf || 0)) : undefined, ats: /^[A-Z]{2,4}$/.test(v.ats || '') ? v.ats : undefined }; }
      const s = b.summary || {}; const summary = {}; ['w', 'l', 'pct', 'atsW', 'atsL', 'conf', 'weekW', 'weekL'].forEach(k => { if (s[k] != null && isFinite(+s[k])) summary[k] = +s[k]; });
      const rec = { season, picks, summary, t: Date.now() };
      if (JSON.stringify(rec).length > MAX) return err('too large', 413);
      await env.PICKS.put(`k:${a.id}:${season}`, JSON.stringify(rec));
      return json({ ok: true, t: rec.t });
    }
    if (m === 'GET') { const season = +q.get('season') || new Date().getFullYear(); const r = await env.PICKS.get(`k:${a.id}:${season}`, 'json'); return json(r || { season, picks: {}, summary: {}, t: 0 }); }
    return err('method', 405);
  }
  if (path === '/api/league' && m === 'POST') {
    const a = await auth(req, env); if (!a) return err('unauthorized', 401);
    if (!await limit(env, 'l:' + a.id, 10, 86400)) return err('slow down', 429);
    const b = await body(req); const name = clean(b.name, 40) || 'My league'; const season = +b.season || new Date().getFullYear();
    let code; for (let i = 0; i < 5; i++) { code = code6(); if (!await env.PICKS.get('L:' + code)) break; }
    const L = { name, season, owner: a.id, members: [{ id: a.id, name: clean(b.display, 24) || 'Me', joined: Date.now() }], t: Date.now() };
    await env.PICKS.put('L:' + code, JSON.stringify(L));
    a.p.leagues = [...new Set([...(a.p.leagues || []), code])].slice(0, 20); await env.PICKS.put('u:' + a.id, JSON.stringify(a.p));
    return json({ code, name, season });
  }
  if (path === '/api/league/join' && m === 'POST') {
    const a = await auth(req, env); if (!a) return err('unauthorized', 401);
    if (!await limit(env, 'j:' + ip, 30, 3600)) return err('slow down', 429);
    const b = await body(req); const code = clean(b.code, 8).toUpperCase(); if (!/^[A-Z0-9]{6}$/.test(code)) return err('bad code');
    const L = await env.PICKS.get('L:' + code, 'json'); if (!L) return err('league not found', 404);
    if (!L.members.some(x => x.id === a.id)) { if (L.members.length >= 50) return err('league full', 409); L.members.push({ id: a.id, name: clean(b.name, 24) || 'Player', joined: Date.now() }); }
    else L.members = L.members.map(x => x.id === a.id && b.name ? { ...x, name: clean(b.name, 24) } : x);
    await env.PICKS.put('L:' + code, JSON.stringify(L));
    a.p.leagues = [...new Set([...(a.p.leagues || []), code])].slice(0, 20); await env.PICKS.put('u:' + a.id, JSON.stringify(a.p));
    return json({ code, name: L.name, season: L.season });
  }
  if (path === '/api/league/leave' && m === 'POST') {
    const a = await auth(req, env); if (!a) return err('unauthorized', 401);
    const b = await body(req); const code = clean(b.code, 8).toUpperCase(); const L = await env.PICKS.get('L:' + code, 'json'); if (!L) return err('league not found', 404);
    L.members = L.members.filter(x => x.id !== a.id); if (L.members.length) await env.PICKS.put('L:' + code, JSON.stringify(L)); else await env.PICKS.delete('L:' + code);
    a.p.leagues = (a.p.leagues || []).filter(c => c !== code); await env.PICKS.put('u:' + a.id, JSON.stringify(a.p));
    return json({ ok: true });
  }
  if (path === '/api/league' && m === 'GET') {
    const a = await auth(req, env); if (!a) return err('unauthorized', 401);
    const code = clean(q.get('code'), 8).toUpperCase(); const L = await env.PICKS.get('L:' + code, 'json'); if (!L) return err('league not found', 404);
    if (!L.members.some(x => x.id === a.id)) return err('not a member', 403);
    const now = Date.now();
    const members = await Promise.all(L.members.map(async mb => {
      const r = await env.PICKS.get(`k:${mb.id}:${L.season}`, 'json') || { picks: {}, summary: {} };
      const picks = {}; // other members' picks only after kickoff
      for (const [gid, v] of Object.entries(r.picks || {})) if (mb.id === a.id || (v.kick && v.kick <= now)) picks[gid] = { team: v.team, src: v.src, conf: v.conf, ats: v.ats };
      return { name: mb.name, me: mb.id === a.id, owner: mb.id === L.owner, summary: r.summary || {}, picks, updated: r.t || 0 };
    }));
    return json({ code, name: L.name, season: L.season, members });
  }
  return err('not found', 404);
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
    const url = new URL(req.url);
    if (url.pathname.startsWith('/api/')) { try { return await api(req, env, url.pathname); } catch (e) { return err(e.message === 'too large' ? 'too large' : e.message === 'bad json' ? 'bad json' : 'server error', e.message === 'too large' ? 413 : 400); } }
    return relay(req);
  }
};
