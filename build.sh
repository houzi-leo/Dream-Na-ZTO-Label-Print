#!/bin/bash
# 面单打印 APP 构建脚本
# 依赖：openjdk@17（brew）、gradle 8.9（~/tools/gradle-8.9）、Android SDK（~/Library/Android/sdk）
set -e

# 1) JDK 17（Temurin，手动下载解压到 ~/tools）
if [ -z "$JAVA_HOME" ]; then
  JDK_DIR=$(ls -d "$HOME"/tools/jdk-*/Contents/Home 2>/dev/null | head -1)
  if [ -n "$JDK_DIR" ]; then
    export JAVA_HOME="$JDK_DIR"
  else
    echo "✗ 找不到 ~/tools/jdk-*/Contents/Home，请先解压 Temurin JDK 17"
    exit 1
  fi
fi

# 2) Android SDK
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"

# 3) gradle 8.9（本地解压）
GRADLE_DIR="$HOME/tools/gradle-8.9"
if [ -x "$GRADLE_DIR/bin/gradle" ]; then
  export PATH="$GRADLE_DIR/bin:$PATH"
else
  echo "✗ 找不到 $GRADLE_DIR/bin/gradle，请先解压 gradle-8.9-bin.zip"
  exit 1
fi

export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"

echo "JAVA_HOME=$JAVA_HOME"
echo "ANDROID_HOME=$ANDROID_HOME"
java -version 2>&1 | head -1
gradle --version 2>&1 | grep -E "Gradle|JVM" | head -2

cd "$(dirname "$0")"
echo "=== 开始构建 assembleDebug ==="
gradle assembleDebug --no-daemon 2>&1 | tail -40
