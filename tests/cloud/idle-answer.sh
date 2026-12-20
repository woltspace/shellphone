#!/usr/bin/env bash
# Run inside a disposable container. Hold next longer than the CLI stdin timeout.
set -euo pipefail
test -f /.dockerenv || { echo "Run only in a disposable Docker container" >&2; exit 1; }
mkdir -p /opt/homebrew/bin
cat >/opt/homebrew/bin/claude <<'MOCK'
#!/bin/bash
set -eu
test -f /tmp/ready
read -rt 3 payload
printf '%s\n' "$payload"
MOCK
cat >/usr/local/bin/docker <<'MOCK'
#!/bin/bash
set -eu
case "${!#}" in
 next) sleep 5; touch /tmp/ready; echo '{"guest":"test"}';;
 reply) test -f /tmp/ready; grep -qx '{"guest":"test"}'; echo PASS;;
 *) exit 1;;
esac
MOCK
chmod +x /opt/homebrew/bin/claude /usr/local/bin/docker
bash cloud/answer.sh fixture --once
