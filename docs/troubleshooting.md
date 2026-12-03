# 障害の切り分け

[README](../README.md) · [ローカル起動](quickstart.md) · [配備ホスト運用](deployment.md)

| 症状 | 最初に確認すること |
| --- | --- |
| ブラウザーから接続できない |配備ホスト内で `curl` で応答を確認し、SSH 転送先とブラウザーで開いているポートを照合する |
| n8n が 503 を返す | `/healthz/readiness` と専用 PostgreSQL のヘルスを確認する |
| Dify の画面は開くが検索できない | モデルプラグインのインストール、`foundation-embeddings` の設定、文書の処理状況を確認する |
| Open WebUI にモデルが出ない | LiteLLM の `/health/liveliness` と、キーを添えた `GET /v1/models` を確認する |
| モデルの初回応答が遅い |配備ホストの CPU・メモリ、Ollama のログ、モデルの取得済み状態を確認する |
| Foundation R が HTTP 401/403 を返す | 読取トークンの発行元、接続先と権限を確認する |
| Foundation R が繰り返し HTTP 503 を返す | `Retry-After`、公開世代、日付と拠点の絞り込みを確認する |
| GitHub の `main` と配備コミットが違う | タイマーの次回実行・CI・サービスの直近ログを確認する |

ローカル Compose のログは対応する状態ディレクトリを指定して取得する。配備ホストで作業する場合の状態ディレクトリは `$HOME/.local/state/ai-core`。

```bash
state="$HOME/.local/state/ai-core-local"
docker compose --env-file "$state/n8n.env" --env-file "$state/models.env" \
  logs --tail 80 n8n n8n-db ollama litellm open-webui
docker compose --project-name ai-core-dify --env-file "$state/dify/.env" \
  -f "$state/dify/docker-compose.yaml" -f deploy/dify.override.yaml logs --tail 80 api nginx
```

認証・証明書・ダウンロードの失敗は [社内プロキシ運用](corporate-proxy.md#疎通確認) から切り分ける。
