// Jumi relay (Cloudflare Worker, free plan) - opaque packet mailbox v3.
// POST JSON {"kind":"jumi_e2e_envelope","packet":{...}} with packet
// allowlist jumi_e2e=1, v=1, alg="X25519+AES-256-GCM", msg_id,
// nonce (base64, max 64), ct (base64, max 65536), peer_pub_fp (max 128).
// Returns 202 on accept; 409 duplicate_msg_id when msg_id exists -
// a repost never overwrites silently (v3).
//
// Auth (v3): GET ?fp=, POST and DELETE all require the header
// "Authorization: Bearer <RELAY_TOKEN>". RELAY_TOKEN is a Worker
// secret (wrangler secret put RELAY_TOKEN), never committed. If the
// secret is unset every mailbox op fails closed 503, so a deploy
// without a token serves nothing. The no-fp health GET stays public
// and carries no packet data. Knowing a sender fingerprint alone
// (v2 behaviour) is no longer enough to read, delete or flood:
// without the token all three are refused 401.
//
// Size: a Content-Length header, when present and over the cap, is
// refused before reading; the body is then streamed with a byte
// counter, so chunked/headerless bodies over MAX_BODY also get 413.
//
// Pagination/reads: KV.list is walked with cursors until
// list_complete. Timestamps ride in KV metadata (put metadata.ts),
// so POST eviction sorts keys from metadata alone - no body GET per
// key. GET necessarily reads each listed body once to return it.
//
// Privacy: never decrypts, never logs packet bodies. Durable
// mailbox keys "<sender_fp>:<msg_id>" (peer_pub_fp is the sender
// fingerprint; packets carry no recipient), bounded to MAX_PER_FP
// per sender, 7-day TTL. If MAILBOX binding is absent, mailbox ops
// fail 503 storage_not_configured instead of falling back to memory.
const MAX_BODY = 90000;
const MAX_PER_FP = 128;
const MAX_FP_CHARS = 128;
const MAX_MSG_CHARS = 128;
const TTL_SECONDS = 7 * 24 * 3600;
const STORAGE_MODE = "workers_kv";
function jsonResponse(obj, status) {
  return new Response(JSON.stringify(obj), {
    status: status || 200,
    headers: { "content-type": "application/json" },
  });
}
function isBase64(value, max) {
  if (typeof value !== "string" || !value || value.length > max) return false;
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(value)) return false;
  try { atob(value); return true; } catch (e) { return false; }
}
function validPacket(p) {
  if (!p || typeof p !== "object" || Array.isArray(p)) return false;
  const want = ["jumi_e2e", "v", "alg", "msg_id", "nonce", "ct", "peer_pub_fp"];
  const keys = Object.keys(p);
  if (keys.length !== want.length) return false;
  for (const k of want) { if (!keys.includes(k)) return false; }
  if (p.jumi_e2e !== 1 || p.v !== 1 || p.alg !== "X25519+AES-256-GCM") return false;
  if (typeof p.msg_id !== "string" || !p.msg_id.trim() || p.msg_id.length > 128) return false;
  if (typeof p.peer_pub_fp !== "string" || !p.peer_pub_fp.trim() || p.peer_pub_fp.length > 128) return false;
  return isBase64(p.nonce, 64) && isBase64(p.ct, 65536);
}
function cleanToken(v, max) {
  if (typeof v !== "string") return null;
  const t = v.trim();
  if (!t || t.length > max || /[\s:/]/.test(t)) return null;
  return t;
}
function authorized(request, env) {
  const expected = env && typeof env.RELAY_TOKEN === "string" ? env.RELAY_TOKEN : "";
  if (!expected) return "unconfigured";
  const header = request.headers.get("authorization") || "";
  const presented = header.slice(0, 7).toLowerCase() === "bearer " ? header.slice(7) : "";
  if (!presented || presented.length !== expected.length) return "denied";
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= presented.charCodeAt(i) ^ expected.charCodeAt(i);
  return diff === 0 ? "ok" : "denied";
}
// Stream the request body counting real bytes; returns the decoded
// text, or null when the byte cap is exceeded at any point (covers
// chunked / headerless bodies that a Content-Length check misses).
async function readBodyCapped(request, maxBytes) {
  if (!request.body) {
    const text = await request.text();
    return new TextEncoder().encode(text).length > maxBytes ? null : text;
  }
  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  for (;;) {
    const step = await reader.read();
    if (step.done) break;
    total += step.value.length;
    if (total > maxBytes) {
      try { await reader.cancel(); } catch (e) { /* already closed */ }
      return null;
    }
    chunks.push(step.value);
  }
  const merged = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) { merged.set(c, off); off += c.length; }
  return new TextDecoder().decode(merged);
}
// Walk every KV.list page via cursor. Metadata carries ts from the
// matching put, so callers can sort/evict without reading bodies.
async function listKeys(env, fp) {
  const out = [];
  let cursor = undefined;
  do {
    const page = await env.MAILBOX.list({ prefix: fp + ":", cursor: cursor });
    for (const item of page.keys) {
      out.push({
        name: item.name,
        ts: item.metadata && typeof item.metadata.ts === "number" ? item.metadata.ts : 0,
      });
    }
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  return out;
}
async function listRows(env, fp) {
  const keys = await listKeys(env, fp);
  const rows = [];
  for (const entry of keys) {
    const raw = await env.MAILBOX.get(entry.name);
    if (!raw) continue;
    let val = null;
    try { val = JSON.parse(raw); } catch (e) { continue; }
    if (!val || !val.packet) continue;
    rows.push({ key: entry.name, ts: entry.ts || val.ts || 0, packet: val.packet });
  }
  rows.sort(function (a, b) { return a.ts - b.ts; });
  return rows;
}
function authGate(request, env) {
  const verdict = authorized(request, env);
  if (verdict === "ok") return null;
  if (verdict === "unconfigured") {
    return jsonResponse({ ok: false, reason: "relay_token_not_configured" }, 503);
  }
  return jsonResponse({ ok: false, reason: "unauthorized" }, 401);
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const storageReady = !!(env && env.MAILBOX);
    if (request.method === "GET" && !url.searchParams.get("fp")) {
      return jsonResponse({
        ok: true,
        service: "jumi-relay",
        protocol: "jumi_e2e_envelope_mailbox_v3",
        storage: storageReady ? STORAGE_MODE : "storage_not_configured",
        auth: "bearer_token",
      });
    }
    if (request.method === "GET") {
      const denied = authGate(request, env);
      if (denied) return denied;
      const fp = cleanToken(url.searchParams.get("fp"), MAX_FP_CHARS);
      if (!fp) return jsonResponse({ ok: false, reason: "bad_fp" }, 400);
      if (!storageReady) return jsonResponse({ ok: false, reason: "storage_not_configured" }, 503);
      const rows = await listRows(env, fp);
      const packets = rows.map(function (r) { return r.packet; });
      return jsonResponse({ ok: true, packets: packets, storage: STORAGE_MODE });
    }
    if (request.method === "DELETE") {
      const denied = authGate(request, env);
      if (denied) return denied;
      const fp = cleanToken(url.searchParams.get("fp"), MAX_FP_CHARS);
      const msgId = cleanToken(url.searchParams.get("msg_id"), MAX_MSG_CHARS);
      if (!fp || !msgId) return jsonResponse({ ok: false, reason: "bad_request" }, 400);
      if (!storageReady) return jsonResponse({ ok: false, reason: "storage_not_configured" }, 503);
      const key = fp + ":" + msgId;
      const existing = await env.MAILBOX.get(key);
      if (existing !== null) await env.MAILBOX.delete(key);
      return jsonResponse({ ok: true, deleted: existing !== null });
    }
    if (request.method !== "POST") return jsonResponse({ ok: false, reason: "method_not_allowed" }, 405);
    const denied = authGate(request, env);
    if (denied) return denied;
    const len = Number(request.headers.get("content-length") || 0);
    if (len > MAX_BODY) return jsonResponse({ ok: false, reason: "too_large" }, 413);
    const text = await readBodyCapped(request, MAX_BODY);
    if (text === null) return jsonResponse({ ok: false, reason: "too_large" }, 413);
    let body = null;
    try { body = JSON.parse(text); } catch (e) { return jsonResponse({ ok: false, reason: "bad_json" }, 400); }
    if (!body || body.kind !== "jumi_e2e_envelope" || !validPacket(body.packet)) {
      return jsonResponse({ ok: false, reason: "envelope_not_opaque" }, 400);
    }
    if (!storageReady) return jsonResponse({ ok: false, reason: "storage_not_configured" }, 503);
    const fp = cleanToken(body.packet.peer_pub_fp, MAX_FP_CHARS);
    const msgId = cleanToken(body.packet.msg_id, MAX_MSG_CHARS);
    if (!fp || !msgId) return jsonResponse({ ok: false, reason: "envelope_not_opaque" }, 400);
    const key = fp + ":" + msgId;
    const existing = await env.MAILBOX.get(key);
    if (existing !== null) {
      return jsonResponse({ ok: false, reason: "duplicate_msg_id" }, 409);
    }
    const ts = Date.now();
    await env.MAILBOX.put(key, JSON.stringify({ ts: ts, packet: body.packet }), {
      expirationTtl: TTL_SECONDS,
      metadata: { ts: ts },
    });
    const keys = await listKeys(env, fp);
    if (keys.length > MAX_PER_FP) {
      keys.sort(function (a, b) { return a.ts - b.ts; });
      let excess = keys.length - MAX_PER_FP;
      for (const entry of keys) {
        if (excess <= 0) break;
        await env.MAILBOX.delete(entry.name);
        excess -= 1;
      }
    }
    return jsonResponse({ ok: true }, 202);
  },
};
