# 社内 VM での起動と運用

[ローカル起動](quickstart.md) · [AI 実験室](lab.md) · [監視](observability.md) · [社内プロキシ](corporate-proxy.md)

社内 VM の標準構成は Git、Docker、Python とローカルストレージで動く。Cloudflare のアカウント、Tunnel、Access、AI Gateway は不要。Cloudflare OS の検証は [専用手順](cloudflare.md#cloudflare-os-のセルフホスト) から個別に起動する。

| 用途 | VM 内の構成 |
| --- | --- |
| チャットと埋め込み | Ollama ＋ LiteLLM。Open WebUI、Dify、n8n からローカルモデルを呼ぶ |
| 日本語の読み上げ | CPU 版 VOICEVOX を Open WebUI から使う |
| SQL、検索、ツール | DuckDB、LangChain、LlamaIndex、MCP。実験用の入力は合成データ |
| データ連携 | Foundation R が公開した Gold の読み取り API を、承認された接続経路と資格情報で利用 |
| ノートブック | SSH 転送でアクセスする JupyterLab。開発者ごとの OS アカウントで起動 |
| 状態と配置 | Compose の永続ボリュームと、配備ユーザーの Git 外の状態ディレクトリ |
| 観測 | Prometheus、Grafana、OpenObserve、OTel Collector、Phoenix。すべて VM 内 |

## 取得経路と初回起動

1. 社内プロキシまたはミラー経由で Git、コンテナイメージ、Python パッケージ、Ollama のモデルを取得する。TLS 検査がある場合は [社内 CA の扱い](corporate-proxy.md) を確認する。
2. [Compose の起動手順](quickstart.md#ローカルで起動する) に沿って状態ディレクトリを作り、アプリとモデルを起動する。
3. [実験室を起動する](lab.md) で検索と評価を実行し、必要に応じて [監視構成](observability.md) を起動する。
4. 手元の端末からは SSH 転送を使う。既存の社内リバースプロキシや IdP につなぐ場合は、対象アプリの公開 URL、TLS、認証と利用者権限を個別に設定する。

外部接続を許可しない VM へ持ち込む場合は、イメージ、モデル、依存パッケージを承認済み環境で取得し、社内の承認済み経路で搬入する。固定した Compose と lockfile を使い、必要な成果物が揃ってからネットワーク制限下で起動する。コーディング CLI は組織が承認したモデル接続先を別途使う。

## ガバナンス

- 実験室の MCP に公開する操作は拠点別の集計と検索。SQL 実行、ファイル読み書き、インターネット接続はツールから利用できない。DuckDB の外部アクセスと拡張の自動取得を無効にする。
- 監査記録には UTC 時刻、操作、許可判定、結果、所要時間、件数を残す。モデルを使う操作ではモデル別名とトークン数も記録する。本文と資格情報は記録しない。
- 監査 DB は個人の OS アカウントの状態領域に保存する。VM での実験と操作の再現を目的とする。業務データを使う段階では、企業のアクセス制御、監査ログの保全先、保存期間と閲覧権限を適用する。
- リポジトリの公開前検査、GitHub の Push Protection、必須 CI を使う。CI は Python の依存を CycloneDX SBOM に出力する。 [公開前検査](../SECURITY.md)

## 最近の採用候補

| 製品 | 試す内容 |
| --- | --- |
| vLLM | GPU がある VM で、同じ LiteLLM インターフェースの背後に vLLM を追加。TTFT、出力速度、同時負荷を Ollama と比較する。 [vLLM 公式リリース](https://github.com/vllm-project/vllm/releases) |
| Docling | PDF の表・帳票を処理し、文書の出典を残す。モデルを事前取得し、オフラインで OCR と表の抽出品質を評価する。 [オフライン利用](https://docling-project.github.io/docling/usage/advanced_options/#model-prefetching-and-offline-usage) |
| Keycloak と Open Policy Agent | 既存の社内 IdP が利用できない場合に Keycloak で OIDC を検証する。複数の MCP サーバーや利用者区分が必要になったら OPA の判定と監査ログを試す。 [Keycloak](https://www.keycloak.org/documentation) · [OPA Decision Logs](https://www.openpolicyagent.org/docs/management-decision-logs) |
| OpenTelemetry と Phoenix | 実験のタイミング、結果、モデル名をローカルで追跡する。本文の属性は含めない。 [GenAI 属性](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) · [Phoenix のセルフホスト](https://arize.com/docs/phoenix/self-hosting/deployment-options/docker) |

利用者が増える前に、出典範囲、想定外のツール呼び出し、文書中の命令をデータとして扱えるか、過負荷時の応答を合成データで検証する。 [OWASP の生成 AI リスク](https://genai.owasp.org/llm-top-10/)
