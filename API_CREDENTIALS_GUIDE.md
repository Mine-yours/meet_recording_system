# Google Meet API 認証情報の取得方法

このガイドでは、Google Meet APIを使用するために必要な認証情報（サービスアカウントのJSONキー）を取得する手順を説明します。

## 📋 前提条件

- Google アカウント（GmailアカウントでOK）
- Google Cloud Platform（GCP）へのアクセス権限

**注意**: Google Workspace（法人向け）のアカウントが必要な場合もあります。
個人のGmailアカウントでも試せますが、一部機能が制限される可能性があります。

## 🔧 ステップ1: Google Cloud Project を作成

1. [Google Cloud Console](https://console.cloud.google.com/) にアクセス
2. Google アカウントでログイン
3. 上部のプロジェクト選択ドロップダウンをクリック
4. 「新しいプロジェクト」をクリック
5. プロジェクト名を入力（例: `meet-recorder-bot`）
6. 「作成」をクリック

## 🔧 ステップ2: API を有効化

1. 左メニューから「APIとサービス」→「ライブラリ」を選択
2. 以下のAPIを検索して有効化：

### 必須API
- **Google Meet API**
  - 検索: `Google Meet API`
  - 「有効にする」をクリック

- **Google Workspace Events API**
  - 検索: `Google Workspace Events API`
  - 「有効にする」をクリック

## 🔧 ステップ3: サービスアカウントを作成

1. 左メニューから「IAMと管理」→「サービスアカウント」を選択
2. 上部の「+ サービスアカウントを作成」をクリック
3. 以下を入力：
   - **サービスアカウント名**: `meet-recorder-bot`（任意の名前）
   - **サービスアカウントID**: 自動生成される（そのままOK）
   - **説明**: `Google Meet録画Bot用のサービスアカウント`（任意）
4. 「作成して続行」をクリック

## 🔧 ステップ4: 権限を付与（オプション）

1. **ロール**を選択（この段階ではスキップ可能）
2. 必要に応じて以下を選択：
   - `Meet Service Account`（推奨）
   - または `meetings.space.readonly`（読み取り専用）
3. 「続行」→「完了」をクリック

## 🔧 ステップ5: 認証情報（JSONキー）をダウンロード

1. 作成したサービスアカウントをクリック
2. 「キー」タブを選択
3. 「キーを追加」→「新しいキーを作成」をクリック
4. **キーのタイプ**で「JSON」を選択
5. 「作成」をクリック
6. JSONファイルが自動的にダウンロードされます

**重要**: このJSONファイルは**秘密情報**です。他人に共有しないでください。

## 📁 ダウンロードされたJSONファイル

ダウンロードされたファイルは以下のような内容になっています：

```json
{
  "type": "service_account",
  "project_id": "your-project-id",
  "private_key_id": "...",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_email": "meet-recorder-bot@your-project-id.iam.gserviceaccount.com",
  "client_id": "...",
  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
  "token_uri": "https://oauth2.googleapis.com/token",
  ...
}
```

## 🔐 ステップ6: 認証情報を使用する

### 方法A: 環境変数で指定（推奨）

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/downloaded-credentials.json"
```

### 方法B: Dockerコンテナにマウント

```bash
docker run -it --rm \
  -e GOOGLE_APPLICATION_CREDENTIALS=/app/credentials.json \
  -v /path/to/downloaded-credentials.json:/app/credentials.json:ro \
  -e GMEET_LINK=... \
  -e GMAIL_USER_EMAIL=... \
  -e GMAIL_USER_PASSWORD=... \
  -v $PWD/recordings:/app/recordings \
  gmeet-recorder
```

### 方法C: run_recording.sh に追加

`run_recording.sh` を編集して、認証情報のパスを追加：

```bash
export GOOGLE_APPLICATION_CREDENTIALS="${GOOGLE_APPLICATION_CREDENTIALS:-./credentials.json}"
```

## ⚠️ トラブルシューティング

### 「APIが有効化されていません」エラー

- Google Cloud Consoleで、必要なAPIが有効になっているか確認
- プロジェクトが正しく選択されているか確認

### 「認証情報が見つかりません」エラー

- `GOOGLE_APPLICATION_CREDENTIALS` 環境変数が正しく設定されているか確認
- JSONファイルのパスが正しいか確認
- JSONファイルの読み取り権限があるか確認

### 「権限が不足しています」エラー

- サービスアカウントに必要なロールが付与されているか確認
- Google Workspace環境では、管理者による承認が必要な場合があります

## 🔗 参考リンク

- [Google Cloud Console](https://console.cloud.google.com/)
- [Google Meet API ドキュメント](https://developers.google.com/meet/api)
- [サービスアカウントの作成](https://cloud.google.com/iam/docs/creating-managing-service-accounts)
