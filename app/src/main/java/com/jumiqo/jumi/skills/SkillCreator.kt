package com.jumiqo.jumi.skills

import com.jumiqo.jumi.core.Logger

// SkillCreator Beast - New Skill via skill.json
// Skill = versioned permissioned package, easy to create.

data class NewSkill(val id: String, val name: String, val lang: String, val permissions: List<String>)

object SkillCreator {
    fun create(id: String, name: String, lang: String = "Bangla"): NewSkill {
        val perms = listOf("memory.read", "tool.use")
        Logger.info("Skill created: $id $name")
        return NewSkill(id, name, lang, perms)
    }
    fun template(): String {
        return "{ \"id\": \"my_skill\", \"name\": \"My Skill\", \"lang\": \"Bangla\" }"
    }
}
