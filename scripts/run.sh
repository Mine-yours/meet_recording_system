#!/usr/bin/env sh
set -eu

export DISPLAY="${DISPLAY:-:99}"
export PULSE_SERVER="${PULSE_SERVER:-unix:/tmp/pulse/native}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/xdg}"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

# Start Xvfb for headless Chrome
Xvfb "$DISPLAY" -screen 0 1920x1080x24 >/tmp/xvfb.log 2>&1 &

# Start PulseAudio for virtual audio device (with UNIX socket)
if ! pulseaudio --check >/dev/null 2>&1; then
  pulseaudio --daemonize=yes --exit-idle-time=-1 --disallow-exit \
    --load="module-native-protocol-unix socket=/tmp/pulse/native" \
    --log-target=file:/tmp/pulseaudio.log || true
fi

# Fallback to system mode if still not running
if ! pulseaudio --check >/dev/null 2>&1; then
  pulseaudio --system --daemonize=yes --exit-idle-time=-1 --disallow-exit \
    --load="module-native-protocol-unix socket=/tmp/pulse/native" \
    --log-target=file:/tmp/pulseaudio.log || true
fi

sleep 1

# Create a virtual sink/source for ffmpeg input
if command -v pactl >/dev/null 2>&1; then
  # Ensure pactl uses the same PulseAudio server
  export PULSE_SERVER="${PULSE_SERVER:-unix:/tmp/pulse/native}"
  # Wait for PulseAudio to be ready
  i=0
  while [ "$i" -lt 5 ]; do
    if pactl info >/dev/null 2>&1; then
      break
    fi
    i=$((i + 1))
    sleep 1
  done

  pactl load-module module-null-sink sink_name=virtual_sink sink_properties=device.description=VirtualSink >/dev/null 2>&1 || true
  pactl set-default-sink virtual_sink >/dev/null 2>&1 || true
  pactl set-default-source virtual_sink.monitor >/dev/null 2>&1 || true

  # デバッグ用にソース一覧を保存
  pactl info >/app/recordings/pulse_info.txt 2>/dev/null || true
  sources="$(pactl list short sources 2>/dev/null || true)"
  echo "$sources" > /app/recordings/pulse_sources.txt 2>/dev/null || true

  # PULSE_SOURCEを自動設定
  pulse_source="$(echo "$sources" | awk -F '\t' '/virtual_sink\.monitor/ {print $2; exit}')"
  if [ -z "$pulse_source" ]; then
    pulse_source="$(echo "$sources" | awk -F '\t' '/\.monitor$/ {print $2; exit}')"
  fi
  if [ -z "$pulse_source" ]; then
    pulse_source="$(echo "$sources" | awk -F '\t' 'NF>=2 {print $2; exit}')"
  fi
  if [ -n "$pulse_source" ]; then
    export PULSE_SOURCE="$pulse_source"
  fi
fi

python /app/src/bot.py

