package dev.jumi.voice

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Host snapshot-encryption bridge: AndroidKeyStore AES-256-GCM for
 * the shared-books snapshot envelope, used by Python only when the
 * Chaquopy `cryptography` wheel cannot load on this device/build
 * (missing or refused .so). The Keystore key never leaves the
 * device and is never exported to Python; Python keeps owning the
 * envelope JSON. Encryption returns Base64(IV || ciphertext+tag)
 * with a Keystore-generated IV per call (randomized encryption
 * stays on); Python splits the IV back out into the envelope's
 * nonce field, so nonce uniqueness is the Keystore's job.
 *
 * No user authentication is required on this key: snapshot saves
 * happen in the background (lifecycle flushes) where a biometric
 * prompt per save would be unusable. The key is therefore weaker
 * than the biometric-bound custody key in the custody helper by
 * design - it protects the snapshot at rest against file/backup
 * extraction on a locked device profile, same threat class as the
 * slice-63 app-private key file it replaces when the wheel is
 * absent. Secrets that need per-use biometric unlock stay on the
 * custody key, never here.
 *
 * Bridge protocol called from Python (base64 text in/out; any
 * failure raises, which Python converts to its generic
 * fail-closed snapshot refusal - no plaintext fallback write):
 *  - snapshot_bridge_available(): Boolean
 *  - snapshot_encrypt_b64(plainB64): packedB64 = IV(12) || ct+tag
 *  - snapshot_decrypt_b64(packedB64): plainB64
 * Plaintext and ciphertext are never logged.
 */
class SnapshotKeystoreBridge(
    private val keyAlias: String = "jumi_snapshot_v1",
) {
    @Volatile
    private var cachedKey: SecretKey? = null

    private fun secretKey(): SecretKey {
        cachedKey?.let { return it }
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getEntry(keyAlias, null) as? KeyStore.SecretKeyEntry)
            ?.secretKey
            ?.let {
                cachedKey = it
                return it
            }
        val generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES,
            "AndroidKeyStore",
        )
        val spec = KeyGenParameterSpec.Builder(
            keyAlias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        generator.init(spec)
        val generated = generator.generateKey()
        cachedKey = generated
        return generated
    }

    /** True when the AndroidKeyStore key can be obtained/created. */
    fun snapshot_bridge_available(): Boolean = try {
        secretKey()
        true
    } catch (t: Throwable) {
        false
    }

    /** AES-256-GCM encrypt; returns Base64(IV || ciphertext+tag). */
    fun snapshot_encrypt_b64(plainB64: String): String {
        val plain = Base64.decode(plainB64, Base64.NO_WRAP)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        val sealed = cipher.iv + cipher.doFinal(plain)
        return Base64.encodeToString(sealed, Base64.NO_WRAP)
    }

    /** AES-256-GCM decrypt of Base64(IV || ct+tag); returns plain b64. */
    fun snapshot_decrypt_b64(packedB64: String): String {
        val sealed = Base64.decode(packedB64, Base64.NO_WRAP)
        require(sealed.size > IV_BYTES + GCM_TAG_BITS / 8) {
            "ciphertext too short"
        }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(
            Cipher.DECRYPT_MODE,
            secretKey(),
            GCMParameterSpec(
                GCM_TAG_BITS,
                sealed.copyOfRange(0, IV_BYTES),
            ),
        )
        val plain = cipher.doFinal(
            sealed.copyOfRange(IV_BYTES, sealed.size)
        )
        return Base64.encodeToString(plain, Base64.NO_WRAP)
    }

    private companion object {
        const val IV_BYTES = 12
        const val GCM_TAG_BITS = 128
    }
}
