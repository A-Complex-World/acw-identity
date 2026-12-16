#!/usr/bin/env bash
# Launch only the local simulator. Never import shell commands from .env.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
url=http://127.0.0.1:8000
password_file=.local/operator-password
runtime=auto
case "${1:-}" in
  "") ;;
  --python) runtime=python ;;
  --docker|--stop) runtime=docker ;;
  *) echo 'Usage: bash Start.command [--python | --docker | --stop]' >&2; exit 2 ;;
esac
fail() { printf '%s\n' "$*" >&2; exit 1; }

# Refuse to create a container on an accidentally selected remote host.
docker_local() (
  unset DOCKER_CONTEXT
  docker --host "$socket" compose -f compose.yaml -p acw-identity-local "$@"
)
has_docker() {
  command -v docker >/dev/null 2>&1 || return 1
  socket="${DOCKER_HOST:-}"
  if [[ -z "$socket" || -n "${DOCKER_CONTEXT:-}" ]]; then
    socket=$(docker context inspect --format '{{.Endpoints.docker.Host}}' 2>/dev/null) || return 1
  fi
  [[ "$socket" == unix:///* ]] || return 1
  docker_local version >/dev/null 2>&1 && (unset DOCKER_CONTEXT; docker --host "$socket" info >/dev/null 2>&1)
}

show_login() {
  printf '\nACW Identity · simulator only\n%s\n' "$url"
  printf 'Private login file: %s/%s\n' "$PWD" "$password_file"
  if [[ -t 1 ]]; then printf 'Operator password: %s\n' "$password"; fi
  if [[ "${ACW_NO_OPEN:-}" != 1 ]]; then
    if [[ "$(uname)" == Darwin ]]; then
      open "$url" >/dev/null 2>&1 || true
    elif command -v xdg-open >/dev/null 2>&1; then
      xdg-open "$url" >/dev/null 2>&1 || true
    fi
  fi
}

unset ACW_ADMIN_PASSWORD ACW_WEBHOOK_URL ACW_WEBHOOK_SECRET ACW_OPENSANCTIONS_TEST_KEY
export COMPOSE_DISABLE_ENV_FILE=1
if [[ "$runtime" == auto && -f .local/runtime ]]; then runtime=$(cat .local/runtime); fi
if [[ "$runtime" == auto ]]; then
  if has_docker; then runtime=docker; else runtime=python; fi
fi
if [[ "$runtime" == docker ]]; then
  has_docker || fail 'Start Docker Desktop or a local Docker Engine with Compose v2. See DEPLOY.md.'
  if [[ "${1:-}" == --stop ]]; then
    ACW_ADMIN_PASSWORD=unused docker_local stop
    exit 0
  fi
elif [[ "$runtime" == python ]]; then
  py=
  for candidate in python3.12 python3.13 python3.14 python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; sys.exit(sys.version_info < (3,12))' 2>/dev/null; then
      py=$candidate; break
    fi
  done
  [[ -n "$py" ]] || fail 'Start Docker Desktop with Compose v2, or install Python 3.12+ with venv and pip. See DEPLOY.md.'
  "$py" -c 'import socket; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(("127.0.0.1",8000))' \
    || fail 'Port 8000 is occupied. Check whether ACW Identity is already running.'
else
  fail 'Unexpected local runtime. Launch with --python or --docker.'
fi

[[ ! -L .local && ! -L "$password_file" ]] || fail 'Refusing a symbolic link in the private settings path.'
mkdir -p .local
chmod 700 .local
if [[ ! -e "$password_file" ]]; then
  password=$(od -An -N32 -tx1 /dev/urandom | tr -d '[:space:]')
  [[ ${#password} == 64 ]] || fail 'Failed to generate a private password.'
  (set -o noclobber; printf '%s\n' "$password" > "$password_file")
fi
chmod 600 "$password_file"
password=$(cat "$password_file")
[[ "$password" =~ ^[0-9a-f]{64}$ ]] || fail 'Invalid local password file. See DEPLOY.md.'

if [[ "$runtime" == docker ]]; then
  ACW_ADMIN_PASSWORD="$password" docker_local up -d --build --wait
  printf '%s\n' docker > .local/runtime
  show_login
  echo 'To stop the container, run bash Start.command --stop from this folder.'
else
  if [[ ! -x .local/venv/bin/python ]]; then "$py" -m venv .local/venv; fi
  py=.local/venv/bin/python
  "$py" -m pip install --disable-pip-version-check -q -r requirements.txt
  export ACW_BASE_URL="$url" ACW_DATA_DIR="$PWD/data" ACW_PROVIDER=simulator
  # The foreground process receives terminal interrupts directly.
  (
    for attempt in {1..60}; do
      sleep 0.5
      kill -0 "$$" 2>/dev/null || exit 1
      if "$py" -c 'from http.client import HTTPConnection
c=HTTPConnection("127.0.0.1",8000,timeout=1)
c.request("GET","/healthz")
raise SystemExit(c.getresponse().status!=200)' 2>/dev/null; then
        printf '%s\n' python > .local/runtime
        show_login
        printf 'Leave this window open. Press Control-C to stop the server.\n'
        exit 0
      fi
    done
    echo 'Readiness check timed out. Check the server output.'
  ) &
  export ACW_ADMIN_PASSWORD="$password"
  exec "$py" -m uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log --no-proxy-headers
fi
