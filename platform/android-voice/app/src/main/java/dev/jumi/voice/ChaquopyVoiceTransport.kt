package dev.jumi.voice

import android.content.Context
import android.util.Log
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import java.io.File

/**
 * The real on-device transport: Kotlin -> embedded CPython -> jumi_runtime.
 *
 * This is the concrete implementation of [JumiCoreBridge.VoiceTransport] that
 * the S2 build ships. It calls the Python module `jumi_runtime.android_bridge`
 * directly (compile-time Chaquopy API, no reflection), because the Chaquopy
 * plugin is applied in this build.
 *
 * ## What crosses the boundary
 *
 * In:  a transcript string and a `locked` flag.
 * Out: a dict with `spoken`, `status`, `pending_token`.
 *
 * Nothing else. No tool name, no arguments, no permission decision is ever
 * supplied by Kotlin - the Python runtime owns all of that, and the model
 * inside it is untrusted.
 *
 * ## Session policy (slice 2)
 *
 * Every `handle()` call still creates a FRESH runtime on the Python side:
 * working context and deferred approvals never carry across invocations, so
 * an approval cannot outlive the invocation that produced it. What DOES
 * persist is only what [configure] installs at startup: app-private SQLite
 * memory/vault backends in `filesDir`. Without that call the runtime stays
 * RAM-only, exactly as before.
 *
 * ## Failure behaviour
 *
 * Any Python exception, missing module, or malformed return is converted into a
 * `failed` reply. This class never throws into the voice session and never
 * reports success it did not observe.
 *
 * Slice 54 adds typed host-invoked passthrough wrappers for the
 * slice-53 shared-project lifecycle API (see `sharedCall` below);
 * they are never reached from transcript text and surface only
 * the Python content-free lifecycle dict.
 */
