# 変更と検証

設定、サンプル、ドキュメントを揃えて変更し、PR に検証したコマンドと結果を添える。サンプルの入力には [合成データ](examples/dify/east-pump.md) を使う。

## 作業前の確認

- 起動・停止を変える場合は [ローカル起動](docs/quickstart.md) と [配備手順](docs/deployment.md) を確認する。
- 新しい接続先を加える場合は [社内プロキシ](docs/corporate-proxy.md) と必要な認証を確認する。実環境の値は端末や配備ホストの設定に置く。
- 検索カスタム処理を変える場合は、両ライブラリで同じ入力と出典条件を使う。比較対象は [検索評価](docs/retrieval-evaluation.md) に記録する。

## ローカル検証

```bash
python3 scripts/check-repo.py
for script in scripts/*.sh deploy/host/*.sh; do bash -n "$script" || exit 1; done
uv run --locked python evaluation/compare_retrieval.py
python3 -m unittest discover -s connectors -p 'test_*.py'
```

GitHub Actions の CI は PR と `main` でこれらのチェック、合成設定での Compose 検証、n8n サンプルの実行を行う。初回のコミットや送信より前に [公開前検査](SECURITY.md) を設定する。配備ホストでの稼働確認は [配備手順](docs/deployment.md) を参照する。
