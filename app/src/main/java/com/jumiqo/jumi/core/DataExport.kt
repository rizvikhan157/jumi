package com.jumiqo.jumi.core

// DataExport Beast - Privacy First
// User can export or delete own data. No private data leaves phone without permission.

object DataExport {
    fun export(): String {
        val chats = ChatService.getHistory().size
        val logs = Logger.getAll().size
        return "Export: chats=$chats, logs=$logs, settings=${SettingsStore.get()}"
    }
    fun deleteAll(): String {
        ChatService.clear()
        Logger.clear()
        return "Sob data delete hoise, memory clear."
    }
}
