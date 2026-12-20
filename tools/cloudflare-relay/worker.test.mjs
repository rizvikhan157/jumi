// Stock-Node tests for worker.js (node --test). No wrangler, no
// network: a Map-backed fake KV implements list with cursor
// pagination + metadata the way Workers KV does, page size 2 so the
// worker's cursor loop is exercised on every multi-key read.
import { test } from "node:test";
import assert from "node:assert/strict";
import worker from "./worker.js";

const TOKEN = "test-token-do-not-use-in-prod";
const PAGE = 2;

function makeEnv(withToken = true) {
  const store = new Map(); // name -> { value, metadata }
  function listPage(prefix, cursor) {
    const names = [...store.keys()].filter((k) => k.startsWith(prefix)).sort();
    const start = cursor ? Number(cursor) : 0;
    const slice = names.slice(start, start + PAGE);
    const next = start + slice.length;
    return {
      keys: slice.map((name) => ({ name, metadata: store.get(name).metadata })),
      list_complete: next >= names.length,
      cursor: String(next),
    };
  }
  const env = {
    MAILBOX: {
      async get(name) { const e = store.get(name); return e ? e.value : null; },
      async put(name, value, opts = {}) {
        store.set(name, { value, metadata: opts.metadata || null });
      },
      async delete(name) { store.delete(name); },
      async list({ prefix = "", cursor } = {}) { return listPage(prefix, cursor); },
    },
  };
  if (withToken) env.RELAY_TOKEN = TOKEN;
  return { env, store };
}

function packet(msgId = "m1", fp = "senderfp1") {
  return {
    jumi_e2e: 1, v: 1, alg: "X25519+AES-256-GCM", msg_id: msgId,
    nonce: "AAAAAAAAAAAAAAAAAAAAAA==", ct: "Y2lwaGVydGV4dA==", peer_pub_fp: fp,
  };
}
function req(path, { method = "GET", token, body } = {}) {
  const headers = {};
  if (token !== undefined && token !== null) headers.authorization = "Bearer " + token;
  return new Request("https://relay.example" + path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
}
const post = (p, token) => req("/", { method: "POST", token, body: { kind: "jumi_e2e_envelope", packet: p } });

test("health is public and names protocol v3", async () => {
  const { env } = makeEnv();
  const res = await worker.fetch(req("/"), env);
  assert.equal(res.status, 200);
  const body = await res.json();
  assert.equal(body.protocol, "jumi_e2e_envelope_mailbox_v3");
  assert.equal(body.auth, "bearer_token");
});

test("no token configured -> mailbox ops fail closed 503", async () => {
  const { env } = makeEnv(false);
  assert.equal((await worker.fetch(post(packet(), TOKEN), env)).status, 503);
  assert.equal((await worker.fetch(req("/?fp=senderfp1", { token: TOKEN }), env)).status, 503);
  assert.equal((await worker.fetch(req("/?fp=senderfp1&msg_id=m1", { method: "DELETE", token: TOKEN }), env)).status, 503);
});

test("wrong or missing bearer token -> 401 on POST, GET and DELETE", async () => {
  const { env, store } = makeEnv();
  assert.equal((await worker.fetch(post(packet(), "wrong-token"), env)).status, 401);
  assert.equal((await worker.fetch(post(packet(), null), env)).status, 401);
  assert.equal((await worker.fetch(req("/?fp=senderfp1", { token: "wrong-token" }), env)).status, 401);
  assert.equal((await worker.fetch(req("/?fp=senderfp1&msg_id=m1", { method: "DELETE", token: "x" }), env)).status, 401);
  assert.equal(store.size, 0);
});

test("authorized POST then GET roundtrip; DELETE acks", async () => {
  const { env } = makeEnv();
  assert.equal((await worker.fetch(post(packet(), TOKEN), env)).status, 202);
  const got = await worker.fetch(req("/?fp=senderfp1", { token: TOKEN }), env);
  assert.equal(got.status, 200);
  const body = await got.json();
  assert.equal(body.packets.length, 1);
  assert.equal(body.packets[0].msg_id, "m1");
  const del = await worker.fetch(req("/?fp=senderfp1&msg_id=m1", { method: "DELETE", token: TOKEN }), env);
  assert.equal((await del.json()).deleted, true);
});

test("duplicate msg_id is refused 409 and never overwrites", async () => {
  const { env } = makeEnv();
  assert.equal((await worker.fetch(post(packet(), TOKEN), env)).status, 202);
  const again = packet(); again.ct = "b3RoZXJjaXBoZXJ0ZXh0";
  const res = await worker.fetch(post(again, TOKEN), env);
  assert.equal(res.status, 409);
  assert.equal((await res.json()).reason, "duplicate_msg_id");
  const body = await (await worker.fetch(req("/?fp=senderfp1", { token: TOKEN }), env)).json();
  assert.equal(body.packets[0].ct, "Y2lwaGVydGV4dA=="); // original intact
});

test("oversize body -> 413 even without a trustworthy Content-Length", async () => {
  const { env } = makeEnv();
  const big = packet(); big.ct = "QQ==".repeat(40000); // > MAX_BODY, invalid b64 length too
  const res = await worker.fetch(post(big, TOKEN), env);
  assert.equal(res.status, 413);
  assert.equal((await res.json()).reason, "too_large");
});

test("cursor pagination: 5 packets list fully across pages", async () => {
  const { env } = makeEnv();
  for (let i = 0; i < 5; i++) {
    assert.equal((await worker.fetch(post(packet("m" + i), TOKEN), env)).status, 202);
  }
  const body = await (await worker.fetch(req("/?fp=senderfp1", { token: TOKEN }), env)).json();
  assert.equal(body.packets.length, 5);
  assert.deepEqual(body.packets.map((p) => p.msg_id).sort(), ["m0", "m1", "m2", "m3", "m4"]);
});

test("non-opaque packet and bad json stay refused", async () => {
  const { env } = makeEnv();
  const plain = packet(); plain.text = "hello";
  assert.equal((await worker.fetch(post(plain, TOKEN), env)).status, 400);
  const bad = await worker.fetch(new Request("https://relay.example/", {
    method: "POST", headers: { authorization: "Bearer " + TOKEN }, body: "not json",
  }), env);
  assert.equal(bad.status, 400);
});
