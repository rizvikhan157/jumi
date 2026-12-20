// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/action/ConfirmDecision.kt: package renamed; ToolDispatcher/Verb/Origin/ApprovalPolicy/RiskJudge layer dropped (not seated) - judge core rewired to seated ConfirmationGate + IrreversibleDetector + JumiPhoneControlPolicy payment-label stop; Decision sealed interface kept; this header added.

package dev.jumi.voice.phonecontrol.mika


import dev.jumi.voice.phonecontrol.JumiPhoneControlPolicy
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Approval outcome for one action before execution. */
sealed interface Decision {
    /** No judgement needed, or already granted (incl. matched one-time user consent for payment). */
    data object Clear : Decision
    /** Allowed, but the tapped element was not identified: leave a trace in the run record. */
    data class Traced(val detail: String) : Decision
    /** Tapped element not identified; this source must not tap blind. */
    data object Unresolved : Decision
    /** Needs the user's one-time consent for this step (spending, or a declared ask). */
    data class Required(val hit: Irreversible, val ask: ConfirmationRequest? = null) : Decision
    /** Consent exists but does not match this step; that consent is spent. */
    data class Mismatch(val hit: Irreversible, val reason: String) : Decision
    /** Spending with no user reachable this run: refuse outright. */
    data class Denied(val hit: Irreversible) : Decision
    /** Acts on Jumi's own app surface: never do it. */
    data object OwnApp : Decision
}

/**
 * Jumi-local confirm judge: the seated Mika ConfirmationGate plus
 * IrreversibleDetector, gated by JumiPhoneControlPolicy's payment-label stop.
 * Upstream ConfirmDecision sat inside Mika's ToolDispatcher (gateTarget, verb,
 * origin policy, approval settings, risk judge, recorder); none of that run
 * layer is seated in Jumi, so this adapter keeps the same Decision outcomes
 * and the same stop-before-pay rule through JumiPhoneSessions' gate instead.
 * Pay declarations are never agent-approved: ConfirmationGate returns
 * Unsupported for pay, and the payment label stops here as Denied.
 */
class JumiConfirmDecision(
    private val gate: ConfirmationGate?,
    private val selfPackage: String? = null,
) {
    /** Site/app of the last outward (send/submit) step judged, for pacing. */
    var outwardSite: String? = null
        private set

    fun judgeLabel(label: String?, snapshot: ScreenSnapshot?, step: Int = 0): Decision {
        outwardSite = null
        if (snapshot != null && selfPackage != null && snapshot.packageName == selfPackage) {
            return Decision.OwnApp
        }
        val text = label?.trim().orEmpty()
        if (JumiPhoneControlPolicy.isPaymentActionLabel(text)) {
            val hit = Irreversible(IrrevAction.pay, text.take(60))
            return Decision.Denied(hit)
        }
        if (snapshot != null && text.isNotEmpty()) {
            val args = buildJsonObject { put("target", text) }
            val hit = IrreversibleDetector.classify(GateTarget.Tap, args, snapshot)
            if (hit != null) {
                outwardSite = if (hit.action == IrrevAction.send || hit.action == IrrevAction.submit) {
                    snapshot.packageName
                } else null
                if (hit.action == IrrevAction.pay) return Decision.Denied(hit)
                val g = gate ?: return Decision.Required(hit)
                return when (val p = g.permits(hit, snapshot, step)) {
                    is Permit.Allowed -> Decision.Clear
                    is Permit.NoGrant -> Decision.Required(hit)
                    is Permit.Mismatch -> Decision.Mismatch(hit, p.reason)
                }
            }
        }
        return Decision.Clear
    }

    /** Judge a declared pay action exactly like JumiPhoneSessions does. */
    fun judgePayDeclaration(label: String, foregroundApp: String?): Decision {
        val req = ConfirmationRequest(
            action = IrrevAction.pay,
            target = label.take(60),
            content = label.take(60),
            amount = null,
            app = foregroundApp ?: "",
        )
        val declared = gate?.declare(req, foregroundApp)
        return if (declared == DeclareResult.Unsupported) {
            Decision.Denied(Irreversible(IrrevAction.pay, label.take(60)))
        } else {
            Decision.Required(Irreversible(IrrevAction.pay, label.take(60)), req)
        }
    }
}
