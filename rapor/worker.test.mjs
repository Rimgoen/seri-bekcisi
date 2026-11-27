// Çalıştırma: node --test rapor/worker.test.mjs   (Telegram'a bağlanmaz)
import assert from "node:assert/strict";
import { test } from "node:test";
import worker, { bugunTr, gecerliMi, geriBildirimGecerli, geriBildirimMetni } from "./worker.js";

const IYI = { kod: "liste_yuklenmedi", surum: "0.2.0", ayrinti: "", windows: "11", kurulum: "a1b2c3d4" };
const istek = (v, method = "POST") =>
  new Request("https://x.dev/", { method, body: method === "POST" ? JSON.stringify(v) : undefined });
const ENV = { TELEGRAM_TOKEN: "t", TELEGRAM_CHAT_ID: "1" };

test("geçerli rapor Telegram'a gider, anahtar yanıtta görünmez", async () => {
  const giden = [];
  globalThis.fetch = async (u, o) => (giden.push([u, JSON.parse(o.body)]), new Response("{}"));
  const r = await worker.fetch(istek(IYI), ENV);
  assert.equal(r.status, 204);
  assert.equal(giden.length, 1);
  assert.match(giden[0][1].text, /Sohbet listesi yüklenmedi/);
  assert.equal(await r.text(), "");
});

test("serbest metin ve bilinmeyen kod reddedilir", () => {
  assert.equal(gecerliMi(IYI), true);
  assert.equal(gecerliMi({ ...IYI, kod: "constructor" }), false);
  assert.equal(gecerliMi({ ...IYI, kod: "herhangi metin" }), false);
  assert.equal(gecerliMi({ ...IYI, ayrinti: "Arkadaşım Ali bulunamadı" }), false);
  assert.equal(gecerliMi({ ...IYI, kurulum: "<b>x</b>" }), false);
  assert.equal(gecerliMi({ ...IYI, surum: undefined }), false);
  assert.equal(gecerliMi(null), false);
});

test("GET ve bozuk gövde reddedilir", async () => {
  assert.equal((await worker.fetch(istek(null, "GET"), ENV)).status, 405);
  const bozuk = new Request("https://x.dev/", { method: "POST", body: "{bozuk" });
  assert.equal((await worker.fetch(bozuk, ENV)).status, 400);
});

function sahteKv(ilk = {}) {
  const m = new Map(Object.entries(ilk));
  return {
    get: async k => m.get(k) ?? null, put: async (k, v) => void m.set(k, v), m,
    list: async ({ prefix = "" } = {}) => ({ keys: [...m.keys()].filter(k => k.startsWith(prefix)).map(name => ({ name })), list_complete: true }),
  };
}
const NABIZ = "x".repeat(40);
const nabizIstegi = anahtar =>
  new Request("https://x.dev/nabiz", { method: "POST", body: "{}", headers: anahtar ? { "X-Nabiz": anahtar } : {} });

test("nabız yalnız doğru anahtarla kaydolur, eksik gizli ayarda kapalı kalır", async () => {
  const SERI = sahteKv();
  assert.equal((await worker.fetch(nabizIstegi("yanlis"), { ...ENV, SERI, NABIZ_ANAHTARI: NABIZ })).status, 403);
  assert.equal((await worker.fetch(nabizIstegi(), { ...ENV, SERI, NABIZ_ANAHTARI: NABIZ })).status, 403);
  assert.equal((await worker.fetch(nabizIstegi("undefined"), { ...ENV, SERI })).status, 403);
  assert.equal(SERI.m.size, 0);
  assert.equal((await worker.fetch(nabizIstegi(NABIZ), { ...ENV, SERI, NABIZ_ANAHTARI: NABIZ })).status, 204);
  assert.equal(SERI.m.get("nabiz"), bugunTr());
});

