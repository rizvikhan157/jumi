// Adapted from Mika (https://github.com/wangzan101/Mika, main snapshot), Apache-2.0.
// Copyright 2026 wangzan101.
// Concepts adapted from ShellService.kt / ShellInputOps.kt / ShellLaunchOps.kt.
// Jumi restrictions: no root (su), no Shizuku, no arbitrary runSystemCommand,
// no clipboard mutation. Runs strictly inside the opt-in Wireless Debugging
// shell-uid (2000) helper process behind JumiAccessOnboardingGate.

package dev.jumi.voice.phonecontrol.shell

import android.app.ActivityOptions
import android.content.Context
import android.content.Intent
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.os.Build
import android.os.Process
import android.os.SystemClock
import android.view.InputDevice
import android.view.InputEvent
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.Surface
import java.lang.reflect.Method

class JumiShellService(
    private val context: Context,
) : IJumiShell.Stub() {

    private val displays = mutableMapOf<Int, VirtualDisplay>()
    private var nextId = 1

    private val displayManager: DisplayManager by lazy {
        context.getSystemService(DisplayManager::class.java)
            ?: throw IllegalStateException("display_manager_unavailable")
    }

    private val injectMethod: Pair<Any, Method>? by lazy { resolveInjectMethod() }

    private fun resolveInjectMethod(): Pair<Any, Method>? {
        return try {
        val managerInstance: Any = if (Build.VERSION.SDK_INT >= 34) {
            val globalClass = Class.forName("android.hardware.input.InputManagerGlobal")
            globalClass.getMethod("getInstance").invoke(null) ?: return null
        } else {
            val imClass = Class.forName("android.hardware.input.InputManager")
            imClass.getMethod("getInstance").invoke(null) ?: return null
        }
        val method = managerInstance.javaClass.getMethod(
            "injectInputEvent",
            InputEvent::class.java,
            Int::class.javaPrimitiveType,
        )
        managerInstance to method
    } catch (_: Throwable) {
        null
    }
    }

    @Synchronized
    override fun createDisplay(surface: Surface?, width: Int, height: Int, dpi: Int): Int {
        if (surface == null || !surface.isValid) return -1
        if (width !in 1..MAX_DIM || height !in 1..MAX_DIM || dpi !in MIN_DPI..MAX_DPI) return -1
        val dm = runCatching { displayManager }.getOrNull() ?: return -1
        val name = "jumi-hidden-$nextId"
        val trustedFlags = buildVirtualDisplayFlags(trusted = true)
        val vd = try {
            dm.createVirtualDisplay(name, width, height, dpi, surface, trustedFlags)
        } catch (_: SecurityException) {
            val fallbackFlags = buildVirtualDisplayFlags(trusted = false)
            runCatching {
                dm.createVirtualDisplay(name, width, height, dpi, surface, fallbackFlags)
            }.getOrNull()
        } catch (_: Throwable) {
            null
        } ?: return -1
        val id = nextId++
        displays[id] = vd
        return id
    }

    @Synchronized
    override fun resizeDisplay(
        displayId: Int,
        surface: Surface?,
        width: Int,
        height: Int,
        dpi: Int,
    ): Boolean {
        val vd = displays[displayId] ?: return false
        if (surface == null || !surface.isValid) return false
        if (width !in 1..MAX_DIM || height !in 1..MAX_DIM || dpi !in MIN_DPI..MAX_DPI) return false
        return try {
            vd.resize(width, height, dpi)
            vd.setSurface(surface)
            true
        } catch (_: Throwable) {
            false
        }
    }

    @Synchronized
    override fun releaseDisplay(displayId: Int) {
        val vd = displays.remove(displayId) ?: return
        runCatching { vd.release() }
    }

    override fun startApp(displayId: Int, packageName: String?): Int {
        if (packageName.isNullOrBlank() || displayId < 0) return START_ERROR
        val ctx = context
        val intent = ctx.packageManager.getLaunchIntentForPackage(packageName) ?: return START_NO_LAUNCHER
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val opts = ActivityOptions.makeBasic().setLaunchDisplayId(displayId)
        return try {
            ctx.startActivity(intent, opts.toBundle())
            START_OK
        } catch (_: Throwable) {
            START_ERROR
        }
    }

    override fun injectTap(displayId: Int, x: Int, y: Int): Boolean {
        if (displayId < 0) return false
        val downTime = SystemClock.uptimeMillis()
        val down = MotionEvent.obtain(downTime, downTime, MotionEvent.ACTION_DOWN, x.toFloat(), y.toFloat(), 0)
        val up = MotionEvent.obtain(downTime, downTime + 45L, MotionEvent.ACTION_UP, x.toFloat(), y.toFloat(), 0)
        down.source = InputDevice.SOURCE_TOUCHSCREEN
        up.source = InputDevice.SOURCE_TOUCHSCREEN
        setDisplayId(down, displayId)
        setDisplayId(up, displayId)
        return try {
            val okDown = injectEvent(down)
            val okUp = injectEvent(up)
            okDown && okUp
        } finally {
            down.recycle()
            up.recycle()
        }
    }

    override fun injectKey(displayId: Int, keyCode: Int): Boolean {
        if (displayId < 0) return false
        val now = SystemClock.uptimeMillis()
        val down = KeyEvent(now, now, KeyEvent.ACTION_DOWN, keyCode, 0)
        val up = KeyEvent(now, now + 20L, KeyEvent.ACTION_UP, keyCode, 0)
        down.source = InputDevice.SOURCE_KEYBOARD
        up.source = InputDevice.SOURCE_KEYBOARD
        setDisplayId(down, displayId)
        setDisplayId(up, displayId)
        return injectEvent(down) && injectEvent(up)
    }

    override fun identity(): IntArray = intArrayOf(Process.myUid(), Process.myPid())

    @Synchronized
    override fun releaseAll() {
        displays.values.forEach { runCatching { it.release() } }
        displays.clear()
    }

    private fun injectEvent(event: InputEvent): Boolean {
        val (target, method) = injectMethod ?: return false
        return try {
            (method.invoke(target, event, INJECT_MODE_WAIT_FOR_FINISH) as? Boolean) ?: false
        } catch (_: Throwable) {
            false
        }
    }

    private fun setDisplayId(event: InputEvent, displayId: Int) {
        runCatching {
            val m = InputEvent::class.java.getMethod("setDisplayId", Int::class.javaPrimitiveType)
            m.invoke(event, displayId)
        }
    }

    private fun buildVirtualDisplayFlags(trusted: Boolean): Int {
        var flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC or
            DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY or
            FLAG_SUPPORTS_TOUCH or
            FLAG_ROTATES_WITH_CONTENT
        if (trusted) {
            flags = flags or FLAG_TRUSTED or FLAG_OWN_DISPLAY_GROUP or FLAG_ALWAYS_UNLOCKED
            if (Build.VERSION.SDK_INT >= 34) {
                flags = flags or FLAG_OWN_FOCUS or FLAG_STEAL_TOP_FOCUS_DISABLED
            }
        }
        return flags
    }

    companion object {
        const val SHELL_UID = 2000
        const val START_OK = 0
        const val START_SKIPPED_MAIN = 1
        const val START_NO_LAUNCHER = 2
        const val START_ERROR = 3

        private const val INJECT_MODE_WAIT_FOR_FINISH = 2
        private const val MAX_DIM = 4096
        private const val MIN_DPI = 72
        private const val MAX_DPI = 1000

        // Hidden Android DisplayManager flags (available to shell uid 2000 only).
        private const val FLAG_SUPPORTS_TOUCH = 1 shl 6
        private const val FLAG_ROTATES_WITH_CONTENT = 1 shl 7
        private const val FLAG_TRUSTED = 1 shl 10
        private const val FLAG_OWN_DISPLAY_GROUP = 1 shl 11
        private const val FLAG_ALWAYS_UNLOCKED = 1 shl 12
        private const val FLAG_OWN_FOCUS = 1 shl 14
        private const val FLAG_STEAL_TOP_FOCUS_DISABLED = 1 shl 16
    }
}
