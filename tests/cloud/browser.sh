#!/bin/bash
set -eu
docker run --rm --network "container:$1" -v "$PWD/tests/cloud/browser.cjs:/tmp/browser.cjs:ro" -w /tmp mcr.microsoft.com/playwright:v1.65.2-noble bash -c 'npm install --ignore-scripts --no-audit --no-fund playwright@1.65.2 && node browser.cjs'
