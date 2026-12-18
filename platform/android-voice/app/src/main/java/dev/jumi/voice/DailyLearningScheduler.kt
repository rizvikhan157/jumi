package dev.jumi.voice

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import java.util.Calendar

/**
 * Slice 105: daily learning-check alarm wiring.
 *
 * Arms one inexact daily alarm at 03:00 local. The receiver only
 * sets an app-private due flag; the Python schedule still owns
 * the once-per-day rule, and no learning record is ever written
 * from the background - writes stay on the owner's explicit
 * preview/confirm path in the panel.
 */
object DailyLearningScheduler {

    const val PREFS = "jumi_daily_learning"
    const val KEY_ARMED = "armed"
    const val KEY_DUE = "due_flag"
    private const val REQUEST_CODE = 105

    fun schedule(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_ARMED, true)
            .apply()
        scheduleAlarm(context)
    }

    fun scheduleIfArmed(context: Context) {
        val armed = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getBoolean(KEY_ARMED, false)
        if (armed) scheduleAlarm(context)
    }

    fun markDue(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_DUE, true)
            .apply()
    }

    fun consumeDue(context: Context): Boolean {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val due = prefs.getBoolean(KEY_DUE, false)
        if (due) {
            prefs.edit().putBoolean(KEY_DUE, false).apply()
        }
        return due
    }

    private fun scheduleAlarm(context: Context) {
        val alarm = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager
            ?: return
        val intent = Intent(context, DailyLearningReceiver::class.java)
        val pending = PendingIntent.getBroadcast(
            context,
            REQUEST_CODE,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val cal = Calendar.getInstance()
        cal.set(Calendar.HOUR_OF_DAY, 3)
        cal.set(Calendar.MINUTE, 0)
        cal.set(Calendar.SECOND, 0)
        cal.set(Calendar.MILLISECOND, 0)
        if (cal.timeInMillis <= System.currentTimeMillis()) {
            cal.add(Calendar.DAY_OF_YEAR, 1)
        }
        try {
            alarm.setInexactRepeating(
                AlarmManager.RTC_WAKEUP,
                cal.timeInMillis,
                AlarmManager.INTERVAL_DAY,
                pending,
            )
        } catch (t: Throwable) {
            Log.w(TAG, "daily learning alarm could not be armed", t)
        }
    }

    private const val TAG = "JumiDailyLearning"
}

/** Flags the morning due-check; never writes learning data. */
class DailyLearningReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context?, intent: Intent?) {
        if (context != null) {
            DailyLearningScheduler.markDue(context)
        }
    }
}
