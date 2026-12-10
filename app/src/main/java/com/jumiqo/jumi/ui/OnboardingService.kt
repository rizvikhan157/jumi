package com.jumiqo.jumi.ui

// Onboarding Beast - Phone-first, Bangla-first
// First open: Language choose, Hey Jumi permission, Zozo intro

data class OnboardingState(val language: String = "English", val voiceEnabled: Boolean = false, val done: Boolean = false)

object OnboardingService {
    private var state = OnboardingState()
    fun setLanguage(lang: String): OnboardingState {
        state = state.copy(language = lang)
        return state
    }
    fun setVoice(enabled: Boolean): OnboardingState {
        state = state.copy(voiceEnabled = enabled)
        return state
    }
    fun finish(): OnboardingState {
        state = state.copy(done = true)
        return state
    }
    fun get(): OnboardingState = state
    fun welcomeText(): String {
        return if (state.language == "Bangla") "Ami Jumi, sob somoy tomar sathe achi!"
        else "I am Jumi, always here with you!"
    }
}
