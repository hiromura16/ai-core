# 監査・性能・コーディング CLI の監視

[社内 VM](company-vm.md) · [実験室](lab.md)

VM 内の Prometheus が実験メトリクスとコーディング CLI の利用メトリクスを収集する。Grafana は Prometheus を参照し、OpenObserve は同じ時系列を Prometheus Remote Write で受ける。Phoenix は実験コードで明示的に有効化したトレースを受ける。

## 起動

```bash
state="$HOME/.local/state/ai-core-observability"
python3 scripts/prepare-observability.py "$state"
sudo env AI_OBSERVABILITY_STATE="$state" docker compose -f compose.observability.yaml up -d
uv run --locked --group lab python -m lab metrics
```

設定ファイルと生成した管理者認証情報は VM の状態ディレクトリに置く。Grafana の管理者パスワードは `grafana.env`、OpenObserve の初回アカウントは `openobserve.env` にある。Remote Write の初期設定は検証用アカウントを使う。共有運用では送信用専用アカウントと保存期間を設定する。

ホスト側 CD でも監視構成を更新する場合は、ホストだけが読む `~/.local/state/ai-core/host.env` に `AI_CORE_OBSERVABILITY_STATE` の絶対パスを設定する。実験用メトリクスを常駐させるユニットは [systemd の設定](../deploy/observability/ai-core-lab-metrics@.service) にある。

手動で設定を更新する場合は `prepare-observability.py` の実行後に、Compose の `up -d --force-recreate prometheus otel grafana` で該当サービスに読み込ませる。接続は短時間切り替わり、時系列とダッシュボードのデータは永続ボリュームに残る。

| 入口 | 内容 |
| --- | --- |
| `127.0.0.1:18885/metrics` | サービス疎通、実験の p50・p95、拒否・失敗、トークン数 |
| `127.0.0.1:18887` | Prometheus のメトリクス検索と警告状態 |
| `127.0.0.1:18888/v1/metrics` | Codex と Claude Code 用の OTLP/HTTP 受信 |
| `127.0.0.1:18890` | Phoenix の実験トレース |
| `127.0.0.1:18891` | Grafana の ai_core Operations ダッシュボード |
| `127.0.0.1:18892` | OpenObserve の Metrics Explorer |

ブラウザーからは SSH 転送で必要なポートだけを開く。Prometheus のアラートは試験用のしきい値で、画面から状態を確認できる。通知先は社内運用基準に合わせて追加する。

## Codex と Claude Code

Codex は [Codex の OTEL 設定例](../deploy/observability/codex.toml) の `[otel]` の項目を、既存のユーザー設定と照合して組み込む。Claude Code はリポジトリのルートで `bash scripts/claude-with-otel.sh` から起動する。どちらも Collector にメトリクスを送る設定で、会話ログとトレースのエクスポートは無効。 [Codex 構成リファレンス](https://learn.chatgpt.com/docs/config-file/config-reference) · [Claude Code の監視](https://code.claude.com/docs/en/monitoring-usage)

手元の CLI から VM に送る場合は、CLI を実行する端末から `ssh -N -L 18888:127.0.0.1:18888 "$AI_CORE_SSH_TARGET"` を先に実行する。組織の利用量や請求を確定する場合は管理者向けの利用統計を使う。ここで扱うのは設定したクライアントの運用メトリクス。

Collector は許可した利用量・所要時間メトリクスを受け、ホスト・ユーザー・セッションの属性を除去する。VM 複数台の利用をセッション単位で集計する場合は、承認済みの集計基盤で識別子と保持方針を決める。送信経路は `python3 scripts/check-otel.py` で合成データを使って確認できる。

## 実験トレース

```bash
AI_CORE_PHOENIX=1 uv run --locked --group lab python -m lab evaluate
```

Phoenix に残るのはタイミング、操作名、結果、モデル別名、件数。プロンプト、回答、検索文字列、資格情報の属性は追加しない。時系列は [Grafana のプロビジョニング](https://grafana.com/docs/grafana/latest/administration/provisioning/) と [OpenObserve の Remote Write](https://openobserve.ai/docs/ingestion/metrics/prometheus/) の仕組みで提供する。


### 更新時に保持する識別子

既存のComposeプロジェクトとボリューム名、Grafanaのプロビジョニング識別子・フォルダー・ダッシュボードUIDは変更しない。フォルダーの権限、既存URL、ダッシュボードとの関連付けを維持するため、設定ファイル内に旧識別子が残る場合がある。ダッシュボードのタイトルとデータソース表示名は ai_core を使う。

Prometheus の既存の指標名、収集ジョブ名、アラートの識別子は互換性のため変更しない。監視設定だけを先に更新しても、再起動していないエクスポーターから引き続き監視できる。新しいトレースのサービス名には ai_core の接頭辞を使う。トレースを有効にする既存の設定も読み取るが、新しい環境変数を設定した場合はそちらを優先する。
