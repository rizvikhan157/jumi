package dev.jumi.voice.phonecontrol

import android.os.RemoteException
import android.view.Surface
import dev.jumi.voice.phonecontrol.shell.IJumiShell

/**
 * Binder client implementing [JumiShellHelperTransport] over [IJumiShell].
 *
 * Security invariants:
 * - Verifies the remote helper runs as Android shell uid (2000) before
 *   treating the connection as ready (no root uid 0 accepted).
 * - Fails closed on dead binders or [RemoteException].
 * - Always used behind [JumiShellHelperBridge], which enforces
 *   [JumiAccessOnboardingGate], password blocking, and stop-before-pay.
 */
class JumiShellHelperClient(
    private val binder: IJumiShell,
) : JumiShellHelperTransport {

    private fun isTrustedShellBinder(): Boolean {
        val raw = binder.asBinder() ?: return false
        if (!raw.isBinderAlive) return false
        val id = try {
            binder.identity()
        } catch (_: RemoteException) {
            return false
        } ?: return false
        return id.size >= 2 && id[0] == SHELL_UID
    }

    override fun isConnected(): Boolean = isTrustedShellBinder()

    override fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Int {
        if (!isTrustedShellBinder() || !surface.isValid) return -1
        return try {
            binder.createDisplay(surface, width, height, dpi)
        } catch (_: RemoteException) {
            -1
        }
    }

    override fun resizeDisplay(
        displayId: Int,
        surface: Surface,
        width: Int,
        height: Int,
        dpi: Int,
    ): Boolean {
        if (!isTrustedShellBinder() || displayId < 0 || !surface.isValid) return false
        return try {
            binder.resizeDisplay(displayId, surface, width, height, dpi)
        } catch (_: RemoteException) {
            false
        }
    }

    override fun releaseDisplay(displayId: Int) {
        if (displayId < 0) return
        runCatching { binder.releaseDisplay(displayId) }
    }

    override fun launchOnDisplay(packageName: String, displayId: Int): Boolean {
        if (!isTrustedShellBinder() || packageName.isBlank() || displayId < 0) return false
        return try {
            binder.startApp(displayId, packageName) == START_APP_OK
        } catch (_: RemoteException) {
            false
        }
    }

    override fun injectTap(displayId: Int, x: Int, y: Int): Boolean {
        if (!isTrustedShellBinder() || displayId < 0) return false
        return try {
            binder.injectTap(displayId, x, y)
        } catch (_: RemoteException) {
            false
        }
    }

    override fun injectKey(displayId: Int, keyCode: Int): Boolean {
        if (!isTrustedShellBinder() || displayId < 0) return false
        return try {
            binder.injectKey(displayId, keyCode)
        } catch (_: RemoteException) {
            false
        }
    }

    override fun disconnect() {
        runCatching { binder.releaseAll() }
    }

    companion object {
        const val SHELL_UID = 2000
        const val START_APP_OK = 0
    }
}
