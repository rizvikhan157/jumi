package dev.jumi.voice

import android.content.Context
import android.util.Log
import java.io.File

/** Built-in default relay: free Cloudflare Worker forwarding opaque packets only. Owner prefs override; Python validates and refuses invalid values. */
const val DEFAULT_RELAY_ENDPOINT = "https://jumi-relay.rizvikhan157.workers.dev"

/**
 * Bridge from the voice session to the local jumi_core plan pipeline.
 *
 * ## What this class is NOT allowed to do
 *
 * It never builds a plan, never chooses a tool, never checks a permission and never
 * performs a side effect. Planning, permission binding, execution, postcondition
 * verification and the JSONL audit log all live in `jumi_core` (M1/M2/M3). This
 * class only carries a transcript in and a rendered reply out.
 *
 * ## Why there is a process boundary
 *
 * The Python `jumi_core` runtime is the authoritative implementation of the security
 * contract. Re-implementing that contract in Kotlin would create a second, weaker
 * copy — exactly the outcome the M4 requirements forbid. So the Android app talks to
 * the runtime over a strictly-typed local call that returns the same
 * `VoiceReply` fields the Python `VoiceBridge` produces.
 *
 * ## Transport status (honest)
 *
 * The runtime is bundled for on-device execution (Chaquopy or an equivalent embedded
 * CPython). [VoiceTransport] is the seam. If no runtime is available the bridge
 * reports [Result.Unavailable] and the session says so out loud — it never pretends
 * to have executed anything.
 */
class JumiCoreBridge(private val context: Context) {

    /** Sealed result mirroring `jumi_core.voice_bridge.VoiceReply`. */
    sealed class Result {
        abstract val spoken: String
        abstract val state: JumiState

        /** The runtime executed (or verified) the request. */
        data class Ok(
            override val spoken: String,
            // Contextual-navigation destination label from the hub
            // wire (closed set: "pocket_runtime", "jumi_network";
            // empty elsewhere). The chat host opens the matching
            // existing screen; nothing here runs or connects.
            val navigation: String = "",
        ) : Result() {
            override val state: JumiState = JumiState.READY
        }

        /** A sensitive action is deferred pending fresh local confirmation. */
        data class NeedsApproval(override val spoken: String, val token: String) : Result() {
            override val state: JumiState = JumiState.NEEDS_APPROVAL
        }

        /** The runtime refused or blocked the request. Nothing happened. */
        data class Refused(override val spoken: String, val reason: String) : Result() {
            override val state: JumiState = JumiState.READY
        }

        /** No runtime is wired up; task execution genuinely is not available. */
        data class Unavailable(override val spoken: String) : Result() {
            override val state: JumiState = JumiState.UNAVAILABLE
        }
    }

    /** Implemented by whatever embeds the `jumi_core` runtime on this device. */
    interface VoiceTransport {
        /**
         * Plan and possibly execute [command] (wake phrase already stripped).
         *
         * @param locked true when the device is locked. The runtime refuses write
         *   operations on a locked device; this flag only ever narrows, never widens.
         */
        fun handle(command: String, locked: Boolean): TransportReply

        /** Execute a previously deferred action after explicit confirmation. */
        fun confirm(token: String, locked: Boolean): TransportReply

        /** Discard a deferred action. */
        fun decline(token: String): TransportReply
    }

    /** Wire format of one runtime reply. Field names match the Python dataclass. */
    data class TransportReply(
        val spoken: String,
        val status: String,
        val pendingToken: String? = null,
        // Hub contextual-navigation destination label (closed set,
        // empty when the reply navigates nowhere). Wire key:
        // "navigation" in the Python reply dict.
        val navigation: String = "",
    )

    /**
     * Wire format of one slice-53 shared-project lifecycle result.
     * Content-free by construction: ids, state and booleans only -
     * never synced entry text or other private data. Field names
     * match the Python lifecycle dict keys (`ok`/`reason`/`flow_id`/
     * `project_id`/`state`/`grant_present`, plus `entry_id` on sync / owner-forget
     * and `grant_id` on grant / single-grant revoke; slice-58 pairing replies add
     * `pairing_id`/`kind`/`envelope`, where `envelope` is the signed-envelope
     * handoff payload (QR/file/copy) and null elsewhere). The lifecycle runs only when a
     * Kotlin host invokes a wrapper by name; transcript text never
     * reaches it.
     */
    data class SharedProjectReply(
        val ok: Boolean,
        val reason: String,
        val flowId: String = "",
        val projectId: String = "",
        val state: String = "",
        val grantPresent: Boolean = false,
        val entryId: Int? = null,
        val grantId: String? = null,
        val pairingId: String = "",
        val kind: String = "",
        val envelope: String? = null,
        // Slice 65: metadata-only shared-activity timeline text
        // (ids/state from the existing audit books; empty elsewhere).
        val timelineText: String = "",
    )

    /**
     * Slice 59: the shared-project / pairing caller seam.
     *
     * The sixteen slice 53-60 host wrappers declared once, with
     * their defaults, so the app UI can invoke them through the
     * transport `JumiRuntime.install` returns - on the direct
     * Chaquopy host and on the reflective host alike, without the
     * caller depending on either concrete runtime type. Both
     * hosts implement this interface with `override` and carry no
     * defaults of their own any more.
     *
     * Host-invoked only: a caller hands ids and envelope text in
     * and gets the content-free [SharedProjectReply] back, where
     * `envelope` is the one signed-envelope handoff payload.
     * Nothing here is reachable from transcript text. Slice 64 adds
     * the LAN wrappers below; manual handoff stays the fallback and
     * every gate downstream stays in Python either way.
     */
    /**
     * Slice 99: pairing-link validate reply (Slice 96 bridge surface).
     * Slice 101 adds [link] for the encode reply. Flat scalars only;
     * [envelope] is the signed pairing payload for the owner's own
     * pairing flow, never a secret, and [link] is the plain
     * jumi://pair wrap of that same envelope. The link itself stays
     * plain_handoff / encrypted=false / e2e=0, honestly.
     */
    data class PairingLinkReply(
        val ok: Boolean,
        val reason: String = "",
        val envelope: String = "",
        val link: String = "",
        val kind: String = "plain_handoff",
        val encrypted: Boolean = false,
        val e2e: Int = 0,
    )

