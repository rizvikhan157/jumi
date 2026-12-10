package com.jumiqo.jumi.voice

// VoiceEmotion Beast - Humanized voice, pauses, emotion/tone
// Bangla, English, Banglish

object VoiceEmotion {
    fun speak(text: String, mood: String = "happy"): String {
        return "Speaking [$mood] with pause and tone: $text"
    }
    fun pause(): String = "Pause 0.5s for human feel"
}
