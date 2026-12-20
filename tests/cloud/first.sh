set -eo pipefail
docker exec ${HOST} cat .dev.vars | docker exec -i ${BROWSER} sh -c 'cp /src/personal.cjs .; node personal.cjs'
