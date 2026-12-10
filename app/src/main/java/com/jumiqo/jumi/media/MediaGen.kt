package com.jumiqo.jumi.media

// Media - Image, Gif, Video in Zozo / Jumiqo style.
// Phone first, private unless user says share.
object MediaGen {
    fun image(prompt: String): String {
        return "Image created: $prompt | Zozo style | Saved on phone"
    }

    fun gif(prompt: String): String {
        return "Gif created: $prompt | Zozo animation | Saved on phone"
    }

    fun video(script: String): String {
        return "Video created: $script | Voice + Zozo | Saved on phone"
    }
}
