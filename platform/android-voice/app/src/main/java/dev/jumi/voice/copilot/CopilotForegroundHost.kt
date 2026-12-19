package dev.jumi.voice.copilot

import android.app.Service
import android.content.Intent
import android.os.IBinder

/**
 * ForegroundService host contract for Jumi Copilot background execution.
 *
 * Uses START_NOT_STICKY so revoked/stopped tasks do not silently resurrect.
 * Pair with WorkManager constraints (battery not low, memory limits) when reconciling.
 * No hidden screen recording; stops immediately on revoke-all.
 */
class CopilotForegroundHost : Service() {

    companion object {
        const val ACTION_START_WORKSPACE = "dev.jumi.voice.copilot.ACTION_START_WORKSPACE"
        const val ACTION_STOP_WORKSPACE = "dev.jumi.voice.copilot.ACTION_STOP_WORKSPACE"
        const val ACTION_REVOKE_ALL = "dev.jumi.voice.copilot.ACTION_REVOKE_ALL"
        const val EXTRA_WORKSPACE_ID = "workspace_id"
        const val MAX_MEMORY_MB = 256
    }

    private val controller = CopilotLiveController()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_REVOKE_ALL -> {
                controller.stopAllOnRevoke()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_STOP_WORKSPACE -> {
                intent.getStringExtra(EXTRA_WORKSPACE_ID)?.let { controller.stop(it) }
                if (controller.activeWorkspaces().none { it.status == "running" }) {
                    stopSelf()
                }
                return START_NOT_STICKY
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        controller.stopAllOnRevoke()
        super.onDestroy()
    }
}
