package dev.jumi.voice

import android.content.Intent
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.Bundle
import android.speech.RecognitionService
import android.speech.SpeechRecognizer
import android.util.Log
import kotlin.concurrent.thread

/**
 * Real, on-device [RecognitionService].
 *
 * ## Why this class exists (M4 assistant-picker fix)
 *
 * Jumi was missing from Settings -> Apps -> Default apps -> Digital assistant app.
 * The cause was NOT the manifest service declaration, the intent filter, the
 * BIND_VOICE_INTERACTION permission or the exported flag: all of those were
 * already correct in the built APK.
 *
 * The cause was that `res/xml/voice_interaction_service.xml` declared no
 * `android:recognitionService`. AOSP `VoiceInteractionServiceInfo` treats that as
 * a hard parse failure:
 *
 *     if (mRecognitionService == null) {
 *         mParseError = "No recognitionService specified";
 *         return;
 *     }
 *
 * and `VoiceInteractionManagerService` then refuses to install the component as
 * the assistant at all:
 *
 *     if (voiceInteractionServiceInfo.getRecognitionService() == null) {
 *         Slog.e(TAG, "The RecognitionService must be set ...");
 *         serviceComponentName = "";
 *     }
 *
 * So the role could never be granted and the picker never listed Jumi.
 *
 * This class is the service that attribute must point at. It is a genuine
 * implementation, not a placeholder: it captures 16 kHz mono audio, endpoints the
 * utterance with [JumiEndpoint], transcribes it with the same offline [JumiAsr]
 * the voice session uses, and returns a real result bundle. When no ASR model is
 * present for the requested language it reports an error instead of pretending.
 *
 * Security: audio is held only in a short-lived in-memory buffer, is never
 * written to disk, and is released in [stopRecord]. The service is protected by
 * the signature-level `android.permission.BIND_SPEECH_RECOGNITION`, so only the
 * platform can bind it.
 */
class JumiRecognitionService : RecognitionService() {

    @Volatile private var cancelled = false
    @Volatile private var record: AudioRecord? = null

    override fun onStartListening(recognizerIntent: Intent, listener: Callback) {
        cancelled = false
        Log.i(TAG, "onStartListening")
        thread(name = "jumi-recognition", isDaemon = true) { capture(listener) }
    }

    override fun onStopListening(listener: Callback) {
        // The capture loop ends on its own when JumiEndpoint reports END.
        Log.d(TAG, "onStopListening")
    }

    override fun onCancel(listener: Callback) {
        cancelled = true
        stopRecord()
        Log.d(TAG, "onCancel")
    }

    private fun capture(listener: Callback) {
        val asr = JumiAsr(applicationContext)
        val lang = JumiPrefs(applicationContext).responseLanguage

        if (!asr.load(lang)) {
            Log.w(TAG, "no ASR model for '$lang'")
            listener.error(noModelError())
            return
        }

        val minBuf = AudioRecord.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
        )
        if (minBuf <= 0) {
            Log.e(TAG, "getMinBufferSize=$minBuf")
            listener.error(SpeechRecognizer.ERROR_AUDIO)
            return
        }

        val rec = try {
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                minBuf * 2,
            )
        } catch (t: Throwable) {
            Log.e(TAG, "AudioRecord construction failed", t)
            listener.error(SpeechRecognizer.ERROR_AUDIO)
            return
        }

        // Defect C from the earlier audit: an uninitialised AudioRecord reads
        // nothing and yields an empty transcript. Check it, do not assume.
        if (rec.state != AudioRecord.STATE_INITIALIZED) {
            Log.e(TAG, "AudioRecord not initialised (state=${rec.state})")
            try { rec.release() } catch (_: Throwable) {}
            listener.error(SpeechRecognizer.ERROR_AUDIO)
            return
        }
        record = rec

        val endpoint = JumiEndpoint(sampleRate = SAMPLE_RATE)
        val chunks = ArrayList<FloatArray>()
        val frame = ShortArray(FRAME_SAMPLES)
        var total = 0

        try {
            rec.startRecording()
            listener.readyForSpeech(Bundle())
            listener.beginningOfSpeech()

            while (!cancelled) {
                val n = rec.read(frame, 0, frame.size)
                if (n <= 0) continue
                val f = FloatArray(n) { frame[it] / 32768f }
                chunks.add(f)
                total += n
                listener.rmsChanged(JumiEndpoint.rms(f))
                if (endpoint.accept(f) == JumiEndpoint.Decision.END) break
            }
        } catch (t: Throwable) {
            Log.e(TAG, "capture failed", t)
        } finally {
            stopRecord()
        }

        if (cancelled) return
        listener.endOfSpeech()

        if (!endpoint.hasSpeech()) {
            Log.i(TAG, "no speech (reason=${endpoint.reason})")
            listener.error(SpeechRecognizer.ERROR_NO_MATCH)
            return
        }

        val samples = FloatArray(total)
        var off = 0
        for (c in chunks) {
            System.arraycopy(c, 0, samples, off, c.size)
            off += c.size
        }

        val text = try {
            asr.transcribe(samples)
        } catch (t: Throwable) {
            Log.e(TAG, "transcribe failed", t)
            null
        } finally {
            asr.release()
        }

        if (text.isNullOrBlank()) {
            Log.i(TAG, "empty transcript")
            listener.error(SpeechRecognizer.ERROR_NO_MATCH)
            return
        }

        Log.i(TAG, "result chars=${text.length}")
        val b = Bundle()
        b.putStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION, arrayListOf(text))
        b.putFloatArray(SpeechRecognizer.CONFIDENCE_SCORES, floatArrayOf(1f))
        listener.results(b)
    }

    private fun noModelError(): Int =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE
        } else {
            SpeechRecognizer.ERROR_CLIENT
        }

    private fun stopRecord() {
        val r = record ?: return
        record = null
        try {
            if (r.recordingState == AudioRecord.RECORDSTATE_RECORDING) r.stop()
        } catch (_: Throwable) {
        }
        try {
            r.release()
        } catch (_: Throwable) {
        }
    }

    companion object {
        private const val TAG = "JumiRecogSvc"
        private const val SAMPLE_RATE = 16_000
        private const val FRAME_SAMPLES = 320 // 20 ms at 16 kHz
    }
}
