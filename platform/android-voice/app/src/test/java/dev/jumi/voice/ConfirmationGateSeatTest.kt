package dev.jumi.voice

import dev.jumi.voice.phonecontrol.mika.ConfirmationGate
import dev.jumi.voice.phonecontrol.mika.ConfirmationRequest
import dev.jumi.voice.phonecontrol.mika.DeclareResult
import dev.jumi.voice.phonecontrol.mika.IrrevAction
import dev.jumi.voice.phonecontrol.mika.RunOrigin
import dev.jumi.voice.phonecontrol.mika.RunProvenance

/**
 * Mika wiring-pass tests (2026-12-20): the seated ConfirmationGate +
 * RunProvenance are pure JVM Kotlin, pinned here off-device. The pay rule
 * (never agent-approved, user takeover) matches JumiPhoneControlPolicy.
 * No device/screen behaviour is claimed from these tests.
 */
fun main() {
    var passed = 0
    var failed = 0
    fun check(name: String, cond: Boolean) {
        if (cond) { passed++; println("PASS $name") } else { failed++; println("FAIL $name") }
    }

    val gate = ConfirmationGate()
    val pay = ConfirmationRequest(IrrevAction.pay, "Pay now", "Pay now", null, "com.example.pay")
    check("pay declare unsupported", gate.declare(pay, "com.example.pay") == DeclareResult.Unsupported)

    val send = ConfirmationRequest(IrrevAction.send, "Send message", "hello", null, "com.example.chat")
    check("send declare pending on matching app", gate.declare(send, "com.example.chat") == DeclareResult.Pending)
    check("send declare mismatch on other app", gate.declare(send, "com.example.other") == DeclareResult.Mismatch)

    gate.reset()
    check("send declare pending after reset", gate.declare(send, "com.example.chat") == DeclareResult.Pending)

    check("default provenance is owner task", RunProvenance().ownerTask)
    check("child without owner parent is not owner task",
        !RunProvenance(origin = RunOrigin.Child, ownerParent = false).ownerTask)
    check("child with owner parent is owner task",
        RunProvenance(origin = RunOrigin.Child, ownerParent = true).ownerTask)
    check("group chat is not owner task", !RunProvenance(groupChat = true).ownerTask)

    println("passed=$passed failed=$failed")
    if (failed > 0) throw AssertionError("ConfirmationGateSeatTest failures: $failed")
}
