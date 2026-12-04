# シークレットと公開前検査

Git には合成データと設定例を置く。実環境の `.env`、CA、鍵、ログイン情報、バックアップ、ホスト情報は配備環境の非公開ディレクトリに保管する。

## Git の送信前

運用するクローンでは、Git フックに Gitleaks と非公開の照合リストを設定する。照合リストには公開対象外のホスト名、ドメイン、アカウント名などを1行に1つ記入する。ファイル自体はリポジトリの外に置く。

```bash
security_state="$HOME/.local/state/ai_core-security"
bash scripts/install-gitleaks.sh "$security_state"
git config --local core.hooksPath .githooks
git config --local ai-core.gitleaks "$security_state/gitleaks"
git config --local ai-core.privateDenylist "$security_state/private-terms.txt"
```

コミット前フックはステージ済みの設定と差分を検査する。プッシュ前フックは送る各コミットのファイルと履歴、コミットメッセージも検査する。検出結果は値を伏せて表示する。

## GitHub での検査

GitHub の Secret Scanning と Push Protection を有効にする。CI は GitHub ホストの runner で履歴全体を取得し、Gitleaks と公開できないファイル種別を検査する。`main` への反映にはプルリクエストと CI の成功が必要。GitHub の検査は対応するパターンを対象とするため、環境固有の値はローカルの照合リストにも登録する。露出した可能性がある資格情報は再発行する。

既存チェックアウトに設定済みの旧スキャン設定は引き続き参照します。新しいキーを設定した場合はそちらを優先します。スキャナーや非公開の拒否リストが使えない場合は、従来どおり公開を止めます。
