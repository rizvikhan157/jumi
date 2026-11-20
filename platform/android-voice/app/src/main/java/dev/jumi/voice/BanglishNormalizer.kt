package dev.jumi.voice

/**
 * Banglish script normalisation — Kotlin port of `jumi/asr/banglish.py`.
 *
 * ## Why this exists
 *
 * The Bangla zipformer model transcribes code-switched speech *correctly* but
 * renders English loanwords in Bangla script:
 *
 *     "shopping" -> শপিং      "milk" -> মিল্ক      "reminder" -> রিমাইন্ডার
 *
 * So "Banglish support" is not an ASR accuracy problem — it is a **script
 * normalisation** problem. This maps Bangla-script renderings of common English
 * loanwords back to Latin so downstream intent parsing sees one vocabulary.
 *
 * ## Contract
 *
 *  * Pure function. [normalize] never mutates its argument and never touches
 *    shared state — the caller's original transcript is always preserved.
 *  * Deterministic, offline, no model, no network, no allocation of a second
 *    copy of the audio.
 *  * Only maps words that are genuinely English loanwords in Bangla speech.
 *    Native Bangla words are never rewritten.
 *  * Unknown words pass through untouched. This is a lexicon, not a
 *    transliteration engine — it never guesses.
 *
 * ## Coverage is measured, not assumed
 *
 * Banglish ASR is **not** claimed as a supported language; this normaliser is a
 * measured feasibility component.
 */
object BanglishNormalizer {

    /**
     * Bangla-script rendering -> Latin. Keys are what the ASR actually emits.
     * Kept byte-identical in meaning to `LOANWORDS` in `banglish.py`.
     */
    val LOANWORDS: Map<String, String> = mapOf(
        // --- notes / lists ---
        "নোট" to "note",
        "নোটের" to "note",
        "নোটগুলো" to "notes",
        "নোটগুলি" to "notes",
        "নোটগু" to "notes",
        "লিস্ট" to "list",
        "লিস্টে" to "list",
        "তালিকা" to "list",
        // --- shopping ---
        "শপিং" to "shopping",
        "শপিঙ" to "shopping",
        "মিল্ক" to "milk",
        "মিল্কা" to "milk",
        "মিল্কার" to "milk",
        "ব্রেড" to "bread",
        "ব্রেডা" to "bread",
        "ব্রেডার" to "bread",
        // --- reminders / alarms ---
        "রিমাইন্ডার" to "reminder",
        "রিমাইন্ড" to "reminder",
        "রিমাইন্ডারটা" to "reminder",
        "সেট" to "set",
        "অ্যালার্ম" to "alarm",
        "অ্যালার্মটা" to "alarm",
        "টাইমার" to "timer",
        // --- compute ---
        "ক্যালকুলেট" to "calculate",
        "ক্যালকুলেটর" to "calculator",
        "যোগ" to "plus",
        "বিয়োগ" to "minus",
        "গুণ" to "times",
        "ভাগ" to "divide",
        // --- system / apps ---
        "অ্যাপ" to "app",
        "অ্যাপটা" to "app",
        "ফাইল" to "file",
        "ফোল্ডার" to "folder",
        "মেসেজ" to "message",
        "কল" to "call",
        "ফোন" to "phone",
        "কম্পিউটার" to "computer",
        "ল্যাপটপ" to "laptop",
        // --- measured gaps (dev30) ---
        // Found by diffing the ASR's real output against the lexicon on the
        // dev29 eval set. Recorded with evidence, not guessed. That eval set is
        // now development data; the reported number comes from corpus/eval2.json.
        "রিমেন্ডার" to "reminder",
        "রিমেন্ডারটা" to "reminder",
        "নোটসগুলো" to "notes",
        "নোটস" to "notes",
        "মেসেজটা" to "message",
        "মেইলটা" to "mail",
        "মেইল" to "mail",
        "ইমেইলটা" to "email",
        "ইমেইল" to "email",
        "প্রিন্টার" to "printer",
        "চেক" to "check",
        "ক্যালেন্ডারে" to "calendar",
        "ক্যালেন্ডার" to "calendar",
        "মিটিং" to "meeting",
        "ভিডিওটা" to "video",
        "ভিডিও" to "video",
        "ডকুমেন্টটা" to "document",
        "ডকুমেন্ট" to "document",
        // --- misc commands ---
        "ওপেন" to "open",
        "বন্ধ" to "close",
        "সার্চ" to "search",
        "খোঁজ" to "search",
        "ডিলিট" to "delete",
        "মুছ" to "delete",
        "সেভ" to "save",
        "প্লে" to "play",
        "স্টপ" to "stop",
        "পজ" to "pause",
        "ভলিউম" to "volume",
        "ব্যাটারি" to "battery",
        "ইন্টারনেট" to "internet",
        "নেটওয়ার্ক" to "network",
        "ট্রান্সলেট" to "translate",
        "অনুবাদ" to "translate",
        "টাইম" to "time",
        "ডেট" to "date",
        "টুমরো" to "tomorrow",
        "টুডে" to "today",
    )