    interface SharedProjectTransport {
        fun startSharedProject(
            projectId: String,
            peerJumi: String,
            ttlSeconds: Int? = null,
        ): SharedProjectReply

        fun checkSharedProject(flowId: String? = null): SharedProjectReply

        fun approveSharedProject(
            flowId: String? = null,
            by: String? = null,
        ): SharedProjectReply

        fun createSharedSpace(
            flowId: String? = null,
            by: String? = null,
        ): SharedProjectReply

        fun grantSharedProject(
            flowId: String? = null,
            grantor: String? = null,
            grantee: String? = null,
            actions: List<String> = listOf("write"),
            ttlSeconds: Int? = null,
        ): SharedProjectReply

        fun syncSharedProject(
            text: String,
            flowId: String? = null,
            by: String? = null,
        ): SharedProjectReply

        fun revokeSharedProject(
            flowId: String? = null,
            by: String? = null,
        ): SharedProjectReply

        fun revokeSharedGrant(
            grantId: String? = null,
            by: String? = null,
            flowId: String? = null,
        ): SharedProjectReply

        fun forgetSharedProjectEntry(
            entryId: Int? = null,
            by: String? = null,
            flowId: String? = null,
        ): SharedProjectReply

        fun forgetAndExportSharedEntry(
            entryId: Int? = null,
            by: String? = null,
            flowId: String? = null,
        ): SharedProjectReply

        fun sharedProjectStatus(flowId: String? = null): SharedProjectReply

        fun createPairingInvite(
            peerJumi: String? = null,
            ttlSeconds: Int? = null,
            pairingId: String? = null,
            nonce: String? = null,
        ): SharedProjectReply

        fun acceptPairingInvite(
            envelopeText: String? = null,
            nonce: String? = null,
        ): SharedProjectReply

        fun confirmPairing(envelopeText: String? = null): SharedProjectReply

        fun pairingLinkValidate(link: String): PairingLinkReply =
            PairingLinkReply(ok = false, reason = "unavailable")

        // Slice 101: encode/decode callers for the Slice 95 bridge
        // surfaces, matching the Slice 99 validate caller above.
        fun pairingLinkEncode(envelopeText: String): PairingLinkReply =
            PairingLinkReply(ok = false, reason = "unavailable")

        fun pairingLinkDecode(link: String): PairingLinkReply =
            PairingLinkReply(ok = false, reason = "unavailable")

        fun exportSharedEnvelope(
            kind: String? = null,
            flowId: String? = null,
            text: String? = null,
            entryId: Int? = null,
            grantId: String? = null,
            ttlSeconds: Int? = null,
        ): SharedProjectReply

        fun importSharedEnvelope(envelopeText: String? = null): SharedProjectReply

        // Slice 64: LAN pairing transport + peer status (stdlib Python
        // http.server over the installed books; ZXing QR stays in the
        // UI layer). Host-invoked only, never transcript-reachable.
        // Every LAN access delegates to the same accept/import bridge
        // functions, so PairingBook + gateway/ledger gates apply.
        fun startLanPairing(host: String? = null, port: Int? = null): SharedProjectReply

        fun stopLanPairing(): SharedProjectReply

        fun lanPairingStatus(): SharedProjectReply

        fun sendLanPairingInvite(
            baseUrl: String? = null,
            envelopeText: String? = null,
        ): SharedProjectReply

        fun sendLanEnvelope(
            baseUrl: String? = null,
            envelopeText: String? = null,
        ): SharedProjectReply

        // Slice 102: peer LAN liveness (GET /v1/status on the peer
        // Jumi). Default keeps older hosts fail-closed; both shipped
        // hosts override it. Plain LAN status only - never labelled
        // encrypted or E2E (the Python reply carries no such claim).
        fun lanPairingPeerStatus(
            baseUrl: String? = null,
        ): SharedProjectReply = SharedProjectReply(
            ok = false, reason = "unavailable"
        )

        // Slice 65: content-free activity timeline over the existing
        // metadata-only audit books. Default keeps older hosts safe.
        fun sharedActivityTimeline(
            flowId: String? = null,
        ): SharedProjectReply = SharedProjectReply(
            ok = false, reason = "timeline_unavailable"
        )
    }

    /**
     * Slice 61: flat home-status reply (no nested maps, so both hosts
     * parse it the same way). Counts come only from live Python state
     * (`ui_home_status`); the three text blocks are prebuilt there
     * from the real permission, memory and storage surfaces. Host-
     * invoked only - transcript text never reaches it, and it is
     * never part of the frozen three-key wire dict.
     */
    data class UiHomeReply(
        val ok: Boolean,
        val reason: String,
        val memoryEntries: Int = 0,
        val memoryPersistent: Boolean = false,
        val sharedEntries: Int = 0,
        val grants: Int = 0,
        val flowRuns: Int = 0,
        val sharedInstalled: Boolean = false,
        val sharedPersistent: Boolean = false,
        val modelConfigured: Boolean = false,
        val modelLoaded: Boolean = false,
        val hasLastTurn: Boolean = false,
        val lastTool: String = "",
        val lastStatus: String = "",
        val lastVerified: Boolean = false,
        val todayText: String = "",
        val permissionsText: String = "",
        val memoryText: String = "",
        val yourDataText: String = "",
    )

    /** Slice 61: the home-status caller seam, implemented by both hosts. */
    interface HomeStatusTransport {
        fun homeStatus(): UiHomeReply
    }

