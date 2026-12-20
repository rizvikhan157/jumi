package dev.jumi.voice

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Owner relay bearer token at rest: AES-256-GCM under an
 * AndroidKeyStore key (alias `jumi_relay_token_v1`, no user
 * authentication required so relay sync can run in the background
 * after the owner saved the token once in the relay panel). The
 * stored value is Base64(IV || ciphertext+tag) in the existing
 * `jumi_relay` prefs next to the endpoint; the plaintext token
 * itself is never written to prefs, logs, chat or status, and
 * [load] returns "" on any failure (fail-closed: the v3 relay
 * then refuses mailbox ops until the owner re-saves a token).
 *
 * No biometric gate here by design: this token only unlocks the
 * owner's own relay mailbox of already-E2E-encrypted envelopes,
 * it is not a durable account secret. Account passwords/API keys
 * stay on the biometric-bound custody key in the custody helper.
 */
object RelayTokenStore {
    private const val PREFS = "jumi_relay"
    private const val KEY_TOKEN_ENC = "token_enc"
    private const val KEY_ALIAS = "jumi_relay_token_v1"
    private const val IV_BYTES = 12
    private const val GCM_TAG_BITS = 128

    @Volatile
    private var cachedKey: SecretKey? = null

    private fun secretKey(): SecretKey {
        cachedKey?.let { return it }
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getEntry(KEY_ALIAS, null) as? KeyStore.SecretKeyEntry)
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
            KEY_ALIAS,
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

    /** Encrypt and store [token]; a blank token clears the stored one. */
    fun save(context: Context, token: String) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val trimmed = token.trim()
        if (trimmed.isEmpty()) {
            prefs.edit().remove(KEY_TOKEN_ENC).apply()
            return
        }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        val sealed = cipher.iv + cipher.doFinal(trimmed.toByteArray(Charsets.UTF_8))
        prefs.edit()
            .putString(KEY_TOKEN_ENC, Base64.encodeToString(sealed, Base64.NO_WRAP))
            .apply()
    }

    /** Decrypted token, or "" when unset/undecryptable (fail-closed). */
    fun load(context: Context): String {
        return try {
            val stored = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_TOKEN_ENC, "").orEmpty()
            if (stored.isEmpty()) {
                ""
            } else {
                val sealed = Base64.decode(stored, Base64.NO_WRAP)
                if (sealed.size > IV_BYTES) {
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
                    String(plain, Charsets.UTF_8)
                } else {
                    ""
                }
            }
        } catch (t: Throwable) {
            ""
        }
    }

    /** Forget the stored token (relay returns to fail-closed). */
    fun clear(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(KEY_TOKEN_ENC).apply()
    }
}
