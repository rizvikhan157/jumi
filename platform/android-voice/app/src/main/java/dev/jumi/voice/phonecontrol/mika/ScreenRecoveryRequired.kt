// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/safety/gate/ScreenRecoveryRequired.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. Logic untouched.

package dev.jumi.voice.phonecontrol.mika

/** 等待期间发生过锁屏周期:准备好的写屏动作按旧屏幕排的,先重读现在的屏幕再决定怎么做。 */
class ScreenRecoveryRequired : Exception()
