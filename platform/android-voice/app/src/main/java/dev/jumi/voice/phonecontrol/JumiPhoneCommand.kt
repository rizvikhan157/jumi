package dev.jumi.voice.phonecontrol

import java.util.concurrent.Callable
import java.util.concurrent.ExecutionException
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

/** Bounds shared by the hidden-screen parallel dispatcher. */
object JumiPhoneCommandLimits {
    /** One command drives 1..4 agents on its own; 2, 3 or 4 run together. */
    const val MIN_AGENTS_PER_COMMAND = 1
    const val MAX_AGENTS_PER_COMMAND = 4

    /** Each agent may own one hidden virtual display; the shell helper owns at most four. */
    const val MAX_HIDDEN_DISPLAYS = 4

    /** Whole-command wall-clock budget; an agent that overruns fails closed. */
    const val DEFAULT_COMMAND_TIMEOUT_MS = 45_000L

    const val EXECUTION_MODE = "parallel_per_agent_queue"
}

/** One op inside one agent's own task chain. */
data class JumiAgentStep(
    val op: String,
    val params: Map<String, String> = emptyMap(),
)

/**
 * One agent's chain inside a command. No user-created agent exists: the
 * command names the agents it needs, and each agent id owns its own queue,
 * tape, ScreenPort binding and (when requested) its own hidden display.
 */
data class JumiAgentTask(
    val agentId: String,
    val planReason: String,
    val needsHiddenDisplay: Boolean = false,
    val steps: List<JumiAgentStep> = emptyList(),
    val displayWidth: Int = 1280,
    val displayHeight: Int = 720,
    val displayDpi: Int = 320,
)

data class JumiAgentOutcome(
    val agentId: String,
    val ok: Boolean,
    val reason: String,
    val displayId: Int,
    val steps: List<Pair<Boolean, String>> = emptyList(),
)

data class JumiCommandOutcome(
    val commandId: String,
    val ok: Boolean,
    val reason: String,
    val agents: List<JumiAgentOutcome>,
) {
    /** Wire-safe compact summary (codes only, never screen payloads). */
    fun summary(): String = buildString {
        append("command_id=").append(commandId.take(64))
        append(";ok=").append(ok)
        append(";reason=").append(JumiAgentQueue.tapeCode(ok, reason))
        append(";agents=").append(agents.size)
        append(";max_parallel_agents=").append(JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND)
        append(";max_hidden_displays=").append(JumiPhoneCommandLimits.MAX_HIDDEN_DISPLAYS)
        append(";execution_mode=").append(JumiPhoneCommandLimits.EXECUTION_MODE)
        for (agent in agents) {
            append(";agent[").append(agent.agentId).append("]=")
            append(if (agent.ok) "ok" else "failed")
            append(":display=").append(agent.displayId)
            append(":reason=").append(JumiAgentQueue.tapeCode(agent.ok, agent.reason))
            append(":steps=").append(agent.steps.size)
        }
        append(";device_proven=false")
    }
}

/**
 * Bounded parallel multi-agent dispatcher for hidden phone screens.
 *
 * One call runs one command: up to four agents get their own worker and their
 * own queue turn, so 2, 3 or 4 agents progress at the same time with no
 * user-created agent and no global serial lock. Validation is fail-closed
 * (blank/duplicate agent ids, more than four agents, unknown params are
 * rejected before any worker starts), and a command that overruns its
 * wall-clock budget reports `agent_task_timeout` instead of hanging.
 */
