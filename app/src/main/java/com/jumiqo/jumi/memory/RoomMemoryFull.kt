package com.jumiqo.jumi.memory

// RoomMemoryFull Beast - Real Room DB structure, V1 foundation
// Entity + DAO interface, actual Room impl Days 16-55 te connect hobe

data class MemoryEntity(val id: String, val text: String, val lang: String, val time: Long)

object RoomMemoryFull {
    private val db = mutableListOf<MemoryEntity>()
    fun save(id: String, text: String, lang: String = "Bangla"): MemoryEntity {
        val e = MemoryEntity(id, text, lang, System.currentTimeMillis())
        db.add(e)
        return e
    }
    fun getAll(): List<MemoryEntity> = db.toList()
    fun search(q: String): List<MemoryEntity> = db.filter { it.text.contains(q, ignoreCase = true) }
    fun delete(id: String): String { db.removeAll { it.id == id }; return "Delete $id" }
}
