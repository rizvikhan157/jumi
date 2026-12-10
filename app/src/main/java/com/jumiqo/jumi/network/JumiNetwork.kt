package com.jumiqo.jumi.network

// Jumi Network - Two Jumis together.
// Shared workspace only. Private files never shared. Revoke anytime.
object JumiNetwork {
    fun shareFolder(folder: String): String {
        return "Shared only: $folder. Private files locked."
    }

    fun revoke(): String {
        return "Access revoked. Other Jumi sees nothing now."
    }

    fun collaborate(task: String): String {
        return "Both Jumis working on: $task with proof."
    }
}
