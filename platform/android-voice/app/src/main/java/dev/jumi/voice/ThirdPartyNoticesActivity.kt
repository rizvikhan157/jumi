package dev.jumi.voice

import android.os.Bundle
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import java.io.IOException

/**
 * Slice 5: the long-open in-app third-party notices screen (see
 * docs/DEPENDENCY_LICENSE_INVENTORY.md §5 in the repo).
 *
 * It shows the bundled copy of the repository's THIRD_PARTY_NOTICES.md
 * (assets/third_party_notices.md, kept byte-identical to the repo-root file
 * by test_beast_slice5.py). That document names every bundled component and
 * its verified license identifier, and its appendix (slice 7) reproduces
 * the full license text(s) of each of the 22 pinned pip packages exactly
 * as shipped in its pinned wheel's dist-info.
 *
 * Slice 9 honesty state, stated in the bundled text itself: the full
 * license texts of the 22 pinned pip packages ARE bundled (slice 7,
 * from the exact pinned wheels, SHA-256 verified against PyPI digests;
 * requests NOTICE included), and the full license texts of the four platform components (CPython 3.11.10 PSF-2.0, Chaquopy plugin 16.0.0 MIT, the AndroidX/Kotlin Apache-2.0 group, sherpa-onnx 1.12.14 Apache-2.0) are bundled in Appendix 2 (slice 8). Slice 9 (Appendix 3) also bundles the Bangla ASR (CC BY-SA 4.0) and KWS zh-en (Apache-2.0) model-asset license texts; the English whisper-small.en asset has no license stated at its exact download source and is an unverified exception that must not ship in a public APK until resolved (limit 4 of the bundled text).
 * Slice 11 (2026-12-14) enforced that gate in the build: the English
 * whisper asset is excluded from all CI APK builds by
 * `scripts/fetch_deps.sh`, so no CI APK ships it until a verifiable
 * license or an own licensed conversion exists.
 *
 * This is a read-only display screen: no network, no model, no tool calls.
 * It cannot affect the frozen spoken/status/pending_token wire contract.
 */
class ThirdPartyNoticesActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val body = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
            setPadding(48, 48, 48, 48)
            setTextIsSelectable(true)
            // Slice 65: show the frame immediately; the bundled
            // notices text loads off the UI thread below.
            text = getString(R.string.third_party_notices_loading)
        }

        val scroll = ScrollView(this).apply { addView(body) }
        TouchFeel.configureScroll(scroll)
        setContentView(scroll)

        Thread {
            val loaded = loadNotices()
            runOnUiThread { body.text = loaded }
        }.start()
    }

    private fun loadNotices(): String {
        return try {
            assets.open(ASSET_NAME).bufferedReader(Charsets.UTF_8).use { it.readText() }
        } catch (e: IOException) {
            // Honest fallback: never pretend the notices were shown.
            getString(R.string.third_party_notices_missing)
        }
    }

    companion object {
        const val ASSET_NAME = "third_party_notices.md"
    }
}
