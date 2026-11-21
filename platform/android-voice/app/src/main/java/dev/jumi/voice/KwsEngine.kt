package dev.jumi.voice

import android.content.Context
import android.content.res.AssetManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.util.Log
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.KeywordSpotter
import com.k2fsa.sherpa.onnx.KeywordSpotterConfig
import com.k2fsa.sherpa.onnx.OnlineModelConfig
import com.k2fsa.sherpa.onnx.OnlineStream
import com.k2fsa.sherpa.onnx.OnlineTransducerModelConfig
import java.io.DataInputStream
import java.io.InputStream

/**
 * Offline wake-word detector for the phrase "HEY JUMI".
 *
 * Model: sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20 (int8 encoder/joiner).
 * Keyword file: assets/kws/keywords.txt -> "HH EY1 JH UW1 M IY0 @HEY_JUMI"
 *
 * This class performs NO network access and retains NO audio.
 *
 * ## M4 wake-word audit (dev36) - what was verified and what changed
 *
 * The detector itself was **proven correct** before any code was changed. Running
 * the pinned sherpa-onnx 1.12.14 Linux binary against the exact model, tokens and
 * keywords file shipped in the APK, on real synthesised speech, produced:
 *
 *     {"start_time":0.00, "keyword": "HEY_JUMI",
 *      "timestamps":[0.20,0.32,0.44,0.52,0.68,0.72],
 *      "tokens":["HH","EY1","JH","UW1","M","IY0"]}
 *
 * So the model, the token vocabulary and `keywords.txt` are all valid. The wake
 * word did not fire on the device because of defects in how this engine was
 * *driven*, not in the model:
 *
 *  1. **`load()` ran on the main thread.** It was called from
 *     `JumiMicForegroundService.startCapture()`, which runs inside
 *     `onStartCommand()`. Loading a 4.6 MB ONNX encoder plus building the
 *     keyword graph takes seconds; on the main thread that is an ANR, and an
 *     ANR'd service is killed. [load] is now documented as blocking and the
 *     service calls it on a worker thread.
 *
 *  2. **Config values were overridden with worse ones.** The previous code passed
 *     `keywordsScore = 1.0f` and `numTrailingBlanks = 1`, while the library's own
 *     defaults are `1.5f` and `2`. A lower score makes the keyword *harder* to
 *     trigger and fewer trailing blanks makes the match stricter. Both were
 *     silently reducing sensitivity. The documented defaults are now used.
 *
 *  3. **`modelType = "zipformer2"` was hard-coded.** The model's own ONNX
 *     metadata declares `zipformer2r`. Passing a model type that does not match
 *     forces sherpa-onnx down its "load the model to find out" path, and a wrong
 *     value is a hard error. The type is now left empty so the library reads it
 *     from the model metadata, which is the documented, robust behaviour.
 *
 *  4. **Failures were invisible.** `load()` returned false and the caller logged
 *     one line. [lastError] now carries the real reason so the UI can show it.
 *
 *  5. **No way to prove the detector works on the device.** [detectFromMicrophone]
 *     runs the engine over live microphone audio, so the user can verify the
 *     whole capture path on their own phone.
 */
class KwsEngine(private val context: Context) {

    private var spotter: KeywordSpotter? = null
    private var stream: OnlineStream? = null

    /** Human-readable reason the last [load] failed, or null. */
    @Volatile
    var lastError: String? = null
        private set

    /** True once a spotter and stream exist. */
    val isLoaded: Boolean
        get() = spotter != null && stream != null

    /**
     * Loads the model from app assets.
     *
     * **Blocking.** Loads a multi-megabyte ONNX model and builds the keyword
     * graph. Never call this on the main thread.
     *
     * @return true on success. On failure [lastError] says why.
     */
    fun load(): Boolean {
        if (isLoaded) return true
        lastError = null
        return try {
            val assets: AssetManager = context.assets
            val config = KeywordSpotterConfig(
                featConfig = FeatureConfig(sampleRate = SAMPLE_RATE, featureDim = 80),
                modelConfig = OnlineModelConfig(
                    transducer = OnlineTransducerModelConfig(
                        encoder = "$MODEL_DIR/$ENCODER",
                        decoder = "$MODEL_DIR/$DECODER",
                        joiner = "$MODEL_DIR/$JOINER",
                    ),
                    tokens = "$MODEL_DIR/tokens.txt",
                    numThreads = 1,
                    // Deliberately empty: sherpa-onnx reads `model_type` from the
                    // ONNX metadata (this model declares "zipformer2r"). Hard-coding
                    // a value that disagrees with the file is a hard error.
                    modelType = "",
                ),
                keywordsFile = "$MODEL_DIR/keywords.txt",
                // Library defaults, which are tuned for this model family.
                // The previous 1.0f / 1 made the match stricter and quieter.
                keywordsScore = 1.5f,
                keywordsThreshold = 0.25f,
                numTrailingBlanks = 2,
            )
            spotter = KeywordSpotter(assetManager = assets, config = config)
            stream = spotter!!.createStream()
            if (stream?.ptr == 0L) {
                lastError = "createStream returned a null stream"
                Log.e(TAG, lastError!!)
                release()
                return false
            }
            Log.i(TAG, "KWS model loaded (encoder=$ENCODER)")
            true
        } catch (t: Throwable) {
            lastError = "${t.javaClass.simpleName}: ${t.message}"
            Log.e(TAG, "KWS model load failed", t)
            release()
            false
        }
    }

