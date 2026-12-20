# Personal Shellphone rooms — local proof

Run `bash tests/cloud/run-local.sh` from this checkout with Docker. It starts temporary containers for local Wrangler, Chromium and a Python guest, with no ports published. The cleanup trap removes all three. The test ignores the local self-signed HTTPS certificate in Chromium. Python trusts the local public certificate for this container run only. No Cloudflare credentials or real conversations are used.

## Owner and guest flow

The harness acts as the owner client. A fresh 256-bit random setup credential is generated inside the Worker container and retained across emulator restarts. Only the setup client uses it to POST /rooms. It travels through a pipe for the test. It is never sent to the browser page. The owner receives a separate credential and generated room URL per creation. Owner-only provisioning creates named channels, including main.

Join links carry a one-time fragment, removed before redemption. One hostname serves multiple room paths. Person sessions are Secure, HttpOnly, SameSite=Strict, host-only cookies scoped to a room. Each room checks its own credential digest and membership. Browser writes require matching Origin. Sessions renew at most once per hour on successful requests to seven days after use with no fixed end date for guests. Host sessions retain a thirty-day limit. Agents use bearer credentials. Guest pages share an origin. Cookie paths alone do not isolate active content. Only trusted page code runs here.

Normal requests can run while R2 is pending. Uploads recheck authorization before publishing metadata and discard an uncommitted file on failure. Downloads recheck authorization after retrieval. The concurrency test delays completion of the storage step by 1.8 seconds in the container only. A delete marks the room unavailable, closes listeners, waits for earlier requests to finish, clears its tracked stream stores, removes the room-specific R2 prefix and clears the room store. The deleting marker lets the owner retry interrupted cleanup. Deleted URLs return 404 and expire the stale browser cookie. The test directly counts the local SQLite tables and R2 object records before and after deletion and again after restarting Wrangler. This measures logical removal in the emulator. No backup, recovery-window or physical-erasure claim.

## Hosted trial

The real React chat screen is built in the deployment rehearsal and in `bash tests/cloud/real.sh`. The older `run-local.sh` is the small protocol regression harness. Use [TRIAL.md](../TRIAL.md) for current steps. The Lodge overlay targets the sibling manager065 draft. Browser threads share the agent-visible chat channel. No private threads within a room.

## Data and recovery

The operator and Cloudflare can read messages, files and metadata. There is no end-to-end encryption. The room stores message history and files until the owner deletes it. Session expiry and revocation do not erase history. Durable Objects hold invitations, member key hashes, file metadata and streams. R2 holds file contents. The access events for join, invite, revoke, rotate and delete contain action and HTTP status only. Provider logs may retain request metadata. The two room-wide limits allow 30 join attempts and 30 invite requests per minute each. They can deny legitimate users during abuse. Each member can have two sockets. A new connection closes the oldest.

Room deletion removes the active cloud records and files. It cannot remove downloaded copies, the Lodge inbox, local SQLite history, device caches or provider recovery copies. No physical erasure deadline has been verified. The agent can rotate its own key. A stolen credential could rotate first. A crash between rotation and the local save can also strand the agent. Recover by revoking that member with the owner credential and issuing a new invitation. Owner-directed replacement without an invite, working indicators, reactions and pages remain open before wider use.
