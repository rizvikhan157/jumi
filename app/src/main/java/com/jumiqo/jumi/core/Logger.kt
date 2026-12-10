package com.jumiqo.jumi.core

// Logger Beast - Central Audit Log, Privacy First
// Every tool call, every permission, every error is logged with redaction.

object Logger {
    private val logs = mutableListOf<String>()
    private const val MAX = 200

    fun info(msg: String) { add("INFO", msg) }
    fun warn(msg: String) { add("WARN", msg) }
    fun error(msg: String) { add("ERROR", msg) }
    fun tool(toolId: String, status: String) { add("TOOL", "$toolId -> $status") }

    private fun add(level: String, msg: String) {
        val clean = redact(msg)
        val entry = "${System.currentTimeMillis()} [$level] $clean"
        logs.add(entry)
        if (logs.size > MAX) logs.removeAt(0)
    }

    private fun redact(text: String): String {
        var t = text
        val secrets = listOf("password", "otp", "pin", "token")
        for (s in secrets) {
            if (t.lowercase().contains(s)) {
                t = t.replace(Regex("(?i)$s[^,]*"), "$s=[REDACTED]")
            }
        }
        return t
    }

    fun getAll(): List<String> = logs.toList()
    fun clear() { logs.clear() }
}
