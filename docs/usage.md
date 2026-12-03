# Dify、n8n、ローカルモデルの使い方

[README](../README.md) · [起動時の確認](quickstart.md) · [検索比較](retrieval-evaluation.md)

## Dify でナレッジを検索する

1. **Settings → Model Providers** で OpenAI 互換プロバイダーを開く。接続先は Dify のコンテナから見える `http://litellm:4000/v1`、キーは環境管理者から受け取る。
2. チャットモデルに `foundation-chat`、埋め込みに `foundation-embeddings` を指定する。新規環境でプロバイダーが一覧にない場合は、ワークスペースのプラグイン画面から OpenAI-API-compatible をインストールする。
3. **Knowledge** でナレッジベースを作成し、[東拠点の合成データ](../examples/dify/east-pump.md) をアップロードする。埋め込みモデルを選択し、文書の処理が完了したら検証する。
4. Studio でチャットアプリを作成し、作ったナレッジをコンテキストに指定する。「東拠点ポンプの点検間隔は何日ですか」と入力し、回答が **12日**、出典が **east-pump** であることを確認する。

[Dify のモデルプロバイダー](https://docs.dify.ai/en/cloud/use-dify/workspace/model-providers) · [Dify クイックスタート](https://docs.dify.ai/en/quick-start)

## n8n でワークフローを手動実行する

1. 新しいワークフローを作成し、編集画面のメニューから **Import from File** を選ぶ。
2. [合成レコードを返すワークフロー](../examples/n8n/check-synthetic-record.json) を読み込む。
3. **Execute Workflow** を実行し、**Synthetic Record** ノードの出力で `site: east`、`interval_days: 12` を確認する。

LiteLLM を使うフローは HTTP Request ノードで `POST http://litellm:4000/v1/chat/completions` を設定し、JSON に `model: foundation-chat` と `messages` を渡す。LiteLLM キーは n8n の Header Auth 資格情報に保存する。

[n8n のワークフロー入出力](https://docs.n8n.io/build/manage-workflows/export-and-import.md) · [Edit Fields ノード](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.set.md)

## Open WebUI でローカルモデルを使う

ログインしてチャット画面で `foundation-chat` を選ぶ。最初は「点検記録に含める項目を3つ挙げてください」など、業務データを含まない入力で応答を確認する。

| API 上のモデル名 | 用途 | Ollama のモデル |
| --- | --- | --- |
| `foundation-chat` | チャット・生成 | `qwen2.5:1.5b` |
| `foundation-embeddings` | Dify などの文書索引 | `nomic-embed-text` |

LiteLLM API を端末から直接使う場合は、モデル API に接続できる端末でキーを環境変数に設定して確認する。

```bash
read -rsp 'LiteLLM key: ' LITELLM_API_KEY
printf '\n'
curl -fsS http://127.0.0.1:18882/v1/chat/completions \
  -H "Authorization: Bearer $LITELLM_API_KEY" \
  -H 'Content-Type: application/json' \
  --data '{"model":"foundation-chat","messages":[{"role":"user","content":"点検記録の項目を3つ挙げてください。"}],"max_tokens":80}'
unset LITELLM_API_KEY
```

### 日本語の回答を読み上げる

Open WebUI の回答の下にあるスピーカーを押すと、**VOICEVOX:四国めたん**の音声で再生できる。短い日本語の回答から試す。初回の読み上げは音声モデルの読み込みに時間がかかる場合がある。

音声合成は Compose 内の CPU 版 VOICEVOX で処理する。読み上げテキストと音声を外部サービスへは送らない。Open WebUI は再生用データを自身のキャッシュに保存する。生成音声を共有するときは **VOICEVOX:四国めたん**と表記する。 [VOICEVOX の音源利用ガイドライン](https://www.zunko.jp/con_ongen_kiyaku.html)

## Foundation R と GitHub を読み取る

Foundation R は公開済みデータを読み取り専用 API から取得する。配備ホストの公開リリースと Gold の行を照合する場合は、Foundation R 管理者から読取トークンを受け取る。

```bash
export FOUNDATION_R_URL=http://127.0.0.1:18502
read -rsp 'Foundation R reader token: ' FOUNDATION_R_READER_TOKEN
printf '\n'
export FOUNDATION_R_READER_TOKEN
python3 connectors/foundation_r.py --products
python3 connectors/foundation_r.py --latest
python3 connectors/foundation_r.py --gold factory_daily_production --limit 2
unset FOUNDATION_R_READER_TOKEN
```

レスポンスの `release_snapshot_id` と `snapshot_id` を出典として記録する。 `truncated` が真の場合は、取得した行の範囲で解釈する。

GitHub はログイン済みの `gh` でリポジトリの履歴を取得できる。

```bash
python3 connectors/github_read.py hiromura16/ai-core --commits 3
```
