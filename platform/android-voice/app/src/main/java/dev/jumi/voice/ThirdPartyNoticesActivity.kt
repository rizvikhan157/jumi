package dev.jumi.voice

import android.os.Bundle
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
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
 * Slice 7 honesty limit, stated in the bundled text itself: the full
 * license texts of the 22 pinned pip packages ARE bundled now (collected
 * from the exact pinned wheels, SHA-256 verified against PyPI digests;
 * requests' NOTICE included). Platform components (CPython PSF-2.0,
 * Chaquopy plugin, AndroidX/Kotlin, sherpa-onnx) are still shown by
 * identifier only - their full texts are not in this asset yet and must
 * ship before a public release.
 *
 * This is a read-only display screen: no network, no model, no tool calls.
 * It cannot affect the frozen spoken/status/pending_token wire contract.
 */
class ThirdPartyNoticesActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val body = TextView(this).apply {
            textSize = 13f
            setPadding(48, 48, 48, 48)
            setTextIsSelectable(true)
            text = loadNotices()
        }

        setContentView(ScrollView(this).apply { addView(body) })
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
