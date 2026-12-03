#!/usr/bin/env bash
set -euo pipefail

destination=${1:?Usage: install-gitleaks.sh DESTINATION_DIRECTORY}
version=8.30.1
checksum=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
if [[ "$(uname -s)/$(uname -m)" != "Linux/x86_64" ]]; then
    echo "Install Gitleaks $version from the official release for this platform." >&2
    exit 1
fi
mkdir -p "$destination"
temporary=$(mktemp -d "$destination/.download.XXXXXX")
trap 'rm -rf -- "$temporary"' EXIT
archive="$temporary/gitleaks.tar.gz"
curl --fail --silent --show-error --location --retry 3 \
    "https://github.com/gitleaks/gitleaks/releases/download/v$version/gitleaks_${version}_linux_x64.tar.gz" \
    -o "$archive"
printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check --status
tar -xzf "$archive" -C "$temporary" gitleaks
install -m 0755 "$temporary/gitleaks" "$destination/gitleaks"
