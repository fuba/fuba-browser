#!/usr/bin/env bash
# Run development commands (npm ci, npm test, npm run build, ...) inside the
# compose `dev` service as the invoking host user. The checkout is bind-mounted,
# so running as root there would leave root-owned files in node_modules/, dist/
# and cli/ that later break host-side npm and tsc.
#
#   scripts/dev.sh npm ci
#   scripts/dev.sh npm test
#   scripts/dev.sh            # interactive shell
set -euo pipefail

uid="${SUDO_UID:-$(id -u)}"
gid="${SUDO_GID:-$(id -g)}"

# Accept only plain non-zero numeric ids: "00", " 0" or "0:0" must not slip
# past the root check, and gid 0 would still grant root-group file access.
if ! [[ $uid =~ ^[1-9][0-9]*$ && $gid =~ ^[1-9][0-9]*$ ]]; then
  echo "scripts/dev.sh: refusing to run as root or with an invalid uid/gid ($uid:$gid); run it as the user who owns the checkout" >&2
  exit 1
fi

cd "$(dirname "$0")/.."

if [ "$#" -eq 0 ]; then
  set -- bash
fi

export HOST_UID="$uid" HOST_GID="$gid"
# --build keeps the image in step with the Dockerfile; layer caching makes it cheap.
exec docker compose --profile dev run --build --quiet-build --rm dev "$@"
