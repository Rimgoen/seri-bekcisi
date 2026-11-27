// Seri Bekçisi hata raporu aracısı (Cloudflare Worker).
// Neden var: Telegram bot anahtarı exe'ye gömülürse indiren herkes çıkarabilir. Anahtar burada, gizli ayarda durur.
// Hata raporunda yalnız tanımlı kodlar kabul edilir, serbest metin yoktur.
// Geri bildirimde (/geri-bildirim) serbest metin VAR: Adresi bulan biri Telegram'a düz metin yollayabilir; sınırlar:
// adres başına dakikada 3, kurulum başına günde 5, toplam günde 100, 1000 karakter, biçimlendirme yok. Kayıtlar 180 gün.
// Gizli ayarlar: TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, NABIZ_ANAHTARI, DERLEME_ANAHTARI. KV: SERI (nabız, sayaçlar, geri bildirimler).
//
// Nabız: Bilgisayar kapalıysa robot da uyarı da çalışmaz. Robot gönderimi bitirince POST /nabiz atar; gece kontrolü
// (wrangler.toml cron) o gün sinyal görmezse Telegram'dan haber verir. Bu, tek dışarıdan gözcüdür.

const KODLAR = {
  giris_dustu: "Giriş düşmüş",
  liste_yuklenmedi: "Sohbet listesi yüklenmedi (doğrulama ekranı ya da sayfa değişti)",
  sohbet_yok: "Sohbet listede bulunamadı",
  baslik_uyusmuyor: "Açılan sohbet beklenen değil",
  mesaj_gorunmedi: "Mesaj sohbette görünmedi",
  gonderilemedi: "Mesaj kutudan çıkmadı",
  teslim_uyarisi: "Mesajın yanında TikTok uyarısı var",
  ad_cift: "Aynı adla birden çok sohbet",
  dogrulama: "TikTok doğrulama istedi",
  internet_yok: "İnternet yok",
  ayar_bozuk: "Ayar dosyası bozuk",
  ayar_yok: "Ayar dosyası yok",
  paket_eksik: "Tarayıcı paketi yüklenemedi",
  edge_yok: "Edge bulunamadı",
  profil_okunamadi: "Kişinin profili okunamadı",
  kimlik_uyusmuyor: "Kimlik beklenen kişiye çıkmadı",
  mesaj_dugmesi_yok: "Profilde mesaj düğmesi yok",
  tanitici_yok: "Sohbet başlığında @ad yok",
  yazilamadi: "Mesaj kutuya yazılamadı (telefon)",
  zaman_asimi: "Zaman aşımı (telefon)",
  beklenmeyen: "Beklenmeyen hata",
};
const KALIPLAR = {
  surum: /^\d{1,3}\.\d{1,3}\.\d{1,3}$/,
  ayrinti: /^[\w.@]{0,80}$/,
  windows: /^[\w.]{0,16}$/,
  kurulum: /^[0-9a-f]{8}$/,
};
const GOVDE_SINIRI = 2000;
const DAKIKADA_EN_COK = 20;
const GUNDE_EN_COK = 200; // Adresi bulan biri botu boğamasın; bellekteki sayaç kopya başına olduğu için tek başına yetmez.
let pencere = 0;
let sayi = 0;
let gbPencere = 0;
let gbSayi = 0;

export function gecerliMi(v) {
  if (!v || typeof v !== "object" || !Object.hasOwn(KODLAR, v.kod)) return false;
  return Object.entries(KALIPLAR).every(([alan, kalip]) => typeof v[alan] === "string" && kalip.test(v[alan]));
}

export function metin(v) {
  const ayrinti = v.ayrinti ? `\n${v.ayrinti}` : "";
  return `🔥 Seri Bekçisi hatası\n${KODLAR[v.kod]}${ayrinti}\nsürüm ${v.surum} · Windows ${v.windows} · kurulum ${v.kurulum}`;
}

// Serinin günü Türkiye saatine göre döner, Worker UTC çalışır.
export function bugunTr(an = new Date()) {
  return new Date(an.getTime() + 3 * 3600 * 1000).toISOString().slice(0, 10);
}

