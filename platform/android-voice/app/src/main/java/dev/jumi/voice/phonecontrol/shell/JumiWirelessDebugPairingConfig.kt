package dev.jumi.voice.phonecontrol.shell

/**
 * Pure Kotlin config validator & command builder for on-device Android
 * Wireless Debugging pairing (no root, no Shizuku, loopback-only).
 *
 * Compiles cleanly under pinned kotlinc 1.9.24 with zero Android SDK imports.
 */
data class JumiWirelessPairingConfig(
    val host: String = "127.0.0.1",
    val pairingPort: Int,
    val connectPort: Int,
    val pairingCode: String,
    val appPackage: String = "dev.jumi.voice",
)

object JumiWirelessDebugPairing {
    private val ALLOWED_HOSTS = setOf("127.0.0.1", "localhost", "::1")
    private val CODE_REGEX = Regex("^[0-9]{6}$")
    private val PKG_REGEX = Regex("^[a-zA-Z][a-zA-Z0-9_]*(\\.[a-zA-Z][a-zA-Z0-9_]*)+$")

    fun validate(config: JumiWirelessPairingConfig): Pair<Boolean, String> {
        val h = config.host.trim().lowercase()
        if (h !in ALLOWED_HOSTS) return false to "loopback_host_required"
        if (config.pairingPort !in 1..65535) return false to "invalid_pairing_port"
        if (config.connectPort !in 1..65535) return false to "invalid_connect_port"
        if (!CODE_REGEX.matches(config.pairingCode.trim())) return false to "invalid_pairing_code"
        if (!PKG_REGEX.matches(config.appPackage.trim())) return false to "invalid_package_name"
        return true to "valid"
    }

    /**
     * Builds the exact shell-uid app_process command run after loopback ADB
     * pairing succeeds. Never contains `su` or Shizuku commands.
     */
    fun buildHelperLaunchCommand(
        baseApkPath: String,
        appPackage: String,
        sessionToken: String,
    ): String? {
        if (baseApkPath.isBlank() || sessionToken.isBlank()) return null
        if (!PKG_REGEX.matches(appPackage.trim())) return null
        if (baseApkPath.any { it == ';' || it == '|' || it == '&' || it == '`' || it == '$' || it == '\n' }) {
            return null
        }
        if (sessionToken.any { !it.isLetterOrDigit() && it != '-' && it != '_' }) return null
        return "CLASSPATH='$baseApkPath' app_process /system/bin " +
            "dev.jumi.voice.phonecontrol.shell.JumiShellHelperMain " +
            "--package $appPackage --token $sessionToken"
    }
}
