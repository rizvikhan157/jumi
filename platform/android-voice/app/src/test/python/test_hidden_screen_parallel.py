"""Hidden-screen parallel dispatcher contract (2026-12-26).

Pins the source contract for parallel per-agent hidden phone screens:
no device-wide dispatcher lock, one FIFO queue + tape + ScreenPort binding
+ AgentDisplay per agent, a command that drives 1..4 agents on their own,
fail-closed gates and bounded concurrency. The pure-JVM behaviour itself is
pinned by HiddenScreenParallelTest.kt (CI step "Hidden-screen parallel seat").
No device/Pixel behaviour is claimed here.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
APP = Path(__file__).resolve().parents[3]
PC = APP / "src/main/java/dev/jumi/voice/phonecontrol"


def _read(name: str) -> str:
    return (PC / name).read_text(encoding="utf-8")


def test_no_global_serial_dispatcher_lock():
    sessions = _read("JumiPhoneSessions.kt")
    assert "object JumiPhoneSessions" in sessions
    assert "deviceMutex" not in sessions
    assert "Mutex()" not in sessions
    assert "private val parallelSlots = Semaphore(MAX_PARALLEL_AGENTS)" in sessions
    assert "const val MAX_PARALLEL_AGENTS: Int = JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND" in sessions
    assert "const val EXECUTION_MODE: String = JumiPhoneCommandLimits.EXECUTION_MODE" in sessions
    assert "execution_mode=serial" not in sessions

    commands = _read("JumiPhoneCommand.kt")
    assert "const val MIN_AGENTS_PER_COMMAND = 1" in commands
    assert "const val MAX_AGENTS_PER_COMMAND = 4" in commands
    assert "const val MAX_HIDDEN_DISPLAYS = 4" in commands
    assert 'const val EXECUTION_MODE = "parallel_per_agent_queue"' in commands


def test_per_agent_queue_fifo_tape_and_bounds():
    queue = _read("JumiAgentQueue.kt")
    assert "class JumiAgentQueue(" in queue
    assert "private val turnstile = Mutex()" in queue
    assert "slots.withPermit" in queue
    assert "inFlight.incrementAndGet() > capacity" in queue
    assert "const val DEFAULT_CAPACITY = 8" in queue
    assert "const val TAPE_CAPACITY = 64" in queue
    assert "fun record(op: String, ok: Boolean, reason: String, displayId: Int)" in queue
    assert "fun tapeSnapshot(): List<JumiTapeEntry>" in queue
    assert "val agentId: String," in queue
    # Tape rows carry the owning agent id and never raw payloads.
    assert "agentId = agentId," in queue
    assert "reasonCode = tapeCode(ok, reason)" in queue

    sessions = _read("JumiPhoneSessions.kt")
    assert "val queue = JumiAgentQueue(agentId, parallelSlots)" in sessions
    assert "s.queue.enqueue(" in sessions
    assert "s.queue.record(op, result.first, result.second, s.agentDisplay?.displayId ?: -1)" in sessions
    assert "fun sessionTape(agentId: String): List<JumiTapeEntry>" in sessions
    assert "agent_queue_full" in sessions
    assert "tape_owner=${s.agentId}" in sessions
    assert "queue_waiting=${s.queue.queued}" in sessions


def test_per_agent_display_and_screenport_binding():
    sessions = _read("JumiPhoneSessions.kt")
    assert "s.agentDisplay = display" in sessions
    assert "val host = s.displayHost ?: ShellVirtualDisplayHost(" in sessions
    assert "targetDisplayId = displayId" in sessions
    assert "sessionTag = s.agentId" in sessions
    assert "s.port = null" in sessions
    assert "s.portDisplayId = null" in sessions
    assert "session_display_mismatch" in sessions
    assert "fun currentDisplayFrames(agentId: String): StateFlow<Bitmap?>?" in sessions

    port = _read("JumiScreenPort.kt")
    assert 'sessionTag: String = "main"' in port
    assert 'private fun nextSnapshotId(): String = "jumi-$tag-${counter.getAndIncrement()}"' in port
    assert "private val nodeByRef" in port
    assert "@Volatile private var lastSnapshot: ScreenSnapshot? = null" in port
    assert "windowsOnAllDisplays.get(targetDisplayId)" in port
    assert "no_accessibility_window_on_target_display" in port
    assert "setDisplayId(targetDisplayId)" in port

    display = (PC / "mika" / "AgentDisplay.kt").read_text(encoding="utf-8")
    assert "class AgentDisplay(" in display
    assert "JumiVirtualDisplayHost" in display


def test_command_drives_two_three_four_agents_on_their_own():
    sessions = _read("JumiPhoneSessions.kt")
    assert "fun dispatchCommand(" in sessions
    assert "fun dispatchCommandParams(" in sessions
    assert "private val commandRunner = JumiAgentCommandRunner(" in sessions
    assert "runAgentTask = { task -> runAgentTask(task) }" in sessions
    assert 'step("session_start", emptyMap())' in sessions
    assert '"agent_display_create",' in sessions
    assert "private suspend fun runTaskInTurn(" in sessions

    commands = _read("JumiPhoneCommand.kt")
    assert "class JumiAgentCommandRunner(" in commands
    assert "Executors.newFixedThreadPool(limit)" in commands
    assert "parallel_agent_limit_reached" in commands
    assert "duplicate_agent_in_command" in commands
    assert "missing_agent_id" in commands
    assert "missing_command_id" in commands
    assert "empty_command" in commands
    assert "agent_task_timeout" in commands
    assert "fun summary(): String" in commands
    assert "device_proven=false" in commands

    codec = _read("JumiPhoneCommand.kt")
    assert "object JumiPhoneCommandCodec" in codec
    assert "unknown_command_parameter" in codec
    assert "invalid_step_op" in codec
    assert "invalid_display_dimensions" in codec
    assert "MAX_STEPS_PER_AGENT = 16" in codec


def test_fail_closed_gates_preserved():
    sessions = _read("JumiPhoneSessions.kt")
    for token in (
        "displayGateFailure",
        "permissions_revoked",
        "missing_typed_plan",
        "virtual_display_needs_capture_consent",
        "payment_action_needs_user_takeover",
        "ConfirmationGate",
        "DeclareResult.Unsupported",
        "missing_agent_id",
        "postcondition_mismatch",
    ):
        assert token in sessions, token
    port = _read("JumiScreenPort.kt")
    assert "JumiPhoneControlPolicy.canPerformAccessibilityAction(" in port
    assert "planApproved = planApprovedProvider()" in port
    # Gate order survives the parallel rewrite.
    src = sessions
    assert src.index("if (perms.revoked) return \"permissions_revoked\"") < src.index(
        "if (!s.planApproved) return \"missing_typed_plan\""
    ) < src.index("return \"virtual_display_needs_capture_consent\"")

    bridge = _read("JumiShellHelperBridge.kt")
    assert "@Synchronized" not in bridge
    assert "private val displayLocks = HashMap<Int, Any>()" in bridge
    assert "synchronized(displayLock(displayId))" in bridge
    assert "MAX_ACTIVE_DISPLAYS = 4" in bridge
    assert "shell_display_limit_reached" in bridge
    assert "shell_display_not_owned" in bridge
    assert "password_field_blocked" in bridge
    assert "payment_action_needs_user_takeover" in bridge
    assert "JumiAccessOnboardingGate.checkHiddenScreenReady" in bridge
    assert "fun revokeAll()" in bridge
    assert "pendingCreates" in bridge


def test_activity_and_ci_wiring():
    activity = _read("PhoneControlSettingsActivity.kt")
    assert '"phone_parallel_command"' in activity
    assert "JumiPhoneSessions.dispatchCommandParams(payload.parameters)" in activity
    assert "outcome.ok to outcome.summary()" in activity
    assert "remains serial" not in activity
    assert "per-agent queues" in activity

    client = _read("PhoneControlBridgeClient.kt")
    assert "fun submitParallelCommand(parameters: Map<String, String>): Pair<Boolean, String>" in client
    assert 'action = "phone_parallel_command"' in client
    assert 'if (permissions.revoked) return false to "permissions_revoked"' in client

    seat = (APP / "src/test/java/dev/jumi/voice/HiddenScreenParallelTest.kt").read_text(encoding="utf-8")
    for token in (
        "three agents run in parallel",
        "queue fifo order",
        "queue same agent never overlaps",
        "bounded parallel never exceeds four",
        "queue overflow fails closed",
        "tape A has only A entries",
        "tape B has only B entries",
        "duplicate agent rejected",
        "command timeout fails closed",
        "codec unknown param rejected",
    ):
        assert token in seat, token

    workflow = (ROOT / ".github/workflows/android-build.yml").read_text(encoding="utf-8")
    assert "Hidden-screen parallel seat" in workflow
    assert "HiddenScreenParallelTestKt" in workflow
    assert "JumiAgentQueue.kt" in workflow
    assert "JumiPhoneCommand.kt" in workflow


def test_audit_doc_states_parallel_contract():
    audit = (ROOT / "docs/MIKA_TRACK1_AGENTDISPLAY_AUDIT.md").read_text(encoding="utf-8")
    assert "Parallel hidden screens (2026-12-26)" in audit
    assert "parallel_per_agent_queue" in audit
    assert "at most four active display ids" in audit
    assert "Up to four per-agent virtual-display surfaces" in audit
    assert "deviceMutex" in audit  # documented as removed
    assert "serialized by the current dispatcher" not in audit
    assert "The session dispatcher stays serialized" not in audit
