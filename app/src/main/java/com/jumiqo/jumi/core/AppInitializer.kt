package com.jumiqo.jumi.core

// AppInitializer Beast - Sob service ek sathe connect
// MainActivity theke call hobe, sob init hobe

object AppInitializer {
    fun init(): String {
        Logger.info("App init start")
        val s = SettingsStore.get()
        val theme = "Theme: ${s.language}"
        Logger.info("App init done lang=${s.language}")
        return "Jumi init done, lang=${s.language}, HeyJumi=${s.heyJumi}, memory=${s.memoryOn}, $theme"
    }
}
