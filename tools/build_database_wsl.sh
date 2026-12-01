#!/usr/bin/env bash
# Build the production catalog database with a SQLite version the Android importer supports.
#
# tools/build_catalog.py refuses to write app/src/main/assets/database/guide-v29.db from a
# SQLite newer than 3.45.1, and Windows Python here ships 3.50.4. This wrapper runs the same
# build inside WSL, where the system SQLite is older, so the pin is satisfied instead of
# relaxed. Nothing outside build output is written.
#
# Usage:
#   tools/build_database_wsl.sh                       # rebuild the production database
#   tools/build_database_wsl.sh --output /tmp/x.db    # probe build, repo untouched
#   FARMWSL_DISTRO=Ubuntu-24.04 tools/build_database_wsl.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="tools/build_database_wsl.sh"

if ! grep -qi microsoft /proc/version 2>/dev/null; then
    if ! command -v wsl >/dev/null 2>&1; then
        echo "error: this build needs Linux: the 3.45.1 SQLite pin cannot be met on Windows." >&2
        echo "       install WSL (Ubuntu) and rerun inside it." >&2
        exit 1
    fi
    distro="${FARMWSL_DISTRO:-Ubuntu-22.04}"
    # /d/DlyaSvoih_Source -> /mnt/d/DlyaSvoih_Source
    if [[ "$ROOT" =~ ^/([A-Za-z])/(.*)$ ]]; then
        wsl_root="/mnt/$(printf '%s' "${BASH_REMATCH[1]}" | tr 'A-Z' 'a-z')/${BASH_REMATCH[2]}"
    else
        echo "error: cannot map $ROOT into WSL." >&2
        exit 1
    fi
    quoted=()
    for arg in "$@"; do quoted+=("$(printf '%q' "$arg")"); done
    exec wsl -d "$distro" -- bash -lc "cd $(printf '%q' "$wsl_root") && exec bash $SCRIPT ${quoted[*]:-}"
fi

cd "$ROOT"

python3 - <<'PY'
import sqlite3, sys
limit = (3, 45, 1)
if sqlite3.sqlite_version_info > limit:
    sys.exit(f"error: SQLite {sqlite3.sqlite_version} is newer than the 3.45.1 pin; "
             "use an older distribution instead of relaxing the check")
print(f"sqlite {sqlite3.sqlite_version} ok")
PY

if ! command -v javac >/dev/null 2>&1; then
    for candidate in "$HOME"/tools/jdk-*/bin; do
        [ -x "$candidate/javac" ] && PATH="$candidate:$PATH" && break
    done
fi
command -v javac >/dev/null 2>&1 || {
    echo "error: javac not found; tools/catalog_projection.py compiles the Java search projection." >&2
    echo "       install a JDK 17 (for example a Temurin tarball in ~/tools)." >&2
    exit 1
}

runner=(python3)
if ! python3 -c 'import PIL' >/dev/null 2>&1; then
    if command -v uv >/dev/null 2>&1 || [ -x "$HOME/.local/bin/uv" ]; then
        uv_bin="$(command -v uv || echo "$HOME/.local/bin/uv")"
        runner=("$uv_bin" run --python /usr/bin/python3 --with pillow python)
    else
        echo "error: Pillow is missing and uv is not available to provide it." >&2
        exit 1
    fi
fi

exec "${runner[@]}" tools/build_catalog.py "$@"
