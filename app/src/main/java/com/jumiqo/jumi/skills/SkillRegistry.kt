package com.jumiqo.jumi.skills

// Skills Beast V2 - Skills Era
// Skill = manifest + permission + version. Validation before install.
// Skill cannot call tool directly. Skill -> Core -> ToolGate.

data class Skill(val name: String, val version: String, val permission: String, val description: String, val isBanglaFirst: Boolean)

object SkillRegistry {
    private val skills = mutableListOf(
        Skill("reminder", "1.0", "calendar", "Mone koray dibe", true),
        Skill("note", "1.0", "storage", "Note save korbe", true),
        Skill("calculator", "1.0", "none", "Hisab korbe", true),
        Skill("bazar_list", "1.0", "storage", "Bazar list banabe", true),
        Skill("bkash_hisab", "1.0", "storage", "bKash hisab rakhbe", true),
        Skill("hsc_notes", "1.0", "storage", "HSC note dibe", true)
    )

    fun list(): List<Skill> = skills.toList()
    fun listBanglaFirst(): List<Skill> = skills.filter { it.isBanglaFirst }

    fun install(skill: Skill): String {
        if (skill.name.isBlank()) return "Skill name khali"
        if (skill.version.isBlank()) return "Version lagbe"
        if (skills.any { it.name == skill.name }) return "Already installed: " + skill.name
        if (skill.permission !in listOf("none", "storage", "calendar", "network")) {
            return "Permission not allowed: " + skill.permission
        }
        skills.add(skill)
        return "Installed: " + skill.name
    }

    fun uninstall(name: String): Boolean {
        return skills.removeAll { it.name == name }
    }

    fun find(name: String): Skill? {
        return skills.find { it.name == name }
    }
}
