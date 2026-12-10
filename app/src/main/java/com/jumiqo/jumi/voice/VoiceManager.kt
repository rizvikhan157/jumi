package com.jumiqo.jumi.voice

// Voice - Hey Jumi wake word, low-power, screen off with foreground service.
// ASR starts only after wake word to save battery.
// Low confidence -> ask clarification in same language.
object VoiceManager {
    fun onWakeWord(): String {
        return "Hey Jumi shunchi, bolo ki korbo?"
    }

    fun speak(text: String): String {
        return "TTS: $text"
    }

    fun normalize(input: String): String {
        return input.trim()
    }
}
