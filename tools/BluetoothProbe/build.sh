#!/bin/bash
# 382W 协议测试工具构建脚本
set -e

JDK_DIR=$(ls -d "$HOME"/tools/jdk-*/Contents/Home 2>/dev/null | head -1)
if [ -z "$JDK_DIR" ]; then
  echo "✗ 找不到 ~/tools/jdk-*/Contents/Home"
  exit 1
fi
export JAVA_HOME="$JDK_DIR"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
export PATH="$HOME/tools/gradle-8.9/bin:$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"

cd "$(dirname "$0")"
echo "JAVA_HOME=$JAVA_HOME"
echo "=== assembleDebug ==="
gradle assembleDebug --no-daemon 2>&1 | tail -40
