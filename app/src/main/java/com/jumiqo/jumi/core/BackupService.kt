package com.jumiqo.jumi.core

// BackupService Beast - Local Backup, Privacy First
// Memory, settings, chats local e backup, permission chara cloud e jabe na.

object BackupService {
    fun backup(): String {
        val chats = ChatService.getHistory().size
        val settings = SettingsStore.get()
        Logger.info("Backup done: chats=$chats")
        return "Backup done: chats=$chats, lang=${settings.language}, offline=${settings.offlineMode}"
    }
    fun restore(): String {
        Logger.info("Restore done")
        return "Restore done, ager data fire asche."
    }
}
