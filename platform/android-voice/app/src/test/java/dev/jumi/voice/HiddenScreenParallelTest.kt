package dev.jumi.voice

import dev.jumi.voice.phonecontrol.JumiAgentCommandRunner
import dev.jumi.voice.phonecontrol.JumiAgentOutcome
import dev.jumi.voice.phonecontrol.JumiAgentQueue
import dev.jumi.voice.phonecontrol.JumiAgentStep
import dev.jumi.voice.phonecontrol.JumiAgentTask
import dev.jumi.voice.phonecontrol.JumiPhoneCommandCodec
import dev.jumi.voice.phonecontrol.JumiPhoneCommandLimits
import dev.jumi.voice.phonecontrol.JumiPhoneCommandParse
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Semaphore

/**
 * Hidden-screen parallel dispatcher tests (2026-12-26).
 *
 * Pins the pure-JVM scheduling core off-device: per-agent FIFO queue,
 * parallel across agents, bounded concurrency, bounded queue depth, tape
 * isolation, command fan-out, fail-closed validation/timeout and the strict
 * flat-map codec. No Android device or accessibility behaviour is claimed.
 */
fun main() {
    var passed = 0
    var failed = 0
    fun check(name: String, cond: Boolean) {
        if (cond) { passed++; println("PASS $name") } else { failed++; println("FAIL $name") }
    }

    // --- per-agent queue: FIFO inside one agent, never overlapping itself ---
    run {
        val slots = Semaphore(4)
        val queue = JumiAgentQueue("agent-a", slots)
        val order = mutableListOf<String>()
        val overlap = AtomicInteger(0)
        val maxOverlap = AtomicInteger(0)
        runBlocking {
            val first = Thread {
                runBlocking {
                    queue.enqueue({ "full" }) {
                        overlap.incrementAndGet()
                        maxOverlap.accumulateAndGet(overlap.get()) { a, b -> maxOf(a, b) }
                        order += "one-start"
                        Thread.sleep(60)
                        order += "one-end"
                        overlap.decrementAndGet()
                        "one"
                    }
                }
            }
            val second = Thread {
                runBlocking {
                    queue.enqueue({ "full" }) {
                        order += "two-start"
                        order += "two-end"
                        "two"
                    }
                }
            }
            first.start()
            Thread.sleep(10)
            second.start()
            first.join(5_000)
            second.join(5_000)
        }
        check("queue fifo order", order == listOf("one-start", "one-end", "two-start", "two-end"))
        check("queue same agent never overlaps", maxOverlap.get() == 1)
        check("queue per-agent stats", queue.done == 2 && queue.active == 0 && queue.queued == 0)
    }

    // --- parallel across agents: three agents meet at one latch (true concurrency) ---
    run {
        val slots = Semaphore(4)
        val queues = (1..3).map { JumiAgentQueue("agent-$it", slots) }
        val meet = CountDownLatch(3)
        val started = CountDownLatch(3)
        val done = CountDownLatch(3)
        val threads = queues.map { q ->
            Thread {
                runBlocking {
                    q.enqueue({ Unit }) {
                        started.countDown()
                        meet.countDown()
                        meet.await(3, TimeUnit.SECONDS)
                        done.countDown()
                    }
                }
            }.also { it.start() }
        }
        started.await(3, TimeUnit.SECONDS)
        val met = meet.await(3, TimeUnit.SECONDS)
        done.await(3, TimeUnit.SECONDS)
        threads.forEach { it.join(5_000) }
        check("three agents run in parallel (latch met before any finished)", met)
    }

    // --- bounded parallel: more agents than slots never exceed the ceiling ---
    run {
        val slots = Semaphore(4)
        val active = AtomicInteger(0)
        val peak = AtomicInteger(0)
        val done = CountDownLatch(6)
        val threads = (1..6).map { i ->
            val queue = JumiAgentQueue("bounded-$i", slots)
            Thread {
                runBlocking {
                    queue.enqueue({ Unit }) {
                        val now = active.incrementAndGet()
                        peak.accumulateAndGet(now) { a, b -> maxOf(a, b) }
                        Thread.sleep(40)
                        active.decrementAndGet()
                        done.countDown()
                    }
                }
            }.also { it.start() }
        }
        val allDone = done.await(10, TimeUnit.SECONDS)
        threads.forEach { it.join(5_000) }
        check("bounded parallel completes all six agents", allDone)
        check("bounded parallel never exceeds four", peak.get() in 2..JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND)
    }

    // --- bounded queue depth: overflow returns the caller's fail-closed value ---
    run {
        val slots = Semaphore(4)
        val queue = JumiAgentQueue("overflow", slots, capacity = 2)
        val hold = CountDownLatch(1)
        val entered = CountDownLatch(1)
        val first = Thread {
            runBlocking {
                queue.enqueue({ "full" }) {
                    entered.countDown()
                    hold.await(5, TimeUnit.SECONDS)
                    "first"
                }
            }
        }.also { it.start() }
        entered.await(3, TimeUnit.SECONDS)
        val second = Thread {
            runBlocking { queue.enqueue({ "full" }) { "second" } }
        }.also { it.start() }
        // Wait until the second op is visibly waiting on the same agent's turn.
        val deadline = System.nanoTime() + 3_000_000_000L
        while (queue.queued < 1 && System.nanoTime() < deadline) Thread.sleep(5)
        val third = runBlocking { queue.enqueue({ "full" }) { "third" } }
        val thirdRejected = third == "full"
        hold.countDown()
        first.join(5_000)
        second.join(5_000)
        check("queue overflow fails closed", thirdRejected)
        check("queue overflow counted as rejected", queue.rejectedCount == 1)
    }

    // --- tape isolation: each agent only sees its own entries; payloads never stored ---
    run {
        val slots = Semaphore(4)
        val a = JumiAgentQueue("alpha", slots)
        val b = JumiAgentQueue("beta", slots)
        a.record("snapshot", true, "ok=true;nodes=4;package=com.secret.app\nrow", 11)
        a.record("tap_xy", false, "missing_typed_plan", 11)
        b.record("agent_display_create", true, "agent_display_created_id=7;device_proven=false", 12)
        val tapeA = a.tapeSnapshot()
        val tapeB = b.tapeSnapshot()
        check("tape A has only A entries", tapeA.size == 2 && tapeA.all { it.agentId == "alpha" && it.displayId == 11 })
        check("tape B has only B entries", tapeB.size == 1 && tapeB[0].agentId == "beta" && tapeB[0].displayId == 12)
        check("tape seq per agent", tapeA.map { it.seq } == listOf(1L, 2L) && tapeB[0].seq == 1L)
        check("tape stores codes not payloads", tapeA[0].reasonCode == "ok=true" && tapeA[1].reasonCode == "missing_typed_plan")
        check("tape drops free-form payload", JumiAgentQueue.tapeCode(true, "com.a,com.b,com.c") == "ok")
    }

    // --- command runner: three agents fan out in parallel, order preserved ---
    run {
        val meet = CountDownLatch(3)
        val runner = JumiAgentCommandRunner { task ->
            meet.countDown()
            val met = meet.await(3, TimeUnit.SECONDS)
            JumiAgentOutcome(task.agentId, met, if (met) "ok" else "serial_fallback", 100 + task.agentId.last().digitToInt())
        }
        val tasks = listOf(
            JumiAgentTask("agent-1", "typed plan one", needsHiddenDisplay = true, steps = listOf(JumiAgentStep("snapshot"))),
            JumiAgentTask("agent-2", "typed plan two", needsHiddenDisplay = true, steps = listOf(JumiAgentStep("snapshot"))),
            JumiAgentTask("agent-3", "typed plan three", needsHiddenDisplay = true, steps = listOf(JumiAgentStep("snapshot"))),
        )
        val outcome = runner.run("cmd-parallel", tasks)
        check("command ok when all agents ok", outcome.ok && outcome.agents.size == 3)
        check("command agents ran in parallel", outcome.agents.all { it.ok })
        check("command outcome keeps task order", outcome.agents.map { it.agentId } == listOf("agent-1", "agent-2", "agent-3"))
        check("command each agent keeps own display id", outcome.agents.map { it.displayId } == listOf(101, 102, 103))
        val summary = outcome.summary()
        check("command summary mode", summary.contains("execution_mode=parallel_per_agent_queue"))
        check("command summary honest", summary.contains("device_proven=false"))
        runner.shutdown()
    }

    // --- command runner: fail-closed validation ---
    run {
        val runner = JumiAgentCommandRunner { task -> JumiAgentOutcome(task.agentId, true, "ok", 1) }
        check("blank command id rejected", runner.run("  ", listOf(JumiAgentTask("a", "plan"))).reason == "missing_command_id")
        check("empty command rejected", runner.run("c", emptyList()).reason == "empty_command")
        check(
            "five agents rejected",
            runner.run("c", (1..5).map { JumiAgentTask("a$it", "plan") }).reason == "parallel_agent_limit_reached",
        )
        check(
            "duplicate agent rejected",
            runner.run("c", listOf(JumiAgentTask("a", "p1"), JumiAgentTask("a", "p2"))).reason == "duplicate_agent_in_command",
        )
        check(
            "blank agent rejected",
            runner.run("c", listOf(JumiAgentTask(" ", "p1"))).reason == "missing_agent_id",
        )
        runner.shutdown()
    }

    // --- command runner: one failing agent fails the command, other agent keeps its own result ---
    run {
        val runner = JumiAgentCommandRunner { task ->
            if (task.agentId == "a2") JumiAgentOutcome("a2", false, "virtual_display_needs_capture_consent", -1)
            else JumiAgentOutcome("a1", true, "ok", 5)
        }
        val outcome = runner.run("c", listOf(JumiAgentTask("a1", "p"), JumiAgentTask("a2", "p")))
        check("command fails when one agent fails", !outcome.ok && outcome.reason == "virtual_display_needs_capture_consent")
        check("command keeps healthy agent outcome", outcome.agents[0].ok && !outcome.agents[1].ok)
        runner.shutdown()
    }

    // --- command runner: bounded wall clock fails closed ---
    run {
        val runner = JumiAgentCommandRunner { task ->
            if (task.agentId == "slow") {
                runBlocking { kotlinx.coroutines.delay(30_000) }
                JumiAgentOutcome("slow", true, "ok", 1)
            } else {
                JumiAgentOutcome("fast", true, "ok", 2)
            }
        }
        val started = System.nanoTime()
        val outcome = runner.run("c", listOf(JumiAgentTask("fast", "p"), JumiAgentTask("slow", "p")), timeoutMs = 250)
        val elapsedMs = (System.nanoTime() - started) / 1_000_000L
        check("fast agent ok while slow agent times out", outcome.agents[0].ok && outcome.agents[1].reason == "agent_task_timeout")
        check("command timeout bounded", elapsedMs < 5_000)
        check("command timeout fails closed", !outcome.ok && outcome.reason == "agent_task_timeout")
        runner.shutdown()
    }

    // --- flat-map codec: accepts a 2-agent command, rejects everything unknown ---
    run {
        val params = linkedMapOf(
            "command_id" to "cmd-7",
            "agent_count" to "2",
            "agent_0_id" to "a1",
            "agent_0_plan" to "open settings and tap",
            "agent_0_display" to "1",
            "agent_0_width" to "1080",
            "agent_0_height" to "1920",
            "agent_0_dpi" to "420",
            "agent_0_step_count" to "2",
            "agent_0_step_0_op" to "snapshot",
            "agent_0_step_1_op" to "tap_xy",
            "agent_0_step_1_param_x" to "100",
            "agent_0_step_1_param_y" to "200",
            "agent_1_id" to "a2",
            "agent_1_plan" to "read only",
            "agent_1_display" to "0",
            "agent_1_step_count" to "1",
            "agent_1_step_0_op" to "compact_snapshot",
        )
        val parsed = JumiPhoneCommandCodec.parse(params)
        check("codec accepts valid command", parsed is JumiPhoneCommandParse.Accepted)
        if (parsed is JumiPhoneCommandParse.Accepted) {
            check("codec command id", parsed.commandId == "cmd-7")
            check("codec two agents", parsed.tasks.size == 2)
            check("codec agent 0 display", parsed.tasks[0].needsHiddenDisplay && parsed.tasks[0].displayWidth == 1080)
            check("codec agent 0 steps", parsed.tasks[0].steps.size == 2 && parsed.tasks[0].steps[1].op == "tap_xy")
            check("codec step params", parsed.tasks[0].steps[1].params == mapOf("x" to "100", "y" to "200"))
            check("codec agent 1 no display", !parsed.tasks[1].needsHiddenDisplay && parsed.tasks[1].steps.size == 1)
        }
        fun reject(variant: Map<String, String>): String =
            (JumiPhoneCommandCodec.parse(variant) as? JumiPhoneCommandParse.Rejected)?.reason ?: "accepted"
        check("codec unknown param rejected", reject(params + ("agent_0_evil" to "1")) == "unknown_command_parameter")
        check("codec five agents rejected", reject(params + ("agent_count" to "5")) == "parallel_agent_limit_reached")
        check("codec zero agents rejected", reject(params + ("agent_count" to "0")) == "parallel_agent_limit_reached")
        check("codec missing plan rejected", reject(params + ("agent_1_plan" to " ")) == "missing_agent_plan")
        check("codec bad op rejected", reject(params + ("agent_1_step_0_op" to "Tap")) == "invalid_step_op")
        check("codec bad display flag rejected", reject(params + ("agent_1_display" to "maybe")) == "invalid_display_flag")
        check("codec bad width rejected", reject(params + ("agent_0_width" to "9999")) == "invalid_display_dimensions")
        check("codec step overflow rejected", reject(params + ("agent_1_step_count" to "17")) == "agent_step_limit_reached")
        check("codec bad agent id rejected", reject(params + ("agent_1_id" to "../x")) == "invalid_agent_id")
        check("codec missing command id rejected", reject(params - "command_id") == "missing_command_id")
    }

    println("HIDDEN_SCREEN_PARALLEL passed=$passed failed=$failed")
    if (failed > 0) throw AssertionError("$failed check(s) failed")
}
