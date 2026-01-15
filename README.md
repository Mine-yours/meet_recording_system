# ASR用Google Meet 録画Bot（録画保存まで）

このリポジトリは、Google MeetにBotアカウントで参加し、会議を録画して
`recordings/output.mp4` に保存するところまでを行います。ASR以降は別GPUマシンで実行する前提です。

**新機能**: Google Meet APIを使用した会議終了検知機能を追加しました（HTML判定に依存しません）。
詳細は [README_API_SETUP.md](README_API_SETUP.md) を参照してください。

参考: https://www.gladia.io/blog/how-to-build-a-google-meet-bot-for-recording-and-video-transcription

## 主な機能

- ✅ Google Meetへの自動参加（Botとして）
- ✅ 自動録画（画面 + 音声）
- ✅ **APIベースの会議終了検知**（HTML判定はフォールバック）
- ✅ 録画ファイルとメタデータの自動保存

## 使い方（最小構成）

1) 必要な環境変数を用意する

```
GMEET_LINK=https://meet.google.com/xxx-xxxx-xxx
GMAIL_USER_EMAIL=bot_account@gmail.com
GMAIL_USER_PASSWORD=your_password
DURATION_IN_MINUTES=60
MAX_WAIT_TIME_IN_MINUTES=5
RECORDINGS_DIR=/app/recordings
```

2) Dockerビルド

```
docker build -t gmeet-recorder .
```

3) 実行（録画データ保存）

```
docker run -it --rm \
  -e GMEET_LINK=... \
  -e GMAIL_USER_EMAIL=... \
  -e GMAIL_USER_PASSWORD=... \
  -e DURATION_IN_MINUTES=60 \
  -e MAX_WAIT_TIME_IN_MINUTES=5 \
  -v $PWD/recordings:/app/recordings \
  gmeet-recorder
```

## 出力

- `recordings/output.mp4` : 録画ファイル
- `recordings/recording_meta.json` : メタ情報（開始/終了時刻など）

## 注意

- Googleのログインフローは頻繁に変更されます。2段階認証などがある場合は
  Bot用アカウントを別途準備してください。
- Meet UIの文言は言語設定により変わるため、参加ボタンが見つからない場合があります。

