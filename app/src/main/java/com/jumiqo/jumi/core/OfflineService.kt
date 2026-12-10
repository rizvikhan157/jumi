package com.jumiqo.jumi.core

// OfflineService Beast - Net na thakleo Jumi kaj korbe
// Local memory, local skills, task queue. Net asle sync.

object OfflineService {
    private val queue = mutableListOf<String>()
    private var offline = false
    fun setOffline(v: Boolean): String { offline = v; return if (v) "Offline mode on" else "Online mode on" }
    fun isOffline(): Boolean = offline
    fun addToQueue(task: String): String { queue.add(task); return "Queue e add hoise: $task" }
    fun getQueue(): List<String> = queue.toList()
    fun clearQueue(): String { queue.clear(); return "Queue clear" }
}
