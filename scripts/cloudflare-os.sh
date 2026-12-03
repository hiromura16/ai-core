#!/usr/bin/env bash
set -euo pipefail

state=${1:?Usage: cloudflare-os.sh STATE_DIRECTORY [PORT]}
port=${2:-18884}
if [[ ! "$port" =~ ^[0-9]{1,5}$ ]] || ((10#$port < 1 || 10#$port > 65535)); then
    echo "Set the Cloudflare OS port to a number from 1 to 65535." >&2
    exit 2
fi
if [[ ${AI_CORE_ENFORCE_HOST:-0} == 1 ]]; then
    if [[ ! -r "$state/allowed-host" || $(<"$state/allowed-host") != "$(hostname -s)" ]]; then
        echo "This host is not configured for automatic startup." >&2
        exit 2
    fi
fi
revision=a77c93b2d6e10012e1f255aeb3e9b5e01401d17c
pnpm_version=11.17.0
pnpm_sha512=cca3cea332ad254bb84145f966d19f4879615210346fc92c79a047f23a0d7b3cca3c3792f0076ba1f1831d277efbcf0a9119b31a9a60eca7fb3d6231f331ef72
umask 077
mkdir -p "$state"
state=$(cd "$state" && pwd)
source="$state/source-$revision"
launcher="$state/pnpm-$pnpm_version"
bin="$state/bin"
mkdir -p "$bin"
mkdir -p "$state/tmp"
export TMPDIR="$state/tmp" TMP="$state/tmp" TEMP="$state/tmp"

if [[ ! -d "$launcher" ]]; then
    temporary=$(mktemp -d "$state/.pnpm.XXXXXX")
    trap 'rm -rf -- "$temporary"' EXIT
    curl --fail --location --silent --show-error --retry 3 \
        -o "$temporary/pnpm.tgz" "https://registry.npmjs.org/pnpm/-/pnpm-$pnpm_version.tgz"
    printf '%s  %s\n' "$pnpm_sha512" "$temporary/pnpm.tgz" | sha512sum --check --status
    mkdir "$temporary/package"
    tar -xzf "$temporary/pnpm.tgz" --strip-components=1 -C "$temporary/package"
    mv -T "$temporary/package" "$launcher"
    rm -rf -- "$temporary"
    trap - EXIT
fi
if [[ ! -d "$source" ]]; then
    temporary=$(mktemp -d "$state/.source.XXXXXX")
    trap 'rm -rf -- "$temporary"' EXIT
    curl -fLsS --retry 3 "https://codeload.github.com/cloudflare/cloudflare-os/tar.gz/$revision" |
        tar -xz --strip-components=1 -C "$temporary"
    mv -T "$temporary" "$source"
    trap - EXIT
fi
ln -sfn "$launcher/bin/pnpm.mjs" "$bin/pnpm"
export PATH="$bin:$PATH"
cd "$source"
exec pnpm run-local --port "$port" --ip 127.0.0.1