export function nabizUyarisi(son, bugun) {
  if (son === bugun) return null;
  const kim = son ? `Son tam gönderim: ${son}.` : "Henüz hiç sinyal gelmedi.";
  return `⚠️ Bugün TikTok robotundan sinyal gelmedi. Bilgisayar kapalı ya da robot çalışmıyor olabilir. ${kim} Seriler için gece 12'ye kadar telefondan yaz.`;
}

function esit(a, b) {
  // Kısa ya da boş anahtarla çalışmaz: Gizli ayar eksikse nabız kapalı kalır, herkese açılmaz.
  return typeof a === "string" && typeof b === "string" && b.length >= 32 && a === b;
}

async function telegram(env, text) {
  return fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text }),
  });
}

async function gunlukSinirAsildi(env) {
  if (!env.SERI) return false;
  const anahtar = `rapor:${bugunTr()}`;
  const adet = Number((await env.SERI.get(anahtar)) || 0);
  if (adet >= GUNDE_EN_COK) return true;
  await env.SERI.put(anahtar, String(adet + 1), { expirationTtl: 172800 });
  return false;
}

// ---- Geri bildirim: Uygulamadan yazılan metin Telegram'a gider ve KV'de saklanır (derleme için) ----
export const GB_SINIR = { metin: 1000, kurulumGunluk: 5, toplamGunluk: 100 };
const GB_KALIP = {
  surum: /^\d{1,3}\.\d{1,3}\.\d{1,3}$/,
  platform: /^(android|windows)$/,
  cihaz: /^[\w .()+-]{0,40}$/,
  kurulum: /^[0-9a-f]{8}$/,
};

export function geriBildirimGecerli(v) {
  if (!v || typeof v !== "object" || typeof v.metin !== "string") return false;
  const m = v.metin.trim();
  if (!m || m.length > GB_SINIR.metin) return false;
  return Object.entries(GB_KALIP).every(([alan, kalip]) => typeof v[alan] === "string" && kalip.test(v[alan]));
}

export function geriBildirimMetni(v) {
  return `💬 Seri Bekçisi geri bildirimi\n${v.metin.trim()}\n— ${v.platform} ${v.surum} · ${v.cihaz || "?"} · kurulum ${v.kurulum}`;
}

const GB_SAKLAMA = 180 * 24 * 3600;  // Kayıtlar 180 günde kendiliğinden silinir
const IP_DAKIKA = 3;  // Aynı adresten dakikada en çok 3 geri bildirim (bellekte; KV yazması harcamaz)
let ipPencere = 0;
let ipSayac = new Map();

function ipSiniriAsildi(istek) {
  const dakika = Math.floor(Date.now() / 60000);
  if (dakika !== ipPencere) { ipPencere = dakika; ipSayac = new Map(); }
  const ip = istek.headers.get("CF-Connecting-IP") || "?";
  const n = (ipSayac.get(ip) || 0) + 1;
  ipSayac.set(ip, n);
  return n > IP_DAKIKA;
}

/** Gövdeyi sınırla okur: Content-Length göndermeyen (parçalı) istek de 2000 baytı aşamaz. Aşarsa undefined, bozuksa null. */
async function jsonOku(istek) {
  const metin = await istek.text();
  if (metin.length > GOVDE_SINIRI) return undefined;
  try { return JSON.parse(metin); } catch { return null; }
}

