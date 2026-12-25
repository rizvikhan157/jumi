package dev.jumi.voice.phonecontrol

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

/**
 * Lightweight horizontal/vertical live-screen preview overlay for Jumi.
 *
 * Uses pure Android framework Views + [JumiHorizontalPreviewSizing] (adapted
 * from Mika's PipSizing/AgentPip sizing math) so it adds zero Compose or
 * third-party dependencies and stays compatible with Kotlin 1.9.24.
 *
 * Safety invariants:
 * - Never opens unless the user granted SYSTEM_ALERT_WINDOW (Settings.canDrawOverlays).
 * - Displays captured frames only; does NOT inject touches into other apps.
 * - Exposes Pause / Expand / Close controls so the user stays in control.
 */
class JumiHorizontalLiveOverlay(
    private val context: Context,
    private val onControl: (String) -> Pair<Boolean, String> = { false to "control_unavailable" },
) {
    private val windowManager = context.getSystemService(WindowManager::class.java)
    private var rootView: FrameLayout? = null
    private var imageView: ImageView? = null
    private var badgeView: TextView? = null
    private var pauseButton: TextView? = null
    private var resumeButton: TextView? = null
    private var resizeButton: TextView? = null
    private var collectorJob: Job? = null
    private var timestampProvider: (() -> Long?)? = null
    private var paused = false
    private var expanded = false
    private var lastFrameWidth = 0
    private var lastFrameHeight = 0
    private val mainHandler = Handler(Looper.getMainLooper())
    private val freshnessCheck = object : Runnable {
        override fun run() {
            refreshFreshness()
            if (rootView != null) mainHandler.postDelayed(this, FRESHNESS_POLL_MS)
        }
    }

    val isShowing: Boolean get() = rootView != null

    fun show(
        frames: StateFlow<Bitmap?>,
        scope: CoroutineScope,
        frameTimestampNanos: () -> Long?,
    ): Pair<Boolean, String> {
        if (!Settings.canDrawOverlays(context)) {
            return false to "overlay_permission_required"
        }
        if (rootView != null) {
            timestampProvider = frameTimestampNanos
            return true to "already_showing"
        }
        timestampProvider = frameTimestampNanos
        paused = false
        val wm = windowManager ?: return false to "window_manager_unavailable"
        val density = context.resources.displayMetrics.density

        val container = FrameLayout(context).apply {
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#E6141418"))
                cornerRadius = 14f * density
                setStroke((1f * density).toInt(), Color.parseColor("#55FFFFFF"))
            }
            val pad = (6f * density).toInt()
            setPadding(pad, pad, pad, pad)
        }

        val col = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
        }

        val header = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val badge = TextView(context).apply {
            text = "Disconnected"
            setTextColor(Color.WHITE)
            textSize = 11f
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        }
        badgeView = badge

        val pauseBtn = TextView(context).apply {
            text = "Pause"
            setTextColor(Color.parseColor("#93C5FD"))
            textSize = 11f
            val h = (6f * density).toInt()
            setPadding(h, 0, h, 0)
            setOnClickListener {
                if (dispatchControl("pause")) setPaused(true, "Paused")
            }
        }
        pauseButton = pauseBtn

        val resumeBtn = TextView(context).apply {
            text = "Resume"
            visibility = View.GONE
            setTextColor(Color.parseColor("#86EFAC"))
            textSize = 11f
            val h = (6f * density).toInt()
            setPadding(h, 0, h, 0)
            setOnClickListener {
                if (dispatchControl("resume")) setPaused(false)
            }
        }
        resumeButton = resumeBtn

        val resizeBtn = TextView(context).apply {
            text = "Expand"
            setTextColor(Color.parseColor("#CBD5E1"))
            textSize = 11f
            val h = (6f * density).toInt()
            setPadding(h, 0, h, 0)
            setOnClickListener {
                expanded = !expanded
                text = if (expanded) "Collapse" else "Expand"
                resizeForFrame(lastFrameWidth, lastFrameHeight)
            }
        }
        resizeButton = resizeBtn

        val takeControlBtn = TextView(context).apply {
            text = "Take control"
            setTextColor(Color.parseColor("#FDE68A"))
            textSize = 11f
            val h = (6f * density).toInt()
            setPadding(h, 0, h, 0)
            setOnClickListener {
                if (dispatchControl("take_control")) setPaused(true, "Paused · user control")
            }
        }

        val stopBtn = TextView(context).apply {
            text = "Stop"
            setTextColor(Color.parseColor("#FCA5A5"))
            textSize = 11f
            val h = (6f * density).toInt()
            setPadding(h, 0, h, 0)
            setOnClickListener {
                if (dispatchControl("stop")) hide()
            }
        }

        header.addView(badge)
        header.addView(resizeBtn)
        header.addView(pauseBtn)
        header.addView(resumeBtn)
        header.addView(takeControlBtn)
        header.addView(stopBtn)

        val preview = ImageView(context).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f,
            )
        }
        imageView = preview

        col.addView(header)
        col.addView(preview)
        container.addView(col)

        val initialWidthPx = (JumiHorizontalPreviewSizing.HORIZONTAL_COLLAPSED_WIDTH_DP * density).toInt()
        val initialHeightPx = (initialWidthPx * 0.62f).toInt()
        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        val params = WindowManager.LayoutParams(
            initialWidthPx,
            initialHeightPx,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = (12f * density).toInt()
            y = (64f * density).toInt()
        }

        return try {
            wm.addView(container, params)
            rootView = container
            collectorJob = scope.launch(Dispatchers.Main.immediate) {
                frames.collect { bmp ->
                    if (!paused) imageView?.setImageBitmap(bmp)
                    if (bmp != null && (bmp.width != lastFrameWidth || bmp.height != lastFrameHeight)) {
                        lastFrameWidth = bmp.width
                        lastFrameHeight = bmp.height
                        resizeForFrame(bmp.width, bmp.height)
                    }
                }
            }
            refreshFreshness()
            mainHandler.post(freshnessCheck)
            true to "overlay_shown"
        } catch (t: Throwable) {
            rootView = null
            imageView = null
            badgeView = null
            false to "overlay_add_failed"
        }
    }

    private fun resizeForFrame(frameWidth: Int, frameHeight: Int) {
        val view = rootView ?: return
        val wm = windowManager ?: return
        val lp = view.layoutParams as? WindowManager.LayoutParams ?: return
        val dm = context.resources.displayMetrics
        val density = dm.density
        val horizontal = JumiHorizontalPreviewSizing.isHorizontal(frameWidth, frameHeight)
        val aspect = if (frameWidth > 0 && frameHeight > 0) {
            frameHeight.toFloat() / frameWidth.toFloat()
        } else {
            0.56f
        }
        val basePx = JumiHorizontalPreviewSizing.baseWidthDp(horizontal, expanded) * density
        val size = JumiHorizontalPreviewSizing.fit(
            baseWidth = basePx,
            aspect = aspect,
            availableWidth = dm.widthPixels - 24f * density,
            availableHeight = dm.heightPixels * 0.65f,
            inset = 12f * density,
        )
        lp.width = size.width.toInt().coerceAtLeast(1)
        lp.height = (size.height + 24f * density).toInt().coerceAtLeast(1)
        runCatching { wm.updateViewLayout(view, lp) }
    }

    fun hide() {
        mainHandler.removeCallbacks(freshnessCheck)
        collectorJob?.cancel()
        collectorJob = null
        val view = rootView ?: return
        rootView = null
        imageView = null
        badgeView = null
        pauseButton = null
        resumeButton = null
        resizeButton = null
        timestampProvider = null
        runCatching { windowManager?.removeView(view) }
    }

    private fun dispatchControl(action: String): Boolean =
        runCatching { onControl(action).first }.getOrDefault(false)

    private fun setPaused(value: Boolean, label: String = "") {
        paused = value
        pauseButton?.visibility = if (value) View.GONE else View.VISIBLE
        resumeButton?.visibility = if (value) View.VISIBLE else View.GONE
        if (value) {
            badgeView?.text = label.ifBlank { "Paused" }
        } else {
            refreshFreshness()
        }
    }

    private fun refreshFreshness() {
        if (paused) return
        val timestamp = timestampProvider?.invoke()
        val age = if (timestamp != null && timestamp > 0L) {
            SystemClock.elapsedRealtimeNanos() - timestamp
        } else {
            Long.MAX_VALUE
        }
        val fresh = age in 0L..FRAME_STALE_AFTER_NANOS
        if (!fresh) {
            imageView?.setImageDrawable(null)
            badgeView?.text = "Disconnected"
            return
        }
        val horizontal = JumiHorizontalPreviewSizing.isHorizontal(lastFrameWidth, lastFrameHeight)
        badgeView?.text = if (horizontal) "Live · Horizontal" else "Live"
    }

    private companion object {
        const val FRESHNESS_POLL_MS = 500L
        const val FRAME_STALE_AFTER_NANOS = 1_500_000_000L
    }
}
