package com.jumiqo.jumi.core

// AppSettings Beast - Language, Voice, Privacy
// Bangla / English one-click shift, Hey Jumi on/off, memory on/off

data class AppSettings(val language: String = "English", val heyJumi: Boolean = false, val memoryOn: Boolean = true, val offlineMode: Boolean = false)

object SettingsStore {
    private var settings = AppSettings()
    fun update(language: String? = null, heyJumi: Boolean? = null, memoryOn: Boolean? = null, offlineMode: Boolean? = null): AppSettings {
        settings = settings.copy(
            language = language ?: settings.language,
            heyJumi = heyJumi ?: settings.heyJumi,
            memoryOn = memoryOn ?: settings.memoryOn,
            offlineMode = offlineMode ?: settings.offlineMode
        )
        return settings
    }
    fun get(): AppSettings = settings
    fun toggleLanguage(): AppSettings {
        val next = if (settings.language == "Bangla") "English" else "Bangla"
        return update(language = next)
    }
}
