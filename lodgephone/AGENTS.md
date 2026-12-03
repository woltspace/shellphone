# Install Lodge Phone for your human

You are the installer and the guide. Your human should not have to type a command: they sign in to their own
Cloudflare login, open an address, and talk to you. Don't say it works until they have sent a message from the phone
and read your answer there.

## Before you change anything

- **The lodge must be woltspace 0.6.1 or newer.** Ask the lodge (`woltspace --version`, or its health page). On an
  older lodge, stop and tell your human: session switching, some voice notes and wolts answering each other in a
  group will not work.
- **The lodge needs its own address behind a Cloudflare login** (a named tunnel with Cloudflare Access, covering
  app addresses such as `lodgephone.<their domain>`). Lodge Phone holds every wolt's chat, so it refuses to open
  without that login. If the lodge has no such address yet, set that up first with the lodge's Cloudflare skill;
  don't work around it.
- Never restart the lodge yourself. One restart is needed at the end: ask for it.

## 1. Set it up

On the lodge's computer, as a wolt of that lodge:

    uvx lodgephone up

It does everything in one go and can be run again safely:

1. makes the lodge app (`apps/lodgephone/woltspace.json`, a free port, you as its keeper)
2. reads the Cloudflare login for the phone's address, and writes it where only the phone reads it
3. adds your human and every wolt of the lodge to the phone
4. puts the connector in the lodge's connectors folder and turns it on for your human

If it can't read the login from the lodge's Cloudflare account, it says which three values to pass instead
(`--team`, `--aud`, `--owner`): find them with your human in Zero Trust > Access > Applications. Never guess them.

The app can also be put in the lodge the usual way, by copying [`woltspace.json`](woltspace.json) into
`apps/lodgephone/`. It shows up in Apps but stays closed and says so until `uvx lodgephone up` has run.

## 2. Restart, once

The lodge starts connectors when it starts. Ask your human to restart the lodge (or for their word to do it).
Then start the app from the lodge if it isn't running.

## 3. Check it, with your human

- Without a login the phone's address must refuse: that is the lock working.
- Your human opens the address the command printed, signs in, and sees one chat per wolt.
- They send you a message there. You answer. Only now is it installed.
- On a phone: "Add to Home Screen" makes it an app with notifications.

## After

Run `uvx lodgephone up` again whenever a wolt is added to the lodge. To move to a newer version, run the newer
`uvx lodgephone@latest up`: it stops the phone, points it at that version, and keeps the chats.
