package dev.jumi.voice

import android.Manifest
import android.app.role.RoleManager
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

/**
 * Settings and status screen for Always-Ready Voice.
 *
 * Shows exactly one of the mandated states and offers: enable/disable, microphone
 * pause/resume, and "set Jumi as the system assistant". The microphone permission is
 * requested only when the user enables the feature.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var prefs: JumiPrefs
    private lateinit var stateText: TextView
    private lateinit var toggleButton: Button
    private lateinit var pauseButton: Button
    private lateinit var assistantButton: Button
    private lateinit var languageButton: Button

    private val micPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) {
                prefs.alwaysReadyEnabled = true
                JumiMicForegroundService.start(this)
            } else {
                prefs.alwaysReadyEnabled = false
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                Toast.makeText(this, R.string.permission_rationale, Toast.LENGTH_LONG).show()
            }
            refresh()
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = JumiPrefs(this)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 64, 48, 48)
        }
        val title = TextView(this).apply {
            text = getString(R.string.always_ready_title)
            textSize = 24f
        }
        val subtitle = TextView(this).apply {
            text = getString(R.string.always_ready_subtitle)
            textSize = 14f
            setPadding(0, 8, 0, 24)
        }
        stateText = TextView(this).apply { textSize = 18f }
        toggleButton = Button(this).apply { setOnClickListener { onToggle() } }
        pauseButton = Button(this).apply { setOnClickListener { onPauseResume() } }
        assistantButton = Button(this).apply {
            text = getString(R.string.set_as_assistant)
            setOnClickListener { requestAssistantRole() }
        }
        languageButton = Button(this).apply { setOnClickListener { onSwitchLanguage() } }
        val languageHint = TextView(this).apply {
            text = getString(R.string.language_switch_hint)
            textSize = 12f
            setPadding(0, 16, 0, 0)
        }
        root.addView(title)
        root.addView(subtitle)
        root.addView(stateText)
        root.addView(toggleButton)
        root.addView(pauseButton)
        root.addView(assistantButton)
        root.addView(languageButton)
        root.addView(languageHint)
        setContentView(root)

        JumiStateHolder.observe { refresh() }
        refresh()
    }

    private fun onToggle() {
        if (prefs.alwaysReadyEnabled) {
            prefs.alwaysReadyEnabled = false
            JumiMicForegroundService.stop(this)
            JumiStateHolder.set(JumiState.OFF)
            refresh()
            return
        }
        if (hasMicPermission()) {
            prefs.alwaysReadyEnabled = true
            JumiMicForegroundService.start(this)
            refresh()
        } else {
            micPermission.launch(Manifest.permission.RECORD_AUDIO)
        }
    }

    private fun onPauseResume() {
        if (prefs.microphonePaused) {
            prefs.microphonePaused = false
            JumiMicForegroundService.start(this)
        } else {
            prefs.microphonePaused = true
            val i = Intent(this, JumiMicForegroundService::class.java)
                .setAction(JumiMicForegroundService.ACTION_PAUSE)
            startService(i)
        }
        refresh()
    }

    /**
     * Switches the offline ASR language between the two models actually shipped.
     * Only languages in [JumiAsr.SUPPORTED] are offered — no language is listed
     * that has no verified model behind it.
     */
    private fun onSwitchLanguage() {
        val next = if (prefs.responseLanguage == "bn") "en" else "bn"
        if (next !in JumiAsr.SUPPORTED) return
        prefs.responseLanguage = next
        refresh()
    }

    private fun requestAssistantRole() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val rm = getSystemService(RoleManager::class.java)
            if (rm.isRoleAvailable(RoleManager.ROLE_ASSISTANT) &&
                !rm.isRoleHeld(RoleManager.ROLE_ASSISTANT)
            ) {
                startActivity(rm.createRequestRoleIntent(RoleManager.ROLE_ASSISTANT))
                prefs.assistantRoleRequested = true
                return
            }
        }
        // Fallback: open the system assistant settings screen.
        startActivity(Intent(Settings.ACTION_VOICE_INPUT_SETTINGS))
    }

    private fun hasMicPermission(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED

    private fun refresh() {
        stateText.text = "State: ${JumiStateHolder.state.label}"
        toggleButton.text = if (prefs.alwaysReadyEnabled) {
            "Disable Always-Ready Voice"
        } else {
            getString(R.string.enable_always_ready)
        }
        pauseButton.text = if (prefs.microphonePaused) {
            getString(R.string.resume_microphone)
        } else {
            getString(R.string.pause_microphone)
        }
        languageButton.text = if (prefs.responseLanguage == "en") {
            getString(R.string.language_english)
        } else {
            getString(R.string.language_bangla)
        }
    }

    override fun onDestroy() {
        JumiStateHolder.remove { refresh() }
        super.onDestroy()
    }
}
