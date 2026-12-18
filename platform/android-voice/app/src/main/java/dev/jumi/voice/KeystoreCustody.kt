package dev.jumi.voice

import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.Context
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.CancellationSignal
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Slice 104: Android Keystore-backed custody behind BiometricPrompt.
 *
 * This supersedes the Slice 99/103 "NOT registered" state. The three
 * owner decisions were CLOSED on 18 Dec 2026 (per-use biometric-bound
 * unlock; backup loss accepted with a loud warning, no recovery
 * passphrase in v1; site-bound service login + API key only, bank /
 * non-Google email password / SSN stay refused), and this helper now
 * carries the flow those decisions require:
 *
 *  - an AES-256-GCM AndroidKeyStore key with
 *    setUserAuthenticationRequired(true) and
 *    setInvalidatedByBiometricEnrollment(true);
 *  - framework [BiometricPrompt] (no new dependency, so the bundled
 *    third-party notices stay byte-identical) with a CryptoObject
 *    around a freshly prepared cipher;
 *  - an app-private JSON store file (ciphertext only, in filesDir)
 *    for handle -> kind/site/ciphertext entries;
 *  - custodyEncrypt/custodyDecrypt bridge methods that refuse
 *    (`custody_not_authenticated`) unless a biometric-authenticated
 *    cipher is stashed and fresh. The Python adapter fails closed
 *    on that refusal, so no durable secret is stored without a
 *    per-use biometric unlock.
 *
 * Both Kotlin hosts create one singleton via [KeystoreCustodyHolder]
 * and pass it to Python `configure_storage` as the custody bridge;
 * the Python shipped registry registers it honestly (available only
 * when the key exists and a strong biometric is usable). Host test
 * installs without a bridge keep the honest `no_secure_custody`
 * refusal. This code is compile/CI verified here; on-device proof
 * on a real Pixel/second phone is still later, by the owner.
 * No plaintext, handle or ciphertext ever reaches chat, audit or
 * status surfaces.
 */