class ChaquopyVoiceTransport : JumiCoreBridge.VoiceTransport,
    JumiCoreBridge.SharedProjectTransport, JumiCoreBridge.HomeStatusTransport,
    JumiCoreBridge.PermissionGatewayTransport, JumiCoreBridge.MemoryPanelTransport,
    JumiCoreBridge.SecureInputTransport, JumiCoreBridge.ManualImportTransport,
    JumiCoreBridge.AgentRosterTransport,
    JumiCoreBridge.DailyLearningTransport,
    JumiCoreBridge.RelayTransport,
    JumiCoreBridge.SearchWebTransport,
    JumiCoreBridge.PeerE2ePanelTransport,
    JumiCoreBridge.PocketTransport, JumiCoreBridge.CopilotTransport,
    JumiCoreBridge.PhoneControlWireTransport, JumiCoreBridge.HubTransport {

    private val module: PyObject? = try {
        Python.getInstance().getModule(PY_ENTRY)
    } catch (t: Throwable) {
        Log.e(TAG, "could not load $PY_ENTRY", t)
        null
    }

    /** True when the Python module loaded. The UI must not claim READY otherwise. */
    fun isReady(): Boolean = module != null

    /**
     * Slice 2: point the Python bridge at app-private durable storage.
     * Slice 4: also install the honest on-device LLM slot at startup.
     * Called once from [JumiRuntime.install] with the app context. Best
     * effort by design - on any failure the bridge keeps its RAM-only
     * behaviour and this returns false; it never throws into startup.
     *
     * The slot install passes `"jumi-1"` and the future weights path
     * `filesDir/models/jumi-1.gguf` with NO runner (the Python default):
     * until a real Jumi-1 runner and weights exist the slot proposes
     * nothing and the runtime honestly answers "no model configured".
     * This wiring claims no on-device inference - that still needs the
     * real runner, the real weights, and a Pixel 6 proof.
     */
    fun configure(context: Context): Boolean {
        val mod = module ?: return false
        val base = context.filesDir.absolutePath
        val custodyBridge = try {
            KeystoreCustodyHolder.getOrCreate(
                File(base, "jumi-custody"),
                context.applicationContext,
            )
        } catch (t: Throwable) {
            Log.w(TAG, "keystore custody bridge unavailable", t)
            null
        }
        // Slice 105: validated-link opener for the gated browser
        // tool + relay endpoint. Owner prefs override; blank
        // prefs fall back to the built-in default relay, and
        // Python validation still refuses invalid values.
        val browserOpener = AndroidHttpsOpener(context.applicationContext)
        val relayEndpoint = try {
            context.getSharedPreferences("jumi_relay", Context.MODE_PRIVATE)
                .getString("endpoint", "").orEmpty().ifBlank { DEFAULT_RELAY_ENDPOINT }
        } catch (t: Throwable) {
            DEFAULT_RELAY_ENDPOINT
        }
        // Relay v3 bearer token: Keystore-encrypted at rest (see
        // RelayTokenStore); empty stays fail-closed. The value is
        // handed straight to Python and never logged here.
        val relayToken = try {
            RelayTokenStore.load(context.applicationContext)
        } catch (t: Throwable) {
            ""
        }
        // Snapshot Keystore bridge: Python uses it only when the
        // cryptography wheel cannot load on this device.
        val snapshotBridge = SnapshotKeystoreBridge()
        // Slice 109: owner search template from prefs (empty =
        // unconfigured, fail-closed). Restored onto the Python
        // provider right after configure_storage below via the
        // existing configure_search_web bridge function; the
        // template value is never logged.
        val searchTemplate = try {
            context.getSharedPreferences("jumi_search", Context.MODE_PRIVATE)
                .getString("template", "").orEmpty()
        } catch (t: Throwable) {
            ""
        }
        val stored = try {
            val result = mod.callAttr(
                "configure_storage",
                "$base/jumi-memory.db",
                "$base/jumi-vault.db",
                "local",
                500,
                // Slice 52: host-chosen shared-books snapshot path.
                "$base/jumi-shared-books.db",
                // Slice 64: host-held snapshot encryption key file
                // (app-private, 0600, created by the bridge). The
                // Chaquopy cryptography wheel now ships in the APK
                // closure, so this genuinely activates the slice-63
                // AES-256-GCM seam; the bridge probe degrades to
                // plain (snapshot_encrypted=False) if the wheel
                // cannot load on a device. Gateway stays always-on.
                "$base/jumi-shared-books.key",
                // Slice 84: host-held peer-E2E identity key file
                // (app-private, 0600, created by the bridge). Lands
                // together with the details-panel pin surface: a
                // configured book with no pinned peer fails syncs
                // closed (peer_key_missing), never plaintext-labelled
                // encrypted, and the panel shows pin-first status.
                "$base/jumi-peer-e2e.key",
                // Slice 103: app-private local-notes directory for
                // the gated first file tool. The bridge registers
                // the tool only when this directory is supplied.
                "$base/jumi-notes",
                // Slice 104: Kotlin Keystore/BiometricPrompt custody
                // bridge. The Python adapter registers it honestly;
                // without a usable biometric it fails closed.
                custodyBridge,
                // Slice 105: browser opener + relay endpoint
                // (10th/11th positional; custody stays 9th).
                browserOpener,
                relayEndpoint,
                // Slice 106: app-private confined photos folder
                // (12th positional; metadata only, no library access).
                "$base/jumi-photos",
                // Relay v3 token (13th positional) + snapshot
                // Keystore bridge (14th positional).
                relayToken,
                snapshotBridge,
            ) ?: return false
            // PyObject has no asBoolean() in Chaquopy 16; the Python bool
            // stringifies to "True"/"False".
            result.toString().equals("true", ignoreCase = true)
        } catch (t: Throwable) {
            Log.w(TAG, "persistent storage not configured; staying RAM-only", t)
            false
        }
        // Slice 142: install the narrow Android alarm/timer/calendar/settings
        // dispatcher. Python owns routing and the default-deny permission
        // check; this host accepts only the fixed action allowlist and opens
        // Android-owned confirmation/editor screens for changes.
        try {
            val configured = mod.callAttr(
                "configure_fast_action_dispatcher",
                AndroidFastActionDispatcher(context.applicationContext),
            )
            if (!configured.toString().equals("true", ignoreCase = true)) {
                Log.w(TAG, "Android fast-action dispatcher was not accepted; actions stay blocked")
            }
        } catch (t: Throwable) {
            Log.w(TAG, "Android fast-action dispatcher unavailable; actions stay blocked", t)
        }
        // Slice 109: restore the owner search template (best
        // effort, separately caught; an invalid stored template
        // is refused by Python validation and the provider
        // stays unconfigured - storage above is unaffected).
        if (stored && searchTemplate.isNotBlank()) {
            try {
                mod.callAttr("configure_search_web", searchTemplate)
            } catch (t: Throwable) {
                Log.w(TAG, "stored search template not restored; search stays off", t)
            }
        }
        // Slice 4: install the on-device slot before any turn. Best effort,
        // separately caught so a slot failure can never flip the storage
        // answer or break startup - the model simply stays unconfigured.
        // Slice 44: the runner is handed in ONLY when the vendored
        // llama.cpp bridge initialised AND the GGUF actually loaded
        // (arm64-v8a only; armeabi-v7a and missing/invalid weights keep
        // the honest empty slot). Python still requires runner + valid
        // manifest + file present before loaded=True.
        val modelPath = "$base/models/jumi-1.gguf"
        var runner: PyObject? = null
        try {
            if (JumiLlamaNative.init(context) && JumiLlamaNative.loadModel(modelPath)) {
                runner = mod.callAttr("make_native_runner", JumiLlamaNative)
            }
        } catch (t: Throwable) {
            Log.w(TAG, "native llama runner unavailable; slot stays empty", t)
            runner = null
        }
        try {
            if (runner != null) {
                mod.callAttr(
                    "install_on_device_slot",
                    "jumi-1",
                    modelPath,
                    runner,
                    "android-cpu",
                )
            } else {
                mod.callAttr(
                    "install_on_device_slot",
                    "jumi-1",
                    modelPath,
                )
            }
            Log.i(TAG, "on-device LLM slot installed (empty until runner + weights exist)")
        } catch (t: Throwable) {
            Log.w(TAG, "on-device slot not installed; model stays unconfigured", t)
        }
        return stored
    }

    override fun handle(command: String, locked: Boolean): JumiCoreBridge.TransportReply =
        call("handle", command, locked)

    override fun confirm(token: String, locked: Boolean): JumiCoreBridge.TransportReply =
        call("confirm", token, locked)

    override fun decline(token: String): JumiCoreBridge.TransportReply =
        call("decline", token, false)

    // -- Slice 54: shared-project lifecycle passthroughs -----------------
    //
    // Typed wrappers over the slice-53 bridge lifecycle functions,
    // reached by the same callAttr-by-name pattern as handle() above.
    // Host-invoked only: nothing here is triggered from transcript
    // text, and no peer/project/flow id is invented - every id is a
    // host-supplied parameter. All gates stay downstream in Python
    // (fail-closed no-books, default deny, approve grants nothing,
    // sync needs a write grant, revoke closes collaboration,
    // persist after every mutation). Returns surface the Python
    // content-free dict unchanged - never synced entry text.

    override fun startSharedProject(
        projectId: String,
        peerJumi: String,
        ttlSeconds: Int?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("start_shared_project", projectId, peerJumi, ttlSeconds)

    override fun checkSharedProject(
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("check_shared_project", flowId)

    override fun approveSharedProject(
        flowId: String?,
        by: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("approve_shared_project", flowId, by)

    override fun createSharedSpace(
        flowId: String?,
        by: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("create_shared_space", flowId, by)

    override fun grantSharedProject(
        flowId: String?,
        grantor: String?,
        grantee: String?,
        actions: List<String>,
        ttlSeconds: Int?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall(
            "grant_shared_project", flowId, grantor, grantee, actions, ttlSeconds
        )

    override fun syncSharedProject(
        text: String,
        flowId: String?,
        by: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("sync_shared_project", text, flowId, by)

    override fun revokeSharedProject(
        flowId: String?,
        by: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("revoke_shared_project", flowId, by)

    override fun revokeSharedGrant(
        grantId: String?,
        by: String?,
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("revoke_shared_grant", grantId, by, flowId)

    override fun forgetSharedProjectEntry(
        entryId: Int?,
        by: String?,
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("forget_shared_project_entry", entryId, by, flowId)

    override fun forgetAndExportSharedEntry(
        entryId: Int?,
        by: String?,
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("forget_and_export_shared_entry", entryId, by, flowId)

    override fun sharedProjectStatus(
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("shared_project_status", flowId)

    // -- Slice 58: pairing / signed-envelope passthroughs ------------------
    //
    // Typed wrappers over the slice-58 bridge pairing functions, reached by
    // the same call-by-name pattern as the lifecycle wrappers above.
    // Host-invoked only: the host hands envelope text in (QR/file/copy)
    // and shows the returned envelope for handoff; nothing here is
    // triggered from transcript text, and no network surface exists -
    // pairing transport is manual handoff, all gates downstream in
    // Python. The returned `envelope` is the one payload a pairing
    // reply carries; everything else stays content-free ids/state.

    override fun createPairingInvite(
        peerJumi: String?,
        ttlSeconds: Int?,
        pairingId: String?,
        nonce: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("create_pairing_invite", peerJumi, ttlSeconds, pairingId, nonce)

    override fun acceptPairingInvite(
        envelopeText: String?,
        nonce: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("accept_pairing_invite", envelopeText, nonce)

    override fun confirmPairing(
        envelopeText: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("confirm_pairing", envelopeText)

    // Slice 99: pairing-link validate caller (Slice 96 bridge surface).
    // Slice 101 adds the encode/decode callers (Slice 95 surfaces).
    // plain_handoff only; the envelope/link comes back solely for
    // the owner's own pairing flow.
    override fun pairingLinkValidate(
        link: String,
    ): JumiCoreBridge.PairingLinkReply =
        pairingLinkCall("pairing_link_validate", link)

    override fun pairingLinkEncode(
        envelopeText: String,
    ): JumiCoreBridge.PairingLinkReply =
        pairingLinkCall("pairing_link_encode", envelopeText)

    override fun pairingLinkDecode(
        link: String,
    ): JumiCoreBridge.PairingLinkReply =
        pairingLinkCall("pairing_link_decode", link)

    private fun pairingLinkCall(
        attr: String,
        argument: String,
    ): JumiCoreBridge.PairingLinkReply {
        val mod = module ?: return pairingLinkFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(attr, argument)
                ?: return pairingLinkFailure("null_result")
            val raw = result.asMap() ?: return pairingLinkFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.PairingLinkReply(
                ok = map["ok"]?.toString().equals("true", ignoreCase = true),
                reason = map["reason"]?.toString().orEmpty(),
                envelope = map["envelope"]?.toString().orEmpty(),
                link = map["link"]?.toString().orEmpty(),
                kind = map["kind"]?.toString().orEmpty().ifBlank { "plain_handoff" },
                encrypted = map["encrypted"]?.toString().equals("true", ignoreCase = true),
                e2e = map["e2e"]?.toString()?.toIntOrNull() ?: 0,
            )
        } catch (t: Throwable) {
            Log.e(TAG, "python pairing-link call failed", t)
            pairingLinkFailure("python_error")
        }
    }

    private fun pairingLinkFailure(reason: String) =
        JumiCoreBridge.PairingLinkReply(ok = false, reason = reason).also {
            Log.w(TAG, "pairing-link failure: $reason")
        }

    override fun exportSharedEnvelope(
        kind: String?,
        flowId: String?,
        text: String?,
        entryId: Int?,
        grantId: String?,
        ttlSeconds: Int?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall(
            "export_shared_envelope", kind, flowId, text, entryId, grantId, ttlSeconds
        )

    override fun importSharedEnvelope(
        envelopeText: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("import_shared_envelope", envelopeText)

    // -- Slice 64: LAN pairing passthroughs --------------------------------

    override fun startLanPairing(
        host: String?,
        port: Int?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("start_lan_pairing", host, port)

    override fun stopLanPairing(): JumiCoreBridge.SharedProjectReply =
        sharedCall("stop_lan_pairing")

    override fun lanPairingStatus(): JumiCoreBridge.SharedProjectReply =
        sharedCall("lan_pairing_status")

    override fun sendLanPairingInvite(
        baseUrl: String?,
        envelopeText: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("send_lan_pairing_invite", baseUrl, envelopeText)

    override fun sendLanEnvelope(
        baseUrl: String?,
        envelopeText: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("send_lan_envelope", baseUrl, envelopeText)

    // Slice 102: peer LAN liveness passthrough.
    override fun lanPairingPeerStatus(
        baseUrl: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("lan_pairing_peer_status", baseUrl)

    override fun sharedActivityTimeline(
        flowId: String?,
    ): JumiCoreBridge.SharedProjectReply =
        sharedCall("shared_activity_timeline", flowId)


    // -- Slice 61: home-status passthrough ---------------------------------
    //
    // Typed wrapper over the bridge `ui_home_status` function, reached
    // by the same callAttr-by-name pattern as handle() above.
    // Host-invoked only: nothing here is triggered from transcript
    // text, and every count is live Python state - the UI invents
    // nothing of its own.

    override fun homeStatus(): JumiCoreBridge.UiHomeReply {
        val mod = module ?: return homeFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr("ui_home_status") ?: return homeFailure("null_result")
            val raw = result.asMap() ?: return homeFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            homeReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python home call failed", t)
            homeFailure("python_error")
        }
    }

    private fun homeReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.UiHomeReply = JumiCoreBridge.UiHomeReply(
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        memoryEntries = map["memory_entries"]?.toString()?.toIntOrNull() ?: 0,
        memoryPersistent = map["memory_persistent"]?.toString()
            .equals("true", ignoreCase = true),
        sharedEntries = map["shared_entries"]?.toString()?.toIntOrNull() ?: 0,
        grants = map["grants"]?.toString()?.toIntOrNull() ?: 0,
        flowRuns = map["flow_runs"]?.toString()?.toIntOrNull() ?: 0,
        sharedInstalled = map["shared_installed"]?.toString()
            .equals("true", ignoreCase = true),
        sharedPersistent = map["shared_persistent"]?.toString()
            .equals("true", ignoreCase = true),
        modelConfigured = map["model_configured"]?.toString()
            .equals("true", ignoreCase = true),
        modelLoaded = map["model_loaded"]?.toString()
            .equals("true", ignoreCase = true),
        hasLastTurn = map["has_last_turn"]?.toString()
            .equals("true", ignoreCase = true),
        lastTool = map["last_tool"]?.toString().orEmpty(),
        lastStatus = map["last_status"]?.toString().orEmpty(),
        lastVerified = map["last_verified"]?.toString()
            .equals("true", ignoreCase = true),
        todayText = map["today_text"]?.toString().orEmpty(),
        permissionsText = map["permissions_text"]?.toString().orEmpty(),
        memoryText = map["memory_text"]?.toString().orEmpty(),
        yourDataText = map["your_data_text"]?.toString().orEmpty(),
    )

    private fun homeFailure(reason: String) =
        JumiCoreBridge.UiHomeReply(ok = false, reason = reason).also {
            Log.w(TAG, "home status failure: $reason")
        }

    // -- Slice 63: permission-gateway + memory panel passthroughs -------
    //
    // Same callAttr-by-name flat pattern as homeStatus() above.
    // Host-invoked only; approval alone still grants nothing - only
    // these owner-invoked calls create/revoke real gateway grants.

    override fun permissionGatewayStatus(): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("permission_gateway_status")

    override fun permissionGatewayGrants(): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("permission_gateway_grants")

    override fun grantPermissionGateway(
        subject: String,
        subjectKind: String,
        resource: String,
        resourceId: String,
        capability: String,
        duration: String,
        ttlSeconds: Int?,
        memoryScope: String,
        projectId: String,
    ): JumiCoreBridge.PermissionGatewayReply = permissionCall(
        "grant_permission_gateway",
        subject, subjectKind, resource, resourceId, capability,
        duration, ttlSeconds, memoryScope, projectId,
    )

    override fun revokePermissionGrant(grantId: String): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("revoke_permission_grant", grantId)

    override fun approvalDetail(token: String): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("approval_detail", token)

    override fun grantSessionAllowForToken(token: String): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("grant_session_allow_for_token", token)

    override fun outcomeReceipt(): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("outcome_receipt")

    override fun activityLog(): JumiCoreBridge.PermissionGatewayReply =
        permissionCall("activity_log")

    // Slice 70: bounded secure send box. Host-invoked only; the
    // entered value goes one way (here -> Python) and the reply is
    // metadata only, so it can never land in a bubble or an audit.
    override fun secureInputStatus(): JumiCoreBridge.SecureInputReply =
        secureCall("secure_input_status")

    // Slice 104: honest durable-custody state from the registered
    // Kotlin Keystore bridge; never a fake custody claim.
    override fun secureCustodyStatus(): JumiCoreBridge.CustodyStatusReply =
        custodyCall("secure_custody_status")

    // Slice 105: durable-secret save request opens the existing
    // secure sheet; vault entries/retrieve serve the custody
    // panel only and never carry a value into chat or logs.
    override fun requestDurableSecret(
        kind: String,
        site: String,
    ): JumiCoreBridge.SecureInputReply =
        secureCall("secure_input_request_durable_secret", kind, site)

    override fun secureCustodyEntries(): JumiCoreBridge.CustodyEntriesReply =
        custodyEntriesCall("secure_custody_entries")

    override fun secureCustodyRetrieve(
        handle: String,
    ): JumiCoreBridge.CustodyRetrieveReply =
        custodyRetrieveCall("secure_custody_retrieve", handle)

    private fun custodyCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.CustodyStatusReply {
        val mod = module ?: return custodyFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return custodyFailure("null_result")
            val raw = result.asMap() ?: return custodyFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            custodyReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python custody call '$fn' failed", t)
            custodyFailure("python_error")
        }
    }

    private fun custodyReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.CustodyStatusReply = JumiCoreBridge.CustodyStatusReply(
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        available = map["available"]?.toString().equals("true", ignoreCase = true),
        keystoreBacked = map["keystore_backed"]?.toString().equals("true", ignoreCase = true),
    )

    private fun custodyFailure(reason: String) =
        JumiCoreBridge.CustodyStatusReply(ok = false, reason = reason).also {
            Log.w(TAG, "custody failure: $reason")
        }

    // Slice 105: vault metadata/retrieve calls (direct host). The
    // retrieve value is mapped for the owner panel only; failure
    // logs carry the reason string, never a value.
    private fun custodyEntriesCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.CustodyEntriesReply {
        val mod = module ?: return custodyEntriesFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return custodyEntriesFailure("null_result")
            val raw = result.asMap() ?: return custodyEntriesFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.CustodyEntriesReply(
                ok = map["ok"]?.toString().equals("true", ignoreCase = true),
                reason = map["reason"]?.toString().orEmpty(),
                count = map["count"]?.toString()?.toIntOrNull() ?: 0,
                entriesText = map["entries_text"]?.toString().orEmpty(),
            )
        } catch (t: Throwable) {
            Log.e(TAG, "python custody-entries call '$fn' failed", t)
            custodyEntriesFailure("python_error")
        }
    }

    private fun custodyEntriesFailure(reason: String) =
        JumiCoreBridge.CustodyEntriesReply(ok = false, reason = reason).also {
            Log.w(TAG, "custody-entries failure: $reason")
        }

    private fun custodyRetrieveCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.CustodyRetrieveReply {
        val mod = module ?: return custodyRetrieveFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return custodyRetrieveFailure("null_result")
            val raw = result.asMap() ?: return custodyRetrieveFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.CustodyRetrieveReply(
                ok = map["ok"]?.toString().equals("true", ignoreCase = true),
                reason = map["reason"]?.toString().orEmpty(),
                value = map["value"]?.toString().orEmpty(),
            )
        } catch (t: Throwable) {
            Log.e(TAG, "python custody-retrieve call '$fn' failed", t)
            custodyRetrieveFailure("python_error")
        }
    }

    private fun custodyRetrieveFailure(reason: String) =
        JumiCoreBridge.CustodyRetrieveReply(ok = false, reason = reason).also {
            Log.w(TAG, "custody-retrieve failure: $reason")
        }

    // Slice 100: pairing SAS. pairingSasDisplay is the only reply
    // that may carry the owner's own 6-digit code; the request and
    // verified replies never return it.
    override fun pairingSasDisplay(
        peerJumi: String,
    ): JumiCoreBridge.PairingSasReply =
        sasCall("pairing_sas_display", peerJumi)

    override fun requestPairingSasCode(
        peerJumi: String,
    ): JumiCoreBridge.PairingSasReply =
        sasCall("secure_input_request_pairing_sas", peerJumi)

    override fun pairingSasVerified(
        peerJumi: String,
    ): JumiCoreBridge.PairingSasReply =
        sasCall("pairing_sas_verified", peerJumi)

    private fun sasCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.PairingSasReply {
        val mod = module ?: return sasFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return sasFailure("null_result")
            val raw = result.asMap() ?: return sasFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            sasReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python pairing-SAS call '$fn' failed", t)
            sasFailure("python_error")
        }
    }

    private fun sasReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.PairingSasReply = JumiCoreBridge.PairingSasReply(
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        pairingId = map["pairing_id"]?.toString().orEmpty(),
        code = map["code"]?.toString().orEmpty(),
        verified = map["verified"]?.toString().equals("true", ignoreCase = true),
        hasPending = map["has_pending"]?.toString().equals("true", ignoreCase = true),
        requestId = map["request_id"]?.toString().orEmpty(),
    )

    private fun sasFailure(reason: String) =
        JumiCoreBridge.PairingSasReply(ok = false, reason = reason).also {
            Log.w(TAG, "pairing-SAS failure: $reason")
        }

    override fun submitSecureInput(
        requestId: String,
        value: String,
    ): JumiCoreBridge.SecureInputReply =
        secureCall("submit_secure_input", requestId, value)

    override fun cancelSecureInput(requestId: String): JumiCoreBridge.SecureInputReply =
        secureCall("cancel_secure_input", requestId)

    private fun secureCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.SecureInputReply {
        val mod = module ?: return secureFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return secureFailure("null_result")
            val raw = result.asMap() ?: return secureFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            secureReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python secure-input call '$fn' failed", t)
            secureFailure("python_error")
        }
    }

    private fun secureReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.SecureInputReply = JumiCoreBridge.SecureInputReply(
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        hasPending = map["has_pending"]?.toString().equals("true", ignoreCase = true),
        requestId = map["request_id"]?.toString().orEmpty(),
        kind = map["kind"]?.toString().orEmpty(),
        fieldLabel = map["field_label"]?.toString().orEmpty(),
        destination = map["destination"]?.toString().orEmpty(),
        purpose = map["purpose"]?.toString().orEmpty(),
        submitLabel = map["submit_label"]?.toString().orEmpty(),
        touchTargetDp = map["touch_target_dp"]?.toString()?.toIntOrNull() ?: 48,
    )

    private fun secureFailure(reason: String) =
        JumiCoreBridge.SecureInputReply(ok = false, reason = reason).also {
            Log.w(TAG, "secure-input failure: $reason")
        }

    // Slice 105: opaque relay (direct host). Python validates the
    // envelope allowlist before any network call; unconfigured
    // refuses closed. Packet bodies are never logged here.
    override fun relayStatus(): JumiCoreBridge.RelayReply =
        relayCall("relay_status")

    override fun configureRelayEndpoint(
        endpoint: String,
        relayToken: String,
    ): JumiCoreBridge.RelayReply =
        relayCall("configure_relay_endpoint", endpoint, relayToken)

    override fun relaySendEnvelope(
        packetJson: String,
    ): JumiCoreBridge.RelayReply =
        relayCall("relay_send_envelope", packetJson)

    override fun relaySync(
        senderJumi: String,
        flowId: String,
        pairingId: String,
        projectId: String,
    ): JumiCoreBridge.RelayReply =
        relayCall("relay_sync", senderJumi, flowId, pairingId, projectId)

    private fun relayCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.RelayReply {
        val mod = module ?: return relayFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return relayFailure("null_result")
            val raw = result.asMap() ?: return relayFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.RelayReply(
                ok = map["ok"]?.toString().equals("true", ignoreCase = true),
                reason = map["reason"]?.toString().orEmpty(),
                configured = map["configured"]?.toString().equals("true", ignoreCase = true),
                endpointSet = map["endpoint_set"]?.toString().equals("true", ignoreCase = true),
                posterConfigured = map["poster_configured"]?.toString().equals("true", ignoreCase = true),
                envelope = map["envelope"]?.toString().orEmpty(),
                receiveSupported = map["receive_supported"]?.toString()
                    .equals("true", ignoreCase = true),
                received = map["received"]?.toString()?.toIntOrNull() ?: 0,
                decrypted = map["decrypted"]?.toString()?.toIntOrNull() ?: 0,
                acked = map["acked"]?.toString()?.toIntOrNull() ?: 0,
                failed = map["failed"]?.toString()?.toIntOrNull() ?: 0,
                messages = relayMessages(map["messages_json"]?.toString().orEmpty()),
            )
        } catch (t: Throwable) {
            Log.e(TAG, "python relay call '$fn' failed", t)
            relayFailure("python_error")
        }
    }

    private fun relayMessages(json: String): List<JumiCoreBridge.RelayMessage> {
        val out = mutableListOf<JumiCoreBridge.RelayMessage>()
        try {
            val arr = org.json.JSONArray(json.ifBlank { "[]" })
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                out.add(
                    JumiCoreBridge.RelayMessage(
                        msgId = obj.optString("msg_id"),
                        text = obj.optString("text"),
                    )
                )
            }
        } catch (t: Throwable) {
            Log.w(TAG, "relay messages parse failed", t)
        }
        return out
    }

    private fun relayFailure(reason: String) =
        JumiCoreBridge.RelayReply(ok = false, reason = reason).also {
            Log.w(TAG, "relay failure: $reason")
        }

    // Slice 109: owner-configured web search (direct host).
    // Python owns template validation and the gated tool; this
    // seam only carries the owner's own template in and the
    // value-free status back. Unconfigured refuses closed.
    override fun searchWebStatus(): JumiCoreBridge.SearchWebReply =
        searchCall("search_web_status")

    override fun configureSearchWeb(
        template: String,
    ): JumiCoreBridge.SearchWebReply =
        searchCall("configure_search_web", template)

    private fun searchCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.SearchWebReply {
        val mod = module ?: return searchFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return searchFailure("null_result")
            val raw = result.asMap() ?: return searchFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.SearchWebReply(
                ok = map["ok"]?.toString().equals("true", ignoreCase = true),
                reason = map["reason"]?.toString().orEmpty(),
                configured = map["configured"]?.toString().equals("true", ignoreCase = true),
                templateSet = map["template_set"]?.toString().equals("true", ignoreCase = true),
                fetcherInjected = map["fetcher_injected"]?.toString().equals("true", ignoreCase = true),
                envelope = map["envelope"]?.toString().orEmpty(),
            )
        } catch (t: Throwable) {
            Log.e(TAG, "python search-web call '$fn' failed", t)
            searchFailure("python_error")
        }
    }

    private fun searchFailure(reason: String) =
        JumiCoreBridge.SearchWebReply(ok = false, reason = reason).also {
            Log.w(TAG, "search-web failure: $reason")
        }

    // Slice 71: bounded manual Import memory. Host-invoked only
    // from the details panel; the preview text is the owner's own
    // chosen items (credential-like ones already masked in
    // Python), and approve returns counts only, never content.
    override fun manualImportPreview(
        sourceType: String,
        text: String,
        filename: String,
    ): JumiCoreBridge.ManualImportReply =
        manualImportCall("manual_import_preview", sourceType, text, filename)

    override fun manualImportStatus(): JumiCoreBridge.ManualImportReply =
        manualImportCall("manual_import_status")

    override fun manualImportApproveOnce(
        previewId: String,
        destination: String,
        selectedIdsText: String,
        projectId: String,
        sharedWithText: String,
        participantsText: String,
        ttlSeconds: String,
    ): JumiCoreBridge.ManualImportReply = manualImportCall(
        "manual_import_approve_once", previewId, destination,
        selectedIdsText, projectId, sharedWithText, participantsText,
        ttlSeconds
    )

    override fun manualImportDeny(
        previewId: String,
    ): JumiCoreBridge.ManualImportReply =
        manualImportCall("manual_import_deny", previewId)

    private fun manualImportCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.ManualImportReply {
        val mod = module ?: return manualImportFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args)
                ?: return manualImportFailure("null_result")
            val raw = result.asMap() ?: return manualImportFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            manualImportReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python manual-import call '$fn' failed", t)
            manualImportFailure("python_error")
        }
    }

    private fun manualImportReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.ManualImportReply =
        JumiCoreBridge.ManualImportReply(
            ok = map["ok"]?.toString().equals("true", ignoreCase = true),
            reason = map["reason"]?.toString().orEmpty(),
            previewId = map["preview_id"]?.toString().orEmpty(),
            sourceType = map["source_type"]?.toString().orEmpty(),
            format = map["format"]?.toString().orEmpty(),
            count = map["count"]?.toString()?.toIntOrNull() ?: 0,
            eligibleCount =
                map["eligible_count"]?.toString()?.toIntOrNull() ?: 0,
            storedCount =
                map["stored_count"]?.toString()?.toIntOrNull() ?: 0,
            destination = map["destination"]?.toString().orEmpty(),
            itemsText = map["items_text"]?.toString().orEmpty(),
            hasPending =
                map["has_pending"]?.toString().equals("true", ignoreCase = true),
            touchTargetDp =
                map["touch_target_dp"]?.toString()?.toIntOrNull() ?: 48,
        )

    private fun manualImportFailure(reason: String) =
        JumiCoreBridge.ManualImportReply(ok = false, reason = reason).also {
            Log.w(TAG, "manual-import failure: $reason")
        }

    // Slice 79: multi-agent setup (direct host). Host-invoked only
    // from details-panel owner taps; flat scalar replies only, the
    // execution descriptor never crosses back to Kotlin.
    override fun agentRosterList(): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_roster_list")

    override fun agentRosterAdd(
        name: String, role: String, mascotVariant: String,
        tasksText: String, instruction: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_roster_add", name, role, mascotVariant, tasksText, instruction
    )

    override fun agentRosterUpdate(
        agentId: String, name: String, role: String, mascotVariant: String,
        tasksText: String, instruction: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_roster_update", agentId, name, role, mascotVariant,
        tasksText, instruction
    )

    override fun agentRosterRemove(
        agentId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_roster_remove", agentId)

    override fun agentRosterSetEnabled(
        agentId: String, enabledText: String, confirmedText: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_roster_set_enabled", agentId, enabledText, confirmedText
    )

    override fun agentRosterExecute(
        agentId: String, task: String, resource: String,
        capability: String, resourceId: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_roster_execute", agentId, task, resource, capability, resourceId
    )

    override fun agentRosterRoute(
        text: String, task: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_roster_route", text, task)

    override fun agentRosterResetIterationBudget(): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_roster_reset_iteration_budget")

    // Slice 100: bounded sequential delegation, same host-invoked
    // only rule; every hop is re-gated inside Python.
    override fun agentRosterDelegateChain(
        agentIdsText: String,
        tasksText: String,
        resource: String,
        capability: String,
        resourceId: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_roster_delegate_chain", agentIdsText, tasksText, resource,
        capability, resourceId
    )

    // Slice 110: owner scope acts (same host-invoked-only rule).
    override fun agentScopeGrant(
        agentId: String, resource: String, action: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_scope_grant", agentId, resource, action)

    override fun agentScopeRevoke(
        agentId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_scope_revoke", agentId)

    override fun agentScopeStatus(
        agentId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_scope_status", agentId)

    // Slice 123: multi-agent team acts (same host-invoked-only
    // rule); bounded concurrency and queueing stay inside Python,
    // and every sub-task re-runs the one roster gate there.
    override fun agentTeamSubmit(
        planId: String, agentIdsText: String, tasksText: String,
        resource: String, capability: String,
    ): JumiCoreBridge.AgentRosterReply = agentRosterCall(
        "agent_team_submit", planId, agentIdsText, tasksText, resource,
        capability
    )

    override fun agentTeamStatus(
        planId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_status", planId)

    override fun agentTeamPause(
        taskId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_pause", taskId)

    override fun agentTeamResume(
        taskId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_resume", taskId)

    override fun agentTeamCancel(
        taskId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_cancel", taskId)

    override fun agentTeamReassign(
        taskId: String, newAgentId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_reassign", taskId, newAgentId)

    override fun agentTeamArchive(
        planId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_archive", planId)

    override fun agentTeamRestore(
        planId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_restore", planId)

    override fun agentTeamMerge(
        planId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_merge", planId)

    override fun agentTeamWorkspace(
        planId: String,
    ): JumiCoreBridge.AgentRosterReply =
        agentRosterCall("agent_team_workspace", planId)

    private fun agentRosterCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.AgentRosterReply {
        val mod = module ?: return agentRosterFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args)
                ?: return agentRosterFailure("null_result")
            val raw = result.asMap() ?: return agentRosterFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            agentRosterReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python agent-roster call '$fn' failed", t)
            agentRosterFailure("python_error")
        }
    }

    private fun agentRosterReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.AgentRosterReply =
        JumiCoreBridge.AgentRosterReply(
            ok = map["ok"]?.toString().equals("true", ignoreCase = true),
            reason = map["reason"]?.toString().orEmpty(),
            agentId = map["agent_id"]?.toString().orEmpty(),
            role = map["role"]?.toString().orEmpty(),
            task = map["task"]?.toString().orEmpty(),
            routed = map["routed"]?.toString().equals("true", ignoreCase = true),
            allowed = map["allowed"]?.toString().equals("true", ignoreCase = true),
            executed = map["executed"]?.toString().equals("true", ignoreCase = true),
            executorWired = map["executor_wired"]?.toString().equals("true", ignoreCase = true),
            gateRequired = map["gate_required"]?.toString()?.toBooleanStrictOrNull() ?: true,
            count = map["count"]?.toString()?.toIntOrNull() ?: 0,
            enabledCount = map["enabled_count"]?.toString()?.toIntOrNull() ?: 0,
            disabledCount = map["disabled_count"]?.toString()?.toIntOrNull() ?: 0,
            iterationBudgetMax = map["iteration_budget_max"]?.toString()?.toIntOrNull() ?: 0,
            iterationBudgetUsed = map["iteration_budget_used"]?.toString()?.toIntOrNull() ?: 0,
            iterationBudgetRemaining = map["iteration_budget_remaining"]?.toString()?.toIntOrNull() ?: 0,
            agentsText = map["agents_text"]?.toString().orEmpty(),
            agentsJson = map["agents_json"]?.toString().orEmpty().ifBlank { "[]" },
            touchTargetDp = map["touch_target_dp"]?.toString()?.toIntOrNull() ?: 48,
            scopeEnforced = map["scope_enforced"]?.toString().equals("true", ignoreCase = true),
            scopeRevoked = map["scope_revoked"]?.toString().equals("true", ignoreCase = true),
            scopeResources = map["resources"]?.toString().orEmpty(),
            scopeCapabilities = map["capabilities"]?.toString().orEmpty(),
            scopeMemoryScopes = map["memory_scopes"]?.toString().orEmpty(),
            scopeProjectId = map["project_id"]?.toString().orEmpty(),
            planId = map["plan_id"]?.toString().orEmpty(),
            taskId = map["task_id"]?.toString().orEmpty(),
            taskIds = map["task_ids"]?.toString().orEmpty(),
            queued = map["queued"]?.toString()?.toIntOrNull() ?: 0,
            running = map["running"]?.toString()?.toIntOrNull() ?: 0,
            done = map["done"]?.toString()?.toIntOrNull() ?: 0,
            failed = map["failed"]?.toString()?.toIntOrNull() ?: 0,
            paused = map["paused"]?.toString()?.toIntOrNull() ?: 0,
            cancelled = map["cancelled"]?.toString()?.toIntOrNull() ?: 0,
            archived = map["archived"]?.toString()?.toIntOrNull() ?: 0,
            workspaceText = map["workspace_text"]?.toString().orEmpty(),
        )

    private fun agentRosterFailure(reason: String) =
        JumiCoreBridge.AgentRosterReply(ok = false, reason = reason).also {
            Log.w(TAG, "agent-roster failure: $reason")
        }

    // Slice 81: session-time learning (direct host). Host-
    // invoked only from details-panel owner taps; flat scalars,
    // with the owner's preview lines only while pending.
    override fun dailyLearningStatus(): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learning_status")

    // Slice 102: learning-schedule state (flat scalars; session_time
    // only, background_daily stays design-only / not shipped).
    override fun learningScheduleStatus(): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("learning_schedule_status")

    // Slice 105: owner-tap background_daily approval + due check.
    override fun learningScheduleRequestMode(
        mode: String,
        approvedText: String,
    ): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("learning_schedule_request_mode", mode, approvedText)

    override fun dailyLearningCheckDue(): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learning_check_due")

    override fun dailyLearningPreviewLast(
        destination: String, projectId: String, sharedWithText: String,
        participantsText: String, ttlText: String,
    ): JumiCoreBridge.DailyLearningReply = dailyLearningCall(
        "daily_learning_preview_last", destination, projectId,
        sharedWithText, participantsText, ttlText
    )

    override fun dailyLearningConfirm(
        previewId: String, choice: String,
    ): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learning_confirm", previewId, choice)

    override fun dailyLearningConsolidateLast(
        destination: String, projectId: String, sharedWithText: String,
        participantsText: String, ttlText: String,
    ): JumiCoreBridge.DailyLearningReply = dailyLearningCall(
        "daily_learning_consolidate_last", destination, projectId,
        sharedWithText, participantsText, ttlText
    )

    override fun dailyLearningRevokeSession(): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learning_revoke_session")

    // Slice 93: learned-item panel (same host-invoked-only rule;
    // python fn names live only here, never in transcript paths).
    override fun dailyLearnedList(): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learned_list")

    override fun dailyLearnedInspect(
        entryId: Int,
    ): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learned_inspect", entryId)

    override fun dailyLearnedEdit(
        entryId: Int,
        newText: String,
    ): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learned_edit", entryId, newText)

    override fun dailyLearnedDelete(
        entryId: Int,
    ): JumiCoreBridge.DailyLearningReply =
        dailyLearningCall("daily_learned_delete", entryId)

    private fun dailyLearningCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.DailyLearningReply {
        val mod = module ?: return dailyLearningFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args)
                ?: return dailyLearningFailure("null_result")
            val raw = result.asMap() ?: return dailyLearningFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            dailyLearningReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python daily-learning call '$fn' failed", t)
            dailyLearningFailure("python_error")
        }
    }

    private fun dailyLearningReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.DailyLearningReply =
        JumiCoreBridge.DailyLearningReply(
            ok = map["ok"]?.toString().equals("true", ignoreCase = true),
            reason = map["reason"]?.toString().orEmpty(),
            previewId = map["preview_id"]?.toString().orEmpty(),
            destination = map["destination"]?.toString().orEmpty(),
            count = map["count"]?.toString()?.toIntOrNull() ?: 0,
            eligibleCount = map["eligible_count"]?.toString()?.toIntOrNull() ?: 0,
            storedCount = map["stored_count"]?.toString()?.toIntOrNull() ?: 0,
            duplicateCount = map["duplicate_count"]?.toString()?.toIntOrNull() ?: 0,
            skippedCount = map["skipped_count"]?.toString()?.toIntOrNull() ?: 0,
            learnedCount = map["learned_count"]?.toString()?.toIntOrNull() ?: 0,
            hasPending = map["has_pending"]?.toString().equals("true", ignoreCase = true),
            hasSessionConsent = map["has_session_consent"]?.toString().equals("true", ignoreCase = true),
            trigger = map["trigger"]?.toString().orEmpty().ifBlank { "session_time" },
            gateRequired = map["gate_required"]?.toString()?.toBooleanStrictOrNull() ?: true,
            itemsText = map["items_text"]?.toString().orEmpty(),
            receiptText = map["receipt_text"]?.toString().orEmpty(),
            retainedCount = map["retained_count"]?.toString()?.toIntOrNull() ?: 0,
            touchTargetDp = map["touch_target_dp"]?.toString()?.toIntOrNull() ?: 48,
            entryId = map["entry_id"]?.toString()?.toIntOrNull() ?: 0,
            previousEntryId = map["previous_entry_id"]?.toString()?.toIntOrNull() ?: 0,
            learnedItemsCount = map["learned_items_count"]?.toString()?.toIntOrNull() ?: 0,
            text = map["text"]?.toString().orEmpty(),
            source = map["source"]?.toString().orEmpty(),
            scheduleMode = map["mode"]?.toString().orEmpty(),
            backgroundAvailable = map["background_available"]?.toString().equals("true", ignoreCase = true),
            backgroundApproved = map["background_approved"]?.toString().equals("true", ignoreCase = true),
            backgroundShipped = map["background_shipped"]?.toString().equals("true", ignoreCase = true),
            schedulerShipped = map["scheduler_shipped"]?.toString().equals("true", ignoreCase = true),
            backgroundRequiresApproval = map["background_requires_owner_approval"]?.toString().equals("true", ignoreCase = true),
            modesText = map["modes_text"]?.toString().orEmpty(),
            invariantsText = map["invariants_text"]?.toString().orEmpty(),
            due = map["due"]?.toString().equals("true", ignoreCase = true),
            nextRunAt = map["next_run_at"]?.toString().orEmpty(),
        )

    private fun dailyLearningFailure(reason: String) =
        JumiCoreBridge.DailyLearningReply(ok = false, reason = reason).also {
            Log.w(TAG, "daily-learning failure: $reason")
        }


    // Slice 84: Network peer-E2E panel (direct host). Host-
    // invoked only from details-panel owner taps; flat scalars,
    // own PUBLIC key only in the panel reply.
    override fun peerE2ePanelStatus(): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("peer_e2e_panel_status")

    override fun peerE2ePinKey(
        peerJumi: String,
        publicKeyB64: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("peer_e2e_pin_key", peerJumi, publicKeyB64)

    override fun peerE2eRevokePeerKey(
        peerJumi: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("peer_e2e_revoke_peer_key", peerJumi)

    // Slice 135: QR E2E invite (direct host).
    override fun peerE2eQrInviteMake(): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("peer_e2e_qr_invite_make")

    override fun peerE2eQrInviteAccept(
        link: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("peer_e2e_qr_invite_accept", link)

    override fun phoneInviteClean(
        itemsJson: String,
        query: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("phone_invite_clean", itemsJson, query)

    override fun phoneInviteShareText(
        link: String,
        name: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("phone_invite_share_text", link, name)

    override fun phoneInviteStatus(): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("phone_invite_status")

    override fun groupCreate(
        projectId: String,
        membersJson: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("group_create", projectId, membersJson)

    override fun groupList(): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("group_list")

    override fun groupAdd(
        projectId: String,
        peerJumi: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("group_add", projectId, peerJumi)

    override fun groupRemove(
        projectId: String,
        peerJumi: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("group_remove", projectId, peerJumi)

    override fun groupPublish(
        projectId: String,
        text: String,
        flowId: String,
        pairingId: String,
    ): JumiCoreBridge.PeerE2ePanelReply =
        peerE2eCall("group_publish", projectId, text, flowId, pairingId)

    private fun peerE2eCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.PeerE2ePanelReply {
        val mod = module ?: return peerE2eFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args)
                ?: return peerE2eFailure("null_result")
            val raw = result.asMap() ?: return peerE2eFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            peerE2eReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python peer-e2e panel call '$fn' failed", t)
            peerE2eFailure("python_error")
        }
    }

    private fun peerE2eReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.PeerE2ePanelReply =
        JumiCoreBridge.PeerE2ePanelReply(
            ok = map["ok"]?.toString().equals("true", ignoreCase = true),
            reason = map["reason"]?.toString().orEmpty(),
            configured = map["configured"]?.toString().equals("true", ignoreCase = true),
            available = map["available"]?.toString().equals("true", ignoreCase = true),
            localJumi = map["local_jumi"]?.toString().orEmpty(),
            localFingerprint = map["local_fingerprint"]?.toString().orEmpty(),
            publicKeyB64 = map["public_key_b64"]?.toString().orEmpty(),
            peerCount = map["peer_count"]?.toString()?.toIntOrNull() ?: 0,
            peersText = map["peers_text"]?.toString().orEmpty(),
            touchTargetDp = map["touch_target_dp"]?.toString()?.toIntOrNull() ?: 48,
            qrLink = map["qr_link"]?.toString().orEmpty(),
            peerJumi = map["peer_jumi"]?.toString().orEmpty(),
            peerFingerprint = map["peer_fingerprint"]?.toString().orEmpty(),
            replyLink = map["reply_link"]?.toString().orEmpty(),
            contactsText = map["contacts_text"]?.toString().orEmpty(),
            contactCount = map["contact_count"]?.toString()?.toIntOrNull() ?: 0,
            shareText = map["share_text"]?.toString().orEmpty(),
            localContactsOnly = map["local_contacts_only"]?.toString().equals("true", ignoreCase = true),
            centralLookup = map["central_lookup"]?.toString().equals("true", ignoreCase = true),
            silentSms = map["silent_sms"]?.toString().equals("true", ignoreCase = true),
            groupsText = map["groups_text"]?.toString().orEmpty(),
            groupCount = map["group_count"]?.toString()?.toIntOrNull() ?: 0,
            membersText = map["members_text"]?.toString().orEmpty(),
            memberCount = map["member_count"]?.toString()?.toIntOrNull() ?: 0,
            sentCount = map["sent_count"]?.toString()?.toIntOrNull() ?: 0,
            failedCount = map["failed_count"]?.toString()?.toIntOrNull() ?: 0,
            resultsText = map["results_text"]?.toString().orEmpty(),
            packetsJson = map["packets_json"]?.toString().orEmpty(),
        )

    private fun peerE2eFailure(reason: String) =
        JumiCoreBridge.PeerE2ePanelReply(ok = false, reason = reason).also {
            Log.w(TAG, "peer-e2e panel failure: $reason")
        }

    override fun memoryInspect(): JumiCoreBridge.MemoryPanelReply =
        memoryCall("memory_inspect")

    override fun memoryExport(): JumiCoreBridge.MemoryPanelReply =
        memoryCall("memory_export_text")

    override fun memoryForget(entryId: Int): JumiCoreBridge.MemoryPanelReply =
        memoryCall("memory_forget", entryId)

    override fun memoryDeleteAll(): JumiCoreBridge.MemoryPanelReply =
        memoryCall("memory_delete_all")

    private fun permissionCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.PermissionGatewayReply {
        val mod = module ?: return permissionFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return permissionFailure("null_result")
            val raw = result.asMap() ?: return permissionFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            permissionReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python permission call '$fn' failed", t)
            permissionFailure("python_error")
        }
    }

    private fun permissionReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.PermissionGatewayReply = JumiCoreBridge.PermissionGatewayReply(
        ok = map["ok"]?.toString()?.equals("true", ignoreCase = true)
            ?: map["installed"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        installed = map["installed"]?.toString().equals("true", ignoreCase = true),
        optOut = map["opt_out"]?.toString().equals("true", ignoreCase = true),
        snapshotEncrypted = map["snapshot_encrypted"]?.toString()
            .equals("true", ignoreCase = true),
        grants = map["grants"]?.toString()?.toIntOrNull() ?: 0,
        active = map["active"]?.toString()?.toIntOrNull() ?: 0,
        revoked = map["revoked"]?.toString()?.toIntOrNull() ?: 0,
        auditEntries = map["audit_entries"]?.toString()?.toIntOrNull() ?: 0,
        grantId = map["grant_id"]?.toString().orEmpty(),
        grantsText = map["grants_text"]?.toString().orEmpty(),
        tool = map["tool"]?.toString().orEmpty(),
        actionTitle = map["action_title"]?.toString().orEmpty(),
        resource = map["resource"]?.toString().orEmpty(),
        resourceId = map["resource_id"]?.toString().orEmpty(),
        capability = map["capability"]?.toString().orEmpty(),
        memoryScope = map["memory_scope"]?.toString().orEmpty(),
        memoryDestination = map["memory_destination"]?.toString().orEmpty(),
        projectId = map["project_id"]?.toString().orEmpty(),
        purpose = map["purpose"]?.toString().orEmpty(),
        durationText = map["duration"]?.toString().orEmpty(),
        hasMapping = map["has_mapping"]?.toString().equals("true", ignoreCase = true),
        sessionAllowed = map["session_allowed"]?.toString().equals("true", ignoreCase = true),
        groupCount = map["group_count"]?.toString()?.toIntOrNull() ?: 0,
        routineRead = map["routine_read"]?.toString().equals("true", ignoreCase = true),
        completedLocally = map["completed_locally"]?.toString().equals("true", ignoreCase = true),
        sharedExternally = map["shared_externally"]?.toString().orEmpty(),
        activityText = map["activity_text"]?.toString().orEmpty(),
        token = map["token"]?.toString().orEmpty(),
    )

    private fun permissionFailure(reason: String) =
        JumiCoreBridge.PermissionGatewayReply(ok = false, reason = reason).also {
            Log.w(TAG, "permission gateway failure: $reason")
        }

    private fun memoryCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.MemoryPanelReply {
        val mod = module ?: return memoryFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return memoryFailure("null_result")
            val raw = result.asMap() ?: return memoryFailure("not_a_dict")
            val map = raw.entries.associate { it.key.toString() to it.value }
            memoryReply(map)
        } catch (t: Throwable) {
            Log.e(TAG, "python memory call '$fn' failed", t)
            memoryFailure("python_error")
        }
    }

    private fun memoryReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.MemoryPanelReply = JumiCoreBridge.MemoryPanelReply(
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        count = map["count"]?.toString()?.toIntOrNull() ?: 0,
        entryId = map["entry_id"]?.toString()?.toIntOrNull() ?: 0,
        entriesText = map["entries_text"]?.toString().orEmpty(),
        exportText = map["export_text"]?.toString().orEmpty(),
    )

    private fun memoryFailure(reason: String) =
        JumiCoreBridge.MemoryPanelReply(ok = false, reason = reason).also {
            Log.w(TAG, "memory panel failure: $reason")
        }

    private fun sharedCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.SharedProjectReply {
        val mod = module ?: return sharedFailure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return sharedFailure("null_result")
            val raw = result.asMap() ?: return sharedFailure("not_a_dict")
            // Same projection as call(): Chaquopy asMap() keys are
            // PyObject, not String.
            val map = raw.entries.associate { it.key.toString() to it.value }
            sharedReply(map)
        } catch (t: Throwable) {
            // A Python exception must never escape into the host.
            Log.e(TAG, "python shared call '$fn' failed", t)
            sharedFailure("python_error")
        }
    }

    private fun sharedReply(
        map: Map<String, Any?>,
    ): JumiCoreBridge.SharedProjectReply = JumiCoreBridge.SharedProjectReply(
        // Python booleans stringify to "True"/"False" (see configure).
        ok = map["ok"]?.toString().equals("true", ignoreCase = true),
        reason = map["reason"]?.toString().orEmpty(),
        flowId = map["flow_id"]?.toString().orEmpty(),
        projectId = map["project_id"]?.toString().orEmpty(),
        state = map["state"]?.toString().orEmpty(),
        grantPresent = map["grant_present"]?.toString()
            .equals("true", ignoreCase = true),
        entryId = map["entry_id"]?.toString()?.toIntOrNull(),
        grantId = map["grant_id"]?.toString(),
        pairingId = map["pairing_id"]?.toString().orEmpty(),
        kind = map["kind"]?.toString().orEmpty(),
        envelope = map["envelope"]?.toString(),
        timelineText = map["timeline_text"]?.toString().orEmpty(),
    )

    private fun sharedFailure(reason: String) =
        JumiCoreBridge.SharedProjectReply(ok = false, reason = reason).also {
            Log.w(TAG, "shared lifecycle failure: $reason")
        }

    private fun call(fn: String, arg: String, locked: Boolean): JumiCoreBridge.TransportReply {
        val mod = module ?: return failure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, arg, locked) ?: return failure("null_result")
            val raw = result.asMap() ?: return failure("not_a_dict")
            // Chaquopy asMap() keys are PyObject, not String - project to a
            // plain string-keyed map so the frozen wire keys can be read.
            val map = raw.entries.associate { it.key.toString() to it.value }
            JumiCoreBridge.TransportReply(
                spoken = map["spoken"]?.toString().orEmpty(),
                status = map["status"]?.toString() ?: "failed",
                pendingToken = map["pending_token"]?.toString(),
                navigation = map["navigation"]?.toString().orEmpty(),
            )
        } catch (t: Throwable) {
            // A Python exception must never escape into the voice session.
            Log.e(TAG, "python call '$fn' failed", t)
            failure("python_error")
        }
    }

    private fun failure(reason: String) = JumiCoreBridge.TransportReply(
        spoken = "Sorry, something went wrong. Nothing was changed.",
        status = "failed",
    ).also { Log.w(TAG, "transport failure: $reason") }


    // -- Host wiring (Work 1-5 takeover): Pocket / Copilot / Phone / Hub ----
    // Direct callAttr-by-name passthroughs over the bridge host functions.
    // Host-invoked only (hub_execute is additionally reached from handle()
    // for deterministic hub intents in Python). Failures return ok=false
    // with a reason; nothing here throws into the caller.

    override fun pocketInspect(repoUrl: String): JumiCoreBridge.PocketReply =
        pocketCall("pocket_inspect", repoUrl)

    override fun pocketApproveRun(
        workspaceId: String,
        userConfirmed: Boolean,
        allowDependencyDownload: Boolean,
    ): JumiCoreBridge.PocketReply = pocketCall(
        "pocket_approve_run", workspaceId, userConfirmed, allowDependencyDownload,
    )

    override fun pocketRun(
        workspaceId: String,
        commandJson: String,
    ): JumiCoreBridge.PocketReply =
        pocketCall("pocket_run", workspaceId, commandJson)

    override fun pocketStop(): JumiCoreBridge.PocketReply =
        pocketCall("pocket_stop")

    override fun pocketListFiles(workspaceId: String): JumiCoreBridge.PocketReply =
        pocketCall("pocket_list_files", workspaceId)

    override fun pocketReadFile(workspaceId: String, relativePath: String): JumiCoreBridge.PocketReply =
        pocketCall("pocket_read_file", workspaceId, relativePath)

    override fun pocketSearchFiles(workspaceId: String, query: String): JumiCoreBridge.PocketReply =
        pocketCall("pocket_search_files", workspaceId, query)

    override fun pocketPreviewEdit(
        workspaceId: String,
        relativePath: String,
        replacement: String,
    ): JumiCoreBridge.PocketReply = pocketCall(
        "pocket_preview_edit", workspaceId, relativePath, replacement,
    )

    override fun pocketApplyEdit(
        workspaceId: String,
        relativePath: String,
        replacement: String,
        expectedSha256: String,
        userConfirmed: Boolean,
    ): JumiCoreBridge.PocketReply = pocketCall(
        "pocket_apply_edit", workspaceId, relativePath, replacement, expectedSha256, userConfirmed,
    )

    private fun pocketCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.PocketReply {
        val mod = module ?: return JumiCoreBridge.PocketReply(ok = false, reason = "runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return JumiCoreBridge.PocketReply(ok = false, reason = "null_result")
            val raw = result.asMap() ?: return JumiCoreBridge.PocketReply(ok = false, reason = "not_a_dict")
            WireReplyParsers.pocket(raw.entries.associate { it.key.toString() to it.value })
        } catch (t: Throwable) {
            Log.e(TAG, "python pocket call '$fn' failed", t)
            JumiCoreBridge.PocketReply(ok = false, reason = "python_error")
        }
    }

    override fun copilotStatus(): JumiCoreBridge.CopilotWireReply =
        copilotCall("copilot_status")

    override fun copilotCreate(
        title: String,
        mode: String,
        consent: Boolean,
    ): JumiCoreBridge.CopilotWireReply =
        copilotCall("copilot_create", title, mode, consent)

    override fun copilotControl(
        workspaceId: String,
        action: String,
    ): JumiCoreBridge.CopilotWireReply =
        copilotCall("copilot_control", workspaceId, action)

    override fun copilotRecordStep(
        workspaceId: String,
        label: String,
        status: String,
        permissionDetail: String,
    ): JumiCoreBridge.CopilotWireReply = copilotCall(
        "copilot_record_step", workspaceId, label, status, permissionDetail,
    )

    private fun copilotCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.CopilotWireReply {
        val mod = module ?: return JumiCoreBridge.CopilotWireReply(ok = false, reason = "runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return JumiCoreBridge.CopilotWireReply(ok = false, reason = "null_result")
            val raw = result.asMap() ?: return JumiCoreBridge.CopilotWireReply(ok = false, reason = "not_a_dict")
            WireReplyParsers.copilot(raw.entries.associate { it.key.toString() to it.value })
        } catch (t: Throwable) {
            Log.e(TAG, "python copilot call '$fn' failed", t)
            JumiCoreBridge.CopilotWireReply(ok = false, reason = "python_error")
        }
    }

    override fun phoneControlStatus(): JumiCoreBridge.PhoneControlWireReply =
        phoneWireCall("phone_control_status")

    override fun phoneControlRevokeAll(): JumiCoreBridge.PhoneControlWireReply =
        phoneWireCall("phone_control_revoke_all")

    override fun phoneControlSetRule(
        packageName: String,
        limitMinutes: Int,
        hardBlock: Boolean,
        enabled: Boolean,
        label: String,
    ): JumiCoreBridge.PhoneControlWireReply = phoneWireCall(
        "phone_control_set_rule", packageName, limitMinutes, hardBlock, enabled, label,
    )

    override fun phoneControlOverride(
        packageName: String,
        durationMinutes: Int,
        reason: String,
        userConfirmed: Boolean,
    ): JumiCoreBridge.PhoneControlWireReply = phoneWireCall(
        "phone_control_override", packageName, durationMinutes, reason, userConfirmed,
    )

    override fun phoneControlUpdatePermissions(
        accessibilityEnabled: Boolean,
        usageAccessEnabled: Boolean,
        overlayPermissionGranted: Boolean,
        mediaProjectionConsent: Boolean,
    ): JumiCoreBridge.PhoneControlWireReply = phoneWireCall(
        "phone_control_update_permissions",
        accessibilityEnabled, usageAccessEnabled,
        overlayPermissionGranted, mediaProjectionConsent,
    )

    override fun phoneControlForeground(
        packageName: String,
        isPasswordScreen: Boolean,
    ): JumiCoreBridge.PhoneControlWireReply = phoneWireCall(
        "phone_control_foreground", packageName, isPasswordScreen,
    )

    private fun phoneWireCall(
        fn: String,
        vararg args: Any?,
    ): JumiCoreBridge.PhoneControlWireReply {
        val mod = module ?: return JumiCoreBridge.PhoneControlWireReply(ok = false, reason = "runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, *args) ?: return JumiCoreBridge.PhoneControlWireReply(ok = false, reason = "null_result")
            val raw = result.asMap() ?: return JumiCoreBridge.PhoneControlWireReply(ok = false, reason = "not_a_dict")
            WireReplyParsers.phoneControl(raw.entries.associate { it.key.toString() to it.value })
        } catch (t: Throwable) {
            Log.e(TAG, "python phone-control call '$fn' failed", t)
            JumiCoreBridge.PhoneControlWireReply(ok = false, reason = "python_error")
        }
    }

    override fun hubExecute(text: String, workspaceId: String): JumiCoreBridge.HubReply {
        val mod = module ?: return JumiCoreBridge.HubReply(ok = false, reason = "runtime_not_loaded")
        return try {
            val result = mod.callAttr("hub_execute", text, workspaceId)
                ?: return JumiCoreBridge.HubReply(ok = false, reason = "null_result")
            val raw = result.asMap() ?: return JumiCoreBridge.HubReply(ok = false, reason = "not_a_dict")
            WireReplyParsers.hub(raw.entries.associate { it.key.toString() to it.value })
        } catch (t: Throwable) {
            Log.e(TAG, "python hub call failed", t)
            JumiCoreBridge.HubReply(ok = false, reason = "python_error")
        }
    }

    private companion object {
        const val TAG = "ChaquopyVoiceTransport"
        const val PY_ENTRY = "jumi_runtime.android_bridge"
    }
}
