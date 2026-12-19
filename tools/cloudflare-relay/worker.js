// Jumi relay (Cloudflare Worker, free plan) - opaque packet mailbox v2.
// Protocol: POST JSON {"kind":"jumi_e2e_envelope","packet":{...}}
// Packet allowlist: jumi_e2e=1, v=1, alg="X25519+AES-256-GCM", msg_id,
// nonce (base64, max 64), ct (base64, max 65536), peer_pub_fp (max 128).
// App accepts HTTP 200/202; this relay returns 202 on accept.
// Privacy: never decrypts, never logs packet bodies. Accepted packets
// are kept in a DURABLE mailbox: Workers KV keys "<sender_fp>:<msg_id>"
// (peer_pub_fp is the sender fingerprint; the packet carries no
// recipient field), bounded to MAX_PER_FP entries per sender with a
// 7-day TTL. GET ?fp=<sender_fp> lists that sender mailbox; DELETE
// ?fp=<sender_fp>&msg_id=<id> acks one packet after the receiver
// decrypts it. If the MAILBOX binding is not attached yet, mailbox
// operations fail 503 storage_not_configured instead of silently
// falling back to memory.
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
async function listRows(env, fp) {
  const listed = await env.MAILBOX.list({ prefix: fp + ":" });
  const rows = [];
  for (const item of listed.keys) {
    const raw = await env.MAILBOX.get(item.name);
    if (!raw) continue;
    let val = null;
    try { val = JSON.parse(raw); } catch (e) { continue; }
    if (!val || !val.packet) continue;
    rows.push({ key: item.name, ts: val.ts || 0, packet: val.packet });
  }
  rows.sort(function (a, b) { return a.ts - b.ts; });
  return rows;
}
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const storageReady = !!(env && env.MAILBOX);
    if (request.method === "GET" && !url.searchParams.get("fp")) {
      return jsonResponse({
        ok: true,
        service: "jumi-relay",
        protocol: "jumi_e2e_envelope_mailbox_v2",
        storage: storageReady ? STORAGE_MODE : "storage_not_configured",
      });
    }
    if (request.method === "GET") {
      const fp = cleanToken(url.searchParams.get("fp"), MAX_FP_CHARS);
      if (!fp) return jsonResponse({ ok: false, reason: "bad_fp" }, 400);
      if (!storageReady) return jsonResponse({ ok: false, reason: "storage_not_configured" }, 503);
      const rows = await listRows(env, fp);
      const packets = rows.map(function (r) { return r.packet; });
      return jsonResponse({ ok: true, packets: packets, storage: STORAGE_MODE });
    }
    if (request.method === "DELETE") {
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
    const len = Number(request.headers.get("content-length") || 0);
    if (len > MAX_BODY) return jsonResponse({ ok: false, reason: "too_large" }, 413);
    let body = null;
    try { body = await request.json(); } catch (e) { return jsonResponse({ ok: false, reason: "bad_json" }, 400); }
    if (!body || body.kind !== "jumi_e2e_envelope" || !validPacket(body.packet)) {
      return jsonResponse({ ok: false, reason: "envelope_not_opaque" }, 400);
    }
    if (!storageReady) return jsonResponse({ ok: false, reason: "storage_not_configured" }, 503);
    const fp = cleanToken(body.packet.peer_pub_fp, MAX_FP_CHARS);
    const msgId = cleanToken(body.packet.msg_id, MAX_MSG_CHARS);
    if (!fp || !msgId) return jsonResponse({ ok: false, reason: "envelope_not_opaque" }, 400);
    const key = fp + ":" + msgId;
    await env.MAILBOX.put(key, JSON.stringify({ ts: Date.now(), packet: body.packet }), { expirationTtl: TTL_SECONDS });
    const rows = await listRows(env, fp);
    while (rows.length > MAX_PER_FP) {
      const oldest = rows.shift();
      await env.MAILBOX.delete(oldest.key);
    }
    return jsonResponse({ ok: true }, 202);
  },
};
