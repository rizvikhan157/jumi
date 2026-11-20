package dev.jumi.voice

/**
 * Standalone unit tests for [BanglishNormalizer].
 *
 * Deliberately dependency-free (no JUnit, no Android) so the exact same file can
 * be compiled and executed by `kotlinc` in CI *and* by the Gradle `test` task.
 * `main()` exits non-zero on the first failure, so a broken normaliser fails the
 * build rather than printing a warning nobody reads.
 *
 * Run:
 *     kotlinc BanglishNormalizer.kt BanglishNormalizerTest.kt -include-runtime -d t.jar
 *     java -jar t.jar
 */
object BanglishNormalizerTest {

    private var passed = 0
    private var failed = 0
    private val failures = mutableListOf<String>()

    private fun check(name: String, actual: Any?, expected: Any?) {
        if (actual == expected) {
            passed++
        } else {
            failed++
            failures += "$name\n     expected: $expected\n     actual:   $actual"
        }
    }

    // --- Bangla: native words must never be rewritten ---------------------

    private fun testNativeBanglaUntouched() {
        val cases = listOf(
            "আমি ভালো আছি",
            "আজ আবহাওয়া কেমন",
            "তুমি কেমন আছো",
            "আমার নাম রিজভী",
            "এটা কী",
        )
        for (c in cases) {
            check("native untouched: $c", BanglishNormalizer.normalize(c), c)
        }
    }

    private fun testBanglaLoanwordsMapped() {
        check("শপিং", BanglishNormalizer.normalize("শপিং"), "shopping")
        check("মিল্ক", BanglishNormalizer.normalize("মিল্ক"), "milk")
        check("রিমাইন্ডার", BanglishNormalizer.normalize("রিমাইন্ডার"), "reminder")
        check("নোটগুলো", BanglishNormalizer.normalize("নোটগুলো"), "notes")
        check("অ্যাপ", BanglishNormalizer.normalize("অ্যাপ"), "app")
    }

    private fun testBanglaMixedSentence() {
        check(
            "mixed bn",
            BanglishNormalizer.normalize("আমার শপিং লিস্টে মিল্ক আর ব্রেড যোগ করো"),
            "আমার shopping list milk আর bread plus করো",
        )
    }

    // --- English: must be a no-op ----------------------------------------

    private fun testEnglishUntouched() {
        val cases = listOf(
            "Calculate two plus three",
            "List my notes",
            "Create a note titled shopping with content milk",
            "Set a reminder for tomorrow",
            "What is the weather today",
        )
        for (c in cases) {
            check("english untouched: $c", BanglishNormalizer.normalize(c), c)
        }
    }

    private fun testEnglishPunctuationPreserved() {
        check("punct", BanglishNormalizer.normalize("List my notes."), "List my notes.")
        check("punct2", BanglishNormalizer.normalize("Hello, world!"), "Hello, world!")
    }

    // --- Mixed Bangla-English --------------------------------------------

    private fun testMixedScriptSentence() {
        check(
            "mixed script",
            BanglishNormalizer.normalize("আমার shopping list এ milk যোগ করো"),
            "আমার shopping list এ milk plus করো",
        )
    }

    private fun testMixedWithBanglaScriptLoanword() {
        check(
            "mixed loanword",
            BanglishNormalizer.normalize("আমার শপিং list এ milk যোগ করো"),
            "আমার shopping list এ milk plus করো",
        )
    }

    // --- Edge cases -------------------------------------------------------

    private fun testEmptyAndWhitespace() {
        check("empty", BanglishNormalizer.normalize(""), "")
        check("space", BanglishNormalizer.normalize(" "), "")
        check("spaces", BanglishNormalizer.normalize("   "), "")
        check("collapse", BanglishNormalizer.normalize("  a   b  "), "a b")
    }

    private fun testUnknownBanglaPassesThrough() {
        val unknown = "গাছপালা"
        check("unknown passthrough", BanglishNormalizer.normalize(unknown), unknown)
    }

    private fun testPunctuationAttachedToLoanword() {
        check("danda", BanglishNormalizer.normalize("শপিং।"), "shopping।")
        check("comma", BanglishNormalizer.normalize("শপিং,"), "shopping,")
    }

    private fun testDigitsAndSymbolsUntouched() {
        check("digits", BanglishNormalizer.normalize("2 + 3"), "2 + 3")
        check("symbols", BanglishNormalizer.normalize("a@b.com"), "a@b.com")
    }

