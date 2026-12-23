// jaysmarti.com Worker: serves the static site (ASSETS) and runs the teleprompter Telegram bot.
//
//   GET  /tele/scripts   all scripts as text ("## Title" + script), read by /tele
//   GET  /tele/setup     one-time: connects the bot to Telegram and shows the claim code
//   POST /tele/hook      Telegram sends bot messages here (checked with a secret header)
//
// Needs: KV binding TELE, secret TELEGRAM_TOKEN (set in the Cloudflare dashboard, never in the repo).
// Only the Telegram account that claimed the bot (KV key "owner") can change scripts.

import { DurableObject } from "cloudflare:workers";

// Relay room for the phone remote: messages from "remote" sockets go to "tele" sockets and back.
// Uses WebSocket hibernation, so an idle room costs nothing.
export class TeleRoom extends DurableObject {
  async fetch(req) {
    const role = new URL(req.url).searchParams.get("role");
    const [client, server] = Object.values(new WebSocketPair());
    this.ctx.acceptWebSocket(server, [role]);
    if (role === "remote") for (const t of this.ctx.getWebSockets("tele")) t.send('{"type":"hello"}');
    return new Response(null, { status: 101, webSocket: client });
  }
  async webSocketMessage(ws, msg) {
    if (typeof msg !== "string" || msg.length > 20000) return;
    const role = this.ctx.getTags(ws)[0];
    for (const s of this.ctx.getWebSockets(role === "remote" ? "tele" : "remote")) {
      try { s.send(msg); } catch (e) {}
    }
  }
  async webSocketClose(ws, code) {
    try { ws.close(code, "bye"); } catch (e) {}
  }
}

const KEY = "scripts";
const HELP =
  "Send a script like this:\n\nRouter sled review\nFirst line is the title.\nEverything after it is the script.\n\n" +
  "Same title again = replaces that script.\n" +
  "+ more text = adds to the last script (for long ones Telegram splits).\n\n" +
  "Amazon link + the product's \"About this item\" text in one message = I write the script for you.\n\n" +
  "/list - all scripts\n/delete Title - remove one\n/clear - remove all\n\nOpen: https://jaysmarti.com/tele";

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname === "/tele/scripts") return scripts(env);
    if (url.pathname === "/tele/setup") return setup(env, url);
    if (url.pathname === "/tele/hook" && req.method === "POST") return hook(req, env, ctx);
    if (url.pathname === "/tele/push" && req.method === "POST") return push(req, env);
    if (url.pathname === "/tele/write" && req.method === "POST") return writeFromPage(req, env);
    if (url.pathname === "/tele/save" && req.method === "POST") return saveFromPage(req, env);
    if (url.pathname === "/tele/remote") return env.ASSETS.fetch(new Request(url.origin + "/tele-remote", req));
    if (url.pathname === "/tele/ws") {
      // Phone remote <-> tablet relay. One Durable Object per 6-digit room code.
      const room = url.searchParams.get("room") || "", role = url.searchParams.get("role");
      if (!/^\d{6}$/.test(room) || !["tele", "remote"].includes(role)) return new Response("bad room", { status: 400 });
      if (req.headers.get("upgrade") !== "websocket") return new Response("websocket only", { status: 426 });
      return env.ROOMS.get(env.ROOMS.idFromName(room)).fetch(req);
    }
    return env.ASSETS.fetch(req);
  },
};

async function load(env) {
  return JSON.parse((await env.TELE.get(KEY)) || "[]");
}
async function save(env, list) {
  await env.TELE.put(KEY, JSON.stringify(list));
}

async function scripts(env) {
  const list = await load(env);
  const body = list.map((s) => `## ${s.title}\n${s.text}\n`).join("\n");
  return new Response(body, {
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" },
  });
}

// Telegram echoes this in a header on every webhook call; derived from the token so nothing extra is stored.
async function hookSecret(env) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("tele-hook:" + env.TELEGRAM_TOKEN));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 48);
}

async function tg(env, method, body) {
  const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  return r.json();
}

function page(html) {
  return new Response(`<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<body style="font:18px Arial;max-width:640px;margin:40px auto;padding:0 16px">${html}</body>`, {
    headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
  });
}

