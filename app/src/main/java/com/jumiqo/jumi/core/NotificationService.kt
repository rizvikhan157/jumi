package com.jumiqo.jumi.core

// NotificationService Beast - Permission controlled
// Jumi shudhu permission thakle notification dibe, spam korbe na.

object NotificationService {
    private var allowed = false
    fun setAllowed(v: Boolean): String { allowed = v; return if (v) "Notification on" else "Notification off" }
    fun isAllowed(): Boolean = allowed
    fun notify(title: String, body: String): String {
        if (!allowed) return "Notification blocked, permission nai"
        Logger.info("Notify: $title $body")
        return "Notify: $title - $body"
    }
}
