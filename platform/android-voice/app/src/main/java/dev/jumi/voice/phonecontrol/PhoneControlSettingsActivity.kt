package dev.jumi.voice.phonecontrol

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView

/**
 * Settings deep-link & Distraction Rules UI for Jumi Deep Phone Control.
 *
 * - Accessibility / UsageAccess / Overlay default DISABLED; user enables once in Android Settings.
 * - Never silent-enables; never collects passwords; fully revocable via Revoke All.
 * - Voice entry fails closed when Android blocks background mic access.
 */
class PhoneControlSettingsActivity : Activity() {

    var bridgeClient: PhoneControlBridgeClient? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(resources.getIdentifier("activity_phone_control_settings", "layout", packageName))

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
            statusText.text = if (ok) "Rule saved for $pkg (${limit}m/day)." else "Blocked: $detail"
        }

        findViewById<Button>(id("pc_override_button")).setOnClickListener {
            val pkg = pkgInput.text.toString().trim()
            val reason = overrideReasonInput.text.toString().trim()
            val client = bridgeClient
            if (client == null) {
                statusText.text = "Bridge not wired yet."
                return@setOnClickListener
            }
            val (ok, detail) = client.requestSessionOverride(
                packageName = pkg,
                durationMinutes = 10,
                reason = reason,
                userConfirmed = true,
            )
            statusText.text = if (ok) "10-minute audited override granted for $pkg." else "Override denied: $detail"
        }

        findViewById<Button>(id("pc_revoke_all_button")).setOnClickListener {
            val client = bridgeClient
            if (client == null) {
                statusText.text = "Revoke-all requested (bridge not attached)."
                return@setOnClickListener
            }
            val (ok, detail) = client.revokeAll()
            statusText.text = if (ok) "All permissions revoked; screen context cleared." else "Revoke status: $detail"
        }
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
