package com.jumiqo.jumi.voice

// Voice Beast V2 - Hey Jumi, Low-power, Screen Off, Humanized
// Wake word only listens for Hey Jumi. Full ASR after wake word.
// Bangla, English, Banglish normalizer. Low confidence -> ask again.

data class VoiceResult(val text: String, val confidence: Float, val language: String)

object VoiceManager {
    private var listening = false
    private var wakeWordEnabled = true

    fun setWakeWordEnabled(v: Boolean) { wakeWordEnabled = v }
    fun isListening(): Boolean = listening

    fun onWakeWord(heard: String): String {
        if (!wakeWordEnabled) return ""
        val lower = heard.lowercase().trim()
        if (lower.contains("hey jumi") || lower.contains("hey jumiqo") || lower.contains("jumi")) {
            listening = true
            return "Hey Jumi shunchi, bolo ki korbo?"
        }
        return ""
    }

    fun stopListening() { listening = false }

    fun normalize(input: String): VoiceResult {
        val clean = input.trim()
        if (clean.isEmpty()) return VoiceResult("", 0f, "unknown")
        val hasBangla = clean.any { it.code in 0x0980..0x09FF }
        val lang = when {
            hasBangla -> "bangla"
            clean.lowercase().contains("dao") || clean.lowercase().contains("koro") -> "banglish"
            else -> "english"
        }
        // Simple confidence: longer clear input = higher
        val conf = when {
            clean.length > 20 -> 0.95f
            clean.length > 10 -> 0.85f
            clean.length > 3 -> 0.70f
            else -> 0.40f
        }
        return VoiceResult(clean, conf, lang)
    }

    fun speak(text: String, emotion: String = "normal"): String {
        val pause = when (emotion) {
            "happy" -> " [happy tone, small pause] "
            "thinking" -> " [thinking pause] "
            else -> " [pause] "
        }
        return "TTS$pause$text"
    }

    fun needClarification(result: VoiceResult): Boolean {
        return result.confidence < 0.60f
    }
}
