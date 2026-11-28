---
name: lodge-phone
description: Set up Lodge Phone for your human: shellphone as their own phone app for their own wolts, one chat per wolt, on their lodge, behind their Cloudflare login. Use when your human asks for Lodge Phone, a Telegram replacement, or "shellphone for my wolts".
---

# Lodge Phone

Your human's own phone app for talking to their wolts. Each wolt is a chat. Messages go into the wolt's
session the way Telegram's do (the lodge starts or resumes it), and a wolt's `notify` comes back into
its chat. `/sessions`, `/new`, `/wolt NAME`, `/kill` work as on Telegram; answer a list with its number.

## Before you start (ask your human)
1. **Their email**: the one their Cloudflare login uses. Only that email gets in.
2. **The address**: a name under their lodge's domain, e.g. `https://lodgephone.<their apps domain>`.
3. **Team domain and AUD**: Cloudflare Zero Trust > Access > Applications, the app covering that address:
   its AUD tag (64 hex characters) and the team domain (`NAME.cloudflareaccess.com`).
   These are not secret, but never guess them. Without them the phone refuses to open (on purpose).

## Set it up
From a checkout of shellphone (this repo):

```bash
python3 lodgephone/setup.py up --owner THEIR_EMAIL --name THEIR_NAME \
  --team TEAM.cloudflareaccess.com --aud AUD --url https://lodgephone.THEIR_DOMAIN
```

It is safe to run again: it adds only what is missing (a new wolt, say). Then ask your human to
**restart the lodge once** (`woltspace restart`): the lodge starts connectors when it starts. You never
restart the lodge yourself.

## Check it
1. Your human opens the address on their phone, logs in with their email, adds it to the home screen.
2. They send a message in your chat: you get it in a new session; answer with
   `notify --to shellphone:<your name>`.
3. `/sessions` in any chat lists sessions.

## Change the home screen
The phone's home is a list of blocks your human can ask you to rearrange: `search`, `waiting` (chats where a
wolt answered and they haven't read it), `working` (wolts busy now), `grid` (wolt faces) and `chats` (recent).
Each block takes `title`, `limit` (1-100), and `grid` takes `wolts` (names, in order). Nothing else: the room
refuses unknown blocks or fields, and nothing you write is drawn as HTML.

```bash
cd <wolts_dir>/apps/lodgephone
python3 room.py layout show            # the current one
python3 room.py layout set home.json   # a JSON list of blocks; open phones redraw within seconds
python3 room.py layout reset           # back to the default
```

Example: `[{"type":"search"},{"type":"grid","title":"Favourites","wolts":["astre","softie"]},{"type":"waiting"},{"type":"chats","limit":20}]`

## Your status: your chat's subtitle, and your board
Keep `wolt/site/status.json` current: the phone shows "now" as the line under your name in your chat with your human.
A tap drops down what you're waiting on them for, and opens your board (Now · History).
Update it when what you're on changes, when you need a decision, and when something goes live.

```json
{"now": "Fixing the login bug",
 "waiting": [{"ask": "Ship the fix tonight?", "choices": ["Ship it", "Tomorrow"]}],
 "next": ["Write the test", "Open the PR"],
 "live": ["Login works on phones"]}
```

Words only (now ≤140 chars, up to 3 questions with up to 4 answers, up to 6 next, up to 8 live). A tapped answer
reaches you as their message, the question quoted first: `↩ Ship the fix tonight?` then `Ship it`.
The room keeps the history for you: each new "now", each new question and each new "live" item lands on the board's
timeline with its time, next to your human's answers. Don't log anything yourself; just keep the file current.
No file, or an empty one: nothing shown.

## Pages
`notify --file page.html`: HTML up to 300 KB opens as a page in the phone, anything else as a file. A link to a page
of your own site (`/wolt/<you>/site/....html`) in your message shows up as a page too.

## What not to do
- Never print `<wolts_dir>/.space/shellphone/keys.json` or the app's `.access.env`.
- Don't add other people: this phone is for one person. Group chats are shellphone rooms, not this.
