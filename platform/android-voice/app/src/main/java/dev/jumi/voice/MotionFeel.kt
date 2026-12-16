package dev.jumi.voice

import android.content.Context
import android.view.View
import android.view.animation.DecelerateInterpolator

/**
 * Slice 72: subtle native motion for the shipped classic-View hosts.
 *
 * Premium feel without a new dependency: framework ViewPropertyAnimator
 * only (zero APK-size cost, nothing to attribute). Entrance motion is a
 * short decelerating fade/settle (alpha + at most 6dp translation) that
 * always returns the view to its exact resting state; translation and
 * scale are visual-only and never change layout bounds, so siblings do
 * not shift on small screens. Reduced motion (system animator scale
 * set to 0, the same signal TouchFeel already honours) disables every
 * entrance and press animation and settles views instantly.
 *
 * Exclusions are deliberate: permission cards and the secure-entry
 * sheet never call these entrance helpers, so the exact
 * action/resource/scope and Deny stay instantly and fully visible.
 * No looping animation exists in this file.
 *
 * Slice 76 hardening (durations/easing unchanged): every entry
 * point first cancels any animator already running on that view,
 * so a reused panel, chip or button never fights a stale
 * animation from its previous role. fadeIn now settles the full
 * resting state (alpha, translation and scale), not alpha alone,
 * and pressDown under reduced motion settles instead of leaving
 * a stale press scale behind.
 */
object MotionFeel {

    const val ENTER_MS = 180L
    const val FADE_MS = 120L
    const val PRESS_MS = 90L
    const val ENTER_SHIFT_DP = 6
    const val PRESS_SCALE = 0.98f

    fun reducedMotion(context: Context): Boolean =
        TouchFeel.reducedMotion(context)

    fun settle(view: View) {
        view.alpha = 1f
        view.translationY = 0f
        view.scaleX = 1f
        view.scaleY = 1f
    }

    private fun cancelRunning(view: View) {
        view.animate().cancel()
    }

    /** Fade + tiny settle for newly arrived content (chat rows, receipts). */
    fun animateIn(view: View) {
        cancelRunning(view)
        if (reducedMotion(view.context)) {
            settle(view)
            return
        }
        view.alpha = 0f
        view.translationY =
            ENTER_SHIFT_DP * view.context.resources.displayMetrics.density
        view.animate()
            .alpha(1f)
            .translationY(0f)
            .setDuration(ENTER_MS)
            .setInterpolator(DecelerateInterpolator())
            .withEndAction { settle(view) }
            .start()
    }

    /** Alpha-only entrance for panels/menus; never moves layout. */
    fun fadeIn(view: View) {
        cancelRunning(view)
        if (reducedMotion(view.context)) {
            settle(view)
            return
        }
        view.alpha = 0f
        view.animate()
            .alpha(1f)
            .setDuration(FADE_MS)
            .setInterpolator(DecelerateInterpolator())
            .withEndAction { settle(view) }
            .start()
    }

    /** Small pop for a reaction chip becoming visible. */
    fun popIn(view: View) {
        cancelRunning(view)
        if (reducedMotion(view.context)) {
            settle(view)
            return
        }
        view.scaleX = 0.85f
        view.scaleY = 0.85f
        view.animate()
            .scaleX(1f)
            .scaleY(1f)
            .setDuration(PRESS_MS)
            .setInterpolator(DecelerateInterpolator())
            .withEndAction { settle(view) }
            .start()
    }

    /** Instant press-down feedback; click delivery is untouched. */
    fun pressDown(view: View) {
        cancelRunning(view)
        if (reducedMotion(view.context)) {
            settle(view)
            return
        }
        view.scaleX = PRESS_SCALE
        view.scaleY = PRESS_SCALE
    }

    /** Return to exact rest after a press, or settle instantly. */
    fun pressUp(view: View) {
        cancelRunning(view)
        if (reducedMotion(view.context)) {
            settle(view)
            return
        }
        view.animate()
            .scaleX(1f)
            .scaleY(1f)
            .setDuration(PRESS_MS)
            .setInterpolator(DecelerateInterpolator())
            .withEndAction { settle(view) }
            .start()
    }
}
