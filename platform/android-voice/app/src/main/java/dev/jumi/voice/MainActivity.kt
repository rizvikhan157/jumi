package dev.jumi.voice

import android.Manifest
import android.app.role.RoleManager
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.graphics.drawable.GradientDrawable
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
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
 *
 * ## M4 fix - the missing transcript area
 *
 * The reported bug included "there is no visible transcript area in the current UI".
 * The session computed a transcript but the Activity never saw it. This screen now
 * renders [JumiTranscriptLog]: the last thing Jumi heard, the last thing it said,
 * the last error, and a scrolling pipeline event list. That makes the whole
 * Microphone -> ASR -> Brain -> Response -> TTS chain observable on the device
 * without needing a logcat session.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var prefs: JumiPrefs
    private lateinit var stateText: TextView
    private lateinit var heardText: TextView
    private lateinit var saidText: TextView
    private lateinit var errorText: TextView
    private lateinit var eventsText: TextView
    private lateinit var toggleButton: Button
    private lateinit var pauseButton: Button
    private lateinit var assistantButton: Button
    private lateinit var languageButton: Button
    private lateinit var testButton: Button
    private lateinit var roleText: TextView
    private lateinit var kwsTestButton: Button
    private lateinit var kwsTestText: TextView
    private lateinit var micStatusText: TextView
    private lateinit var batteryText: TextView
    private lateinit var batteryButton: Button
    private lateinit var noticesButton: Button
    private lateinit var sharedProjectsButton: Button
    private lateinit var greetingText: TextView
    private lateinit var todayText: TextView
    private lateinit var yourDataText: TextView
    private lateinit var permissionsHomeText: TextView
    private lateinit var memoryHomeText: TextView
    private lateinit var permissionActionText: TextView
    private lateinit var memoryEntriesText: TextView
    // Slice 66: chat-first shell fields (Grok-clean minimal chrome).
    private lateinit var chatColumn: LinearLayout
    private lateinit var chatScroll: ScrollView
    private lateinit var chatInput: EditText
    private var chatBridge: JumiCoreBridge? = null
    private var pendingChatToken: String? = null

    private val transcriptListener: (List<JumiTranscriptLog.Entry>) -> Unit = { renderLog(it) }
    private val stateListener: (JumiState) -> Unit = { refresh() }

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

    private val notificationPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { /* optional */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = JumiPrefs(this)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 64, 48, 48)
            // Slice 66: pure-black tokens (single source in
            // res/values/colors.xml). This panel now sits below the
            // chat in one scroll - details on demand, chat first.
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
        }
        val title = TextView(this).apply {
            text = getString(R.string.always_ready_title)
            textSize = 24f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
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
        // Assistant-role diagnostic. The user cannot run adb, so the app must be
        // able to say for itself whether Android has granted the assistant role.
        // This is the on-device evidence that the picker fix worked.
        roleText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 12, 0, 4)
        }
        languageButton = Button(this).apply { setOnClickListener { onSwitchLanguage() } }
        testButton = Button(this).apply {
            text = getString(R.string.test_voice)
            setOnClickListener { onTestVoice() }
        }

        // --- wake-word detector self-test (new) ------------------------------
        // Listens to the REAL microphone and reports whether "Hey Jumi" was
        // detected. This is the on-device proof that the capture path works,
        // independent of whether the assistant role is currently healthy.
        kwsTestButton = Button(this).apply {
            text = getString(R.string.kws_selftest)
            setOnClickListener { onKwsSelfTest() }
        }
        kwsTestText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 8, 0, 4)
        }

        // --- live microphone diagnostics (new) -------------------------------
        micStatusText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 12, 0, 4)
        }
        batteryText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 4, 0, 4)
        }
        batteryButton = Button(this).apply {
            text = getString(R.string.battery_fix)
            setOnClickListener { onFixBattery() }
        }

        // Slice 5: read-only in-app third-party notices screen.
        noticesButton = Button(this).apply {
            text = getString(R.string.third_party_notices_button)
            setOnClickListener { onOpenNotices() }
        }

        // Slice 59: shared-project / pairing caller screen.
        sharedProjectsButton = Button(this).apply {
            text = getString(R.string.shared_projects_button)
            setOnClickListener { onOpenSharedProjects() }
        }

        // --- transcript area (new) -------------------------------------------
        val transcriptHeader = TextView(this).apply {
            text = getString(R.string.transcript_header)
            textSize = 16f
            setPadding(0, 32, 0, 8)
        }
        heardText = TextView(this).apply {
            textSize = 14f
            setPadding(0, 4, 0, 4)
        }
        saidText = TextView(this).apply {
            textSize = 14f
            setPadding(0, 4, 0, 4)
        }
        errorText = TextView(this).apply {
            textSize = 14f
            setPadding(0, 4, 0, 4)
        }
        eventsText = TextView(this).apply {
            textSize = 12f
            setPadding(0, 8, 0, 0)
        }
        val eventsScroll = ScrollView(this).apply {
            addView(eventsText)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 600
            )
        }

        val languageHint = TextView(this).apply {
            text = getString(R.string.language_switch_hint)
            textSize = 12f
            setPadding(0, 16, 0, 0)
        }

        // Slice 61: outcome-first home. Greeting, Today outcomes and
        // the Projects / Jumi Network / Memory entries come FIRST;
        // the voice settings and the transcript diagnostics below
        // stay reachable but are no longer the default view. Every
        // count and text block is fetched from the host-only
        // `ui_home_status` surface - nothing is invented here, and
        // an empty Today shows the honest empty string.
        greetingText = TextView(this).apply {
            text = greetingForHour()
            textSize = 22f
            setPadding(0, 0, 0, 4)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val questionText = TextView(this).apply {
            text = getString(R.string.home_question)
            textSize = 16f
            setPadding(0, 0, 0, 16)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val todayHeader = TextView(this).apply {
            text = getString(R.string.home_today_header)
            textSize = 16f
            setPadding(0, 8, 0, 4)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
        }
        todayText = TextView(this).apply {
            textSize = 14f
            setPadding(0, 0, 0, 16)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val projectsButton = Button(this).apply {
            text = getString(R.string.home_projects_button)
            setOnClickListener { onOpenSharedProjects() }
        }
        val networkButton = Button(this).apply {
            text = getString(R.string.home_network_button)
            setOnClickListener { onOpenSharedProjects() }
        }
        val memoryButton = Button(this).apply {
            text = getString(R.string.home_memory_button)
            setOnClickListener { loadHomeStatus() }
        }
        val yourDataHeader = TextView(this).apply {
            text = getString(R.string.your_data_header)
            textSize = 16f
            setPadding(0, 24, 0, 4)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
        }
        yourDataText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 0, 0, 12)
            setTextIsSelectable(true)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val permissionsHeader = TextView(this).apply {
            text = getString(R.string.permissions_header)
            textSize = 16f
            setPadding(0, 8, 0, 4)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
        }
        permissionsHomeText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 0, 0, 12)
            setTextIsSelectable(true)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        // Slice 63: real permission buttons wired to the gateway
        // surfaces (both hosts). The template grant below is fully
        // disclosed in text: peer-device may read project "home"
        // memory only. Deny creates nothing (default-deny already).
        permissionActionText = TextView(this).apply {
            text = getString(R.string.perm_template_detail)
            textSize = 13f
            setPadding(0, 4, 0, 8)
            setTextIsSelectable(true)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val allowOnceButton = Button(this).apply {
            text = getString(R.string.perm_allow_once)
            setOnClickListener { onAllowTemplate("once", null) }
        }
        val allowSessionButton = Button(this).apply {
            text = getString(R.string.perm_allow_session)
            setOnClickListener { onAllowTemplate("session", null) }
        }
        val allowTimedButton = Button(this).apply {
            text = getString(R.string.perm_allow_timed)
            setOnClickListener { onAllowTemplate("timed", 300) }
        }
        val denyButton = Button(this).apply {
            text = getString(R.string.perm_deny)
            setOnClickListener { onDenyTemplate() }
        }
        val revokeButton = Button(this).apply {
            text = getString(R.string.perm_revoke)
            setOnClickListener { onRevokeTemplate() }
        }
        val refreshPermButton = Button(this).apply {
            text = getString(R.string.perm_refresh)
            setOnClickListener { loadPermissionPanel() }
        }
        val memoryHeader = TextView(this).apply {
            text = getString(R.string.memory_header)
            textSize = 16f
            setPadding(0, 8, 0, 4)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
        }
        memoryHomeText = TextView(this).apply {
            textSize = 13f
            setPadding(0, 0, 0, 24)
            setTextIsSelectable(true)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }

        val memoryInspectButton = Button(this).apply {
            text = getString(R.string.memory_inspect_button)
            setOnClickListener { onMemoryInspect() }
        }
        val memoryDeleteFirstButton = Button(this).apply {
            text = getString(R.string.memory_delete_first_button)
            setOnClickListener { onMemoryDeleteFirst() }
        }
        val memoryExportButton = Button(this).apply {
            text = getString(R.string.memory_export_button)
            setOnClickListener { onMemoryExport() }
        }
        memoryEntriesText = TextView(this).apply {
            text = getString(R.string.memory_entries_empty)
            textSize = 13f
            setPadding(0, 4, 0, 16)
            setTextIsSelectable(true)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }

        root.addView(greetingText)
        root.addView(questionText)
        root.addView(todayHeader)
        root.addView(todayText)
        root.addView(projectsButton)
        root.addView(networkButton)
        root.addView(memoryButton)
        root.addView(yourDataHeader)
        root.addView(yourDataText)
        root.addView(permissionsHeader)
        root.addView(permissionsHomeText)
        root.addView(permissionActionText)
        root.addView(allowOnceButton)
        root.addView(allowSessionButton)
        root.addView(allowTimedButton)
        root.addView(denyButton)
        root.addView(revokeButton)
        root.addView(refreshPermButton)
        root.addView(memoryHeader)
        root.addView(memoryHomeText)
        root.addView(memoryInspectButton)
        root.addView(memoryDeleteFirstButton)
        root.addView(memoryExportButton)
        root.addView(memoryEntriesText)
        root.addView(title)
        root.addView(subtitle)
        root.addView(stateText)
        root.addView(toggleButton)
        root.addView(pauseButton)
        root.addView(assistantButton)
        root.addView(roleText)
        root.addView(languageButton)
        root.addView(testButton)
        root.addView(kwsTestButton)
        root.addView(kwsTestText)
        root.addView(micStatusText)
        root.addView(batteryText)
        root.addView(batteryButton)
        root.addView(noticesButton)
        root.addView(sharedProjectsButton)
        root.addView(languageHint)
        root.addView(transcriptHeader)
        root.addView(heardText)
        root.addView(saidText)
        root.addView(errorText)
        root.addView(eventsScroll)

        // Slice 65: touch-feel pass over the existing surfaces only
        // (48dp targets, instant pressed feedback, smooth scroll).
        // Slice 66: the same panel (wiring and slice-61 addView order
        // above unchanged) now lives below the chat inside ONE scroll,
        // so the first screen is a minimal black chat: small header,
        // bubbles/cards, and a pinned pill composer. Inspiration only -
        // Jumi UI logo: owner-supplied Zozo crop (slice 66 refinement); no other brand assets copied.
        TouchFeel.configureTree(root)
        chatColumn = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        val scrollColumn = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val pad = dp(20)
            setPadding(pad, dp(8), pad, dp(24))
            addView(chatColumn)
            addView(chatCardButton(R.string.home_today_header) {
                addChatBubble(
                    todayText.text.toString().ifBlank { getString(R.string.home_empty) }
                )
            })
            addView(chatCardButton(R.string.permissions_header) {
                loadPermissionPanel()
                addChatBubble(permissionsHomeText.text.toString())
            })
            addView(chatCardButton(R.string.memory_header) {
                loadHomeStatus()
                addChatBubble(
                    (memoryHomeText.text.toString() + "\n" +
                        yourDataText.text.toString()).trim()
                )
            })
            addView(chatCardButton(R.string.home_network_button) {
                onOpenSharedProjects()
            })
            addView(root)
        }
        val contentScroll = ScrollView(this).apply { addView(scrollColumn) }
        chatScroll = contentScroll
        TouchFeel.configureScroll(contentScroll)

        val screenRoot = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            val padH = dp(20)
            setPadding(padH, dp(14), padH, dp(10))
        }
        // Slice 66 logo refinement: owner-selected tight crop of
        // the winking Zozo from his brand sheet (right-side box
        // only) as the small UI logo/avatar; "Jumi" text stays
        // beside it. Small-size use only, no redrawn lookalike.
        val mark = ImageView(this).apply {
            setImageResource(R.drawable.jumi_logo)
            contentDescription = getString(R.string.app_name)
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(dp(44), dp(44))
        }
        val headerTexts = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(12)
            layoutParams = lp
        }
        val headerTitle = TextView(this).apply {
            text = getString(R.string.app_name)
            textSize = 18f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val headerSub = TextView(this).apply {
            text = getString(R.string.chat_header_subtitle)
            textSize = 12f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_muted))
        }
        headerTexts.addView(headerTitle)
        headerTexts.addView(headerSub)
        header.addView(mark)
        header.addView(headerTexts)
        screenRoot.addView(header)
        screenRoot.addView(
            contentScroll,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f
            )
        )

        // Slice 66: pinned pill composer. "+" starts the existing
        // voice entry (assistant session where the host supports it);
        // Send / IME-send runs the text through the real bridge
        // handle path - confirmations use confirm/decline, never a
        // faked execution.
        val composer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            val pad = dp(12)
            setPadding(pad, dp(10), pad, dp(14))
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
        }
        val plusButton = Button(this).apply {
            text = "+"
            contentDescription = getString(R.string.chat_plus_desc)
            background = ovalBackground(R.color.jumi_primary, null)
            setTextColor(ContextCompat.getColor(context, R.color.black))
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            setOnClickListener { onTestVoice() }
        }
        chatInput = EditText(this).apply {
            hint = getString(R.string.chat_hint)
            textSize = 16f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(ContextCompat.getColor(context, R.color.jumi_muted))
            background = pillBackground(R.color.jumi_surface_raised, R.color.jumi_border, 28)
            val padH = dp(18)
            setPadding(padH, dp(12), padH, dp(12))
            imeOptions = EditorInfo.IME_ACTION_SEND
            setOnEditorActionListener { _, actionId, _ ->
                if (actionId == EditorInfo.IME_ACTION_SEND) {
                    sendChat()
                    true
                } else {
                    false
                }
            }
            val lp = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
            lp.marginStart = dp(10)
            lp.marginEnd = dp(10)
            layoutParams = lp
        }
        val sendButton = Button(this).apply {
            text = getString(R.string.chat_send)
            setTextColor(ContextCompat.getColor(context, R.color.black))
            background = pillBackground(R.color.jumi_primary, null, 28)
            setOnClickListener { sendChat() }
        }
        composer.addView(plusButton)
        composer.addView(chatInput)
        composer.addView(sendButton)
        screenRoot.addView(composer)

        TouchFeel.configureTree(screenRoot)
        addChatBubble(getString(R.string.chat_welcome))
        addChatBubble(greetingForHour() + "\n" + getString(R.string.home_question))
        setContentView(screenRoot)

        JumiStateHolder.observe(stateListener)
        JumiTranscriptLog.observe(transcriptListener)
        refresh()
        loadHomeStatus()
        loadPermissionPanel()

        maybeRequestNotificationPermission()

        if (intent?.getBooleanExtra(EXTRA_START_SESSION, false) == true) {
            onTestVoice()
        }
    }

    private fun maybeRequestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    /**
     * Live wake-word self-test: listens to the real microphone for 6 seconds.
     *
     * This is the on-device proof that the wake path works. It uses the same
     * AudioRecord source, sample rate and frame size as the foreground service,
     * so a PASS means the capture path and the model are both sound and any
     * remaining failure is in the service lifecycle or the assistant role.
     *
     * A bundled-recording test would only prove the model works, which was
     * already established off-device. This proves the path that was broken.
     */
    private fun onKwsSelfTest() {
        if (!hasMicPermission()) {
            micPermission.launch(Manifest.permission.RECORD_AUDIO)
            return
        }
        kwsTestText.text = getString(R.string.kws_selftest_running)
        kwsTestButton.isEnabled = false
        Thread {
            val engine = KwsEngine(applicationContext)
            val hit = try {
                engine.detectFromMicrophone(seconds = 6)
            } catch (t: Throwable) {
                null
            } finally {
                engine.release()
            }
            val err = engine.lastError
            runOnUiThread {
                kwsTestButton.isEnabled = true
                kwsTestText.text = if (hit != null) {
                    JumiTranscriptLog.record("kws_selftest", "PASS $hit")
                    getString(R.string.kws_selftest_pass, hit)
                } else {
                    JumiTranscriptLog.error("kws_selftest_failed: ${err ?: "no match"}")
                    getString(R.string.kws_selftest_fail, err ?: "no match")
                }
            }
        }.start()
    }

    /** Opens the system screen where the user can exempt Jumi from battery limits. */
    private fun onFixBattery() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return
        try {
            val i = Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            startActivity(i)
        } catch (t: Throwable) {
            // Some OEMs hide this screen; fall back to the app's own settings page.
            try {
                startActivity(
                    Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
                        .setData(android.net.Uri.parse("package:$packageName"))
                )
            } catch (_: Throwable) {
                Toast.makeText(this, R.string.battery_restricted, Toast.LENGTH_LONG).show()
            }
        }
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
     * Starts a voice session directly, so the pipeline can be tested without the
     * wake word. Requires Jumi to be the active assistant; otherwise the user is
     * told exactly that instead of nothing happening.
     */
    private fun onTestVoice() {
        if (!hasMicPermission()) {
            micPermission.launch(Manifest.permission.RECORD_AUDIO)
            return
        }
        if (JumiVoiceInteractionService.requestSession()) {
            JumiTranscriptLog.record("ui", "test session requested")
            return
        }
        val msg = getString(R.string.assistant_not_active)
        JumiTranscriptLog.error(msg)
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
    }

    /** Opens the read-only third-party notices screen (slice 5). */
    private fun onOpenNotices() {
        startActivity(Intent(this, ThirdPartyNoticesActivity::class.java))
    }

    /** Opens the shared-project / pairing caller screen (slice 59). */
    private fun onOpenSharedProjects() {
        startActivity(Intent(this, SharedProjectsActivity::class.java))
    }

    /**
     * Switches the offline ASR language between the two models actually shipped.
     * Only languages in [JumiAsr.SUPPORTED] are offered - no language is listed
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
        roleText.text = assistantRoleStatus()
        micStatusText.text = getString(
            R.string.mic_status,
            JumiMicForegroundService.lastStatus ?: "not started",
        )
        val exempt = JumiMicForegroundService.isIgnoringBatteryOptimizations(this)
        batteryText.text = if (exempt) {
            getString(R.string.battery_ok)
        } else {
            getString(R.string.battery_restricted)
        }
        batteryButton.visibility = if (exempt) android.view.View.GONE else android.view.View.VISIBLE
    }

    /**
     * Human-readable assistant-role state, computed from the real system APIs.
     *
     * This is the on-device proof for the picker fix: if the role is available and
     * Jumi is listed as a candidate, the metadata parsed correctly. If the role is
     * available but Jumi is NOT a candidate, the metadata is still broken.
     */
    private fun assistantRoleStatus(): String {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
            return getString(R.string.role_status_old_android)
        }
        val rm = getSystemService(RoleManager::class.java)
            ?: return getString(R.string.role_status_unknown)
        val available = rm.isRoleAvailable(RoleManager.ROLE_ASSISTANT)
        // isRoleHeld() is the public API. getRoleHolders() does not exist on
        // RoleManager - it is getRoleHoldersAsUser(), which is @SystemApi and not
        // callable from an app. Using it was a compile error (CI run 44888871156:
        // "Unresolved reference: getRoleHolders").
        val held = rm.isRoleHeld(RoleManager.ROLE_ASSISTANT)
        return when {
            !available -> getString(R.string.role_status_unavailable)
            held -> getString(R.string.role_status_held)
            else -> getString(R.string.role_status_not_held)
        }
    }

    /** Slice 61: time-of-day greeting from the device clock only. */
    private fun greetingForHour(): String {
        val hour = java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY)
        return getString(
            if (hour < 12) R.string.home_greeting_morning
            else if (hour < 18) R.string.home_greeting_afternoon
            else R.string.home_greeting_evening
        )
    }

    /**
     * Slice 61: fetch the flat home status off the UI thread through
     * the host-only `HomeStatusTransport` seam (both hosts implement
     * it). With no runtime on this build the honest unavailable text
     * shows; counts are never invented on this side.
     */
    private fun loadHomeStatus() {
        Thread {
            val transport =
                JumiRuntime.install(applicationContext) as? JumiCoreBridge.HomeStatusTransport
            val reply = transport?.homeStatus()
                ?: JumiCoreBridge.UiHomeReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread { renderHome(reply) }
        }.start()
    }

    private fun renderHome(reply: JumiCoreBridge.UiHomeReply) {
        if (!reply.ok) {
            todayText.text = getString(R.string.ui_unavailable)
            yourDataText.text = getString(R.string.ui_unavailable)
            permissionsHomeText.text = getString(R.string.ui_unavailable)
            memoryHomeText.text = getString(R.string.ui_unavailable)
            return
        }
        todayText.text = reply.todayText.ifBlank { getString(R.string.home_empty) }
        yourDataText.text = reply.yourDataText
        permissionsHomeText.text = reply.permissionsText
        memoryHomeText.text = reply.memoryText
    }

    // -- Slice 63: permission + memory panel wiring ---------------------
    //
    // Real buttons over the real bridge surfaces, reached off the UI
    // thread through the host transports (both hosts implemented).
    // Nothing here invents state: every line shown comes from the
    // Python gateway/memory books.

    private fun permissionTransport(): JumiCoreBridge.PermissionGatewayTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.PermissionGatewayTransport

    private fun memoryTransport(): JumiCoreBridge.MemoryPanelTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.MemoryPanelTransport

    private fun loadPermissionPanel() {
        Thread {
            val transport = permissionTransport()
            val status = transport?.permissionGatewayStatus()
            val grants = transport?.permissionGatewayGrants()
            runOnUiThread { renderPermissionPanel(status, grants) }
        }.start()
    }

    private fun renderPermissionPanel(
        status: JumiCoreBridge.PermissionGatewayReply?,
        grants: JumiCoreBridge.PermissionGatewayReply?,
    ) {
        if (status == null) {
            permissionsHomeText.text = getString(R.string.ui_unavailable)
            return
        }
        val head = when {
            status.optOut -> getString(R.string.perm_gateway_opt_out)
            !status.installed -> getString(R.string.perm_gateway_not_installed)
            else -> getString(
                R.string.perm_gateway_status_line,
                status.grants,
                status.active,
                status.revoked,
                getString(
                    if (status.snapshotEncrypted) R.string.perm_snapshot_yes
                    else R.string.perm_snapshot_no
                ),
            )
        }
        val lines = grants?.grantsText.orEmpty().split(";")
            .filter { it.isNotBlank() }
            .map { it.replace(",", " \u00b7 ") }
        permissionsHomeText.text =
            if (lines.isEmpty()) head + "\n" + getString(R.string.perm_no_grants)
            else head + "\n" + lines.joinToString("\n")
    }

    private fun onAllowTemplate(duration: String, ttlSeconds: Int?) {
        Thread {
            val reply = permissionTransport()?.grantPermissionGateway(
                subject = "peer-device",
                subjectKind = "peer",
                resource = "memory",
                resourceId = "",
                capability = "read",
                duration = duration,
                ttlSeconds = ttlSeconds,
                memoryScope = "project",
                projectId = "home",
            ) ?: JumiCoreBridge.PermissionGatewayReply(
                ok = false, reason = "runtime_unavailable"
            )
            runOnUiThread {
                permissionActionText.text = if (reply.ok) {
                    getString(R.string.perm_granted_template, reply.grantId, duration)
                } else {
                    getString(R.string.perm_grant_failed, reply.reason)
                }
                loadPermissionPanel()
            }
        }.start()
    }

    private fun onDenyTemplate() {
        // Default-deny is already the state: Deny creates no grant.
        permissionActionText.text = getString(R.string.perm_denied_template)
    }

    private fun onRevokeTemplate() {
        Thread {
            val transport = permissionTransport()
            val grantsText = transport?.permissionGatewayGrants()?.grantsText.orEmpty()
            val firstId = grantsText.split(";")
                .map { it.substringBefore(",").trim() }
                .firstOrNull { it.isNotBlank() }
                .orEmpty()
            val reply = if (firstId.isBlank()) {
                JumiCoreBridge.PermissionGatewayReply(
                    ok = false, reason = "no_active_grant"
                )
            } else {
                transport?.revokePermissionGrant(firstId)
                    ?: JumiCoreBridge.PermissionGatewayReply(
                        ok = false, reason = "runtime_unavailable"
                    )
            }
            runOnUiThread {
                permissionActionText.text = when {
                    reply.ok -> getString(R.string.perm_revoked_template, reply.grantId)
                    reply.reason == "no_active_grant" ->
                        getString(R.string.perm_no_active_grant)
                    else -> getString(R.string.perm_revoke_failed, reply.reason)
                }
                loadPermissionPanel()
            }
        }.start()
    }

    private fun onMemoryInspect() {
        Thread {
            val reply = memoryTransport()?.memoryInspect()
                ?: JumiCoreBridge.MemoryPanelReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread { renderMemoryPanel(reply, reply.entriesText) }
        }.start()
    }

    private fun onMemoryExport() {
        Thread {
            val reply = memoryTransport()?.memoryExport()
                ?: JumiCoreBridge.MemoryPanelReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread { renderMemoryPanel(reply, reply.exportText) }
        }.start()
    }

    private fun renderMemoryPanel(
        reply: JumiCoreBridge.MemoryPanelReply,
        body: String,
    ) {
        memoryEntriesText.text = when {
            !reply.ok -> getString(R.string.ui_unavailable)
            body.isBlank() -> getString(R.string.memory_entries_empty)
            else -> body
        }
    }

    private fun onMemoryDeleteFirst() {
        Thread {
            val transport = memoryTransport()
            val inspect = transport?.memoryInspect()
            val firstId = inspect?.entriesText.orEmpty().lineSequence()
                .firstOrNull { it.isNotBlank() }
                ?.substringBefore("|")?.trim()?.toIntOrNull()
            val reply = if (firstId == null) {
                JumiCoreBridge.MemoryPanelReply(ok = false, reason = "nothing_to_delete")
            } else {
                transport?.memoryForget(firstId)
                    ?: JumiCoreBridge.MemoryPanelReply(
                        ok = false, reason = "runtime_unavailable"
                    )
            }
            runOnUiThread {
                memoryEntriesText.text = if (reply.ok) {
                    getString(R.string.memory_deleted, reply.entryId)
                } else if (reply.reason == "nothing_to_delete") {
                    getString(R.string.memory_entries_empty)
                } else {
                    getString(R.string.memory_delete_failed, reply.reason)
                }
                onMemoryInspect()
                loadHomeStatus()
            }
        }.start()
    }

    // -- Slice 66: chat shell -----------------------------------------
    // Text typed in the composer reaches the SAME bridge seam the
    // voice session uses (JumiCoreBridge.handle -> VoiceTransport ->
    // Python plan/permission/execute/verify). Nothing is executed
    // here in Kotlin; a NeedsApproval reply becomes a Confirm/Deny
    // card that calls confirm/decline with the runtime token.

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density + 0.5f).toInt()

    private fun pillBackground(fillRes: Int, strokeRes: Int?, radiusDp: Int): GradientDrawable =
        GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = radiusDp * resources.displayMetrics.density
            setColor(ContextCompat.getColor(this@MainActivity, fillRes))
            if (strokeRes != null) {
                setStroke(dp(1), ContextCompat.getColor(this@MainActivity, strokeRes))
            }
        }

    private fun ovalBackground(fillRes: Int, strokeRes: Int?): GradientDrawable =
        GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(ContextCompat.getColor(this@MainActivity, fillRes))
            if (strokeRes != null) {
                setStroke(dp(1), ContextCompat.getColor(this@MainActivity, strokeRes))
            }
        }

    private fun chatBridgeOrNull(): JumiCoreBridge {
        chatBridge?.let { return it }
        val bridge = JumiCoreBridge(applicationContext)
        bridge.attach(JumiRuntime.install(applicationContext))
        chatBridge = bridge
        return bridge
    }

    private fun sendChat() {
        val text = chatInput.text.toString().trim()
        if (text.isEmpty()) return
        chatInput.text.clear()
        addChatBubble(text, mine = true)
        Thread {
            // Foreground UI typing: the device is unlocked here; the
            // runtime still owns every permission/execution gate.
            val result = chatBridgeOrNull().handle(text, false)
            runOnUiThread { renderChatResult(result) }
        }.start()
    }

    private fun runChatContinuation(confirmed: Boolean, token: String) {
        Thread {
            val bridge = chatBridgeOrNull()
            val result = if (confirmed) bridge.confirm(token, false) else bridge.decline(token)
            runOnUiThread {
                pendingChatToken = null
                renderChatResult(result)
                loadHomeStatus()
                loadPermissionPanel()
            }
        }.start()
    }

    private fun renderChatResult(result: JumiCoreBridge.Result) {
        when (result) {
            is JumiCoreBridge.Result.NeedsApproval -> {
                pendingChatToken = result.token
                addApprovalBubble(result.spoken, result.token)
            }
            is JumiCoreBridge.Result.Ok -> addChatBubble(result.spoken)
            is JumiCoreBridge.Result.Refused -> addChatBubble(result.spoken)
            is JumiCoreBridge.Result.Unavailable -> addChatBubble(result.spoken)
        }
    }

    private fun addApprovalBubble(spoken: String, token: String) {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = pillBackground(R.color.jumi_surface_raised, R.color.jumi_border, 20)
            val pad = dp(16)
            setPadding(pad, pad, pad, pad)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(8)
            lp.bottomMargin = dp(8)
            layoutParams = lp
        }
        val body = TextView(this).apply {
            text = spoken
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
        }
        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(12)
            layoutParams = lp
        }
        val confirmButton = Button(this).apply {
            text = getString(R.string.chat_confirm)
            setOnClickListener { runChatContinuation(true, token) }
        }
        val declineButton = Button(this).apply {
            text = getString(R.string.chat_decline)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(10)
            layoutParams = lp
            setOnClickListener { runChatContinuation(false, token) }
        }
        actions.addView(confirmButton)
        actions.addView(declineButton)
        card.addView(body)
        card.addView(actions)
        TouchFeel.configureTree(card)
        chatColumn.addView(card)
        chatScroll.post { chatScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun addChatBubble(text: String, mine: Boolean = false) {
        // Skip a truly empty bubble; spoken replies are never empty
        // in practice, and an empty card would only be chrome.
        if (text.isBlank()) return
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = if (mine) Gravity.END else Gravity.START
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(4)
            lp.bottomMargin = dp(4)
            layoutParams = lp
        }
        val bubble = TextView(this).apply {
            this.text = text
            textSize = 15f
            setLineSpacing(0f, 1.15f)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            background = pillBackground(
                if (mine) R.color.jumi_bubble_user else R.color.jumi_surface_raised,
                if (mine) null else R.color.jumi_border,
                20
            )
            val padH = dp(16)
            val padV = dp(11)
            setPadding(padH, padV, padH, padV)
        }
        row.addView(bubble)
        chatColumn.addView(row)
        if (::chatScroll.isInitialized) {
            chatScroll.post { chatScroll.fullScroll(View.FOCUS_DOWN) }
        }
    }

    /** One full-width card row inside the chat (SS features as cards). */
    private fun chatCardButton(labelRes: Int, action: () -> Unit): Button =
        Button(this).apply {
            text = getString(labelRes)
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(R.color.jumi_surface_raised, R.color.jumi_border, 16)
            val padH = dp(16)
            setPadding(padH, dp(10), padH, dp(10))
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(10)
            layoutParams = lp
            setOnClickListener { action() }
        }

    private fun renderLog(entries: List<JumiTranscriptLog.Entry>) {
        heardText.text = getString(
            R.string.transcript_heard,
            JumiTranscriptLog.lastTranscript ?: "-",
        )
        saidText.text = getString(
            R.string.transcript_said,
            JumiTranscriptLog.lastResponse ?: "-",
        )
        val err = JumiTranscriptLog.lastError
        errorText.text = if (err == null) {
            getString(R.string.transcript_no_error)
        } else {
            getString(R.string.transcript_error, err)
        }
        eventsText.text = entries.joinToString("\n") { e ->
            val t = java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US)
                .format(java.util.Date(e.atMillis))
            "$t  [${e.stage}] ${e.detail}"
        }
    }

    override fun onDestroy() {
        JumiStateHolder.remove(stateListener)
        JumiTranscriptLog.remove(transcriptListener)
        super.onDestroy()
    }

    companion object {
        const val EXTRA_START_SESSION = "dev.jumi.voice.EXTRA_START_SESSION"
    }
}