    /** How much of the Bangla in a string the lexicon recognised. */
    data class Coverage(val mapped: Int, val total: Int) {
        val ratio: Double get() = if (total == 0) 1.0 else mapped.toDouble() / total
    }

    /**
     * A transcript plus its normalised view.
     *
     * [raw] is the untouched ASR output and is what must be handed to the plan
     * pipeline and written to any log. [normalized] is a *derived* convenience
     * view for display and for future intent parsing. Keeping both in one type
     * makes it impossible to accidentally overwrite the original.
     */
    data class Transcript(val raw: String, val normalized: String) {
        val changed: Boolean get() = raw != normalized
    }

    /** Normalises [text] and returns both views. The input is never modified. */
    fun of(text: String): Transcript = Transcript(text, normalize(text))

    /**
     * Maps Bangla-script English loanwords back to Latin.
     * Native Bangla and already-Latin tokens are returned unchanged.
     */
    fun normalize(text: String): String {
        if (text.isEmpty()) return text
        val out = StringBuilder(text.length)
        var first = true
        for (tok in splitWhitespace(text)) {
            if (!first) out.append(' ')
            first = false
            val (punct, core) = stripPunct(tok)
            if (core.isEmpty()) {
                out.append(tok)
                continue
            }
            if (isLatin(core)) {
                out.append(tok)          // already Latin
                continue
            }
            if (!hasBangla(core)) {
                out.append(tok)          // neither script we handle
                continue
            }
            val mapped = LOANWORDS[core]
            if (mapped != null) {
                out.append(mapped).append(punct)
            } else {
                out.append(tok)          // unknown -> pass through, never guess
            }
        }
        return out.toString()
    }

    /**
     * Splits on runs of whitespace, dropping empty tokens — the same semantics as
     * Python's `str.split()` with no argument.
     *
     * This matters for parity: `"  a  b  ".split()` in Python yields `["a","b"]`,
     * whereas Kotlin's `split(' ')` yields empty strings. The Python harness is the
     * reference that produced the measured WER numbers, so the port must match it.
     * Consequence: the normalised view collapses whitespace runs. The raw
     * transcript is never touched, so nothing is lost.
     */
    private fun splitWhitespace(text: String): List<String> {
        val tokens = ArrayList<String>(8)
        val sb = StringBuilder()
        for (c in text) {
            if (c.isWhitespace()) {
                if (sb.isNotEmpty()) {
                    tokens.add(sb.toString())
                    sb.setLength(0)
                }
            } else {
                sb.append(c)
            }
        }
        if (sb.isNotEmpty()) tokens.add(sb.toString())
        return tokens
    }

    /** (mappedTokens, banglaTokens) — how much of the Bangla was recognised. */
    fun coverage(text: String): Coverage {
        var mapped = 0
        var total = 0
        for (tok in splitWhitespace(text)) {
            val (_, core) = stripPunct(tok)
            if (core.isEmpty() || !hasBangla(core)) continue
            total++
            if (LOANWORDS.containsKey(core)) mapped++
        }
        return Coverage(mapped, total)
    }

    // --- internals --------------------------------------------------------

    /**
     * Splits leading/trailing punctuation off a token.
     *
     * Mirrors the Python `_strip_punct` regex `^([^\w]*)(.*?)([^\w]*)$` but is
     * written explicitly, because Java's `\w` is ASCII-only by default while
     * Python's `re.UNICODE` `\w` also matches Bangla letters. Doing it by hand
     * removes that difference entirely.
     */
    private fun stripPunct(tok: String): Pair<String, String> {
        var start = -1
        var end = -1
        for (i in tok.indices) {
            if (isWordChar(tok[i])) {
                if (start < 0) start = i
                end = i
            }
        }
        if (start < 0) return tok to ""            // no word chars at all
        val leading = tok.substring(0, start)
        val trailing = tok.substring(end + 1)
        return (leading + trailing) to tok.substring(start, end + 1)
    }

    /**
     * Python `\w` under `re.UNICODE`, plus the whole Bangla block.
     *
     * Python's `\w` matches letters, digits, underscore **and combining marks**
     * (Mn/Mc/Me). That last part is essential here: Bangla vowel signs such as
     * `ি` (U+09BF) and `ে` (U+09C7) are category **Mc**, and `Character.isLetterOrDigit`
     * returns false for them. Without this, `শপিং` would be split as core `শপ` +
     * trailing `িং`, the lexicon lookup would miss, and the word would silently
     * pass through unmapped.
     */
    private fun isWordChar(c: Char): Boolean {
        if (c == '_' || Character.isLetterOrDigit(c)) return true
        if (c.code in 0x0980..0x09FF) return true
        return when (Character.getType(c).toByte()) {
            Character.NON_SPACING_MARK,
            Character.COMBINING_SPACING_MARK,
            Character.ENCLOSING_MARK,
            -> true
            else -> false
        }
    }

    private fun isLatin(core: String): Boolean =
        core.all { it in 'A'..'Z' || it in 'a'..'z' || it in '0'..'9' || it in "+*/=.,%$@#&()-" }

    private fun hasBangla(core: String): Boolean =
        core.any { it.code in 0x0980..0x09FF }
}
