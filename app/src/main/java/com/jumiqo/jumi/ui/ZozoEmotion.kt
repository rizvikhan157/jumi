package com.jumiqo.jumi.ui

// ZozoEmotion Beast - 5 Emotions, Premium Muse/Grok-like
// happy, thinking, working, cool, sleepy - no cringe design

enum class ZozoMood { HAPPY, THINKING, WORKING, COOL, SLEEPY }

object ZozoEmotion {
    private var mood = ZozoMood.HAPPY
    fun set(m: ZozoMood): ZozoMood { mood = m; return mood }
    fun get(): ZozoMood = mood
    fun forState(state: String): ZozoMood {
        return when (state.lowercase()) {
            "thinking" -> ZozoMood.THINKING
            "working" -> ZozoMood.WORKING
            "cool" -> ZozoMood.COOL
            "sleepy" -> ZozoMood.SLEEPY
            else -> ZozoMood.HAPPY
        }
    }
    fun text(): String {
        return when (mood) {
            ZozoMood.HAPPY -> "Zozo happy, always here with you!"
            ZozoMood.THINKING -> "Zozo vabtesi..."
            ZozoMood.WORKING -> "Zozo kaj kortesi..."
            ZozoMood.COOL -> "Zozo cool mode e."
            ZozoMood.SLEEPY -> "Zozo ghumaitesi, pore kotha hobe."
        }
    }
}
