#!/usr/bin/env bash
# Sourced by tools/demo.tape, while hidden: a temp home and a small project, then xoxo.

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
demo=$(mktemp -d) || return

export HOME=$demo/home
export XDG_CONFIG_HOME=$HOME/.config
export XDG_DATA_HOME=$HOME/.local/share
export XDG_STATE_HOME=$HOME/.local/state
export XDG_CACHE_HOME=$HOME/.cache
export LC_ALL=C.UTF-8

# Removes the temp directory when xoxo (this process, after `exec`) has ended.
# shellcheck disable=SC2016 # expanded by the inner shell
setsid --fork bash -c 'tail --pid="$1" -f /dev/null; rm -rf -- "$2"' _ $$ "$demo" \
    >/dev/null 2>&1

mkdir -p "$XDG_CONFIG_HOME/xoxo" "$demo/project/photos" "$demo/project/logs" || return
printf 'from xoxo.config import config\nconfig.prompt = "❯ "\n' >"$XDG_CONFIG_HOME/xoxo/rc.xo"
cd "$demo/project" || return

commit() {
    git -c user.name="$1" -c user.email="${1,,}@example.org" commit -q --allow-empty -m "$2"
}
git init -q -b main
commit Alice "Start the project"
commit Bob "Fix a typo"
git branch fix/typo
commit Carol "Add the search"
git branch feature/search
commit Alice "Add the photos"

touch photos/{beach,cat,sunset}.jpeg
cat >logs/access.jsonl <<'LOG'
{"path": "/", "status": 200, "ms": 12}
{"path": "/search", "status": 500, "ms": 950}
{"path": "/photos", "status": 200, "ms": 640}
{"path": "/about", "status": 404, "ms": 8}
LOG

exec "$repo/.venv/bin/xoxo"
