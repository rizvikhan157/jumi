package com.jumiqo.jumi.memory

// Memory Beast V2 - Privacy First, Full Engineering
// Short-term + Long-term, Search, Delete, No training without permission
// No secret save. Redaction before save.

data class MemoryEntry(val id: Long, val text: String, val time: Long, val source: String)

object MemoryService {
    private val memories = mutableListOf<MemoryEntry>()
    private var nextId = 1L
    private var enabled = true

    fun setEnabled(value: Boolean) { enabled = value }
    fun isEnabled(): Boolean = enabled

    fun save(text: String, source: String = "chat"): Long {
        if (!enabled) return -1
        val clean = redact(text.trim())
        if (clean.isBlank()) return -1
        if (clean.length > 1000) return -1
        val entry = MemoryEntry(nextId++, clean, System.currentTimeMillis(), source)
        memories.add(entry)
        if (memories.size > 500) memories.removeAt(0)
        return entry.id
    }

    fun recall(query: String = ""): List<MemoryEntry> {
        if (!enabled) return emptyList()
        if (query.isBlank()) return memories.toList().reversed()
        val lower = query.lowercase()
        return memories.filter { it.text.lowercase().contains(lower) }.reversed()
    }

    fun recallRecent(n: Int): List<MemoryEntry> {
        return memories.takeLast(n).reversed()
    }

    fun deleteOne(id: Long): Boolean {
        return memories.removeAll { it.id == id }
    }

    fun deleteAll() { memories.clear() }

    fun count(): Int = memories.size

    private fun redact(text: String): String {
        var t = text
        val patterns = listOf("password", "otp", "pin", "token", "bkash pin")
        for (p in patterns) {
            if (t.lowercase().contains(p)) {
                t = t.replace(Regex("(?i)$p[^,]*"), "$p=[REDACTED]")
            }
        }
        return t
    }
}
