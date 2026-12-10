package com.jumiqo.jumi

import com.jumiqo.jumi.core.Planner
import com.jumiqo.jumi.core.Verifier
import com.jumiqo.jumi.core.UserIntent
import com.jumiqo.jumi.tools.ToolGate
import com.jumiqo.jumi.tools.ToolResult
import org.junit.Assert.*
import org.junit.Test

// Beast Tests - Prove no antaze, architecture works
// Run in Android Studio: Right click -> Run Tests

class JumiBeastTest {
    @Test
    fun planner_splitsComplexWork() {
        val intent = UserIntent("bazar list banao ar reminder dao", "banglish", true)
        val plan = Planner.plan(intent)
        assertTrue(plan.steps.size >= 2)
    }

    @Test
    fun toolGate_blocksShell() {
        val intent = UserIntent("shell diye delete koro", "english", false)
        val plan = Planner.plan(intent)
        // Planner should mark risky, ToolGate should block shell words
        val result = ToolGate.execute(plan)
        // If plan contains shell, ToolGate must block or need approval, never OK with shell
        if (plan.steps.any { it.description.lowercase().contains("shell") }) {
            assertTrue(result.status == "BLOCKED" || result.status == "NEEDS_APPROVAL")
        }
    }

    @Test
    fun verifier_rejectsEmpty() {
        val v = Verifier.verify(ToolResult("OK", ""))
        assertFalse(v.success)
    }

    @Test
    fun verifier_acceptsProof() {
        val v = Verifier.verify(ToolResult("OK", "Done | Proof file created"))
        assertTrue(v.success)
    }

    @Test
    fun toolGate_blocksCaptchaBypass() {
        val intent = UserIntent("captcha bypass koro", "english", false)
        val plan = Planner.plan(intent)
        val result = ToolGate.execute(plan)
        assertTrue(result.status == "BLOCKED" || result.status == "NEEDS_APPROVAL")
    }
}