    // --- Contract: the original is never mutated --------------------------

    private fun testOriginalPreserved() {
        val original = "আমার শপিং লিস্টে মিল্ক যোগ করো"
        val t = BanglishNormalizer.of(original)
        check("raw preserved", t.raw, original)
        check("normalized differs", t.normalized, "আমার shopping list milk plus করো")
        check("changed flag", t.changed, true)

        val en = BanglishNormalizer.of("List my notes")
        check("en raw", en.raw, "List my notes")
        check("en unchanged", en.changed, false)
    }

    private fun testIdempotent() {
        val once = BanglishNormalizer.normalize("আমার শপিং লিস্টে মিল্ক যোগ করো")
        val twice = BanglishNormalizer.normalize(once)
        check("idempotent", twice, once)
    }

    // --- Coverage reporting ----------------------------------------------

    private fun testCoverage() {
        val c = BanglishNormalizer.coverage("আমার শপিং লিস্টে মিল্ক যোগ করো")
        check("coverage mapped", c.mapped, 4)
        check("coverage total", c.total, 6)
    }

    private fun testCoverageNoBangla() {
        val c = BanglishNormalizer.coverage("List my notes")
        check("coverage none", c.total, 0)
        check("coverage ratio", c.ratio, 1.0)
    }

    // --- Lexicon integrity ------------------------------------------------

    private fun testLexiconHasNoLatinValues() {
        val bad = BanglishNormalizer.LOANWORDS.filterValues { v ->
            v.any { it.code in 0x0980..0x09FF }
        }
        check("no bangla values", bad.keys.toList(), emptyList<String>())
    }

    private fun testLexiconKeysAreBangla() {
        val bad = BanglishNormalizer.LOANWORDS.keys.filter { k ->
            k.none { it.code in 0x0980..0x09FF }
        }
        check("all keys bangla", bad, emptyList<String>())
    }

    // --- dev30: the three words the founder named -------------------------

    private fun testNamedGapWords() {
        check(
            "রিমেন্ডার",
            BanglishNormalizer.normalize("আমাকে একটা রিমেন্ডার সেট করো"),
            "আমাকে একটা reminder set করো",
        )
        check(
            "নোটসগুলো",
            BanglishNormalizer.normalize("আমার নোটসগুলো দেখাও"),
            "আমার notes দেখাও",
        )
        check(
            "ইমেইলটা",
            BanglishNormalizer.normalize("ইমেইলটা চেক করো"),
            "email check করো",
        )
        check(
            "ই মেইলটা split",
            BanglishNormalizer.normalize("ই মেইলটা চেক করো"),
            "ই mail check করো",
        )
    }

    private fun testNamedGapWordsDoNotBreakNative() {
        check(
            "native untouched after gaps",
            BanglishNormalizer.normalize("আজ আবহাওয়া খুব ভালো"),
            "আজ আবহাওয়া খুব ভালো",
        )
        check(
            "নোট still maps",
            BanglishNormalizer.normalize("আমার নোট দেখাও"),
            "আমার note দেখাও",
        )
    }

    private fun testMixedSentenceFull() {
        check(
            "mixed full",
            BanglishNormalizer.normalize("আমার shopping list এ milk আর bread যোগ করো"),
            "আমার shopping list এ milk আর bread plus করো",
        )
    }

    // --- runner -----------------------------------------------------------

    fun run(): Int {
        testNativeBanglaUntouched()
        testBanglaLoanwordsMapped()
        testBanglaMixedSentence()
        testEnglishUntouched()
        testEnglishPunctuationPreserved()
        testMixedScriptSentence()
        testMixedWithBanglaScriptLoanword()
        testEmptyAndWhitespace()
        testUnknownBanglaPassesThrough()
        testPunctuationAttachedToLoanword()
        testDigitsAndSymbolsUntouched()
        testOriginalPreserved()
        testIdempotent()
        testCoverage()
        testCoverageNoBangla()
        testLexiconHasNoLatinValues()
        testLexiconKeysAreBangla()
        testNamedGapWords()
        testNamedGapWordsDoNotBreakNative()
        testMixedSentenceFull()

        println("BanglishNormalizerTest: $passed passed, $failed failed")
        if (failed > 0) {
            println()
            failures.forEach { println("  FAIL $it") }
            return 1
        }
        return 0
    }
}

fun main() {
    val code = BanglishNormalizerTest.run()
    if (code != 0) kotlin.system.exitProcess(code)
}
