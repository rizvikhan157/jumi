package com.jumiqo.jumi.memory

// Memory - Privacy First. Data stays on phone. No training without permission.
object MemoryService {
    private val memories = mutableListOf<String>()

    fun save(text: String) {
        if (text.isNotBlank()) memories.add(text)
    }

    fun recall(): List<String> = memories.toList()

    fun deleteOne(text: String) {
        memories.remove(text)
    }

    fun deleteAll() {
        memories.clear()
    }
}
