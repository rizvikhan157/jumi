package com.jumiqo.jumi.skills

// Skills Era - Skill = skill.json manifest idea, implemented as typed Skill.
// Skill cannot call tool directly. Skill -> Core -> ToolGate.
data class Skill(val name: String, val version: String, val permission: String)

object SkillRegistry {
    private val skills = mutableListOf(
        Skill("reminder", "1.0", "calendar"),
        Skill("note", "1.0", "storage"),
        Skill("calculator", "1.0", "none"),
        Skill("bazar_list", "1.0", "storage"),
        Skill("bkash_hisab", "1.0", "storage")
    )

    fun list(): List<Skill> = skills.toList()

    fun install(skill: Skill): Boolean {
        if (skills.any { it.name == skill.name }) return false
        skills.add(skill)
        return true
    }
}
