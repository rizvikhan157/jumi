// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/TextInput.kt: package renamed; AndroidScreen field/clipboard/ascii-key machinery replaced by seated typeAndVerify over a TextField adapter on ScreenPort; tap-to-focus, secret write-once and readback hints kept, clipboard/webview replace paths deferred to ClipboardInput fail-closed seam; this header added.

package dev.jumi.voice.phonecontrol.mika


import kotlinx.coroutines.runBlocking

/**
 * Typed text entry over the seated [ScreenPort], verified by the seated
 * [typeAndVerify] readback loop. The sync [TextField] cache is refreshed in
 * [settle] from a fresh snapshot; writes go through port.typeText (which is
 * permission-gated and blocks password nodes in JumiScreenPort). Secret
 * fields write once with no readback retry, matching upstream.
 */
internal class JumiTextInput(private val port: ScreenPort) {

    private class PortTextField(
        val input: JumiTextInput,
        val ref: String?,
        val snapshotId: String?,
        @Volatile var cached: String?,
        val placeholder: String?,
    ) : TextField {
        override fun read(): String? = cached
        override fun write(text: String): Boolean = input.writeViaPort(ref, snapshotId, text)
    }

    internal fun writeViaPort(ref: String?, snapshotId: String?, text: String): Boolean =
        runBlocking { port.typeText(ref, snapshotId, text) } is ActionResult.Ok

    internal suspend fun typeField(
        snapshot: ScreenSnapshot,
        ref: String?,
        text: String,
        tapToFocus: Boolean = true,
    ): ActionResult {
        val found = when (val f = findEditable(snapshot, ref)) {
            is FieldResult.Found -> f.element
            is FieldResult.Missing -> return ActionResult.Failed(f.reason)
        }
        if (!found.focused && tapToFocus) {
            val tapped = port.tapRef(found.ref, snapshot.snapshotId)
            if (tapped is ActionResult.Failed && tapped.reason == FIELD_NO_FOCUS) {
                return tapped
            }
        }
        val field = PortTextField(this, found.ref, snapshot.snapshotId, found.name, found.placeholder)
        val verification = typeAndVerify(
            field = field,
            text = text,
            attempts = 2,
            settle = {
                val now = port.snapshot()
                field.cached = findEditable(now, found.ref).let {
                    (it as? FieldResult.Found)?.element?.name
                } ?: now.elements.firstOrNull { e -> e.ref == found.ref }?.name
            },
            secret = found.secret,
        )
        return when (verification) {
            Verification.MATCH -> ActionResult.Ok(verification = Verification.MATCH)
            Verification.UNKNOWN -> ActionResult.Ok(verification = Verification.UNKNOWN)
            Verification.MISMATCH -> ActionResult.Failed("readback_mismatch", hint = "text did not stick; field may need tap-to-focus or paste path")
        }
    }

    internal suspend fun clearField(snapshot: ScreenSnapshot, ref: String?): ActionResult =
        typeField(snapshot, ref, "")
}
