# Google Meet API セットアップガイド

このシステムは、Google Meet APIを使用して会議終了を検知することができます。
HTML判定よりも正確で、言語に依存しない検知が可能です。

## 前提条件

- Google Workspace アカウント（Google Meet APIを使用するため）
- Google Cloud Project へのアクセス権限

## セットアップ手順

### 1. Google Cloud Project の作成

1. [Google Cloud Console](https://console.cloud.google.com/) にアクセス
2. 新しいプロジェクトを作成するか、既存のプロジェクトを選択

### 2. APIの有効化

以下のAPIを有効化します：

1. [Google Meet API](https://console.cloud.google.com/apis/library/meet.googleapis.com)
2. [Google Workspace Events API](https://console.cloud.google.com/apis/library/workspaceevents.googleapis.com)

### 3. サービスアカウントの作成

1. [サービスアカウントの作成](https://console.cloud.google.com/iam-admin/serviceaccounts)
2. サービスアカウントを作成（名前は任意、例: `meet-recorder-bot`）
3. サービスアカウントに以下のロールを付与：
   - `Meet Service Account`
   - または最小権限として `meetings.space.readonly`

### 4. 認証情報のダウンロード

1. 作成したサービスアカウントを選択
2. 「キー」タブ → 「キーを追加」 → 「JSONを作成」
3. ダウンロードしたJSONファイルを保存（例: `credentials.json`）

### 5. 認証情報の配置

ダウンロードしたJSONファイルを以下のいずれかの方法で配置：

#### 方法A: 環境変数で指定（推奨）

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/credentials.json"
```

#### 方法B: Dockerコンテナにマウント

```bash
docker run -it --rm \
  -e GOOGLE_APPLICATION_CREDENTIALS=/app/credentials.json \
  -v /path/to/credentials.json:/app/credentials.json:ro \
  ...
```

### 6. Workspace管理者による承認（必要に応じて）

Google Workspace環境では、管理者による承認が必要な場合があります。
詳細は [Google Workspace Events API ドキュメント](https://developers.google.com/workspace/events/guides/events-meet) を参照してください。

## 使用方法

認証情報が設定されていれば、システムは自動的にAPIベースの終了検知を使用します。

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/credentials.json"
export GMAIL_USER_EMAIL='your-email@gmail.com'
export GMAIL_USER_PASSWORD='your-password'
./run_recording.sh
```

## フォールバック動作

APIが利用できない場合（認証情報がない、APIが無効など）、
システムは自動的にHTML判定にフォールバックします。

## トラブルシューティング

### API エラーが発生する場合

1. **認証情報のパスを確認**
   ```bash
   echo $GOOGLE_APPLICATION_CREDENTIALS
   ```

2. **APIが有効化されているか確認**
   - [Google Cloud Console](https://console.cloud.google.com/apis/library) で確認

3. **サービスアカウントの権限を確認**
   - 必要なロールが付与されているか確認

### 会議終了が検知されない場合

- APIベースの検知は **ポーリング方式**（10秒ごとにチェック）を使用しています
- 会議が終了してから最大10秒の遅延が発生する可能性があります
- よりリアルタイムな検知が必要な場合は、Google Workspace Events API の Pub/Sub 統合を検討してください
