---
name: create-terraform-scenario
description: このリポジトリの infra/scenarios に Terraform シナリオを新規作成する。Azure・AWS・Google Cloud・GitHub などのインフラ構成例を追加、既存例から派生、モジュール・CI・README まで整備する依頼で使う。Use for "create/add a Terraform scenario", "シナリオを作成", "既存シナリオをベースに追加"; README のみの変更には update-terraform-readme を使う。
---

# Terraform シナリオの作成

設計ルールは [AGENTS.md](../../../AGENTS.md) にある。先に読み、このファイルでは手順だけを扱う。
シナリオ名、対象リソース、参考シナリオは自然文で受け取る。権限、公開範囲、費用など、実装を左右する情報が足りないときだけ質問する。

## 1. 近い例を選ぶ

作業中の差分を確認し、依頼外の編集は保持する。指定された参考シナリオを優先し、なければ次から近いものを 1 つ読む。

| 作りたいもの | 参考 |
| --- | --- |
| 任意機能を選んで有効化する構成 | [azure_messaging](../../../infra/scenarios/azure_messaging/) |
| ネットワークと private endpoint | [azure_hub_spoke](../../../infra/scenarios/azure_hub_spoke/) |
| アプリのデプロイと検証スクリプト | [azure_container_apps](../../../infra/scenarios/azure_container_apps/) |
| 既存リソースの参照だけ | [cloudflare_playground](../../../infra/scenarios/cloudflare_playground/) |
| `for_each` で多数の対象に適用 | [github_repository_security](../../../infra/scenarios/github_repository_security/) |

使えるモジュールは [infra/modules](../../../infra/modules/) の `variables.tf` と `outputs.tf` で確認する。

## 2. 生成して実装する

1. `make new-scenario SCENARIO=<provider>_<purpose>` を実行する。同名のシナリオがあれば失敗するので、上書きせず依頼者に確認する。
2. モジュールを組み合わせて `.tf` を実装する。provider を追加したら `make lock SCENARIO=<name>` を実行する。
3. テストを実装に合わせて書き換える。
4. README の `TODO(new-scenario)` を実装済みの内容で埋める。書き方は [README 更新スキル](../update-terraform-readme/SKILL.md)に従う。
5. [ci.json](../../../infra/scenarios/ci.json) の `live` を決める。CI の権限で plan できるか確信がなければ `false` とし、理由を書く。

雛形のない provider では、`scripts/scenario_templates/<provider>/` を先に追加する。

## 3. 検証する

`make check SCENARIO=<name>` と `make conventions tflint trivy` が成功するまで直す。モジュールを変更した場合は、
それを使う他のシナリオも含めて `make check PROVIDER=<provider>` を実行する。

`make plan` は実環境に接続するため、実行前に許可を得る。`make deploy` と `make destroy` は依頼がない限り実行しない。

最後に、作成したファイル、検証結果、未検証の項目とその理由を報告する。mock テストの成功を、デプロイの成功とは表現しない。
