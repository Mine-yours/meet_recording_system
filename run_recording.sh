#!/bin/bash

# Google Meet録画Bot実行スクリプト
# 使用方法: ./run_recording.sh

# 環境変数の設定（必要に応じて変更してください）
GMEET_LINK="${GMEET_LINK:-https://meet.google.com/xru-guwz-ros}"
GMAIL_USER_EMAIL="${GMAIL_USER_EMAIL:-}"
GMAIL_USER_PASSWORD="${GMAIL_USER_PASSWORD:-}"
DURATION_IN_MINUTES="${DURATION_IN_MINUTES:-1}"
MAX_WAIT_TIME_IN_MINUTES="${MAX_WAIT_TIME_IN_MINUTES:-5}"

# 必須環境変数のチェック
if [ -z "$GMAIL_USER_EMAIL" ] || [ -z "$GMAIL_USER_PASSWORD" ]; then
    echo "エラー: GMAIL_USER_EMAIL と GMAIL_USER_PASSWORD を設定してください"
    echo ""
    echo "実行例:"
    echo "  export GMAIL_USER_EMAIL='your-email@gmail.com'"
    echo "  export GMAIL_USER_PASSWORD='your-password'"
    echo "  ./run_recording.sh"
    echo ""
    echo "または、環境変数を直接指定:"
    echo "  GMAIL_USER_EMAIL='your-email@gmail.com' GMAIL_USER_PASSWORD='your-password' ./run_recording.sh"
    exit 1
fi

# recordingsディレクトリの作成
mkdir -p recordings

# Dockerコンテナの実行
docker run -it --rm \
  --platform linux/amd64 \
  -e GMEET_LINK="$GMEET_LINK" \
  -e GMAIL_USER_EMAIL="$GMAIL_USER_EMAIL" \
  -e GMAIL_USER_PASSWORD="$GMAIL_USER_PASSWORD" \
  -e DURATION_IN_MINUTES="$DURATION_IN_MINUTES" \
  -e MAX_WAIT_TIME_IN_MINUTES="$MAX_WAIT_TIME_IN_MINUTES" \
  -v "$PWD/recordings:/app/recordings" \
  gmeet-recorder
