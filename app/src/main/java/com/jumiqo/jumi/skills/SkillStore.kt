package com.jumiqo.jumi.skills

import com.jumiqo.jumi.core.Logger

// SkillStore Beast - Later Skill Store, V1 local list
// Bangla-first skills first

object SkillStore {
    private val store = mutableListOf("bkash_hisab", "bazar_list", "hsc_notes")
    fun list(): List<String> = store.toList()
    fun add(id: String): List<String> { store.add(id); Logger.info("SkillStore add $id"); return store.toList() }
    fun has(id: String): Boolean = store.contains(id)
}
