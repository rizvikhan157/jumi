// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/MainSplashSkip.kt: package renamed; ScreenAccessibility event-clock trigger dropped (main-display event bus not seated as Mika service) - scan-and-tap core kept over SplashScan/ScreenPort, remembered ids via seated SplashMemory; this header added.

package dev.jumi.voice.phonecontrol.mika


/**
 * Main-display splash skipper: scan the current screen for a skip control
 * and tap it once, through the permission-gated port. Upstream also watched
 * accessibility window events on Mika's service to react the moment a splash
 * appeared; that event trigger is deferred with ScreenAccessibility (the
 * seated JumiAccessibilityMonitorService owns main-display events), so this
 * adapter is poll-on-demand only.
 */
internal class MainSplashSkip(
    private val port: ScreenPort,
    private val memory: SplashMemory = SplashMemory.None,
) {
    private val scan = SplashScan(port, memory)

    /** True when a skip control was found and tapped successfully. */
    suspend fun maybeSkip(thorough: Boolean = false): Boolean {
        val result = scan.scan(thorough) ?: return false
        val first = result.nodes.firstOrNull() ?: return false
        return scan.click(first.key)
    }
}
