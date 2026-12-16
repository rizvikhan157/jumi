package dev.jumi.voice

import android.content.Context
import android.os.Build
import android.provider.Settings
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.ScrollView

/**
 * Slice 65: touch feel for the shipped classic-View hosts.
 *
 * One small pass so every existing Jumi surface responds the moment
 * it is touched - the way the messaging app Rizvi uses daily does:
 * no animator delay before pressed feedback, at least 48dp targets,
 * smooth scrollbars/over-scroll, and no haptic noise when the system
 * animator scale is off (reduced motion). This changes feel only:
 * no screens, no wiring, and no gate logic move.
 */
object TouchFeel {

    private const val MIN_TARGET_DP = 48

    fun reducedMotion(context: Context): Boolean {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.JELLY_BEAN_MR1) return false
        return try {
            val scale = Settings.Global.getFloat(
                context.contentResolver,
                Settings.Global.ANIMATOR_DURATION_SCALE,
                1f,
            )
            scale == 0f
        } catch (_: Throwable) {
            false
        }
    }

    private fun dp(context: Context): Int =
        (MIN_TARGET_DP * context.resources.displayMetrics.density + 0.5f).toInt()

    fun configureButton(button: Button) {
        val minPx = dp(button.context)
        button.minimumHeight = minPx
        button.minimumWidth = minPx
        // Instant pressed feedback: drop the state-list animator so
        // the ripple/press state lands on touch-down, not a frame
        // later. Click delivery itself is untouched (listener stays).
        button.stateListAnimator = null
        // Slice 76: a pressed button detached mid-touch (row
        // removed, panel closed) must not keep its press scale.
        button.addOnAttachStateChangeListener(
            object : View.OnAttachStateChangeListener {
                override fun onViewAttachedToWindow(v: View) = Unit
                override fun onViewDetachedFromWindow(v: View) {
                    MotionFeel.settle(v)
                }
            }
        )
        button.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    view.isPressed = true
                    // Slice 76: read reduced-motion at touch time,
                    // not at configure time, so a system toggle is
                    // honoured without reconfiguring the tree.
                    val quiet = reducedMotion(button.context)
                    if (!quiet) {
                        view.performHapticFeedback(
                            HapticFeedbackConstants.KEYBOARD_TAP
                        )
                    }
                    // Slice 72: instant subtle press scale (visual
                    // only, returns to exact rest on up/cancel, and
                    // fully skipped under reduced motion).
                    MotionFeel.pressDown(view)
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    view.isPressed = false
                    MotionFeel.pressUp(view)
                }
            }
            // Never consume: the click listener still fires normally.
            false
        }
    }

    fun configureField(field: EditText) {
        field.minimumHeight = dp(field.context)
    }

    fun configureScroll(scroll: ScrollView) {
        scroll.isSmoothScrollingEnabled = true
        scroll.overScrollMode = View.OVER_SCROLL_ALWAYS
        scroll.isScrollbarFadingEnabled = true
    }

    /** Apply the touch pass to every control already in [root]. */
    fun configureTree(root: View) {
        when (root) {
            is Button -> configureButton(root)
            is EditText -> configureField(root)
            is ScrollView -> configureScroll(root)
        }
        if (root is ViewGroup) {
            for (index in 0 until root.childCount) {
                configureTree(root.getChildAt(index))
            }
        }
    }
}
