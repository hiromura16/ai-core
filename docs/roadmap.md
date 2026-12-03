# Foundation AI 開発ロードマップ

[README](../README.md) · [構成設計](architecture.md) · [社内プロキシ運用](corporate-proxy.md)

## ゴール

Foundation AI 単体で、業務データの検索・推論とワークフロー自動化を検証できる状態にする。最初は合成データを使い、社内のネットワーク条件で再現できる手順を揃える。

添付の「Foundation Platform Reorganization Plan」をもとに、Foundation AI の担当範囲と Foundation R への片方向依存を引き継ぐ。以下の段階分けと技術選定は開発案。実施日は未定。

## 開発順序

| 段階 | 実装・検証範囲 | 完了条件 |
| --- | --- | --- |
| 0. 開発基盤 | 個人 GitHub の公開 `ai-core`、Compose、配備ホストの自動配備、社内プロキシ・CA の確認 | GitHub 上で検証した変更を配備ホストが自動取得する。配備コミットと結果を追跡できる |
| 1a. AI と自動化 | Dify、n8n と各サービスの必須依存。LangChain・LlamaIndex の比較を並行して始める | Dify の起動と合成文書での RAG、n8n の Webhook、比較コードの実行を再現できる。Foundation R の停止中も利用できる |
| 1b. ローカル推論 | Ollama、LiteLLM、Open WebUI。PoC 用の小さなモデルを選定 | モデルを承認済み経路で取得し、Dify・UI・n8n から推論できる。取得済みモデルは社外通信なしで動く |
| 2a. カスタム処理とコネクタ | 初期比較をもとに実装を選定。GitHub またはテスト用 REST API で読み取り接続を検証 | 条件付き検索、出典追跡、エラー処理を再現できる。検索権限の範囲を確認し、連携先の停止時は対象の処理だけが影響を受ける |
| 2b.配備ホスト連携 | Foundation R の Gold 読み取り API を合成データと承認された接続経路で検証 | Gold の固定世代・絞り込み・件数上限を守って参照できる。Foundation AI の停止中も Foundation R の標準処理が動く |
| 3a. 社内パイロット | Cloudflare Tunnel と Access で対象 UI を少人数に公開。端末制御・アウトバウンド制御が必要なら Cloudflare One Client と Gateway を評価 | 許可グループで利用でき、未許可ユーザー・直接接続を拒否できる。公開停止手順を確認できる |
| 3b. 外部モデル | 承認済みモデルを Cloudflare AI Gateway 経由で追加。3a と独立に検証できる | 接続・認証・ストリーミングを確認し、ログ・キャッシュ・送信データの条件を検証できる。外部経路停止後もローカル推論を利用できる |
| 4. Cloudflare OS | 隔離した検証環境で業務タスクを一つ試し、既存 UI・n8n での実行と比較 | 認証、権限、監査、コスト、運用負担を確認し、採否を記録できる |

### 初期比較と n8n 移管

- Dify は初期の RAG と AI ワークフローに使う。LangChain・LlamaIndex は同じ合成文書、チャンク、埋め込み、質問で比較する。メタデータ絞り込み、出典の保持、取得結果、処理時間、カスタム処理の組み込みやすさを記録する。
- Teams・Outlook・SharePoint は今回の対象外。Milvus は採用した索引で不足する要件が見つかった段階で評価する。
- Gold API で扱える範囲から始め、追加の用途が見つかった時点で Kafka Connector、Iceberg、DuckDB を評価する。
- n8n の提供先を Foundation AI に統一し、Foundation R から n8n 固有の構成、入口、監視、受入を除去する。配備ホストの既存環境はワークフロー・資格情報・暗号鍵・Webhook の利用先を確認し、先にバックアップと復元を試す。切替時はスケジュールと Webhook の二重実行を防ぎ、切戻し用のデータを保持する。

## GitHub での進め方

- 初期のリポジトリは個人アカウントの公開 [hiromura16/ai-core](https://github.com/hiromura16/ai-core)。会社で使う環境の設定やデータはソースと別に管理する。
- 最初の変更単位は「設計と配備基盤」「Dify・n8n の Compose」「LangChain・LlamaIndex の比較」。各 PR に実行手順と検証結果を添える。
- Foundation R と同様に、PR の静的検査と Compose の受入試験を用意する。静的検査では Markdown のリンク、合成設定での Compose 構文、秘密情報の混入を確認する。Gold API の契約は合成応答でテストし、配備ホストへの接続試験は承認済み環境で実施する。社内と通信する CI が必要になった段階で組織管理の runner を検討する。
- GitHub にはサンプル設定と合成データを置く。実環境の `.env`、社内接続情報、CA ファイル、トークン、業務データ、ワークフローの認証情報は会社の管理先に保管する。

## 着手時に確認する項目

| 項目 | 確認内容 |
| --- | --- |
| 実行環境 | OS、Docker Engine / Desktop、CPU・メモリ、GPU の有無 |
| ネットワーク | プロキシの方式、承認された端末やサーバー、社内 CA の配布元、レジストリとモデルの取得先 |
| GitHub |配備ホストからの読み取り認証、配備ホストの配備前検証、必要になった段階での会社側の利用条件 |
| Cloudflare | 会社アカウント、IdP とパイロットグループ、Tunnel の配置先、AI Gateway に送信できるデータと利用できるモデル |
| Foundation R |配備ホストの Git チェックアウトと稼働版、既存 n8n の移管、Gold の参照対象と接続経路 |
