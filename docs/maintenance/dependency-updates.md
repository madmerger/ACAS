# 依存関係・ランタイムの定期保守

- Dependabot は毎週 Maven (`/java`)、pip (`/tools/oracle`)、GitHub Actions
  (`/`) の更新 PR を作成する。各 ecosystem の minor/patch をまとめ、major は
  個別にする。上限は各 5 PR、ラベルは `dependencies`、コミット接頭辞は `deps(...)`。
  Java の複数モジュールも対象。iPad は外部 SPM/CocoaPods/Carthage 依存がないため
  Swift 用設定は不要。将来追加した場合は設定も追加する。
- セキュリティ更新は通常の Dependabot alerts / security updates を利用する。
  リポジトリ設定で両機能を有効にすること（このファイルだけでは有効化されない）。
  自動マージは設定しない。**すべての PR は Akira がレビューし、マージする。**
- `security-scan.yml` は毎週月曜 03:23 UTC、手動実行、および main 宛 PR / main push の
  `java/`、`ipad/`、`tools/oracle/`、`.github/` 変更時に実行する。
  OSV-Scanner v2.7.1 の公式イメージを digest 固定で Docker 実行し、全体を再帰走査する。
  バージョンを変更する際は `docker buildx imagetools inspect ghcr.io/google/osv-scanner-action:v2.7.1`
  （タグは更新先に置換）で実際の digest を確認し、`.github/scripts/scan-dependencies.sh` の
  タグと digest を手動で同時更新する。
  リポジトリは読み取り専用マウントし、SARIF は別の一時ディレクトリに保存する。
  Java がある場合は POM の `maven.compiler.release`（優先）または `java.version` から
  JDK を導出し、SHA 固定の setup-java で Temurin の最新パッチ (`check-latest: true`) を準備する。
  POM 内のプロパティ参照にも対応し、解決不能な対象は失敗する。Java がなければ既定値 21 とし、setup はスキップする。
  `./mvnw -B -ntp -DskipTests install` で reactor 全体をビルド・ローカル配置する。
  依存解決に失敗したら SBOM 生成前に終了する。兄弟 SNAPSHOT モジュールもローカルから解決できる。
  `./mvnw org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom` で
  全モジュールの集約 SBOM を生成する。test scope も含め、Maven が解決した推移依存を走査する。
  一時コピーから `pom.xml` と `target/` を除外し、集約 `bom.json` を追加して再帰走査するため、
  OSV が reactor 内の SNAPSHOT モジュールを外部レジストリから再解決する必要はない。
  oracle の requirements およびその他の依存ファイルは同じ走査・SARIF に含まれる。
  SBOM 生成失敗はそのまま失敗とし、不完全なソース走査で代用しない。
  コンテナの絶対パスは SARIF 内でリポジトリ相対パスに正規化する。
  生成した `java/bom.json` の検出位置は元の `java/pom.xml` に対応付ける。
  ジョブで空の設定ファイルを生成し、読み取り専用マウントして `--config` に渡す。
  PR 内の `osv-scanner.toml` にある IgnoredVulns 等の抑制設定は採用しない。
  対応する依存ファイルがまだない main では走査ジョブをスキップする。
  検出時は PR を含めジョブを失敗させ、失敗時も SHA 固定の CodeQL upload-sarif action で
  SARIF を Security → Code scanning にアップロードする。
  Code scanning が拒否された場合もダウンロードできるよう、SHA 固定の upload-artifact action を
  `always()` で実行して `osv-sarif` artifact を保存する（生成失敗でファイルがなければ警告）。
  Code scanning の利用設定が必要。fork PR では GitHub のトークン権限制限により
  SARIF アップロードが拒否されることがある。権限回避のための pull_request_target は使わない。
- OSV は対応する manifest/lockfile の既知脆弱性検査であり、COBOL や Swift ソースの
  SAST ではない。SBOM は宣言された依存関係の検査であり、通常のビルド・テストも継続する。
- ランタイム検査は標準ライブラリだけで動く。
  Java workflow の JDK と POM の `maven.compiler.release` / `java.version`、
  oracle workflow の Python、iPad workflow / project.yml の Xcode と iOS deployment target を
  endoflife.date と比較する。JDK は Temurin のサポート期間を使う。
  Xcode は endoflife.date に製品がないため Xcode Releases (`https://xcodereleases.com/data.json`)
  を使い、新しい安定版 major があれば警告する。beta / RC / 将来のリリースは除外する。
  同データにはサポート終了日がないため、古さだけで EOL と判定して失敗させない。
  EOL は失敗、新しい Java LTS（Python / Apple は新しいサポート中の系列）は警告。
  リリース予定の系列は除外する。`latest-stable` は追従設定として表示する。
  Apple の最低 deployment target は CI の実行 OS ではないため、警告・失敗は更新検討の材料とする。
  API 障害・未登録系列・未対応のバージョン式は警告として続行するため、警告を放置しない。
  未マージのスタックのディレクトリが main に存在しない場合は SKIP する。

ローカル確認:

```sh
actionlint .github/workflows/security-scan.yml
check-jsonschema --builtin-schema vendor.dependabot .github/dependabot.yml
python3 -m unittest discover -s .github/scripts -p 'test_*.py'
python3 .github/scripts/check-runtimes.py --root .
bash .github/scripts/scan-dependencies.sh . /path/outside/repository/osv-results
```
