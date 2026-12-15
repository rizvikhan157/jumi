package dev.jumi.voice

import android.graphics.Bitmap
import android.graphics.Color
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.EncodeHintType
import com.google.zxing.LuminanceSource
import com.google.zxing.WriterException
import com.google.zxing.common.BitMatrix
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel

/**
 * Slice 64: QR encode/decode for pairing envelopes via ZXing core
 * 3.5.3 (Apache-2.0, Maven Central). Encode turns the current signed
 * envelope text into a scannable bitmap; decode turns a camera frame
 * bitmap back into envelope text. This class only moves text between
 * the UI field and the camera - accepting/scanning never trusts the
 * payload: the scanned text lands in the envelope field and still
 * has to pass PairingBook + gateway gates through the existing
 * accept/import wrappers. Oversize payloads fail honestly (null)
 * and the LAN / copied-text fallback remains.
 */
object QrPairing {

    const val MAX_QR_CHARS: Int = 1800

    fun encode(text: String?, size: Int = 640): Bitmap? {
        val payload = text?.trim().orEmpty()
        if (payload.isEmpty() || payload.length > MAX_QR_CHARS) return null
        val matrix: BitMatrix = try {
            QRCodeWriter().encode(
                payload,
                BarcodeFormat.QR_CODE,
                size,
                size,
                mapOf(
                    EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.M,
                    EncodeHintType.CHARACTER_SET to "UTF-8",
                    EncodeHintType.MARGIN to 1,
                ),
            )
        } catch (e: WriterException) {
            return null
        } catch (e: Exception) {
            return null
        }
        val pixels = IntArray(size * size)
        for (y in 0 until size) {
            val row = y * size
            for (x in 0 until size) {
                pixels[row + x] = if (matrix.get(x, y)) Color.BLACK else Color.WHITE
            }
        }
        return Bitmap.createBitmap(pixels, size, size, Bitmap.Config.ARGB_8888)
    }

    fun decode(bitmap: Bitmap?): String? {
        if (bitmap == null) return null
        return try {
            val source = BitmapLuminanceSource(bitmap)
            val binary = BinaryBitmap(HybridBinarizer(source))
            QRCodeReader().decode(
                binary,
                mapOf(DecodeHintType.CHARACTER_SET to "UTF-8"),
            ).text
        } catch (e: Exception) {
            null
        }
    }

    /** Luminance source over an Android bitmap (ZXing seam). */
    class BitmapLuminanceSource(bitmap: Bitmap) : LuminanceSource(
        bitmap.width,
        bitmap.height,
    ) {
        private val pixels: IntArray = IntArray(bitmap.width * bitmap.height).also { out ->
            bitmap.getPixels(out, 0, bitmap.width, 0, 0, bitmap.width, bitmap.height)
        }

        override fun getRow(y: Int, row: ByteArray?): ByteArray {
            val out = if (row != null && row.size >= width) row else ByteArray(width)
            val base = y * width
            for (x in 0 until width) {
                out[x] = luminance(pixels[base + x]).toByte()
            }
            return out
        }

        override fun getMatrix(): ByteArray {
            val out = ByteArray(width * height)
            for (i in pixels.indices) {
                out[i] = luminance(pixels[i]).toByte()
            }
            return out
        }

        private fun luminance(argb: Int): Int {
            val r = (argb shr 16) and 0xFF
            val g = (argb shr 8) and 0xFF
            val b = argb and 0xFF
            return (299 * r + 587 * g + 114 * b) / 1000
        }
    }
}
