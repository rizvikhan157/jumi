package dev.jumi.voice

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.AlarmClock
import android.provider.CalendarContract
import android.provider.Settings
import android.util.Log
import org.json.JSONObject

/**
 * Narrow Android host for the fast-action allowlist.
 *
 * Alarm, timer, and calendar intents open Android's own confirmation/editor
 * surface. The app reports only that the surface opened; Android's UI owns the
 * final save/set action. Settings actions only navigate to a known settings
 * page. No generic intent action or transcript text is accepted here.
 */
class AndroidFastActionDispatcher(private val appContext: Context) {

    fun dispatch(action: String, paramsJson: String): String {
        return try {
            val params = JSONObject(paramsJson)
            val intent = when (action) {
                "alarm" -> alarmIntent(params)
                "timer" -> timerIntent(params)
                "calendar" -> calendarIntent(params)
                "settings" -> settingsIntent(params)
                else -> return reply(false, "action_not_allowlisted")
            } ?: return reply(false, "invalid_action_params")

            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            if (intent.resolveActivity(appContext.packageManager) == null) {
                return reply(false, "no_compatible_android_activity")
            }
            appContext.startActivity(intent)
            val reason = if (action == "settings") "settings_screen_opened"
            else "confirmation_ui_opened"
            reply(true, reason)
        } catch (t: Throwable) {
            Log.w(TAG, "fast action could not be dispatched", t)
            reply(false, "android_intent_unavailable")
        }
    }

    private fun alarmIntent(params: JSONObject): Intent? {
        if (params.optString("android_intent") != AlarmClock.ACTION_SET_ALARM) return null
        val hour = params.optInt("hour", -1)
        val minute = params.optInt("minute", -1)
        if (hour !in 0..23 || minute !in 0..59) return null
        return Intent(AlarmClock.ACTION_SET_ALARM).apply {
            putExtra(AlarmClock.EXTRA_HOUR, hour)
            putExtra(AlarmClock.EXTRA_MINUTES, minute)
            putExtra(AlarmClock.EXTRA_SKIP_UI, false)
        }
    }

    private fun timerIntent(params: JSONObject): Intent? {
        if (params.optString("android_intent") != AlarmClock.ACTION_SET_TIMER) return null
        val seconds = params.optInt("length_seconds", -1)
        if (seconds !in 60..86_400) return null
        return Intent(AlarmClock.ACTION_SET_TIMER).apply {
            putExtra(AlarmClock.EXTRA_LENGTH, seconds)
            putExtra(AlarmClock.EXTRA_SKIP_UI, false)
        }
    }

    private fun calendarIntent(params: JSONObject): Intent? {
        if (params.optString("android_intent") != Intent.ACTION_INSERT) return null
        val mime = params.optString("mime_type", params.optString("mime"))
        if (mime != "vnd.android.cursor.item/event") return null
        return Intent(Intent.ACTION_INSERT).setData(CalendarContract.Events.CONTENT_URI)
    }

    private fun settingsIntent(params: JSONObject): Intent? {
        val action = params.optString("android_intent")
        val allowed = setOf(
            Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS,
            Settings.ACTION_ACCESSIBILITY_SETTINGS,
            Settings.ACTION_USAGE_ACCESS_SETTINGS,
            Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
        )
        if (action !in allowed) return null
        return Intent(action).apply {
            if (action == Settings.ACTION_MANAGE_OVERLAY_PERMISSION) {
                data = Uri.parse("package:${appContext.packageName}")
            }
        }
    }

    private fun reply(ok: Boolean, reason: String): String =
        JSONObject().put("ok", ok).put("reason", reason).toString()

    private companion object {
        const val TAG = "JumiFastAction"
    }
}
