package dev.jumi.voice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import kotlin.concurrent.thread

/**
 * Foreground microphone service — the armed state of Always-Ready Voice.
 *
 * Responsibilities:
 *  - Hold a visible, ongoing notification while the microphone is active.
 *  - Capture 16 kHz mono audio and feed it to the offline [KwsEngine].
 *  - On a wake event, hand off to the voice session and stop capturing.
 *  - Expose a one-tap pause action.
 *
 * It performs NO model reasoning, NO network access and retains NO audio.
 * It is only started from the assistant role or from the user-facing UI — never
 * from the background.
 *
 * ## M4 fixes
 *
 *  1. **Android 14 foreground-service crash.** `startForeground()` was called
 *     *after* `kws.load()`, which loads a ~3 MB ONNX model from assets. On a cold
 *     start that can exceed the platform's few-second window after
 *     `startForegroundService()`, and the process is killed with
 *     `ForegroundServiceDidNotStartInTimeException`. The service is now promoted
 *     to foreground *first*, before any model work, and the microphone type is
 *     passed explicitly (required when targeting Android 14).
 *
 *  2. **The wake event went nowhere.** `onWakeDetected()` started the session
 *     service with an intent that its `onStartCommand` ignored. It now asks the
 *     assistant service to show a session, and falls back to opening the app if
 *     Jumi is not the active assistant.
 *
 *  3. **Paused start could crash.** The `ACTION_PAUSE` path returned without ever
 *     calling `startForeground()`, which is fatal for a service started with
 *     `startForegroundService()`. Every path now promotes first.
 */
class JumiMicForegroundService : Service() {

    private var record: AudioRecord? = null
    private var captureThread: Thread? = null
    @Volatile private var running = false
    private lateinit var kws: KwsEngine
    private lateinit var prefs: JumiPrefs

    override fun onCreate() {
        super.onCreate()
        prefs = JumiPrefs(this)
        kws = KwsEngine(this)
        createChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // Promote to foreground before ANY other work. Android 14 kills a service
        // that does not call startForeground() within a few seconds of
        // startForegroundService(), and loading the KWS model can take longer.
        promoteToForeground()

        when (intent?.action) {
            ACTION_PAUSE -> {
                prefs.microphonePaused = true
                stopCapture()
                JumiStateHolder.set(JumiState.PAUSED)
                JumiTranscriptLog.record("always_ready", "paused")
                updateNotification()
                return START_STICKY
            }
            ACTION_RESUME -> {
                prefs.microphonePaused = false
                startCapture()
                return START_STICKY
            }
            ACTION_STOP -> {
                stopSelf()
                return START_NOT_STICKY
            }
        }

        // Default: arm the detector.
        if (!hasMicPermission()) {
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            JumiTranscriptLog.error("mic_permission_missing")
            stopSelf()
            return START_NOT_STICKY
        }
        if (prefs.microphonePaused) {
            JumiStateHolder.set(JumiState.PAUSED)
        } else {
            startCapture()
        }
        return START_STICKY
    }