class JumiAgentCommandRunner(
    maxAgents: Int = JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND,
    private val runAgentTask: (JumiAgentTask) -> JumiAgentOutcome,
) {
    private val limit = maxAgents.coerceIn(1, JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND)

    private val workers: ExecutorService = Executors.newFixedThreadPool(limit) { runnable ->
        Thread(runnable, "jumi-hidden-agent").apply { isDaemon = true }
    }

    fun run(
        commandId: String,
        tasks: List<JumiAgentTask>,
        timeoutMs: Long = JumiPhoneCommandLimits.DEFAULT_COMMAND_TIMEOUT_MS,
    ): JumiCommandOutcome {
        val id = commandId.trim()
        if (id.isEmpty()) return rejected("", "missing_command_id")
        if (tasks.isEmpty()) return rejected(id, "empty_command")
        if (tasks.size > limit) return rejected(id, "parallel_agent_limit_reached")
        val seen = HashSet<String>()
        for (task in tasks) {
            if (task.agentId.isBlank()) return rejected(id, "missing_agent_id")
            if (!seen.add(task.agentId)) return rejected(id, "duplicate_agent_in_command")
        }
        val deadlineNanos = System.nanoTime() + timeoutMs.coerceAtLeast(1L) * 1_000_000L
        val futures = try {
            tasks.map { task -> workers.submit(Callable { runAgentTask(task) }) }
        } catch (t: RejectedExecutionException) {
            return rejected(id, "agent_runner_unavailable")
        }
        val outcomes = ArrayList<JumiAgentOutcome>(tasks.size)
        for ((index, task) in tasks.withIndex()) {
            val remainingMs = ((deadlineNanos - System.nanoTime()) / 1_000_000L).coerceAtLeast(1L)
            val outcome = try {
                futures[index].get(remainingMs, TimeUnit.MILLISECONDS)
            } catch (t: TimeoutException) {
                futures[index].cancel(true)
                failed(task.agentId, "agent_task_timeout")
            } catch (t: InterruptedException) {
                Thread.currentThread().interrupt()
                futures[index].cancel(true)
                failed(task.agentId, "agent_task_interrupted")
            } catch (t: ExecutionException) {
                failed(task.agentId, "agent_task_failed")
            } catch (t: Throwable) {
                failed(task.agentId, "agent_task_failed")
            }
            outcomes += outcome
        }
        for (future in futures) {
            if (!future.isDone) future.cancel(true)
        }
        val ok = outcomes.all { it.ok }
        val reason = if (ok) "ok" else (outcomes.firstOrNull { !it.ok }?.reason ?: "agent_task_failed")
        return JumiCommandOutcome(id, ok, reason, outcomes)
    }

    fun shutdown() {
        workers.shutdownNow()
    }

    private fun rejected(commandId: String, reason: String): JumiCommandOutcome =
        JumiCommandOutcome(commandId, ok = false, reason = reason, agents = emptyList())

    private fun failed(agentId: String, reason: String): JumiAgentOutcome =
        JumiAgentOutcome(agentId, ok = false, reason = reason, displayId = -1)
}

/** Result of validating a flat `phone_parallel_command` parameter map. */
sealed interface JumiPhoneCommandParse {
    data class Accepted(val commandId: String, val tasks: List<JumiAgentTask>) : JumiPhoneCommandParse
    data class Rejected(val reason: String) : JumiPhoneCommandParse
}

/**
 * Strict flat-map codec for `phone_parallel_command` (the existing bridge
 * carries Map<String, String>). Every key is accounted for; anything unknown
 * or out of range is rejected before a single agent is started.
 *
 * Keys:
 *   command_id, agent_count
 *   agent_<i>_id, agent_<i>_plan, agent_<i>_display (0/1),
 *   agent_<i>_width, agent_<i>_height, agent_<i>_dpi, agent_<i>_step_count
 *   agent_<i>_step_<j>_op, agent_<i>_step_<j>_param_<name>
 */
object JumiPhoneCommandCodec {
    const val MAX_STEPS_PER_AGENT = 16
    private const val DEFAULT_WIDTH = 1280
    private const val DEFAULT_HEIGHT = 720
    private const val DEFAULT_DPI = 320
    private val COMMAND_ID = Regex("[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")
    private val AGENT_ID = Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
    private val STEP_OP = Regex("[a-z][a-z0-9_]{0,39}")
    private val PARAM_NAME = Regex("[a-z][a-z0-9_]{0,39}")

