# StudyLoop — SK21 高校生向け掲示板

HTML/CSS/JavaScript + Flask + Azure Table Storage / Blob Storage の授業用プロトタイプです。
本物の高校生の個人情報や顔写真を使わず、架空のテスト投稿で確認してください。

## 1. Windows / VS Codeで動かす

このフォルダ（app.pyとrequirements.txtがある場所）をVS Codeで開き、PowerShellで順に実行。

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

ブラウザで http://127.0.0.1:5000 を開く。終了は Ctrl+C。
Azureの接続設定がなくてもSQLiteとローカル画像で動作します。Azureに設定した後は保存先が変わるため、ローカル投稿は移行されません。

画面の見本だけを表示する場合は static/index.html をブラウザで開くか、`py -m http.server 8080 --directory static` を実行し http://localhost:8080 を開く（サーバーAPIは未接続なので投稿できません）。

## 2. GitHubへpush（レベル4の準備）

GitHubで新しい空のPublicリポジトリ `studyloop` を作成する。READMEの自動生成等は選択しない。
個人情報を含む提出用requirements.mdはリポジトリの外で編集する。コード側のrequirements.mdは氏名欄を空欄のままにする。

```powershell
git init
git add .
git status
git commit -m "Create StudyLoop board"
git branch -M main
git remote add origin https://github.com/自分のユーザー名/studyloop.git
git push -u origin main
```

`git status` で発行プロファイル、SAS、接続文字列、仮想環境、ローカルDBなどが含まれないことを確認。実際の接続文字列はファイルに書かない。

## 3. Azure App Serviceで公開（レベル2・5）

Azure Portal (https://portal.azure.com/) で App Services → 作成 → Web アプリ。

- サブスクリプション：授業で指定されたもの
- リソースグループ：授業で指定されたもの（なければ新規）
- 名前：`studyloop-任意の固有文字列`（使用可能な英数字・ハイフン）
- 公開：コード
- ランタイム：Python 3.12（選べない場合は3.11/3.13など利用可能な互換バージョン）
- OS：Linux
- リージョン：授業の指定、なければ利用可能な近いリージョン
- 価格プラン：授業の指定、なければ利用可能な無料F1を優先。無料が選べない場合は料金を確認してから作成する。
- データベース追加：不要

作成後、App Serviceの「デプロイ センター」→ ソース「GitHub」→ GitHub認証 → 自分の組織・リポジトリ・mainブランチ → 保存。
GitHub Actionsの認証には選択可能ならユーザー割り当てID（OIDC）を使用。学校アカウントで権限不足の場合は担当教員に確認。
ワークフローはAzure側で生成するため、あらかじめ同じワークフローを作っておく必要はない。
GitHubのActionsで成功したら、Azure App Serviceの概要にある実際の既定ドメインを開く。
Flaskのapp.pyは通常自動認識される。必要な場合は設定 → 構成（全般設定／スタック設定）→ スタートアップ コマンドに次を設定する。

```text
gunicorn --bind=0.0.0.0:8000 --timeout 120 app:app
```

### GitHub Actionsが使えないときの手動公開（レベル2・5の確保）

VS CodeにMicrosoftのAzure App Service拡張を入れ、Azureへサインインし、対象Web Appを右クリックして「Deploy to Web App...」→ このフォルダを選ぶ。
仮想環境を含めないようにする。必要に応じてApp Serviceの環境変数 `SCM_DO_BUILD_DURING_DEPLOYMENT` を `true` にする（手動ZIPデプロイ向け）。
Azure側のログを確認し、requirements.txtの依存ライブラリがインストールされていることを確認する。

## 4. Azure Storageを接続（レベル3・6・7）

Azure Portal → ストレージ アカウント → 作成。
- 授業指定のサブスクリプションとリソースグループを使用
- 名前：全世界で一意の小文字英数字（例：studyloop + 固有文字列）
- Standard / LRS（学校指定があればそちらを優先）
- 汎用 v2（StorageV2、Blob と Table が使えるもの）
- Blobの匿名アクセスを無効のままにする。共有キーアクセスが学校のポリシーで許可されていることを確認。

ストレージアカウント → セキュリティとネットワーク → アクセスキー → key1の接続文字列をコピーする。
App Service → 設定 → 環境変数 → アプリ設定 → 追加。

| 名前 | 値 |
| --- | --- |
| AZURE_STORAGE_CONNECTION_STRING | コピーした接続文字列（秘密） |
| POST_CODE | 任意の推測されにくい投稿用コード（公開中のテスト用に推奨） |
| ADMIN_KEY | 任意の長いランダムな管理者用キー（削除機能を使う場合） |

環境変数はAzureポータルだけで設定して適用・保存する。公開GitHubに値を載せない。必要ならApp Serviceを再起動。

画面を開くとTable `StudyLoopPosts` が作成され、画像付きの投稿をすると非公開コンテナー `studyloop-images` が作成される。
画面右上が「Azure Storage」と表示されればTableの読み込み成功。画像付き投稿と再読み込みでBlobを確認する。

※接続文字列が無効・権限不足の場合はエラーを表示し、無断でローカル保存には切り替えません。
※共有キー方式は授業用の簡易構成です。学校で禁止されている場合は担当教員に相談してください。本番ではマネージドID等を推奨します。
※StorageはF1とは別に使用量に応じて料金がかかり得ます。採点後は学校の指示に従い停止・削除してください。

## 5. 採点前の確認

- [ ] 公開URLをブラウザのシークレットウィンドウで開く。
- [ ] 見本ではなく自分のテスト投稿を1件作る。
- [ ] 学年、カテゴリ、キーワードで絞り込む。
- [ ] ページを再読み込みして投稿が残ることを確認する。
- [ ] Storage BrowserのTablesでStudyLoopPostsに投稿があることを確認する。
- [ ] 個人情報のない画像を添付し、Blobコンテナーとサイトの両方で確認する。
- [ ] GitHub Actionsが成功し、mainへのpushで更新できることを確認する。
- [ ] 提出用requirements.mdのクラス・出席番号・氏名、実際のサイトURL・リポジトリURLを記入する。
- [ ] Teamsにrequirements.md・サイトURL・GitHub URLを提出する。

## 構成

```text
studyloop/
  app.py              Flask・投稿API・ストレージ接続
  requirements.txt    Pythonライブラリ一覧
  requirements.md     要件定義（公開用、氏名欄は空欄）
  README.md           この手順書
  .gitignore          秘密情報・ローカルデータ等を除外
  static/
    index.html        画面
    style.css         デザイン
    app.js            投稿・絞り込み・画像プレビュー
```

## 安全性と制限

公開の授業用試作であり、実際の未成年者向けサービスとしての運用には未対応です。アカウント、返信、通報画面、自動モデレーション、継続的な監視、レート制限は未実装。公開中は投稿コードを設定して試験利用者にのみ共有し、個人情報は投稿しないでください。管理者削除はADMIN_KEYを設定すると `DELETE /api/posts/<投稿ID>` と `X-Admin-Key` ヘッダーで利用可能（管理画面はなし）。

## 公式資料

- https://learn.microsoft.com/ja-jp/azure/app-service/configure-language-python
- https://learn.microsoft.com/ja-jp/azure/app-service/deploy-continuous-deployment?tabs=github
- https://learn.microsoft.com/ja-jp/azure/app-service/configure-common
- https://learn.microsoft.com/ja-jp/azure/storage/common/storage-account-keys-manage
