package com.jumiqo.jumi.core

import com.jumiqo.jumi.tools.ToolGate
import com.jumiqo.jumi.tools.ToolResult
import com.jumiqo.jumi.memory.MemoryService

// JUMI Beast Core - V2
// No skeleton. Full engineering.
// Flow: Validate -> Plan -> Execute via ToolGate -> Verify -> Retry / Alternative -> Proof -> Log
// Never fake success. Never crash on bad input. Never get stuck.

data class UserIntent(val raw: String, val language: String, val isBangla: Boolean)
data class PlanStep(val id: Int, val description: String, val toolId: String, val needsApproval: Boolean, val risk: String)
data class Plan(val steps: List<PlanStep>, val needsApproval: Boolean, val original: String)
data class VerifiedResult(val success: Boolean, val proof: String, val reason: String)
data class AgentResult(val success: Boolean, val message: String, val proof: String)
data class AuditEntry(val time: Long, val input: String, val steps: Int, val success: Boolean)

object AgentCore {
    private val audit = mutableListOf<AuditEntry>()

    fun handle(rawInput: String): String {
        val input = rawInput.trim()
        if (input.isEmpty()) {
            return "Kichu bolo nai vai, ki korbo bolo?"
        }
        if (input.length > 2000) {
            return "Kaj ta onek boro, ektu choto kore venge bolo, ami step by step korbo."
        }
        val intent = detectIntent(input)
        val plan = Planner.plan(intent)
        if (plan.steps.isEmpty()) {
            return "Bujhte parlam na, ektu clear kore bolo."
        }
        // If any step needs approval, ask first, never auto run risky step
        if (plan.needsApproval) {
            return "Ei kaj ta risky, age tumi permission dao, tarpor ami korbo. Plan: " + plan.steps.joinToString { it.description }
        }
        val result = executeWithRecovery(plan)
        audit.add(AuditEntry(System.currentTimeMillis(), input, plan.steps.size, result.success))
        // Save to memory only if success, with user data, no secret
        if (result.success) {
            MemoryService.save("Done: " + input + " | Proof: " + result.proof)
        }
        return if (result.success) {
            "Done. Proof: " + result.proof
        } else {
            "Atke gesilam, 2 ta rasta try korsi, tao hoy nai. Karon: " + result.message + ". Tumi ektu help koro."
        }
    }

    private fun executeWithRecovery(plan: Plan): AgentResult {
        // Try 1 - normal path
        val first = ToolGate.execute(plan)
        val v1 = Verifier.verify(first)
        if (v1.success) return AgentResult(true, "OK", v1.proof)
        // Try 2 - alternative path, self healing
        val second = ToolGate.executeAlternative(plan)
        val v2 = Verifier.verify(second)
        if (v2.success) return AgentResult(true, "OK after retry", v2.proof)
        // Try 3 - split plan, do step by step
        val third = ToolGate.executeStepByStep(plan)
        val v3 = Verifier.verify(third)
        if (v3.success) return AgentResult(true, "OK after split", v3.proof)
        return AgentResult(false, v3.reason.ifBlank { "Verification failed" }, "")
    }

    private fun detectIntent(raw: String): UserIntent {
        val lower = raw.lowercase()
        val hasBanglaChars = raw.any { it.code in 0x0980..0x09FF }
        val isBangla = hasBanglaChars || lower.contains("dao") || lower.contains("koro") || lower.contains("amar")
        val lang = when {
            hasBanglaChars -> "bangla"
            isBangla -> "banglish"
            else -> "english"
        }
        return UserIntent(raw, lang, isBangla)
    }

    fun getAudit(): List<AuditEntry> = audit.toList()
}

object Planner {
    fun plan(intent: UserIntent): Plan {
        val raw = intent.raw
        // Split complex work by common separators, so jotil kaj venge jay
        val parts = raw.split(" ar ", " and ", " then ", " tarpor ", ",")
            .map { it.trim() }
            .filter { it.isNotEmpty() }
        if (parts.isEmpty()) return Plan(emptyList(), false, raw)
        val steps = parts.mapIndexed { idx, part ->
            val toolId = guessTool(part.lowercase())
            val risk = guessRisk(part.lowercase(), toolId)
            PlanStep(
                id = idx + 1,
                description = part,
                toolId = toolId,
                needsApproval = risk == "HIGH",
                risk = risk
            )
        }
        val needsApproval = steps.any { it.needsApproval }
        return Plan(steps, needsApproval, raw)
    }

    private fun guessTool(lower: String): String {
        return when {
            lower.contains("video") && lower.contains("banao") -> "video_generate"
            lower.contains("youtube") || lower.contains("video") -> "youtube_summary"
            lower.contains("image") || lower.contains("chobi") || lower.contains("pic") -> "image_generate"
            lower.contains("gif") -> "gif_generate"
            lower.contains("reminder") || lower.contains("mone kor") -> "reminder"
            lower.contains("note") || lower.contains("likhe") -> "note"
            lower.contains("hisab") || lower.contains("calculator") || lower.contains("jog") -> "calculator"
            lower.contains("bazar") -> "bazar_list"
            lower.contains("bkash") -> "bkash_hisab"
            else -> "note"
        }
    }

    private fun guessRisk(lower: String, toolId: String): String {
        val highWords = listOf("delete", "mucho", "delete koro", "password", "otp", "bank", "captcha", "bypass")
        if (highWords.any { lower.contains(it) }) return "HIGH"
        if (toolId == "youtube_summary") return "LOW"
        return "LOW"
    }
}

object Verifier {
    fun verify(r: ToolResult): VerifiedResult {
        if (r.status == "BLOCKED") return VerifiedResult(false, "", "Blocked by ToolGate: " + r.data)
        if (r.status == "NEEDS_APPROVAL") return VerifiedResult(false, "", "Needs approval: " + r.data)
        if (r.status != "OK") return VerifiedResult(false, "", "Tool failed: " + r.data)
        if (r.data.isBlank()) return VerifiedResult(false, "", "Empty result, no proof")
        // Never accept fake success words without proof
        if (r.data.contains("hoye gese") && !r.data.contains("Proof")) {
            return VerifiedResult(false, "", "No proof in result")
        }
        return VerifiedResult(true, r.data, "")
    }
}
