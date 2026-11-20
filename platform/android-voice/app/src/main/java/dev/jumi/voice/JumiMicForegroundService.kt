package dev.jumi.voice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat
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
        when (intent?.action) {
            ACTION_PAUSE -> {
                prefs.microphonePaused = true
                stopCapture()
                JumiStateHolder.set(JumiState.PAUSED)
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

    private fun startCapture() {
        if (running) return
        JumiStateHolder.set(JumiState.SETTING_UP)
        if (!kws.load()) {
            // Model missing/corrupt: report truthfully, do not claim Ready.
            JumiStateHolder.set(JumiState.UNAVAILABLE)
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
            return
        }
        if (rec.state != AudioRecord.STATE_INITIALIZED) {
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            rec.release()
            return
        }
        record = rec
        running = true
        startForeground(NOTIF_ID, buildNotification())
        JumiStateHolder.set(JumiState.READY)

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
        // Ask the platform to start a voice session. When Jumi is the selected
        // assistant, the system routes this to JumiVoiceInteractionSessionService.
        val sessionIntent = Intent(this, JumiVoiceInteractionSessionService::class.java)
        sessionIntent.action = JumiVoiceInteractionSessionService.ACTION_START_SESSION
        try {
            startService(sessionIntent)
        } catch (t: Throwable) {
            Log.e(TAG, "Could not start voice session", t)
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
            val i = Intent(context, JumiMicForegroundService::class.java)
                .setAction(ACTION_STOP)
            context.startService(i)
        }
    }
}
