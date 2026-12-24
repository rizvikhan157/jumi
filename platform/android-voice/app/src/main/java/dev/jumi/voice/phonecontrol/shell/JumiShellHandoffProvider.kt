package dev.jumi.voice.phonecontrol.shell

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.net.Uri
import android.os.Binder
import android.os.Bundle
import dev.jumi.voice.phonecontrol.JumiPhoneSessions
import dev.jumi.voice.phonecontrol.JumiShellHelperClient
import java.security.MessageDigest

/**
 * Receiver ContentProvider for Jumi's opt-in Wireless Debugging shell-uid (2000)
 * helper binder handoff.
 *
 * Security invariants:
 * - Default-deny: refuses every handoff unless a non-blank one-shot session
 *   token was previously registered via [expectToken].
 * - Hard UID check: accepts calls ONLY from Android shell uid (2000); root
 *   (uid 0) and arbitrary app uids are always rejected.
 * - Constant-time token comparison and immediate token clear after acceptance
 *   so handoff bundles cannot be replayed.
 */
class JumiShellHandoffProvider : ContentProvider() {

    override fun onCreate(): Boolean = true

    override fun call(method: String, arg: String?, extras: Bundle?): Bundle {
        if (method != JumiShellHelperMain.HANDOFF_METHOD) {
            return response(false, "unknown_method")
        }
        val callingUid = Binder.getCallingUid()
        if (callingUid != JumiShellService.SHELL_UID) {
            return response(false, "rejected_caller_uid_$callingUid")
        }
        val expected = pendingToken
        if (expected.isNullOrBlank()) {
            return response(false, "no_pending_handoff_token")
        }
        if (extras == null) {
            return response(false, "missing_extras")
        }
        val token = extras.getString(JumiShellHelperMain.KEY_TOKEN)
        if (token.isNullOrEmpty() || !constantTimeEquals(expected, token)) {
            return response(false, "invalid_handoff_token")
        }
        val declaredUid = extras.getInt(JumiShellHelperMain.KEY_UID, -1)
        if (declaredUid != JumiShellService.SHELL_UID) {
            return response(false, "rejected_declared_uid_$declaredUid")
        }
        val rawBinder = extras.getBinder(JumiShellHelperMain.KEY_BINDER)
            ?: return response(false, "missing_binder")
        val stub = IJumiShell.Stub.asInterface(rawBinder)
            ?: return response(false, "invalid_binder_interface")

        // Consume one-shot nonce immediately before attaching to prevent replay.
        pendingToken = null
        val client = JumiShellHelperClient(stub)
        val listener = onBinderAccepted
        val (ok, reason) = if (listener != null) {
            listener(client)
        } else {
            val result = JumiPhoneSessions.attachShellHelper(client, pairedConfirmed = true)
            if (result.first) {
                JumiPhoneSessions.setWirelessDebuggingPaired(true)
            }
            result
        }
        return response(ok, reason)
    }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?,
    ): Cursor? = null

    override fun getType(uri: Uri): String? = null
    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int = 0
    override fun update(
        uri: Uri,
        values: ContentValues?,
        selection: String?,
        selectionArgs: Array<out String>?,
    ): Int = 0

    companion object {
        @Volatile
        private var pendingToken: String? = null

        @Volatile
        var onBinderAccepted: ((JumiShellHelperClient) -> Pair<Boolean, String>)? = null

        fun expectToken(nonce: String): Boolean {
            if (nonce.isBlank()) return false
            pendingToken = nonce
            return true
        }

        fun clearPendingToken() {
            pendingToken = null
        }

        internal fun constantTimeEquals(a: String, b: String): Boolean =
            MessageDigest.isEqual(a.toByteArray(Charsets.UTF_8), b.toByteArray(Charsets.UTF_8))

        private fun response(accepted: Boolean, reason: String): Bundle = Bundle().apply {
            putBoolean("accepted", accepted)
            putString("reason", reason)
        }
    }
}