async function setup(env, url) {
  if (!env.TELEGRAM_TOKEN) return page("<h2>Not ready</h2><p>Add the secret <b>TELEGRAM_TOKEN</b> to the Worker first.</p>");
  const res = await tg(env, "setWebhook", {
    url: `${url.origin}/tele/hook`,
    secret_token: await hookSecret(env),
    allowed_updates: ["message"],
    drop_pending_updates: true,
  });
  if (!res.ok) return page(`<h2>Telegram said no</h2><p>${escapeHtml(res.description || "unknown error")}</p><p>Check the token.</p>`);
  const me = await tg(env, "getMe", {});
  const name = me.ok ? "@" + me.result.username : "your bot";
  if (await env.TELE.get("owner")) return page(`<h2>✅ Connected</h2><p>${name} is already claimed. Just send it scripts.</p>`);
  let code = await env.TELE.get("claim");
  if (!code) {
    code = String(100000 + (crypto.getRandomValues(new Uint32Array(1))[0] % 900000));
    await env.TELE.put("claim", code, { expirationTtl: 3600 });
  }
  return page(`<h2>✅ Connected to ${name}</h2><p>Last step: open ${name} in Telegram and send:</p>
<p style="font-size:32px"><b>/start ${code}</b></p><p>That makes your account the only one allowed to use it. The code works for 1 hour.</p>`);
}

