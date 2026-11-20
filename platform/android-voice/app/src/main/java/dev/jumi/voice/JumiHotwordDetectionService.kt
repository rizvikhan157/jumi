package dev.jumi.voice

import android.hardware.soundtrigger.SoundTrigger
import android.os.Bundle
import android.service.voice.HotwordDetectionService
import android.util.Log

/**
 * Optional hardware hotword path.
 *
 * This is the device-dependent route: when the device exposes enrolled keyphrase
 * support through SoundTrigger, the platform can run detection in this isolated
 * process. It is NOT a universal solution and must be tested per device.
 *
 * If the device does not support it, Always-Ready Voice falls back to the local
 * sherpa-onnx detector in [JumiMicForegroundService] and the UI reports `Limited`
 * where the screen-off requirement cannot be met.
 *
 * NOTE: this class is a declared seam. Full SoundTrigger enrollment is device-specific
 * and is not claimed as implemented until tested on real hardware.
 */
class JumiHotwordDetectionService : HotwordDetectionService() {

    override fun onStartDetection(
        request: HotwordDetectionService.DetectionRequest,
        callback: HotwordDetectionService.Callback,
    ): Unit = Unit

    override fun onStopDetection() {
        Log.i(TAG, "Hotword detection stopped")
    }

    override fun onProvideContentCaptureBundle(): Bundle? = null

    companion object {
        private const val TAG = "JumiHotword"
    }
}
