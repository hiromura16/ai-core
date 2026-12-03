# Foundation AI 構成設計

[README](../README.md) · [開発ロードマップ](roadmap.md) · [社内プロキシ運用](corporate-proxy.md)

## Foundation R との境界

Foundation R はデータ基盤・CDC・可観測性を担当する。Foundation AI は検索・推論・業務自動化を担当する。Compose プロジェクト、ネットワーク、永続ボリュームをそれぞれ持ち、両方を独立して起動・停止できるようにする。

Foundation R の Kafka、Gold データ、Iceberg、DuckDB を使う場合は、Foundation AI から承認済みの接続先へ読み取り用途の権限で接続する。Foundation AI の起動には Foundation R への到達を要求せず、連携先が停止した場合は該当のワークフローに失敗を記録する。

## 配備ホストの Foundation R との連携

配備ホスト上の Lakehouse Foundation R の Git チェックアウトを GitHub の `main` に揃え、既存の稼働版とは配備時に照合する。Gold API の契約は下記の固定コミットを参照する。

| 項目 | Foundation AI の設計案 |
| --- | --- |
| Gold API | 最初の連携先は承認された読み取り専用ゲートウェイ。読取トークンで `GET /v1/data-products` と `GET /v1/releases/latest` を参照し、`GET /v1/gold/{dataset}` に `release` と絞り込み条件を指定する |
| 出典と負荷 | データセット名・公開世代・スナップショット ID を出典に保持する。ID は文字列のまま扱い、`truncated` が真なら取得範囲を回答に示す。`GOLD_BUSY` は `Retry-After` に従い回数を制限して再試行する |
| 配備 | Foundation AI は配備ホスト上で独立した Docker Compose プロジェクトとして配備する。同一ホストのポート・CIDR・CPU・メモリ・ストレージの競合と、推論が CDC や公開処理に与える影響を確認する |
| n8n | n8n の運用先は Foundation AI。Foundation R の `compose.tools.yaml` にある n8n を移管し、Foundation AI 側で専用 PostgreSQL とボリュームを用意する |
| 監視 | 起動状態、ワークフローと推論の成否・所要時間を個別に確認できるようにする。共通監視へ取り込む場合は、既存の Prometheus・Grafana 側で任意の監視先として扱う |

Foundation AI には読み取り専用経路と読取トークンを渡す。連携は明示的に有効化し、Foundation R の取込操作やストレージへの権限は接続設定に含めない。合成データの契約テストで正常・認証エラー・未公開・過負荷を確認し、配備ホストでの受入試験で両側を個別に停止しても相手側の基本機能が継続することを確認する。

