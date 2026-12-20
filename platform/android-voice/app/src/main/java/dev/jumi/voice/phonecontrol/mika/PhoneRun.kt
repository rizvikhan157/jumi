// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/cap/phone/PhoneRun.kt: package renamed; PhoneTool/ToolContext/dispatcher re-dispatch dropped (ToolDispatcher not seated) - sequential relocating runner kept directly on seated ScreenPort with stop-before-pay via JumiPhoneControlPolicy and typed-text verification via JumiTextInput; this header added.

package dev.jumi.voice.phonecontrol.mika


import dev.jumi.voice.phonecontrol.JumiPhoneControlPolicy
import kotlinx.coroutines.delay

/** One command in a phone_run sequence; targets are re-found on the fresh screen before acting. */
internal data class PhoneRunCommand(
    val op: String,
    val targetText: String? = null,
    val resourceId: String? = null,
    val role: String? = null,
    val text: String? = null,
    val packageName: String? = null,
    val direction: String? = null,
    val whenText: String? = null,
    val key: String? = null,
    val x: Int? = null,
    val y: Int? = null,
    val amount: Int? = null,
    val timeoutMs: Long? = null,
    val startX: Int? = null,
    val startY: Int? = null,
    val endX: Int? = null,
    val endY: Int? = null,
    val durationMs: Long? = null,
    val present: Boolean = true,
    val pressEnter: Boolean = false,
    val cold: Boolean = false,
)

/** Per-command outcome row. */
internal data class PhoneRunStep(val index: Int, val op: String, val ok: Boolean, val reason: String, val executed: Boolean = true)

/** Sequential phone runner over the seated [ScreenPort], behind the Jumi gate. */
internal class PhoneRunner(private val port: ScreenPort) {
    private val textInput = JumiTextInput(port)

    suspend fun run(
        commands: List<PhoneRunCommand>,
        itemRef: String? = null,
        itemSnapshotId: String? = null,
    ): List<PhoneRunStep> {
        require(commands.size in 1..30) { "phone_run needs 1-30 commands" }
        val steps = mutableListOf<PhoneRunStep>()
        for ((index, cmd) in commands.withIndex()) {
            val step = executeOne(index, cmd, itemRef, itemSnapshotId)
            steps += step
            if (!step.ok) break
        }
        return steps
    }

    private suspend fun executeOne(index: Int, cmd: PhoneRunCommand, itemRef: String?, itemSnapshotId: String?): PhoneRunStep {
        fun done(ok: Boolean, reason: String, executed: Boolean = true) =
            PhoneRunStep(index, cmd.op, ok, reason, executed)

        val whenText = cmd.whenText
        if (whenText != null) {
            val snap = port.snapshot()
            val present = snap.elements.any { whenText in it.name }
            if (present != cmd.present) return done(false, "condition_unmet", executed = false)
        }
        return when (cmd.op) {
            "launch" -> {
                val pkg = cmd.packageName ?: return done(false, "missing_packageName", executed = false)
                result(index, cmd.op, port.openApp(pkg, cmd.cold))
            }
            "observe" -> {
                val snap = port.snapshot()
                val lines = ScreenReader.readLines(snap).take(20)
                done(true, lines.joinToString("\n").take(800).ifEmpty { "empty_screen" })
            }
            "assert" -> {
                val target = cmd.whenText ?: cmd.targetText ?: return done(false, "missing_assert_text", executed = false)
                val snap = port.snapshot()
                val present = snap.elements.any { target in it.name }
                if (present == cmd.present) done(true, "ok") else done(false, "condition_unmet", executed = false)
            }
            "wait" -> {
                delay((cmd.timeoutMs ?: 500L).coerceIn(0L, 10_000L))
                done(true, "ok")
            }
            "back" -> result(index, cmd.op, KeyTools.back(port))
            "key" -> {
                val key = cmd.key ?: return done(false, "missing_key", executed = false)
                result(index, cmd.op, KeyTools.pressKey(port, key))
            }
            "scroll" -> {
                val dir = cmd.direction ?: "down"
                result(index, cmd.op, ScrollTools.scroll(port, dir, cmd.amount ?: 3, cmd.x, cmd.y))
            }
            "swipe" -> {
                val x1 = cmd.startX ?: cmd.x ?: return done(false, "missing_startX", executed = false)
                val y1 = cmd.startY ?: cmd.y ?: return done(false, "missing_startY", executed = false)
                val x2 = cmd.endX ?: return done(false, "missing_endX", executed = false)
                val y2 = cmd.endY ?: return done(false, "missing_endY", executed = false)
                result(index, cmd.op, ScrollTools.swipe(port, x1, y1, x2, y2, cmd.durationMs ?: DEFAULT_SWIPE_MS))
            }
            "tap", "type", "clear" -> tapLike(index, cmd, itemRef, itemSnapshotId)
            else -> done(false, "unknown_operation", executed = false)
        }
    }

