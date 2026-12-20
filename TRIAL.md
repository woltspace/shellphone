# First hosted Shellphone trial

Work in the repository root. Build and test in disposable containers. The optional text listener runs Claude CLI on the Mac host. Keep the old relay, rooms and histories untouched. This first trial uses the Worker’s own workers.dev address and no tunnel.

## Local checks

- `bash cloud/deploy.sh --dry-run` builds the real page and bundles the Worker, starts local Wrangler, creates a disposable room, pairs an agent and checks link generation. It needs Docker and package downloads. No cloud login.
- `bash tests/cloud/real.sh` requires the sibling manager065 snapshot. It exercises the real UI, shared chat stream, reply threads, file bytes, offline catch-up, live rotation, inbox replay, basic access boundaries and manager backend. The inbox adapter runs the real CLI and store with fixture sessions. No language model runs in the test.
- The browser and agent use the chat channel. Every reply thread in that channel has the same permissions. File cap is 1 MiB per attachment. The guest wheel was installed from this draft in a clean virtual environment. No release to PyPI.

## Lodge wiring

Apply cloud/lodge/overlay.py from the root of a disposable manager065 copy, then build its lodge frontend. Use a private data volume at SHELLPHONE_HOSTED_HOME for both the phone connector and cloud/lodge/listeners.py. Set SHELLPHONE_TARGET_SESSION to a verified live, dedicated test session in both processes. The manager auto-pairs newly created rooms when this is set. Run listeners.py in a connector container with the draft wheel, woltspace CLI, WOLTSPACE_API, WOLTSPACE_INBOX_TOKEN and the session's permission to receive guest mail. It starts one outbound listener per paired room. Do not share rooms across unrelated guest audiences in one session. The target must be able to run the installed shellphone reply command and access its agent state at the same path. Keep setup and owner credentials inaccessible to the guest agent. The supervisor and the manager have been checked separately. A real model and shared reply path remain to be verified.

## Live gate