    /**
     * Feeds one block of 16 kHz mono float samples.
     * Returns the detected keyword (e.g. "HEY_JUMI") or null.
     */
    fun accept(samples: FloatArray): String? {
        val sp = spotter ?: return null
        val st = stream ?: return null
        return try {
            st.acceptWaveform(samples, SAMPLE_RATE)
            var hit: String? = null
            while (sp.isReady(st)) {
                sp.decode(st)
                val result = sp.getResult(st)
                if (result.keyword.isNotEmpty()) {
                    hit = result.keyword
                    sp.reset(st)
                }
            }
            hit
        } catch (t: Throwable) {
            lastError = "decode failed: ${t.javaClass.simpleName}"
            Log.e(TAG, "KWS decode failed", t)
            null
        }
    }

    /**
     * Runs the detector over a 16-bit PCM WAV file in assets and returns the
     * first keyword it finds, or null.
     *
     * Kept for offline diagnostics. The user-facing self-test uses
     * [detectFromMicrophone], which exercises the real capture path.
     */
    fun detectInWav(assetPath: String): String? {
        if (!load()) return null
        val samples = try {
            readWavFromAssets(assetPath, context.assets)
        } catch (t: Throwable) {
            lastError = "cannot read $assetPath: ${t.javaClass.simpleName}"
            Log.e(TAG, lastError!!, t)
            return null
        }
        if (samples.isEmpty()) {
            lastError = "$assetPath contained no audio"
            return null
        }
        reset()
        var hit: String? = null
        var i = 0
        while (i < samples.size && hit == null) {
            val n = minOf(FRAME_SAMPLES, samples.size - i)
            hit = accept(samples.copyOfRange(i, i + n))
            i += n
        }
        reset()
        return hit
    }

