# 社内プロキシ運用

[README](../README.md) · [開発ロードマップ](roadmap.md) · [構成設計](architecture.md)

## 設定する場所

社内で使う端末の OS と Docker の種類、プロキシ認証方式、アプリから許可される宛先を先に確認する。PAC や統合認証を使う場合は、自動処理に使える接続方法をネットワーク管理者と確認する。

| 通信 | 設定する場所 | 確認すること |
| --- | --- | --- |
| Git / GitHub CLI | 開発端末。Git の HTTPS は環境変数または Git 設定、GitHub CLI は実行環境の設定を確認 | 会社 SSO、対象リポジトリ、Git と API の疎通 |
|配備ホストの CD による Git 取得 |配備ホストの配備ユーザーのプロキシと CA | GitHub API の読み取り権限、配備ホスト上の検証結果、配備ログのコミット |
| Docker イメージ取得 | Docker Engine の daemon、または Docker Desktop のプロキシ設定 | 承認済みレジストリ・社内ミラー、必要な CA |
| Docker ビルド | Docker のビルド環境 | ベースイメージ、パッケージレジストリ、依存取得。認証付きプロキシを使う場合はビルドログやイメージに値を残さない |
| 実行時の外部 HTTP | 対象コンテナまたは製品の HTTP クライアント | Dify のプラグイン・モデル、n8n の外部コネクタ、Ollama のモデル取得などを実際の処理で確認 |
| Compose 内の通信 | 対象アプリの除外設定と内部ネットワーク | サービス名で直接接続。PostgreSQL、Redis、Kafka 等は各クライアントの接続設定を使う |
| GitHub Actions | 組織管理 runner を使う場合は runner のサービス環境に設定。Docker の設定も別途確認 | runner の接続、ジョブ内の Git・依存取得、イメージ取得、コンテナの実行時通信 |

[Docker Engine のプロキシ設定](https://docs.docker.com/engine/daemon/proxy/) · [Docker ビルドとコンテナのプロキシ設定](https://docs.docker.com/engine/cli/proxy/) · [GitHub Actions runner のプロキシ設定](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/use-proxy-servers)

## 開発環境の設定方針

- 社内プロキシ用の Compose override を用意し、外部 HTTP が必要なサービスにだけ設定を渡す。通常のローカル構成はプロキシ未設定でも立ち上がるようにする。
- Foundation R と同じ配備環境で独自イメージをビルドする場合は、同じ社内 CA の配布元を使う。必要に応じて Foundation R と同じ `CORPORATE_CA_FILE` と `CORPORATE_CA_SHA256` を使い、証明書更新時の再ビルド手順を揃える。 [Foundation R の会社 VM 向け手順](https://github.com/hiromura16/lakehouse-foundation-R/blob/bc00fb11dd3e15009f13f6ff399695fc41cf6f31/docs/native/COMPANY.md)
- `HTTP_PROXY`、`HTTPS_PROXY`、`NO_PROXY` を基本の設定項目とし、必要なクライアントには小文字の変数や製品固有設定を用いる。両方を使う場合は値を揃え、クライアントごとに動作を確認する。
- `NO_PROXY` は `localhost,127.0.0.1,::1` と、対象クライアントが到達する内部サービス名・承認済みの社内宛先を設定する。例として LiteLLM から Ollama への接続なら `ollama` を含める。CIDR、ワイルドカード、ドメインの解釈はクライアントごとに確認し、実環境で広範囲を除外する設定は避ける。
- Ollama のモデル取得は公式案内に従い `HTTPS_PROXY` と CA を確認する。Ollama には `HTTP_PROXY` を渡さず、モデル取得とローカル API の両方を試す。
- プロキシが TLS 検査を行う環境では、会社配布の CA を端末と必要なコンテナの信頼ストアに追加する。Node.js や Python が独自の CA バンドルを使う場合は製品の設定を確認する。証明書検証は有効に保つ。
- プロキシの認証情報は会社指定の方法で注入する。実値は Git・イメージ・ワークフロー・CI ログへ残さず、接続調査のログからも除く。

[Docker での CA 証明書の扱い](https://docs.docker.com/engine/network/ca-certs/) · [Ollama のプロキシ設定](https://docs.ollama.com/faq)

## 配備ホストの実行時設定

配備ホストの `~/.local/state/ai-core/n8n.env` と `~/.local/state/ai-core/dify/.env` で、対象アプリ用の `AI_HTTP_PROXY`・`AI_HTTPS_PROXY` を設定する。内部 HTTP の除外には、n8n は `AI_NO_PROXY`、Dify は `DIFY_NO_PROXY` を使う。Dify のコード実行サンドボックスは付属の SSRF プロキシを経由する。

Git 取得、Dify の公式構成取得、Docker のイメージ取得には、それぞれ配備ユーザーと Docker daemon の設定を使う。TLS 検査を行う環境では、端末側と各アプリ側の信頼 CA が適用された状態で疎通を確認する。

## Cloudflare OS のセルフホスト

systemd の `~/.local/state/ai-core-cloudflare-os/proxy.env` に `HTTP_PROXY`、`HTTPS_PROXY`、`NO_PROXY` を設定できる。`NO_PROXY` には `localhost,127.0.0.1,::1` を含める。Node.js に環境変数のプロキシを適用する場合は `NODE_USE_ENV_PROXY=1` を設定する。TLS 検査がある環境では、OS の信頼ストアと、必要に応じて Node.js の `NODE_EXTRA_CA_CERTS` に会社配布の CA を設定する。配備ユーザーから GitHub、npm レジストリ、承認済みの依存取得先に接続できることを確認し、設定ファイルは配備ユーザーだけが読める権限にする。

## 疎通確認

実装後に、プロキシなしの開発環境と社内プロキシ配下の両方で、対象段階の項目を確認する。モデルやイメージをキャッシュ済みの状態と、新規取得が必要な状態は分けて検証する。

1. Git の HTTPS 接続で対象リポジトリを参照でき、GitHub の API や SSO を利用できることを確認する。
2. サンプル設定で Compose が解決でき、実行ホストの Docker がレジストリからイメージを取得できることを確認する。
3. n8n の Webhook と PostgreSQL、追加段階では LiteLLM と Ollama の内部通信を確認する。HTTP の内部通信がプロキシを経由していないことを確認する。
4. n8n のテスト用 REST API、Ollama のモデル取得、追加段階では AI Gateway への通信を実際のコンテナから確認する。
5. 社外宛先を制限した状態で、外部連携の失敗が分かり、サンプルワークフローと取得済みモデルの実行を継続できることを確認する。

| 症状 | 確認先 |
| --- | --- |
| HTTP 407 | プロキシの認証方式とクライアント対応 |
| 証明書エラー | 問題が起きた層の CA ストア、証明書チェーン、宛先ホスト名 |
| イメージ取得だけ失敗 | Docker daemon / Desktop のプロキシ、レジストリの許可範囲 |
| コンテナの外部通信だけ失敗 | サービスに渡る変数、アプリ固有の設定、コンテナの CA |
| 内部 HTTP がプロキシに向かう | 接続先をサービス名で指定しているか、対象クライアントの `NO_PROXY` |
| Tunnel だけ接続できない | `cloudflared` の実行場所から、公式要件の宛先とポートへ到達できるか |

Cloudflare Tunnel の接続確認は、アプリの HTTPS プロキシの確認と個別に行う。Tunnel は `cloudflared` から外向きの TCP または UDP 7844 を使用する。会社の許可範囲と使用プロトコルを確認してから配置する。 [Tunnel の接続要件](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/tunnel-with-firewall/)