async function geriBildirimAl(istek, env) {
  if (!env.SERI) return new Response(null, { status: 503 });  // Saklanamayacaksa alınmaz (sınırlar da KV'de)
  if (ipSiniriAsildi(istek)) return new Response(null, { status: 429 });
  const v = await jsonOku(istek);
  if (!geriBildirimGecerli(v)) return new Response(null, { status: v === undefined ? 413 : 400 });
  const gun = bugunTr();
  // Önce OKU, yalnız kabul edilirse YAZ: Sınır dolduktan sonra gelen istekler KV yazma kotasını tüketmesin (denetim 27.11).
  const kAnahtar = `gbk:${v.kurulum}:${gun}`, tAnahtar = `gb-sayi:${gun}`;
  const [kAdet, tAdet] = (await Promise.all([env.SERI.get(kAnahtar), env.SERI.get(tAnahtar)])).map(x => Number(x || 0));
  if (kAdet >= GB_SINIR.kurulumGunluk || tAdet >= GB_SINIR.toplamGunluk) return new Response(null, { status: 429 });
  await env.SERI.put(tAnahtar, String(tAdet + 1), { expirationTtl: 172800 });
  await env.SERI.put(kAnahtar, String(kAdet + 1), { expirationTtl: 172800 });
  const kayit = { zaman: new Date().toISOString(), surum: v.surum, platform: v.platform, cihaz: v.cihaz, kurulum: v.kurulum, metin: v.metin.trim() };
  await env.SERI.put(`gb:${kayit.zaman}:${crypto.randomUUID().slice(0, 8)}`, JSON.stringify(kayit), { expirationTtl: GB_SAKLAMA });
  const r = await telegram(env, geriBildirimMetni(v));
  return new Response(null, { status: r.ok ? 204 : 502 });  // Telegram düşse de kayıt saklandı
}

/** Derleme betiği için: Bütün geri bildirimler, yalnız gizli anahtarla. */
async function geriBildirimleriVer(istek, env) {
  if (!env.SERI || !esit(istek.headers.get("X-Derleme"), env.DERLEME_ANAHTARI)) return new Response(null, { status: 403 });
  const sonuc = [];
  let imlec;
  do {
    const l = await env.SERI.list({ prefix: "gb:", cursor: imlec });
    for (const k of l.keys) {
      const d = await env.SERI.get(k.name);
      if (d) sonuc.push(JSON.parse(d));
    }
    imlec = l.list_complete ? undefined : l.cursor;
  } while (imlec);
  return new Response(JSON.stringify(sonuc), { headers: { "Content-Type": "application/json; charset=utf-8" } });
}

async function nabizAl(istek, env) {
  if (!env.SERI || !esit(istek.headers.get("X-Nabiz"), env.NABIZ_ANAHTARI)) return new Response(null, { status: 403 });
  await env.SERI.put("nabiz", bugunTr());
  return new Response(null, { status: 204 });
}

export default {
  async fetch(istek, env) {
    const yol = new URL(istek.url).pathname;
    if (istek.method === "GET" && yol === "/geri-bildirimler") return geriBildirimleriVer(istek, env);
    if (istek.method !== "POST") return new Response(null, { status: 405 });
    if (Number(istek.headers.get("Content-Length") || 0) > GOVDE_SINIRI) return new Response(null, { status: 413 });
    if (yol === "/nabiz") return nabizAl(istek, env);
    if (yol === "/geri-bildirim") {
      // Ayrı sayaç: Hata raporu yağmuru kullanıcıların geri bildirimini engellemesin.
      const dakika = Math.floor(Date.now() / 60000);
      if (dakika !== gbPencere) { gbPencere = dakika; gbSayi = 0; }
      if (++gbSayi > DAKIKADA_EN_COK) return new Response(null, { status: 429 });
      return geriBildirimAl(istek, env);
    }

    const v = await jsonOku(istek);
    if (v === undefined) return new Response(null, { status: 413 });
    if (!gecerliMi(v)) return new Response(null, { status: 400 });

    const dakika = Math.floor(Date.now() / 60000);
    if (dakika !== pencere) {
      pencere = dakika;
      sayi = 0;
    }
    if (++sayi > DAKIKADA_EN_COK) return new Response(null, { status: 429 });
    if (await gunlukSinirAsildi(env)) return new Response(null, { status: 429 });

    const r = await telegram(env, metin(v));
    return new Response(null, { status: r.ok ? 204 : 502 });
  },

  async scheduled(_olay, env) {
    if (!env.SERI) return;
    const uyari = nabizUyarisi(await env.SERI.get("nabiz"), bugunTr());
    if (uyari) await telegram(env, uyari);
  },
};
