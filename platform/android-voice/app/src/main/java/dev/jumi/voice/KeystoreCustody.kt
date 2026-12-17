package dev.jumi.voice

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Slice 99: Android Keystore-backed custody helper (NOT registered).
 *
 * This is the real Keystore path behind the Slice 95 custody
 * contract (secure_custody.py): an AES-256-GCM key held by the
 * AndroidKeyStore, encrypt/decrypt for durable secret bytes. It is
 * deliberately NOT registered as a Python CustodyBackend in this
 * slice, and durable secrets stay refused `no_secure_custody`:
 *
 *  - the three owner decisions are still OPEN (per-use/biometric
 *    vs session unlock; backup loss vs recovery passphrase; allowed
 *    secret types - proposed site-bound service login + API key
 *    only, bank / non-Google email password / SSN stay refused);
 *  - no device run has proven this code on a real AndroidKeyStore
 *    yet (no Pixel/device claim), so registering it would be a
 *    fake-custody claim the owner explicitly forbade.
 *
 * When the owner closes the decisions, registration is a one-line
 * host act behind secureCustodyStatus(); until then this helper is
 * compile-verified only by the APK builds. No motion, no UI surface.
 */
class KeystoreCustody(
    private val keyAlias: String = "jumi_custody_v1",
) {
    private fun secretKey(): SecretKey {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getEntry(keyAlias, null) as? KeyStore.SecretKeyEntry)
            ?.secretKey
            ?.let { return it }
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
        return generator.generateKey()
    }

    /** Encrypts [plaintext]; returns IV (12 bytes) || ciphertext+tag. */
    fun encrypt(plaintext: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        return cipher.iv + cipher.doFinal(plaintext)
    }

    /** Decrypts bytes produced by [encrypt]; throws on any mismatch. */
    fun decrypt(ivAndCiphertext: ByteArray): ByteArray {
        require(ivAndCiphertext.size > IV_BYTES) { "custody payload too short" }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(
            Cipher.DECRYPT_MODE,
            secretKey(),
            GCMParameterSpec(GCM_TAG_BITS, ivAndCiphertext.copyOfRange(0, IV_BYTES)),
        )
        return cipher.doFinal(ivAndCiphertext.copyOfRange(IV_BYTES, ivAndCiphertext.size))
    }

    private companion object {
        const val IV_BYTES = 12
        const val GCM_TAG_BITS = 128
    }
}
