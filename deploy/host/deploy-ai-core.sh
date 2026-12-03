#!/usr/bin/env bash
set -euo pipefail

checkout=${1:?Usage: deploy-ai-core.sh CHECKOUT STATE_DIRECTORY}
state=${2:?Usage: deploy-ai-core.sh CHECKOUT STATE_DIRECTORY}
if [[ ! -r "$state/allowed-host" || $(<"$state/allowed-host") != "$(hostname -s)" ]]; then
    echo "This host is not configured for automatic deployment." >&2
    exit 2
fi
: "${AI_CORE_REPOSITORY:?Set AI_CORE_REPOSITORY in the private host configuration}"
umask 077
mkdir -p "$state/releases"
exec 9>"$state/deploy.lock"
flock -n 9 || exit 0

git -C "$checkout" -c credential.helper= -c 'credential.helper=!gh auth git-credential' \
    fetch --quiet --no-tags origin main
candidate=$(git -C "$checkout" rev-parse FETCH_HEAD)
if [[ -f "$state/deployed-revision" ]]; then
    previous=$(cat "$state/deployed-revision")
    if [[ "$candidate" == "$previous" ]]; then
        printf 'Already deployed %s\n' "$candidate"
        exit 0
    fi
    git -C "$checkout" merge-base --is-ancestor "$previous" "$candidate"
fi

conclusion=$(gh api --method GET "repos/$AI_CORE_REPOSITORY/actions/workflows/ci.yml/runs" \
    -f branch=main -f event=push -f head_sha="$candidate" -f per_page=1 \
    --jq '.workflow_runs[0].conclusion // ""')
if [[ "$conclusion" != success ]]; then
    printf 'Waiting for successful CI on %s\n' "$candidate"
    exit 0
fi

release="$state/releases/$candidate"
if [[ ! -d "$release" ]]; then
    temporary=$(mktemp -d "$state/releases/.candidate.XXXXXX")
    trap 'rm -rf -- "$temporary"' EXIT
    git -C "$checkout" archive "$candidate" | tar -x -C "$temporary"
    mv -T -- "$temporary" "$release"
fi

bash "$release/scripts/prepare-dify.sh" "$state"
python3 "$release/scripts/prepare-state.py" "$state"
for script in "$release"/scripts/*.sh "$release"/deploy/host/*.sh; do
    bash -n "$script"
done
UV_CACHE_DIR="$state/uv-cache" UV_PROJECT_ENVIRONMENT="$state/validation-venv" \
    uv run --directory "$release" --locked python evaluation/compare_retrieval.py
AI_CORE_SUDO_DOCKER=1 bash "$release/scripts/compose-stack.sh" "$state" up
if [[ -n ${AI_CORE_OBSERVABILITY_STATE:-} && -f "$release/compose.observability.yaml" ]]; then
    python3 "$release/scripts/prepare-observability.py" "$AI_CORE_OBSERVABILITY_STATE"
    observability_revision=$(git -C "$checkout" rev-parse "$candidate:deploy/observability")
    sudo -n env AI_OBSERVABILITY_STATE="$AI_CORE_OBSERVABILITY_STATE" \
        AI_OBSERVABILITY_CONFIG_REVISION="$observability_revision" docker compose \
        -f "$release/compose.observability.yaml" up -d --wait --wait-timeout 180
fi
printf '%s\n' "$candidate" > "$state/deployed-revision.next"
mv -- "$state/deployed-revision.next" "$state/deployed-revision"
printf 'Deployed %s\n' "$candidate"
