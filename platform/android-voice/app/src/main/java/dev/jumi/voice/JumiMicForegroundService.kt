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
import android.os.PowerManager
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import kotlin.concurrent.thread

/**
 * Foreground microphone service - the armed state of Always-Ready Voice.
 *
 * Responsibilities:
 *  - Hold a visible, ongoing notification while the microphone is active.
 *  - Capture 16 kHz mono audio and feed it to the offline [KwsEngine].
 *  - On a wake event, hand off to the voice session and stop capturing.
 *  - Expose a one-tap pause action.
 *
 * It performs NO model reasoning, NO network access and retains NO audio.
 * It is only started from the assistant role or from the user-facing UI - never
 * from the background.
 *
 * ## M4 dev37 - the microphone handoff (the dev36 regression)
 *
 * dev36 fixed the detector but broke the *handoff*. The capture loop called
 * [onWakeDetected] from inside the loop, and only afterwards did its `finally`
 * block release the `AudioRecord`. So `VoiceInteractionService.showSession()`
 * ran while this service still owned the microphone.
 *
 * On Android a second `AudioRecord` on the same input does not reliably throw.
 * It constructs, reports `STATE_INITIALIZED`, `startRecording()` succeeds,
 * `recordingState` reports `RECORDING`, and every `read()` returns **zeros**.
 * The session therefore captured pure silence, [JumiEndpoint] never saw a frame
 * above `speechRms`, and the user got "Sorry, I did not catch that" with
 * "Heard: -" - exactly the reported dev36 symptom, including when the app was
 * open.
 *
 * dev35 did not have this bug because it had no wake-word service competing for
 * the microphone at all.
 *
 * The fix: the capture loop now records the hit, breaks, and lets `finally`
 * release the `AudioRecord` **and** [MicGate] before [onWakeDetected] is called.
 * The session re-arms this service when it hides, so Always-Ready survives the
 * handoff instead of dying after one wake.
 *
 * ## Earlier defects (dev36, retained)
 *
 *  1. `stopCapture()` self-join deadlock - `onWakeDetected()` ran on the capture
 *     thread and called `stopCapture()`, which did `captureThread?.join(500)`.
 *     A thread cannot join itself. Now a flag plus a self-aware join.
 *  2. The KWS model was loaded on the main thread inside `onStartCommand()`.
 *     Seconds of main-thread work = ANR = killed service. Now on a worker.
 *  3. `AudioRecord` used `VOICE_RECOGNITION` for the wake detector, which
 *     attenuates a phrase spoken across a room. Now `MIC`.
 *  4. Nothing reported *why* arming failed. Every path records a specific
 *     reason to [JumiTranscriptLog] and to [lastStatus].
 *  5. Battery optimisation was never surfaced.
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
        // Stop is always allowed to release resources, even if the OS would
        // reject a foreground promotion while the app is backgrounded.
        if (intent?.action == ACTION_STOP) {
            stopSelf()
            return START_NOT_STICKY
        }

        // Promote to foreground before ANY mic/model work. Never capture audio
        // if Android rejects the visible foreground-service promotion.
        if (!promoteToForeground()) {
            stopCapture()
            JumiStateHolder.set(JumiState.UNAVAILABLE)
            stopSelf()
            return START_NOT_STICKY
        }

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
            lastStatus = "Microphone permission is not granted"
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

    private fun promoteToForeground(): Boolean {
        try {
            val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
            } else {
                0
            }
            ServiceCompat.startForeground(this, NOTIF_ID, buildNotification(), type)
            return true
        } catch (t: Throwable) {
            Log.e(TAG, "startForeground failed", t)
            JumiTranscriptLog.error("startForeground_failed: ${t.javaClass.simpleName}")
            lastStatus = "Could not start the microphone service: ${t.javaClass.simpleName}"
            return false
        }
    }

    /**
     * Arms the detector.
     *
     * Model load and capture both happen on a worker thread: `load()` reads a
     * 4.6 MB ONNX encoder and must never run on the main thread.
     */
    private fun startCapture() {
        if (running) return
        running = true
        JumiStateHolder.set(JumiState.SETTING_UP)
        JumiTranscriptLog.record("always_ready", "arming")

        captureThread = thread(name = "jumi-kws-capture") {
            // --- 1. load the model (blocking, off the main thread) ------------
            if (!kws.load()) {
                val why = kws.lastError ?: "unknown"
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("kws_model_unavailable: $why")
                lastStatus = "Wake-word model failed to load: $why"
                Log.e(TAG, "KWS model unavailable; Always-Ready cannot arm")
                running = false
                return@thread
            }

            // --- 2. wait for the microphone to be free ------------------------
            // A session may still be finishing its own capture. Opening a second
            // AudioRecord here would silently steal it and produce zeros.
            if (!MicGate.awaitFree(MIC_WAIT_MS)) {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("mic_busy_at_arm: owner=${MicGate.ownerName()}")
                lastStatus = "Microphone is in use by ${MicGate.ownerName() ?: "another component"}"
                running = false
                return@thread
            }
            MicGate.acquire(MicGate.OWNER_KWS)

            // --- 3. open the microphone --------------------------------------
            val minBuf = AudioRecord.getMinBufferSize(
                SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
            )
            if (minBuf <= 0) {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("audio_record_unsupported")
                lastStatus = "This device cannot record 16 kHz mono audio"
                running = false
                MicGate.release(MicGate.OWNER_KWS)
                return@thread
            }
            val bufSize = maxOf(minBuf * 2, SAMPLE_RATE)
            val rec = try {
                AudioRecord(
                    // MIC, not VOICE_RECOGNITION: the speech-processing chain
                    // attenuates a wake phrase spoken from a distance.
                    MediaRecorder.AudioSource.MIC,
                    SAMPLE_RATE,
                    AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    bufSize,
                )
            } catch (t: Throwable) {
                Log.e(TAG, "AudioRecord init failed", t)
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("audio_record_init_failed: ${t.javaClass.simpleName}")
                lastStatus = "Microphone could not be opened: ${t.javaClass.simpleName}"
                running = false
                MicGate.release(MicGate.OWNER_KWS)
                return@thread
            }
            if (rec.state != AudioRecord.STATE_INITIALIZED) {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("audio_record_not_initialized")
                lastStatus = "Microphone did not initialise (state=${rec.state})"
                rec.release()
                running = false
                MicGate.release(MicGate.OWNER_KWS)
                return@thread
            }
            record = rec

            try {
                rec.startRecording()
            } catch (t: Throwable) {
                Log.e(TAG, "startRecording failed", t)
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("start_recording_failed: ${t.javaClass.simpleName}")
                lastStatus = "Microphone refused to start: ${t.javaClass.simpleName}"
                rec.release()
                record = null
                running = false
                MicGate.release(MicGate.OWNER_KWS)
                return@thread
            }
            if (rec.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                JumiTranscriptLog.error("not_recording")
                lastStatus = "Microphone is not recording (another app may hold it)"
                rec.release()
                record = null
                running = false
                MicGate.release(MicGate.OWNER_KWS)
                return@thread
            }

            JumiStateHolder.set(JumiState.READY)
            JumiTranscriptLog.record("always_ready", "armed - listening for Hey Jumi")
            lastStatus = "Listening for Hey Jumi"
            Log.i(TAG, "Always-Ready armed")

            // --- 4. capture loop ---------------------------------------------
            val shortBuf = ShortArray(FRAME_SAMPLES)
            val floatBuf = FloatArray(FRAME_SAMPLES)
            var frames = 0L
            var peak = 0
            var wakeHit: String? = null
            try {
                while (running) {
                    val n = rec.read(shortBuf, 0, shortBuf.size)
                    if (n <= 0) continue
                    var localPeak = 0
                    for (i in 0 until n) {
                        val s = shortBuf[i].toInt()
                        if (s > localPeak) localPeak = s
                        if (-s > localPeak) localPeak = -s
                        floatBuf[i] = shortBuf[i] / 32768.0f
                    }
                    if (localPeak > peak) peak = localPeak
                    frames++
                    // Publish a coarse level every ~2 s so the UI can show that
                    // audio is genuinely arriving, not just that a service runs.
                    if (frames % 20L == 0L) {
                        lastPeak = peak
                        peak = 0
                    }
                    val hit = kws.accept(if (n == floatBuf.size) floatBuf else floatBuf.copyOf(n))
                    if (hit != null) {
                        Log.i(TAG, "Wake phrase detected: $hit")
                        JumiTranscriptLog.record("always_ready", "wake phrase detected: $hit")
                        lastStatus = "Wake phrase detected"
                        // Stop the loop by flag; do NOT join ourselves.
                        running = false
                        wakeHit = hit
                        break
                    }
                }
            } catch (t: Throwable) {
                Log.e(TAG, "capture loop failed", t)
                JumiTranscriptLog.error("capture_loop_failed: ${t.javaClass.simpleName}")
                lastStatus = "Capture stopped: ${t.javaClass.simpleName}"
            } finally {
                // Release the microphone BEFORE anything else can want it.
                try {
                    rec.stop()
                } catch (_: Throwable) {
                }
                try {
                    rec.release()
                } catch (_: Throwable) {
                }
                if (record === rec) record = null
                kws.reset()
                MicGate.release(MicGate.OWNER_KWS)
            }

            // --- 5. hand off, with the microphone genuinely free --------------
            // This is the dev37 fix. In dev36 this call happened *inside* the
            // loop, before the finally block above, so the session opened a
            // second AudioRecord and read silence.
            if (wakeHit != null) {
                onWakeDetected(wakeHit)
            }
        }
    }

    private fun onWakeDetected(hit: String) {
        JumiStateHolder.set(JumiState.LISTENING)

        // The supported way for an assistant to start its own session.
        if (JumiVoiceInteractionService.requestSession()) {
            Log.i(TAG, "voice session requested via assistant service")
            // The session re-arms this service in onHide(), so Always-Ready
            // survives the handoff instead of dying after a single wake.
            return
        }

        // Jumi is not the active assistant (or the service is not ready yet).
        // Do not fail silently: open the app so the user can see why.
        Log.w(TAG, "assistant service unavailable; falling back to app launch")
        JumiTranscriptLog.error("assistant_unavailable_fallback")
        lastStatus = "Wake word heard, but Jumi is not the active assistant"
        val i = Intent(this, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra(MainActivity.EXTRA_START_SESSION, true)
        try {
            startActivity(i)
        } catch (t: Throwable) {
            Log.e(TAG, "fallback launch failed", t)
        }
        // Re-arm so a failed handoff does not leave Always-Ready silently dead.
        if (prefs.alwaysReadyEnabled && !prefs.microphonePaused) {
            startCapture()
        }
    }

    /**
     * Stops capture.
     *
     * Safe to call from the capture thread itself: the join is skipped when the
     * caller *is* that thread. The previous unconditional `join(500)` was a
     * self-join that blocked for half a second and then released the
     * `AudioRecord` out from under the still-running reader.
     */
    private fun stopCapture() {
        running = false
        val t = captureThread
        if (t != null && t !== Thread.currentThread()) {
            t.join(1500)
        }
        captureThread = null
        // The capture thread releases its own AudioRecord in its finally block.
        // Only release here if no thread is running (e.g. never started).
        if (t == null || !t.isAlive) {
            record?.let {
                try {
                    it.stop()
                } catch (_: Throwable) {
                }
                try {
                    it.release()
                } catch (_: Throwable) {
                }
            }
            record = null
            MicGate.release(MicGate.OWNER_KWS)
        }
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

        /** How long to wait for a session to release the microphone before arming. */
        private const val MIC_WAIT_MS = 2_500L

        /**
         * Last human-readable status of the armed state, for the UI.
         *
         * This is the on-device answer to "Always-Ready is enabled but not
         * working": instead of a silent failure the screen shows the reason.
         */
        @Volatile
        var lastStatus: String? = null
            private set

        /** Peak sample level of the last ~2 s window (0..32767). */
        @Volatile
        var lastPeak: Int = 0
            private set

        /** True when the OS will let this app keep running in the background. */
        fun isIgnoringBatteryOptimizations(context: Context): Boolean {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return true
            val pm = context.getSystemService(PowerManager::class.java) ?: return true
            return pm.isIgnoringBatteryOptimizations(context.packageName)
        }

        fun start(context: Context) {
            val i = Intent(context, JumiMicForegroundService::class.java)
            ContextCompat.startForegroundService(context, i)
        }

        fun stop(context: Context) {
            // stopService is allowed from the background and does not require the
            // foreground-service start path, so this cannot throw on Android 12+.
            context.stopService(Intent(context, JumiMicForegroundService::class.java))
        }

        /**
         * Re-arms the detector after a voice session has finished.
         *
         * Called from [JumiVoiceInteractionSession.onHide]. Without it a wake-word
         * invocation killed Always-Ready after a single use: the capture loop had
         * already exited on the wake hit and nothing restarted it.
         *
         * Safe to call when the service is already running - [startCapture] is
         * idempotent via its `running` flag.
         */
        fun rearm(context: Context) {
            try {
                start(context)
            } catch (t: Throwable) {
                // A background start can be refused on Android 12+ when the app is
                // not the active assistant. Record it rather than crashing.
                Log.w(TAG, "rearm refused", t)
                JumiTranscriptLog.error("rearm_refused: ${t.javaClass.simpleName}")
            }
        }
    }
}
