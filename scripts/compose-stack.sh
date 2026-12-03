#!/usr/bin/env bash
set -euo pipefail

state=${1:?Usage: compose-stack.sh STATE_DIRECTORY config|up}
operation=${2:?Usage: compose-stack.sh STATE_DIRECTORY config|up}
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
state=$(cd -- "$state" && pwd)
config_hash=$(sha256sum "$root/deploy/litellm.yaml")
config_path="$state/litellm-${config_hash%% *}.yaml"
install -m 0644 "$root/deploy/litellm.yaml" "$config_path"
adapter_hash=$(sha256sum "$root/deploy/voicevox-tts.py")
adapter_path="$state/voicevox-${adapter_hash%% *}.py"
install -m 0644 "$root/deploy/voicevox-tts.py" "$adapter_path"
docker=(env "LITELLM_CONFIG_FILE=$config_path" "VOICEVOX_ADAPTER_FILE=$adapter_path" docker)
if [[ ${AI_CORE_SUDO_DOCKER:-0} == 1 ]]; then
    docker=(sudo -n "${docker[@]}")
fi
core=("${docker[@]}" compose --project-name ai-core --env-file "$state/n8n.env"
    --env-file "$state/models.env" -f "$root/compose.yaml")
if [[ -f "$state/foundation-r.env" ]]; then
    core+=(--env-file "$state/foundation-r.env" -f "$root/deploy/foundation-r.override.yaml")
fi
dify=("${docker[@]}" compose --project-name ai-core-dify --env-file "$state/dify/.env"
    -f "$state/dify/docker-compose.yaml" -f "$root/deploy/dify.override.yaml")

"${core[@]}" config --quiet
"${dify[@]}" config --quiet
case "$operation" in
    config) ;;
    up)
        "${core[@]}" pull --quiet --policy missing
        "${dify[@]}" pull --quiet --policy missing
        "${core[@]}" up -d --wait --wait-timeout 360
        "${core[@]}" exec -T voicevox-tts python - < "$root/scripts/check-tts.py"
        for model in qwen2.5:1.5b nomic-embed-text; do
            if ! "${core[@]}" exec -T ollama ollama show "$model" >/dev/null 2>&1; then
                "${core[@]}" exec -T ollama ollama pull "$model"
            fi
        done
        "${dify[@]}" up -d --wait --wait-timeout 360
        n8n_port=$("${core[@]}" port n8n 5678)
        webui_port=$("${core[@]}" port open-webui 8080)
        dify_port=$("${dify[@]}" port nginx 80)
        curl --fail --silent --show-error --retry 10 --retry-all-errors --retry-delay 2 \
            --max-time 5 -o /dev/null "http://$n8n_port/healthz/readiness"
        curl --fail --silent --show-error --retry 10 --retry-all-errors --retry-delay 2 \
            --max-time 5 -o /dev/null "http://$webui_port/health"
        curl --fail --silent --show-error --location --max-redirs 4 \
            --retry 10 --retry-all-errors --retry-delay 2 --max-time 8 \
            -o /dev/null "http://$dify_port/"
        ;;
    *) echo "Unsupported operation: $operation" >&2; exit 2 ;;
esac