test("gece kontrolü: Sinyal yoksa haber verir, bugün geldiyse susar", async () => {
  const giden = [];
  globalThis.fetch = async (_u, o) => (giden.push(JSON.parse(o.body).text), new Response("{}"));
  await worker.scheduled({}, { ...ENV, SERI: sahteKv({ nabiz: bugunTr() }) });
  assert.equal(giden.length, 0);
  await worker.scheduled({}, { ...ENV, SERI: sahteKv({ nabiz: "2026-01-01" }) });
  assert.equal(giden.length, 1);
  assert.match(giden[0], /2026-01-01/);
  await worker.scheduled({}, ENV); // KV bağlı değilse sessizce geçer
  assert.equal(giden.length, 1);
});

test("Türkiye günü UTC'den doğru hesaplanır", () => {
  assert.equal(bugunTr(new Date("2026-11-09T20:59:00Z")), "2026-11-09");
  assert.equal(bugunTr(new Date("2026-11-09T21:01:00Z")), "2026-11-10");
});

test("büyük gövde ve günlük üst sınır Telegram'a gitmez", async () => {
  let sayi = 0;
  globalThis.fetch = async () => (sayi++, new Response("{}"));
  const buyuk = new Request("https://x.dev/", { method: "POST", body: "x", headers: { "Content-Length": "999999" } });
  assert.equal((await worker.fetch(buyuk, ENV)).status, 413);
  const SERI = sahteKv({ [`rapor:${bugunTr()}`]: "200" });
  assert.equal((await worker.fetch(istek(IYI), { ...ENV, SERI })).status, 429);
  assert.equal(sayi, 0);
});

