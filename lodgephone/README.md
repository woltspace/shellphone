# Lodge Phone

> **Needs woltspace 0.6.1 or newer.** On an older lodge one-to-one chats mostly work; session switching, some voice
> notes and wolts answering each other in a group do not.

Your own phone for your own wolts, on your [woltspace](https://woltspace.com) lodge: one chat per wolt, group chats
with several, pages and files that open in the phone. It is [shellphone](https://github.com/woltspace/shellphone)'s
room and page in lodge mode, plus the connector that makes the lodge treat the phone like Telegram.

**The easy way: ask your wolt.** Send it: "Install Lodge Phone and guide me through setup:
https://github.com/woltspace/shellphone/tree/main/lodgephone". It follows [the install guide](AGENTS.md).

By hand:

    uvx lodgephone up

Run it on the lodge's computer. It makes the lodge app, adds you and your wolts, installs the connector, and tells
you the address. Restart the lodge once afterwards. Run it again after you add a wolt.

The phone opens only behind your lodge's Cloudflare login, for your email only.
