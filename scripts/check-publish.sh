#!/usr/bin/env bash
set -euo pipefail

root=$(git rev-parse --show-toplevel)
cd -- "$root"
mode=${1:?Usage: check-publish.sh staged|outgoing|ci [revision]}
gitleaks=${GITLEAKS_BIN:-$(git config --local --get foundationai.gitleaks || true)}
if [[ -z "$gitleaks" || ! -x "$gitleaks" ]]; then
    echo "Secret scan blocked: configure the verified Gitleaks executable." >&2
    exit 1
fi
options=(--redact=100 --no-banner --no-color)
private_terms=()
if [[ "$mode" != ci ]]; then
    denylist=$(git config --local --get foundationai.privateDenylist || true)
    if [[ -z "$denylist" || ! -r "$denylist" ]]; then
        echo "Publication blocked: configure the private deployment denylist." >&2
        exit 1
    fi
    private_terms=(--denylist "$denylist")
fi

case "$mode" in
    staged)
        python3 scripts/check-public-tree.py "$(git write-tree)" "${private_terms[@]}"
        "$gitleaks" git --pre-commit --staged "${options[@]}"
        ;;
    outgoing|ci)
        revision=$(git rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
        trees=$(git log --format=%T "$revision" | sort -u)
        while IFS= read -r tree; do
            python3 scripts/check-public-tree.py "$tree" "${private_terms[@]}"
        done <<< "$trees"
        "$gitleaks" git --log-opts="--full-history $revision" "${options[@]}"
        ;;
    *) echo "Unsupported publication check: $mode" >&2; exit 2 ;;
esac
