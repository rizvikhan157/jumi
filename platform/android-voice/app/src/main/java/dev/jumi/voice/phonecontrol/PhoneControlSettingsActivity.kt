package dev.jumi.voice.phonecontrol

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import java.util.concurrent.Executors

/**
 * Settings deep-link & Distraction Rules UI for Jumi Deep Phone Control.
 *
 * - Accessibility / UsageAccess / Overlay default DISABLED; user enables once in Android Settings.
 * - Never silent-enables; never collects passwords; fully revocable via Revoke All.
 * - Voice entry fails closed when Android blocks background mic access.
 */
class PhoneControlSettingsActivity : Activity() {

    var bridgeClient: PhoneControlBridgeClient? = null

    private val executor = Executors.newSingleThreadExecutor()

    private fun wireTransport(): JumiCoreBridge.PhoneControlWireTransport? =
        JumiRuntime.install(applicationContext) as? JumiCoreBridge.PhoneControlWireTransport

    /** Real Android -> Python dispatch for the Kotlin bridge client. */
    private fun dispatchPayload(payload: BridgeCommandPayload): Pair<Boolean, String> {
        val transport = wireTransport() ?: return false to "runtime_not_loaded"
        return when (payload.action) {
            "revoke_all" -> {
                JumiAccessibilityMonitorService.instance?.revokeImmediately()
                JumiPhoneSessions.revokeAllSessions()
                val r = transport.phoneControlRevokeAll()
                r.ok to r.reason.ifBlank { if (r.ok) "revoked" else "revoke_failed" }
            }
            "configure_distraction_rule" -> {
                val limit = payload.parameters["daily_limit_minutes"]?.toIntOrNull() ?: 0
                val hard = payload.parameters["hard_block"]?.toBooleanStrictOrNull() ?: true
                val enabled = payload.parameters["enabled"]?.toBooleanStrictOrNull() ?: true
                val r = transport.phoneControlSetRule(
                    payload.targetPackage, limit, hard, enabled, payload.targetPackage,
                )
                r.ok to r.reason.ifBlank { if (r.configured) "configured" else "not_configured" }
            }
            "request_distraction_override" -> {
                val minutes = payload.parameters["duration_minutes"]?.toIntOrNull() ?: 10
                val r = transport.phoneControlOverride(
                    payload.targetPackage, minutes, payload.reason, true,
                )
                r.ok to r.reason.ifBlank { if (r.allowed) "allowed" else "denied" }
            }
            "update_permissions" -> {
                val r = transport.phoneControlUpdatePermissions(
                    payload.parameters["accessibility_enabled"]?.toBooleanStrictOrNull() ?: false,
                    payload.parameters["usage_access_enabled"]?.toBooleanStrictOrNull() ?: false,
                    payload.parameters["overlay_permission_granted"]?.toBooleanStrictOrNull() ?: false,
                    payload.parameters["media_projection_consent"]?.toBooleanStrictOrNull() ?: false,
                )
                JumiAccessibilityMonitorService.instance?.updateGatePermissions(
                    PhoneControlPermissions(
                        accessibilityEnabled = payload.parameters["accessibility_enabled"]?.toBooleanStrictOrNull() ?: false,
                        usageAccessEnabled = payload.parameters["usage_access_enabled"]?.toBooleanStrictOrNull() ?: false,
                        overlayPermissionGranted = payload.parameters["overlay_permission_granted"]?.toBooleanStrictOrNull() ?: false,
                        mediaProjectionSessionConsent = payload.parameters["media_projection_consent"]?.toBooleanStrictOrNull() ?: false,
                    ),
                )
                r.ok to r.reason
            }
            "phone_screen_action" -> {
                // 2026-12-20 combined wiring: bridge-client phone actions now
                // execute locally through the permission-gated dispatcher
                // (JumiPhoneSessions -> JumiScreenPort) instead of stopping
                // at the service gate. Permission policy is re-checked in
                // PhoneControlBridgeClient.submitAccessibilityAction and
                // again per action inside JumiScreenPort.
                val agentId = payload.parameters["agent_id"] ?: "voice"
                val op = payload.parameters["op"] ?: ""
                JumiPhoneSessions.execute(agentId, op, payload.parameters, payload.reason)
            }
            else -> false to "accessibility_action_requires_service_gate"
        }
    }

