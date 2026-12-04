# ai_core

**Dify のナレッジ検索、n8n の業務フロー、ローカル推論を配備ホストと開発端末で試すための AI 基盤。** Lakehouse Foundation R からデータを利用する場合は、公開済み Gold の読み取り API を使う。

[ローカル起動](docs/quickstart.md) · [使い方とサンプル](docs/usage.md) · [配備ホスト運用](docs/deployment.md) · [GitHub Actions](https://github.com/hiromura16/ai-core/actions/workflows/ci.yml)

### 社内 VM の実験構成

[Cloudflare を使わない起動手順](docs/company-vm.md) · [DuckDB・MCP・JupyterLab](docs/lab.md) · [監査・Prometheus・Grafana・OpenObserve](docs/observability.md)

## 最初に試す

| やりたいこと | 手順 |
| --- | --- |
| ブラウザーから配備ホストを使う | [Cloudflare Access の入口](docs/cloudflare.md#利用者向けの入口) |
| 起動済みの環境を使う | [SSH ポート転送と入口](docs/quickstart.md#配備済み環境に接続する) |
| 自分の端末で一式を起動する | [Compose で起動する](docs/quickstart.md#ローカルで起動する) |
| ナレッジを検索する | [Dify のサンプル](docs/usage.md#dify-でナレッジを検索する) |
| フローを動かす | [n8n のサンプル](docs/usage.md#n8n-でワークフローを手動実行する) |
| ブラウザーでローカルモデルを使う | [Open WebUI と LiteLLM](docs/usage.md#open-webui-でローカルモデルを使う) |
| 日本語の回答を読み上げる | [Open WebUI の読み上げ](docs/usage.md#日本語の回答を読み上げる) |
| カスタム検索を比較する | [LangChain と LlamaIndex の比較](docs/retrieval-evaluation.md) |
| Cloudflare OS を配備ホストで動かす | [セルフホストと SSH 転送](docs/cloudflare.md#cloudflare-os-のセルフホスト) |
| 配備・プロキシ・障害を調べる | [配備ホスト運用](docs/deployment.md) · [社内プロキシ](docs/corporate-proxy.md) · [障害の切り分け](docs/troubleshooting.md) |

## サービス構成

| サービス | 用途 | 実行ホストの入口 |
| --- | --- | --- |
| Dify | ナレッジ検索、AI ワークフロー。専用 Qdrant に索引を保持 | `127.0.0.1:18880` |
| n8n | Webhook、連携、定型処理。専用 PostgreSQL に保存 | `127.0.0.1:18878` |
| Open WebUI | ブラウザーでローカルモデルと会話 | `127.0.0.1:18881` |
| LiteLLM | モデル接続用の OpenAI 互換 API | `127.0.0.1:18882/v1` |
| Ollama | チャットモデルと埋め込みモデルの実行 | Compose 内の `ollama:11434` |
| VOICEVOX | Open WebUI の日本語音声合成 | Open WebUI のチャット画面 |
| Cloudflare OS | セルフホストの検証用ワークスペース | `127.0.0.1:18884` |

### ホスト側の待受アドレス

既定はループバック（`127.0.0.1`）です。n8n（18878）、Dify（18880）、Open WebUI（18881）、LiteLLM（18882）だけを、起動時の環境変数 `AI_BIND_IP` で同じホストIPv4アドレスに変更できます。[設定手順](docs/quickstart.md#閉域-lan-から直接アクセスする場合)を参照してください。Cloudflare OS（18884）やDB、Ollama、監視、音声の待受は変更しません。

`0.0.0.0` は全IPv4インターフェースで待ち受けます。ループバックで初期化と認証確認を済ませてから、Dockerに対応したファイアウォールまたは同等のネットワーク制限で閉域LANだけに許可してください。インターネット公開やルーターのポート転送には使わず、信頼できないネットワークで認証情報を入力する前にTLSで保護してください。

[構成設計](docs/architecture.md) · [開発ロードマップ](docs/roadmap.md) · [Cloudflare 検証](docs/cloudflare.md) · [変更と検証](CONTRIBUTING.md)

## リポジトリの構成

| 場所 | 内容 |
| --- | --- |
| `compose.yaml` · `deploy/` | Compose、モデル設定、配備ホストの systemd |
| `scripts/` · `.github/workflows/` | 初期設定、起動・検証、GitHub Actions |
| `connectors/` · `evaluation/` | Foundation R の読み取りと検索実装の比較 |
| `examples/` · `docs/` | 合成サンプル、起動・操作・運用手順 |
