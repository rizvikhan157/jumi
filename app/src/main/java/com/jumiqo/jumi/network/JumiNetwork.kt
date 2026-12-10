package com.jumiqo.jumi.network

// Jumi Network Beast V2 - Two Jumis Together
// Shared workspace only. Private never shared. Revoke anytime. Audit log.

data class ShareRecord(val folder: String, val by: String, val time: Long, val permission: String)

object JumiNetwork {
    private val shares = mutableListOf<ShareRecord>()
    private val audit = mutableListOf<String>()

    fun shareFolder(folder: String, permission: String = "view"): String {
        if (folder.isBlank()) return "Folder khali"
        if (permission !in listOf("view", "edit")) return "Permission view ba edit hobe"
        // Never allow private folders
        val blocked = listOf("photos", "chats", "password", "gallery", "private")
        if (blocked.any { folder.lowercase().contains(it) }) {
            audit.add("BLOCKED share attempt: $folder")
            return "Private folder share kora jabe na: $folder"
        }
        shares.add(ShareRecord(folder, "owner", System.currentTimeMillis(), permission))
        audit.add("Shared: $folder permission $permission")
        return "Shared only: $folder permission $permission. Private files locked."
    }

    fun revoke(folder: String = ""): String {
        if (folder.isBlank()) {
            shares.clear()
            audit.add("Revoked all")
            return "Access revoked all. Other Jumi sees nothing now."
        }
        shares.removeAll { it.folder == folder }
        audit.add("Revoked: $folder")
        return "Revoked: $folder"
    }

    fun listShared(): List<ShareRecord> = shares.toList()

    fun collaborate(task: String): String {
        if (shares.isEmpty()) return "Age ekta folder share koro, tarpor collaborate korbo."
        return "Both Jumis working on: $task | Shared folders: " + shares.joinToString { it.folder } + " | Proof will be given"
    }

    fun getAudit(): List<String> = audit.toList()
}
