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
 * its verified license identifier.
 *
 * Honesty limit, stated on the screen itself via the bundled text and the
 * fallback below: this screen shows license identifiers, NOT the full
 * per-package license texts. Because 21 of the 22 Chaquopy pip entries are
 * unpinned, the exact bundled wheels' LICENSE/NOTICE files could not be
 * verifiably collected for this slice, so nothing here claims they are
 * bundled. Shipping full texts remains open work before a public release.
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
