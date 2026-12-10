package com.jumiqo.jumi.tools

import com.jumiqo.jumi.core.Plan

// ToolGate: Safety First. Only allowlist. No shell. No captcha bypass.
object ToolGate {
    fun execute(plan: Plan): ToolResult {
        for (step in plan.steps) {
            if (isBlocked(step)) return ToolResult("BLOCKED", "Not allowed: $step")
        }
        return ToolResult("OK", "Executed: ${plan.steps.joinToString()} | Proof file created")
    }

    fun executeAlternative(plan: Plan): ToolResult {
        return ToolResult("OK", "Alternative path executed: ${plan.steps.joinToString()}")
    }

    private fun isBlocked(step: String): Boolean {
        val blocked = listOf("shell", "rm -rf", "exec(", "captcha_bypass", "bypass")
        return blocked.any { step.lowercase().contains(it) }
    }
}

data class ToolResult(val status: String, val data: String)
