#!/usr/bin/env bash
set -euo pipefail

state=${1:?Usage: prepare-dify.sh STATE_DIRECTORY}
revision=7bef4e1b2dc21b2c694d3243425dd3fa6288f916
destination="$state/dify"
umask 077
mkdir -p "$state"
if [[ -d "$destination" ]]; then
    if [[ $(cat "$destination/.upstream-revision") != "$revision" ]]; then
        echo "The Dify release differs from the installed version. Migrate the existing volumes before upgrading." >&2
        exit 1
    fi
    exit 0
fi

temporary=$(mktemp -d "$state/.dify.XXXXXX")
trap 'rm -rf -- "$temporary"' EXIT
curl --fail --silent --show-error --location --retry 3 \
    "https://codeload.github.com/langgenius/dify/tar.gz/$revision" |
    tar -xz --strip-components=2 -C "$temporary" "dify-$revision/docker"
printf '%s  %s\n' d5ab3f368d30f4c24923efe6fb4c4ad4f680493cf81a4ad42526a919035aceb8 \
    "$temporary/docker-compose.yaml" | sha256sum --check --status
printf '%s\n' "$revision" > "$temporary/.upstream-revision"
mv -T -- "$temporary" "$destination"
