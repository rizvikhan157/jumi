package dev.jumi.voice.phonecontrol

import android.app.ActivityOptions
import android.content.Context
import android.content.Intent
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.util.Log
import android.view.Surface

/**
 * Jumi-original virtual-display host seam (track 1, 2026-12-20). Not
 * upstream code: this is the Jumi-style equivalent of the display-owner
 * side of Mika's shell service, restricted to public Android APIs so it
 * needs no root, no Shizuku and no shell-uid helper process.
 *
 * What this host can do from Jumi's own uid:
 * - create/resize/release a public virtual display that renders into a
 *   caller-supplied [Surface] (the seated Mika `AgentDisplay` frame
 *   pipeline consumes it), using only the public flags
 *   [DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC] and
 *   [DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY];
 * - dispatch a launch intent aimed at that display id through the public
 *   [ActivityOptions.setLaunchDisplayId] API. The dispatch result is
 *   reported honestly by callers as unverified on device.
 *
 * What it deliberately cannot do (precise blocker, see
 * docs/MIKA_TRACK1_AGENTDISPLAY_AUDIT.md): trusted/own-focus display-group
 * flags, touch/key injection into the display, hidden-binder task moves,
 * fullscreen windowing/IME policy and rotation freezing. Those need the
 * upstream shell-uid helper, which is absent by design (no root, no
 * Shizuku). Nothing here uses reflection or hidden APIs.
 */
interface JumiVirtualDisplayHost {
    /** Returns the new display id, or -1 when creation failed. */
    fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Int

    fun resizeDisplay(displayId: Int, surface: Surface, width: Int, height: Int, dpi: Int): Boolean

    fun releaseDisplay(displayId: Int)

    /** Best-effort public-API launch dispatch; false when nothing was dispatched. */
    fun launchOnDisplay(packageName: String, displayId: Int): Boolean
}

/** Narrow seam kept independent of the app's Binder bridge for host-side compilation. */
interface JumiShellDisplayTransport {
    fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Pair<Int, String>
    fun resizeDisplay(displayId: Int, surface: Surface, width: Int, height: Int, dpi: Int): Pair<Boolean, String>
    fun releaseDisplay(displayId: Int)
    fun launchOnDisplay(packageName: String, displayId: Int): Pair<Boolean, String>
}

/** Session-owned facade over the confirmed shell-uid helper connection. */
class ShellVirtualDisplayHost(
    private val bridge: JumiShellDisplayTransport,
) : JumiVirtualDisplayHost {
    private val ownedIds = linkedSetOf<Int>()

    @Synchronized
    override fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Int {
        val (id, _) = bridge.createDisplay(surface, width, height, dpi)
        if (id >= 0) ownedIds.add(id)
        return id
    }

    @Synchronized
    override fun resizeDisplay(displayId: Int, surface: Surface, width: Int, height: Int, dpi: Int): Boolean =
        displayId in ownedIds && bridge.resizeDisplay(displayId, surface, width, height, dpi).first

    @Synchronized
    override fun releaseDisplay(displayId: Int) {
        if (ownedIds.remove(displayId)) bridge.releaseDisplay(displayId)
    }

    @Synchronized
    override fun launchOnDisplay(packageName: String, displayId: Int): Boolean =
        displayId in ownedIds && bridge.launchOnDisplay(packageName, displayId).first

    @Synchronized
    fun releaseAll() {
        ownedIds.toList().forEach { bridge.releaseDisplay(it) }
        ownedIds.clear()
    }
}

/**
 * Public-API [JumiVirtualDisplayHost] backed by [DisplayManager].
 * One instance per agent session (owned by `JumiPhoneSessions`); every
 * method is synchronized because [VirtualDisplay] handles are not
 * thread-safe to mutate concurrently.
 */
class PublicVirtualDisplayHost(context: Context) : JumiVirtualDisplayHost {

    private val appContext: Context = context.applicationContext
    private val displayManager: DisplayManager? =
        appContext.getSystemService(DisplayManager::class.java)
    private val displays = mutableMapOf<Int, VirtualDisplay>()
    private var nextId = 1

    private fun sizesValid(width: Int, height: Int, dpi: Int, surface: Surface): Boolean =
        width in 1..MAX_DIMENSION && height in 1..MAX_DIMENSION &&
            dpi in MIN_DPI..MAX_DPI && surface.isValid

    @Synchronized
    override fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Int {
        if (!sizesValid(width, height, dpi, surface)) return -1
        val flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC or
            DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY
        val vd = try {
            displayManager?.createVirtualDisplay(
                "jumi-agent-$nextId", width, height, dpi, surface, flags,
            )
        } catch (t: Throwable) {
            Log.w(TAG, "createVirtualDisplay failed: ${t.javaClass.simpleName}")
            null
        } ?: return -1
        val id = nextId++
        displays[id] = vd
        return id
    }

    @Synchronized
    override fun resizeDisplay(
        displayId: Int,
        surface: Surface,
        width: Int,
        height: Int,
        dpi: Int,
    ): Boolean {
        val vd = displays[displayId] ?: return false
        if (!sizesValid(width, height, dpi, surface)) return false
        return try {
            vd.resize(width, height, dpi)
            vd.setSurface(surface)
            true
        } catch (t: Throwable) {
            Log.w(TAG, "resizeDisplay failed: ${t.javaClass.simpleName}")
            false
        }
    }

    @Synchronized
    override fun releaseDisplay(displayId: Int) {
        val vd = displays.remove(displayId) ?: return
        runCatching { vd.release() }
    }

    /** Release every display owned by this host (revoke-all path). */
    @Synchronized
    fun releaseAll() {
        displays.values.forEach { runCatching { it.release() } }
        displays.clear()
    }

    override fun launchOnDisplay(packageName: String, displayId: Int): Boolean {
        if (packageName.isBlank() || displayId < 0) return false
        val intent = appContext.packageManager.getLaunchIntentForPackage(packageName)
            ?: return false
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val options = ActivityOptions.makeBasic().setLaunchDisplayId(displayId)
        return try {
            appContext.startActivity(intent, options.toBundle())
            true
        } catch (t: Throwable) {
            Log.w(TAG, "launchOnDisplay failed: ${t.javaClass.simpleName}")
            false
        }
    }

    private companion object {
        const val TAG = "JumiVirtualDisplayHost"
        const val MAX_DIMENSION = 4096
        const val MIN_DPI = 72
        const val MAX_DPI = 1000
    }
}
