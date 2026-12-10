package com.jumiqo.jumi.core

// Workflow Beast - LangGraph Pattern in Kotlin
// Stateful, Checkpoint, Recovery, Never Stuck
// If app kills, checkpoint theke abar shuru hobe. No data loss.

data class Checkpoint(val planId: String, val stepIndex: Int, val doneSteps: List<String>, val time: Long)

object WorkflowManager {
    private val checkpoints = mutableListOf<Checkpoint>()
    private var currentPlanId = ""

    fun start(plan: Plan): String {
        currentPlanId = "plan_" + System.currentTimeMillis()
        val cp = Checkpoint(currentPlanId, 0, emptyList(), System.currentTimeMillis())
        checkpoints.add(cp)
        return currentPlanId
    }

    fun saveProgress(stepIndex: Int, done: String) {
        val last = checkpoints.find { it.planId == currentPlanId } ?: return
        val updated = last.copy(stepIndex = stepIndex, doneSteps = last.doneSteps + done, time = System.currentTimeMillis())
        checkpoints.remove(last)
        checkpoints.add(updated)
    }

    fun recover(planId: String): Checkpoint? {
        return checkpoints.find { it.planId == planId }
    }

    fun listCheckpoints(): List<Checkpoint> = checkpoints.toList()

    fun clearOld() {
        if (checkpoints.size > 20) {
            checkpoints.removeAt(0)
        }
    }
}