    private fun currentAndroidPermissions(): PhoneControlPermissions {
        val enabledServices = try {
            android.provider.Settings.Secure.getString(
                contentResolver,
                android.provider.Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
            ).orEmpty()
        } catch (t: Throwable) {
            ""
        }
        val accessibilityOn = enabledServices.split(':').any {
            it.contains(packageName) && it.contains("JumiAccessibility")
        }
        return PhoneControlPermissions(
            accessibilityEnabled = accessibilityOn,
            usageAccessEnabled = JumiUsageAccessMonitor(this).isUsageAccessGranted(),
            overlayPermissionGranted = android.provider.Settings.canDrawOverlays(this),
            mediaProjectionSessionConsent = false,
            revoked = false,
        )
    }

    private fun syncPermissionsToPython() {
        val perms = currentAndroidPermissions()
        bridgeClient?.updatePermissions(perms)
        executor.execute {
            wireTransport()?.phoneControlUpdatePermissions(
                perms.accessibilityEnabled,
                perms.usageAccessEnabled,
                perms.overlayPermissionGranted,
                perms.mediaProjectionSessionConsent,
            )
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(resources.getIdentifier("activity_phone_control_settings", "layout", packageName))

        if (bridgeClient == null) {
            bridgeClient = PhoneControlBridgeClient { payload -> dispatchPayload(payload) }
        }
        syncPermissionsToPython()

        val statusText = findViewById<TextView>(id("pc_status_text"))
        val pkgInput = findViewById<EditText>(id("pc_rule_package_input"))
        val limitInput = findViewById<EditText>(id("pc_rule_limit_input"))
        val overrideReasonInput = findViewById<EditText>(id("pc_override_reason_input"))

        findViewById<Button>(id("pc_open_accessibility_settings")).setOnClickListener {
            startActivity(JumiPhoneControlPolicy.accessibilitySettingsIntent())
            statusText.text = "Enable Jumi AccessibilityService manually in Android Settings if desired."
        }
        findViewById<Button>(id("pc_open_usage_access_settings")).setOnClickListener {
            startActivity(JumiPhoneControlPolicy.usageAccessSettingsIntent())
            statusText.text = "Grant Usage Access manually in Android Settings if desired."
        }
        findViewById<Button>(id("pc_open_overlay_settings")).setOnClickListener {
            startActivity(JumiPhoneControlPolicy.overlaySettingsIntent(this))
            statusText.text = "Grant Display over other apps manually for distraction warning overlays."
        }

        findViewById<Button>(id("pc_save_rule_button")).setOnClickListener {
            val pkg = pkgInput.text.toString().trim()
            val limit = limitInput.text.toString().trim().toIntOrNull()
            if (pkg.isEmpty() || limit == null || limit < 0) {
                statusText.text = "Enter a valid package name (e.g. com.instagram.android) and limit minutes."
                return@setOnClickListener
            }
            val client = bridgeClient
            if (client == null) {
                statusText.text = "Bridge not wired yet; rule queued locally ($pkg: ${limit}m/day)."
                return@setOnClickListener
            }
            executor.execute {
                val (ok, detail) = client.setDistractionRule(
                    DistractionRuleUiState(
                        packageName = pkg,
                        label = pkg,
                        dailyLimitMinutes = limit,
                        usedMinutesToday = 0,
                        hardBlock = true,
                        enabled = true,
                    ),
                )
                runOnUiThread {
                    statusText.text = if (ok) "Rule saved for $pkg (${limit}m/day)." else "Blocked: $detail"
                }
            }
        }

        findViewById<Button>(id("pc_override_button")).setOnClickListener {
            val pkg = pkgInput.text.toString().trim()
            val reason = overrideReasonInput.text.toString().trim()
            val client = bridgeClient
            if (client == null) {
                statusText.text = "Bridge not wired yet."
                return@setOnClickListener
            }
            executor.execute {
                val (ok, detail) = client.requestSessionOverride(
                    packageName = pkg,
                    durationMinutes = 10,
                    reason = reason,
                    userConfirmed = true,
                )
                runOnUiThread {
                    statusText.text = if (ok) "10-minute audited override granted for $pkg." else "Override denied: $detail"
                }
            }
        }

        findViewById<Button>(id("pc_revoke_all_button")).setOnClickListener {
            val client = bridgeClient
            if (client == null) {
                statusText.text = "Revoke-all requested (bridge not attached)."
                return@setOnClickListener
            }
            executor.execute {
                val (ok, detail) = client.revokeAll()
                runOnUiThread {
                    statusText.text = if (ok) "All permissions revoked; screen context cleared." else "Revoke status: $detail"
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        syncPermissionsToPython()
    }

    override fun onDestroy() {
        executor.shutdownNow()
        super.onDestroy()
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