    /**
     * Slice 63: flat permission-gateway reply (no nested maps, both
     * hosts parse it the same way). `ok` comes from the bridge dict
     * where present (grant/revoke); status/grants dicts carry
     * `installed` instead, which the hosts map onto `ok`.
     */
    data class PermissionGatewayReply(
        val ok: Boolean,
        val reason: String,
        val installed: Boolean = false,
        val optOut: Boolean = false,
        val snapshotEncrypted: Boolean = false,
        val grants: Int = 0,
        val active: Int = 0,
        val revoked: Int = 0,
        val auditEntries: Int = 0,
        val grantId: String = "",
        val grantsText: String = "",
        // Slice 68: flat approval-detail / receipt / activity fields,
        // parsed from the same flat dicts by both hosts. Empty/false
        // when the runtime supplied nothing - never invented in UI.
        val tool: String = "",
        val actionTitle: String = "",
        val resource: String = "",
        val resourceId: String = "",
        val capability: String = "",
        val memoryScope: String = "",
        val memoryDestination: String = "",
        val projectId: String = "",
        val purpose: String = "",
        val durationText: String = "",
        val hasMapping: Boolean = false,
        val sessionAllowed: Boolean = false,
        val groupCount: Int = 0,
        val routineRead: Boolean = false,
        val completedLocally: Boolean = false,
        val sharedExternally: String = "",
        val activityText: String = "",
        val token: String = "",
    )

    /** Slice 63: the permission-gateway caller seam, both hosts. */
    interface PermissionGatewayTransport {
        fun permissionGatewayStatus(): PermissionGatewayReply
        fun permissionGatewayGrants(): PermissionGatewayReply
        fun grantPermissionGateway(
            subject: String,
            subjectKind: String,
            resource: String,
            resourceId: String,
            capability: String,
            duration: String,
            ttlSeconds: Int?,
            memoryScope: String,
            projectId: String,
        ): PermissionGatewayReply
        fun revokePermissionGrant(grantId: String): PermissionGatewayReply

        // Slice 68 (defaults, both hosts override): approval detail
        // for a pending token, owner-local session allow creation,
        // last verified outcome receipt, metadata-only activity log.
        fun approvalDetail(token: String): PermissionGatewayReply =
            PermissionGatewayReply(ok = false, reason = "unavailable")
        fun grantSessionAllowForToken(token: String): PermissionGatewayReply =
            PermissionGatewayReply(ok = false, reason = "unavailable")
        fun outcomeReceipt(): PermissionGatewayReply =
            PermissionGatewayReply(ok = false, reason = "unavailable")
        fun activityLog(): PermissionGatewayReply =
            PermissionGatewayReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 63: flat owner-memory panel reply backed by the real
     * legacy store surfaces (inspect / delete / export). No edit:
     * the store has no edit API, so none is faked here.
     */
    data class MemoryPanelReply(
        val ok: Boolean,
        val reason: String,
        val count: Int = 0,
        val entryId: Int = 0,
        val entriesText: String = "",
        val exportText: String = "",
    )

    /** Slice 63: the owner-memory caller seam, implemented by both hosts. */
    interface MemoryPanelTransport {
        fun memoryInspect(): MemoryPanelReply
        fun memoryExport(): MemoryPanelReply
        fun memoryForget(entryId: Int): MemoryPanelReply

        // Slice 68 default (both hosts override): delete all of the
        // owner's own entries, count only in the reply.
        fun memoryDeleteAll(): MemoryPanelReply =
            MemoryPanelReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 70: bounded secure send box reply. Metadata only -
     * request id, label/site/purpose and the active step's own
     * submit-button text. There is deliberately no value field:
     * an entered code goes Kotlin -> Python exactly once and is
     * never carried back in a reply, bubble, or audit surface.
     */
    data class SecureInputReply(
        val ok: Boolean,
        val reason: String = "",
        val hasPending: Boolean = false,
        val requestId: String = "",
        val kind: String = "",
        val fieldLabel: String = "",
        val destination: String = "",
        val purpose: String = "",
        val submitLabel: String = "",
        val touchTargetDp: Int = 48,
    )

    /** Slice 70: the secure-box caller seam, implemented by both hosts. */
    /**
     * Slice 99: honest durable-custody state (no secret, no handle).
     * Shipped installs report available=false / no_secure_custody
     * until a real Keystore backend is registered and the owner
     * closes the three open decisions.
     */
    data class CustodyStatusReply(
        val ok: Boolean,
        val reason: String = "",
        val available: Boolean = false,
        val keystoreBacked: Boolean = false,
    )

    /**
     * Slice 105: vault metadata list for the owner's own custody
     * panel. [entriesText] carries handle/kind/site lines only -
     * never ciphertext and never a secret value.
     */
    data class CustodyEntriesReply(
        val ok: Boolean,
        val reason: String = "",
        val count: Int = 0,
        val entriesText: String = "",
    )

    /**
     * Slice 105: one retrieved vault value, for the owner's own
     * panel only, returned solely after a fresh biometric prompt
     * authenticated the decrypt cipher on this host. The value is
     * never logged, audited or put in a chat bubble.
     */
    data class CustodyRetrieveReply(
        val ok: Boolean,
        val reason: String = "",
        val value: String = "",
    )

    /**
     * Slice 105: opaque-envelope relay state. [envelope] names the
     * only accepted shape (already-encrypted peer packets); no
     * plaintext ever crosses this seam.
     */
    /** Slice 137: one decrypted relay message (owner panel only). */
    data class RelayMessage(
        val msgId: String = "",
        val text: String = "",
    )

    data class RelayReply(
        val ok: Boolean,
        val reason: String = "",
        val configured: Boolean = false,
        val endpointSet: Boolean = false,
        val posterConfigured: Boolean = false,
        val envelope: String = "",
        val receiveSupported: Boolean = false,
        val received: Int = 0,
        val decrypted: Int = 0,
        val acked: Int = 0,
        val failed: Int = 0,
        val messages: List<RelayMessage> = emptyList(),
    )

    /**
     * Slice 109: owner-configured web-search state. Mirrors the
     * Python `search_web_status` / `configure_search_web` dicts;
     * the template value itself never crosses back into Kotlin
     * status surfaces (configured flag + reason only).
     */
    data class SearchWebReply(
        val ok: Boolean,
        val reason: String = "",
        val configured: Boolean = false,
        val templateSet: Boolean = false,
        val fetcherInjected: Boolean = false,
        val envelope: String = "",
    )

