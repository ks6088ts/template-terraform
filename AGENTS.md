# リポジトリの設計ルール

Terraform のモジュールとシナリオを集めたテンプレートです。このファイルが設計ルールの正本です。
「機械検査」と書いたルールは `make conventions` または `make tflint` が検出するので、覚えるより実行してください。

## 作業の流れ

```bash
make new-scenario SCENARIO=azure_example   # 雛形、テスト、英日 README、一覧、lock、CI 宣言を生成
make lock SCENARIO=azure_example           # versions.tf の provider を変えたときだけ
make check SCENARIO=azure_example          # fmt / validate / mock テスト（使用モジュールも対象）
make conventions tflint                    # 規約の検査
```

- 雛形の `TODO(new-scenario)` をすべて解消するまで `make conventions` は失敗します。
- `make check` は一時ディレクトリに複製して実行し、認証情報の環境変数を取り除きます。手元の `backend.tf`、state、
  `*.tfvars`、`.terraform/` には触れません。引数なしで全件、`PROVIDER=azure` で provider 単位になります。
- 仕上げに `make ci-test` を実行すると、CI の認証不要な検査をすべて再現できます。
- `make plan` / `deploy` / `destroy` / `test` は手元の backend と認証を使います。依頼がない限り `deploy` と `destroy` は実行しません。

## 層の分担

| 場所 | 役割 | 持たないもの |
| --- | --- | --- |
| `infra/modules/<provider>/<capability>` | 1 つの機能を作る部品。`common` は provider に依存しない部品 | provider 設定、他モジュールの呼び出し（機械検査） |
| `infra/scenarios/<provider>_<purpose>` | 実行単位の root。provider 設定、命名、モジュールの組み合わせ | 他シナリオへの依存 |

- まず既存モジュールを使います。新しいモジュールは、2 つ以上のシナリオで使うか、単独で意味のある境界があるときだけ作ります。
  1 リソースを包むだけならシナリオに直接書きます。
- モジュール間の値は、シナリオが `module.a.id` を `module.b` の変数へ渡してつなぎます。
- シナリオの `.tf` が長くなったら `network.tf` や `monitoring.tf` のように役割で分けます。
- `variable` は `variables.tf`、`output` は `outputs.tf`、`required_providers` は `versions.tf`、
  `provider` は `providers.tf` に置きます（機械検査）。

## パラメータの注入

- すべての変数に型と説明を付けます（機械検査）。既定値だけで plan できるようにし、
  対象アカウントのように既定値を決められないものだけ必須にします。
- 上書きは `TF_VAR_*`、`-var`、未追跡の `terraform.tfvars` で行います。追跡してよいのは、秘密を含まない
  `profiles/*.tfvars` だけです（`.gitignore` に例外を追加）。
- 認証は環境変数か CLI ログインで渡し、変数にしません。秘密値の変数と出力は `sensitive = true` にします。
- 誤りやすい値には `validation` を付け、`expect_failures` でテストします。
- 費用や権限が増える機能は既定で無効にし、`enable_<feature>`（bool）で有効化します。設定が複数あるなら object 変数にまとめます。
- 無効な機能の出力は `null` を返します。

## バージョン

- シナリオは `~> X.Y.Z`、モジュールは `>= X.Y.Z, < 次のメジャー.0.0` にします（機械検査）。
  `make update` と Dependabot がこの形を前提にしています。
- シナリオの `.terraform.lock.hcl` は必ずコミットします。`macOS arm64` と `Linux amd64` の両方のハッシュが必要なため、
  `terraform init` ではなく `make lock` で更新します。
- `make check` はモジュールにもシナリオの lock と同じ版を使います。
- `required_version` は `>= 1.6.0` を基本とし、使う機能が必要とするときだけ上げます。

## Azure

- 名前は `random_string` → `resource_suffix`（8 文字）→ `resource_name` → `resource_group` の順に組み立てます。
  `substr(var.name, 0, N)` の N は、最も厳しい名前長の制限から接頭辞と接尾辞 9 文字を引いた値です。
- ハイフンを使えないリソースは `replace(..., "-", "")` で名前を作ります。
- `resource_provider_registrations = "none"` とし（機械検査）、使う namespace だけを `resource_providers_to_register` に書きます。
- データプレーンの権限は、キーではなく Entra ID のロール割り当てを優先します。

## state を壊さない変更

既存シナリオには稼働中の state がある前提で変更します。

- リソースやモジュールのアドレスを変えるときは `moved` ブロックを付けます。
- `random_string` の引数、`name` の既定値、切り詰め長を変えると全リソースが再作成されます。変更しません。
- 変数名と出力名は利用者の入力なので、依頼なしに変えません。
- リファクタでは、変更前後の `terraform test -verbose` の plan を比較します。

## テスト

- 各シナリオに `<name>.tftest.hcl` を置き、`mock_provider` と `command = plan` だけを使います（機械検査）。
- 確認するのは、生成名、既定で無効な機能、有効化したときの構成、`validation` です。値を写しただけの assert は書きません。
- `random_string` は `test1234` に固定します。plan 時に値が必要な mock には `override_during = plan` を付けます。
- スクリプトのテストは `tests/test_*.sh` または `tests/test_*.py` に置けば `make check` が実行します。
  外部コマンドは stub に置き換えます。
- 直接実行する `*.sh` には実行権限を付けます。source 専用のファイルは `_common.sh` のように `_` で始めます（機械検査）。

## CI

[test.yml](.github/workflows/test.yml) はシナリオとモジュールを自動検出します。追加時に workflow を編集する必要はありません。

| job | 内容 | 認証 |
| --- | --- | --- |
| `discover` | 規約検査と対象の一覧化 | 不要 |
| `lint` | tflint、trivy、actionlint、`scripts/` のテスト | 不要 |
| `offline` | provider ごとに `make check` | 不要 |
| `live-<provider>` | 実 API への `init` と `plan`。apply はしない | `dev` environment |

- [ci.json](infra/scenarios/ci.json) に全シナリオの live 対象を宣言します（機械検査）。CI の権限で plan できるなら `"live": true`、
  できないなら `"live": false` と `reason` を書きます。
- live は Pull Request では動きません。`main`、`feature/**`、`copilot/**` への push、定期実行、手動実行で動きます。
- 新しい provider を live にするときは、その provider の認証だけを持つ `live-<provider>` job を追加します。

## ドキュメント

- README は英日ペアで、節の構成を揃えます（機械検査）。ルートの一覧も両方更新します（機械検査）。
- 複数シナリオに共通する手順は `docs/tips/` に書き、シナリオの README からはリンクします。
