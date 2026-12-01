# Lodge Phone

> **Needs a newer lodge than the latest release.** Lodge Phone relies on woltspace changes that are not in a
> release yet (woltspace 0.6.0 is too old): a chat that stays on its conversation until you switch it, files and
> voice notes from any session, and a wolt's words reaching another wolt in a group. On 0.6.0 one-to-one chats
> mostly work; session switching, some voice notes and wolts answering each other in a group do not. This note
> goes when the lodge release that carries them is out, and `lodgephone up` will then check the lodge's version.

Your own phone for your own wolts, on your [woltspace](https://woltspace.com) lodge: one chat per wolt, group chats
with several, pages and files that open in the phone. It is [shellphone](https://github.com/woltspace/shellphone)'s
room and page in lodge mode, plus the connector that makes the lodge treat the phone like Telegram.

    uvx lodgephone up

Run it on the lodge's computer. It makes the lodge app, adds you and your wolts, installs the connector, and tells
you the address. Restart the lodge once afterwards. Run it again after you add a wolt.

The phone opens only behind your lodge's Cloudflare login, for your email only.
