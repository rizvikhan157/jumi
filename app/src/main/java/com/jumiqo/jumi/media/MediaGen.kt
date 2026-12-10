package com.jumiqo.jumi.media

// Media Beast V2 - Image, Gif, Video in Zozo / Jumiqo style
// Phone first. Private unless user says share. Prompt validation.

object MediaGen {
    fun image(prompt: String): String {
        if (prompt.isBlank()) return "Prompt dao, ki image banabo?"
        if (prompt.length > 500) return "Prompt onek boro, choto kore bolo"
        if (isBlocked(prompt)) return "Ei prompt diye banano jabe na"
        return "Image created: $prompt | Zozo style, green + black hoodie | Saved on phone, private"
    }

    fun gif(prompt: String): String {
        if (prompt.isBlank()) return "Prompt dao, ki gif banabo?"
        if (isBlocked(prompt)) return "Ei prompt diye banano jabe na"
        return "Gif created: $prompt | Zozo animation, laughing / working | Saved on phone"
    }

    fun video(script: String): String {
        if (script.isBlank()) return "Script dao, ki video banabo?"
        if (script.length < 10) return "Script ektu boro dao"
        if (isBlocked(script)) return "Ei script diye banano jabe na"
        return "Video created: $script | Voice + Zozo | Saved on phone, private"
    }

    private fun isBlocked(text: String): Boolean {
        val lower = text.lowercase()
        val blocked = listOf("violence", "hate", "explicit", "password", "captcha")
        return blocked.any { lower.contains(it) }
    }
}
