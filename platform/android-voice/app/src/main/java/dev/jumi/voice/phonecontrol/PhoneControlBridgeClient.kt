package dev.jumi.voice.phonecontrol

/**
 * Unified Kotlin caller connecting JumiAccessibilityMonitorService,
 * JumiUsageAccessMonitor, Distraction Rules UI, and Voice Entry checks
 * to the Python PhoneControlBridge contract.
 *
 * Defaults stay DISABLED until the user explicitly enables permissions in Android Settings.
 * All actions respect revoke-all immediately.
 */
data class DistractionRuleUiState(
    val packageName: String,
    val label: String,
    val dailyLimitMinutes: Int,
    val usedMinutesToday: Int,
    val hardBlock: Boolean = true,
    val enabled: Boolean = true,
    val overrideActive: Boolean = false,
)

data class BridgeCommandPayload(
    val action: String,
    val targetPackage: String,
    val reason: String,
    val isPasswordField: Boolean = false,
    val parameters: Map<String, String> = emptyMap(),
)

class PhoneControlBridgeClient(
    private val dispatchToPython: (BridgeCommandPayload) -> Pair<Boolean, String>,
) {
    @Volatile
    var permissions: PhoneControlPermissions = PhoneControlPermissions()
        private set

    private val rules = mutableMapOf<String, DistractionRuleUiState>()

    fun distractionRules(): List<DistractionRuleUiState> = rules.values.toList()

    fun updatePermissions(next: PhoneControlPermissions) {
        permissions = next
    }

    fun revokeAll(): Pair<Boolean, String> {
        permissions = permissions.revokeAll()
        return dispatchToPython(
            BridgeCommandPayload(
                action = "revoke_all",
                targetPackage = "*",
                reason = "User revoked all phone control permissions",
            ),
        )
    }

    fun submitAccessibilityAction(
        action: String,
        targetPackage: String,
        reason: String,
        isPasswordField: Boolean,
        parameters: Map<String, String> = emptyMap(),
    ): Pair<Boolean, String> {
        val (ok, policyReason) = JumiPhoneControlPolicy.canPerformAccessibilityAction(
            permissions = permissions,
            isPasswordNode = isPasswordField,
            planApproved = reason.isNotBlank(),
            actionLabel = parameters["action_label"],
        )
        if (!ok) return false to policyReason
        return dispatchToPython(
            BridgeCommandPayload(
                action = action,
                targetPackage = targetPackage,
                reason = reason,
                isPasswordField = isPasswordField,
                parameters = parameters,
            ),
        )
    }

    /**
     * One hidden-screen command that drives 1..4 agents on their own queues.
     * Revocation fails closed here and again on every agent step; the payload
     * shape is validated by [JumiPhoneCommandCodec] before any agent starts.
     */
    fun submitParallelCommand(parameters: Map<String, String>): Pair<Boolean, String> {
        if (permissions.revoked) return false to "permissions_revoked"
        return dispatchToPython(
            BridgeCommandPayload(
                action = "phone_parallel_command",
                targetPackage = "*",
                reason = "Owner-dispatched parallel hidden-screen command",
                parameters = parameters,
            ),
        )
    }

    fun setDistractionRule(rule: DistractionRuleUiState): Pair<Boolean, String> {
        if (permissions.revoked) return false to "permissions_revoked"
        rules[rule.packageName] = rule
        return dispatchToPython(
            BridgeCommandPayload(
                action = "configure_distraction_rule",
                targetPackage = rule.packageName,
                reason = "User configured distraction limit",
                parameters = mapOf(
                    "daily_limit_minutes" to rule.dailyLimitMinutes.toString(),
                    "hard_block" to rule.hardBlock.toString(),
                    "enabled" to rule.enabled.toString(),
                ),
            ),
        )
    }

    fun requestSessionOverride(
        packageName: String,
        durationMinutes: Int,
        reason: String,
        userConfirmed: Boolean,
    ): Pair<Boolean, String> {
        if (permissions.revoked) return false to "permissions_revoked"
        if (!userConfirmed) return false to "user_confirmation_required"
        if (durationMinutes !in 1..120 || reason.isBlank()) return false to "invalid_override_request"
        return dispatchToPython(
            BridgeCommandPayload(
                action = "request_distraction_override",
                targetPackage = packageName,
                reason = reason,
                parameters = mapOf("duration_minutes" to durationMinutes.toString()),
            ),
        )
    }
}
