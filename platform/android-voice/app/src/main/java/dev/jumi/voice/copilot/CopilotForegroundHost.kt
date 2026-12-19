package dev.jumi.voice.copilot

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import org.json.JSONArray
import java.util.concurrent.Executors

/**
 * Real foreground host for Jumi Copilot background execution.
 *
 * On start this service calls startForeground immediately (dataSync type
 * on API 34+, plain foreground below), then syncs its local controller
 * state from the Python CopilotLiveManager through the cached transport
 * and records a timeline receipt.
 *
 * START_NOT_STICKY so revoked/stopped tasks do not silently resurrect.
 * ACTION_REVOKE_ALL runs the hub master revoke in Python (phone
 * permissions, screen context, every workspace, pocket kill switch).
 * No hidden screen recording; preview stays UNAVAILABLE without consent.
 */
class CopilotForegroundHost : Service() {

    companion object {
        const val ACTION_START_WORKSPACE = "dev.jumi.voice.copilot.ACTION_START_WORKSPACE"
        const val ACTION_STOP_WORKSPACE = "dev.jumi.voice.copilot.ACTION_STOP_WORKSPACE"
        const val ACTION_REVOKE_ALL = "dev.jumi.voice.copilot.ACTION_REVOKE_ALL"
        const val EXTRA_WORKSPACE_ID = "workspace_id"
        const val MAX_MEMORY_MB = 256
        private const val CHANNEL_ID = "jumi_copilot_workspaces"
        private const val NOTIFICATION_ID = 1001
    }

    private val controller = CopilotLiveController()
    private val executor = Executors.newSingleThreadExecutor()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val workspaceId = intent?.getStringExtra(EXTRA_WORKSPACE_ID).orEmpty()
        when (intent?.action) {
            ACTION_REVOKE_ALL -> {
                controller.stopAllOnRevoke()
                executor.execute {
                    val transport = JumiRuntime.install(applicationContext)
                    (transport as? JumiCoreBridge.HubTransport)
                        ?.hubExecute("revoke all", "")
                }
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_STOP_WORKSPACE -> {
                if (workspaceId.isNotBlank()) controller.stop(workspaceId)
                executor.execute {
                    val transport = JumiRuntime.install(applicationContext)
                    (transport as? JumiCoreBridge.CopilotTransport)
                        ?.copilotControl(workspaceId, "stop")
                }
                if (controller.activeWorkspaces().none { it.status == "running" }) {
                    stopForeground(STOP_FOREGROUND_REMOVE)
                    stopSelf()
                }
                return START_NOT_STICKY
            }
        }
        startInForeground(workspaceId)
        executor.execute {
            val transport = JumiRuntime.install(applicationContext)
            val copilot = transport as? JumiCoreBridge.CopilotTransport ?: return@execute
            syncFromPython(copilot)
            if (workspaceId.isNotBlank()) {
                copilot.copilotRecordStep(
                    workspaceId,
                    "Foreground host started",
                    "active",
                    "android_foreground_service",
                )
            }
        }
        return START_NOT_STICKY
    }

    private fun startInForeground(workspaceId: String) {
        val manager = getSystemService(NotificationManager::class.java)
        manager?.createNotificationChannel(
            NotificationChannel(
                CHANNEL_ID,
                "Jumi workspaces",
                NotificationManager.IMPORTANCE_LOW,
            )
        )
        val icon = resources.getIdentifier("ic_launcher", "drawable", packageName)
        val notification: Notification = Notification.Builder(this, CHANNEL_ID)
            .setSmallIcon(if (icon != 0) icon else android.R.drawable.ic_dialog_info)
            .setContentTitle("Jumi is working")
            .setContentText(
                if (workspaceId.isNotBlank()) "Workspace $workspaceId running on-device"
                else "Workspace running on-device",
            )
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC,
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun syncFromPython(copilot: JumiCoreBridge.CopilotTransport) {
        val reply = copilot.copilotStatus()
        if (!reply.ok || reply.workspacesJson.isBlank()) return
        try {
            val arr = JSONArray(reply.workspacesJson)
            val states = mutableListOf<ActiveWorkspaceUiState>()
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                val mode = runCatching {
                    CopilotModeUi.valueOf(obj.optString("mode").uppercase())
                }.getOrDefault(CopilotModeUi.BACKGROUND)
                val timeline = mutableListOf<TimelineReceiptUi>()
                val tl = obj.optJSONArray("timeline")
                if (tl != null) {
                    for (j in 0 until tl.length()) {
                        val ev = tl.optJSONObject(j) ?: continue
                        timeline.add(
                            TimelineReceiptUi(
                                stepIndex = ev.optInt("step_index", j + 1),
                                label = ev.optString("label"),
                                status = ev.optString("status"),
                                permissionDetail = ev.optString("permission_detail"),
                                localExecution = ev.optBoolean("local_execution", true),
                                receiptSummary = ev.optString("receipt_summary"),
                            )
                        )
                    }
                }
                val completed = mutableListOf<String>()
                val done = obj.optJSONArray("completed_steps")
                if (done != null) {
                    for (j in 0 until done.length()) completed.add(done.optString(j))
                }
                states.add(
                    ActiveWorkspaceUiState(
                        workspaceId = obj.optString("workspace_id"),
                        title = obj.optString("title"),
                        mode = mode,
                        status = obj.optString("status"),
                        controlOwner = obj.optString("control_owner"),
                        currentStep = obj.optString("current_step"),
                        completedSteps = completed,
                        timeline = timeline,
                        previewState = controller.resolvePreviewState(
                            mode,
                            consentGranted = obj.optBoolean("shared_screen_consent", false),
                            surfaceReady = obj.optBoolean("preview_active", false),
                        ),
                        allowPersonalMemory = obj.optBoolean("allow_personal_memory", false),
                            sharedScreenConsent = obj.optBoolean("shared_screen_consent", false),
                            dataLocation = obj.optString("data_location").ifBlank { "on_device_app_private" },
                            fileAccessScope = obj.optString("file_access_scope").ifBlank { "app_private" },
                            networkAccess = obj.optString("network_access").ifBlank { "not_used_by_workspace_state" },
                    )
                )
            }
            controller.replaceAll(states)
            states.firstOrNull { it.status == "running" }?.let { ws ->
                val manager = getSystemService(NotificationManager::class.java)
                val icon = resources.getIdentifier("ic_launcher", "drawable", packageName)
                val notification: Notification = Notification.Builder(this, CHANNEL_ID)
                    .setSmallIcon(if (icon != 0) icon else android.R.drawable.ic_dialog_info)
                    .setContentTitle("Jumi is working")
                    .setContentText("${ws.title}: ${ws.currentStep} (${ws.completedCount}/${ws.totalSteps} completed) - on-device")
                    .setOngoing(true)
                    .build()
                manager?.notify(NOTIFICATION_ID, notification)
            }
        } catch (t: Throwable) {
            // Status sync is best-effort; the foreground notification and
            // the Python state remain the source of truth.
            return
        }
    }

    override fun onDestroy() {
        controller.stopAllOnRevoke()
        executor.shutdownNow()
        super.onDestroy()
    }
}
