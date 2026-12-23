# Teleprompter: jaysmarti.com/tele

A teleprompter for filming. Scripts are sent from Telegram (or by Claude), and the tablet reads them at
**https://jaysmarti.com/tele**. Set up 2026-12-17.

## Filming (on the tablet)

1. Open **jaysmarti.com/tele** in Chrome. Once: ⋮ → **Add to Home screen**.
2. Pick the video in the **Video** menu (it shows when there are 2+ scripts). Reload the page to get new scripts.
3. Press **▶ Start**. It goes full screen, counts 3-2-1 and scrolls. Read at the red line.
4. While filming:
   - **Tap** the screen: pause / play. **Swipe**: move back or forward.
   - Bottom buttons: **Slower / Faster**, **A− / A+** (text size), **Top**, **Edit**. They fade out while it scrolls.
   - A Bluetooth keyboard or page-turner works: Space = pause, arrows = scroll / speed, Esc = back to edit.
   - **Mirror** flips the text, for teleprompter glass.
   - The screen stays on while it runs. Speed, size and mirror are remembered on each device.
5. A blank line in a script is a natural place to pause and restart a take.

### Camera setup (DJI Osmo Action 6 + Galaxy Tab A 10.1, SM-T510)

![Setup](img/tele-setup.png)

- Tablet **landscape** in a tripod tablet clamp. Action 6 mounted **on the top edge, lens centered** over the screen.
- On /tele tick **Line at top** (reading line right under the lens) and **Narrow** (eyes don't sweep sideways).
- **Follow my voice**: tick it and the tablet listens through its own microphone, greys out what you've read, shows the next word in yellow and moves the text with you. Pause or ad-lib and it waits; drag or use Back on the remote to jump, and it carries on from there. Needs internet (Google's speech recognition in Chrome) and a one-time **Allow microphone** prompt. The camera records its own sound, so the tablet mic being busy doesn't matter. If Android plays a beep when listening starts, turn the tablet's media/system sounds down.
  Mirror stays **off**; it's only for a glass teleprompter rig.
- Stand/sit **3–4 ft** away, waist-up. Use the camera's narrowest field of view, not ultra-wide.
- Tablet brightness high, big text, slow speed. Start recording on the camera, then drive the prompter from the phone remote.
- **Holder you can build** (fits the Tab A + Action 6, cut list included):

  ![Holder](img/tele-holder.png)

- If your eyes still look off on camera: a glass teleprompter rig for 10" tablets, with Mirror on.

Editing the text box on the tablet changes that tablet only. When the script is sent again, the new version
replaces those local edits. **Load saved script** throws the local edits away.

## Phone remote: jaysmarti.com/tele/remote

Control the tablet from your phone while filming (both need internet).

1. On the tablet, open **jaysmarti.com/tele**. Under Start it shows **"Phone remote: … enter code 123456"**.
   The code belongs to that tablet and never changes.
2. On the phone, open **jaysmarti.com/tele/remote**, type the code, tap **Connect**. The phone remembers it.
   The tablet then shows "phone connected ✅", and the phone shows "Tablet connected" plus the script title.
3. Phone buttons: big **START / PAUSE / PLAY**, **Back / Top / Skip**, **Slower / Faster** (current speed in the
   middle), **A− / A+** text, **Edit** (back to the text screen). The menu at the top switches scripts. The green
   bar shows how far through the script you are. The phone vibrates on each tap and its screen stays on.
4. Started from the phone, the tablet doesn't go full screen (browsers only allow that from a tap on the tablet).
   For full screen, tap Start on the tablet once and control the rest from the phone.

"change code" (top right on the phone) pairs it with a different tablet.

## Adding scripts

### Jay: Telegram bot @Jay_Teleprompter_bot

One message = one script. First line = title, then a new line, then the script:

```
Router sled review
This router sled saved me four hundred dollars.

Here's how I built it.
```

| Send | Does |
|---|---|
| Title + script | Adds it. **Same title again replaces it.** |
| `+ more text` | Adds to the end of the most recent script (for long ones Telegram splits) |
| `/list` | All scripts, with word counts |
| `/delete Title` or `/delete 2` | Removes one |
| `/clear` | Removes all |
| Amazon link + the product's "About this item" text (one message) | **Writes the script for you** (Claude API, `claude-opus-5-5`, effort low, about 1-2 cents) and adds it, titled with the product name. Link alone is refused: the Worker never opens Amazon pages, it writes only from the pasted text, so it can't invent specs. Needs the Worker secret `ANTHROPIC_API_KEY` |