    fun parse(params: Map<String, String>): JumiPhoneCommandParse {
        val missing = JumiPhoneCommandParse.Rejected("missing_command_id")
        val rawId = params["command_id"]?.trim().orEmpty()
        if (rawId.isEmpty()) return missing
        if (!COMMAND_ID.matches(rawId)) return JumiPhoneCommandParse.Rejected("invalid_command_id")
        val commandId = rawId

        val count = params["agent_count"]?.trim()?.toIntOrNull()
            ?: return JumiPhoneCommandParse.Rejected("missing_agent_count")
        if (count < JumiPhoneCommandLimits.MIN_AGENTS_PER_COMMAND ||
            count > JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND
        ) {
            return JumiPhoneCommandParse.Rejected("parallel_agent_limit_reached")
        }

        val allowed = HashSet<String>()
        allowed += "command_id"
        allowed += "agent_count"
        val tasks = ArrayList<JumiAgentTask>(count)
        for (index in 0 until count) {
            val prefix = "agent_${index}_"
            val agentId = params[prefix + "id"]?.trim().orEmpty()
            if (!AGENT_ID.matches(agentId)) return JumiPhoneCommandParse.Rejected("invalid_agent_id")
            val plan = params[prefix + "plan"]?.trim().orEmpty()
            if (plan.isEmpty()) return JumiPhoneCommandParse.Rejected("missing_agent_plan")
            val display = when (val raw = params[prefix + "display"]?.trim()?.lowercase()) {
                null, "", "0", "false" -> false
                "1", "true" -> true
                else -> return JumiPhoneCommandParse.Rejected("invalid_display_flag")
            }
            val width = params[prefix + "width"]?.trim()?.toIntOrNull() ?: DEFAULT_WIDTH
            val height = params[prefix + "height"]?.trim()?.toIntOrNull() ?: DEFAULT_HEIGHT
            val dpi = params[prefix + "dpi"]?.trim()?.toIntOrNull() ?: DEFAULT_DPI
            if (width !in 1..4096 || height !in 1..4096 || dpi !in 72..1000) {
                return JumiPhoneCommandParse.Rejected("invalid_display_dimensions")
            }
            val stepCount = params[prefix + "step_count"]?.trim()?.toIntOrNull()
                ?: return JumiPhoneCommandParse.Rejected("missing_agent_step_count")
            if (stepCount < 0 || stepCount > MAX_STEPS_PER_AGENT) {
                return JumiPhoneCommandParse.Rejected("agent_step_limit_reached")
            }
            allowed += prefix + "id"
            allowed += prefix + "plan"
            allowed += prefix + "display"
            allowed += prefix + "width"
            allowed += prefix + "height"
            allowed += prefix + "dpi"
            allowed += prefix + "step_count"

            val steps = ArrayList<JumiAgentStep>(stepCount)
            for (stepIndex in 0 until stepCount) {
                val stepPrefix = "${prefix}step_${stepIndex}_"
                val op = params[stepPrefix + "op"]?.trim().orEmpty()
                if (!STEP_OP.matches(op)) return JumiPhoneCommandParse.Rejected("invalid_step_op")
                allowed += stepPrefix + "op"
                val opParams = LinkedHashMap<String, String>()
                val paramPrefix = stepPrefix + "param_"
                for ((key, value) in params) {
                    if (!key.startsWith(paramPrefix)) continue
                    val name = key.substring(paramPrefix.length)
                    if (!PARAM_NAME.matches(name)) {
                        return JumiPhoneCommandParse.Rejected("invalid_step_param_name")
                    }
                    opParams[name] = value
                    allowed += key
                }
                steps += JumiAgentStep(op, opParams)
            }
            tasks += JumiAgentTask(
                agentId = agentId,
                planReason = plan,
                needsHiddenDisplay = display,
                steps = steps,
                displayWidth = width,
                displayHeight = height,
                displayDpi = dpi,
            )
        }
        for (key in params.keys) {
            if (key !in allowed) return JumiPhoneCommandParse.Rejected("unknown_command_parameter")
        }
        return JumiPhoneCommandParse.Accepted(commandId, tasks)
    }
}
