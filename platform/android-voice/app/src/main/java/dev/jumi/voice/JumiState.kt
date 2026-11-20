package dev.jumi.voice

/**
 * The single source of truth for the Always-Ready Voice UI state.
 *
 * The UI must never display [READY] unless the detector is genuinely armed and the
 * microphone permission is granted. See docs/ALWAYS_READY_VOICE_REQUIREMENTS.md.
 */
enum class JumiState {
    OFF,            // feature disabled by the user
    SETTING_UP,     // enabling / loading the wake-word model
    READY,          // armed, waiting for the wake phrase
    LIMITED,        // device cannot meet the screen-off requirement via supported paths
    LISTENING,      // wake phrase detected, capturing a command
    PROCESSING,     // transcript is being planned/executed
    NEEDS_APPROVAL, // a sensitive action is waiting for fresh local confirmation
    PAUSED,         // user paused the microphone
    UNAVAILABLE;    // permission revoked / assistant role removed / detector denied

    val label: String
        get() = when (this) {
            OFF -> "Off"
            SETTING_UP -> "Setting up"
            READY -> "Ready"
            LIMITED -> "Limited on this device"
            LISTENING -> "Listening"
            PROCESSING -> "Processing"
            NEEDS_APPROVAL -> "Needs approval"
            PAUSED -> "Paused"
            UNAVAILABLE -> "Unavailable"
        }
}

/** Process-wide observable state holder (kept deliberately tiny). */
object JumiStateHolder {
    @Volatile
    var state: JumiState = JumiState.OFF
        private set

    private val listeners = mutableSetOf<(JumiState) -> Unit>()

    fun set(newState: JumiState) {
        state = newState
        synchronized(listeners) { listeners.toList() }.forEach { it(newState) }
    }

    fun observe(listener: (JumiState) -> Unit) {
        synchronized(listeners) { listeners.add(listener) }
        listener(state)
    }

    fun remove(listener: (JumiState) -> Unit) {
        synchronized(listeners) { listeners.remove(listener) }
    }
}