test("robotun gönderdiği bütün hata kodları aracıda tanımlı", async () => {
  const { readFileSync } = await import("node:fs");
  const kaynak = readFileSync(new URL("../seri.py", import.meta.url), "utf8");
  const kodlar = new Set([...kaynak.matchAll(/Ariza\("([a-z_]+)"/g)].map(m => m[1]));
  assert.ok(kodlar.size >= 8);
  for (const kod of kodlar) assert.equal(gecerliMi({ ...IYI, kod }), true, kod);
});

test("dakikalık sınır aşılınca Telegram'a gitmez", async () => {
  let sayi = 0;
  globalThis.fetch = async () => (sayi++, new Response("{}"));
  const sonuc = [];
  for (let i = 0; i < 30; i++) sonuc.push((await worker.fetch(istek(IYI), ENV)).status);
  assert.ok(sonuc.includes(429));
  assert.ok(sayi <= 20);
});

// ---- Geri bildirim ----
const GB = { metin: "Bildirim gelmedi", surum: "0.8.0", platform: "android", cihaz: "Pixel 8", kurulum: "a1b2c3d4" };
let gbIp = 0;
const gbIstek = v => new Request("https://x.dev/geri-bildirim", { method: "POST", body: JSON.stringify(v), headers: { "CF-Connecting-IP": "10.0.0." + (gbIp++) } });

test("geri bildirim doğrulanır: boş, uzun, bozuk alan reddedilir", () => {
  assert.equal(geriBildirimGecerli(GB), true);
  assert.equal(geriBildirimGecerli({ ...GB, metin: "   " }), false);
  assert.equal(geriBildirimGecerli({ ...GB, metin: "x".repeat(1001) }), false);
  assert.equal(geriBildirimGecerli({ ...GB, platform: "ios" }), false);
  assert.equal(geriBildirimGecerli({ ...GB, kurulum: "<b>" }), false);
  assert.equal(geriBildirimGecerli({ ...GB, cihaz: "a\nb" }), false);
  assert.match(geriBildirimMetni(GB), /Bildirim gelmedi\n— android 0\.8\.0 · Pixel 8/);
});

test("geri bildirim saklanır, Telegram'a gider; KV yoksa alınmaz", async () => {
  const giden = [];
  globalThis.fetch = async (u, o) => (giden.push(JSON.parse(o.body).text), new Response("{}"));
  assert.equal((await worker.fetch(gbIstek(GB), ENV)).status, 503);
  const SERI = sahteKv({});
  assert.equal((await worker.fetch(gbIstek(GB), { ...ENV, SERI })).status, 204);
  assert.equal(giden.length, 1);
  assert.match(giden[0], /Bildirim gelmedi/);
  const kayitlar = [...SERI.m.keys()].filter(k => k.startsWith("gb:"));
  assert.equal(kayitlar.length, 1);
});

test("aynı kurulumdan günde en çok 5 geri bildirim", async () => {
  globalThis.fetch = async () => new Response("{}");
  const SERI = sahteKv({});
  const sonuc = [];
  for (let i = 0; i < 7; i++) sonuc.push((await worker.fetch(gbIstek(GB), { ...ENV, SERI })).status);
  assert.deepEqual(sonuc.slice(5), [429, 429]);
});

test("geri bildirim listesi yalnız gizli anahtarla açılır", async () => {
  globalThis.fetch = async () => new Response("{}");
  const SERI = sahteKv({});
  await worker.fetch(gbIstek(GB), { ...ENV, SERI });
  const anahtar = "k".repeat(32);
  const al = h => worker.fetch(new Request("https://x.dev/geri-bildirimler", { headers: h }), { ...ENV, SERI, DERLEME_ANAHTARI: anahtar });
  assert.equal((await al({})).status, 403);
  assert.equal((await al({ "X-Derleme": "yanlis" })).status, 403);
  const r = await al({ "X-Derleme": anahtar });
  assert.equal(r.status, 200);
  const l = await r.json();
  assert.equal(l.length, 1);
  assert.equal(l[0].metin, "Bildirim gelmedi");
});

test("sınır dolunca KV'ye yazılmaz; parçalı büyük gövde reddedilir; kayıtlar süreli", async () => {
  globalThis.fetch = async () => new Response("{}");
  const yazilan = [];
  const SERI = sahteKv({ [`gb-sayi:${bugunTr()}`]: "100" });
  const asilPut = SERI.put;
  SERI.put = async (k, v, o) => (yazilan.push([k, o]), asilPut(k, v));
  const ip = n => new Request("https://x.dev/geri-bildirim", { method: "POST", body: JSON.stringify({ ...GB, kurulum: "0000000" + n }), headers: { "CF-Connecting-IP": "9.9.9." + n } });
  assert.equal((await worker.fetch(ip(1), { ...ENV, SERI })).status, 429);
  assert.equal(yazilan.length, 0);  // Dolu sınırda yazma yok
  const SERI2 = sahteKv({});
  const yazilan2 = [];
  const p2 = SERI2.put;
  SERI2.put = async (k, v, o) => (yazilan2.push([k, o]), p2(k, v));
  assert.equal((await worker.fetch(ip(2), { ...ENV, SERI: SERI2 })).status, 204);
  const kayit = yazilan2.find(([k]) => k.startsWith("gb:"));
  assert.equal(kayit[1].expirationTtl, 180 * 24 * 3600);
  const buyuk = new Request("https://x.dev/geri-bildirim", { method: "POST", body: JSON.stringify({ ...GB, metin: "x".repeat(3000) }), headers: { "CF-Connecting-IP": "9.9.9.3" } });
  assert.equal((await worker.fetch(buyuk, { ...ENV, SERI: sahteKv({}) })).status, 413);
});

test("aynı adresten dakikada en çok 3 geri bildirim", async () => {
  globalThis.fetch = async () => new Response("{}");
  const SERI = sahteKv({});
  const sonuc = [];
  for (let i = 0; i < 5; i++) {
    const r = new Request("https://x.dev/geri-bildirim", { method: "POST", body: JSON.stringify({ ...GB, kurulum: "1111111" + i }), headers: { "CF-Connecting-IP": "8.8.8.8" } });
    sonuc.push((await worker.fetch(r, { ...ENV, SERI })).status);
  }
  assert.deepEqual(sonuc, [204, 204, 204, 429, 429]);
});
