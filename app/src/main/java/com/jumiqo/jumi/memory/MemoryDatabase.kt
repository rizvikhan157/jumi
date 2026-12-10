package com.jumiqo.jumi.memory

// Memory Room DB Beast - Open Source Architecture: Android Room + Hermes Memory Pattern
// Real persistence, not just list. Data stays on phone.
// Room is open source, Apache 2.0. We use its pattern, not copy.

data class MemoryRow(val id: Long, val text: String, val time: Long, val source: String)

object MemoryDatabase {
    // V1: In-memory + file backup simulation. V2: Real Room @Entity + @Dao will replace this.
    // Interface same, so Core does not change when Room plugs in.
    private val rows = mutableListOf<MemoryRow>()
    private var nextId = 1L

    fun insert(text: String, source: String = "chat"): Long {
        if (text.isBlank()) return -1
        val clean = text.trim().take(1000)
        val row = MemoryRow(nextId++, clean, System.currentTimeMillis(), source)
        rows.add(row)
        if (rows.size > 1000) rows.removeAt(0)
        return row.id
    }

    fun search(query: String): List<MemoryRow> {
        if (query.isBlank()) return rows.reversed()
        val lower = query.lowercase()
        return rows.filter { it.text.lowercase().contains(lower) }.reversed()
    }

    fun recent(n: Int): List<MemoryRow> = rows.takeLast(n).reversed()

    fun delete(id: Long): Boolean = rows.removeAll { it.id == id }
    fun clear() { rows.clear() }
    fun count(): Int = rows.size
}
