package dev.jumi.voice

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Slice 99/103: Android Keystore-backed custody helper (NOT registered).
 *
 * This is the real Keystore path behind the Slice 95 custody
 * contract (secure_custody.py): an AES-256-GCM key held by the
 * AndroidKeyStore, encrypt/decrypt for durable secret bytes. It is
 * deliberately NOT registered as a Python CustodyBackend yet, and
 * durable secrets stay refused `no_secure_custody`:
 *
 *  - the three owner decisions were CLOSED on 18 Dec 2026 by the
 *    owner's completion order (per-use biometric-bound unlock;
 *    backup loss accepted with a loud warning, no recovery
 *    passphrase in v1; allowed secret types site-bound service
 *    login + API key only, bank / non-Google email password / SSN
 *    stay refused) - and this key spec now encodes the per-use
 *    biometric choice;
 *  - but no device run has proven this code on a real
 *    AndroidKeyStore yet (no Pixel/device claim), and a
 *    user-authentication-required key needs a BiometricPrompt
 *    crypto flow around decrypt that is not wired here, so
 *    registering it now would be a fake-custody claim the owner
 *    explicitly forbade.
 *
 * Registration stays a host act behind secureCustodyStatus() after
 * the BiometricPrompt flow exists and is proven on a device; until
 * then this helper is compile-verified only by the APK builds. No
 * motion, no UI surface.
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
            // Slice 103: owner decision closed 18 Dec 2026 - per-use
            // biometric-bound unlock. A key created before this spec
            // change keeps its old parameters; the alias is only
            // generated fresh on first use, before any registration.
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)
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
