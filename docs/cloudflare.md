# Cloudflare 検証

[README](../README.md) · [配備ホスト運用](deployment.md) · [社内プロキシ](corporate-proxy.md)

## 利用者向けの入口

| 保護する入口 | 接続するアプリ |
| --- | --- |
| Dify 用ホスト名 | ナレッジ検索と AI アプリ作成 |
| n8n 用ホスト名 | 業務ワークフロー |
| Open WebUI 用ホスト名 | ローカルモデル用チャット |

実際のホスト名とポータル URL は配備環境の管理情報を参照する。3つの入口には環境で承認した再利用可能な Cloudflare Access ポリシーを適用し、Access とアプリ本体の認証を順に行う。機械間 API には用途に合わせて別の認証経路を設定する。

## AI Gateway

検証ゲートウェイ `foundation-ai` は認証を有効にし、ログ収集とキャッシュを無効にしている。配備ホストの通常のチャットと埋め込みはローカルの Ollama を使う。外部推論の疎通には、配備ホスト上の非公開ファイルに置いた Workers AI 用トークンを選択し、合成プロンプトを送る。

```bash
python3 connectors/cloudflare_gateway.py \
  --account "$CLOUDFLARE_ACCOUNT_ID" \
  --token-file "$HOME/.local/state/ai-core/cloudflare-ai.token"
```

[AI Gateway の REST API](https://developers.cloudflare.com/ai-gateway/usage/rest-api/) · [ログ設定](https://developers.cloudflare.com/ai-gateway/observability/logging/)

## Cloudflare OS のセルフホスト

配備ホストで Cloudflare OS の画面とバックエンドを動かす。上流の固定コミットと pnpm を使い、Node.js 24.19 以降の Linux 環境で起動する。上流の `run-local` は workerd を使う検証向けの構成。業務データを接続する前は合成データで操作を確認する。 [Cloudflare OS 公式の起動手順](https://github.com/cloudflare/cloudflare-os#run-locally)

### systemd に登録する

配備ユーザーでリポジトリのルートから実行する。ホスト指定とアプリのデータはユーザーの状態ディレクトリに入る。

```bash
state="$HOME/.local/state/ai-core-cloudflare-os"
install -d -m 0700 "$state"
(umask 077 && hostname -s > "$state/allowed-host")
install -m 0700 scripts/cloudflare-os.sh "$state/launch.sh"
sudo install -m 0644 deploy/host/ai-core-cloudflare-os@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now "ai-core-cloudflare-os@$USER.service"
journalctl -u "ai-core-cloudflare-os@$USER.service" -f
```

初回は依存取得と画面のビルドに時間がかかる。社内プロキシは `$state/proxy.env` に設定する。変数と CA の扱いは [社内プロキシ運用](corporate-proxy.md#cloudflare-os-のセルフホスト) を参照する。

### 接続と確認

起動後、配備ホストの `127.0.0.1:18884` を SSH で転送し、手元のブラウザーで `http://localhost:18884/` を開く。

```bash
ssh -N -L 18884:127.0.0.1:18884 "$FOUNDATION_AI_SSH_TARGET"
```

配備ホストでは `curl --noproxy '*' --fail --silent -o /dev/null http://127.0.0.1:18884/` で HTTP を確認できる。永続データは `$state/source-*/.wrangler` 以下に保存される。更新前はサービスを止め、そのディレクトリや状態ディレクトリ内の設定を保全する。外部ツールは用途ごとに認証を設定する。
