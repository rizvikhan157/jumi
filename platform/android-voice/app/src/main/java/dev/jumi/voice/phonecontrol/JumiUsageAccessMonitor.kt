package dev.jumi.voice.phonecontrol

import android.app.AppOpsManager
import android.app.usage.UsageStatsManager
import android.content.Context
import android.os.Process

/**
 * Disabled-by-default UsageAccess monitoring skeleton.
 *
 * Requires explicit user grant in Android Settings -> Special app access -> Usage access.
 * On-device only; never uploads foreground app history.
 */
class JumiUsageAccessMonitor(private val context: Context) {

    fun isUsageAccessGranted(): Boolean {
        val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as? AppOpsManager ?: return false
        val mode = appOps.unsafeCheckOpNoThrow(
            AppOpsManager.OPSTR_GET_USAGE_STATS,
            Process.myUid(),
            context.packageName,
        )
        return mode == AppOpsManager.MODE_ALLOWED
    }

    fun getForegroundPackageIfGranted(lookbackMs: Long = 10_000L): String? {
        if (!isUsageAccessGranted()) return null
        val usm = context.getSystemService(Context.USAGE_STATS_SERVICE) as? UsageStatsManager ?: return null
        val end = System.currentTimeMillis()
        val stats = usm.queryUsageStats(UsageStatsManager.INTERVAL_DAILY, end - lookbackMs, end)
        return stats?.maxByOrNull { it.lastTimeUsed }?.packageName
    }
}
