package dev.jumi.voice.phonecontrol

/**
 * Pure Kotlin parser & matcher for Mika-style APP.md / SITE.md usage knowledge.
 *
 * Zero external dependencies and zero Android SDK imports so it compiles
 * directly under pinned kotlinc 1.9.24 as well as in the Android app.
 *
 * Safety invariants:
 * - Size-bounded inputs so oversized or malformed files cannot exhaust memory.
 * - Read-only metadata lookup; never executes scripts, links, or commands.
 * - Does NOT bypass JumiPhoneControlPolicy, permission gates, or stop-before-pay.
 */
data class JumiKnowledgeEntry(
    val id: String,
    val kind: Kind,
    val title: String,
    val targets: Set<String>,
    val body: String,
) {
    enum class Kind { APP, SITE }
}

object JumiKnowledgeLoader {
    private const val MAX_CONTENT_CHARS = 64_000
    private const val MAX_TARGETS = 32

    /**
     * Parses an APP.md or SITE.md document with optional `---` YAML-style header.
     * Recognized header keys: `id`, `title`, `package`/`packages`, `domain`/`domains`/`host`.
     * Returns null when content is blank, oversized, or missing target identifiers.
     */
    fun parse(
        kind: JumiKnowledgeEntry.Kind,
        rawContent: String,
        fallbackId: String = "",
    ): JumiKnowledgeEntry? {
        if (rawContent.isBlank() || rawContent.length > MAX_CONTENT_CHARS) return null
        val normalized = rawContent.replace("\r\n", "\n")
        val header = mutableMapOf<String, String>()
        val body: String

        if (normalized.startsWith("---\n")) {
            val end = normalized.indexOf("\n---\n", startIndex = 4)
            if (end < 0) return null
            normalized.substring(4, end).lineSequence().forEach { line ->
                val trimmed = line.trim()
                if (trimmed.isEmpty() || trimmed.startsWith("#")) return@forEach
                val colon = trimmed.indexOf(':')
                if (colon <= 0) return@forEach
                val key = trimmed.substring(0, colon).trim().lowercase()
                val value = trimmed.substring(colon + 1).trim().trim('"', '\'')
                if (key.isNotEmpty() && value.isNotEmpty()) {
                    header[key] = value
                }
            }
            body = normalized.substring(end + 5).trim()
        } else {
            body = normalized.trim()
        }

        val targets = linkedSetOf<String>()
        listOf("package", "packages", "domain", "domains", "host", "hosts").forEach { key ->
            header[key]?.split(',')?.forEach { token ->
                val clean = token.trim().lowercase().removePrefix("www.")
                if (clean.isNotEmpty() && targets.size < MAX_TARGETS) {
                    targets.add(clean)
                }
            }
        }
        val id = (header["id"] ?: fallbackId).trim()
        if (id.isEmpty() || targets.isEmpty() || body.isEmpty()) return null
        val title = (header["title"] ?: id).trim()
        return JumiKnowledgeEntry(
            id = id,
            kind = kind,
            title = title,
            targets = targets,
            body = body,
        )
    }

    /** Finds the first matching APP knowledge entry for an Android package name. */
    fun matchApp(entries: List<JumiKnowledgeEntry>, packageName: String?): JumiKnowledgeEntry? {
        val pkg = packageName?.trim()?.lowercase().orEmpty()
        if (pkg.isEmpty()) return null
        return entries.firstOrNull {
            it.kind == JumiKnowledgeEntry.Kind.APP && pkg in it.targets
        }
    }

    /** Finds the first matching SITE knowledge entry for a host/domain (exact or subdomain). */
    fun matchSite(entries: List<JumiKnowledgeEntry>, host: String?): JumiKnowledgeEntry? {
        val cleanHost = host?.trim()?.lowercase()?.removePrefix("www.").orEmpty()
        if (cleanHost.isEmpty()) return null
        return entries.firstOrNull { entry ->
            entry.kind == JumiKnowledgeEntry.Kind.SITE &&
                entry.targets.any { target -> cleanHost == target || cleanHost.endsWith(".$target") }
        }
    }
}