**Page buttons (Jay doesn't use Telegram, 2026-12-23):** next to the Video menu only **🗑 Delete** (`POST /tele/save` `{pin, delete}`); scripts are added with the Amazon-link writer. Jay removed ＋ New / 💾 Save to site the same day ("we already adding with script"); `/tele/save` still accepts `{pin,title,text}` if they're ever wanted back. Same `WRITE_PIN`, asked once per device. Edits typed on a device stay on that device.

**PC one-click:** the Chrome extension `clips_channel\page_saver_ext` → **🎬 Make teleprompter script** on an Amazon product page Jay has open (reads title, "About this item", description; posts to `/tele/write`).

**Without Telegram:** on jaysmarti.com/tele open **✍️ New script from an Amazon link**, paste the link + product text, enter the PIN, tap **Write script**. It calls `POST /tele/write`, saves the script with the others and selects it. The PIN is the Worker secret `WRITE_PIN` (Jay picks it; remembered per device); 10 wrong PINs lock the box for an hour so strangers can't spend the API credit.

Writer notes: style rules live in `SCRIPT_PROMPT` in `worker.js` (copied from Jay's VacGenie / hearing-aid scripts: "Hi, I am Jay...", "The listing says...", "Say your real result here" placeholders, ends "check the link below"). It runs in `ctx.waitUntil` after Telegram gets its reply, with a 28 s timeout. Once the Amazon Creators API is approved (`clips_channel\amazon_product.py`, needs 10 sales in 30 days), a link alone could fetch the listing text.

The bot answers only Jay's Telegram account (claimed 2026-12-17). It says nothing to anyone else.

### Claude: `tele_push.py` (on Jay's PC)

Telegram never delivers a bot's own messages back to it, so Claude can't "message the bot". It writes straight
to the same storage instead:

```
cd C:\Users\javlo\repo\jismart.github.io
python tele_push.py "Walnut coffee table" script.txt     # add or replace (use - to read stdin)
python tele_push.py --list
python tele_push.py --delete "Walnut coffee table"
```

Scripts appear instantly and show in the bot's `/list`. Strip section labels like `[1 INTRO]` before sending.
Jay's own scripts in his own words go on as written; don't rewrite them.

### Fallback: `tele.txt`

Shown together with the stored scripts (a stored script with the same title wins). It only holds the
"No scripts yet" message, which hides itself once a real script exists. Lines starting with `## ` begin a
new script. Changes need a push (~2 min).

## How it works

```
Telegram ──webhook──▶ jaysmarti.com/tele/hook ─┐
tele_push.py ──────▶ jaysmarti.com/tele/push ─┼─▶ Cloudflare KV "tele" (key "scripts", JSON list)
tablet ◀───────────  jaysmarti.com/tele/scripts ◀┘   + tele.txt (fallback)
```

| Piece | Where |
|---|---|
| Page | `tele.html` (served as `/tele`, noindex) |
| Phone remote | `tele-remote.html` (served as `/tele/remote`). Phone and tablet both open a WebSocket to `/tele/ws?room=<code>`; the `TeleRoom` Durable Object (binding `ROOMS`, SQLite-backed, free plan) passes commands to the tablet and the tablet's state back. Needs the account's workers.dev subdomain to exist (created 2026-12-17) |
| Bot + API | `worker.js`. Runs only for `/tele/*` (`run_worker_first` in `wrangler.jsonc`); every other URL is served straight from the static files |
| Storage | Cloudflare KV namespace `tele`, bound as `TELE`. Keys: `scripts`, `owner` (Jay's Telegram id) |
| Bot token | Worker secret `TELEGRAM_TOKEN`, set in the Cloudflare dashboard (Workers → jaysmarti-github-io → Settings → Variables and Secrets). Never in the repo |
| Claude's key | `TELE_PUSH_KEY` user env var on Jay's PC. Only its SHA-256 is in `worker.js`. Never print it |
| Webhook check | Telegram sends a secret header derived from the token; other callers get 403 |

Free on Cloudflare's free plan. Nothing runs on the PC.

## Fixing things

| Problem | Fix |
|---|---|
| Bot doesn't answer at all | Open **jaysmarti.com/tele/setup** once. It re-connects the webhook (safe to repeat) |
| Bot ignores messages before it was claimed | Expected: until claimed it answers nobody. Setup shows a code; send `/start <code>` |
| New bot token (after `/revoke` in @BotFather) | Put the new token in the `TELEGRAM_TOKEN` secret, then open `/tele/setup` |
| Page shows "No scripts yet" | Storage is empty. Send a script (title + text in ONE message), then reload |
| `+ text` says "No script to add to yet" | Create a script first; `+` only appends |
| Script not on the tablet | Reload the page. Check `/list` in the bot or `python tele_push.py --list` |
| Phone says "Waiting for the tablet…" | Open or reload jaysmarti.com/tele on the tablet and check the code matches |
| Page opens but no script loads and **Start does nothing** | JavaScript is off in that browser. Chrome: **⋮ → Settings → Site settings → JavaScript → Allowed**, reload. The page says so in red when its code didn't start, and the grey line at the bottom shows which browser opened it (open links from Telegram in Chrome, not its built-in browser) |
| Phone remote buttons do nothing | Both devices online? Reload both pages; they reconnect on their own within ~2 s |
| Build fails with "You need a workers.dev subdomain" | Open Workers & Pages in the Cloudflare dashboard once, then redeploy |
| Need a new Claude key | Make a new random `TELE_PUSH_KEY`, put its SHA-256 in `PUSH_KEY_SHA256` in `worker.js`, push |

Everything in this repo is public and so is the `/tele` page. Don't put anything private in a script.
