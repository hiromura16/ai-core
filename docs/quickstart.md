# ai_core を起動する

[README](../README.md) · [使い方とサンプル](usage.md) · [配備ホスト運用](deployment.md)

## 配備済み環境に接続する

SSH で配備ホストに接続できる端末から、必要な Web 画面とモデル API をループバックへ転送する。`AI_CORE_SSH_TARGET` には運用担当に指定された SSH 接続先を設定する。

```bash
ssh -N -o ExitOnForwardFailure=yes \
  -L 18878:127.0.0.1:18878 \
  -L 18880:127.0.0.1:18880 \
  -L 18881:127.0.0.1:18881 \
  -L 18882:127.0.0.1:18882 \
  "$AI_CORE_SSH_TARGET"
```

次の画面は SSH 転送を実行した端末で開く。SSH の接続先は利用環境で設定した配備ホストのホスト名に読み替える。

| URL | 用途 |
| --- | --- |
| `http://localhost:18880/` | Dify の管理と AI アプリ作成 |
| `http://localhost:18878/` | n8n のワークフロー編集 |
| `http://localhost:18881/` | Open WebUI のチャット |
| `http://localhost:18882/v1` | LiteLLM のモデル API |

## ローカルで起動する

Docker Engine または Docker Desktop、Compose 2.35 以上、Bash、Python 3.12 以上、`curl` を用意する。初回はコンテナイメージとモデルのダウンロードがある。社内ネットワークで使う場合は [プロキシと CA の設定](corporate-proxy.md) を先に確認する。

```bash
git clone https://github.com/hiromura16/ai-core.git
cd ai-core

state="$HOME/.local/state/ai-core-local"
bash scripts/prepare-dify.sh "$state"
python3 scripts/prepare-state.py "$state"
bash scripts/compose-stack.sh "$state" up
```

初回設定は `n8n.env`、`models.env`、`dify/.env` に保存される。手元の Docker が `sudo` を必要とする場合は、起動コマンドに `AI_CORE_SUDO_DOCKER=1` を付ける。同じ設定での再起動には同じ `state` を使う。

### 閉域 LAN から直接アクセスする場合

既定は `127.0.0.1` のままです。n8n、Dify、Open WebUI、LiteLLMを閉域LANの別端末から利用する場合だけ、配備ホストのLAN側IPv4アドレスを起動時に指定します。

```bash
AI_BIND_IP="$AI_CORE_PRIVATE_LAN_IP" bash scripts/compose-stack.sh "$state" up
```

先に `AI_CORE_PRIVATE_LAN_IP` にホスト自身のLAN側IPv4アドレスを設定してください。標準ランチャーは、`127.0.0.1`、プライベートIPv4アドレス（RFC 1918）、明示指定の `0.0.0.0` 以外を拒否します。`docker compose` を直接実行すると、標準ランチャーのアドレス検査は適用されません。

非ループバックに切り替える前に、ループバックで初期設定と管理者登録を済ませ、各アプリの認証を確認してください。Dockerの公開ポートはホストの一般的なファイアウォール規則だけでは制限されない場合があります。Dockerに対応した制御（iptablesバックエンドなら `DOCKER-USER`、またはネットワーク側の同等の制限）を使い、信頼済みの閉域LANだけから接続できることを許可側と拒否側の両方で確認してください。ルーターのポート転送やインターネット公開には使わず、信頼できないネットワークで認証情報を入力する前にTLSで接続を保護してください。[Dockerのパケットフィルタリング](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

`0.0.0.0` は全IPv4インターフェースで待ち受けます。特定のアドレスだけに待ち受けると、ループバック宛ての既存SSH転送・ローカルラボツール・監視からは届かなくなります。変更対象はホスト待受だけです。公開URL、認証、ファイアウォール、Cloudflare OS（18884）は変わりません。

自動配備の対象なら、同じ `AI_BIND_IP` を[ホストの設定](deployment.md#タイマーの登録)に設定します。ループバックに戻す場合は未指定に戻すか、`127.0.0.1` を指定して同じ手順で更新します。

### 起動確認

```bash
curl -fsS http://127.0.0.1:18878/healthz/readiness
curl -fsS http://127.0.0.1:18880/console/api/setup
curl -fsS http://127.0.0.1:18881/health
curl -fsS http://127.0.0.1:18882/health/liveliness
```

ローカルの新規環境では、各画面の初回設定で管理者を登録する。その後、[ナレッジ検索、ワークフロー、ローカルチャット](usage.md) のどれかを試す。

### 停止と再開

```bash
state="$HOME/.local/state/ai-core-local"
docker compose --env-file "$state/n8n.env" --env-file "$state/models.env" stop
docker compose --project-name ai-core-dify --env-file "$state/dify/.env" \
  -f "$state/dify/docker-compose.yaml" -f deploy/dify.override.yaml stop
```

再開には同じ `state` で `bash scripts/compose-stack.sh "$state" up` を使う。アプリのデータを保全する方法は [配備ホスト運用](deployment.md#保全と-n8n-移管) を参照する。
