# LangChain・LlamaIndex の検索比較

[README](../README.md) · [使い方](usage.md) · [比較コード](../evaluation/compare_retrieval.py)

## 実行する

```bash
uv run --locked python evaluation/compare_retrieval.py
```

両実装に同じ合成文書、クエリ、決定的な埋め込みを渡して、拠点メタデータに合う出典を返すか確認する。アプリやモデル API の起動は不要。

| クエリ | 対象拠点 | 期待する出典 |
| --- | --- | --- |
| pump inspection interval | east | `east-pump` |
| tank volume | east | `east-tank` |
| pump inspection interval | west | `west-pump` |
| pump inspection interval | unknown | なし |

出力の各ケースで `matched: true` になれば合格。 `elapsed_ms` は索引構築を含む実行時の参考値。実データの品質や性能を評価する場合は、質問、期待する出典、モデル、チャンク化、比較対象のバージョンを揃える。

## カスタム処理を追加する

検索の権限制御を追加する場合は、検索対象外の拠点に同じ内容や近い文章を含め、期待した出典だけが返るケースも用意する。Dify のナレッジを使う実操作は [Dify の手順](usage.md#dify-でナレッジを検索する) を参照する。