Obtain deployment approval first. Use 2FA, a hardware key and a short-lived API token scoped to one account. Start with Account Workers Scripts Edit and Workers R2 Storage Edit. Cloudflare lists [Workers Scripts Write for subdomain lookup](https://developers.cloudflare.com/api/resources/workers/subresources/subdomains/methods/get/) and [Workers R2 Storage Write for bucket creation](https://developers.cloudflare.com/api/resources/r2/subresources/buckets/methods/create/). No DNS changes. Verify account selection, workers.dev availability and R2 activation with a read-only preflight before live use. Account discovery may require additional permissions. Check that shellphone-personal-trial is unused for both Worker and bucket before first deployment.

In a private terminal with CLOUDFLARE_API_TOKEN already set, run `bash cloud/deploy.sh --live`. Do not paste the token or output links into a shared chat. It builds in Docker before handing the token to Wrangler, creates the bucket, deploys, sets SETUP_SECRET, checks readiness and creates one room. Missing origin or failed readiness stops provisioning. Its two links are single-use host and guest invitations. The host browser can invite people. The administrative owner key stays on disk. The local .hosted/ folder is gitignored, mode 0700 on creation, with private setup, owner and agent files written mode 0600. Do not bundle it or mount the whole folder in a guest session. Preserve it privately if deployment only partially succeeds.

## Acceptance and teardown

1. Confirm a real wolt receives a guest post exactly once and answers in the same thread. Check a fresh handset, second thread, upload and reconnect after Lodge downtime.
2. Check revocation, deletion, idle requests, bill and that no Mac room port is published.
3. Stop the trial listeners. With explicit deletion approval, delete the trial rooms using each owner key and verify their files are gone. Verify the account and names before running `wrangler delete --name shellphone-personal-trial` and `wrangler r2 bucket delete shellphone-personal-trial` in the isolated deployment environment. Only after verification remove the private .hosted directory and trial copies, and revoke the token. Never remove the old room databases.

## Guest access and work before wider use

Guests keep access while active. Seven days idle expires access. Hosts retain their 30-day cap. People shows guest IDs, first joined and approximate last activity. Remove ends access and closes sockets. Block additionally denies new guest invitations while a separate room-specific browser marker remains. The marker lasts a year from the last join and cannot authorize a read or post. Unblock still requires a fresh invitation. Clearing cookies or changing browsers bypasses recognition. No verified personal identity yet.

Before wider use, decide how to verify returning guests across devices, then bind blocks to that identity. Add an owner-only sign-everyone-out control and an owner-visible timestamped access history for invitations, joins, removal, blocks and key rotation. Verify the Lodge overlay in the live target version.

## Read-only account check

From this directory run `bash cloud/deploy.sh --check` in a private terminal with CLOUDFLARE_API_TOKEN exported. Optionally export CLOUDFLARE_ACCOUNT_ID to explicitly select the intended account. The script does not source the Lodge environment. It runs Wrangler whoami, selects the account, checks the workers.dev subdomain, lists Workers and R2 buckets and refuses a name collision. It never tests writes. It leaves the local .hosted folder untouched. Live provisioning repeats this check and pins the selected account. If provisioning partially succeeded, stop and inspect existing resources before retrying. A matching name now blocks redeployment. The fixture tests use simulated responses and an injected CLI runner.

## Integrated rehearsal

Set unique exported HOST, BROWSER and AGENT container names and run tests/cloud/lodge-build.sh, tests/cloud/build-agent.sh and tests/cloud/wiring.sh with bash from the repository root. Stop the three temporary containers when finished. The phone GET state and the answering wolt are fixtures. The browser uses the compiled Lodge UI and its real POST route.

Use separate mounts. The manager has a private SHELLPHONE_HOSTED_HOME and a separate SHELLPHONE_AGENT_HOME for new pairings. Mount only the latter as the listener’s SHELLPHONE_HOSTED_HOME. Do not give the listener or answering session the private parent volume. Earlier single-directory instructions apply only to disposable fixtures. Rooms provisioned before setting the split paths require explicit pairing into the separate volume.

Join attempts consume the room-wide budget before invite validation, so someone with the URL can temporarily exhaust it. Keep blocked browser markers until a retention policy is chosen. Pruning unblocked guest IDs after seven days would break same-browser identity on rejoin.

## Owner-only text trial

Use a private Mac terminal in the repository root. Run `bash cloud/trial.sh --check` and enter the short-lived scoped token at the hidden prompt. Only after a clean result, the deployment decision and review, `bash cloud/trial.sh --live` repeats the checks, deploys and starts the listener. If provisioning succeeded but the listener stopped, use `bash cloud/trial.sh --listen` instead of redeploying. Stop with Ctrl-C. Listener container lifetime is one hour. It mounts only the trial agent directory. Leave the shell open. Do not post the terminal output or invite links in chat.

For this one-person trial use the guest link. The first guest to send a message is pinned. A dedicated Claude CLI with a fixed trial prompt receives a single message without tools, MCP, earlier context or model session persistence. This is a separate text adapter, not the regular Lodge model session. No files are sent to the model. A failed post may need manual reconciliation of a pending receipt. The model provider receives guest text. Use only synthetic data. Never give this trial link to another person.

The listener expects Claude CLI at `/opt/homebrew/bin/claude`. Stopping it leaves the hosted room, browser sessions and stored data in place. Protect the agent folder and the separate owner credentials.

To check delayed delivery without credentials or a running model, run this from the repository root. The fixture installs mock executables inside the disposable container.

```sh
docker run --rm --network none -v "$PWD/cloud:/trial/cloud:ro" -v "$PWD/tests/cloud:/trial/tests/cloud:ro" -w /trial python:3.13-slim bash tests/cloud/idle-answer.sh
```

## Automated scans and optional access controls

Assume bots can find the public hostname. A long room URL helps prevent guessing, but anyone who learns it can send requests. Without an outer login, the public page, request parsing, routing and some credential checks run before Shellphone establishes membership. A bot does not need to join a room to reach that code. Membership checks protect chat and files in normal operation. They cannot rule out a bug in code that runs before authentication.

[Cloudflare DDoS protection](https://developers.cloudflare.com/ddos-protection/about/) helps with floods. A scanner can send very few requests. The Worker limits join and invite attempts separately to 30 per minute per room after initial request checks. Those limits do not cover every endpoint, and one client can exhaust the shared allowance.

For a private room, consider [Cloudflare Access on the production workers.dev hostname](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/). Require approved people to sign in before requests reach the Worker. Keep Shellphone membership checks and single-use invites. Cover every public hostname serving the same app, including previews, or disable unused routes.

The current trial listener sends only Shellphone credentials. Before enabling Access, add a [Service Auth policy and service token](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/) for unattended clients. Provide the additional credentials only to the intended origin, including on WebSocket connections. Keep them out of browser bundles, links and logs.

Verify in a disposable deployment that signed-out requests stop at Access, approved browsers can join, and agents can reconnect, catch up and reply. Check provisioning and management clients too. Keep dependencies updated and monitor unexpected traffic and error spikes even behind Access.
