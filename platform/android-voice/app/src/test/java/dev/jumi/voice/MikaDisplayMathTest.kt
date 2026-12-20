package dev.jumi.voice

import dev.jumi.voice.phonecontrol.mika.FrameMath
import dev.jumi.voice.phonecontrol.mika.DisplayFrameGeometry
import dev.jumi.voice.phonecontrol.mika.normalizeTouchCoord
import dev.jumi.voice.phonecontrol.mika.phoneViewport
import dev.jumi.voice.phonecontrol.mika.scaleTouchToDisplay

/**
 * Mika seat tests (2026-12-20): the seated upstream display-math files are
 * pure JVM Kotlin, so their behaviour is pinned here off-device. Screen /
 * accessibility behaviour itself is NOT claimed from these tests.
 */
fun main() {
    var passed = 0
    var failed = 0
    fun check(name: String, cond: Boolean) {
        if (cond) { passed++; println("PASS $name") } else { failed++; println("FAIL $name") }
    }

    // FrameMath.lumaGrid: white frame -> every cell luma 255, correct size.
    val white = FrameMath.lumaGrid(120, 240) { _, _ -> 0xFFFFFF }
    check("lumaGrid size", white.size == FrameMath.GRID_W * FrameMath.GRID_H)
    check("lumaGrid white cells", white.all { it == 255 })
    val black = FrameMath.lumaGrid(120, 240) { _, _ -> 0x000000 }
    check("lumaGrid black cells", black.all { it == 0 })

    // differs / pageChanged semantics.
    check("differs null-safe", !FrameMath.differs(null, white) && !FrameMath.differs(white, null))
    check("differs identical false", !FrameMath.differs(white, white.copyOf()))
    check("differs opposite true", FrameMath.differs(white, black))
    check("pageChanged opposite true", FrameMath.pageChanged(white, black))
    check("pageChanged identical false", !FrameMath.pageChanged(white, white.copyOf()))

    // isBlack: a fully black sample is black, white is not.
    check("isBlack black frame", FrameMath.isBlack(100, 100) { _, _ -> 0x000000 })
    check("isBlack white frame false", !FrameMath.isBlack(100, 100) { _, _ -> 0xFFFFFF })

    // spot + spotSettled: change that stays changed.
    val before = FrameMath.spot(200, 200, { _, _ -> 0xFFFFFF }, 100, 100)
    val moved = FrameMath.spot(200, 200, { _, _ -> 0x000000 }, 100, 100)
    check("spotSettled stayed-changed true", FrameMath.spotSettled(before, moved, moved.copyOf()))
    check("spotSettled flicker false", !FrameMath.spotSettled(before, moved, before.copyOf()))
    check("spotDiffers empty false", !FrameMath.spotDiffers(before, before.copyOf()))

    // TouchScale round-trip + degenerate extents.
    check("normalizeTouchCoord half", normalizeTouchCoord(50f, 100) == 0.5f)
    check("normalizeTouchCoord bad extent", normalizeTouchCoord(50f, 0) == 0f)
    check("normalizeTouchCoord clamps", normalizeTouchCoord(500f, 100) == 1f)
    check("scaleTouchToDisplay half", scaleTouchToDisplay(0.5f, 101) == 50f)
    check("scaleTouchToDisplay bad extent", scaleTouchToDisplay(0.5f, 1) == 0f)
    val roundTrip = scaleTouchToDisplay(normalizeTouchCoord(33f, 100), 101)
    check("touch round-trip near 33", kotlin.math.abs(roundTrip - 33f) < 1.0f)

    // DisplayFrameGeometry rotation handling (via test-visible width/height).
    val portrait = DisplayFrameGeometry(100, 200, 0)
    check("geometry portrait w/h", portrait.width == 100 && portrait.height == 200)
    val sideways = DisplayFrameGeometry(100, 200, 1)
    check("geometry sideways swaps w/h", sideways.width == 200 && sideways.height == 100)

    // PhoneViewport: long side capped at 2048, dpi free-lunch bounds, bad input rejected.
    val vp = phoneViewport(1080, 2400, 440)
    check("viewport caps long side", vp.height == 2048 && vp.width in 1..1080)
    check("viewport dpi in bounds", vp.dpi in 72..1000)
    check("viewport rejects zero width", runCatching { phoneViewport(0, 2400, 440) }.isFailure)

    println()
    println("passed=$passed failed=$failed")
    if (failed > 0) throw AssertionError("$failed Mika display-math check(s) failed")
}