[Foundation R の API 契約](https://github.com/hiromura16/lakehouse-foundation-R/blob/bc00fb11dd3e15009f13f6ff399695fc41cf6f31/docs/native/API.md) · [Dokploy と企業ネットワーク](https://github.com/hiromura16/lakehouse-foundation-R/blob/bc00fb11dd3e15009f13f6ff399695fc41cf6f31/docs/native/COMPANY.md) · [運用ツールと n8n](https://github.com/hiromura16/lakehouse-foundation-R/blob/bc00fb11dd3e15009f13f6ff399695fc41cf6f31/docs/native/TOOLS.md)

## ローカル Compose

~~~mermaid
flowchart LR
    User["検証者"] --> Dify["Dify"]
    User --> Workflows["n8n"]
    User --> WebUI["Open WebUI"]
    Workflows --> DB["n8n 専用 PostgreSQL"]
    Dify --> DifyData["Dify 専用 PostgreSQL・Redis・Qdrant"]
    Compare["LangChain・LlamaIndex の比較"] --> Fixture["共通の合成文書"]
    Dify --> LiteLLM["LiteLLM"]
    WebUI --> LiteLLM
    Workflows --> LiteLLM
    LiteLLM --> Ollama["Ollama"]
    Workflows -.-> R["Foundation R 読み取りゲート"]
~~~

点線は配備ホストだけで有効にする読み取り連携。専用の内部ネットワークに参加する Foundation R のサービスは読み取りゲートだけ。

- 段階 1a で Dify と n8n を起動する。PostgreSQL・Redis・ベクトル索引は各アプリの稼働に必要な範囲で持つ。Foundation R が担うデータ基盤・CDC・監視基盤のサービスは追加しない。
- ローカルの UI はループバックへバインドする。PostgreSQL、Redis、Qdrant、LiteLLM、Ollama は Compose 内から接続し、ホストへのポート公開は要件がある場合に設計する。
- PostgreSQL のバックアップと n8n の暗号鍵を管理し、復元を確認する。コンテナイメージのバージョンを固定する。準備完了、失敗ログ、再起動後の永続化を検証する。
- LiteLLM が名前付きのチャットモデルと埋め込みモデルを Ollama に割り当てる。社外送信を検証する AI Gateway の経路は [Cloudflare 検証手順](cloudflare.md) で個別に選ぶ。

## Cloudflare の導入案

### Zero Trust

社員のブラウザーアクセスは Cloudflare Access で社内 IdP による認証を行い、Cloudflare Tunnel 経由で対象 UI に接続する構成を候補とする。許可グループから始め、n8n の編集・管理画面と、必要に応じて外部公開する Webhook は認証と公開範囲を個別に設計する。

- 機械間 API はクライアントが対応する場合に Access のサービス認証を使う。外部サービスの Webhook は署名検証、再送への対応、公開パスを送信元ごとに設計する。
- Cloudflare One Client と Gateway は端末やネットワークのアクセス・送信制御が必要な場合に検証する。既存の社内プロキシとの共存、DNS、TLS 検査、端末ポリシーはパイロット対象で確認する。
- Tunnel の接続先とポートは配置前に確認する。Foundation R にも Gold 閲覧用の構成があるため、既存ルールと重複しないホスト名・ポリシーを Foundation AI に割り当てる。社内ネットワークから接続条件を満たせない場合は、会社が認める配置先を確認する。公開停止時は Foundation AI のホスト名の経路を無効化する。
- 運用入口が確定したら、実際に利用できる UI・API を中央ポータルへ登録する。接続経路を明記し、認証情報は会社の管理先に置く。

[Access のアプリケーション種別](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/choose-application-type/) · [Cloudflare Tunnel のファイアウォール要件](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/) · [Cloudflare One のトラフィック制御](https://developers.cloudflare.com/cloudflare-one/traffic-controls/)

### AI Gateway

初期の外部モデル経路は「アプリ → LiteLLM → 社内プロキシ（必要な環境）→ Cloudflare AI Gateway → 承認済みモデル」とする。モデル・認証方式・接続先を固定してパイロットを行い、LiteLLM と選定した Gateway エンドポイント間でタイムアウト、ストリーミング、トークン計測、エラー応答を確認する。

検証には合成データを使用する。プロンプト・応答本文の保存とキャッシュは無効にして始め、メタデータの保存範囲・保持期間・閲覧権限を確認する。LiteLLM、AI Gateway、モデル提供者でのログやエクスポートも個別に確認する。運用で外部経路を停止する際は対象モデルを無効化し、ローカル経路を提供する。

[AI Gateway REST API](https://developers.cloudflare.com/ai-gateway/usage/rest-api/) · [ログ設定](https://developers.cloudflare.com/ai-gateway/observability/logging/) · [キャッシュ設定](https://developers.cloudflare.com/ai-gateway/features/caching/)

### Cloudflare OS

Cloudflare が公開しているエージェント用ワークスペースを別環境で試す。合成データと読み取り専用ツールから始め、Gatekeeper による権限分離、操作の承認、監査記録を一つの業務シナリオで確認する。Foundation AI の起動から独立した評価とし、実データや業務システムへの接続は採用判断の後に設計する。 [Cloudflare OS 公式リポジトリ](https://github.com/cloudflare/cloudflare-os)
