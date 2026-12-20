package dev.jumi.voice

import android.app.Application
import android.util.Log
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/**
 * Starts Chaquopy exactly once per process.
 *
 * Product Recovery root cause: embedded Python was never started, so
 * Python.getInstance() failed inside the voice transports and the chat
 * honestly fell back to "runtime unavailable". A failure here is logged
 * and must never crash app launch.
 */
class JumiApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        try {
            if (!Python.isStarted()) {
                Python.start(AndroidPlatform(this))
            }
        } catch (t: Throwable) {
            Log.e("JumiApplication", "Embedded Python failed to start", t)
        }
    }
}
