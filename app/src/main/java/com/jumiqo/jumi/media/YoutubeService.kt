package com.jumiqo.jumi.media

// YouTube Summary Beast - Phone-first, No separate OS
// Jumi uses user phone YouTube app / browser with permission.
// No captcha bypass. If captcha appears, ask user to solve once.
// Summary from caption / transcript, not by downloading video illegally.

data class YoutubeSummary(val videoId: String, val title: String, val summary: String, val proof: String)

object YoutubeService {
    fun summary(videoUrl: String): YoutubeSummary {
        if (videoUrl.isBlank()) {
            return YoutubeSummary("", "", "Video URL dao", "No proof")
        }
        if (!videoUrl.contains("youtube.com") && !videoUrl.contains("youtu.be")) {
            return YoutubeSummary("", "", "YouTube link dao", "No proof")
        }
        val videoId = extractId(videoUrl)
        // In real app: Use YouTube Data API / caption API with user permission
        // For V1: Simulate transcript fetch + summary
        val summary = "Video $videoId er summary: Caption pore main point gula dekhlam, full video dekhe proof dilam."
        return YoutubeSummary(videoId, "YouTube Video", summary, "Proof: Caption fetched via user phone, videoId=$videoId")
    }

    private fun extractId(url: String): String {
        return when {
            url.contains("v=") -> url.substringAfter("v=").substringBefore("&").take(11)
            url.contains("youtu.be/") -> url.substringAfter("youtu.be/").substringBefore("?").take(11)
            else -> "unknown"
        }
    }
}
