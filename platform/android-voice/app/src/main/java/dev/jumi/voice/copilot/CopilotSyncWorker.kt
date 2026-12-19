package dev.jumi.voice.copilot

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import org.json.JSONArray

/**
 * WorkManager sync check for background Copilot workspaces.
 *
 * Runs under battery-not-low constraints, reads the real Python workspace
 * state through the cached transport and records a timeline receipt.
 * It never fabricates progress: without a runtime it reports failure.
 */
class CopilotSyncWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val transport = JumiRuntime.install(applicationContext)
        val copilot = transport as? JumiCoreBridge.CopilotTransport
            ?: return Result.failure()
        val status = copilot.copilotStatus()
        if (!status.ok) return Result.failure()
        var workspaceId = inputData.getString(KEY_WORKSPACE_ID).orEmpty()
        if (workspaceId.isBlank() && status.workspacesJson.isNotBlank()) {
            try {
                val arr = JSONArray(status.workspacesJson)
                workspaceId = arr.optJSONObject(0)?.optString("workspace_id").orEmpty()
            } catch (t: Throwable) {
                workspaceId = ""
            }
        }
        if (workspaceId.isNotBlank()) {
            copilot.copilotRecordStep(
                workspaceId,
                "WorkManager sync check",
                "completed",
                "workmanager_constraints_met",
            )
        }
        return Result.success()
    }

    companion object {
        const val KEY_WORKSPACE_ID = "workspace_id"
    }
}

object CopilotSyncScheduler {

    fun schedule(context: Context, workspaceId: String) {
        val constraints = Constraints.Builder()
            .setRequiresBatteryNotLow(true)
            .build()
        val request = OneTimeWorkRequestBuilder<CopilotSyncWorker>()
            .setConstraints(constraints)
            .setInputData(workDataOf(CopilotSyncWorker.KEY_WORKSPACE_ID to workspaceId))
            .build()
        WorkManager.getInstance(context.applicationContext).enqueueUniqueWork(
            "copilot-sync-$workspaceId",
            ExistingWorkPolicy.REPLACE,
            request,
        )
    }

    fun cancel(context: Context, workspaceId: String) {
        WorkManager.getInstance(context.applicationContext)
            .cancelUniqueWork("copilot-sync-$workspaceId")
    }
}
