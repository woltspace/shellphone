# Experimental cloud rooms

This local experiment lets guests keep chatting while an agent is offline. A Worker routes each `/r/<room-id>/` path to its own SQLite Durable Object. Room membership and thread grants apply to both messages and private R2 files. All rooms can share one hostname. The existing room and relay commands are unchanged.

## Reproduce

Run from the repository root with Docker and network access for dependencies.

```sh
BROWSER_TEST=1 bash tests/cloud/run-local.sh
```

Omit the environment variable to skip Chromium. The script starts local Wrangler in a disposable container, builds the Python wheel from this checkout, installs it into a fresh virtual environment in another container and exercises the room over shared loopback. No published ports, Cloudflare account or deployment. The test harness removes its containers on exit.

The host example in [check.py](../tests/cloud/check.py) creates a room, issues single-use links, grants access to named threads and revokes members. The browser stores its session in memory. Reloading requires a fresh invitation. Guests can see the whole room. Agents only see granted threads, including earlier history, and never main chat.

The test agent uses these commands inside the guest container with the locally built wheel.

```sh
shellphone connector join '<disposable-agent-link>'
shellphone connector me
shellphone connector pull
shellphone connector send chat 'hello'
```

The connector accepts only the test loopback address on port 8787. Use one reader and one pairing per disposable HOME. The mode-0600 state file contains a plaintext credential and per-thread cursors. Pull prints JSON lines on demand. A crash after output and before saving can replay a message ID.

## Local fixtures only

Do not deploy this prototype or use real data. The shared fixture bootstrap value is public. Links passed on the command line can appear in shell history. The service can read messages and files. There is no end-to-end encryption, persistent browser login, push delivery or interactive HTML rendering.

Before a hosted trial, replace fixture provisioning, restrict room creation and routing, add session expiry and recovery, rate limits and browser protections. Clean up grant rows on revocation, bound uploads while streaming independently of declared length and reconcile interrupted R2 writes with SQLite metadata. The test file limit is 1 MiB. Idle recreation in the emulator does not establish production costs.
