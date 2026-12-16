package dev.jumi.voice

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.ImageFormat
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureRequest
import android.media.ImageReader
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.view.Surface
import android.view.TextureView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.google.zxing.BinaryBitmap
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.qrcode.QRCodeReader

/**
 * Slice 64: minimal Camera2 QR scanner for pairing envelopes.
 *
 * Platform Camera2 only (no camera library dependency); ZXing core
 * decodes each YUV frame. A successful scan returns the text via
 * [EXTRA_TEXT] and finishes - the caller puts it in the envelope
 * field, where the existing accept/import gates still decide.
 * Permission denied or no camera finishes cancelled honestly.
 * Nothing is accepted, paired or imported by this screen itself.
 */
class QrScanActivity : AppCompatActivity() {

    companion object {
        const val EXTRA_TEXT: String = "dev.jumi.voice.extra.QR_TEXT"
        private const val REQUEST_CAMERA: Int = 9101
    }

    private var thread: HandlerThread? = null
    private var handler: Handler? = null
    private var device: CameraDevice? = null
    private var session: CameraCaptureSession? = null
    private var reader: ImageReader? = null
    @Volatile private var finishedScanning: Boolean = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 64, 48, 48)
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
        }
        val title = TextView(this).apply {
            text = getString(R.string.qr_scan_title)
            textSize = 20f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val hint = TextView(this).apply {
            text = getString(R.string.qr_scan_hint)
            textSize = 13f
            setPadding(0, 8, 0, 24)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }
        val preview = TextureView(this).apply { layoutParams = LinearLayout.LayoutParams(-1, 900) }
        preview.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(surface: android.graphics.SurfaceTexture, width: Int, height: Int) {
                openCamera(surface, width, height)
            }
            override fun onSurfaceTextureSizeChanged(surface: android.graphics.SurfaceTexture, width: Int, height: Int) = Unit
            override fun onSurfaceTextureDestroyed(surface: android.graphics.SurfaceTexture): Boolean = true
            override fun onSurfaceTextureUpdated(surface: android.graphics.SurfaceTexture) = Unit
        }
        root.addView(title); root.addView(hint); root.addView(preview)
        setContentView(root)
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.CAMERA), REQUEST_CAMERA)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_CAMERA) {
            val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
            if (!granted) { setResult(RESULT_CANCELED); finish() }
        }
    }

    override fun onPause() { closeCamera(); super.onPause() }
    override fun onDestroy() { closeCamera(); super.onDestroy() }

    private fun openCamera(texture: android.graphics.SurfaceTexture, width: Int, height: Int) {
        if (finishedScanning) return
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return
        val manager = getSystemService(CameraManager::class.java) ?: run { cancel(); return }
        val cameraId = pickCamera(manager) ?: run { cancel(); return }
        val worker = HandlerThread("qr-scan").also { it.start() }
        thread = worker; handler = Handler(worker.looper)
        val previewSize = pickPreviewSize(manager, cameraId)
        val frameReader = ImageReader.newInstance(previewSize.first, previewSize.second, ImageFormat.YUV_420_888, 2)
        reader = frameReader
        frameReader.setOnImageAvailableListener({ r ->
            val image = try { r.acquireLatestImage() } catch (e: Exception) { null }
            if (image != null) {
                try { decodeFrame(image.planes[0].buffer, image.width, image.height, image.planes[0].rowStride) }
                catch (e: Exception) { /* next frame */ }
                finally { image.close() }
            }
        }, handler)
        try {
            manager.openCamera(cameraId, object : CameraDevice.StateCallback() {
                override fun onOpened(cam: CameraDevice) {
                    device = cam
                    texture.setDefaultBufferSize(previewSize.first, previewSize.second)
                    val previewSurface = Surface(texture)
                    val request = cam.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW).apply {
                        addTarget(previewSurface); addTarget(frameReader.surface)
                    }
                    cam.createCaptureSession(listOf(previewSurface, frameReader.surface),
                        object : CameraCaptureSession.StateCallback() {
                            override fun onConfigured(s: CameraCaptureSession) {
                                session = s
                                try { s.setRepeatingRequest(request.build(), null, handler) } catch (e: Exception) { cancel() }
                            }
                            override fun onConfigureFailed(s: CameraCaptureSession) { cancel() }
                        }, handler)
                }
                override fun onDisconnected(cam: CameraDevice) { cam.close(); device = null }
                override fun onError(cam: CameraDevice, error: Int) { cam.close(); device = null; cancel() }
            }, handler)
        } catch (e: Exception) { cancel() }
    }

    private fun pickCamera(manager: CameraManager): String? {
        var fallback: String? = null
        for (id in manager.cameraIdList) {
            val chars = manager.getCameraCharacteristics(id)
            if (chars.get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK) return id
            if (fallback == null) fallback = id
        }
        return fallback
    }

    private fun pickPreviewSize(manager: CameraManager, cameraId: String): Pair<Int, Int> {
        val map = manager.getCameraCharacteristics(cameraId)
            .get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP) ?: return 1280 to 720
        val sizes = map.getOutputSizes(android.graphics.SurfaceTexture::class.java) ?: return 1280 to 720
        val fits = sizes.filter { it.width <= 1280 && it.height <= 960 }
        val best = (fits.ifEmpty { sizes.toList() }).minByOrNull { kotlin.math.abs(it.width - 960) + kotlin.math.abs(it.height - 720) }
        return if (best == null) 1280 to 720 else best.width to best.height
    }

    private fun decodeFrame(buffer: java.nio.ByteBuffer, width: Int, height: Int, rowStride: Int) {
        if (finishedScanning) return
        val bytes = ByteArray(buffer.remaining()); buffer.get(bytes)
        val text = try {
            val source = PlanarYUVLuminanceSource(bytes, width, height, rowStride, 0, width, height, false)
            QRCodeReader().decode(BinaryBitmap(HybridBinarizer(source))).text
        } catch (e: Exception) { null }
        if (!text.isNullOrBlank()) {
            finishedScanning = true
            val intent = Intent().putExtra(EXTRA_TEXT, text)
            runOnUiThread { setResult(RESULT_OK, intent); finish() }
        }
    }

    private fun cancel() {
        if (!finishedScanning) { finishedScanning = true; setResult(RESULT_CANCELED); finish() }
    }

    private fun closeCamera() {
        try { session?.close() } catch (e: Exception) { }
        session = null
        try { device?.close() } catch (e: Exception) { }
        device = null
        try { reader?.close() } catch (e: Exception) { }
        reader = null
        try { thread?.quitSafely() } catch (e: Exception) { }
        thread = null; handler = null
    }
}