    /**
     * Slice 100: pairing SAS (short authentication string) reply.
     * [code] is the owner's own 6-digit display value, set only by
     * pairingSasDisplay; the request/verified replies never carry
     * it. [verified] is RAM-only session metadata - it does not
     * gate pairing confirmation (owner choice, still open).
     */
    data class PairingSasReply(
        val ok: Boolean,
        val reason: String = "",
        val pairingId: String = "",
        val code: String = "",
        val verified: Boolean = false,
        val hasPending: Boolean = false,
        val requestId: String = "",
    )

    interface SecureInputTransport {
        fun secureInputStatus(): SecureInputReply =
            SecureInputReply(ok = false, reason = "unavailable")

        fun secureCustodyStatus(): CustodyStatusReply =
            CustodyStatusReply(ok = false, reason = "unavailable")

        // Slice 100: pairing-code display / secure-sheet request /
        // verified status. Host-invoked only; the entered code
        // itself only ever travels Kotlin -> Python on submit.
        fun pairingSasDisplay(peerJumi: String): PairingSasReply =
            PairingSasReply(ok = false, reason = "unavailable")

        fun requestPairingSasCode(peerJumi: String): PairingSasReply =
            PairingSasReply(ok = false, reason = "unavailable")

        fun pairingSasVerified(peerJumi: String): PairingSasReply =
            PairingSasReply(ok = false, reason = "unavailable")

        fun submitSecureInput(requestId: String, value: String): SecureInputReply =
            SecureInputReply(ok = false, reason = "unavailable")
        fun cancelSecureInput(requestId: String): SecureInputReply =
            SecureInputReply(ok = false, reason = "unavailable")

        // Slice 105: durable-secret save request from the custody
        // panel (catalog kinds only: site_bound_service_login /
        // api_key). Opens the existing secure sheet; the entered
        // value still travels Kotlin -> Python exactly once.
        fun requestDurableSecret(
            kind: String,
            site: String,
        ): SecureInputReply =
            SecureInputReply(ok = false, reason = "unavailable")

        // Slice 105: vault metadata rows + biometric-gated retrieve.
        fun secureCustodyEntries(): CustodyEntriesReply =
            CustodyEntriesReply(ok = false, reason = "unavailable")

        fun secureCustodyRetrieve(handle: String): CustodyRetrieveReply =
            CustodyRetrieveReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 105: relay seam for already-encrypted peer envelopes.
     * Host-invoked only from the owner's relay panel. The app's
     * built-in default relay endpoint is used unless the owner
     * saves their own; Python validation still refuses invalid
     * endpoints and unconfigured transports fail closed.
     */
    interface RelayTransport {
        fun relayStatus(): RelayReply =
            RelayReply(ok = false, reason = "unavailable")

        fun configureRelayEndpoint(
            endpoint: String,
            relayToken: String = "",
        ): RelayReply =
            RelayReply(ok = false, reason = "unavailable")

        fun relaySendEnvelope(packetJson: String): RelayReply =
            RelayReply(ok = false, reason = "unavailable")

        /** Slice 137: poll one pinned sender mailbox, decrypt, ack. */
        fun relaySync(
            senderJumi: String,
            flowId: String,
            pairingId: String,
            projectId: String,
        ): RelayReply =
            RelayReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 109: web-search seam missing since Slice 108. The
     * Python provider, validation and gated tool already exist;
     * this host seam is how the owner actually configures it on
     * the phone (details panel -> validated https template ->
     * prefs -> Python). Host-invoked only; unconfigured (the
     * default, empty template) refuses closed with no tool and
     * no network call. No provider/URL/key is invented here.
     */
    interface SearchWebTransport {
        fun searchWebStatus(): SearchWebReply =
            SearchWebReply(ok = false, reason = "unavailable")

        fun configureSearchWeb(template: String): SearchWebReply =
            SearchWebReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 71: bounded manual Import memory reply. Scalar counts
     * plus [itemsText], the owner preview only: credential-like
     * items arrive already masked by Python and can never be
     * selected for storage. No stored content ever comes back -
     * [storedCount] and [destination] are the whole outcome.
     */
    data class ManualImportReply(
        val ok: Boolean,
        val reason: String = "",
        val previewId: String = "",
        val sourceType: String = "",
        val format: String = "",
        val count: Int = 0,
        val eligibleCount: Int = 0,
        val storedCount: Int = 0,
        val destination: String = "",
        val itemsText: String = "",
        val hasPending: Boolean = false,
        val touchTargetDp: Int = 48,
    )

    /**
     * Slice 71: the manual-import caller seam, implemented by both
     * hosts. Host-invoked only from the details-panel owner taps;
     * never reachable from transcript text.
     */
    interface ManualImportTransport {
        fun manualImportPreview(
            sourceType: String,
            text: String,
            filename: String,
        ): ManualImportReply =
            ManualImportReply(ok = false, reason = "unavailable")

        fun manualImportStatus(): ManualImportReply =
            ManualImportReply(ok = false, reason = "unavailable")

        fun manualImportApproveOnce(
            previewId: String,
            destination: String,
            selectedIdsText: String,
            projectId: String = "",
            sharedWithText: String = "",
            participantsText: String = "",
            ttlSeconds: String = "",
        ): ManualImportReply =
            ManualImportReply(ok = false, reason = "unavailable")