    private suspend fun tapLike(index: Int, cmd: PhoneRunCommand, itemRef: String?, itemSnapshotId: String?): PhoneRunStep {
        fun done(ok: Boolean, reason: String, executed: Boolean = true) =
            PhoneRunStep(index, cmd.op, ok, reason, executed)
        val snap = port.snapshot()
        val isItem = cmd.targetText == "@item" && itemRef != null
        val element = when {
            isItem -> resolveRef(snap, itemRef!!)
            cmd.targetText != null || cmd.resourceId != null || cmd.role != null -> findElement(snap, cmd)
            cmd.x != null && cmd.y != null -> null
            else -> return done(false, "missing_target", executed = false)
        }
        if (element == null && !(cmd.x != null && cmd.y != null)) {
            return done(false, "target_not_found", executed = false)
        }
        // Stop-before-pay: a payment-labelled target is never tapped/typed by the agent.
        if (element != null && JumiPhoneControlPolicy.isPaymentActionLabel(element.name)) {
            return done(false, "payment_action_needs_user_takeover", executed = false)
        }
        return when (cmd.op) {
            "tap" -> {
                val r = if (element != null) {
                    port.tapRef(element.ref, if (isItem) (itemSnapshotId ?: snap.snapshotId) else snap.snapshotId)
                } else {
                    port.tapXY(cmd.x!!, cmd.y!!)
                }
                result(index, cmd.op, r)
            }
            "type" -> {
                val text = cmd.text ?: return done(false, "missing_text", executed = false)
                val r = textInput.typeField(snap, element?.ref, text)
                val after = finishType(index, cmd, r)
                after
            }
            else -> result(index, cmd.op, textInput.clearField(snap, element?.ref))
        }
    }

    private suspend fun finishType(index: Int, cmd: PhoneRunCommand, r: ActionResult): PhoneRunStep {
        if (r is ActionResult.Failed) return PhoneRunStep(index, cmd.op, false, r.reason)
        if (cmd.pressEnter) {
            val k = KeyTools.pressKey(port, "ENTER")
            if (k is ActionResult.Failed) return PhoneRunStep(index, cmd.op, false, k.reason)
        }
        return PhoneRunStep(index, cmd.op, true, "ok")
    }

    private fun findElement(snap: ScreenSnapshot, cmd: PhoneRunCommand): UiElement? =
        snap.elements.firstOrNull { el ->
            (cmd.targetText == null || cmd.targetText in el.name) &&
                (cmd.resourceId == null || cmd.resourceId in (el.resourceId ?: "")) &&
                (cmd.role == null || cmd.role.equals(el.role, ignoreCase = true))
        }

    private fun result(index: Int, op: String, r: ActionResult): PhoneRunStep = when (r) {
        is ActionResult.Ok -> PhoneRunStep(index, op, true, "ok")
        is ActionResult.Failed -> PhoneRunStep(index, op, false, r.reason)
    }
}
