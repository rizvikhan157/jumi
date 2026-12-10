package com.jumiqo.jumi.core

import com.jumiqo.jumi.tools.ToolGate
import com.jumiqo.jumi.tools.ToolResult

// Planner + Worker + Verifier = Light Multi-Agent
// No CodeAgent. No shell. Only ToolGate.

object AgentCore {
    fun handle(input: String): String {
        val plan = Planner.plan(input)
        val result = ToolGate.execute(plan)
        val verified = Verifier.verify(result)
        if (verified.success) return "Done. Proof: ${verified.proof}"
        val retry = ToolGate.executeAlternative(plan)
        val v2 = Verifier.verify(retry)
        return if (v2.success) "Done after retry. Proof: ${v2.proof}"
        else "Atke gesilam, try korsi. Help koro: ${v2.reason}"
    }
}

object Planner {
    fun plan(input: String): Plan {
        return Plan(steps = listOf(input), needsApproval = false)
    }
}

data class Plan(val steps: List<String>, val needsApproval: Boolean)

object Verifier {
    fun verify(r: ToolResult): VerifiedResult {
        return if (r.status == "OK" && r.data.isNotBlank()) {
            VerifiedResult(true, r.data, "")
        } else {
            VerifiedResult(false, "", "Verification failed")
        }
    }
}

data class VerifiedResult(val success: Boolean, val proof: String, val reason: String)
