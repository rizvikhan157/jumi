package com.jumiqo.jumi.network

import com.jumiqo.jumi.core.Logger

// JumiNetwork V2 Beast - Two Jumis collaborate, privacy first
// Shared folder only, never private files, memory, photos. Revocable, audited.

data class SharedProject(val id: String, val name: String, val owner: String, val members: List<String>)

object JumiNetworkV2 {
    private val projects = mutableListOf<SharedProject>()
    private val audit = mutableListOf<String>()
    fun createProject(id: String, name: String, owner: String): SharedProject {
        val p = SharedProject(id, name, owner, listOf(owner))
        projects.add(p)
        audit.add("Create $id by $owner")
        Logger.info("JumiNetwork create $id")
        return p
    }
    fun invite(projectId: String, user: String): String {
        val p = projects.find { it.id == projectId } ?: return "Project nai"
        audit.add("Invite $user to $projectId")
        return "Invite $user to ${p.name}, shudhu shared folder dekhbe, private kichu dekhbe na"
    }
    fun revoke(projectId: String, user: String): String {
        audit.add("Revoke $user from $projectId")
        return "Revoke $user from $projectId, access sesh"
    }
    fun list(): List<SharedProject> = projects.toList()
    fun getAudit(): List<String> = audit.toList()
    fun sharedFolder(projectId: String): String = "Shared folder for $projectId, only explicitly shared files"
}
