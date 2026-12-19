// Jumi relay (Cloudflare Worker, free plan) - opaque packet mailbox.
// Protocol: POST JSON {"kind":"jumi_e2e_envelope","packet":{...}}
// Packet allowlist: jumi_e2e=1, v=1, alg="X25519+AES-256-GCM", msg_id,
// nonce (base64, max 64), ct (base64, max 65536), peer_pub_fp (max 128).
// App accepts HTTP 200/202; this relay returns 202 on accept.
// Privacy: never decrypts, never logs packet bodies. Accepted packets
// are kept in a bounded in-memory mailbox (best-effort, per-isolate,
// max 256) keyed by sender fingerprint + msg_id.
// GET ?fp=<sender_fp> returns stored packets for that sender;
// GET without fp returns a service banner. Ciphertext stays opaque
// without the paired peers' keys.
const MAX_BODY = 90000;
const MAX_ENTRIES = 256;
const store = new Map();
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
export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method === "GET") {
      const fp = url.searchParams.get("fp");
      if (!fp) return jsonResponse({ ok: true, service: "jumi-relay", protocol: "jumi_e2e_envelope_post" });
      const packets = [];
      for (const entry of store) {
        if (entry[0].startsWith(fp + ":")) packets.push(entry[1]);
      }
      return jsonResponse({ ok: true, packets: packets });
    }
    if (request.method !== "POST") return jsonResponse({ ok: false, reason: "method_not_allowed" }, 405);
    const len = Number(request.headers.get("content-length") || 0);
    if (len > MAX_BODY) return jsonResponse({ ok: false, reason: "too_large" }, 413);
    let body = null;
    try { body = await request.json(); } catch (e) { return jsonResponse({ ok: false, reason: "bad_json" }, 400); }
    if (!body || body.kind !== "jumi_e2e_envelope" || !validPacket(body.packet)) {
      return jsonResponse({ ok: false, reason: "envelope_not_opaque" }, 400);
    }
    const key = body.packet.peer_pub_fp + ":" + body.packet.msg_id;
    store.set(key, body.packet);
    while (store.size > MAX_ENTRIES) store.delete(store.keys().next().value);
    return jsonResponse({ ok: true }, 202);
  },
};
