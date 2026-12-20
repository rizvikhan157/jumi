package dev.jumi.voice.phonecontrol

import android.content.Context
import android.content.Intent
import android.provider.Settings

/**
 * Policy & Settings-guidance helper for deep phone control.
 *
 * Defaults:
 * - AccessibilityService: DISABLED by default
 * - UsageAccess: DISABLED by default
 * - MediaProjection: requires explicit per-session consent
 * - Never silent-enables; never collects passwords; fully revocable anytime.
 */
data class PhoneControlPermissions(
    val accessibilityEnabled: Boolean = false,
    val usageAccessEnabled: Boolean = false,
    val overlayPermissionGranted: Boolean = false,
    val mediaProjectionSessionConsent: Boolean = false,
    val revoked: Boolean = false,
) {
    fun revokeAll(): PhoneControlPermissions = PhoneControlPermissions(
        accessibilityEnabled = false,
        usageAccessEnabled = false,
        overlayPermissionGranted = false,
        mediaProjectionSessionConsent = false,
        revoked = true,
    )
}

object JumiPhoneControlPolicy {
    const val ON_DEVICE_ONLY = true

    fun accessibilitySettingsIntent(): Intent =
        Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    fun usageAccessSettingsIntent(): Intent =
        Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    fun overlaySettingsIntent(context: Context): Intent =
        Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    fun canPerformAccessibilityAction(
        permissions: PhoneControlPermissions,
        isPasswordNode: Boolean,
        planApproved: Boolean,
        actionLabel: String? = null,
    ): Pair<Boolean, String> {
        if (permissions.revoked) return false to "permissions_revoked"
        if (!planApproved) return false to "missing_typed_plan"
        if (!permissions.accessibilityEnabled) return false to "accessibility_service_disabled_enable_in_settings"
        if (isPasswordNode) return false to "password_field_blocked"
        // Mika rule (ConfirmationGate.declare: pay is never approved here, it goes
        // to user takeover): a pay/order action label stops the agent before the
        // tap. The gate class itself is not seated (its dependency chain pulls in
        // Mika's core session/tool/serialization layer); see THIRD_PARTY_NOTICES.md.
        if (isPaymentActionLabel(actionLabel)) return false to "payment_action_needs_user_takeover"
        return true to "allowed"
    }

    /** True when a node label reads as a pay/order/submit-money action. Case/space-insensitive. */
    fun isPaymentActionLabel(label: String?): Boolean {
        val n = label?.lowercase()?.trim().orEmpty()
        if (n.isEmpty()) return false
        if (n == "pay") return true
        val phrases = listOf(
            "pay now", "checkout", "place order", "buy now", "confirm payment",
            "complete payment", "make payment", "pay bill", "send money",
            "支付", "付款", "结账", "下单", "购买",
        )
        return phrases.any { it in n }
    }
}
