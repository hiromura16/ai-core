#!/usr/bin/env bash
set -euo pipefail

root=$(git rev-parse --show-toplevel)
cd -- "$root"
mode=${1:?Usage: check-publish.sh staged|outgoing|ci [revision]}
gitleaks=${GITLEAKS_BIN:-$(git config --local --get ai-core.gitleaks || git config --local --get foundationai.gitleaks || true)}
if [[ -z "$gitleaks" || ! -x "$gitleaks" ]]; then
    echo "Secret scan blocked: configure the verified Gitleaks executable." >&2
    exit 1
fi
options=(--redact=100 --no-banner --no-color)
private_terms=()
if [[ "$mode" != ci ]]; then
    denylist=$(git config --local --get ai-core.privateDenylist || git config --local --get foundationai.privateDenylist || true)
    if [[ -z "$denylist" || ! -r "$denylist" ]]; then
        echo "Publication blocked: configure the private deployment denylist." >&2
        exit 1
    fi
    private_terms=(--denylist "$denylist")
fi

git_metadata() {
    git log --no-notes --format='%an <%ae>%n%cn <%ce>%n%B' "$revision" || return
    if [[ "$object_type" == tag ]]; then
        git cat-file tag "$object" || return
    fi
    printf '%s\n' "$ref"
}

case "$mode" in
    staged)
        python3 scripts/check-public-tree.py "$(git write-tree)" "${private_terms[@]}"
        "$gitleaks" git --pre-commit --staged "${options[@]}"
        ;;
    outgoing|ci)
        object=${2:-HEAD}
        ref=${3:-}
        revision=$(git rev-parse --verify --end-of-options "$object^{commit}")
        object_type=$(git cat-file -t "$object")
        trees=$(git log --format=%T "$revision" | sort -u)
        while IFS= read -r tree; do
            python3 scripts/check-public-tree.py "$tree" "${private_terms[@]}"
        done <<< "$trees"
        if [[ "$mode" == outgoing ]]; then
            if git_metadata | grep -aFi -f "$denylist" >/dev/null; then
                echo "Publication blocked: Git metadata contains a private deployment term." >&2
                exit 1
            else
                scan_status=("${PIPESTATUS[@]}")
                if [[ "${scan_status[*]}" != "0 1" ]]; then
                    echo "Private Git metadata check failed." >&2
                    exit 1
                fi
            fi
        fi
        git_metadata | "$gitleaks" stdin "${options[@]}"
        "$gitleaks" git --log-opts="--full-history --diff-merges=separate $revision" "${options[@]}"
        ;;
    *) echo "Unsupported publication check: $mode" >&2; exit 2 ;;
esac