        fun manualImportDeny(previewId: String): ManualImportReply =
            ManualImportReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 79: multi-agent setup reply (Jumi's own setup inside
     * the details panel, not a standalone product). Scalar fields
     * plus [agentsJson]/[agentsText] for the owner's own list.
     * [executed] is only ever true when a host executor actually
     * ran; the bridge wires none today, so an allowed gate check
     * honestly arrives as executed=false/executor_unavailable.
     */
    data class AgentRosterReply(
        val ok: Boolean,
        val reason: String = "",
        val agentId: String = "",
        val role: String = "",
        val task: String = "",
        val routed: Boolean = false,
        val allowed: Boolean = false,
        val executed: Boolean = false,
        val executorWired: Boolean = false,
        val gateRequired: Boolean = true,
        val count: Int = 0,
        val enabledCount: Int = 0,
        val disabledCount: Int = 0,
        val iterationBudgetMax: Int = 0,
        val iterationBudgetUsed: Int = 0,
        val iterationBudgetRemaining: Int = 0,
        val agentsText: String = "",
        val agentsJson: String = "[]",
        val touchTargetDp: Int = 48,
        // Slice 110: per-specialist least-privilege scope (flat scalars).
        val scopeEnforced: Boolean = false,
        val scopeRevoked: Boolean = false,
        val scopeResources: String = "",
        val scopeCapabilities: String = "",
        val scopeMemoryScopes: String = "",
        val scopeProjectId: String = "",
        // Slice 123: multi-agent team counts (flat scalars; the
        // verified sub-task results themselves never cross).
        val planId: String = "",
        val taskId: String = "",
        val taskIds: String = "",
        val queued: Int = 0,
        val running: Int = 0,
        val done: Int = 0,
        val failed: Int = 0,
        val paused: Int = 0,
        val cancelled: Int = 0,
        val archived: Int = 0,
        // Recovery multi-agent workspace: metadata-only text lines
        // built in Python from verified runtime state. Empty when
        // unavailable; never carries instructions or result bodies.
        val workspaceText: String = "",
    )

