# 配備ホストへの配備

[README](../README.md) · [開発ロードマップ](roadmap.md) · [社内プロキシ運用](corporate-proxy.md)

## 配備の流れ

配備ホストの systemd タイマーは約3分間隔で GitHub の `main` を確認する。新しいコミットは配備ホスト上でシェル構文、Compose 構文、検索比較を検証して配備する。最後に HTTP の疎通を検査し、配備ログに対象の Git コミットを記録する。

どちらの配備も配備ホストの systemd が開始する。GitHub 側の CI はソースの検査に使い、配備先への接続や配備トリガーは登録しない。

Git から取得するデプロイ用ファイルはコミットごとに展開する。Dify の公式 Compose は固定リリースを取得し、永続データと設定は配備ホスト側に置く。n8n は独自の Compose プロジェクトとボリュームを使用する。Dify のリリース更新やデータベース変更は、バックアップと復元試験を行ってから配備する。

## タイマーの登録

配備ユーザーの `$HOME/ai_core` にクローンしたリポジトリで実行する。配備ユーザーから GitHub API を読めることと、サービスの実行時に Docker を利用できることを先に確認する。ユニットを登録するホストを非公開の `allowed-host` に記録する。

```bash
state="$HOME/.local/state/ai-core"
install -d -m 0700 "$state"
(umask 077 && hostname -s > "$state/allowed-host")
(umask 077 && printf '%s\n' 'AI_CORE_REPOSITORY=hiromura16/ai-core' > "$state/host.env")
install -m 0700 deploy/host/deploy-ai-core.sh "$state/"
sudo install -m 0644 deploy/host/ai-core-cd@.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now "ai-core-cd@$USER.timer"
```

Compose対象4サービスを閉域LANで待ち受ける場合だけ、Git管理外の `host.env` に `AI_BIND_IP` を設定する。未設定時はループバックで待ち受ける。[閉域LANで使う際の注意](quickstart.md#閉域-lan-から直接アクセスする場合)を確認する。

タイマーは対象コミットの GitHub Actions が成功したことを確認してから起動する。Cloudflare OS の登録は [Cloudflare OS のセルフホスト](cloudflare.md#cloudflare-os-のセルフホスト) を参照する。

## 配備ホスト内からの確認

| サービス | ループバックでの入口 |
| --- | --- |
| n8n | `http://127.0.0.1:18878/`、稼働確認は `/healthz/readiness` |
| Dify | `http://127.0.0.1:18880/` |
| Open WebUI | `http://127.0.0.1:18881/`、稼働確認は `/health` |
| LiteLLM | `http://127.0.0.1:18882/v1`、稼働確認は `/health/liveliness` |

利用者は [Cloudflare Access の入口](cloudflare.md#利用者向けの入口) から接続する。Dify と Open WebUI の初回管理者の認証情報は配備ホストの `~/.local/state/ai-core/admin-credentials.json` にある。新規環境での初期化は `scripts/initialize-apps.py` で行える。

```bash
systemctl status "ai-core-cd@$USER.timer"
journalctl -u "ai-core-cd@$USER.service" --since today
cat "$HOME/.local/state/ai-core/deployed-revision"
```

## 保全と n8n 移管

配備設定、暗号鍵、Dify の永続ディレクトリ、Open WebUI のデータ、n8n の PostgreSQL と `.n8n` ボリュームを保全する。旧環境から移したワークフローは、接続先と認証を新環境で確認してから有効化する。旧プロジェクトのボリュームは切戻し用に保持する。

## Foundation R の自動配備

Foundation R のチェックアウトと Compose のプロジェクト名は、配備ホストの非公開設定で指定する。専用タイマーは約5分間隔で GitHub の `main` と既存の CI 結果を確認する。配備時は現在のポート、永続ボリューム、サイト設定を使い、カタログ DB を保全してから切り替える。ai_core は Gold の読み取り専用経路を使う。

Foundation R の更新はストレージとカタログ DB、カタログ、残りのサービスの順に起動する。途中で止まった場合は `pending.json` の同じコミットを再開し、`Created` に残ったコンテナは Compose から設定を注入し直す。ai_core と共有する内部ネットワークには Foundation R の `read-api` だけを接続する。

```bash
systemctl status "foundation-r-cd@$USER.timer"
journalctl -u "foundation-r-cd@$USER.service" --since today
cat "$HOME/.local/state/foundation-r-cd/deployed.json"
```
