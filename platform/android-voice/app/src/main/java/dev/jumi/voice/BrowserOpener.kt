package dev.jumi.voice

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Log

/**
 * Slice 105: host opener behind the gated browser_open_url tool.
 *
 * Python validates the URL first (https only, no credentials,
 * no private/local hosts); this opener only hands a validated
 * link to the system browser. It fetches nothing itself and
 * never runs page content.
 */
class AndroidHttpsOpener(private val appContext: Context) {

    fun open(url: String): Boolean {
        if (!url.startsWith("https://")) return false
        return try {
            val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            appContext.startActivity(intent)
            true
        } catch (t: Throwable) {
            Log.w(TAG, "validated link could not be opened", t)
            false
        }
    }

    private companion object {
        const val TAG = "JumiBrowserOpener"
    }
}