class KeystoreCustody(
    private val storeDir: File? = null,
    initialContext: Context? = null,
    private val keyAlias: String = "jumi_custody_v1",
) {
    @Volatile
    private var appContext: Context? = initialContext?.applicationContext

    private val storeLock = Any()

    @Volatile
    private var cachedKey: SecretKey? = null

    // One-shot authenticated cipher stash. Set only from a successful
    // BiometricPrompt AuthenticationResult; consumed on first use.
    private var pendingCipher: Cipher? = null
    private var pendingMode: Int = 0
    private var pendingAtMs: Long = 0L

    fun bindContext(context: Context) {
        appContext = context.applicationContext
    }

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
            // Owner decision closed 18 Dec 2026: per-use biometric-
            // bound unlock. A key created before this spec change
            // keeps its old parameters; the alias is only generated
            // fresh on first use.
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)
            .build()
        generator.init(spec)
        val generated = generator.generateKey()
        cachedKey = generated
        return generated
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

    // -- biometric probe -------------------------------------------------

    /** True when the AndroidKeyStore key can be obtained/created. */
    fun custodyKeystoreBacked(): Boolean = try {
        secretKey()
        true
    } catch (t: Throwable) {
        false
    }

    /** True only for a usable strong biometric (framework probe). */
    @SuppressLint("NewApi")
    fun custodyBiometricAvailable(): Boolean {
        val context = appContext ?: return false
        return try {
            when {
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q -> {
                    val manager = context.getSystemService(BiometricManager::class.java)
                        ?: return false
                    // BIOMETRIC_STRONG value (0x000F); the named
                    // Authenticators constant exists from API 30.
                    val authenticators =
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                            BiometricManager.Authenticators.BIOMETRIC_STRONG
                        } else {
                            15
                        }
                    manager.canAuthenticate(authenticators) ==
                        BiometricManager.BIOMETRIC_SUCCESS
                }
                Build.VERSION.SDK_INT >= Build.VERSION_CODES.P -> {
                    val keyguard = context.getSystemService(KeyguardManager::class.java)
                    keyguard?.isDeviceSecure == true
                }
                else -> false
            }
        } catch (t: Throwable) {
            false
        }
    }

    // -- authenticated cipher stash --------------------------------------

    @Synchronized
    private fun stashCipher(cipher: Cipher, mode: Int) {
        pendingCipher = cipher
        pendingMode = mode
        pendingAtMs = System.currentTimeMillis()
    }

    /**
     * Bridge encrypt: requires a fresh biometric-authenticated
     * encrypt cipher (see [authenticateForEncrypt]). Returns base64
     * of IV || ciphertext+tag. Throws custody_not_authenticated
     * otherwise; Python fails closed on that.
     */
    fun custodyEncrypt(value: String): String {
        val cipher = takeCipherForMode(Cipher.ENCRYPT_MODE)
        val payload = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(payload, Base64.NO_WRAP)
    }

    /**
     * Bridge decrypt: requires a fresh biometric-authenticated
     * decrypt cipher prepared for this payload (see
     * [authenticateForDecrypt]). Returns the plaintext string.
     */
    fun custodyDecrypt(ciphertextB64: String): String {
        val raw = Base64.decode(ciphertextB64, Base64.NO_WRAP)
        require(raw.size > IV_BYTES) { "custody payload too short" }
        val cipher = takeCipherForMode(Cipher.DECRYPT_MODE)
        val plain = cipher.doFinal(raw.copyOfRange(IV_BYTES, raw.size))
        return plain.toString(Charsets.UTF_8)
    }

    @Synchronized
    private fun takeCipherForMode(mode: Int): Cipher {
        val cipher = pendingCipher
        val stashedMode = pendingMode
        val fresh = System.currentTimeMillis() - pendingAtMs in 0..AUTH_STALE_MS
        pendingCipher = null
        pendingMode = 0
        pendingAtMs = 0L
        if (cipher == null || !fresh || stashedMode != mode) {
            throw IllegalStateException("custody_not_authenticated")
        }
        return cipher
    }

    // -- BiometricPrompt flows -------------------------------------------

    fun prepareEncryptCipher(): Cipher {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        return cipher
    }

    fun prepareDecryptCipher(ciphertextB64: String): Cipher {
        val raw = Base64.decode(ciphertextB64, Base64.NO_WRAP)
        require(raw.size > IV_BYTES) { "custody payload too short" }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(
            Cipher.DECRYPT_MODE,
            secretKey(),
            GCMParameterSpec(GCM_TAG_BITS, raw.copyOfRange(0, IV_BYTES)),
        )
        return cipher
    }

    @SuppressLint("NewApi")
    fun authenticateForEncrypt(
        activity: android.app.Activity,
        title: String,
        subtitle: String,
        onSuccess: () -> Unit,
        onError: (String) -> Unit,
    ) {
        authenticate(
            activity, title, subtitle,
            prepared = { prepareEncryptCipher() },
            mode = Cipher.ENCRYPT_MODE,
            onSuccess = onSuccess,
            onError = onError,
        )
    }

    @SuppressLint("NewApi")
    fun authenticateForDecrypt(
        activity: android.app.Activity,
        title: String,
        subtitle: String,
        ciphertextB64: String,
        onSuccess: () -> Unit,
        onError: (String) -> Unit,
    ) {
        authenticate(
            activity, title, subtitle,
            prepared = { prepareDecryptCipher(ciphertextB64) },
            mode = Cipher.DECRYPT_MODE,
            onSuccess = onSuccess,
            onError = onError,
        )
    }

    @SuppressLint("NewApi")
    private fun authenticate(
        activity: android.app.Activity,
        title: String,
        subtitle: String,
        prepared: () -> Cipher,
        mode: Int,
        onSuccess: () -> Unit,
        onError: (String) -> Unit,
    ) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) {
            onError("biometric_unavailable")
            return
        }
        val cipher = try {
            prepared()
        } catch (t: Throwable) {
            onError("custody_prepare_failed")
            return
        }
        val executor = activity.mainExecutor
        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(
                result: BiometricPrompt.AuthenticationResult,
            ) {
                val authenticated = result.cryptoObject?.cipher ?: cipher
                stashCipher(authenticated, mode)
                onSuccess()
            }

            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                synchronized(this@KeystoreCustody) {
                    pendingCipher = null
                    pendingMode = 0
                    pendingAtMs = 0L
                }
                onError(
                    if (errorCode == BiometricPrompt.BIOMETRIC_ERROR_CANCELED ||
                        errorCode == BiometricPrompt.BIOMETRIC_ERROR_USER_CANCELED ||
                        errorCode == ERROR_NEGATIVE_BUTTON
                    ) {
                        "biometric_cancelled"
                    } else {
                        "biometric_error"
                    }
                )
            }

            override fun onAuthenticationFailed() {
                // Prompt stays open for a retry; nothing stashed.
            }
        }
        try {
            // Framework android.hardware.biometrics.BiometricPrompt
            // (API 28+) uses its Builder + authenticate(CryptoObject,
            // CancellationSignal, Executor, callback) surface - the
            // PromptInfo/constructor surface is the AndroidX-dialog
            // API and is deliberately not used here (no new dependency).
            val builder = BiometricPrompt.Builder(activity)
                .setTitle(title)
                .setSubtitle(subtitle)
                .setNegativeButton("Cancel", executor, android.content.DialogInterface.OnClickListener { _, _ -> })
                .setConfirmationRequired(true)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                builder.setAllowedAuthenticators(
                    BiometricManager.Authenticators.BIOMETRIC_STRONG
                )
            }
            val prompt = builder.build()
            prompt.authenticate(
                BiometricPrompt.CryptoObject(cipher),
                CancellationSignal(),
                executor,
                callback,
            )
        } catch (t: Throwable) {
            onError("biometric_unavailable")
        }
    }

    // -- app-private ciphertext store ------------------------------------

    private fun storeFile(): File? {
        val dir = storeDir ?: return null
        return File(dir, STORE_NAME)
    }

    private fun loadStore(): JSONObject {
        val file = storeFile() ?: return JSONObject()
        return try {
            if (file.exists() && file.length() > 0) {
                JSONObject(file.readText())
            } else {
                JSONObject()
            }
        } catch (t: Throwable) {
            JSONObject()
        }
    }

    private fun saveStore(root: JSONObject): Boolean {
        val dir = storeDir ?: return false
        val file = storeFile() ?: return false
        return try {
            dir.mkdirs()
            val tmp = File(dir, "$STORE_NAME.tmp")
            tmp.writeText(root.toString())
            if (!tmp.renameTo(file)) {
                file.writeText(root.toString())
                tmp.delete()
            }
            true
        } catch (t: Throwable) {
            false
        }
    }

    fun custodyStore(handle: String, kind: String, site: String, ciphertextB64: String): Boolean {
        if (handle.isBlank() || kind.isBlank() || site.isBlank() || ciphertextB64.isBlank()) {
            return false
        }
        synchronized(storeLock) {
            val root = org.json.JSONObject()
            val existing = loadStore()
            root.put("entries", existing.optJSONObject("entries") ?: org.json.JSONObject())
            val entries = root.getJSONObject("entries")
            val entry = org.json.JSONObject()
            entry.put("kind", kind)
            entry.put("site", site)
            entry.put("ciphertext", ciphertextB64)
            entries.put(handle, entry)
            return saveStore(root)
        }
    }

    fun custodyLoad(handle: String): String? {
        if (handle.isBlank()) return null
        synchronized(storeLock) {
            val entries = loadStore().optJSONObject("entries") ?: return null
            val entry = entries.optJSONObject(handle) ?: return null
            val ciphertext = entry.optString("ciphertext", "")
            return ciphertext.ifBlank { null }
        }
    }

    // Slice 105: metadata-only vault listing for the owner's
    // custody panel. Returns a JSON array of handle/kind/site
    // rows; ciphertext is never included.
    fun custodyListEntriesJson(): String {
        synchronized(storeLock) {
            val entries = loadStore().optJSONObject("entries") ?: JSONObject()
            val rows = JSONArray()
            val keys = entries.keys()
            while (keys.hasNext()) {
                val handle = keys.next()
                val entry = entries.optJSONObject(handle) ?: continue
                val row = JSONObject()
                row.put("handle", handle)
                row.put("kind", entry.optString("kind", ""))
                row.put("site", entry.optString("site", ""))
                rows.put(row)
            }
            return rows.toString()
        }
    }

    fun custodyDelete(handle: String): Boolean {
        if (handle.isBlank()) return false
        synchronized(storeLock) {
            val root = JSONObject()
            val existing = loadStore()
            root.put("entries", existing.optJSONObject("entries") ?: JSONObject())
            val entries = root.getJSONObject("entries")
            if (!entries.has(handle)) return false
            entries.remove(handle)
            return saveStore(root)
        }
    }

    private companion object {
        const val IV_BYTES = 12
        const val GCM_TAG_BITS = 128
        const val STORE_NAME = "jumi-custody-store.json"
        const val AUTH_STALE_MS = 60_000L
        const val ERROR_NEGATIVE_BUTTON = 13
    }
}

/** Single process-wide custody instance shared by both hosts. */
object KeystoreCustodyHolder {
    @Volatile
    private var instance: KeystoreCustody? = null

    @Synchronized
    fun getOrCreate(storeDir: File, appContext: Context): KeystoreCustody {
        instance?.let { return it }
        val created = KeystoreCustody(storeDir, appContext.applicationContext)
        instance = created
        return created
    }

    fun instance(): KeystoreCustody? = instance
}
