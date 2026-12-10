package com.jumiqo.jumi.network

// NetworkAudit Beast - Jumi Network er sob action log hobe

object NetworkAudit {
    private val logs = mutableListOf<String>()
    fun add(action: String) { logs.add("${System.currentTimeMillis()} $action") }
    fun get(): List<String> = logs.toList()
    fun clear() { logs.clear() }
}
