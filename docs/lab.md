# AI 実験室

[社内 VM](company-vm.md) · [監視とコーディング CLI](observability.md) · [使い方](usage.md)

DuckDB は合成した設備点検データの SQL とベクトル検索に使う。キーワード検索、ローカル埋め込みを組み合わせた検索、出典に基づく回答を同じ入力で比較する。基盤の運用データは既存の Foundation R 側に置く。

```bash
uv sync --locked --group lab --group notebook
uv run --locked --group lab python -m lab summary east
uv run --locked --group lab python -m lab search east 'pump inspection interval' --limit 1
uv run --locked --group lab python -m lab evaluate
```

モデルを起動済みの場合は、次のコマンドでローカル LiteLLM のみを使う。東は12日、西は21日、未知の拠点は出典なしを検証する。

```bash
uv run --locked --group lab python -m lab evaluate --with-model \
  --models-env "$HOME/.local/state/ai-core/models.env"
```

## JupyterLab

VM 上からブラウザー形式でノートブックを実行できる。ログイン用トークンは Jupyter が発行する。共有端末では起動ログをアクセス制限した場所に保存する。

```bash
uv sync --locked --group lab --group notebook
uv run --locked --group lab --group notebook jupyter lab \
  --no-browser --ip=127.0.0.1 --port=18886 --ServerApp.root_dir="$PWD/notebooks"
```

手元の端末で `ssh -N -L 18886:127.0.0.1:18886 "$AI_CORE_SSH_TARGET"` を実行し、ブラウザーで `http://localhost:18886/lab` を開く。

配備ホストで常駐させる場合は、クローンを `$HOME/ai_core` に置き、[JupyterLab の systemd ユニット](../deploy/observability/ai-core-jupyter@.service) を登録する。起動 URL とトークンはユニットが作る管理者用の非公開ログで確認できる。

- [01 DuckDB](../notebooks/01-duckdb.ipynb) で拠点を切り替え、SQL で明細と集計を見る。
- [02 検索とモデル評価](../notebooks/02-retrieval-evaluation.ipynb) で出典と正答の再現性を確認する。
- [03 監査と性能](../notebooks/03-audit-and-performance.ipynb) で拒否記録と p50・p95 を確認する。

## MCP

MCP クライアントから、クローン先を作業ディレクトリとして以下のコマンドを stdio のサーバーに登録する。公開ツールは `summarize_inspections` と `find_inspections`。対象は東・西の合成データで、許可範囲外の要求は監査記録に残る。

```bash
uv run --locked --group lab python -m lab.mcp_server
```

## 監査と性能

```bash
uv run --locked --group lab python -m lab audit --limit 10
uv run --locked --group lab python -m lab performance
uv run --locked --group lab python -m lab metrics
```

`performance` の p50 と p95 は、操作ごとの直近100件までの成功データから計算する。失敗と拒否は独立した累計値として出す。新規の監査 DB は `$XDG_STATE_HOME/ai_core_lab` に置く。旧保存先が既にある場合は移動せず、その履歴を継続して使う。新旧の保存先が両方ある場合は履歴の分断を避けるため停止する。systemd の既存ログ先は変更しない。`XDG_STATE_HOME` が未設定なら `$HOME/.local/state` を使う。SQL テストやノートブックで試すデータは合成データを使う。
