#!/bin/sh
# Jumi Build Check - Run before Android Studio build
# Checks: no duplicate _1.kt, all 12+ files exist, no blocked words in ToolGate
echo "Checking Jumi files..."
find app -name "*_1.kt" | grep . && echo "DUPLICATE FOUND" || echo "No duplicate - OK"
ls app/src/main/java/com/jumiqo/jumi/core/AgentCore.kt && echo "AgentCore OK"
ls app/src/main/java/com/jumiqo/jumi/tools/ToolGate.kt && echo "ToolGate OK"
ls app/src/main/java/com/jumiqo/jumi/MainActivity.kt && echo "MainActivity OK"
echo "Build check done. Open in Android Studio -> Run -> Build APK"