    /**
     * Live microphone self-test: listens for [seconds] and reports whether the
     * wake phrase was detected.
     *
     * **Blocking.** Call from a worker thread.
     *
     * This is deliberately a *microphone* test rather than a file test. The
     * reported failure was "Hey Jumi does not wake the assistant", and the
     * question that matters is whether the real capture path - AudioRecord at
     * 16 kHz, the same source and buffer size the service uses - feeds the
     * detector correctly. A bundled recording would prove only that the model
     * works, which was already established off-device. This proves the path.
     *
     * It uses [MediaRecorder.AudioSource.MIC] and the same 100 ms frame size as
     * [JumiMicForegroundService], so a PASS here means the service's capture
     * loop is sound and any remaining failure is in the service lifecycle or the
     * assistant role - not in audio or the model.
     *
     * @return the detected keyword, or null. [lastError] explains a failure.
     */
    fun detectFromMicrophone(seconds: Int = 6): String? {
        if (!load()) return null
        val minBuf = AudioRecord.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
        )
        if (minBuf <= 0) {
            lastError = "device cannot record 16 kHz mono"
            return null
        }
        val rec = try {
            AudioRecord(
                MediaRecorder.AudioSource.MIC,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                maxOf(minBuf * 2, SAMPLE_RATE),
            )
        } catch (t: Throwable) {
            lastError = "AudioRecord: ${t.javaClass.simpleName}"
            return null
        }
        if (rec.state != AudioRecord.STATE_INITIALIZED) {
            lastError = "AudioRecord not initialised (state=${rec.state})"
            rec.release()
            return null
        }
        reset()
        val shortBuf = ShortArray(FRAME_SAMPLES)
        val floatBuf = FloatArray(FRAME_SAMPLES)
        var hit: String? = null
        try {
            rec.startRecording()
            if (rec.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
                lastError = "microphone busy (another app may hold it)"
                return null
            }
            val deadline = System.currentTimeMillis() + seconds * 1000L
            while (System.currentTimeMillis() < deadline && hit == null) {
                val n = rec.read(shortBuf, 0, shortBuf.size)
                if (n <= 0) continue
                for (i in 0 until n) floatBuf[i] = shortBuf[i] / 32768.0f
                hit = accept(if (n == floatBuf.size) floatBuf else floatBuf.copyOf(n))
            }
        } catch (t: Throwable) {
            lastError = "capture: ${t.javaClass.simpleName}"
        } finally {
            try {
                rec.stop()
            } catch (_: Throwable) {
            }
            rec.release()
            reset()
        }
        return hit
    }

    /** Clears the stream buffer at session end so no audio is retained. */
    fun reset() {
        val sp = spotter ?: return
        val st = stream ?: return
        try {
            sp.reset(st)
        } catch (_: Throwable) {
        }
    }

    fun release() {
        try {
            stream?.release()
        } catch (_: Throwable) {
        }
        try {
            spotter?.release()
        } catch (_: Throwable) {
        }
        stream = null
        spotter = null
    }

    companion object {
        private const val TAG = "JumiKws"
        const val SAMPLE_RATE = 16000
        const val MODEL_DIR = "kws"
        const val ENCODER = "encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx"
        const val DECODER = "decoder-epoch-13-avg-2-chunk-16-left-64.onnx"
        const val JOINER = "joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx"
        const val FRAME_SAMPLES = 1600 // 100 ms at 16 kHz

        /**
         * Optional bundled reference recording of "Hey Jumi, what is the time?".
         *
         * Used only by [detectInWav]. The live microphone test
         * ([detectFromMicrophone]) does not need it, and the app works without
         * it - the asset is a diagnostic convenience, not a runtime dependency.
         */
        const val SELFTEST_WAV = "kws/selftest_hey_jumi.wav"

        /**
         * Minimal 16-bit PCM WAV reader.
         *
         * Deliberately hand-written: the app ships no audio library, and the
         * self-test file is a known, simple format. It walks the RIFF chunks
         * rather than assuming a 44-byte header, because encoders differ.
         */
        fun readWavFromAssets(assetPath: String, assets: AssetManager): FloatArray {
            assets.open(assetPath).use { input ->
                return readWav(input)
            }
        }

        fun readWav(input: InputStream): FloatArray {
            val din = DataInputStream(input.buffered())
            val riff = ByteArray(4).also { din.readFully(it) }
            require(String(riff, Charsets.US_ASCII) == "RIFF") { "not a RIFF file" }
            din.readInt() // overall size, unused
            val wave = ByteArray(4).also { din.readFully(it) }
            require(String(wave, Charsets.US_ASCII) == "WAVE") { "not a WAVE file" }

            var channels = 1
            var bitsPerSample = 16
            var data: ByteArray? = null

            while (true) {
                val id = ByteArray(4)
                val read = din.read(id)
                if (read < 4) break
                val chunkId = String(id, Charsets.US_ASCII)
                val size = din.readInt()
                if (size < 0) break
                when (chunkId) {
                    "fmt " -> {
                        val fmt = ByteArray(size).also { din.readFully(it) }
                        val f = DataInputStream(fmt.inputStream())
                        f.readShort() // audio format
                        channels = f.readShort().toInt().coerceAtLeast(1)
                        f.readInt() // sample rate
                        f.readInt() // byte rate
                        f.readShort() // block align
                        bitsPerSample = f.readShort().toInt()
                    }
                    "data" -> {
                        data = ByteArray(size).also { din.readFully(it) }
                    }
                    else -> {
                        // Skip unknown chunk, honouring the RIFF pad byte.
                        val skip = size + (size and 1)
                        var left = skip.toLong()
                        while (left > 0) {
                            val n = din.skip(left)
                            if (n <= 0) break
                            left -= n
                        }
                    }
                }
                if (data != null) break
            }

            val bytes = data ?: return FloatArray(0)
            require(bitsPerSample == 16) { "expected 16-bit PCM, got $bitsPerSample" }
            val totalSamples = bytes.size / 2
            val frames = totalSamples / channels
            val out = FloatArray(frames)
            var bi = 0
            for (i in 0 until frames) {
                // Down-mix to mono by averaging the channels.
                var acc = 0
                for (c in 0 until channels) {
                    val lo = bytes[bi].toInt() and 0xFF
                    val hi = bytes[bi + 1].toInt()
                    acc += ((hi shl 8) or lo).toShort().toInt()
                    bi += 2
                }
                out[i] = (acc.toFloat() / channels) / 32768.0f
            }
            return out
        }
    }
}
