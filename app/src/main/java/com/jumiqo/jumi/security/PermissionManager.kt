package com.jumiqo.jumi.security

// PermissionManager Beast - Privacy First, Permission Controlled
// No tool runs without permission. User can revoke anytime.
// Every permission request is logged.

data class PermissionResult(val granted: Boolean, val reason: String)

object PermissionManager {
    private val granted = mutableSetOf<String>()
    private val audit = mutableListOf<String>()

    fun request(permission: String): PermissionResult {
        if (permission.isBlank()) return PermissionResult(false, "Permission khali")
        val allowed = listOf("MIC", "STORAGE", "CALENDAR", "NETWORK")
        if (permission !in allowed) {
            audit.add("DENIED unknown permission: $permission")
            return PermissionResult(false, "Unknown permission: $permission")
        }
        granted.add(permission)
        audit.add("GRANTED: $permission")
        return PermissionResult(true, "Granted: $permission")
    }

    fun revoke(permission: String): Boolean {
        val removed = granted.remove(permission)
        if (removed) audit.add("REVOKED: $permission")
        return removed
    }

    fun has(permission: String): Boolean = granted.contains(permission)

    fun listGranted(): List<String> = granted.toList()
    fun getAudit(): List<String> = audit.toList()
}
