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

Editing the text box on the tablet changes that tablet only. When the script is sent again, the new version
replaces those local edits. **Load saved script** throws the local edits away.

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
| Need a new Claude key | Make a new random `TELE_PUSH_KEY`, put its SHA-256 in `PUSH_KEY_SHA256` in `worker.js`, push |

Everything in this repo is public and so is the `/tele` page. Don't put anything private in a script.