    private fun promoteToForeground() {
        try {
            val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
            } else {
                0
            }
            ServiceCompat.startForeground(this, NOTIF_ID, buildNotification(), type)
        } catch (t: Throwable) {
            Log.e(TAG, "startForeground failed", t)
            JumiTranscriptLog.error("startForeground_failed: ${t.javaClass.simpleName}")
        }
    }

    private fun startCapture() {
        if (running) return
        JumiStateHolder.set(JumiState.SETTING_UP)
        if (!kws.load()) {
            // Model missing/corrupt: report truthfully, do not claim Ready.
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            JumiTranscriptLog.error("kws_model_unavailable")
            Log.e(TAG, "KWS model unavailable; Always-Ready cannot arm")
            return
        }
        val minBuf = AudioRecord.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
        )
        val bufSize = maxOf(minBuf, SAMPLE_RATE) // ~1s
        val rec = try {
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                bufSize,
            )
        } catch (t: Throwable) {
            Log.e(TAG, "AudioRecord init failed", t)
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            JumiTranscriptLog.error("audio_record_init_failed")
            return
        }
        if (rec.state != AudioRecord.STATE_INITIALIZED) {
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            JumiTranscriptLog.error("audio_record_not_initialized")
            rec.release()
            return
        }
        record = rec
        running = true
        JumiStateHolder.set(JumiState.READY)
        JumiTranscriptLog.record("always_ready", "armed")

        captureThread = thread(name = "jumi-kws-capture") {
            rec.startRecording()
            val shortBuf = ShortArray(FRAME_SAMPLES)
            val floatBuf = FloatArray(FRAME_SAMPLES)
            while (running) {
                val n = rec.read(shortBuf, 0, shortBuf.size)
                if (n <= 0) continue
                for (i in 0 until n) floatBuf[i] = shortBuf[i] / 32768.0f
                val hit = kws.accept(if (n == floatBuf.size) floatBuf else floatBuf.copyOf(n))
                if (hit != null) {
                    Log.i(TAG, "Wake phrase detected: $hit")
                    onWakeDetected()
                    break
                }
            }
            try {
                rec.stop()
            } catch (_: Throwable) {
            }
        }
    }

    private fun onWakeDetected() {
        stopCapture()
        JumiStateHolder.set(JumiState.LISTENING)
        JumiTranscriptLog.record("always_ready", "wake phrase detected")

        // The supported way for an assistant to start its own session.
        if (JumiVoiceInteractionService.requestSession()) {
            Log.i(TAG, "voice session requested via assistant service")
            return
        }

        // Jumi is not the active assistant (or the service is not ready yet).
        // Do not fail silently: open the app so the user can see why.
        Log.w(TAG, "assistant service unavailable; falling back to app launch")
        JumiTranscriptLog.error("assistant_unavailable_fallback")
        val i = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra(MainActivity.EXTRA_START_SESSION, true)
        try {
            startActivity(i)
        } catch (t: Throwable) {
            Log.e(TAG, "fallback launch failed", t)
        }
    }

    private fun stopCapture() {
        running = false
        captureThread?.join(500)
        captureThread = null
        record?.let {
            try {
                it.stop()
            } catch (_: Throwable) {
            }
            it.release()
        }
        record = null
        kws.reset()
    }

    private fun hasMicPermission(): Boolean =
        ContextCompat.checkSelfPermission(this, android.Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val mgr = getSystemService(NotificationManager::class.java)
            val channel = NotificationChannel(
                CHANNEL_ID,
                getString(R.string.mic_notification_channel),
                NotificationManager.IMPORTANCE_LOW,
            ).apply { description = getString(R.string.mic_notification_channel_desc) }
            mgr.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE,
        )
        val pause = PendingIntent.getService(
            this, 1,
            Intent(this, JumiMicForegroundService::class.java).setAction(ACTION_PAUSE),
            PendingIntent.FLAG_IMMUTABLE,
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle(getString(R.string.mic_notification_title))
            .setContentText(getString(R.string.mic_notification_text))
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .setContentIntent(open)
            .addAction(0, getString(R.string.pause_microphone), pause)
            .build()
    }

    private fun updateNotification() {
        val mgr = getSystemService(NotificationManager::class.java)
        mgr.notify(NOTIF_ID, buildNotification())
    }

    override fun onDestroy() {
        stopCapture()
        kws.release()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        private const val TAG = "JumiMicService"
        const val SAMPLE_RATE = 16000
        const val FRAME_SAMPLES = 1600 // 100 ms
        const val CHANNEL_ID = "jumi_mic"
        const val NOTIF_ID = 4201
        const val ACTION_PAUSE = "dev.jumi.voice.PAUSE"
        const val ACTION_RESUME = "dev.jumi.voice.RESUME"
        const val ACTION_STOP = "dev.jumi.voice.STOP"

        fun start(context: Context) {
            val i = Intent(context, JumiMicForegroundService::class.java)
            ContextCompat.startForegroundService(context, i)
        }

        fun stop(context: Context) {
            // stopService is allowed from the background and does not require the
            // foreground-service start path, so this cannot throw on Android 12+.
            context.stopService(Intent(context, JumiMicForegroundService::class.java))
        }
    }
}
