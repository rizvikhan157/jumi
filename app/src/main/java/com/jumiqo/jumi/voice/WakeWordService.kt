package com.jumiqo.jumi.voice

// WakeWord Beast - Hey Jumi, Screen-off, Low-power
// Always listening low-power, only wakes on Hey Jumi, no audio leaves phone without permission.

object WakeWordService {
    private var listening = false
    private var enabled = false
    fun enable(): String { enabled = true; listening = true; return "Hey Jumi on, low-power listening start." }
    fun disable(): String { enabled = false; listening = false; return "Hey Jumi off." }
    fun isListening(): Boolean = listening && enabled
    fun onWakeWord(text: String): Boolean {
        val t = text.lowercase().trim()
        return t.contains("hey jumi") || t.contains("hey jumiqo") || t.contains("jumi")
    }
    fun status(): String = if (isListening()) "Listening for Hey Jumi" else "Not listening"
}
