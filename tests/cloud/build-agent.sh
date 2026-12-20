set -eu
guest=${AGENT}
docker run --rm -d --name "$guest" --network container:${HOST} -v "$PWD/tests/cloud:/src:ro" -e SSL_CERT_FILE=/tmp/local.pem -w /tmp/test python:3.13-slim sleep 3600
docker exec ${HOST} sh -c 'openssl s_client -connect 127.0.0.1:8787 </dev/null 2>/dev/null|openssl x509' |docker exec -i "$guest" sh -c 'cat >/tmp/local.pem'
COPYFILE_DISABLE=1 tar -cf - pyproject.toml shellphone/*.py shellphone/README.md room.py connector.py dist sw.js manifest.webmanifest icon-180.png icon-512.png room-icon.png LICENSE | docker exec -i "$guest" bash /src/install.sh