    /**
     * Slice 79: the multi-agent seam, implemented by both hosts.
     * Host-invoked only from owner taps in the details panel;
     * never reachable from transcript text. Enable reaches Python
     * with confirmedText only from the owner's confirm dialog.
     */
    interface AgentRosterTransport {
        fun agentRosterList(): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterAdd(
            name: String,
            role: String,
            mascotVariant: String,
            tasksText: String,
            instruction: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterUpdate(
            agentId: String,
            name: String,
            role: String,
            mascotVariant: String,
            tasksText: String,
            instruction: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterRemove(agentId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterSetEnabled(
            agentId: String,
            enabledText: String,
            confirmedText: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterExecute(
            agentId: String,
            task: String,
            resource: String,
            capability: String,
            resourceId: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterRoute(text: String, task: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentRosterResetIterationBudget(): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        // Slice 100: bounded sequential delegation (1..4 hops).
        // Every hop re-runs the full Python gate; executed is true
        // only when every hop executed verified.
        fun agentRosterDelegateChain(
            agentIdsText: String,
            tasksText: String,
            resource: String,
            capability: String,
            resourceId: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        // Slice 110: owner scope acts. A scope can only NARROW the
        // default-deny gateway; revoke is instant. Host-invoked only
        // from owner taps, never reachable from transcript text.
        fun agentScopeGrant(
            agentId: String,
            resource: String,
            action: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentScopeRevoke(agentId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentScopeStatus(agentId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        // Slice 123: bounded multi-agent team acts. Every sub-task
        // still runs the one roster gate inside Python; one runs
        // at a time (sequential-first) and the rest queue FIFO. Host-invoked only from
        // owner taps, never reachable from transcript text. Merge
        // counts postcondition-verified results only.
        fun agentTeamSubmit(
            planId: String,
            agentIdsText: String,
            tasksText: String,
            resource: String,
            capability: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamStatus(planId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamPause(taskId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamResume(taskId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamCancel(taskId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamReassign(
            taskId: String,
            newAgentId: String,
        ): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamArchive(planId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamRestore(planId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        fun agentTeamMerge(planId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")

        // Recovery: metadata-only workspace projection (who/what/
        // actual state) from agent_team_workspace. Fail-closed
        // default like every other team act above.
        fun agentTeamWorkspace(planId: String): AgentRosterReply =
            AgentRosterReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 81: session-time learning reply (phone wiring for the
     * slice-74 DailyLearningService). Flat scalars plus
     * [itemsText], the owner's own preview lines, returned only
     * while a preview is pending. Trigger is honestly
     * session_time; there is no background/daily claim.
     */
    data class DailyLearningReply(
        val ok: Boolean,
        val reason: String = "",
        val previewId: String = "",
        val destination: String = "",
        val count: Int = 0,
        val eligibleCount: Int = 0,
        val storedCount: Int = 0,
        val duplicateCount: Int = 0,
        val skippedCount: Int = 0,
        val learnedCount: Int = 0,
        val hasPending: Boolean = false,
        val hasSessionConsent: Boolean = false,
        val trigger: String = "session_time",
        val gateRequired: Boolean = true,
        val itemsText: String = "",
        val receiptText: String = "",
        val retainedCount: Int = 0,
        val touchTargetDp: Int = 48,
        // Slice 93: learned-item panel scalars. entryId is the
        // row the reply is about (new id after an edit);
        // learnedItemsCount/itemsText describe the owner's own
        // learned list on this phone; text/source carry one
        // inspected item back to the panel only.
        val entryId: Int = 0,
        val previousEntryId: Int = 0,
        val learnedItemsCount: Int = 0,
        val text: String = "",
        val source: String = "",
        // Slice 102: flat learning-schedule scalars, parsed only by
        // learningScheduleStatus replies. Empty/false elsewhere -
        // shipped behaviour stays session_time with no scheduler.
        val scheduleMode: String = "",
        val backgroundAvailable: Boolean = false,
        val backgroundApproved: Boolean = false,
        val backgroundShipped: Boolean = false,
        val schedulerShipped: Boolean = false,
        val backgroundRequiresApproval: Boolean = false,
        val modesText: String = "",
        val invariantsText: String = "",
        // Slice 105: approved background_daily due-check scalars,
        // set only by dailyLearningCheckDue replies.
        val due: Boolean = false,
        val nextRunAt: String = "",
    )

    /**
     * Slice 81: the learning seam, implemented by both hosts.
     * Host-invoked only from owner taps in the details panel;
     * never reachable from transcript text. Confirm reaches
     * Python with owner confirmation only from those taps.
     * Slice 93 adds the learned-item panel to the same seam.
     */
    interface DailyLearningTransport {
        fun dailyLearningStatus(): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        // Slice 102: honest schedule state (session_time shipped;
        // background_daily design-only, scheduler not shipped).
        fun learningScheduleStatus(): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearningPreviewLast(
            destination: String,
            projectId: String,
            sharedWithText: String,
            participantsText: String,
            ttlText: String,
        ): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearningConfirm(
            previewId: String,
            choice: String,
        ): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearningConsolidateLast(
            destination: String,
            projectId: String,
            sharedWithText: String,
            participantsText: String,
            ttlText: String,
        ): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearningRevokeSession(): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        // Slice 93: learned-item panel taps. Same host-invoked
        // only rule; edit/delete never arrive from transcript.
        fun dailyLearnedList(): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearnedInspect(entryId: Int): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearnedEdit(
            entryId: Int,
            newText: String,
        ): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearnedDelete(entryId: Int): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        // Slice 105: owner-tap approval for background_daily and
        // the once-per-day due check. Approval is the owner's tap
        // on the panel button only; a due check never writes.
        fun learningScheduleRequestMode(
            mode: String,
            approvedText: String,
        ): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")

        fun dailyLearningCheckDue(): DailyLearningReply =
            DailyLearningReply(ok = false, reason = "unavailable")
    }

    /**
     * Slice 84: Jumi Network peer-E2E panel reply. Flat scalars.
     * [publicKeyB64] is this Jumi's OWN shareable PUBLIC key only
     * (explicitly safe to show/share for pinning); [peersText]
     * carries peer id + fingerprint lines only. A private key is
     * never carried in either direction.
     */
    data class PeerE2ePanelReply(
        val ok: Boolean,
        val reason: String = "",
        val configured: Boolean = false,
        val available: Boolean = false,
        val localJumi: String = "",
        val localFingerprint: String = "",
        val publicKeyB64: String = "",
        val peerCount: Int = 0,
        val peersText: String = "",
        val touchTargetDp: Int = 48,
        // Slice 135: QR E2E invite fields. [qrLink] is this Jumi's
        // own invite (PUBLIC key only); [replyLink] is the
        // acceptor's own invite after a successful accept.
        // [peerJumi]/[peerFingerprint] name the peer just pinned.
        val qrLink: String = "",
        val peerJumi: String = "",
        val peerFingerprint: String = "",
        val replyLink: String = "",
        // Slice 138: phone-invite fields on the same flat reply.
        // [contactsText] lines are name<TAB>number for local rows
        // only; [shareText] never carries a number.
        val contactsText: String = "",
        val contactCount: Int = 0,
        val shareText: String = "",
        val localContactsOnly: Boolean = false,
        val centralLookup: Boolean = false,
        val silentSms: Boolean = false,
        // Slice 139: group fields on the same flat reply.
        // [groupsText] lines are project<TAB>active_count;
        // [membersText] lines are project<TAB>member<TAB>status
        // <TAB>granted|no_grant; [resultsText] is metadata-only
        // per-recipient publish lines; [packetsJson] carries only
        // opaque per-recipient packets for relay/LAN sending.
        val groupsText: String = "",
        val groupCount: Int = 0,
        val membersText: String = "",
        val memberCount: Int = 0,
        val sentCount: Int = 0,
        val failedCount: Int = 0,
        val resultsText: String = "",
        val packetsJson: String = "",
    )

    /**
     * Slice 84: the Network pinning seam, implemented by both
     * hosts. Host-invoked only from owner taps in the details
     * panel; never reachable from transcript text.
     */
    interface PeerE2ePanelTransport {
        fun peerE2ePanelStatus(): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun peerE2ePinKey(
            peerJumi: String,
            publicKeyB64: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun peerE2eRevokePeerKey(
            peerJumi: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        // Slice 135: QR invite make/accept. The invite carries
        // only PUBLIC material (id + public key + fingerprint);
        // accept pins through the shipped register path and
        // creates no grant by itself. Host-invoked only.
        fun peerE2eQrInviteMake(): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun peerE2eQrInviteAccept(
            link: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        // Slice 138: phone-number invite seam. Contacts are read
        // on-device only after the owner taps Load and grants
        // READ_CONTACTS; there is no central lookup by number.
        fun phoneInviteClean(
            itemsJson: String,
            query: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun phoneInviteShareText(
            link: String,
            name: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun phoneInviteStatus(): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        // Slice 139: group seam. Create/add admit PINNED peers
        // only and record explicit ledger grants; publish fans
        // out one separate E2E packet per active member. Host-
        // invoked only from owner taps in the details panel.
        fun groupCreate(
            projectId: String,
            membersJson: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun groupList(): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun groupAdd(
            projectId: String,
            peerJumi: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun groupRemove(
            projectId: String,
            peerJumi: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")

        fun groupPublish(
            projectId: String,
            text: String,
            flowId: String,
            pairingId: String,
        ): PeerE2ePanelReply =
            PeerE2ePanelReply(ok = false, reason = "unavailable")
    }


    // -- Host wiring (Work 1-5 takeover): Pocket / Copilot / PhoneControl / Hub --
    // Flat scalar replies parsed from the same bridge dicts by both hosts.
    // Host-invoked only; every gate downstream stays in Python.

    data class PocketReply(
        val ok: Boolean,
        val reason: String = "",
        val workspaceId: String = "",
        val sourceLabel: String = "",
        val category: String = "",
        val supportLevel: String = "",
        val detectedLanguagesJson: String = "",
        val detectedDependenciesJson: String = "",
        val compatibilityReason: String = "",
        val securityOverallSeverity: String = "",
        val securityFindingsJson: String = "",
        val canRun: Boolean = false,
        val blockReason: String = "",
        val networkPolicy: String = "",
        val personalMemoryAccess: Boolean = false,
        val credentialsAccess: Boolean = false,
        val status: String = "",
        val exitCode: Int? = null,
        val stdoutLog: String = "",
        val stderrLog: String = "",
        val durationSeconds: Double = 0.0,
        val killedBySwitch: Boolean = false,
        val timedOut: Boolean = false,
        val dependencyDownloadApproved: Boolean = false,
        val filesJson: String = "",
        val fileContent: String = "",
        val fileSha256: String = "",
        val newSha256: String = "",
        val diffText: String = "",
    )

    interface PocketTransport {
        fun pocketInspect(repoUrl: String): PocketReply =
            PocketReply(ok = false, reason = "unavailable")
        fun pocketApproveRun(
            workspaceId: String,
            userConfirmed: Boolean,
            allowDependencyDownload: Boolean,
        ): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketRun(workspaceId: String, commandJson: String): PocketReply =
            PocketReply(ok = false, reason = "unavailable")
        fun pocketStop(): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketListFiles(workspaceId: String): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketReadFile(workspaceId: String, relativePath: String): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketSearchFiles(workspaceId: String, query: String): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketPreviewEdit(workspaceId: String, relativePath: String, replacement: String): PocketReply = PocketReply(ok = false, reason = "unavailable")
        fun pocketApplyEdit(workspaceId: String, relativePath: String, replacement: String, expectedSha256: String, userConfirmed: Boolean): PocketReply = PocketReply(ok = false, reason = "unavailable")
    }

    data class CopilotWireReply(
        val ok: Boolean,
        val reason: String = "",
        val workspaceId: String = "",
        val status: String = "",
        val mode: String = "",
        val controlOwner: String = "",
        val currentStep: String = "",
        val workspacesJson: String = "",
    )

    interface CopilotTransport {
        fun copilotStatus(): CopilotWireReply =
            CopilotWireReply(ok = false, reason = "unavailable")
        fun copilotCreate(title: String, mode: String, consent: Boolean): CopilotWireReply =
            CopilotWireReply(ok = false, reason = "unavailable")
        fun copilotControl(workspaceId: String, action: String): CopilotWireReply =
            CopilotWireReply(ok = false, reason = "unavailable")
        fun copilotRecordStep(
            workspaceId: String,
            label: String,
            status: String,
            permissionDetail: String,
        ): CopilotWireReply = CopilotWireReply(ok = false, reason = "unavailable")
    }

    data class PhoneControlWireReply(
        val ok: Boolean,
        val reason: String = "",
        val revoked: Boolean = false,
        val configured: Boolean = false,
        val allowed: Boolean = false,
        val accessibilityEnabled: Boolean = false,
        val usageAccessEnabled: Boolean = false,
        val overlayPermissionGranted: Boolean = false,
        val mediaProjectionSessionConsent: Boolean = false,
        val rulesJson: String = "",
        val status: String = "",
        val detail: String = "",
    )

    interface PhoneControlWireTransport {
        fun phoneControlStatus(): PhoneControlWireReply =
            PhoneControlWireReply(ok = false, reason = "unavailable")
        fun phoneControlRevokeAll(): PhoneControlWireReply =
            PhoneControlWireReply(ok = false, reason = "unavailable")
        fun phoneControlSetRule(
            packageName: String,
            limitMinutes: Int,
            hardBlock: Boolean,
            enabled: Boolean,
            label: String,
        ): PhoneControlWireReply = PhoneControlWireReply(ok = false, reason = "unavailable")
        fun phoneControlOverride(
            packageName: String,
            durationMinutes: Int,
            reason: String,
            userConfirmed: Boolean,
        ): PhoneControlWireReply = PhoneControlWireReply(ok = false, reason = "unavailable")
        fun phoneControlUpdatePermissions(
            accessibilityEnabled: Boolean,
            usageAccessEnabled: Boolean,
            overlayPermissionGranted: Boolean,
            mediaProjectionConsent: Boolean,
        ): PhoneControlWireReply = PhoneControlWireReply(ok = false, reason = "unavailable")
        fun phoneControlForeground(
            packageName: String,
            isPasswordScreen: Boolean,
        ): PhoneControlWireReply = PhoneControlWireReply(ok = false, reason = "unavailable")
    }

    data class HubReply(
        val ok: Boolean,
        val reason: String = "",
        val spoken: String = "",
        val status: String = "",
        val intent: String = "",
        val workspaceId: String = "",
        val auditChainOk: Boolean = false,
        val detailJson: String = "",
    )

    interface HubTransport {
        fun hubExecute(text: String, workspaceId: String = ""): HubReply =
            HubReply(ok = false, reason = "unavailable")
    }

    private var transport: VoiceTransport? = null

    /** Installs the runtime transport. Called once during app start-up. */
    fun attach(t: VoiceTransport?) {
        transport = t
        Log.i(TAG, "voice transport attached=${t != null}")
    }

    fun handle(transcript: String, locked: Boolean): Result =
        dispatch { it.handle(stripWakePhrase(transcript), locked) }

    fun confirm(token: String, locked: Boolean): Result =
        dispatch { it.confirm(token, locked) }

    fun decline(token: String): Result =
        dispatch { it.decline(token) }

    private inline fun dispatch(call: (VoiceTransport) -> TransportReply): Result {
        val t = transport ?: return Result.Unavailable(
            "Task execution is not connected on this build."
        )
        return try {
            val reply = call(t)
            when (reply.status) {
                "succeeded", "cancelled" -> Result.Ok(reply.spoken, reply.navigation)
                "needs_confirmation" -> {
                    val token = reply.pendingToken
                    if (token.isNullOrBlank()) {
                        // A deferral without a token cannot be approved; say so.
                        Result.Refused("I can't ask for approval right now.", "missing_token")
                    } else {
                        Result.NeedsApproval(reply.spoken, token)
                    }
                }
                "blocked", "refused", "locked", "expired", "empty" ->
                    Result.Refused(reply.spoken, reply.status)
                else -> Result.Refused(reply.spoken, reply.status)
            }
        } catch (t2: Throwable) {
            Log.e(TAG, "runtime call failed", t2)
            // Never fabricate success on a runtime failure.
            Result.Refused("Sorry, something went wrong. Nothing was changed.", "runtime_error")
        }
    }

    /**
     * Removes a leading wake phrase before the transcript reaches the runtime.
     *
     * Mirrors `VoiceBridge.normalize` in Python. Duplicated here only so the runtime
     * is not handed a phrase it would have to strip itself; the runtime strips again
     * anyway, so a miss here is harmless.
     */
    private fun stripWakePhrase(text: String): String {
        var s = text.trim().replace(Regex("\\s+"), " ")
        for (p in WAKE_PHRASES) {
            if (s.lowercase().startsWith(p)) {
                s = s.substring(p.length).trimStart(' ', ',', '.', '!', '?', '।', '—', '-')
                break
            }
        }
        return s.trim(' ', ',', '.', '।')
    }

    /** True when an on-device runtime is present. The UI must not claim READY otherwise. */
    fun isRuntimeAvailable(): Boolean = transport != null

    private companion object {
        const val TAG = "JumiCoreBridge"
        val WAKE_PHRASES = listOf(
            "hey jumi", "hi jumi", "ok jumi", "okay jumi", "hello jumi",
            "হেই জুমি", "হে জুমি", "আরে জুমি", "জুমি",
        )
    }
}

/**
 * Shared flat-dict parsers for the host-wiring replies, used by both the
 * direct Chaquopy transport and the reflective transport so the two hosts
 * can never drift apart on field names.
 */
internal object WireReplyParsers {
    private fun truthy(v: Any?): Boolean =
        v?.toString().equals("true", ignoreCase = true)

    fun pocket(map: Map<String, Any?>): JumiCoreBridge.PocketReply =
        JumiCoreBridge.PocketReply(
            ok = truthy(map["ok"]),
            reason = map["reason"]?.toString().orEmpty(),
            workspaceId = map["workspace_id"]?.toString().orEmpty(),
            sourceLabel = map["source_label"]?.toString().orEmpty(),
            category = map["category"]?.toString().orEmpty(),
            supportLevel = map["support_level"]?.toString().orEmpty(),
            detectedLanguagesJson = map["detected_languages_json"]?.toString().orEmpty(),
            detectedDependenciesJson = map["detected_dependencies_json"]?.toString().orEmpty(),
            compatibilityReason = map["compatibility_reason"]?.toString().orEmpty(),
            securityOverallSeverity = map["security_overall_severity"]?.toString().orEmpty(),
            securityFindingsJson = map["security_findings_json"]?.toString().orEmpty(),
            canRun = truthy(map["can_run"]),
            blockReason = map["block_reason"]?.toString().orEmpty(),
            networkPolicy = map["network_policy"]?.toString().orEmpty(),
            personalMemoryAccess = truthy(map["personal_memory_access"]),
            credentialsAccess = truthy(map["credentials_access"]),
            status = map["status"]?.toString().orEmpty(),
            exitCode = map["exit_code"]?.toString()?.toIntOrNull(),
            stdoutLog = map["stdout_log"]?.toString().orEmpty(),
            stderrLog = map["stderr_log"]?.toString().orEmpty(),
            durationSeconds = map["duration_seconds"]?.toString()?.toDoubleOrNull() ?: 0.0,
            killedBySwitch = truthy(map["killed_by_switch"]),
            timedOut = truthy(map["timed_out"]),
            dependencyDownloadApproved = truthy(map["dependency_download_approved"]),
            filesJson = map["files_json"]?.toString().orEmpty(),
            fileContent = map["file_content"]?.toString().orEmpty(),
            fileSha256 = map["file_sha256"]?.toString().orEmpty(),
            newSha256 = map["new_sha256"]?.toString().orEmpty(),
            diffText = map["diff_text"]?.toString().orEmpty(),
        )

    fun copilot(map: Map<String, Any?>): JumiCoreBridge.CopilotWireReply =
        JumiCoreBridge.CopilotWireReply(
            ok = truthy(map["ok"]),
            reason = map["reason"]?.toString().orEmpty(),
            workspaceId = map["workspace_id"]?.toString().orEmpty(),
            status = map["status"]?.toString().orEmpty(),
            mode = map["mode"]?.toString().orEmpty(),
            controlOwner = map["control_owner"]?.toString().orEmpty(),
            currentStep = map["current_step"]?.toString().orEmpty(),
            workspacesJson = map["workspaces_json"]?.toString().orEmpty(),
        )

    fun phoneControl(map: Map<String, Any?>): JumiCoreBridge.PhoneControlWireReply =
        JumiCoreBridge.PhoneControlWireReply(
            ok = truthy(map["ok"]),
            reason = map["reason"]?.toString().orEmpty(),
            revoked = truthy(map["revoked"]),
            configured = truthy(map["configured"]),
            allowed = truthy(map["allowed"]),
            accessibilityEnabled = truthy(map["accessibility_enabled"]),
            usageAccessEnabled = truthy(map["usage_access_enabled"]),
            overlayPermissionGranted = truthy(map["overlay_permission_granted"]),
            mediaProjectionSessionConsent = truthy(map["media_projection_session_consent"]),
            rulesJson = map["rules_json"]?.toString().orEmpty(),
            status = map["status"]?.toString().orEmpty(),
            detail = map["detail"]?.toString().orEmpty(),
        )

    fun hub(map: Map<String, Any?>): JumiCoreBridge.HubReply =
        JumiCoreBridge.HubReply(
            ok = truthy(map["ok"]),
            reason = map["reason"]?.toString().orEmpty(),
            spoken = map["spoken"]?.toString().orEmpty(),
            status = map["status"]?.toString().orEmpty(),
            intent = map["intent"]?.toString().orEmpty(),
            workspaceId = map["workspace_id"]?.toString().orEmpty(),
            auditChainOk = truthy(map["audit_chain_ok"]),
            detailJson = map["detail_json"]?.toString().orEmpty(),
        )
}