async function hook(req, env, ctx) {
  if (req.headers.get("x-telegram-bot-api-secret-token") !== (await hookSecret(env))) return new Response("no", { status: 403 });
  const upd = await req.json().catch(() => ({}));
  const msg = upd.message;
  if (!msg || !msg.from || typeof msg.text !== "string") return new Response("ok");
  const chat = msg.chat.id, from = String(msg.from.id), text = msg.text.replace(/\r/g, "").trim();
  const reply = (t) => tg(env, "sendMessage", { chat_id: chat, text: t, disable_web_page_preview: true });

  const owner = await env.TELE.get("owner");
  if (!owner) {
    const code = await env.TELE.get("claim");
    const m = text.match(/^\/start\s+(\d{6})$/);
    if (code && m && m[1] === code) {
      await env.TELE.put("owner", from);
      await env.TELE.delete("claim");
      await reply("✅ This bot is yours now. Nobody else can use it.\n\n" + HELP);
    }
    return new Response("ok");   // say nothing to strangers
  }
  if (from !== owner) return new Response("ok");

  let list = await load(env);
  if (text === "/start" || text === "/help") {
    await reply(HELP);
  } else if (text === "/list") {
    await reply(list.length ? list.map((s, i) => `${i + 1}. ${s.title} (${words(s.text)} words)`).join("\n") : "No scripts yet.");
  } else if (text === "/clear") {
    await save(env, []);
    await reply("🗑 All scripts removed.");
  } else if (text.startsWith("/delete")) {
    const t = text.slice(7).trim().toLowerCase();
    const n = /^\d+$/.test(t) ? +t - 1 : list.findIndex((s) => s.title.toLowerCase() === t);
    if (n < 0 || n >= list.length) {
      await reply("Not found. /list shows the titles (you can also use the number).");
    } else {
      const [gone] = list.splice(n, 1);
      await save(env, list);
      await reply(`🗑 Removed: ${gone.title}`);
    }
  } else if (text.startsWith("+")) {
    if (!list.length) {
      await reply("No script to add to yet.");
    } else {
      list.sort((a, b) => b.updated - a.updated);
      list[0].text += "\n\n" + text.slice(1).trim();
      list[0].updated = Date.now();
      await save(env, list);
      await reply(`➕ Added to: ${list[0].title} (${words(list[0].text)} words)`);
    }
  } else if (text.startsWith("/")) {
    await reply(HELP);
  } else if (AMAZON_LINK.test(text)) {
    // Amazon link + pasted product text -> Claude writes the script. Runs after Telegram gets its "ok".
    const link = text.match(AMAZON_LINK)[0];
    const details = text.replace(AMAZON_LINK, " ").replace(/[ \t]+/g, " ").trim();
    if (details.length < 150) {
      await reply("Got the link. I can't open Amazon pages, so paste the product name and the \"About this item\" text in the same message as the link, then send again.");
    } else if (!env.ANTHROPIC_API_KEY) {
      await reply("Script writing is not set up yet: the ANTHROPIC_API_KEY secret is missing in Cloudflare.");
    } else {
      await reply("✍️ Writing the script, about 20 seconds...");
      ctx.waitUntil(writeScript(env, details, link).then(async (r) => {
        if (r.error) return reply("❌ " + r.error);
        const l = await load(env);
        const i = l.findIndex((s) => s.title.toLowerCase() === r.title.toLowerCase());
        const item = { title: r.title, text: r.script, updated: Date.now() };
        if (i >= 0) l[i] = item; else l.push(item);
        await save(env, l);
        await reply(`✅ ${r.title} (${words(r.script)} words, about ${Math.max(1, Math.round(words(r.script) / 150))} min)\nReload https://jaysmarti.com/tele\n\n${r.script}`.slice(0, 4000));
      }));
    }
  } else {
    const nl = text.indexOf("\n");
    if (nl < 0) {
      await reply("Put the title on the first line and the script below it.\n\n" + HELP);
    } else {
      const title = text.slice(0, nl).replace(/^#+\s*/, "").trim().slice(0, 80);
      const body = text.slice(nl + 1).trim();
      const i = list.findIndex((s) => s.title.toLowerCase() === title.toLowerCase());
      const item = { title, text: body, updated: Date.now() };
      if (i >= 0) list[i] = item; else list.push(item);
      await save(env, list);
      await reply(`✅ ${i >= 0 ? "Replaced" : "Added"}: ${title} (${words(body)} words, about ${Math.max(1, Math.round(words(body) / 150))} min)\nhttps://jaysmarti.com/tele`);
    }
  }
  return new Response("ok");
}

// Claude's way in (tele_push.py on Jay's PC). Only the SHA-256 of the key is here; the key is the
// TELE_PUSH_KEY user env var on Jay's PC. Body JSON: {"title","text"} to add/replace, {"delete":"title"}.
const PUSH_KEY_SHA256 = "5f31c18ce19f4ae7e2d8837c810fc5aaedafad16e67c34794ca7f3d0e61ad5c5";

async function push(req, env) {
  const key = req.headers.get("x-tele-key") || "";
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  const hex = [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
  if (hex !== PUSH_KEY_SHA256) return new Response("no", { status: 403 });
  const body = await req.json().catch(() => null);
  if (!body) return new Response("bad json", { status: 400 });
  let list = await load(env);
  if (body.delete) {
    const n = list.length;
    list = list.filter((s) => s.title.toLowerCase() !== String(body.delete).toLowerCase());
    await save(env, list);
    return Response.json({ ok: true, removed: n - list.length, count: list.length });
  }
  const title = String(body.title || "").trim().slice(0, 80), text = String(body.text || "").replace(/\r/g, "").trim();
  if (!title || !text) return new Response("need title and text", { status: 400 });
  const i = list.findIndex((s) => s.title.toLowerCase() === title.toLowerCase());
  const item = { title, text, updated: Date.now() };
  if (i >= 0) list[i] = item; else list.push(item);
  await save(env, list);
  return Response.json({ ok: true, replaced: i >= 0, words: words(text), count: list.length });
}

// ---- Script writer: Amazon link + pasted listing text -> teleprompter script (Claude API) ----
// Needs the Worker secret ANTHROPIC_API_KEY (Cloudflare dashboard). About 1-2 cents per script.
const AMAZON_LINK = /https?:\/\/(?:www\.)?(?:amazon\.com|a\.co|amzn\.to|link\.amazon)\/\S+/i;
const SCRIPT_PROMPT = `You write short teleprompter scripts for Jay, who films honest Amazon product review videos (unboxing, setup, a real test) for regular people.

Write ONLY from the product text the user gives you. Never invent specs, features, results or contents of the box. If something is not in the text, leave it out.

Style, copy it exactly:
- Start: "Hi, I am Jay. This is the <short product name>." or "Today I am testing <short product name>."
- Short plain sentences, one idea per line, blank line between beats. Spoken English, no jargon, no hype words, no emojis, no dashes.
- Beats in order: what it is; what is inside the box (only if the text says); setup or how it works, in first person while doing it ("Now I plug it in..."); 2-4 key features in plain words; a test beat with a placeholder for Jay's real result, like "Say your real result here. Tell viewers what worked and anything you did not like."; listing claims Jay can't verify on camera must start with "The listing says"; verdict placeholder "My verdict. Say your real result here."; end with "If you need one, check the link below. Thanks for watching."
- 150 to 260 words. Numbers written as words when spoken naturally.

title: the short product name a viewer would recognise (brand + model + type), max 60 characters.`;

async function writeScript(env, details, link) {
  const ac = new AbortController();
  const timer = setTimeout(() => ac.abort(), 28000);
  try {
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      signal: ac.signal,
      headers: {
        "content-type": "application/json",
        "x-api-key": env.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "anthropic-beta": "server-side-fallback-2026-07-01",
      },
      body: JSON.stringify({
        model: "claude-opus-5-5",
        max_tokens: 4000,
        output_config: {
          effort: "low",
          format: {
            type: "json_schema",
            schema: {
              type: "object",
              properties: { title: { type: "string" }, script: { type: "string" } },
              required: ["title", "script"],
              additionalProperties: false,
            },
          },
        },
        fallbacks: "default",
        system: SCRIPT_PROMPT,
        messages: [{ role: "user", content: `Product link: ${link}\n\nProduct text from the listing:\n${details.slice(0, 12000)}` }],
      }),
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) return { error: `Claude API ${r.status}: ${(j.error && j.error.message) || "error"}`.slice(0, 300) };
    if (j.stop_reason === "refusal") return { error: "Claude declined this one. Try pasting less text." };
    const block = (j.content || []).find((b) => b.type === "text");
    const out = JSON.parse(block ? block.text : "{}");
    const title = String(out.title || "").trim().slice(0, 80), script = String(out.script || "").trim();
    if (!title || !script) return { error: "Got an empty script back. Send it again." };
    return { title, script };
  } catch (e) {
    return { error: e.name === "AbortError" ? "Took too long. Send it again." : "Script failed: " + e.message };
  } finally {
    clearTimeout(timer);
  }
}

// The "New script from Amazon" box on /tele. Body JSON {pin, text}. The PIN is the Worker secret WRITE_PIN;
// after 10 wrong PINs in an hour the box locks, so nobody can guess it and spend Jay's API credit.
const bad = (msg, status) => Response.json({ ok: false, error: msg }, { status });

// Shared PIN check for the page's buttons. Returns an error Response, or null when the PIN is right.
async function pinError(env, pin) {
  if (!env.WRITE_PIN) return bad("Not set up yet: add WRITE_PIN in Cloudflare.", 503);
  const fails = +((await env.TELE.get("pinfail")) || 0);
  if (fails >= 10) return bad("Too many wrong PINs. Try again in an hour.", 429);
  if (String(pin || "") !== env.WRITE_PIN) {
    await env.TELE.put("pinfail", String(fails + 1), { expirationTtl: 3600 });
    return bad("Wrong PIN.", 403);
  }
  return null;
}

// Page buttons "Save to site" / "Delete". Body JSON {pin, title, text} saves (same title = replace),
// {pin, delete: title} removes, {pin, rename: old, title} renames.
async function saveFromPage(req, env) {
  const body = await req.json().catch(() => ({}));
  const err = await pinError(env, body.pin);
  if (err) return err;
  let list = await load(env);
  const find = (t) => list.findIndex((s) => s.title.toLowerCase() === String(t || "").trim().toLowerCase());
  if (body.delete) {
    const i = find(body.delete);
    if (i < 0) return bad("That script is not saved on the site.", 404);
    list.splice(i, 1);
    await save(env, list);
    return Response.json({ ok: true, deleted: true, count: list.length });
  }
  const title = String(body.title || "").trim().slice(0, 80), text = String(body.text || "").replace(/\r/g, "").trim();
  if (!title || !text) return bad("Need a title and some text.", 400);
  if (body.rename) { const o = find(body.rename); if (o >= 0) list.splice(o, 1); }
  const i = find(title);
  const item = { title, text, updated: Date.now() };
  if (i >= 0) list[i] = item; else list.push(item);
  await save(env, list);
  return Response.json({ ok: true, replaced: i >= 0, words: words(text), count: list.length });
}

async function writeFromPage(req, env) {
  if (!env.ANTHROPIC_API_KEY) return bad("Not set up yet: add ANTHROPIC_API_KEY in Cloudflare.", 503);
  const body = await req.json().catch(() => ({}));
  const err = await pinError(env, body.pin);
  if (err) return err;
  const text = String(body.text || "").replace(/\r/g, "");
  const m = text.match(AMAZON_LINK);
  const details = text.replace(AMAZON_LINK, " ").replace(/[ \t]+/g, " ").trim();
  if (details.length < 150) return bad("Paste the product name and the \"About this item\" text too, not just the link.", 400);
  const r = await writeScript(env, details, m ? m[0] : "(none)");
  if (r.error) return bad(r.error, 502);
  const list = await load(env);
  const i = list.findIndex((s) => s.title.toLowerCase() === r.title.toLowerCase());
  const item = { title: r.title, text: r.script, updated: Date.now() };
  if (i >= 0) list[i] = item; else list.push(item);
  await save(env, list);
  return Response.json({ ok: true, title: r.title, script: r.script, words: words(r.script) });
}

function words(t) {
  return (t.match(/\S+/g) || []).length;
}
function escapeHtml(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}
