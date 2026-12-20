package dev.jumi.voice

import android.Manifest
import android.app.AlertDialog
import android.app.role.RoleManager
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.graphics.drawable.GradientDrawable
import android.provider.ContactsContract
import android.provider.Settings
import android.speech.RecognizerIntent
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewOutlineProvider
import android.view.inputmethod.EditorInfo
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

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
    // Slice 67: per-message session state (local view only; no sync).
    private var nextChatMessageId = 1
    private val chatMessageViews = mutableMapOf<Int, View>()
    private val chatMessageTexts = mutableMapOf<Int, String>()
    private val chatMessageTimes = mutableMapOf<Int, String>()
    private val chatReactions = mutableMapOf<Int, String>()
    private val chatReactionChips = mutableMapOf<Int, TextView>()
    private val chatSessionEntries = mutableListOf<Triple<Int, Long, String>>()
    private var lastUserChatMessageId: Int? = null
    private var workingIndicatorView: View? = null
    private var pendingQuoteText: String? = null
    private var pendingQuoteMessageId: Int? = null
    private var openMenuView: View? = null
    private var openMenuForId: Int? = null
    private lateinit var quoteBar: LinearLayout
    private lateinit var quoteTextView: TextView
    // Slice 70: bounded secure send box sheet. Visible only while
    // the Python box reports a pending request from a real active
    // step; the entered value is never stored in a bubble, map,
    // search text, or transcript surface on this side either.
    private lateinit var secureInputBar: LinearLayout
    private lateinit var secureInputTitle: TextView
    private lateinit var secureInputField: EditText
    private lateinit var secureInputSubmit: Button
    private var secureInputRequestId: String = ""
    private var secureInputShown: Boolean = false
    private var secureInputKind: String = ""
    // Slice 67: in-chat Home section (session view only, no persistence).
    private lateinit var homeSectionBody: LinearLayout
    private lateinit var homeToggleButton: Button
    private lateinit var homeGreetingText: TextView
    private lateinit var homeTodayPanelText: TextView
    private lateinit var homePermissionsPanelText: TextView
    private lateinit var homeMemoryPanelText: TextView
    private var todayCardButtonRef: Button? = null
    private var homeCollapsed = true
    // Slice 67: details surface over the same chat (no new activity).
    private lateinit var detailsPanel: ScrollView
    private lateinit var detailsStatusText: TextView
    private lateinit var detailsSegmentText: TextView
    private lateinit var detailsThemeStatusText: TextView
    private lateinit var detailsSearchText: TextView
    // Product Recovery: honest runtime status shown in the header.
    private lateinit var headerSubtitleText: TextView
    private lateinit var privacyPulse: Button
    private lateinit var homeReadySubtitle: TextView
    // Slice 71: manual-import controls (details panel only).
    private lateinit var importPasteInput: EditText
    private lateinit var importItemsText: TextView
    private lateinit var importSelectionInput: EditText
    private lateinit var importProjectIdInput: EditText
    private lateinit var importParticipantsInput: EditText
    private lateinit var importSharedWithInput: EditText
    private lateinit var importStatusText: TextView
    // Slice 79: multi-agent setup controls (details panel, Your
    // Jumi section). Jumi's own agent list/settings, not a
    // standalone feature: owner-chosen name/sparklet variant/
    // role/tasks/instruction/on-off, persisted via the bridge.
    private lateinit var agentNameInput: EditText
    private lateinit var agentRoleInput: EditText
    private lateinit var agentMascotInput: EditText
    private lateinit var agentTasksInput: EditText
    private lateinit var agentInstructionInput: EditText
    private lateinit var agentIdInput: EditText
    private lateinit var agentListContainer: LinearLayout
    private lateinit var agentStatusText: TextView
    private lateinit var agentChainIdsInput: EditText
    private lateinit var agentChainTasksInput: EditText
    // Slice 123: multi-agent team controls (details panel,
    // multi-agent setup section). Plan/task ids are owner-typed;
    // nothing here is reachable from transcript text.
    private lateinit var agentTeamPlanInput: EditText
    private lateinit var agentTeamAgentIdsInput: EditText
    private lateinit var agentTeamTasksInput: EditText
    private lateinit var agentTeamTaskIdInput: EditText
    private lateinit var agentTeamNewAgentIdInput: EditText
    private var importPreviewId: String = ""
    private var importDestination: String = ""
    // Slice 81: session-time learning controls (details panel,
    // Privacy & ownership). Preview lines render only into the
    // dedicated non-selectable details view, never a chat bubble.
    private lateinit var learningItemsText: TextView
    private lateinit var learningStatusText: TextView
    // Slice 88: learning Project/Shared destination inputs
    // (details panel, learning section only; separate from the
    // Slice 85 import inputs above).
    private lateinit var learningProjectIdInput: EditText
    private lateinit var learningParticipantsInput: EditText
    private lateinit var learningSharedWithInput: EditText
    // Slice 93: learned-item panel controls (details panel,
    // learning section). The list renders only into this
    // dedicated non-selectable view, never a chat bubble.
    private lateinit var learningEntryIdInput: EditText
    private lateinit var learningEditInput: EditText
    private lateinit var learningManagedText: TextView
    private lateinit var custodyStatusText: TextView
    // Slice 105: vault panel + relay status (details panel only).
    private lateinit var custodyEntriesText: TextView
    private lateinit var custodyRetrievedText: TextView
    private lateinit var relayStatusText: TextView
    private lateinit var relaySyncText: TextView
    // Slice 138: phone-invite panel (details panel only).
    private lateinit var inviteSearchInput: EditText
    private lateinit var inviteManualInput: EditText
    private lateinit var inviteStatusText: TextView
    private lateinit var inviteRows: LinearLayout
    private val inviteContactsData = mutableListOf<Pair<String, String>>()
    private var inviteBusy = false
    // Slice 139: group panel (details panel only).
    private lateinit var groupIdInput: EditText
    private lateinit var groupMemberInput: EditText
    private lateinit var groupPublishInput: EditText
    private lateinit var groupStatusText: TextView
    private lateinit var groupMembersText: TextView
    private var groupBusy = false
    // Slice 140: pinned-peer picker + member rows (details panel
    // only). Picker choices come from the existing peersText
    // render path; selection is local UI state only and never
    // grants anything by itself.
    private lateinit var groupPickerRows: LinearLayout
    private lateinit var groupPickerStatusText: TextView
    private lateinit var groupMemberRows: LinearLayout
    private lateinit var groupCreateButton: Button
    private val groupPickerSelected = mutableSetOf<String>()
    private var groupPickerPeers: List<String> = emptyList()
    private var groupRemoveArmKey: String = ""
    // Slice 109: owner search-template status + photo-picker
    // status (details panel only).
    private lateinit var searchStatusText: TextView
    private lateinit var photoStatusText: TextView
    // Slice 84: Jumi Network peer-E2E panel controls (details
    // panel, Jumi Network section). Shows this Jumi's own PUBLIC
    // key for sharing/pinning and pinned peer fingerprints;
    // pin/revoke act only on explicit owner taps with typed ids.
    private lateinit var peerE2ePublicText: TextView
    private lateinit var peerE2ePeersText: TextView
    private lateinit var peerE2eStatusText: TextView
    private lateinit var peerE2ePeerInput: EditText
    private lateinit var peerE2eKeyInput: EditText
    // Slice 135: QR invite image + link text (details panel,
    // Jumi Network section). Shows only PUBLIC invite material.
    private lateinit var peerE2eQrImage: ImageView
    private lateinit var peerE2eQrLinkText: TextView
    private var learningPreviewId: String = ""
    private var learningDestination: String = ""
    private lateinit var composerBar: LinearLayout
    private var detailsVisible = false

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

    // Slice 138: contacts permission for the invite picker. The
    // rationale text is shown in the panel before this launches;
    // denial keeps the manual-number path and reads nothing.
    private val contactsPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) loadInviteContacts() else renderInviteDenied()
        }

    // Slice 71: user-chosen local file for manual import. The
    // picker returns a content Uri; the bytes are read capped and
    // handed to the preview path - nothing is stored from here.
    private val importFilePicker =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
            if (uri != null) {
                Thread { readImportFile(uri) }.start()
            }
        }

    // Slice 109: user-action-only system Photo Picker. The
    // system picker needs NO photo permission and grants this
    // app access to the single chosen item only; the copy into
    // the confined jumi-photos folder happens in
    // importPickedPhoto below. No MediaStore scan, no broad
    // library access, and nothing opens until the owner taps.
    private val photoPicker =
        registerForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
            if (uri != null) {
                Thread { importPickedPhoto(uri) }.start()
            }
        }

    // Product Recovery: Mic is speech-to-text into the composer. The
    // system recognizer owns the microphone permission prompt for this
    // one user-tapped utterance; nothing is recorded in the background.
    private val speechInputLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val spoken = result.data
                ?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                ?.firstOrNull { it.isNotBlank() }
            if (result.resultCode == RESULT_OK && !spoken.isNullOrBlank()
                && ::chatInput.isInitialized
            ) {
                chatInput.setText(spoken.trim())
                chatInput.setSelection(chatInput.text.length)
            }
        }

    // Slice 135: QR scan for the peer E2E invite. The scanner
    // only returns text; it lands in the key field below and
    // still has to pass the Python accept gates on owner tap.
    private val peerE2eQrScan =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val scanned = result.data
                ?.getStringExtra(QrScanActivity.EXTRA_TEXT)
            if (result.resultCode == RESULT_OK && !scanned.isNullOrBlank()
                && ::peerE2eKeyInput.isInitialized
            ) {
                peerE2eKeyInput.setText(scanned.trim())
                if (::peerE2eStatusText.isInitialized) {
                    peerE2eStatusText.text =
                        getString(R.string.peere2e_qr_scanned)
                }
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = JumiPrefs(this)
        // Slice 105: re-arm the daily learning alarm if the owner
        // already turned it on in a previous session.
        DailyLearningScheduler.scheduleIfArmed(this)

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

        // Host-wiring takeover: Pocket Runtime, Live View and Phone Control
        // screens sit in this lower settings panel (not on the chat screen).
        val pocketButton = Button(this).apply {
            text = "Pocket Runtime (repo link)"
            setOnClickListener { onOpenPocketRuntime() }
        }
        val copilotButton = Button(this).apply {
            text = "Live View & Workspaces"
            setOnClickListener { onOpenCopilotLive() }
        }
        val phoneControlButton = Button(this).apply {
            text = "Phone Control Settings"
            setOnClickListener { onOpenPhoneControl() }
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
            // Brand directive: permission surfaces carry the shield
            // trust icon, never the Zozo companion.
            setCompoundDrawablesWithIntrinsicBounds(R.drawable.ic_shield_jumi, 0, 0, 0)
            setCompoundDrawablePadding(dp(8))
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
        root.addView(pocketButton)
        root.addView(copilotButton)
        root.addView(phoneControlButton)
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
            background = ovalBackground(R.color.jumi_surface_raised, null)
            outlineProvider = ViewOutlineProvider.BACKGROUND
            clipToOutline = true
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
        headerSubtitleText = TextView(this).apply {
            text = getString(R.string.chat_header_loading)
            textSize = 12f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }
        headerTexts.addView(headerTitle)
        headerTexts.addView(headerSubtitleText)
        header.addView(mark)
        header.addView(headerTexts)
        // Slice 68: Privacy Pulse - trust signal, real values only.
        privacyPulse = Button(this).apply {
            text = getString(R.string.privacy_pulse_loading)
            contentDescription = getString(R.string.privacy_pulse_detail_header)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_local_cyan))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(8)
            layoutParams = lp
            setOnClickListener { showPrivacyPulse() }
        }
        header.addView(privacyPulse)
        val headerMenuButton = Button(this).apply {
            text = "⋮"
            contentDescription = getString(R.string.chat_menu_desc)
            textSize = 20f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = ovalBackground(R.color.jumi_surface_raised, R.color.jumi_border)
            layoutParams = LinearLayout.LayoutParams(dp(44), dp(44)).apply {
                marginStart = dp(8)
            }
            setOnClickListener { showDetails() }
        }
        header.addView(headerMenuButton)
        // Slice 67: tap the header/logo for the details surface.
        header.setOnClickListener { showDetails() }
        mark.setOnClickListener { showDetails() }
        detailsPanel = buildDetailsPanel()
        // Product Recovery: the Home section and the root control
        // panel live inside Details now, never on the clean chat.
        val detailsContent = detailsPanel.getChildAt(0) as? LinearLayout
        if (detailsContent != null) {
            detailsContent.addView(buildHomeSection())
            detailsContent.addView(root)
        }
        detailsPanel.visibility = View.GONE
        screenRoot.addView(header)
        screenRoot.addView(
            detailsPanel,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f
            )
        )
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
        // Slice 67: reply/quote chip above the composer.
        // Local session state only; clears on send, cancel, or when
        // the quoted bubble is deleted from this view.
        quoteTextView = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            layoutParams = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
        }
        quoteBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            background = pillBackground(R.color.jumi_surface_raised, R.color.jumi_border, 14)
            val padH = dp(14)
            val padV = dp(6)
            setPadding(padH, padV, padH, padV)
            addView(quoteTextView)
            addView(Button(this@MainActivity).apply {
                text = getString(R.string.chat_cancel)
                setOnClickListener { clearQuote() }
            })
        }
        // Slice 70: secure-entry sheet above the composer. Hidden
        // by default; refreshSecureInputSheet() shows it only when
        // the bridge reports a pending request. The round "+"
        // button below stays voice-only and never opens this.
        secureInputTitle = TextView(this).apply {
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        secureInputField = EditText(this).apply {
            textSize = 16f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            background = pillBackground(
                R.color.jumi_composer_surface, R.color.jumi_border, 16
            )
            minimumHeight = dp(48)
            val padH = dp(16)
            setPadding(padH, dp(12), padH, dp(12))
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
        }
        secureInputSubmit = Button(this).apply {
            minimumHeight = dp(48)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            layoutParams = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
            setOnClickListener { submitSecureInputFromSheet() }
        }
        val secureCancelButton = Button(this).apply {
            text = getString(R.string.chat_cancel)
            minimumHeight = dp(48)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val lp = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
            lp.marginStart = dp(10)
            layoutParams = lp
            setOnClickListener { cancelSecureInputFromSheet() }
        }
        secureInputBar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val pad = dp(16)
            setPadding(pad, pad, pad, pad)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(8)
            lp.bottomMargin = dp(4)
            layoutParams = lp
            addView(secureInputTitle)
            addView(TextView(this@MainActivity).apply {
                text = getString(R.string.secure_entry_note)
                textSize = 13f
                setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            })
            addView(secureInputField)
            val row = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.HORIZONTAL
                addView(secureInputSubmit)
                addView(secureCancelButton)
            }
            addView(row)
        }
        val composer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            val pad = dp(12)
            setPadding(pad, dp(10), pad, dp(14))
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
            // Slice 68: keep the composer clear of the Android
            // navigation bar (systemWindowInsetBottom is the
            // API-26-safe inset source for this minSdk-26 app).
            setOnApplyWindowInsetsListener { v, insets ->
                v.setPadding(
                    pad, dp(10), pad,
                    dp(14) + insets.systemWindowInsetBottom
                )
                insets
            }
        }
        val plusButton = Button(this).apply {
            text = "+"
            contentDescription = getString(R.string.chat_plus_desc)
            background = ovalBackground(R.color.jumi_surface_raised, R.color.jumi_border)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            textSize = 22f
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            setOnClickListener { v -> showAttachMenu(v) }
        }
        chatInput = EditText(this).apply {
            hint = getString(R.string.chat_hint)
            textSize = 16f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            background = pillBackground(R.color.jumi_composer_surface, R.color.jumi_border, 28)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
            minLines = 1
            maxLines = 5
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
        val micButton = Button(this).apply {
            text = "🎤"
            contentDescription = getString(R.string.chat_mic_desc)
            textSize = 20f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = ovalBackground(R.color.jumi_composer_surface, R.color.jumi_border)
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48)).apply {
                marginEnd = dp(10)
            }
            setOnClickListener { startSpeechInput() }
        }
        val sendButton = Button(this).apply {
            text = "↑"
            contentDescription = getString(R.string.chat_send)
            textSize = 20f
            setTextColor(ContextCompat.getColor(context, R.color.black))
            background = ovalBackground(R.color.jumi_primary, null)
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            setOnClickListener { sendChat() }
        }
        // Slice 107: Call beside Send opens the same existing
        // on-device voice session as the + button; no telephony
        // is invented here.
        val callButton = Button(this).apply {
            text = "☎"
            contentDescription = getString(R.string.chat_call_desc)
            textSize = 20f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = ovalBackground(R.color.jumi_surface_raised, R.color.jumi_border)
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48)).apply {
                marginEnd = dp(10)
            }
            setOnClickListener { onTestVoice() }
        }
        composerBar = composer
        composer.addView(plusButton)
        composer.addView(chatInput)
        composer.addView(micButton)
        composer.addView(callButton)
        composer.addView(sendButton)
        screenRoot.addView(quoteBar)
        screenRoot.addView(secureInputBar)
        screenRoot.addView(composer)

        TouchFeel.configureTree(screenRoot)
        addChatBubble(getString(R.string.chat_welcome))
        setContentView(screenRoot)

        JumiStateHolder.observe(stateListener)
        JumiTranscriptLog.observe(transcriptListener)
        refresh()
        loadHomeStatus()
        loadPermissionPanel()
        refreshSecureInputSheet()
        maybeShowFirstLaunchSetup()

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

    /** Mic: system speech-to-text into the composer (no background recording). */
    private fun startSpeechInput() {
        val language = when {
            prefs.responseLanguage.startsWith("hi") -> "hi-IN"
            prefs.responseLanguage == "en" -> "en-US"
            else -> "bn-BD"
        }
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, language)
            putExtra(RecognizerIntent.EXTRA_PROMPT, getString(R.string.chat_mic_prompt))
        }
        try {
            speechInputLauncher.launch(intent)
        } catch (_: Throwable) {
            Toast.makeText(this, R.string.chat_mic_unavailable, Toast.LENGTH_LONG).show()
        }
    }

    /** Plus: attachment menu over the existing pickers/screens. Camera is honestly unavailable. */
    private fun showAttachMenu(anchor: View) {
        AlertDialog.Builder(this)
            .setTitle(R.string.attach_title)
            .setItems(
                arrayOf(
                    getString(R.string.attach_photos),
                    getString(R.string.attach_camera_unavailable),
                    getString(R.string.attach_files),
                    getString(R.string.attach_github_import),
                    getString(R.string.attach_share_project)
                )
            ) { _, which ->
                when (which) {
                    0 -> photoPicker.launch(
                        PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)
                    )
                    1 -> Toast.makeText(
                        this, R.string.attach_camera_unavailable_detail, Toast.LENGTH_LONG
                    ).show()
                    2 -> importFilePicker.launch(
                        arrayOf("text/plain", "text/markdown", "text/*", "application/json")
                    )
                    3 -> onOpenPocketRuntime()
                    else -> onOpenSharedProjects()
                }
            }
            .show()
    }

    /** First launch only: explain, ask mic only on tap, never bypass Android restrictions. */
    private fun maybeShowFirstLaunchSetup() {
        if (prefs.setupCompleted) return
        AlertDialog.Builder(this)
            .setTitle(R.string.setup_title)
            .setMessage(R.string.setup_message)
            .setPositiveButton(R.string.setup_enable_mic) { _, _ ->
                prefs.setupCompleted = true
                if (!hasMicPermission()) {
                    micPermission.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
            .setNeutralButton(R.string.setup_skip) { _, _ ->
                prefs.setupCompleted = true
            }
            .show()
    }

    /** Opens the read-only third-party notices screen (slice 5). */
    private fun onOpenNotices() {
        startActivity(Intent(this, ThirdPartyNoticesActivity::class.java))
    }

    /** Opens the shared-project / pairing caller screen (slice 59). */
    private fun onOpenSharedProjects() {
        startActivity(Intent(this, SharedProjectsActivity::class.java))
    }

    /** Opens the Pocket Runtime repo-link screen (host wiring). */
    private fun onOpenPocketRuntime() {
        startActivity(
            Intent(this, dev.jumi.voice.pocketruntime.PocketRuntimeActivity::class.java)
        )
    }

    /** Opens the Live View / workspaces screen (host wiring). */
    private fun onOpenCopilotLive() {
        startActivity(
            Intent(this, dev.jumi.voice.copilot.CopilotLiveActivity::class.java)
        )
    }

    /** Opens the deep phone-control settings screen (host wiring). */
    private fun onOpenPhoneControl() {
        startActivity(
            Intent(this, dev.jumi.voice.phonecontrol.PhoneControlSettingsActivity::class.java)
        )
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
            val reply = try {
                val transport =
                    JumiRuntime.install(applicationContext)
                        as? JumiCoreBridge.HomeStatusTransport
                transport?.homeStatus()
            } catch (_: Throwable) {
                null
            } ?: JumiCoreBridge.UiHomeReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread { renderHome(reply) }
        }.start()
    }

    private fun renderHome(reply: JumiCoreBridge.UiHomeReply) {
        // Product Recovery: never claim Local/Ready while the runtime
        // or the local model is unavailable. Ready requires a loaded model.
        val modelReady = reply.ok && reply.modelLoaded
        if (::headerSubtitleText.isInitialized) {
            headerSubtitleText.text = getString(
                when {
                    !reply.ok -> R.string.chat_header_unavailable
                    !reply.modelLoaded -> R.string.chat_header_model_missing
                    else -> R.string.chat_header_subtitle
                }
            )
        }
        if (::privacyPulse.isInitialized) {
            privacyPulse.text = getString(
                when {
                    !reply.ok -> R.string.privacy_pulse_unavailable
                    !reply.modelLoaded -> R.string.privacy_pulse_model_missing
                    else -> R.string.privacy_pulse_local
                }
            )
            privacyPulse.setTextColor(
                ContextCompat.getColor(
                    this,
                    if (modelReady) R.color.jumi_local_cyan else R.color.jumi_warning_amber
                )
            )
        }
        if (::homeGreetingText.isInitialized) {
            homeGreetingText.text = greetingForHour() + " " + getString(
                when {
                    !reply.ok -> R.string.home_runtime_unavailable_suffix
                    !reply.modelLoaded -> R.string.home_model_missing_suffix
                    else -> R.string.home_ready_suffix
                }
            )
        }
        if (::homeReadySubtitle.isInitialized) {
            homeReadySubtitle.text = getString(
                when {
                    !reply.ok -> R.string.home_runtime_unavailable_suffix
                    !reply.modelLoaded -> R.string.home_model_missing_suffix
                    else -> R.string.home_ready_subtitle
                }
            )
        }
        if (!reply.ok) {
            todayText.text = getString(R.string.ui_unavailable)
            yourDataText.text = getString(R.string.ui_unavailable)
            permissionsHomeText.text = getString(R.string.ui_unavailable)
            memoryHomeText.text = getString(R.string.ui_unavailable)
            if (::homeTodayPanelText.isInitialized) {
                homeTodayPanelText.text = getString(R.string.ui_unavailable)
            }
            if (::homePermissionsPanelText.isInitialized) {
                homePermissionsPanelText.text = getString(R.string.ui_unavailable)
            }
            if (::homeMemoryPanelText.isInitialized) {
                homeMemoryPanelText.text = getString(R.string.ui_unavailable)
            }
            return
        }
        todayText.text = reply.todayText.ifBlank { getString(R.string.home_empty) }
        yourDataText.text = reply.yourDataText
        permissionsHomeText.text = reply.permissionsText
        memoryHomeText.text = reply.memoryText
        // Slice 67: mirror the same real values into the Home panels.
        if (::homeTodayPanelText.isInitialized) {
            homeTodayPanelText.text = todayText.text
        }
        if (::homePermissionsPanelText.isInitialized) {
            homePermissionsPanelText.text = permissionsHomeText.text
        }
        if (::homeMemoryPanelText.isInitialized) {
            homeMemoryPanelText.text = memoryHomeText.text
        }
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

    // Slice 68: Privacy Pulse detail. Fetches the gateway status
    // fresh, renders the same real panel text, then shows it with
    // the on-device processing line. No invented counts.
    private fun showPrivacyPulse() {
        Thread {
            val transport = permissionTransport()
            val status = transport?.permissionGatewayStatus()
            val grants = transport?.permissionGatewayGrants()
            runOnUiThread {
                renderPermissionPanel(status, grants)
                val body = permissionsHomeText.text.toString()
                addChatBubble(
                    getString(R.string.privacy_pulse_processing) +
                        if (body.isBlank()) "" else "\n" + body
                )
            }
        }.start()
    }

    // Slice 70: secure-box seam (both hosts implement it).
    private fun secureInputTransport(): JumiCoreBridge.SecureInputTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.SecureInputTransport

    private fun refreshSecureInputSheet() {
        Thread {
            val reply = secureInputTransport()?.secureInputStatus()
            runOnUiThread { renderSecureInputSheet(reply) }
        }.start()
    }

    private fun renderSecureInputSheet(reply: JumiCoreBridge.SecureInputReply?) {
        if (!::secureInputBar.isInitialized) return
        if (reply == null || !reply.hasPending || reply.requestId.isBlank()) {
            hideSecureInputSheet()
            return
        }
        val sameRequest =
            secureInputShown && secureInputRequestId == reply.requestId
        secureInputRequestId = reply.requestId
        secureInputKind = reply.kind
        if (sameRequest) return
        val heading = listOf(reply.fieldLabel, reply.destination)
            .filter { it.isNotBlank() }
            .joinToString(" \u00b7 ")
        secureInputTitle.text = listOf(
            heading.ifBlank { getString(R.string.secure_entry_title) },
            reply.purpose,
        ).filter { it.isNotBlank() }.joinToString("\n")
        secureInputField.hint = reply.fieldLabel.ifBlank {
            getString(R.string.secure_entry_title)
        }
        secureInputField.inputType =
            if (reply.kind == "one_time_code") {
                android.text.InputType.TYPE_CLASS_NUMBER or
                    android.text.InputType.TYPE_NUMBER_VARIATION_PASSWORD
            } else {
                android.text.InputType.TYPE_CLASS_TEXT or
                    android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
        secureInputField.contentDescription = getString(
            R.string.secure_entry_desc,
            reply.fieldLabel,
            reply.destination,
            reply.purpose,
        )
        secureInputSubmit.text = reply.submitLabel.ifBlank {
            getString(R.string.secure_submit_default)
        }
        secureInputBar.visibility = View.VISIBLE
        secureInputShown = true
    }

    private fun hideSecureInputSheet() {
        if (!::secureInputBar.isInitialized) return
        secureInputField.text.clear()
        secureInputBar.visibility = View.GONE
        secureInputShown = false
        secureInputRequestId = ""
        secureInputKind = ""
    }

    private fun submitSecureInputFromSheet() {
        val requestId = secureInputRequestId
        if (requestId.isBlank()) {
            hideSecureInputSheet()
            return
        }
        val value = secureInputField.text.toString()
        secureInputField.text.clear()
        if (value.isBlank()) return
        // Slice 104: a durable secret needs a fresh per-use biometric
        // unlock before Python custody is asked to store it. The
        // prompt's CryptoObject cipher is stashed host-side and used
        // by the very next custodyEncrypt call inside submit; without
        // a successful prompt this path cancels instead of storing.
        if (secureInputKind == "durable_secret") {
            val custody = KeystoreCustodyHolder.instance()
            if (custody != null) {
                custody.authenticateForEncrypt(
                    this,
                    getString(R.string.custody_biometric_title),
                    getString(R.string.custody_biometric_subtitle),
                    onSuccess = {
                        Thread {
                            val reply = secureInputTransport()
                                ?.submitSecureInput(requestId, value)
                            runOnUiThread {
                                hideSecureInputSheet()
                                if (reply?.ok != true) refreshSecureInputSheet()
                            }
                        }.start()
                    },
                    onError = {
                        Thread {
                            secureInputTransport()?.cancelSecureInput(requestId)
                            runOnUiThread {
                                hideSecureInputSheet()
                                refreshSecureInputSheet()
                            }
                        }.start()
                    },
                )
                return
            }
            // No custody instance: fall through to the normal submit,
            // where Python honestly refuses no_secure_custody.
        }
        Thread {
            val reply = secureInputTransport()?.submitSecureInput(requestId, value)
            runOnUiThread {
                hideSecureInputSheet()
                if (reply?.ok != true) refreshSecureInputSheet()
            }
        }.start()
    }

    private fun cancelSecureInputFromSheet() {
        val requestId = secureInputRequestId
        secureInputField.text.clear()
        hideSecureInputSheet()
        if (requestId.isBlank()) return
        Thread {
            secureInputTransport()?.cancelSecureInput(requestId)
        }.start()
    }

    // Slice 104: durable-custody state check. Owner tap only in
    // the details panel; the reply carries booleans/reason only
    // (no secret, no handle). Reports available only when the
    // registered Kotlin Keystore bridge is biometric-usable.
    private fun loadCustodyStatus() {
        Thread {
            val reply = secureInputTransport()?.secureCustodyStatus()
            runOnUiThread { renderCustodyStatus(reply) }
        }.start()
    }

    private fun renderCustodyStatus(
        reply: JumiCoreBridge.CustodyStatusReply?,
    ) {
        if (!::custodyStatusText.isInitialized) return
        custodyStatusText.text = when {
            reply == null -> getString(
                R.string.custody_status_failed, "unavailable"
            )
            reply.available -> getString(
                R.string.custody_status_available,
                getString(
                    if (reply.keystoreBacked) R.string.agent_yes
                    else R.string.agent_no
                ),
                reply.reason.ifBlank { "ok" }
            )
            else -> getString(
                R.string.custody_status_unavailable,
                reply.reason.ifBlank { "no_secure_custody" }
            )
        }
    }

    // Slice 105: vault panel, daily-on and relay host actions.
    // Owner taps only; retrieved values render solely into the
    // dedicated non-selectable panel views, never bubbles/logs.
    private fun relayTransport(): JumiCoreBridge.RelayTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.RelayTransport

    // Slice 109: web-search seam (owner taps only). The
    // template is the owner's own saved value; status replies
    // never echo it back.
    private fun searchWebTransport(): JumiCoreBridge.SearchWebTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.SearchWebTransport

    private fun loadCustodyEntries() {
        Thread {
            val reply = secureInputTransport()?.secureCustodyEntries()
            runOnUiThread {
                if (::custodyEntriesText.isInitialized) {
                    custodyEntriesText.text = when {
                        reply == null -> getString(R.string.custody_retrieve_failed)
                        reply.entriesText.isNotBlank() -> reply.entriesText
                        else -> getString(R.string.custody_entries_empty)
                    }
                }
            }
        }.start()
    }

    private fun requestDurableSecretFromPanel(kind: String, site: String) {
        Thread {
            val reply = secureInputTransport()?.requestDurableSecret(kind, site)
            runOnUiThread {
                if (reply?.ok != true && ::custodyStatusText.isInitialized) {
                    custodyStatusText.text = getString(
                        R.string.custody_status_unavailable,
                        reply?.reason?.ifBlank { "no_secure_custody" } ?: "unavailable"
                    )
                }
                refreshSecureInputSheet()
                loadCustodyStatus()
            }
        }.start()
    }

    private fun retrieveCustodyEntry(handle: String) {
        val trimmed = handle.trim()
        if (trimmed.isBlank()) return
        val custody = KeystoreCustodyHolder.instance()
        val ciphertext = custody?.custodyLoad(trimmed)
        if (custody == null || ciphertext.isNullOrBlank()) {
            if (::custodyRetrievedText.isInitialized) {
                custodyRetrievedText.text = getString(R.string.custody_retrieve_failed)
            }
            return
        }
        custody.authenticateForDecrypt(
            this,
            getString(R.string.custody_biometric_title),
            getString(R.string.custody_retrieve_subtitle),
            ciphertext,
            onSuccess = {
                Thread {
                    val reply = secureInputTransport()
                        ?.secureCustodyRetrieve(trimmed)
                    runOnUiThread {
                        if (::custodyRetrievedText.isInitialized) {
                            custodyRetrievedText.text =
                                if (reply?.ok == true) reply.value
                                else getString(R.string.custody_retrieve_failed)
                        }
                    }
                }.start()
            },
            onError = {
                runOnUiThread {
                    if (::custodyRetrievedText.isInitialized) {
                        custodyRetrievedText.text =
                            getString(R.string.custody_retrieve_failed)
                    }
                }
            },
        )
    }

    private fun turnDailyLearningOn() {
        Thread {
            val reply = dailyLearningTransport()
                ?.learningScheduleRequestMode("background_daily", "true")
            runOnUiThread {
                if (reply?.ok == true) {
                    DailyLearningScheduler.schedule(this@MainActivity)
                }
                renderLearningSchedule(reply)
            }
        }.start()
    }

    private fun loadRelayStatus() {
        Thread {
            val reply = relayTransport()?.relayStatus()
            runOnUiThread { renderRelayStatus(reply) }
        }.start()
    }

    private fun renderRelayStatus(reply: JumiCoreBridge.RelayReply?) {
        if (!::relayStatusText.isInitialized) return
        relayStatusText.text = if (reply == null) {
            getString(
                R.string.relay_status_line,
                getString(R.string.agent_no),
                "unavailable"
            )
        } else {
            getString(
                R.string.relay_status_line,
                getString(
                    if (reply.configured) R.string.agent_yes
                    else R.string.agent_no
                ),
                reply.reason.ifBlank { "ok" }
            )
        }
    }

    private fun saveRelayEndpoint(endpoint: String, relayToken: String) {
        val trimmed = endpoint.trim()
        val prefs = getSharedPreferences("jumi_relay", Context.MODE_PRIVATE)
        val effective = trimmed.ifBlank { DEFAULT_RELAY_ENDPOINT }
        if (trimmed.isBlank()) {
            prefs.edit().remove("endpoint").apply()
        } else {
            prefs.edit().putString("endpoint", trimmed).apply()
        }
        // Relay v3 token: a non-blank field replaces the stored
        // token (Keystore-encrypted, see RelayTokenStore); blank
        // keeps the saved one. The value itself is never shown in
        // status, chat or logs - status reports configured only.
        val enteredToken = relayToken.trim()
        val effectiveToken = if (enteredToken.isNotBlank()) {
            RelayTokenStore.save(this, enteredToken)
            enteredToken
        } else {
            RelayTokenStore.load(this)
        }
        Thread {
            val reply = relayTransport()?.configureRelayEndpoint(
                effective, effectiveToken
            )
            runOnUiThread { renderRelayStatus(reply) }
        }.start()
    }

    private fun syncRelayFromInputs(
        senderJumi: String,
        flowId: String,
        pairingId: String,
        projectId: String,
    ) {
        Thread {
            val reply = relayTransport()?.relaySync(
                senderJumi.trim(), flowId.trim(), pairingId.trim(), projectId.trim()
            )
            runOnUiThread { renderRelaySync(reply) }
        }.start()
    }

    private fun renderRelaySync(reply: JumiCoreBridge.RelayReply?) {
        if (!::relaySyncText.isInitialized) return
        relaySyncText.text = if (reply == null) {
            getString(R.string.relay_sync_unavailable)
        } else {
            val head = getString(
                R.string.relay_sync_result_line,
                reply.reason.ifBlank { "ok" },
                reply.received,
                reply.decrypted,
                reply.acked,
                reply.failed,
            )
            if (reply.messages.isEmpty()) {
                head
            } else {
                val body = reply.messages.joinToString("\n") { message ->
                    getString(R.string.relay_sync_message_line, message.msgId, message.text)
                }
                head + "\n" + body
            }
        }
    }

    // Slice 109: owner search template, mirroring the relay
    // endpoint save exactly (prefs first, then the Python
    // configure call validates; a refused template keeps
    // search unconfigured and the status line says so).
    private fun loadSearchStatus() {
        Thread {
            val reply = searchWebTransport()?.searchWebStatus()
            runOnUiThread { renderSearchStatus(reply) }
        }.start()
    }

    private fun renderSearchStatus(reply: JumiCoreBridge.SearchWebReply?) {
        if (!::searchStatusText.isInitialized) return
        searchStatusText.text = if (reply == null) {
            getString(
                R.string.search_status_line,
                getString(R.string.agent_no),
                "unavailable"
            )
        } else {
            getString(
                R.string.search_status_line,
                getString(
                    if (reply.configured) R.string.agent_yes
                    else R.string.agent_no
                ),
                reply.reason.ifBlank { "ok" }
            )
        }
    }

    private fun saveSearchTemplate(template: String) {
        val trimmed = template.trim()
        getSharedPreferences("jumi_search", Context.MODE_PRIVATE)
            .edit().putString("template", trimmed).apply()
        Thread {
            val reply = searchWebTransport()?.configureSearchWeb(trimmed)
            runOnUiThread { renderSearchStatus(reply) }
        }.start()
    }

    // Slice 109: copy the one user-picked photo into the
    // confined jumi-photos folder the Python reader already
    // serves metadata from. Capped copy, magic-byte extension
    // (mirrors the Python sniffer exactly), generated bare
    // name, no overwrite. The bytes never leave the phone and
    // no description is inferred from them.
    private fun importPickedPhoto(uri: android.net.Uri) {
        var savedName = ""
        var failure = "read_failed"
        val incoming = java.io.File(filesDir, "jumi-photos/.picked-incoming")
        try {
            val dir = java.io.File(filesDir, "jumi-photos")
            if (!dir.exists()) dir.mkdirs()
            var total = 0L
            val limit = 8L * 1024 * 1024
            contentResolver.openInputStream(uri)?.use { input ->
                incoming.outputStream().use { out ->
                    val buffer = ByteArray(8192)
                    while (true) {
                        val read = input.read(buffer)
                        if (read <= 0) break
                        total += read
                        if (total > limit) {
                            throw IllegalStateException("too_large")
                        }
                        out.write(buffer, 0, read)
                    }
                }
            } ?: throw IllegalStateException("no_stream")
            val ext = pickedPhotoExtension(incoming)
            if (ext == null) {
                incoming.delete()
                failure = "unsupported_image"
            } else {
                var candidate = java.io.File(
                    dir, "picked-${System.currentTimeMillis()}.$ext"
                )
                var suffix = 1
                while (candidate.exists()) {
                    candidate = java.io.File(
                        dir,
                        "picked-${System.currentTimeMillis()}-$suffix.$ext"
                    )
                    suffix++
                }
                if (incoming.renameTo(candidate)) {
                    savedName = candidate.name
                } else {
                    incoming.delete()
                    failure = "save_failed"
                }
            }
        } catch (t: Throwable) {
            failure = if (t.message == "too_large") "too_large" else "read_failed"
            try {
                incoming.delete()
            } catch (_: Throwable) {
            }
        }
        runOnUiThread {
            if (::photoStatusText.isInitialized) {
                photoStatusText.text = if (savedName.isNotBlank()) {
                    getString(R.string.photo_picker_saved, savedName)
                } else {
                    getString(R.string.photo_picker_failed, failure)
                }
            }
        }
    }

    // Magic-byte sniff mirroring ConfinedPhotoReader in
    // tools.py (jpeg/png/gif/webp first bytes). Returns the
    // file extension the Python reader will accept, or null.
    private fun pickedPhotoExtension(file: java.io.File): String? {
        val head = ByteArray(12)
        var readTotal = 0
        file.inputStream().use { input ->
            while (readTotal < head.size) {
                val read = input.read(head, readTotal, head.size - readTotal)
                if (read <= 0) break
                readTotal += read
            }
        }
        fun b(index: Int): Int = head[index].toInt() and 0xFF
        return when {
            readTotal >= 3 && b(0) == 0xFF && b(1) == 0xD8 && b(2) == 0xFF ->
                "jpg"
            readTotal >= 8 && b(0) == 137 && b(1) == 0x50 && b(2) == 0x4E &&
                b(3) == 0x47 && b(4) == 0x0D && b(5) == 0x0A &&
                b(6) == 0x1A && b(7) == 0x0A -> "png"
            readTotal >= 6 && b(0) == 0x47 && b(1) == 0x49 && b(2) == 0x46 &&
                b(3) == 0x38 && (b(4) == 0x37 || b(4) == 0x39) && b(5) == 0x61 ->
                "gif"
            readTotal >= 12 && b(0) == 0x52 && b(1) == 0x49 && b(2) == 0x46 &&
                b(3) == 0x46 && b(8) == 0x57 && b(9) == 0x45 &&
                b(10) == 0x42 && b(11) == 0x50 -> "webp"
            else -> null
        }
    }

    // Slice 71: manual-import seam + handlers. Preview item text
    // renders only into the dedicated non-selectable details view;
    // it is never added as a chat bubble, so it cannot reach chat
    // search or copy surfaces. Only counts reach the status line.
    private fun manualImportTransport(): JumiCoreBridge.ManualImportTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.ManualImportTransport

    private fun manualImportDestinationLabel(destination: String): String =
        when (destination) {
            "temporary" -> getString(R.string.import_dest_temporary)
            "project" -> getString(R.string.import_dest_project)
            "shared" -> getString(R.string.import_dest_shared)
            else -> getString(R.string.import_dest_personal)
        }

    private fun renderImportPreview(reply: JumiCoreBridge.ManualImportReply?) {
        if (!::importItemsText.isInitialized) return
        when {
            reply == null -> {
                importPreviewId = ""
                importItemsText.text = ""
                importStatusText.text =
                    getString(R.string.import_status_failed, "unavailable")
            }
            reply.ok -> {
                importPreviewId = reply.previewId
                importItemsText.text = reply.itemsText
                importStatusText.text = getString(
                    R.string.import_status_preview,
                    reply.count, reply.eligibleCount
                )
            }
            else -> {
                importPreviewId = ""
                importItemsText.text = ""
                importStatusText.text = getString(
                    R.string.import_status_failed,
                    reply.reason.ifBlank { "failed" }
                )
            }
        }
    }

    private fun previewManualImportPaste(text: String) {
        Thread {
            val reply = manualImportTransport()
                ?.manualImportPreview("paste", text, "")
            runOnUiThread { renderImportPreview(reply) }
        }.start()
    }

    private fun readImportFile(uri: android.net.Uri) {
        var filename = ""
        var text = ""
        try {
            contentResolver.query(
                uri,
                arrayOf(android.provider.OpenableColumns.DISPLAY_NAME),
                null, null, null
            )?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val idx = cursor.getColumnIndex(
                        android.provider.OpenableColumns.DISPLAY_NAME
                    )
                    if (idx >= 0) {
                        filename = cursor.getString(idx) ?: ""
                    }
                }
            }
            contentResolver.openInputStream(uri)?.use { input ->
                val buffer = ByteArray(100001)
                var total = 0
                while (total < buffer.size) {
                    val read = input.read(buffer, total, buffer.size - total)
                    if (read <= 0) break
                    total += read
                }
                text = String(buffer, 0, total, Charsets.UTF_8)
            }
        } catch (t: Throwable) {
            text = ""
        }
        if (text.isBlank()) {
            runOnUiThread {
                if (::importStatusText.isInitialized) {
                    importStatusText.text =
                        getString(R.string.import_status_failed, "read_failed")
                }
            }
            return
        }
        val reply = manualImportTransport()
            ?.manualImportPreview("file", text, filename)
        runOnUiThread { renderImportPreview(reply) }
    }

    private fun approveManualImportOnce() {
        val previewId = importPreviewId
        val destination = importDestination
        val selected = if (::importSelectionInput.isInitialized) {
            importSelectionInput.text.toString().trim()
        } else {
            ""
        }
        // Slice 85: only the chosen destination's own params are
        // sent (Project: id + participants incl. the owner;
        // Shared: explicit grantees; Temporary: 24h TTL). Personal
        // sends none of them, so it can never widen.
        val projectId = if (destination == "project" &&
            ::importProjectIdInput.isInitialized
        ) importProjectIdInput.text.toString().trim() else ""
        val participantsText = if (destination == "project" &&
            ::importParticipantsInput.isInitialized
        ) importParticipantsInput.text.toString().trim() else ""
        val sharedWithText = if (destination == "shared" &&
            ::importSharedWithInput.isInitialized
        ) importSharedWithInput.text.toString().trim() else ""
        val ttlSeconds = if (destination == "temporary") "86400" else ""
        if (previewId.isBlank() || destination.isBlank() || selected.isBlank()) {
            if (::importStatusText.isInitialized) {
                importStatusText.text = getString(R.string.import_status_none)
            }
            return
        }
        Thread {
            val reply = manualImportTransport()
                ?.manualImportApproveOnce(
                    previewId, destination, selected, projectId,
                    sharedWithText, participantsText, ttlSeconds
                )
            runOnUiThread {
                if (::importStatusText.isInitialized) {
                    importStatusText.text = when {
                        reply == null ->
                            getString(R.string.import_status_failed, "unavailable")
                        reply.ok -> getString(
                            R.string.import_status_stored,
                            reply.storedCount,
                            manualImportDestinationLabel(
                                reply.destination.ifBlank { destination }
                            )
                        )
                        else -> getString(
                            R.string.import_status_failed,
                            reply.reason.ifBlank { "failed" }
                        )
                    }
                }
                if (reply?.ok == true) {
                    importPreviewId = ""
                    if (::importItemsText.isInitialized) {
                        importItemsText.text = ""
                    }
                    if (::importSelectionInput.isInitialized) {
                        importSelectionInput.text.clear()
                    }
                    if (::importProjectIdInput.isInitialized) {
                        importProjectIdInput.text.clear()
                    }
                    if (::importParticipantsInput.isInitialized) {
                        importParticipantsInput.text.clear()
                    }
                    if (::importSharedWithInput.isInitialized) {
                        importSharedWithInput.text.clear()
                    }
                }
            }
        }.start()
    }

    private fun denyManualImport() {
        val previewId = importPreviewId
        importPreviewId = ""
        if (::importItemsText.isInitialized) importItemsText.text = ""
        if (::importStatusText.isInitialized) {
            importStatusText.text = getString(R.string.import_status_denied)
        }
        if (previewId.isBlank()) return
        Thread {
            manualImportTransport()?.manualImportDeny(previewId)
        }.start()
    }

    // Slice 81: session-time learning handlers. Every call runs
    // off the UI thread; confirm reaches Python only from these
    // owner taps. Slice 88: the learning picker now offers all
    // four destinations under learning's own separate Save
    // result to (never the import panel's state); only the
    // chosen destination's own params are sent - Personal none,
    // Project id+participants, Shared explicit grantees,
    // Temporary the 24h TTL - so Personal can never widen.
    private fun dailyLearningTransport(): JumiCoreBridge.DailyLearningTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.DailyLearningTransport

    private fun learningDestinationLabel(destination: String): String =
        when (destination) {
            "temporary" -> getString(R.string.import_dest_temporary)
            "shared" -> getString(R.string.learning_dest_shared)
            "project" -> getString(R.string.learning_dest_project)
            else -> getString(R.string.import_dest_personal)
        }

    private fun learningTtlText(destination: String): String =
        if (destination == "temporary") "86400" else ""

    // Slice 88: per-destination learning params, read on the UI
    // thread at tap time; untouched destinations send "".
    private fun learningProjectIdText(destination: String): String =
        if (destination == "project" &&
            ::learningProjectIdInput.isInitialized
        ) learningProjectIdInput.text.toString().trim() else ""

    private fun learningParticipantsText(destination: String): String =
        if (destination == "project" &&
            ::learningParticipantsInput.isInitialized
        ) learningParticipantsInput.text.toString().trim() else ""

    private fun learningSharedWithText(destination: String): String =
        if (destination == "shared" &&
            ::learningSharedWithInput.isInitialized
        ) learningSharedWithInput.text.toString().trim() else ""

    private fun loadLearningStatus() {
        Thread {
            val reply = dailyLearningTransport()?.dailyLearningStatus()
            runOnUiThread { renderLearning(reply) }
        }.start()
    }

    // Slice 102: learning-schedule state. Owner tap only; renders
    // into the learning status line and saves nothing. Shipped
    // schedule is session_time; background_daily stays design-only.
    private fun loadLearningScheduleStatus() {
        Thread {
            val reply = dailyLearningTransport()?.learningScheduleStatus()
            // Slice 105: an armed morning alarm leaves a due flag;
            // consume it here through Python's once-per-day rule.
            if (DailyLearningScheduler.consumeDue(this@MainActivity)) {
                val dueReply = dailyLearningTransport()?.dailyLearningCheckDue()
                if (dueReply?.due == true) {
                    runOnUiThread {
                        if (::learningStatusText.isInitialized) {
                            learningStatusText.text = getString(
                                R.string.learning_daily_due_line,
                                dueReply.nextRunAt.ifBlank { "-" }
                            )
                        }
                    }
                    return@Thread
                }
            }
            runOnUiThread { renderLearningSchedule(reply) }
        }.start()
    }

    private fun renderLearningSchedule(
        reply: JumiCoreBridge.DailyLearningReply?,
    ) {
        if (!::learningStatusText.isInitialized) return
        learningStatusText.text = when {
            reply == null -> getString(
                R.string.learning_schedule_status_failed, "unavailable"
            )
            !reply.ok -> getString(
                R.string.learning_schedule_status_failed,
                reply.reason.ifBlank { "failed" }
            )
            else -> getString(
                R.string.learning_schedule_status_line,
                reply.scheduleMode.ifBlank { "-" },
                getString(
                    if (reply.backgroundAvailable) R.string.agent_yes
                    else R.string.agent_no
                ),
                getString(
                    if (reply.backgroundApproved) R.string.agent_yes
                    else R.string.agent_no
                ),
                getString(
                    if (reply.schedulerShipped) R.string.agent_yes
                    else R.string.agent_no
                )
            )
        }
    }

    private fun previewLearningLast() {
        val destination = learningDestination
        if (destination.isBlank()) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_status_choose_destination)
            }
            return
        }
        val projectId = learningProjectIdText(destination)
        val participantsText = learningParticipantsText(destination)
        val sharedWithText = learningSharedWithText(destination)
        val ttlText = learningTtlText(destination)
        Thread {
            val reply = dailyLearningTransport()?.dailyLearningPreviewLast(
                destination, projectId, sharedWithText,
                participantsText, ttlText
            )
            runOnUiThread { renderLearning(reply) }
        }.start()
    }

    private fun confirmLearning(choice: String) {
        val previewId = learningPreviewId
        if (previewId.isBlank()) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_status_none)
            }
            return
        }
        Thread {
            val reply = dailyLearningTransport()
                ?.dailyLearningConfirm(previewId, choice)
            runOnUiThread { renderLearning(reply) }
        }.start()
    }

    private fun consolidateLearningLast() {
        val destination = learningDestination
        if (destination.isBlank()) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_status_choose_destination)
            }
            return
        }
        val projectId = learningProjectIdText(destination)
        val participantsText = learningParticipantsText(destination)
        val sharedWithText = learningSharedWithText(destination)
        val ttlText = learningTtlText(destination)
        Thread {
            val reply = dailyLearningTransport()
                ?.dailyLearningConsolidateLast(
                    destination, projectId, sharedWithText,
                    participantsText, ttlText
                )
            runOnUiThread { renderLearning(reply) }
        }.start()
    }

    private fun revokeLearningSession() {
        Thread {
            val reply = dailyLearningTransport()
                ?.dailyLearningRevokeSession()
            runOnUiThread { renderLearning(reply) }
        }.start()
    }

    private fun renderLearning(reply: JumiCoreBridge.DailyLearningReply?) {
        if (!::learningStatusText.isInitialized) return
        if (reply == null) {
            learningPreviewId = ""
            learningStatusText.text =
                getString(R.string.learning_status_failed, "unavailable")
            return
        }
        val pending = reply.hasPending || reply.previewId.isNotBlank()
        if (pending && (reply.reason == "preview_ready" ||
                reply.reason == "approval_required")) {
            learningPreviewId = reply.previewId
            if (::learningItemsText.isInitialized) {
                learningItemsText.text = reply.itemsText
            }
        }
        val stored = reply.ok && reply.storedCount > 0
        val denied = reply.ok && reply.reason == "denied"
        if (stored || denied) {
            learningPreviewId = ""
            if (::learningItemsText.isInitialized) {
                learningItemsText.text = ""
            }
        }
        if (stored) {
            // Slice 88: destination inputs clear only on a
            // stored success; denial/failure keeps what was typed.
            if (::learningProjectIdInput.isInitialized) {
                learningProjectIdInput.text.clear()
            }
            if (::learningParticipantsInput.isInitialized) {
                learningParticipantsInput.text.clear()
            }
            if (::learningSharedWithInput.isInitialized) {
                learningSharedWithInput.text.clear()
            }
        }
        learningStatusText.text = when {
            stored -> getString(
                R.string.learning_status_stored,
                reply.storedCount,
                learningDestinationLabel(
                    reply.destination.ifBlank { learningDestination }
                )
            ) + if (reply.receiptText.isNotBlank()) {
                "\n" + reply.receiptText
            } else {
                ""
            }
            denied -> getString(R.string.learning_status_denied)
            reply.ok -> getString(
                R.string.learning_status_counts,
                reply.learnedCount,
                getString(
                    if (reply.hasPending) R.string.learning_pending_yes
                    else R.string.learning_pending_no
                )
            )
            reply.reason == "approval_required" -> getString(
                R.string.learning_status_preview,
                reply.eligibleCount,
                learningDestinationLabel(
                    reply.destination.ifBlank { learningDestination }
                )
            )
            else -> getString(
                R.string.learning_status_failed,
                reply.reason.ifBlank { "failed" }
            )
        }
    }

    // Slice 93: learned-item handlers. Every call runs off the
    // UI thread and only from these owner taps in the learning
    // section; the chat send path cannot reach edit/delete.
    // Inspect loads the owner's own learned text into the edit
    // box; edit/delete act on the typed id only, and the service
    // preserves the saved scope exactly.
    private fun learnedEntryIdOrNull(): Int? =
        if (::learningEntryIdInput.isInitialized) {
            learningEntryIdInput.text.toString().trim().toIntOrNull()
        } else {
            null
        }

    private fun loadLearnedItems() {
        Thread {
            val reply = dailyLearningTransport()?.dailyLearnedList()
            runOnUiThread { renderLearnedManage(reply, "list") }
        }.start()
    }

    private fun inspectLearnedItem() {
        val entryId = learnedEntryIdOrNull()
        if (entryId == null) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_manage_bad_id)
            }
            return
        }
        Thread {
            val reply = dailyLearningTransport()
                ?.dailyLearnedInspect(entryId)
            runOnUiThread { renderLearnedManage(reply, "inspect") }
        }.start()
    }

    private fun editLearnedItem() {
        val entryId = learnedEntryIdOrNull()
        if (entryId == null) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_manage_bad_id)
            }
            return
        }
        val newText = if (::learningEditInput.isInitialized) {
            learningEditInput.text.toString()
        } else {
            ""
        }
        Thread {
            val reply = dailyLearningTransport()
                ?.dailyLearnedEdit(entryId, newText)
            runOnUiThread { renderLearnedManage(reply, "edit") }
        }.start()
    }

    private fun deleteLearnedItem() {
        val entryId = learnedEntryIdOrNull()
        if (entryId == null) {
            if (::learningStatusText.isInitialized) {
                learningStatusText.text =
                    getString(R.string.learning_manage_bad_id)
            }
            return
        }
        AlertDialog.Builder(this@MainActivity)
            .setTitle(R.string.learning_delete_button)
            .setMessage(R.string.learning_delete_confirm)
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(R.string.learning_delete_button) { _, _ ->
                Thread {
                    val reply = dailyLearningTransport()
                        ?.dailyLearnedDelete(entryId)
                    runOnUiThread { renderLearnedManage(reply, "delete") }
                }.start()
            }
            .show()
    }

    private fun renderLearnedManage(
        reply: JumiCoreBridge.DailyLearningReply?,
        op: String,
    ) {
        if (!::learningStatusText.isInitialized) return
        if (reply == null) {
            learningStatusText.text = getString(
                R.string.learning_manage_status_failed, "unavailable"
            )
            return
        }
        if (!reply.ok) {
            learningStatusText.text = getString(
                R.string.learning_manage_status_failed,
                reply.reason.ifBlank { "failed" }
            )
            return
        }
        if (::learningManagedText.isInitialized) {
            if (reply.itemsText.isNotBlank() || op == "list") {
                learningManagedText.text = reply.itemsText
            }
        }
        learningStatusText.text = when (op) {
            "inspect" -> {
                if (::learningEditInput.isInitialized) {
                    learningEditInput.setText(reply.text)
                }
                getString(
                    R.string.learning_manage_status_inspected,
                    reply.entryId,
                    learningDestinationLabel(reply.destination)
                )
            }
            "edit" -> {
                if (::learningEntryIdInput.isInitialized) {
                    learningEntryIdInput.setText(
                        reply.entryId.toString()
                    )
                }
                getString(
                    R.string.learning_manage_status_edited,
                    reply.entryId,
                    learningDestinationLabel(reply.destination)
                )
            }
            "delete" -> {
                if (::learningEditInput.isInitialized) {
                    learningEditInput.text.clear()
                }
                getString(R.string.learning_manage_status_deleted)
            }
            else -> getString(
                R.string.learning_manage_status_listed,
                reply.learnedItemsCount
            )
        }
    }

    // Slice 84: Network peer-E2E panel handlers. Every call
    // runs off the UI thread; pinning happens only from these
    // owner taps (typed peer id + that peer's PUBLIC key). Own
    // public key is shareable by design; a private key is never
    // requested, shown, or sent to Python from here.
    private fun peerE2eTransport(): JumiCoreBridge.PeerE2ePanelTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.PeerE2ePanelTransport

    private fun loadPeerE2eStatus() {
        Thread {
            val reply = peerE2eTransport()?.peerE2ePanelStatus()
            runOnUiThread { renderPeerE2e(reply) }
        }.start()
    }

    private fun pinPeerE2eFromInputs() {
        val peerJumi = if (::peerE2ePeerInput.isInitialized) {
            peerE2ePeerInput.text.toString().trim()
        } else {
            ""
        }
        val publicKey = if (::peerE2eKeyInput.isInitialized) {
            peerE2eKeyInput.text.toString()
                .filter { ch -> !ch.isWhitespace() }
        } else {
            ""
        }
        Thread {
            val reply = peerE2eTransport()?.peerE2ePinKey(peerJumi, publicKey)
            runOnUiThread { renderPeerE2e(reply) }
        }.start()
    }

    private fun revokePeerE2eFromInputs() {
        val peerJumi = if (::peerE2ePeerInput.isInitialized) {
            peerE2ePeerInput.text.toString().trim()
        } else {
            ""
        }
        Thread {
            val reply = peerE2eTransport()?.peerE2eRevokePeerKey(peerJumi)
            runOnUiThread { renderPeerE2e(reply) }
        }.start()
    }

    // Slice 135: show this Jumi's QR invite. The link carries
    // only PUBLIC material (id + public key + fingerprint); the
    // QR bitmap is rendered from the returned link text. Runs
    // off the UI thread like the other panel handlers.
    private fun makePeerE2eQrInvite() {
        Thread {
            val reply = peerE2eTransport()?.peerE2eQrInviteMake()
            runOnUiThread { renderPeerE2eQr(reply, isReply = false) }
        }.start()
    }

    // Slice 135: pin the peer in a scanned/pasted invite link.
    // Reading the link field happens here on the owner tap;
    // accept delegates to the shipped register rules and
    // creates no grant and no sync permission by itself.
    private fun acceptPeerE2eQrInvite() {
        val link = if (::peerE2eKeyInput.isInitialized) {
            peerE2eKeyInput.text.toString().trim()
        } else {
            ""
        }
        Thread {
            val reply = peerE2eTransport()?.peerE2eQrInviteAccept(link)
            runOnUiThread { renderPeerE2eQr(reply, isReply = true) }
        }.start()
    }

    private fun scanPeerE2eQrInvite() {
        peerE2eQrScan.launch(Intent(this, QrScanActivity::class.java))
    }

    private fun renderPeerE2eQr(
        reply: JumiCoreBridge.PeerE2ePanelReply?,
        isReply: Boolean,
    ) {
        renderPeerE2e(reply)
        if (!::peerE2eQrImage.isInitialized) return
        val link = if (isReply) {
            reply?.replyLink.orEmpty()
        } else {
            reply?.qrLink.orEmpty()
        }
        if (link.isBlank()) {
            peerE2eQrImage.visibility = View.GONE
            if (::peerE2eQrLinkText.isInitialized) {
                peerE2eQrLinkText.text =
                    getString(R.string.peere2e_qr_unavailable)
            }
            return
        }
        // QrPairing.encode fails honestly (null) past its cap;
        // the selectable link text below stays the fallback.
        val bitmap = QrPairing.encode(link)
        if (bitmap == null) {
            peerE2eQrImage.visibility = View.GONE
            if (::peerE2eStatusText.isInitialized) {
                peerE2eStatusText.text =
                    getString(R.string.peere2e_qr_unavailable)
            }
        } else {
            peerE2eQrImage.setImageBitmap(bitmap)
            peerE2eQrImage.visibility = View.VISIBLE
        }
        if (::peerE2eQrLinkText.isInitialized) {
            peerE2eQrLinkText.text = link
        }
        if (::peerE2eStatusText.isInitialized && reply != null && reply.ok) {
            peerE2eStatusText.text = if (isReply) {
                getString(
                    R.string.peere2e_qr_accepted_line,
                    reply.peerJumi.ifBlank { "-" },
                    reply.peerFingerprint.ifBlank { "-" },
                )
            } else {
                getString(
                    R.string.peere2e_qr_status_line,
                    reply.localJumi.ifBlank { "-" },
                    reply.localFingerprint.ifBlank { "-" },
                )
            }
        }
    }

    private fun renderPeerE2e(reply: JumiCoreBridge.PeerE2ePanelReply?) {
        if (!::peerE2eStatusText.isInitialized) return
        if (reply == null) {
            peerE2eStatusText.text =
                getString(R.string.peere2e_status_failed, "unavailable")
            return
        }
        if (::peerE2ePublicText.isInitialized) {
            peerE2ePublicText.text = reply.publicKeyB64.ifBlank {
                getString(R.string.peere2e_public_none)
            }
        }
        if (::peerE2ePeersText.isInitialized) {
            peerE2ePeersText.text = reply.peersText.ifBlank {
                getString(R.string.peere2e_peers_none)
            }
        }
        // Slice 140: pinned peers double as group picker choices.
        // peerCount guards the empty placeholder text, whose first
        // word must never be mistaken for a peer id.
        if (::groupPickerRows.isInitialized) {
            groupPickerPeers = if (reply.peerCount > 0) {
                parsePinnedPeers(reply.peersText)
            } else {
                emptyList()
            }
            rebuildGroupPicker()
        }
        peerE2eStatusText.text = when {
            !reply.configured -> getString(R.string.peere2e_status_no_book)
            !reply.ok -> getString(
                R.string.peere2e_status_failed,
                reply.reason.ifBlank { "failed" }
            )
            else -> getString(
                R.string.peere2e_status_line,
                if (reply.available) getString(R.string.agent_yes)
                else getString(R.string.agent_no),
                reply.localJumi.ifBlank { "-" },
                reply.localFingerprint.ifBlank { "-" },
                reply.peerCount
            ) + if (reply.peerCount == 0) {
                "\n" + getString(R.string.peere2e_status_pin_first)
            } else {
                ""
            }
        }
    }


    // Slice 138: phone-invite handlers. Contacts are queried only
    // here, on owner tap, after READ_CONTACTS is granted. The
    // cleaned rows render locally; Invite shares the existing
    // public-only QR invite link through the Android chooser the
    // owner picks from - no silent SMS, and no number ever enters
    // the link, the share text, a log or the relay.
    private fun requestInviteContacts() {
        if (::inviteStatusText.isInitialized) {
            inviteStatusText.text =
                getString(R.string.invite_permission_rationale)
        }
        if (ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.READ_CONTACTS,
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            loadInviteContacts()
        } else {
            contactsPermission.launch(Manifest.permission.READ_CONTACTS)
        }
    }

    private fun renderInviteDenied() {
        if (::inviteStatusText.isInitialized) {
            inviteStatusText.text = getString(R.string.invite_status_denied)
        }
    }

    private fun loadInviteContacts() {
        val query = if (::inviteSearchInput.isInitialized) {
            inviteSearchInput.text.toString()
        } else {
            ""
        }
        Thread {
            val reply = try {
                val items = org.json.JSONArray()
                val projection = arrayOf(
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                    ContactsContract.CommonDataKinds.Phone.NUMBER,
                )
                val cursor = contentResolver.query(
                    ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                    projection,
                    null,
                    null,
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC",
                )
                cursor?.use {
                    while (it.moveToNext() && items.length() < 300) {
                        val obj = org.json.JSONObject()
                        obj.put("name", it.getString(0) ?: "")
                        obj.put("number", it.getString(1) ?: "")
                        items.put(obj)
                    }
                }
                peerE2eTransport()?.phoneInviteClean(items.toString(), query)
            } catch (e: SecurityException) {
                null
            }
            runOnUiThread { renderInviteContacts(reply) }
        }.start()
    }

    private fun renderInviteContacts(reply: JumiCoreBridge.PeerE2ePanelReply?) {
        inviteContactsData.clear()
        if (reply != null && reply.ok) {
            for (line in reply.contactsText.lines()) {
                val parts = line.split("\t")
                if (parts.size == 2) {
                    inviteContactsData.add(Pair(parts[0], parts[1]))
                }
            }
        }
        rebuildInviteRows()
        if (!::inviteStatusText.isInitialized) return
        inviteStatusText.text = when {
            reply == null || !reply.ok ->
                getString(R.string.invite_status_denied)
            reply.contactCount == 0 ->
                getString(R.string.invite_status_empty)
            else -> getString(R.string.invite_status_loaded, reply.contactCount)
        }
    }

    private fun filterInviteRows(query: String) {
        rebuildInviteRows(query.trim())
    }

    private fun rebuildInviteRows(query: String = "") {
        if (!::inviteRows.isInitialized) return
        inviteRows.removeAllViews()
        val needle = query.lowercase(Locale.US)
        val digits = query.filter { it.isDigit() }
        for ((name, number) in inviteContactsData) {
            if (needle.isNotBlank() &&
                !name.lowercase(Locale.US).contains(needle) &&
                (digits.isEmpty() ||
                    !number.filter { it.isDigit() }.contains(digits))
            ) {
                continue
            }
            inviteRows.addView(inviteRowView(name, number))
        }
    }

    private fun inviteInitials(name: String): String {
        val words = name.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }
        if (words.isEmpty()) return "?"
        return words.take(2).joinToString("") {
            it.first().uppercase(Locale.US)
        }
    }

    private fun inviteRowView(name: String, number: String): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val avatar = TextView(this).apply {
            text = inviteInitials(name)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            }
            contentDescription = name.ifBlank { number }
        }
        val middle = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        middle.addView(TextView(this).apply {
            text = name.ifBlank { number }
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        })
        middle.addView(TextView(this).apply {
            text = number + " \u00b7 " + getString(R.string.invite_status_not_connected)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(4), 0, dp(4))
        })
        val inviteButton = Button(this).apply {
            text = getString(R.string.invite_button)
            contentDescription =
                getString(R.string.invite_button) + " " + name.ifBlank { number }
            minimumHeight = dp(48)
            setOnClickListener { inviteContact(name) }
        }
        row.addView(avatar)
        row.addView(middle)
        row.addView(inviteButton)
        return row
    }

    private fun inviteContact(name: String) {
        if (inviteBusy) return
        inviteBusy = true
        if (::inviteStatusText.isInitialized) {
            inviteStatusText.text = getString(R.string.invite_choosing)
        }
        Thread {
            var shareText = ""
            try {
                val invite = peerE2eTransport()?.peerE2eQrInviteMake()
                val link = invite?.qrLink.orEmpty()
                if (link.isNotBlank()) {
                    val share =
                        peerE2eTransport()?.phoneInviteShareText(link, name)
                    if (share != null && share.ok) shareText = share.shareText
                }
            } catch (t: Throwable) {
                shareText = ""
            }
            runOnUiThread {
                inviteBusy = false
                if (shareText.isNotBlank()) {
                    launchInviteShare(shareText)
                } else if (::inviteStatusText.isInitialized) {
                    inviteStatusText.text =
                        getString(R.string.invite_share_failed)
                }
            }
        }.start()
    }

    private fun inviteContactManual() {
        // The typed number is a local label only: it is never sent
        // to Python, put in the link, or shared. The chooser text
        // is the same public invite link used for contact rows.
        inviteContact("")
    }

    private fun launchInviteShare(text: String) {
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, getString(R.string.invite_share_subject))
            putExtra(Intent.EXTRA_TEXT, text)
        }
        startActivity(
            Intent.createChooser(send, getString(R.string.invite_share_subject))
        )
    }

    // Slice 139: group handlers (details panel only). Every call
    // runs off the UI thread; groupBusy always resets on the UI
    // thread. Renders are metadata-only: project/member ids, grant
    // status words and per-recipient publish reasons - never entry
    // text, keys or packet bodies.
    // Slice 140: pinned-peer picker. Choices are parsed from the
    // shipped peersText lines (peer id, space, fingerprint); the
    // local selection only fills the existing create/add calls.
    // Manual comma/single inputs below remain as fallback.
    private fun parsePinnedPeers(peersText: String): List<String> {
        val out = mutableListOf<String>()
        for (line in peersText.lines()) {
            val peer = line.trim().substringBefore(" ")
                .substringBefore("\t").trim()
            if (peer.isNotEmpty() && !out.contains(peer)) out.add(peer)
        }
        return out
    }

    private fun manualGroupMembers(): List<String> {
        if (!::groupMemberInput.isInitialized) return emptyList()
        return groupMemberInput.text.toString().split(",")
            .map { it.trim() }.filter { it.isNotEmpty() }
    }

    private fun refreshGroupCreateEnabled() {
        if (!::groupCreateButton.isInitialized) return
        val pickerCount = groupPickerSelected
            .count { groupPickerPeers.contains(it) }
        groupCreateButton.isEnabled =
            !groupBusy && (pickerCount >= 2 ||
                manualGroupMembers().size >= 2)
    }

    private fun rebuildGroupPicker() {
        if (!::groupPickerRows.isInitialized) return
        groupPickerRows.removeAllViews()
        val stale = groupPickerSelected
            .filter { !groupPickerPeers.contains(it) }
        groupPickerSelected.removeAll(stale.toSet())
        for (peer in groupPickerPeers) {
            groupPickerRows.addView(groupPickerRowView(peer))
        }
        if (::groupPickerStatusText.isInitialized) {
            groupPickerStatusText.text = when {
                groupPickerPeers.isEmpty() ->
                    getString(R.string.group_picker_empty)
                groupPickerSelected.isEmpty() ->
                    getString(R.string.group_picker_hint)
                else -> getString(
                    R.string.group_picker_selected_line,
                    groupPickerSelected.size,
                )
            }
        }
        refreshGroupCreateEnabled()
    }

    private fun groupPickerRowView(peer: String): View {
        val selected = groupPickerSelected.contains(peer)
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val avatar = TextView(this).apply {
            text = inviteInitials(peer)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            }
            contentDescription = peer
        }
        val middle = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        middle.addView(TextView(this).apply {
            text = peer
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        })
        middle.addView(TextView(this).apply {
            text = if (selected) {
                getString(R.string.group_picker_selected_button)
            } else {
                getString(R.string.group_picker_select_button)
            }
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(4), 0, dp(4))
        })
        val pickButton = Button(this).apply {
            text = if (selected) {
                getString(R.string.group_picker_selected_button)
            } else {
                getString(R.string.group_picker_select_button)
            }
            contentDescription = text.toString() + " " + peer
            minimumHeight = dp(48)
            setOnClickListener { toggleGroupPickerPeer(peer) }
        }
        row.addView(avatar)
        row.addView(middle)
        row.addView(pickButton)
        return row
    }

    private fun toggleGroupPickerPeer(peer: String) {
        if (groupBusy) return
        if (groupPickerSelected.contains(peer)) {
            groupPickerSelected.remove(peer)
        } else {
            groupPickerSelected.add(peer)
        }
        rebuildGroupPicker()
    }

    // Slice 140: member rows parsed from the shipped membersText
    // lines (project, member, status, granted|no_grant). Status
    // is always a word, never colour-only. Remove needs a second
    // tap on the same row before the gated call runs.
    private fun rebuildGroupMemberRows(membersText: String) {
        if (!::groupMemberRows.isInitialized) return
        groupMemberRows.removeAllViews()
        var armedStillThere = false
        for (line in membersText.lines()) {
            val parts = line.split("\t")
            if (parts.size < 4) continue
            val projectId = parts[0].trim()
            val member = parts[1].trim()
            val status = parts[2].trim()
            val granted = parts[3].trim() == "granted"
            val key = projectId + "\t" + member
            if (key == groupRemoveArmKey) armedStillThere = true
            groupMemberRows.addView(
                groupMemberRowView(projectId, member, status, granted)
            )
        }
        if (!armedStillThere) groupRemoveArmKey = ""
    }

    private fun groupMemberRowView(
        projectId: String,
        member: String,
        status: String,
        granted: Boolean,
    ): View {
        val key = projectId + "\t" + member
        val armed = key == groupRemoveArmKey
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val avatar = TextView(this).apply {
            text = inviteInitials(member)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            gravity = Gravity.CENTER
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            }
            contentDescription = member
        }
        val middle = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        middle.addView(TextView(this).apply {
            text = member
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        })
        middle.addView(TextView(this).apply {
            val grantWord = if (granted) {
                getString(R.string.group_grant_granted)
            } else {
                getString(R.string.group_grant_none)
            }
            text = projectId + " \u00b7 " + status + " \u00b7 " + grantWord
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(4), 0, dp(4))
        })
        val removeButton = Button(this).apply {
            text = if (armed) {
                getString(R.string.group_remove_confirm_button)
            } else {
                getString(R.string.group_remove_button)
            }
            contentDescription =
                getString(R.string.group_remove_button) + " " + member
            minimumHeight = dp(48)
            setOnClickListener {
                onGroupMemberRemoveTapped(projectId, member)
            }
        }
        row.addView(avatar)
        row.addView(middle)
        row.addView(removeButton)
        return row
    }

    private fun onGroupMemberRemoveTapped(projectId: String, member: String) {
        if (groupBusy) return
        val key = projectId + "\t" + member
        if (groupRemoveArmKey != key) {
            groupRemoveArmKey = key
            if (::groupStatusText.isInitialized) {
                groupStatusText.text =
                    getString(R.string.group_remove_confirm_line, member)
            }
            if (::groupMembersText.isInitialized) {
                rebuildGroupMemberRows(groupMembersText.text.toString())
            }
            return
        }
        groupRemoveArmKey = ""
        runGroupCall {
            peerE2eTransport()?.groupRemove(projectId, member)
        }
    }

    private fun renderGroup(reply: JumiCoreBridge.PeerE2ePanelReply?) {
        if (::groupMembersText.isInitialized) {
            groupMembersText.text = reply?.membersText
                ?.ifBlank { getString(R.string.group_status_none) }
                ?: getString(R.string.group_status_none)
        }
        rebuildGroupMemberRows(reply?.membersText.orEmpty())
        if (!::groupStatusText.isInitialized) return
        val projectLabel = reply?.groupsText?.lines()?.firstOrNull()
            ?.substringBefore("\t")?.ifBlank { "-" } ?: "-"
        var status = getString(
            R.string.group_result_line,
            reply?.reason?.ifBlank { "failed" } ?: "unavailable",
            projectLabel,
            reply?.sentCount ?: 0,
            reply?.failedCount ?: 0,
        )
        val results = reply?.resultsText.orEmpty()
        if (results.isNotBlank()) {
            status += "\n" + getString(R.string.group_delivery_header)
            status += "\n" + results
        }
        groupStatusText.text = status
        refreshGroupCreateEnabled()
    }

    private fun runGroupCall(
        call: () -> JumiCoreBridge.PeerE2ePanelReply?,
    ) {
        if (groupBusy) return
        groupBusy = true
        if (::groupStatusText.isInitialized) {
            groupStatusText.text = getString(R.string.group_busy)
        }
        Thread {
            val reply = try { call() } catch (t: Throwable) { null }
            runOnUiThread {
                groupBusy = false
                renderGroup(reply)
            }
        }.start()
    }

    private fun groupIdText(): String =
        if (::groupIdInput.isInitialized) groupIdInput.text.toString().trim()
        else ""

    private fun createGroupFromInputs() {
        val members = org.json.JSONArray()
        val picked = groupPickerPeers.filter { groupPickerSelected.contains(it) }
        if (picked.isNotEmpty()) {
            picked.forEach { members.put(it) }
        } else if (::groupMemberInput.isInitialized) {
            groupMemberInput.text.toString().split(",")
                .map { it.trim() }.filter { it.isNotEmpty() }
                .forEach { members.put(it) }
        }
        val pid = groupIdText()
        runGroupCall {
            peerE2eTransport()?.groupCreate(pid, members.toString())
        }
    }

    private fun addGroupMemberFromInputs() {
        if (groupBusy) return
        val pid = groupIdText()
        val picked = groupPickerPeers.filter { groupPickerSelected.contains(it) }
        if (picked.size > 1) {
            if (::groupStatusText.isInitialized) {
                groupStatusText.text =
                    getString(R.string.group_picker_add_one)
            }
            return
        }
        val member = if (picked.size == 1) {
            picked[0]
        } else if (::groupMemberInput.isInitialized) {
            groupMemberInput.text.toString().trim()
        } else { "" }
        runGroupCall {
            peerE2eTransport()?.groupAdd(pid, member)
        }
    }

    private fun removeGroupMemberFromInputs() {
        val pid = groupIdText()
        val member = if (::groupMemberInput.isInitialized) {
            groupMemberInput.text.toString().trim()
        } else { "" }
        runGroupCall {
            peerE2eTransport()?.groupRemove(pid, member)
        }
    }

    private fun publishGroupToInputs(flowId: String, pairingId: String) {
        if (groupBusy) return
        groupBusy = true
        if (::groupStatusText.isInitialized) {
            groupStatusText.text = getString(R.string.group_busy)
        }
        val pid = groupIdText()
        val text = if (::groupPublishInput.isInitialized) {
            groupPublishInput.text.toString()
        } else { "" }
        Thread {
            val reply = try {
                peerE2eTransport()?.groupPublish(pid, text, flowId, pairingId)
            } catch (t: Throwable) { null }
            var relaySent = 0
            var relayFailed = 0
            val packetsJson = reply?.packetsJson.orEmpty()
            if (packetsJson.isNotBlank()) {
                try {
                    val arr = org.json.JSONArray(packetsJson)
                    for (i in 0 until arr.length()) {
                        val entry = arr.optJSONObject(i) ?: continue
                        val packet = entry.optJSONObject("packet") ?: continue
                        val sendReply = relayTransport()
                            ?.relaySendEnvelope(packet.toString())
                        if (sendReply != null && sendReply.ok) relaySent++
                        else relayFailed++
                    }
                } catch (t: Throwable) {
                    relayFailed++
                }
            }
            val relayLine = getString(
                R.string.group_relay_line, relaySent, relayFailed
            )
            runOnUiThread {
                groupBusy = false
                renderGroup(reply)
                if (::groupStatusText.isInitialized) {
                    groupStatusText.text =
                        groupStatusText.text.toString() + "\n" + relayLine
                }
            }
        }.start()
    }

    // Slice 79: multi-agent setup handlers. Every call runs off
    // the UI thread; Enable reaches Python with confirmed=true
    // only from the owner's confirm dialog on each agent row.
    // Rendering is text-first (word status, never colour-only),
    // stacked full-width 48dp buttons for small screens.
    private fun agentRosterTransport(): JumiCoreBridge.AgentRosterTransport? =
        JumiRuntime.install(applicationContext)
            as? JumiCoreBridge.AgentRosterTransport

    private fun agentInputText(field: EditText): String =
        if (::agentNameInput.isInitialized) field.text.toString().trim() else ""

    private fun loadAgentRoster() {
        Thread {
            val reply = agentRosterTransport()?.agentRosterList()
            runOnUiThread { renderAgentRoster(reply, false) }
        }.start()
    }

    private fun addAgentFromInputs() {
        val name = agentInputText(agentNameInput)
        val role = agentInputText(agentRoleInput)
        val variant = agentInputText(agentMascotInput)
        val tasks = agentInputText(agentTasksInput)
        val instruction = agentInputText(agentInstructionInput)
        Thread {
            val reply = agentRosterTransport()?.agentRosterAdd(
                name, role, variant, tasks, instruction
            )
            runOnUiThread { renderAgentRoster(reply, false) }
        }.start()
    }

    private fun updateAgentFromInputs() {
        val agentId = agentInputText(agentIdInput)
        val name = agentInputText(agentNameInput)
        val role = agentInputText(agentRoleInput)
        val variant = agentInputText(agentMascotInput)
        val tasks = agentInputText(agentTasksInput)
        val instruction = agentInputText(agentInstructionInput)
        Thread {
            val reply = agentRosterTransport()?.agentRosterUpdate(
                agentId, name, role, variant, tasks, instruction
            )
            runOnUiThread { renderAgentRoster(reply, false) }
        }.start()
    }

    private fun setAgentEnabled(agentId: String, enabled: Boolean, confirmed: Boolean) {
        Thread {
            val reply = agentRosterTransport()?.agentRosterSetEnabled(
                agentId, enabled.toString(), confirmed.toString()
            )
            runOnUiThread { renderAgentRoster(reply, false) }
        }.start()
    }

    private fun removeAgent(agentId: String) {
        Thread {
            val reply = agentRosterTransport()?.agentRosterRemove(agentId)
            runOnUiThread { renderAgentRoster(reply, false) }
        }.start()
    }

    private fun checkAgentExecution(agentId: String, task: String) {
        Thread {
            val reply = agentRosterTransport()?.agentRosterExecute(
                agentId, task, "file", "read", ""
            )
            runOnUiThread { renderAgentRoster(reply, true) }
        }.start()
    }

    // Slice 110: owner scope acts. A scope can only NARROW the
    // default-deny gateway; revoke is instant. Host-invoked only
    // from owner taps, never reachable from transcript text.
    private fun grantAgentScope(agentId: String) {
        Thread {
            val reply = agentRosterTransport()?.agentScopeGrant(
                agentId, "file", "read"
            )
            runOnUiThread { renderAgentScope(reply) }
        }.start()
    }

    private fun revokeAgentScope(agentId: String) {
        Thread {
            val reply = agentRosterTransport()?.agentScopeRevoke(agentId)
            runOnUiThread { renderAgentScope(reply) }
        }.start()
    }

    private fun showAgentScopeStatus(agentId: String) {
        Thread {
            val reply = agentRosterTransport()?.agentScopeStatus(agentId)
            runOnUiThread { renderAgentScope(reply) }
        }.start()
    }

    private fun renderAgentScope(reply: JumiCoreBridge.AgentRosterReply?) {
        if (!::agentStatusText.isInitialized) return
        agentStatusText.text = if (reply == null) {
            getString(R.string.agent_status_failed, "unavailable")
        } else {
            getString(
                R.string.agent_scope_status_line,
                getString(if (reply.scopeEnforced) R.string.agent_yes else R.string.agent_no),
                getString(if (reply.scopeRevoked) R.string.agent_yes else R.string.agent_no),
                reply.scopeResources.ifBlank { "-" },
                reply.scopeCapabilities.ifBlank { "-" },
                reply.reason.ifBlank { "ok" }
            )
        }
    }

    // Slice 123: bounded multi-agent team acts. One sub-task
    // runs at a time inside Python (sequential-first) and the
    // rest queue FIFO;
    // every sub-task re-runs the one roster gate with
    // confirmed=false (file/read, same as the Check above).
    // Host-invoked only from owner taps, never from transcript.
    private fun submitAgentTeam() {
        val planId = agentInputText(agentTeamPlanInput)
        val agentIds = agentInputText(agentTeamAgentIdsInput)
        val tasks = agentInputText(agentTeamTasksInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamSubmit(
                planId, agentIds, tasks, "file", "read"
            )
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun showAgentTeamStatus() {
        val planId = agentInputText(agentTeamPlanInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamStatus(planId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    // Recovery: metadata-only workspace (who is doing what, in
    // which actual runtime state). Renders only what Python's
    // verified projection returns; result actions with no real
    // handler are labelled unavailable, never shown as buttons.
    private fun showAgentTeamWorkspace() {
        val planId = agentInputText(agentTeamPlanInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamWorkspace(planId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun pauseAgentTeamTask() {
        val taskId = agentInputText(agentTeamTaskIdInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamPause(taskId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun resumeAgentTeamTask() {
        val taskId = agentInputText(agentTeamTaskIdInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamResume(taskId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun cancelAgentTeamTask() {
        val taskId = agentInputText(agentTeamTaskIdInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamCancel(taskId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun reassignAgentTeamTask() {
        val taskId = agentInputText(agentTeamTaskIdInput)
        val newAgentId = agentInputText(agentTeamNewAgentIdInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamReassign(
                taskId, newAgentId
            )
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun archiveAgentTeamPlan() {
        val planId = agentInputText(agentTeamPlanInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamArchive(planId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun restoreAgentTeamPlan() {
        val planId = agentInputText(agentTeamPlanInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamRestore(planId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun mergeAgentTeamPlan() {
        val planId = agentInputText(agentTeamPlanInput)
        Thread {
            val reply = agentRosterTransport()?.agentTeamMerge(planId)
            runOnUiThread { renderAgentTeam(reply) }
        }.start()
    }

    private fun renderAgentTeam(reply: JumiCoreBridge.AgentRosterReply?) {
        if (!::agentStatusText.isInitialized) return
        if (reply == null) {
            agentStatusText.text =
                getString(R.string.agent_status_failed, "unavailable")
            return
        }
        if (reply.workspaceText.isNotBlank()) {
            agentStatusText.text = reply.workspaceText + "\n" +
                getString(R.string.agent_team_results_unavailable)
            return
        }
        val base = getString(
            R.string.agent_team_status_line,
            reply.planId.ifBlank { "-" },
            reply.queued,
            reply.running,
            reply.done,
            reply.failed,
            reply.paused,
            reply.cancelled,
            reply.count,
            reply.reason.ifBlank { "failed" }
        )
        agentStatusText.text = if (reply.taskIds.isNotBlank()) {
            base + "\nTasks: " + reply.taskIds
        } else {
            base
        }
    }

    // Slice 102: bounded delegate-chain check + budget reset.
    // Chain ids/tasks are comma-separated lists of equal length
    // (1..4 hops, enforced in Python); every hop re-runs the full
    // gate with confirmed=false, exactly like the single-agent
    // Check above (file/read, same as checkAgentExecution).
    // Budget reset is an owner tap only, never from transcript.
    private fun runAgentDelegateChain() {
        val ids = agentInputText(agentChainIdsInput)
        val tasks = agentInputText(agentChainTasksInput)
        Thread {
            val reply = agentRosterTransport()?.agentRosterDelegateChain(
                ids, tasks, "file", "read", ""
            )
            runOnUiThread { renderAgentChain(reply) }
        }.start()
    }

    private fun resetAgentBudget() {
        Thread {
            val reply = agentRosterTransport()
                ?.agentRosterResetIterationBudget()
            runOnUiThread { renderAgentBudgetReset(reply) }
        }.start()
    }

    private fun renderAgentChain(reply: JumiCoreBridge.AgentRosterReply?) {
        if (!::agentStatusText.isInitialized) return
        agentStatusText.text = if (reply == null) {
            getString(R.string.agent_status_failed, "unavailable")
        } else {
            getString(
                R.string.agent_chain_status_line,
                getString(
                    if (reply.allowed) R.string.agent_yes
                    else R.string.agent_no
                ),
                getString(
                    if (reply.executed) R.string.agent_yes
                    else R.string.agent_no
                ),
                reply.reason.ifBlank { "failed" }
            )
        }
    }

    private fun renderAgentBudgetReset(
        reply: JumiCoreBridge.AgentRosterReply?,
    ) {
        if (!::agentStatusText.isInitialized) return
        agentStatusText.text = when {
            reply == null -> getString(
                R.string.agent_status_failed, "unavailable"
            )
            reply.ok -> getString(
                R.string.agent_budget_reset_done,
                reply.iterationBudgetRemaining,
                reply.iterationBudgetMax
            )
            else -> getString(
                R.string.agent_status_failed,
                reply.reason.ifBlank { "failed" }
            )
        }
    }

    private fun renderAgentRoster(
        reply: JumiCoreBridge.AgentRosterReply?,
        isCheck: Boolean,
    ) {
        if (!::agentStatusText.isInitialized) return
        if (reply == null) {
            agentStatusText.text =
                getString(R.string.agent_status_failed, "unavailable")
            return
        }
        agentStatusText.text = when {
            isCheck -> getString(
                R.string.agent_status_check,
                reply.agentId.ifBlank { "-" },
                reply.task.ifBlank { "-" },
                if (reply.allowed) getString(R.string.agent_yes)
                else getString(R.string.agent_no),
                if (reply.executed) getString(R.string.agent_yes)
                else getString(R.string.agent_no),
                reply.reason.ifBlank { "failed" }
            )
            reply.ok -> getString(
                R.string.agent_status_line,
                reply.count,
                reply.enabledCount,
                if (reply.executorWired) getString(R.string.agent_yes)
                else getString(R.string.agent_no)
            )
            else -> getString(
                R.string.agent_status_failed,
                reply.reason.ifBlank { "failed" }
            )
        }
        if (!::agentListContainer.isInitialized) return
        agentListContainer.removeAllViews()
        val agents = try {
            org.json.JSONArray(reply.agentsJson.ifBlank { "[]" })
        } catch (t: Throwable) {
            null
        }
        if (agents == null || agents.length() == 0) {
            val empty = TextView(this).apply {
                text = reply.agentsText.ifBlank {
                    getString(R.string.agent_list_empty)
                }
                textSize = 13f
                setTextColor(
                    ContextCompat.getColor(context, R.color.jumi_text_muted)
                )
                setPadding(0, dp(8), 0, dp(8))
            }
            agentListContainer.addView(empty)
            return
        }
        for (index in 0 until agents.length()) {
            val obj = agents.optJSONObject(index) ?: continue
            val agentId = obj.optString("agent_id")
            val name = obj.optString("name").ifBlank { agentId }
            val role = obj.optString("role")
            val variant = obj.optString("mascot_variant")
            val statusWord = obj.optString("status_label")
            val enabled = obj.optBoolean("enabled", false)
            val instruction = obj.optString("instruction")
            val tasks = mutableListOf<String>()
            val taskArray = obj.optJSONArray("tasks")
            if (taskArray != null) {
                for (t in 0 until taskArray.length()) {
                    tasks.add(taskArray.optString(t))
                }
            }
            val accessible = obj.optString("accessible_label")
            val summary = buildString {
                append(name)
                append(" — ")
                append(role)
                append(", ")
                append(statusWord)
                append(", ")
                append(variant)
                append("\nTasks: ")
                append(tasks.joinToString(", "))
                append("\nID: ")
                append(agentId)
                if (instruction.isNotBlank()) {
                    append("\nInstruction: ")
                    append(instruction)
                }
            }
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                background = pillBackground(
                    R.color.jumi_surface, R.color.jumi_border, 12
                )
                val pad = dp(8)
                setPadding(pad, pad, pad, pad)
                val lp = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                )
                lp.topMargin = dp(8)
                layoutParams = lp
            }
            val summaryView = TextView(this).apply {
                text = summary
                textSize = 13f
                setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
                contentDescription = accessible.ifBlank { summary }
                setPadding(0, 0, 0, dp(4))
            }
            card.addView(summaryView)
            fun agentButton(label: String, desc: String, action: () -> Unit): Button =
                Button(this@MainActivity).apply {
                    text = label
                    contentDescription = desc
                    minimumHeight = dp(48)
                    val lp = LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.MATCH_PARENT,
                        LinearLayout.LayoutParams.WRAP_CONTENT
                    )
                    lp.topMargin = dp(4)
                    layoutParams = lp
                    setOnClickListener { action() }
                }
            if (enabled) {
                card.addView(agentButton(
                    getString(R.string.agent_disable_button),
                    getString(R.string.agent_disable_button) + " " + name
                ) { setAgentEnabled(agentId, false, false) })
            } else {
                card.addView(agentButton(
                    getString(R.string.agent_enable_button),
                    getString(R.string.agent_enable_button) + " " + name
                ) {
                    AlertDialog.Builder(this@MainActivity)
                        .setTitle(R.string.agent_enable_button)
                        .setMessage(R.string.agent_enable_confirm)
                        .setNegativeButton(android.R.string.cancel, null)
                        .setPositiveButton(R.string.agent_enable_button) { _, _ ->
                            setAgentEnabled(agentId, true, true)
                        }
                        .show()
                })
            }
            card.addView(agentButton(
                getString(R.string.agent_remove_button),
                getString(R.string.agent_remove_button) + " " + name
            ) {
                AlertDialog.Builder(this@MainActivity)
                    .setTitle(R.string.agent_remove_button)
                    .setMessage(R.string.agent_remove_confirm)
                    .setNegativeButton(android.R.string.cancel, null)
                    .setPositiveButton(R.string.agent_remove_button) { _, _ ->
                        removeAgent(agentId)
                    }
                    .show()
            })
            card.addView(agentButton(
                getString(R.string.agent_check_button),
                getString(R.string.agent_check_button) + " " + name
            ) { checkAgentExecution(agentId, tasks.firstOrNull().orEmpty()) })
            card.addView(agentButton(
                getString(R.string.agent_scope_grant_button),
                getString(R.string.agent_scope_grant_button) + " " + name
            ) { grantAgentScope(agentId) })
            card.addView(agentButton(
                getString(R.string.agent_scope_revoke_button),
                getString(R.string.agent_scope_revoke_button) + " " + name
            ) { revokeAgentScope(agentId) })
            card.addView(agentButton(
                getString(R.string.agent_scope_status_button),
                getString(R.string.agent_scope_status_button) + " " + name
            ) { showAgentScopeStatus(agentId) })
            agentListContainer.addView(card)
        }
    }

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
            if (::homePermissionsPanelText.isInitialized) {
                homePermissionsPanelText.text = permissionsHomeText.text
            }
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
        if (::homePermissionsPanelText.isInitialized) {
            homePermissionsPanelText.text = permissionsHomeText.text
        }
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
                addChatBubble(permissionActionText.text.toString())
                loadPermissionPanel()
            }
        }.start()
    }

    private fun onDenyTemplate() {
        // Default-deny is already the state: Deny creates no grant.
        permissionActionText.text = getString(R.string.perm_denied_template)
        addChatBubble(permissionActionText.text.toString())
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
                addChatBubble(permissionActionText.text.toString())
                loadPermissionPanel()
            }
        }.start()
    }

    private fun onMemoryInspect() {
        Thread {
            val reply = memoryTransport()?.memoryInspect()
                ?: JumiCoreBridge.MemoryPanelReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread {
                renderMemoryPanel(reply, reply.entriesText)
                addChatBubble(memoryEntriesText.text.toString())
            }
        }.start()
    }

    private fun onMemoryExport() {
        Thread {
            val reply = memoryTransport()?.memoryExport()
                ?: JumiCoreBridge.MemoryPanelReply(ok = false, reason = "runtime_unavailable")
            runOnUiThread {
                renderMemoryPanel(reply, reply.exportText)
                addChatBubble(memoryEntriesText.text.toString())
            }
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

    // Slice 68: delete ALL of the owner's own memory entries over
    // the existing owner-only surface (count only shown).
    private fun onMemoryDeleteAll() {
        Thread {
            val reply = memoryTransport()?.memoryDeleteAll()
                ?: JumiCoreBridge.MemoryPanelReply(
                    ok = false, reason = "runtime_unavailable"
                )
            runOnUiThread {
                memoryEntriesText.text = if (reply.ok) {
                    getString(R.string.memory_deleted_all, reply.count)
                } else {
                    getString(R.string.memory_delete_failed, reply.reason)
                }
                addChatBubble(memoryEntriesText.text.toString())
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
        val userMessageId = addChatBubble(text, mine = true)
        if (userMessageId > 0) lastUserChatMessageId = userMessageId
        clearQuote()
        showWorkingIndicator()
        Thread {
            try {
                // Foreground UI typing: the device is unlocked here; the
                // runtime still owns every permission/execution gate.
                val result = chatBridgeOrNull().handle(text, false)
                runOnUiThread { renderChatResult(result) }
            } catch (_: Throwable) {
                // Slice 107: bridge creation failure must never leave
                // the working indicator spinning with no reply.
                runOnUiThread {
                    hideWorkingIndicator()
                    addChatBubble(getString(R.string.chat_failed))
                }
            }
        }.start()
    }

    private fun runChatContinuation(confirmed: Boolean, token: String) {
        showWorkingIndicator()
        Thread {
            try {
                val bridge = chatBridgeOrNull()
                val result = if (confirmed) bridge.confirm(token, false) else bridge.decline(token)
                runOnUiThread {
                    pendingChatToken = null
                    renderChatResult(result)
                    loadHomeStatus()
                    loadPermissionPanel()
                }
            } catch (_: Throwable) {
                // Slice 107: same fail-visible path as sendChat; the
                // pending token stays, because confirm never ran.
                runOnUiThread {
                    hideWorkingIndicator()
                    addChatBubble(getString(R.string.chat_failed))
                }
            }
        }.start()
    }

    private fun renderChatResult(result: JumiCoreBridge.Result) {
        hideWorkingIndicator()
        refreshSecureInputSheet()
        when (result) {
            is JumiCoreBridge.Result.NeedsApproval -> {
                pendingChatToken = result.token
                addApprovalBubble(result.spoken, result.token)
                // Slice 67: Jumi-initiated reaction on the handled user
                // bubble only. The approval card text itself stays
                // plain - no reaction fires on a permission line.
                lastUserChatMessageId?.let { setAutoReaction(it, "👍") }
            }
            is JumiCoreBridge.Result.Ok -> {
                val replyId = addChatBubble(result.spoken)
                if (replyId > 0) setAutoReaction(replyId, "👍")
                showOutcomeReceiptIfAny()
                // Contextual navigation (hub wire, closed label set):
                // open the existing screen the phrase asked for. The
                // screen keeps its own permission/approval gates;
                // nothing was fetched, connected or run by the hub.
                when (result.navigation) {
                    "pocket_runtime" -> onOpenPocketRuntime()
                    "jumi_network" -> onOpenSharedProjects()
                }
            }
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
            // Brand directive: permission approval carries the
            // shield trust icon, never the Zozo companion.
            setCompoundDrawablesWithIntrinsicBounds(R.drawable.ic_shield_jumi, 0, 0, 0)
            setCompoundDrawablePadding(dp(8))
        }
        // Slice 68: exact action/resource/scope/purpose/duration
        // detail, fetched non-consuming for this token. Fields the
        // proposal did not supply stay absent - nothing invented.
        val detailText = TextView(this).apply {
            text = getString(R.string.perm_detail_loading)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setTextIsSelectable(true)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(10)
            layoutParams = lp
        }
        // Memory destination is its own section, separate from
        // permission scope above. It reports the destination the
        // proposal itself carries; there is no fake selector here.
        val saveToText = TextView(this).apply {
            text = getString(R.string.save_result_to) + ": " +
                getString(R.string.save_result_to_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setTextIsSelectable(true)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(8)
            layoutParams = lp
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
        // Slice 68: scoped button labels (never a lone generic
        // "Allow"). Deny sits beside Allow once at equal size.
        val confirmButton = Button(this).apply {
            text = getString(R.string.perm_allow_once_real)
            setOnClickListener { runChatContinuation(true, token) }
        }
        val sessionButton = Button(this).apply {
            text = getString(R.string.perm_allow_session_real)
            visibility = View.GONE
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(10)
            layoutParams = lp
            setOnClickListener {
                Thread {
                    val reply = permissionTransport()
                        ?.grantSessionAllowForToken(token)
                    runOnUiThread {
                        if (reply?.ok == true) {
                            runChatContinuation(true, token)
                        } else {
                            addChatBubble(
                                getString(
                                    R.string.perm_grant_failed,
                                    reply?.reason ?: "runtime_unavailable"
                                )
                            )
                        }
                    }
                }.start()
            }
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
        actions.addView(sessionButton)
        actions.addView(declineButton)
        card.addView(body)
        card.addView(detailText)
        card.addView(saveToText)
        card.addView(actions)
        TouchFeel.configureTree(card)
        chatColumn.addView(card)
        scrollChatToBottom()
        Thread {
            val detail = permissionTransport()?.approvalDetail(token)
            runOnUiThread {
                if (detail == null || !detail.ok) {
                    detailText.text = getString(R.string.perm_detail_unavailable)
                    return@runOnUiThread
                }
                val lines = mutableListOf<String>()
                val titleLine = detail.actionTitle.ifBlank { detail.tool }
                if (titleLine.isNotBlank()) lines.add(titleLine)
                if (detail.purpose.isNotBlank()) {
                    lines.add(
                        getString(R.string.perm_detail_purpose) +
                            ": " + detail.purpose
                    )
                }
                lines.add(getString(R.string.perm_detail_access) + ":")
                val resLine = listOf(detail.resource, detail.resourceId)
                    .filter { it.isNotBlank() }
                    .joinToString(" ")
                if (resLine.isNotBlank()) lines.add("- " + resLine)
                when (detail.capability) {
                    "read" -> lines.add("- Read only")
                    "write" -> lines.add("- Write")
                    "" -> Unit
                    else -> lines.add("- " + detail.capability)
                }
                lines.add(
                    getString(R.string.perm_detail_duration) + ": " +
                        detail.durationText.ifBlank { "Once" }
                )
                if (detail.sessionAllowed) {
                    lines.add(getString(R.string.perm_detail_session_active))
                }
                if (detail.groupCount > 1) {
                    lines.add(
                        getString(R.string.perm_group_same_scope, detail.groupCount)
                    )
                }
                detailText.text = lines.joinToString("\n")
                saveToText.text = getString(R.string.save_result_to) + ": " +
                    detail.memoryDestination.ifBlank {
                        getString(R.string.save_result_to_none)
                    }
                if (
                    detail.hasMapping && !detail.sessionAllowed &&
                    detail.capability == "read"
                ) {
                    sessionButton.visibility = View.VISIBLE
                }
            }
        }.start()
    }

    private fun formatChatTime(atMillis: Long): String =
        SimpleDateFormat("HH:mm", Locale.US).format(Date(atMillis))

    // Slice 68: Permission Receipt card after a verified success.
    // Shows only the live invocation's own receipt (metadata:
    // tool/resource/capability scope); nothing renders when there
    // is no receipt, and "View receipt" opens the metadata-only
    // activity log - never message content.
    private fun showOutcomeReceiptIfAny() {
        Thread {
            val receipt = permissionTransport()?.outcomeReceipt()
            runOnUiThread {
                if (receipt == null || !receipt.ok || !receipt.completedLocally) {
                    return@runOnUiThread
                }
                val used = listOf(
                    receipt.resource, receipt.resourceId, receipt.capability
                ).filter { it.isNotBlank() }.joinToString(" ")
                val lines = mutableListOf(getString(R.string.receipt_completed_locally))
                if (used.isNotBlank()) {
                    lines.add(getString(R.string.receipt_used) + ": " + used)
                }
                lines.add(
                    if (
                        receipt.sharedExternally.isBlank() ||
                        receipt.sharedExternally == "Nothing"
                    ) {
                        getString(R.string.receipt_shared_nothing)
                    } else {
                        "Shared externally: " + receipt.sharedExternally
                    }
                )
                val card = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    background = pillBackground(
                        R.color.jumi_surface_raised, R.color.jumi_border, 16
                    )
                    val pad = dp(14)
                    setPadding(pad, pad, pad, pad)
                    val lp = LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.MATCH_PARENT,
                        LinearLayout.LayoutParams.WRAP_CONTENT
                    )
                    lp.topMargin = dp(8)
                    layoutParams = lp
                }
                val body = TextView(this).apply {
                    text = lines.joinToString("\n")
                    textSize = 13f
                    setTextColor(
                        ContextCompat.getColor(context, R.color.jumi_text)
                    )
                    setTextIsSelectable(true)
                }
                val viewButton = Button(this).apply {
                    text = getString(R.string.receipt_view)
                    val lp = LinearLayout.LayoutParams(
                        LinearLayout.LayoutParams.WRAP_CONTENT,
                        LinearLayout.LayoutParams.WRAP_CONTENT
                    )
                    lp.topMargin = dp(8)
                    layoutParams = lp
                    setOnClickListener {
                        Thread {
                            val log = permissionTransport()?.activityLog()
                            runOnUiThread {
                                val text = log?.activityText.orEmpty()
                                addChatBubble(
                                    text.ifBlank {
                                        getString(R.string.activity_log_empty)
                                    }
                                )
                            }
                        }.start()
                    }
                }
                card.addView(body)
                card.addView(viewButton)
                TouchFeel.configureTree(card)
                chatColumn.addView(card)
                MotionFeel.animateIn(card)
                scrollChatToBottom()
            }
        }.start()
    }

    private fun scrollChatToBottom() {
        if (!::chatScroll.isInitialized) return
        chatScroll.post {
            if (TouchFeel.reducedMotion(this)) {
                chatScroll.fullScroll(View.FOCUS_DOWN)
            } else {
                val child = chatScroll.getChildAt(0)
                if (child != null && child.height > 0) {
                    chatScroll.smoothScrollTo(0, child.height)
                } else {
                    chatScroll.fullScroll(View.FOCUS_DOWN)
                }
            }
        }
    }

    private fun scrollChatToView(target: View) {
        if (!::chatScroll.isInitialized) return
        var inDetails = false
        var ancestor: View? = target
        while (ancestor != null) {
            if (::detailsPanel.isInitialized && ancestor === detailsPanel) {
                inDetails = true
                break
            }
            ancestor = ancestor.parent as? View
        }
        val scroller = if (inDetails) detailsPanel else chatScroll
        scroller.post {
            var y = 0
            var current: View? = target
            while (true) {
                val node = current ?: break
                if (node === scroller) break
                y += node.top
                current = node.parent as? View
            }
            if (TouchFeel.reducedMotion(this)) {
                scroller.scrollTo(0, y)
            } else {
                scroller.smoothScrollTo(0, y)
            }
        }
    }

    private fun showWorkingIndicator() {
        if (workingIndicatorView != null) return
        if (!::chatColumn.isInitialized) return
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.START
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(4)
            lp.bottomMargin = dp(4)
            layoutParams = lp
        }
        val bubble = TextView(this).apply {
            text = getString(R.string.chat_working)
            textSize = 15f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 20
            )
            val padH = dp(16)
            val padV = dp(11)
            setPadding(padH, padV, padH, padV)
        }
        row.addView(bubble)
        chatColumn.addView(row)
        MotionFeel.fadeIn(row)
        workingIndicatorView = row
        scrollChatToBottom()
    }

    private fun hideWorkingIndicator() {
        val view = workingIndicatorView ?: return
        if (::chatColumn.isInitialized) chatColumn.removeView(view)
        workingIndicatorView = null
    }

    private fun updateReactionChip(messageId: Int) {
        val chip = chatReactionChips[messageId] ?: return
        val emoji = chatReactions[messageId].orEmpty()
        chip.text = emoji
        // Slice 72: the emoji alone is not a screen-reader label.
        chip.contentDescription = if (emoji.isEmpty()) null else "Reaction: $emoji"
        chip.visibility = if (emoji.isEmpty()) View.GONE else View.VISIBLE
        if (emoji.isNotEmpty()) MotionFeel.popIn(chip)
    }

    private fun setReaction(messageId: Int, emoji: String) {
        chatReactions[messageId] = emoji
        updateReactionChip(messageId)
    }

    // Jumi-initiated reaction: bounded, local session view only,
    // fires only for handled replies / approval arrivals (see
    // renderChatResult) and never overwrites a user-chosen reaction.
    private fun setAutoReaction(messageId: Int, emoji: String) {
        if (!chatMessageViews.containsKey(messageId)) return
        if (chatReactions[messageId].isNullOrEmpty()) {
            setReaction(messageId, emoji)
        }
    }

    private fun toggleReaction(messageId: Int, emoji: String) {
        if (chatReactions[messageId] == emoji) {
            chatReactions.remove(messageId)
        } else {
            chatReactions[messageId] = emoji
        }
        updateReactionChip(messageId)
    }

    private fun closeMessageMenu() {
        val menu = openMenuView ?: return
        if (::chatColumn.isInitialized) chatColumn.removeView(menu)
        openMenuView = null
        openMenuForId = null
    }

    private fun insertMenuView(menu: View, messageId: Int) {
        val row = chatMessageViews[messageId] ?: return
        val index = chatColumn.indexOfChild(row)
        if (index >= 0) {
            chatColumn.addView(menu, index + 1)
        } else {
            chatColumn.addView(menu)
        }
        openMenuView = menu
        openMenuForId = messageId
        TouchFeel.configureTree(menu)
        MotionFeel.fadeIn(menu)
        scrollChatToView(menu)
    }

    private fun toggleMessageMenu(messageId: Int) {
        if (openMenuForId == messageId) {
            closeMessageMenu()
            return
        }
        closeMessageMenu()
        val menu = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val pad = dp(10)
            setPadding(pad, pad, pad, pad)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(6)
            lp.bottomMargin = dp(6)
            lp.marginStart = dp(12)
            lp.marginEnd = dp(12)
            layoutParams = lp
        }
        val emojiRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        for (emojiValue in listOf("❤️", "👍", "😂", "👀")) {
            val emojiButton = Button(this).apply {
                text = emojiValue
                contentDescription = emojiValue
                setOnClickListener {
                    toggleReaction(messageId, emojiValue)
                    closeMessageMenu()
                }
            }
            emojiRow.addView(emojiButton)
        }
        val replyButton = Button(this).apply {
            text = getString(R.string.chat_reply)
            setOnClickListener {
                setQuote(messageId)
                closeMessageMenu()
            }
        }
        val copyButton = Button(this).apply {
            text = getString(R.string.chat_copy)
            setOnClickListener {
                copyChatText(messageId)
                closeMessageMenu()
            }
        }
        val deleteButton = Button(this).apply {
            text = getString(R.string.chat_delete)
            setOnClickListener { showDeleteConfirm(messageId) }
        }
        menu.addView(emojiRow)
        menu.addView(replyButton)
        menu.addView(copyButton)
        menu.addView(deleteButton)
        insertMenuView(menu, messageId)
    }

    private fun showDeleteConfirm(messageId: Int) {
        closeMessageMenu()
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val pad = dp(14)
            setPadding(pad, pad, pad, pad)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(6)
            lp.bottomMargin = dp(6)
            lp.marginStart = dp(12)
            lp.marginEnd = dp(12)
            layoutParams = lp
        }
        val body = TextView(this).apply {
            text = getString(R.string.chat_delete_confirm_text)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(10)
            layoutParams = lp
        }
        val confirmButton = Button(this).apply {
            text = getString(R.string.chat_delete_confirm)
            setOnClickListener {
                if (deleteChatMessage(messageId)) closeMessageMenu()
            }
        }
        val cancelButton = Button(this).apply {
            text = getString(R.string.chat_cancel)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(10)
            layoutParams = lp
            setOnClickListener { closeMessageMenu() }
        }
        actions.addView(confirmButton)
        actions.addView(cancelButton)
        card.addView(body)
        card.addView(actions)
        insertMenuView(card, messageId)
    }

    // Local-view delete only: removes the bubble (with its reaction)
    // from this chat view on this phone. It does NOT unsend a handled
    // message, erase the audit log, or remove any peer copy. While a
    // permission decision is pending, the handled user bubble cannot
    // be deleted, so the approval can never be silently consumed,
    // confirmed or denied by a delete.
    private fun deleteChatMessage(messageId: Int): Boolean {
        if (pendingChatToken != null && messageId == lastUserChatMessageId) {
            Toast.makeText(
                this, R.string.chat_delete_blocked_pending, Toast.LENGTH_LONG
            ).show()
            return false
        }
        val view = chatMessageViews.remove(messageId) ?: return false
        chatColumn.removeView(view)
        chatReactions.remove(messageId)
        chatReactionChips.remove(messageId)
        chatMessageTexts.remove(messageId)
        chatMessageTimes.remove(messageId)
        chatSessionEntries.removeAll { it.first == messageId }
        if (pendingQuoteMessageId == messageId) clearQuote()
        if (lastUserChatMessageId == messageId) lastUserChatMessageId = null
        if (openMenuForId == messageId) closeMessageMenu()
        return true
    }

    private fun copyChatText(messageId: Int) {
        val text = chatMessageTexts[messageId] ?: return
        val clipboard =
            getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                ?: return
        clipboard.setPrimaryClip(ClipData.newPlainText("Jumi message", text))
        Toast.makeText(this, R.string.chat_copied, Toast.LENGTH_SHORT).show()
    }

    private fun setQuote(messageId: Int) {
        val text = chatMessageTexts[messageId] ?: return
        pendingQuoteText = text
        pendingQuoteMessageId = messageId
        if (::quoteBar.isInitialized && ::quoteTextView.isInitialized) {
            quoteTextView.text =
                getString(R.string.chat_reply) + ": " + text.take(90)
            quoteBar.visibility = View.VISIBLE
        }
    }

    private fun clearQuote() {
        pendingQuoteText = null
        pendingQuoteMessageId = null
        if (::quoteBar.isInitialized) quoteBar.visibility = View.GONE
        if (::quoteTextView.isInitialized) quoteTextView.text = ""
    }

    private fun homePanelText(initial: String): TextView = TextView(this).apply {
        text = initial
        textSize = 13f
        setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        setTextIsSelectable(true)
        background = pillBackground(
            R.color.jumi_surface_raised, R.color.jumi_border, 16
        )
        val padH = dp(14)
        val padV = dp(10)
        setPadding(padH, padV, padH, padV)
        val lp = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        )
        lp.topMargin = dp(8)
        layoutParams = lp
    }

    private fun toggleHome() {
        if (!::homeSectionBody.isInitialized) return
        homeCollapsed = !homeCollapsed
        homeSectionBody.visibility =
            if (homeCollapsed) View.GONE else View.VISIBLE
        if (!homeCollapsed) MotionFeel.fadeIn(homeSectionBody)
        if (::homeToggleButton.isInitialized) {
            homeToggleButton.text = getString(
                if (homeCollapsed) R.string.chat_home_show
                else R.string.chat_home_hide
            )
        }
    }

    private fun showHomeSection() {
        if (!::homeSectionBody.isInitialized) return
        if (homeCollapsed) toggleHome()
        if (::detailsPanel.isInitialized && !detailsVisible) showDetails()
    }

    // Slice 67: in-chat Home section at the top of the one scroll.
    // Greeting is the local time-of-day bucket only. Every action
    // card / quick action calls an existing slice-61/63/66 surface;
    // panels mirror only real values already loaded by renderHome /
    // renderPermissionPanel. Hide/show is session-view state only.
    private fun buildHomeSection(): LinearLayout {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.bottomMargin = dp(12)
            layoutParams = lp
        }
        homeGreetingText = TextView(this).apply {
            text = greetingForHour() + " " + getString(R.string.chat_home_loading)
            // Slice 68: greeting height cut ~25% (20sp -> 16sp,
            // tighter padding) so Home density drops.
            textSize = 16f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, 0, 0, dp(2))
        }
        homeReadySubtitle = TextView(this).apply {
            text = getString(R.string.chat_home_loading)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, 0, 0, dp(4))
        }
        homeToggleButton = Button(this).apply {
            text = getString(R.string.chat_home_show)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            setOnClickListener { toggleHome() }
        }
        homeSectionBody = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            // Slice 107: chat opens clean - the Home tiles/panels
            // start collapsed and expand only on the owner's tap.
            visibility = View.GONE
        }
        homeTodayPanelText = homePanelText(getString(R.string.home_empty))
        homePermissionsPanelText =
            homePanelText(getString(R.string.chat_home_loading))
        homeMemoryPanelText =
            homePanelText(getString(R.string.chat_home_loading))
        val homeNetworkPanelText =
            homePanelText(getString(R.string.chat_home_network_panel))
        todayCardButtonRef = chatCardButton(R.string.home_today_header) {
            addChatBubble(
                todayText.text.toString().ifBlank { getString(R.string.home_empty) }
            )
        }
        val permissionsCard = chatCardButton(R.string.permissions_header) {
            loadPermissionPanel()
            addChatBubble(permissionsHomeText.text.toString())
        }
        val memoryCard = chatCardButton(R.string.memory_header) {
            loadHomeStatus()
            addChatBubble(
                (memoryHomeText.text.toString() + "\n" +
                    yourDataText.text.toString()).trim()
            )
        }
        val networkCard = chatCardButton(R.string.home_network_button) {
            onOpenSharedProjects()
        }
        val quickLabel = TextView(this).apply {
            text = getString(R.string.chat_quick_actions)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
            setPadding(0, dp(12), 0, 4)
        }
        val quickRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        val allowQuick = Button(this).apply {
            text = getString(R.string.perm_allow_once)
            setOnClickListener { onAllowTemplate("once", null) }
        }
        val revokeQuick = Button(this).apply {
            text = getString(R.string.perm_revoke)
            setOnClickListener { onRevokeTemplate() }
        }
        val inspectQuick = Button(this).apply {
            text = getString(R.string.memory_inspect_button)
            setOnClickListener { onMemoryInspect() }
        }
        val exportQuick = Button(this).apply {
            text = getString(R.string.memory_export_button)
            setOnClickListener { onMemoryExport() }
        }
        quickRow.addView(allowQuick)
        quickRow.addView(revokeQuick)
        quickRow.addView(inspectQuick)
        quickRow.addView(exportQuick)
        // Slice 68: shortcut rows replace the stacked full-width
        // cards. First row: Today / Privacy (permissions_header,
        // relabelled) / Network. Memory is second row, and its
        // panel text mirrors the same real values above.
        val shortcutRow1 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        val shortcutRow2 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        fun shortcutLp(): LinearLayout.LayoutParams =
            LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            ).apply {
                marginStart = dp(4)
                marginEnd = dp(4)
                topMargin = dp(8)
            }
        todayCardButtonRef?.let {
            it.layoutParams = shortcutLp()
            shortcutRow1.addView(it)
        }
        permissionsCard.layoutParams = shortcutLp()
        shortcutRow1.addView(permissionsCard)
        networkCard.layoutParams = shortcutLp()
        shortcutRow1.addView(networkCard)
        memoryCard.layoutParams = shortcutLp()
        shortcutRow2.addView(memoryCard)
        homeSectionBody.addView(shortcutRow1)
        homeSectionBody.addView(shortcutRow2)
        homeSectionBody.addView(homeTodayPanelText)
        homeSectionBody.addView(homePermissionsPanelText)
        homeSectionBody.addView(homeMemoryPanelText)
        homeSectionBody.addView(homeNetworkPanelText)
        homeSectionBody.addView(quickLabel)
        homeSectionBody.addView(quickRow)
        container.addView(homeGreetingText)
        container.addView(homeReadySubtitle)
        container.addView(homeToggleButton)
        container.addView(homeSectionBody)
        return container
    }

    private fun showDetails() {
        if (!::detailsPanel.isInitialized) return
        detailsVisible = true
        detailsPanel.visibility = View.VISIBLE
        (detailsPanel.getChildAt(0) as? View)?.visibility = View.VISIBLE
        MotionFeel.fadeIn(detailsPanel)
        if (::chatScroll.isInitialized) chatScroll.visibility = View.GONE
        if (::composerBar.isInitialized) composerBar.visibility = View.GONE
        if (::quoteBar.isInitialized) quoteBar.visibility = View.GONE
        loadAgentRoster()
        loadLearningStatus()
        loadLearnedItems()
        loadPeerE2eStatus()
        // Slice 109: honest relay/search configured state on
        // open (both default unconfigured, fail-closed).
        loadRelayStatus()
        loadSearchStatus()
    }

    private fun hideDetails() {
        detailsVisible = false
        if (::detailsPanel.isInitialized) {
            detailsPanel.visibility = View.GONE
            (detailsPanel.getChildAt(0) as? View)?.visibility = View.GONE
        }
        if (::chatScroll.isInitialized) chatScroll.visibility = View.VISIBLE
        if (::composerBar.isInitialized) composerBar.visibility = View.VISIBLE
        if (::quoteBar.isInitialized) {
            quoteBar.visibility =
                if (pendingQuoteText != null) View.VISIBLE else View.GONE
        }
    }

    private fun showDetailsSegment(kind: String) {
        val mediaExt = listOf(".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mov")
        val fileExt = listOf(
            ".pdf", ".txt", ".md", ".csv", ".json", ".zip",
            ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"
        )
        val linkPattern = Regex("https?://\\S+")
        val matches = chatSessionEntries.filter { entry ->
            val lower = entry.third.lowercase()
            when (kind) {
                "media" -> mediaExt.any { lower.contains(it) }
                "files" -> fileExt.any { lower.contains(it) }
                else -> linkPattern.containsMatchIn(entry.third)
            }
        }
        val body = if (matches.isEmpty()) {
            getString(
                when (kind) {
                    "media" -> R.string.chat_details_no_media
                    "files" -> R.string.chat_details_no_files
                    else -> R.string.chat_details_no_links
                }
            )
        } else {
            matches.joinToString("\n") { entry ->
                formatChatTime(entry.second) + "  " + entry.third.take(90)
            }
        }
        val labelled =
            getString(R.string.chat_details_segment_count, matches.size) +
                "\n" + body
        if (::detailsSegmentText.isInitialized) {
            detailsSegmentText.text = labelled
        }
        if (::detailsStatusText.isInitialized) {
            detailsStatusText.text = labelled
        }
    }

    private fun showDetailsChats() {
        val last = chatSessionEntries.lastOrNull()
        val lastLine = if (last == null) {
            getString(R.string.chat_details_no_activity)
        } else {
            "Jumi chat - last " + formatChatTime(last.second)
        }
        val text = lastLine + "\n" + getString(R.string.chat_home_network_panel)
        if (::detailsStatusText.isInitialized) detailsStatusText.text = text
    }

    // Slice 67: details surface over the same chat (header tap).
    // Grouped rows act on real surfaces only: Goals/Widgets scroll
    // to the existing Home panels/cards, Chat theme reports the
    // current pure-black theme, Chats lists only this app's real
    // surfaces. Media/Files/Links scan only real session entries
    // and show an honest empty state when there are none.
    // Slice 67 addition 5: local search over this session's bubbles
    // only (chatSessionEntries). No store, sync or network is
    // involved; results are the same HH:mm + text already shown.
    private fun showDetailsSearch(queryRaw: String) {
        if (!::detailsSearchText.isInitialized) return
        val query = queryRaw.trim()
        detailsSearchText.visibility = View.VISIBLE
        if (query.isEmpty()) {
            detailsSearchText.text = getString(R.string.chat_details_search_prompt)
            return
        }
        val matches = chatSessionEntries.filter { entry ->
            entry.third.contains(query, ignoreCase = true)
        }
        detailsSearchText.text = if (matches.isEmpty()) {
            getString(R.string.chat_details_search_none)
        } else {
            matches.takeLast(30).joinToString("\n") { entry ->
                "${formatChatTime(entry.second)}  ${entry.third.take(120)}"
            }
        }
    }

    private fun buildDetailsPanel(): ScrollView {
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setBackgroundColor(
                ContextCompat.getColor(context, R.color.jumi_background)
            )
            val pad = dp(20)
            setPadding(pad, pad, pad, pad)
        }
        val backButton = Button(this).apply {
            text = getString(R.string.chat_details_back)
            setOnClickListener { hideDetails() }
        }
        val logo = ImageView(this).apply {
            setImageResource(R.drawable.jumi_logo)
            contentDescription = getString(R.string.app_name)
            scaleType = ImageView.ScaleType.FIT_CENTER
            val lp = LinearLayout.LayoutParams(dp(56), dp(56))
            lp.gravity = Gravity.CENTER_HORIZONTAL
            lp.topMargin = dp(8)
            layoutParams = lp
        }
        val titleText = TextView(this).apply {
            text = getString(R.string.app_name)
            textSize = 22f
            gravity = Gravity.CENTER
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        val monthText = TextView(this).apply {
            text = SimpleDateFormat("MMMM yyyy", Locale.getDefault())
                .format(Date())
            textSize = 13f
            gravity = Gravity.CENTER
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }
        detailsStatusText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            setPadding(0, dp(12), 0, dp(8))
        }
        val searchInput = EditText(this).apply {
            hint = getString(R.string.chat_details_search_hint)
            setSingleLine(true)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }
        val searchButton = Button(this).apply {
            text = getString(R.string.chat_details_search_button)
            setOnClickListener {
                showDetailsSearch(searchInput.text.toString())
            }
        }
        detailsSearchText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            visibility = View.GONE
            setPadding(0, dp(4), 0, dp(10))
        }
        val segmentRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        val mediaButton = Button(this).apply {
            text = getString(R.string.chat_details_media)
            layoutParams = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
            setOnClickListener { showDetailsSegment("media") }
        }
        val filesButton = Button(this).apply {
            text = getString(R.string.chat_details_files)
            layoutParams = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
            setOnClickListener { showDetailsSegment("files") }
        }
        val linksButton = Button(this).apply {
            text = getString(R.string.chat_details_links)
            layoutParams = LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
            )
            setOnClickListener { showDetailsSegment("links") }
        }
        segmentRow.addView(mediaButton)
        segmentRow.addView(filesButton)
        segmentRow.addView(linksButton)
        detailsSegmentText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            setPadding(0, dp(8), 0, dp(12))
        }
        detailsThemeStatusText = TextView(this).apply {
            text = getString(R.string.chat_details_theme_current)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            visibility = View.GONE
            setPadding(0, dp(6), 0, dp(6))
        }
        val rows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            val pad = dp(10)
            setPadding(pad, pad, pad, pad)
        }
        val goalsButton = Button(this).apply {
            text = getString(R.string.chat_details_goals)
            setOnClickListener {
                showHomeSection()
                if (::homeTodayPanelText.isInitialized) {
                    scrollChatToView(homeTodayPanelText)
                }
            }
        }
        val widgetsButton = Button(this).apply {
            text = getString(R.string.chat_details_widgets)
            setOnClickListener {
                showHomeSection()
                todayCardButtonRef?.let { scrollChatToView(it) }
            }
        }
        val themeButton = Button(this).apply {
            text = getString(R.string.chat_details_theme)
            setOnClickListener {
                detailsThemeStatusText.visibility = View.VISIBLE
            }
        }
        val chatsButton = Button(this).apply {
            text = getString(R.string.chat_details_chats)
            setOnClickListener { showDetailsChats() }
        }

        // Slice 68 hierarchy: Your Jumi / Privacy & ownership /
        // Jumi Network / Appearance. Every row acts on a real
        // existing surface (gateway grants/status, memory
        // export/delete-all, activity log, shared projects) -
        // no fake settings pages.
        fun sectionHeader(labelRes: Int): TextView = TextView(this).apply {
            text = getString(labelRes)
            textSize = 14f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_accent))
            setPadding(0, dp(10), 0, dp(4))
        }
        // Product Recovery menu mapping: explicit Menu/Settings
        // rows wired ONLY to existing destinations. No Focus row:
        // Personal Rules focus windows exist in the Python rules
        // store, but there is no Android screen for them to open.
        val menuNetworkButton = Button(this).apply {
            text = getString(R.string.menu_network)
            setOnClickListener { onOpenSharedProjects() }
        }
        val menuMemoryButton = Button(this).apply {
            text = getString(R.string.menu_memory)
            setOnClickListener {
                hideDetails()
                loadHomeStatus()
                addChatBubble(
                    (memoryHomeText.text.toString() + "\n" +
                        yourDataText.text.toString()).trim()
                )
            }
        }
        val menuProjectsButton = Button(this).apply {
            text = getString(R.string.menu_projects)
            setOnClickListener { onOpenSharedProjects() }
        }
        val menuWorkspacesButton = Button(this).apply {
            text = getString(R.string.menu_workspaces)
            setOnClickListener { onOpenCopilotLive() }
        }
        val settingsPrivacyButton = Button(this).apply {
            text = getString(R.string.menu_privacy_permissions)
            setOnClickListener {
                hideDetails()
                loadPermissionPanel()
                addChatBubble(permissionsHomeText.text.toString())
            }
        }
        // Voice settings and Advanced diagnostics are the existing
        // root-panel controls appended below this panel (language /
        // assistant role / voice test; mic + wake-word diagnostics).
        // The rows scroll to those real controls; no new screen.
        val settingsVoiceButton = Button(this).apply {
            text = getString(R.string.menu_voice_settings)
            setOnClickListener {
                refresh()
                if (::languageButton.isInitialized) {
                    scrollChatToView(languageButton)
                }
            }
        }
        val settingsDeveloperButton = Button(this).apply {
            text = getString(R.string.menu_developer_tools)
            setOnClickListener {
                refresh()
                if (::micStatusText.isInitialized) {
                    scrollChatToView(micStatusText)
                }
            }
        }
        val identityButton = Button(this).apply {
            text = getString(R.string.chat_details_identity_voice)
            setOnClickListener {
                if (::detailsStatusText.isInitialized) {
                    detailsStatusText.text =
                        getString(R.string.chat_details_identity_detail)
                }
            }
        }
        val personalizationButton = Button(this).apply {
            text = getString(R.string.chat_details_personalization)
            setOnClickListener {
                detailsThemeStatusText.visibility = View.VISIBLE
            }
        }
        // Slice 79: multi-agent setup inside Your Jumi (Jumi's own
        // agent list/settings, not a standalone feature). Owner
        // chooses name/sparklet variant/role/tasks/instruction and
        // on/off per agent; all of it persists through the bridge
        // roster and still passes the sole permission gate. New
        // agents start disabled; Enable needs its confirm dialog.
        fun agentInput(hintRes: Int): EditText = EditText(this@MainActivity).apply {
            hint = getString(hintRes)
            contentDescription = getString(hintRes)
            setSingleLine(true)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val agentIntroText = TextView(this).apply {
            text = getString(R.string.agent_setup_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(4), 0, dp(8))
        }
        agentNameInput = agentInput(R.string.agent_name_hint)
        agentRoleInput = agentInput(R.string.agent_role_hint)
        agentMascotInput = agentInput(R.string.agent_mascot_hint)
        agentTasksInput = agentInput(R.string.agent_tasks_hint)
        agentInstructionInput = agentInput(R.string.agent_instruction_hint)
        agentIdInput = agentInput(R.string.agent_id_hint)
        agentChainIdsInput = agentInput(R.string.agent_chain_ids_hint)
        agentChainTasksInput = agentInput(R.string.agent_chain_tasks_hint)
        agentTeamPlanInput = agentInput(R.string.agent_team_plan_hint)
        agentTeamAgentIdsInput = agentInput(R.string.agent_team_agent_ids_hint)
        agentTeamTasksInput = agentInput(R.string.agent_team_tasks_hint)
        agentTeamTaskIdInput = agentInput(R.string.agent_team_task_hint)
        agentTeamNewAgentIdInput = agentInput(R.string.agent_team_new_agent_hint)
        val agentAddButton = Button(this).apply {
            text = getString(R.string.agent_add_button)
            contentDescription = getString(R.string.agent_add_button)
            minimumHeight = dp(48)
            setOnClickListener { addAgentFromInputs() }
        }
        val agentUpdateButton = Button(this).apply {
            text = getString(R.string.agent_update_button)
            contentDescription = getString(R.string.agent_update_button)
            minimumHeight = dp(48)
            setOnClickListener { updateAgentFromInputs() }
        }
        val agentRefreshButton = Button(this).apply {
            text = getString(R.string.agent_refresh_button)
            contentDescription = getString(R.string.agent_refresh_button)
            minimumHeight = dp(48)
            setOnClickListener { loadAgentRoster() }
        }
        val agentChainButton = Button(this).apply {
            text = getString(R.string.agent_chain_button)
            contentDescription = getString(R.string.agent_chain_button)
            minimumHeight = dp(48)
            setOnClickListener { runAgentDelegateChain() }
        }
        val agentBudgetResetButton = Button(this).apply {
            text = getString(R.string.agent_budget_reset_button)
            contentDescription = getString(R.string.agent_budget_reset_button)
            minimumHeight = dp(48)
            setOnClickListener { resetAgentBudget() }
        }
        val agentTeamSubmitButton = Button(this).apply {
            text = getString(R.string.agent_team_submit_button)
            contentDescription = getString(R.string.agent_team_submit_button)
            minimumHeight = dp(48)
            setOnClickListener { submitAgentTeam() }
        }
        val agentTeamStatusButton = Button(this).apply {
            text = getString(R.string.agent_team_status_button)
            contentDescription = getString(R.string.agent_team_status_button)
            minimumHeight = dp(48)
            setOnClickListener { showAgentTeamStatus() }
        }
        val agentTeamPauseButton = Button(this).apply {
            text = getString(R.string.agent_team_pause_button)
            contentDescription = getString(R.string.agent_team_pause_button)
            minimumHeight = dp(48)
            setOnClickListener { pauseAgentTeamTask() }
        }
        val agentTeamResumeButton = Button(this).apply {
            text = getString(R.string.agent_team_resume_button)
            contentDescription = getString(R.string.agent_team_resume_button)
            minimumHeight = dp(48)
            setOnClickListener { resumeAgentTeamTask() }
        }
        val agentTeamCancelButton = Button(this).apply {
            text = getString(R.string.agent_team_cancel_button)
            contentDescription = getString(R.string.agent_team_cancel_button)
            minimumHeight = dp(48)
            setOnClickListener { cancelAgentTeamTask() }
        }
        val agentTeamReassignButton = Button(this).apply {
            text = getString(R.string.agent_team_reassign_button)
            contentDescription = getString(R.string.agent_team_reassign_button)
            minimumHeight = dp(48)
            setOnClickListener { reassignAgentTeamTask() }
        }
        val agentTeamArchiveButton = Button(this).apply {
            text = getString(R.string.agent_team_archive_button)
            contentDescription = getString(R.string.agent_team_archive_button)
            minimumHeight = dp(48)
            setOnClickListener { archiveAgentTeamPlan() }
        }
        val agentTeamRestoreButton = Button(this).apply {
            text = getString(R.string.agent_team_restore_button)
            contentDescription = getString(R.string.agent_team_restore_button)
            minimumHeight = dp(48)
            setOnClickListener { restoreAgentTeamPlan() }
        }
        val agentTeamMergeButton = Button(this).apply {
            text = getString(R.string.agent_team_merge_button)
            contentDescription = getString(R.string.agent_team_merge_button)
            minimumHeight = dp(48)
            setOnClickListener { mergeAgentTeamPlan() }
        }
        val agentTeamWorkspaceButton = Button(this).apply {
            text = getString(R.string.agent_team_workspace_button)
            contentDescription = getString(R.string.agent_team_workspace_button)
            minimumHeight = dp(48)
            setOnClickListener { showAgentTeamWorkspace() }
        }
        agentListContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        agentStatusText = TextView(this).apply {
            text = getString(R.string.agent_list_empty)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        val detailsPermissionsButton = Button(this).apply {
            text = getString(R.string.chat_details_permissions)
            setOnClickListener {
                hideDetails()
                loadPermissionPanel()
                addChatBubble(permissionsHomeText.text.toString())
            }
        }
        val detailsMemoryButton = Button(this).apply {
            text = getString(R.string.chat_details_memory)
            setOnClickListener {
                hideDetails()
                loadHomeStatus()
                addChatBubble(
                    (memoryHomeText.text.toString() + "\n" +
                        yourDataText.text.toString()).trim()
                )
            }
        }
        // Slice 71: bounded manual Import memory, inside Privacy
        // & ownership. Manual only: user-chosen local file or
        // paste, previewed on-device, stored only on the explicit
        // Allow once tap into the chosen destination below.
        // Slice 85: Project/Shared picker under the same separate
        // Save result to label, with their own explicit params
        // (project id + participants incl. yourself, or the
        // people to share with). No motion here.
        val importMemoryButton = Button(this).apply {
            text = getString(R.string.import_memory_button)
            contentDescription = getString(R.string.import_memory_button)
            minimumHeight = dp(48)
            setOnClickListener {
                importFilePicker.launch(
                    arrayOf(
                        "text/plain", "text/markdown", "text/*",
                        "application/json"
                    )
                )
            }
        }
        // Slice 109: user-action system Photo Picker (no photo
        // permission, single chosen item). The copy lands in
        // the confined jumi-photos folder; metadata tools only,
        // still no vision capability.
        val photoPickerButton = Button(this).apply {
            text = getString(R.string.photo_picker_button)
            contentDescription = getString(R.string.photo_picker_button)
            minimumHeight = dp(48)
            setOnClickListener {
                photoPicker.launch(
                    PickVisualMediaRequest(
                        ActivityResultContracts.PickVisualMedia.ImageOnly
                    )
                )
            }
        }
        photoStatusText = TextView(this).apply {
            text = getString(R.string.photo_picker_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        importPasteInput = EditText(this).apply {
            hint = getString(R.string.import_paste_hint)
            contentDescription = getString(R.string.import_paste_hint)
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val importPastePreviewButton = Button(this).apply {
            text = getString(R.string.import_paste_preview_button)
            contentDescription =
                getString(R.string.import_paste_preview_button)
            minimumHeight = dp(48)
            setOnClickListener {
                val pasted = importPasteInput.text.toString()
                importPasteInput.text.clear()
                previewManualImportPaste(pasted)
            }
        }
        val importItemsHeader = TextView(this).apply {
            text = getString(R.string.import_items_header)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        importItemsText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        importSelectionInput = EditText(this).apply {
            hint = getString(R.string.import_selection_hint)
            contentDescription = getString(R.string.import_selection_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val importSaveLabel = TextView(this).apply {
            text = getString(R.string.save_result_to)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        val importPersonalButton = Button(this).apply {
            text = getString(R.string.import_dest_personal)
            contentDescription = getString(R.string.import_dest_personal)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { importDestination = "personal" }
        }
        val importTemporaryButton = Button(this).apply {
            text = getString(R.string.import_dest_temporary)
            contentDescription = getString(R.string.import_dest_temporary)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { importDestination = "temporary" }
        }
        val importProjectButton = Button(this).apply {
            text = getString(R.string.import_dest_project)
            contentDescription = getString(R.string.import_dest_project)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { importDestination = "project" }
        }
        val importSharedButton = Button(this).apply {
            text = getString(R.string.import_dest_shared)
            contentDescription = getString(R.string.import_dest_shared)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { importDestination = "shared" }
        }
        importProjectIdInput = EditText(this).apply {
            hint = getString(R.string.import_project_hint)
            contentDescription = getString(R.string.import_project_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        importParticipantsInput = EditText(this).apply {
            hint = getString(R.string.import_participants_hint)
            contentDescription = getString(R.string.import_participants_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        importSharedWithInput = EditText(this).apply {
            hint = getString(R.string.import_shared_with_hint)
            contentDescription = getString(R.string.import_shared_with_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val importAllowOnceButton = Button(this).apply {
            text = getString(R.string.import_allow_once)
            contentDescription = getString(R.string.import_allow_once)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { approveManualImportOnce() }
        }
        val importDenyButton = Button(this).apply {
            text = getString(R.string.import_deny)
            contentDescription = getString(R.string.import_deny)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { denyManualImport() }
        }
        importStatusText = TextView(this).apply {
            text = getString(R.string.import_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 102: durable-custody state, inside Privacy &
        // ownership (above learning). Check only: shipped installs
        // report not available honestly; no secret is asked for
        // or saved by this check, and no motion is added here.
        val custodyButton = Button(this).apply {
            text = getString(R.string.custody_check_button)
            contentDescription = getString(R.string.custody_check_button)
            minimumHeight = dp(48)
            setOnClickListener { loadCustodyStatus() }
        }
        custodyStatusText = TextView(this).apply {
            text = getString(R.string.custody_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 105: vault save/list/retrieve + relay endpoint,
        // inside Privacy & ownership under the custody check.
        // Save opens the existing secure sheet; retrieve needs a
        // fresh fingerprint prompt in retrieveCustodyEntry.
        val custodySiteInput = EditText(this).apply {
            hint = getString(R.string.custody_site_hint)
            contentDescription = getString(R.string.custody_site_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val custodySaveLoginButton = Button(this).apply {
            text = getString(R.string.custody_save_login_button)
            contentDescription = getString(R.string.custody_save_login_button)
            minimumHeight = dp(48)
            setOnClickListener {
                requestDurableSecretFromPanel(
                    "site_bound_service_login",
                    custodySiteInput.text.toString()
                )
            }
        }
        val custodySaveApiButton = Button(this).apply {
            text = getString(R.string.custody_save_api_button)
            contentDescription = getString(R.string.custody_save_api_button)
            minimumHeight = dp(48)
            setOnClickListener {
                requestDurableSecretFromPanel(
                    "api_key",
                    custodySiteInput.text.toString()
                )
            }
        }
        val custodyEntriesButton = Button(this).apply {
            text = getString(R.string.custody_entries_button)
            contentDescription = getString(R.string.custody_entries_button)
            minimumHeight = dp(48)
            setOnClickListener { loadCustodyEntries() }
        }
        custodyEntriesText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        val custodyHandleInput = EditText(this).apply {
            hint = getString(R.string.custody_retrieve_hint)
            contentDescription = getString(R.string.custody_retrieve_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val custodyRetrieveButton = Button(this).apply {
            text = getString(R.string.custody_retrieve_button)
            contentDescription = getString(R.string.custody_retrieve_button)
            minimumHeight = dp(48)
            setOnClickListener {
                retrieveCustodyEntry(custodyHandleInput.text.toString())
            }
        }
        custodyRetrievedText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        val relayEndpointInput = EditText(this).apply {
            hint = getString(R.string.relay_endpoint_hint)
            contentDescription = getString(R.string.relay_endpoint_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
            setText(
                getSharedPreferences("jumi_relay", Context.MODE_PRIVATE)
                    .getString("endpoint", "").orEmpty()
            )
        }
        val relayTokenInput = EditText(this).apply {
            hint = getString(R.string.relay_token_hint)
            contentDescription = getString(R.string.relay_token_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT or
                android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val relaySaveButton = Button(this).apply {
            text = getString(R.string.relay_save_button)
            contentDescription = getString(R.string.relay_save_button)
            minimumHeight = dp(48)
            setOnClickListener {
                saveRelayEndpoint(
                    relayEndpointInput.text.toString(),
                    relayTokenInput.text.toString(),
                )
                relayTokenInput.text.clear()
            }
        }
        relayStatusText = TextView(this).apply {
            text = getString(R.string.relay_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        val relayFlowInput = agentInput(R.string.relay_flow_hint)
        val relayPairingInput = agentInput(R.string.relay_pairing_hint)
        val relayProjectInput = agentInput(R.string.relay_project_hint)
        val relaySyncButton = Button(this).apply {
            text = getString(R.string.relay_sync_button)
            contentDescription = getString(R.string.relay_sync_button)
            minimumHeight = dp(48)
            setOnClickListener {
                val peerJumi = if (::peerE2ePeerInput.isInitialized) {
                    peerE2ePeerInput.text.toString()
                } else {
                    ""
                }
                syncRelayFromInputs(
                    peerJumi,
                    relayFlowInput.text.toString(),
                    relayPairingInput.text.toString(),
                    relayProjectInput.text.toString(),
                )
            }
        }
        relaySyncText = TextView(this).apply {
            text = getString(R.string.relay_sync_unavailable)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }

        // Slice 138: phone-number invite panel (details panel only,
        // under Relay). Load reads contacts only on tap + grant.
        val inviteIntroText = TextView(this).apply {
            text = getString(R.string.invite_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        inviteSearchInput = agentInput(R.string.invite_search_hint)
        inviteSearchInput.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                filterInviteRows(s?.toString().orEmpty())
            }
            override fun afterTextChanged(s: android.text.Editable?) {}
        })
        val inviteLoadButton = Button(this).apply {
            text = getString(R.string.invite_load_button)
            contentDescription = getString(R.string.invite_load_button)
            minimumHeight = dp(48)
            setOnClickListener { requestInviteContacts() }
        }
        inviteRows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        inviteManualInput = agentInput(R.string.invite_manual_hint)
        val inviteManualButton = Button(this).apply {
            text = getString(R.string.invite_manual_button)
            contentDescription = getString(R.string.invite_manual_button)
            minimumHeight = dp(48)
            setOnClickListener { inviteContactManual() }
        }
        inviteStatusText = TextView(this).apply {
            text = getString(R.string.invite_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 139: group panel (details panel only, under
        // Invite). Create comma-separates member ids; every tap
        // runs through the permission-gated bridge seam.
        val groupIntroText = TextView(this).apply {
            text = getString(R.string.group_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        groupIdInput = agentInput(R.string.group_id_hint)
        groupMemberInput = agentInput(R.string.group_member_hint)
        groupMemberInput.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                refreshGroupCreateEnabled()
            }
            override fun afterTextChanged(s: android.text.Editable?) {}
        })
        groupPickerRows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        groupPickerStatusText = TextView(this).apply {
            text = getString(R.string.group_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        groupMemberRows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        groupCreateButton = Button(this).apply {
            text = getString(R.string.group_create_button)
            contentDescription = getString(R.string.group_create_button)
            minimumHeight = dp(48)
            isEnabled = false
            setOnClickListener { createGroupFromInputs() }
        }
        val groupAddButton = Button(this).apply {
            text = getString(R.string.group_add_button)
            contentDescription = getString(R.string.group_add_button)
            minimumHeight = dp(48)
            setOnClickListener { addGroupMemberFromInputs() }
        }
        val groupRemoveButton = Button(this).apply {
            text = getString(R.string.group_remove_button)
            contentDescription = getString(R.string.group_remove_button)
            minimumHeight = dp(48)
            setOnClickListener { removeGroupMemberFromInputs() }
        }
        groupPublishInput = agentInput(R.string.group_publish_hint)
        val groupPublishButton = Button(this).apply {
            text = getString(R.string.group_publish_button)
            contentDescription = getString(R.string.group_publish_button)
            minimumHeight = dp(48)
            setOnClickListener {
                publishGroupToInputs(
                    relayFlowInput.text.toString(),
                    relayPairingInput.text.toString(),
                )
            }
        }
        groupMembersText = TextView(this).apply {
            text = getString(R.string.group_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        groupStatusText = TextView(this).apply {
            text = getString(R.string.group_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        rebuildGroupPicker()
        // Slice 109: owner search template, under the relay
        // controls. Empty = search off (fail-closed default);
        // saving validates in Python and nothing is searched
        // until a valid template yields the gated tool.
        val searchTemplateInput = EditText(this).apply {
            hint = getString(R.string.search_template_hint)
            contentDescription = getString(R.string.search_template_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
            setText(
                getSharedPreferences("jumi_search", Context.MODE_PRIVATE)
                    .getString("template", "").orEmpty()
            )
        }
        val searchSaveButton = Button(this).apply {
            text = getString(R.string.search_save_button)
            contentDescription = getString(R.string.search_save_button)
            minimumHeight = dp(48)
            setOnClickListener {
                saveSearchTemplate(searchTemplateInput.text.toString())
            }
        }
        searchStatusText = TextView(this).apply {
            text = getString(R.string.search_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 81: bounded session-time learning, inside Privacy
        // & ownership. Preview shows the retained verified
        // completion first and stores nothing; only the explicit
        // Allow once / Allow this session taps below save it, into
        // the chosen Save result to destination. No motion here.
        val learningIntroText = TextView(this).apply {
            text = getString(R.string.learning_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(4))
        }
        val learningPreviewButton = Button(this).apply {
            text = getString(R.string.learning_preview_button)
            contentDescription = getString(R.string.learning_preview_button)
            minimumHeight = dp(48)
            setOnClickListener { previewLearningLast() }
        }
        val learningScheduleButton = Button(this).apply {
            text = getString(R.string.learning_schedule_button)
            contentDescription = getString(R.string.learning_schedule_button)
            minimumHeight = dp(48)
            setOnClickListener { loadLearningScheduleStatus() }
        }
        // Slice 105: owner-tap approval for background_daily.
        // Arms Python mode + the daily alarm together; a due
        // morning check still saves nothing by itself.
        val learningDailyOnButton = Button(this).apply {
            text = getString(R.string.learning_daily_on_button)
            contentDescription = getString(R.string.learning_daily_on_button)
            minimumHeight = dp(48)
            setOnClickListener { turnDailyLearningOn() }
        }
        learningItemsText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        val learningSaveLabel = TextView(this).apply {
            text = getString(R.string.save_result_to)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        val learningPersonalButton = Button(this).apply {
            text = getString(R.string.import_dest_personal)
            contentDescription = getString(R.string.import_dest_personal)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { learningDestination = "personal" }
        }
        val learningTemporaryButton = Button(this).apply {
            text = getString(R.string.import_dest_temporary)
            contentDescription = getString(R.string.import_dest_temporary)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { learningDestination = "temporary" }
        }
        // Slice 88: Project/Shared options + their typed inputs,
        // under learning's own Save result to label above; the
        // import panel's buttons/inputs/state are untouched.
        val learningProjectButton = Button(this).apply {
            text = getString(R.string.learning_dest_project)
            contentDescription = getString(R.string.learning_dest_project)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { learningDestination = "project" }
        }
        val learningSharedButton = Button(this).apply {
            text = getString(R.string.learning_dest_shared)
            contentDescription = getString(R.string.learning_dest_shared)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { learningDestination = "shared" }
        }
        learningProjectIdInput = EditText(this).apply {
            hint = getString(R.string.import_project_hint)
            contentDescription = getString(R.string.import_project_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        learningParticipantsInput = EditText(this).apply {
            hint = getString(R.string.import_participants_hint)
            contentDescription = getString(R.string.import_participants_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        learningSharedWithInput = EditText(this).apply {
            hint = getString(R.string.import_shared_with_hint)
            contentDescription = getString(R.string.import_shared_with_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val learningAllowOnceButton = Button(this).apply {
            text = getString(R.string.learning_allow_once)
            contentDescription = getString(R.string.learning_allow_once)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { confirmLearning("allow_once") }
        }
        val learningAllowSessionButton = Button(this).apply {
            text = getString(R.string.learning_allow_session)
            contentDescription = getString(R.string.learning_allow_session)
            minimumHeight = dp(48)
            setOnClickListener { confirmLearning("allow_session") }
        }
        val learningDenyButton = Button(this).apply {
            text = getString(R.string.learning_deny)
            contentDescription = getString(R.string.learning_deny)
            minimumHeight = dp(48)
            setOnClickListener { confirmLearning("deny") }
        }
        val learningConsolidateButton = Button(this).apply {
            text = getString(R.string.learning_consolidate_button)
            contentDescription = getString(R.string.learning_consolidate_button)
            minimumHeight = dp(48)
            setOnClickListener { consolidateLearningLast() }
        }
        val learningRevokeButton = Button(this).apply {
            text = getString(R.string.learning_revoke_button)
            contentDescription = getString(R.string.learning_revoke_button)
            minimumHeight = dp(48)
            setOnClickListener { revokeLearningSession() }
        }
        learningStatusText = TextView(this).apply {
            text = getString(R.string.learning_status_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 93: learned-item management, inside the same
        // learning section. Only the owner's own learned items
        // are listed (id, scope, text) here; edit/delete act on
        // the typed id and never change the saved scope. No
        // motion here.
        val learningManageHeader = TextView(this).apply {
            text = getString(R.string.learning_manage_header)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        val learningManageIntroText = TextView(this).apply {
            text = getString(R.string.learning_manage_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(4))
        }
        val learningListButton = Button(this).apply {
            text = getString(R.string.learning_list_button)
            contentDescription = getString(R.string.learning_list_button)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { loadLearnedItems() }
        }
        learningManagedText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        learningEntryIdInput = EditText(this).apply {
            hint = getString(R.string.learning_entry_id_hint)
            contentDescription = getString(R.string.learning_entry_id_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_NUMBER
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val learningInspectButton = Button(this).apply {
            text = getString(R.string.learning_inspect_button)
            contentDescription = getString(R.string.learning_inspect_button)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { inspectLearnedItem() }
        }
        learningEditInput = EditText(this).apply {
            hint = getString(R.string.learning_edit_hint)
            contentDescription = getString(R.string.learning_edit_hint)
            setSingleLine(true)
            inputType = android.text.InputType.TYPE_CLASS_TEXT
            textSize = 14f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(
                ContextCompat.getColor(context, R.color.jumi_text_muted)
            )
            minHeight = dp(48)
        }
        val learningEditButton = Button(this).apply {
            text = getString(R.string.learning_edit_button)
            contentDescription = getString(R.string.learning_edit_button)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { editLearnedItem() }
        }
        val learningDeleteButton = Button(this).apply {
            text = getString(R.string.learning_delete_button)
            contentDescription = getString(R.string.learning_delete_button)
            minimumHeight = dp(48)
            minimumWidth = dp(48)
            setOnClickListener { deleteLearnedItem() }
        }
        val activityLogButton = Button(this).apply {
            text = getString(R.string.chat_details_activity_log)
            setOnClickListener {
                Thread {
                    val reply = permissionTransport()?.activityLog()
                    runOnUiThread {
                        if (::detailsStatusText.isInitialized) {
                            detailsStatusText.text = when {
                                reply == null -> getString(R.string.ui_unavailable)
                                reply.activityText.isNotBlank() ->
                                    reply.activityText
                                else -> getString(R.string.activity_log_empty)
                            }
                        }
                    }
                }.start()
            }
        }
        val exportDataButton = Button(this).apply {
            text = getString(R.string.chat_details_export_data)
            setOnClickListener {
                Thread {
                    val reply = memoryTransport()?.memoryExport()
                    runOnUiThread {
                        if (::detailsStatusText.isInitialized) {
                            detailsStatusText.text = when {
                                reply == null || !reply.ok ->
                                    getString(R.string.ui_unavailable)
                                reply.exportText.isBlank() ->
                                    getString(R.string.memory_entries_empty)
                                else -> reply.exportText
                            }
                        }
                    }
                }.start()
            }
        }
        val deleteDataButton = Button(this).apply {
            text = getString(R.string.chat_details_delete_data)
            setOnClickListener {
                // Slice 68: destructive delete-all needs an explicit
                // confirmation first; Cancel changes nothing.
                AlertDialog.Builder(this@MainActivity)
                    .setTitle(R.string.chat_details_delete_data)
                    .setMessage(R.string.chat_details_delete_confirm)
                    .setNegativeButton(android.R.string.cancel, null)
                    .setPositiveButton(R.string.chat_details_delete_data) { _, _ ->
                Thread {
                    val reply = memoryTransport()?.memoryDeleteAll()
                    runOnUiThread {
                        if (::detailsStatusText.isInitialized) {
                            detailsStatusText.text = when {
                                reply == null -> getString(R.string.ui_unavailable)
                                reply.ok -> getString(
                                    R.string.memory_deleted_all, reply.count
                                )
                                else -> getString(
                                    R.string.memory_delete_failed, reply.reason
                                )
                            }
                        }
                        loadHomeStatus()
                    }
                }.start()
                    }
                    .show()
            }
        }
        // Slice 84: bounded Network peer-E2E pinning, inside
        // Jumi Network. Own PUBLIC key is shown for sharing so
        // the other Jumi can pin it; the owner pins the other
        // Jumi's PUBLIC key by typing its id + key here. With
        // zero pinned peers syncs fail closed and the status
        // below says pin first - plain sync is never labelled
        // encrypted, and local chat is not E2E. No motion here.
        val peerE2eIntroText = TextView(this).apply {
            text = getString(R.string.peere2e_intro)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(4))
        }
        val peerE2ePublicLabel = TextView(this).apply {
            text = getString(R.string.peere2e_public_label)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        peerE2ePublicText = TextView(this).apply {
            text = getString(R.string.peere2e_public_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            // Own PUBLIC key only: selectable so the owner can
            // copy it to the other phone for pinning. No private
            // material is ever shown in this panel.
            setTextIsSelectable(true)
            setPadding(0, dp(4), 0, dp(8))
        }
        val peerE2ePeersLabel = TextView(this).apply {
            text = getString(R.string.peere2e_peers_label)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        peerE2ePeersText = TextView(this).apply {
            text = getString(R.string.peere2e_peers_none)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(false)
            setPadding(0, dp(4), 0, dp(8))
        }
        peerE2ePeerInput = agentInput(R.string.peere2e_peer_hint)
        peerE2eKeyInput = agentInput(R.string.peere2e_key_hint)
        val peerE2ePinButton = Button(this).apply {
            text = getString(R.string.peere2e_pin_button)
            contentDescription = getString(R.string.peere2e_pin_button)
            minimumHeight = dp(48)
            setOnClickListener { pinPeerE2eFromInputs() }
        }
        val peerE2eRevokeButton = Button(this).apply {
            text = getString(R.string.peere2e_revoke_button)
            contentDescription = getString(R.string.peere2e_revoke_button)
            minimumHeight = dp(48)
            setOnClickListener { revokePeerE2eFromInputs() }
        }
        val peerE2eRefreshButton = Button(this).apply {
            text = getString(R.string.peere2e_refresh_button)
            contentDescription = getString(R.string.peere2e_refresh_button)
            minimumHeight = dp(48)
            setOnClickListener { loadPeerE2eStatus() }
        }
        peerE2eStatusText = TextView(this).apply {
            text = getString(R.string.peere2e_status_no_book)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(8), 0, dp(8))
        }
        // Slice 135: QR invite row. Make shows this Jumi's own
        // invite QR; scan/paste fills the key field above and
        // Accept pins from it. The link is PUBLIC material only
        // and is labelled not-encrypted; packets become E2E
        // only after pins land and existing grants allow them.
        val peerE2eQrMakeButton = Button(this).apply {
            text = getString(R.string.peere2e_qr_make_button)
            contentDescription = getString(R.string.peere2e_qr_make_button)
            minimumHeight = dp(48)
            setOnClickListener { makePeerE2eQrInvite() }
        }
        peerE2eQrImage = ImageView(this).apply {
            visibility = View.GONE
            contentDescription = getString(R.string.peere2e_qr_make_button)
            setPadding(0, dp(8), 0, dp(8))
        }
        val peerE2eQrLinkLabel = TextView(this).apply {
            text = getString(R.string.peere2e_qr_link_label)
            textSize = 13f
            paint.isFakeBoldText = true
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setPadding(0, dp(8), 0, dp(4))
        }
        peerE2eQrLinkText = TextView(this).apply {
            text = ""
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            // Public invite link only: selectable to copy as
            // the manual fallback when no camera scan is used.
            setTextIsSelectable(true)
            setPadding(0, dp(4), 0, dp(8))
        }
        val peerE2eQrScanButton = Button(this).apply {
            text = getString(R.string.peere2e_qr_scan_button)
            contentDescription = getString(R.string.peere2e_qr_scan_button)
            minimumHeight = dp(48)
            setOnClickListener { scanPeerE2eQrInvite() }
        }
        val peerE2eQrAcceptButton = Button(this).apply {
            text = getString(R.string.peere2e_qr_accept_button)
            contentDescription = getString(R.string.peere2e_qr_accept_button)
            minimumHeight = dp(48)
            setOnClickListener { acceptPeerE2eQrInvite() }
        }
        val connectedPeopleButton = Button(this).apply {
            text = getString(R.string.chat_details_connected_people)
            setOnClickListener { onOpenSharedProjects() }
        }
        val detailsSharedButton = Button(this).apply {
            text = getString(R.string.chat_details_shared_projects)
            setOnClickListener { onOpenSharedProjects() }
        }
        val activeAccessButton = Button(this).apply {
            text = getString(R.string.chat_details_active_access)
            setOnClickListener {
                Thread {
                    val grants = permissionTransport()
                        ?.permissionGatewayGrants()
                    runOnUiThread {
                        if (::detailsStatusText.isInitialized) {
                            val body = grants?.grantsText.orEmpty()
                            detailsStatusText.text = body.ifBlank {
                                getString(R.string.perm_no_grants)
                            }
                        }
                    }
                }.start()
            }
        }
        val revokedAccessButton = Button(this).apply {
            text = getString(R.string.chat_details_revoked_access)
            setOnClickListener {
                Thread {
                    val transport = permissionTransport()
                    val status = transport?.permissionGatewayStatus()
                    val grants = transport?.permissionGatewayGrants()
                    runOnUiThread {
                        if (::detailsStatusText.isInitialized) {
                            detailsStatusText.text = when {
                                status == null ->
                                    getString(R.string.ui_unavailable)
                                status.optOut ->
                                    getString(R.string.perm_gateway_opt_out)
                                !status.installed ->
                                    getString(R.string.perm_gateway_not_installed)
                                else -> getString(
                                    R.string.perm_gateway_status_line,
                                    status.grants,
                                    status.active,
                                    status.revoked,
                                    getString(
                                        if (status.snapshotEncrypted) {
                                            R.string.perm_snapshot_yes
                                        } else {
                                            R.string.perm_snapshot_no
                                        }
                                    )
                                ) + "\n" + grants?.grantsText.orEmpty()
                            }
                        }
                    }
                }.start()
            }
        }
        val localActivityButton = Button(this).apply {
            text = getString(R.string.chat_details_local_activity)
            setOnClickListener { showDetailsChats() }
        }
        rows.addView(sectionHeader(R.string.menu_section_menu))
        rows.addView(menuNetworkButton)
        rows.addView(menuMemoryButton)
        rows.addView(menuProjectsButton)
        rows.addView(menuWorkspacesButton)
        rows.addView(sectionHeader(R.string.menu_section_settings))
        rows.addView(settingsPrivacyButton)
        rows.addView(settingsVoiceButton)
        rows.addView(settingsDeveloperButton)
        rows.addView(sectionHeader(R.string.chat_details_your_jumi))
        rows.addView(identityButton)
        rows.addView(goalsButton)
        rows.addView(personalizationButton)
        rows.addView(sectionHeader(R.string.agent_setup_header))
        rows.addView(agentIntroText)
        rows.addView(agentNameInput)
        rows.addView(agentRoleInput)
        rows.addView(agentMascotInput)
        rows.addView(agentTasksInput)
        rows.addView(agentInstructionInput)
        rows.addView(agentIdInput)
        rows.addView(agentAddButton)
        rows.addView(agentUpdateButton)
        rows.addView(agentRefreshButton)
        rows.addView(agentChainIdsInput)
        rows.addView(agentChainTasksInput)
        rows.addView(agentChainButton)
        rows.addView(agentBudgetResetButton)
        rows.addView(agentTeamPlanInput)
        rows.addView(agentTeamAgentIdsInput)
        rows.addView(agentTeamTasksInput)
        rows.addView(agentTeamSubmitButton)
        rows.addView(agentTeamStatusButton)
        rows.addView(agentTeamTaskIdInput)
        rows.addView(agentTeamPauseButton)
        rows.addView(agentTeamResumeButton)
        rows.addView(agentTeamCancelButton)
        rows.addView(agentTeamNewAgentIdInput)
        rows.addView(agentTeamReassignButton)
        rows.addView(agentTeamArchiveButton)
        rows.addView(agentTeamRestoreButton)
        rows.addView(agentTeamMergeButton)
        rows.addView(agentTeamWorkspaceButton)
        rows.addView(agentListContainer)
        rows.addView(agentStatusText)
        rows.addView(sectionHeader(R.string.chat_details_privacy_ownership))
        rows.addView(detailsPermissionsButton)
        rows.addView(detailsMemoryButton)
        rows.addView(importMemoryButton)
        rows.addView(photoPickerButton)
        rows.addView(photoStatusText)
        rows.addView(importPasteInput)
        rows.addView(importPastePreviewButton)
        rows.addView(importItemsHeader)
        rows.addView(importItemsText)
        rows.addView(importSelectionInput)
        rows.addView(importSaveLabel)
        rows.addView(importPersonalButton)
        rows.addView(importTemporaryButton)
        rows.addView(importProjectButton)
        rows.addView(importSharedButton)
        rows.addView(importProjectIdInput)
        rows.addView(importParticipantsInput)
        rows.addView(importSharedWithInput)
        rows.addView(importAllowOnceButton)
        rows.addView(importDenyButton)
        rows.addView(importStatusText)
        rows.addView(custodyButton)
        rows.addView(custodyStatusText)
        rows.addView(custodySiteInput)
        rows.addView(custodySaveLoginButton)
        rows.addView(custodySaveApiButton)
        rows.addView(custodyEntriesButton)
        rows.addView(custodyEntriesText)
        rows.addView(custodyHandleInput)
        rows.addView(custodyRetrieveButton)
        rows.addView(custodyRetrievedText)
        rows.addView(relayEndpointInput)
        rows.addView(relayTokenInput)
        rows.addView(relaySaveButton)
        rows.addView(relayStatusText)
        rows.addView(relayFlowInput)
        rows.addView(relayPairingInput)
        rows.addView(relayProjectInput)
        rows.addView(relaySyncButton)
        rows.addView(relaySyncText)
        rows.addView(inviteIntroText)
        rows.addView(inviteSearchInput)
        rows.addView(inviteLoadButton)
        rows.addView(inviteRows)
        rows.addView(inviteManualInput)
        rows.addView(inviteManualButton)
        rows.addView(inviteStatusText)
        rows.addView(groupIntroText)
        rows.addView(groupIdInput)
        rows.addView(groupPickerRows)
        rows.addView(groupPickerStatusText)
        rows.addView(groupMemberRows)
        rows.addView(groupMemberInput)
        rows.addView(groupCreateButton)
        rows.addView(groupAddButton)
        rows.addView(groupRemoveButton)
        rows.addView(groupPublishInput)
        rows.addView(groupPublishButton)
        rows.addView(groupMembersText)
        rows.addView(groupStatusText)
        rows.addView(searchTemplateInput)
        rows.addView(searchSaveButton)
        rows.addView(searchStatusText)
        rows.addView(learningIntroText)
        rows.addView(learningPreviewButton)
        rows.addView(learningScheduleButton)
        rows.addView(learningDailyOnButton)
        rows.addView(learningItemsText)
        rows.addView(learningSaveLabel)
        rows.addView(learningPersonalButton)
        rows.addView(learningTemporaryButton)
        rows.addView(learningProjectButton)
        rows.addView(learningSharedButton)
        rows.addView(learningProjectIdInput)
        rows.addView(learningParticipantsInput)
        rows.addView(learningSharedWithInput)
        rows.addView(learningAllowOnceButton)
        rows.addView(learningAllowSessionButton)
        rows.addView(learningDenyButton)
        rows.addView(learningConsolidateButton)
        rows.addView(learningRevokeButton)
        rows.addView(learningStatusText)
        rows.addView(learningManageHeader)
        rows.addView(learningManageIntroText)
        rows.addView(learningListButton)
        rows.addView(learningManagedText)
        rows.addView(learningEntryIdInput)
        rows.addView(learningInspectButton)
        rows.addView(learningEditInput)
        rows.addView(learningEditButton)
        rows.addView(learningDeleteButton)
        rows.addView(activityLogButton)
        rows.addView(exportDataButton)
        rows.addView(deleteDataButton)
        rows.addView(sectionHeader(R.string.chat_details_network))
        rows.addView(connectedPeopleButton)
        rows.addView(detailsSharedButton)
        rows.addView(activeAccessButton)
        rows.addView(revokedAccessButton)
        rows.addView(peerE2eIntroText)
        rows.addView(peerE2ePublicLabel)
        rows.addView(peerE2ePublicText)
        rows.addView(peerE2ePeersLabel)
        rows.addView(peerE2ePeersText)
        rows.addView(peerE2ePeerInput)
        rows.addView(peerE2eKeyInput)
        rows.addView(peerE2ePinButton)
        rows.addView(peerE2eRevokeButton)
        rows.addView(peerE2eRefreshButton)
        rows.addView(peerE2eStatusText)
        rows.addView(peerE2eQrMakeButton)
        rows.addView(peerE2eQrImage)
        rows.addView(peerE2eQrLinkLabel)
        rows.addView(peerE2eQrLinkText)
        rows.addView(peerE2eQrScanButton)
        rows.addView(peerE2eQrAcceptButton)
        rows.addView(sectionHeader(R.string.chat_details_appearance))
        rows.addView(themeButton)
        rows.addView(widgetsButton)
        rows.addView(detailsThemeStatusText)
        rows.addView(chatsButton)
        rows.addView(localActivityButton)
        val hintText = TextView(this).apply {
            text = getString(R.string.chat_details_hint)
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            setPadding(0, dp(10), 0, 0)
        }
        panel.addView(backButton)
        panel.addView(logo)
        panel.addView(titleText)
        panel.addView(monthText)
        panel.addView(detailsStatusText)
        panel.addView(searchInput)
        panel.addView(searchButton)
        panel.addView(detailsSearchText)
        panel.addView(segmentRow)
        panel.addView(detailsSegmentText)
        panel.addView(rows)
        panel.addView(hintText)
        // Slice 68: the details content scrolls as one column so
        // the full hierarchy is reachable on small screens.
        return ScrollView(this).apply {
            addView(panel)
            TouchFeel.configureScroll(this)
        }
    }

    private fun addChatBubble(text: String, mine: Boolean = false): Int {
        // Skip a truly empty bubble; spoken replies are never empty
        // in practice, and an empty card would only be chrome.
        // Slice 67: each bubble carries its real send time (HH:mm),
        // an optional reaction chip, and a 48dp actions overflow.
        // Long-press on the bubble opens the same menu. Session /
        // local-view state only - nothing here syncs anywhere.
        if (text.isBlank()) return -1
        val messageId = nextChatMessageId++
        val sentAt = System.currentTimeMillis()
        val timeText = formatChatTime(sentAt)
        chatMessageTexts[messageId] = text
        chatMessageTimes[messageId] = timeText
        chatSessionEntries.add(Triple(messageId, sentAt, text))
        if (mine) lastUserChatMessageId = messageId
        val quotedText = if (mine) pendingQuoteText else null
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
        val bubbleColumn = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        if (!quotedText.isNullOrBlank()) {
            val quoteStrip = TextView(this).apply {
                this.text = quotedText.take(90)
                textSize = 12f
                setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
                background = pillBackground(
                    R.color.jumi_surface, R.color.jumi_border, 12
                )
                val padH2 = dp(10)
                val padV2 = dp(6)
                setPadding(padH2, padV2, padH2, padV2)
                val lp2 = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.WRAP_CONTENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                )
                lp2.bottomMargin = dp(6)
                layoutParams = lp2
            }
            bubbleColumn.addView(quoteStrip)
        }
        val bubble = TextView(this).apply {
            this.text = text
            textSize = 15f
            setLineSpacing(0f, 1.15f)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(
                if (mine) R.color.jumi_bubble_user else R.color.jumi_surface_raised,
                if (mine) null else R.color.jumi_border,
                20
            )
            val padH = dp(16)
            val padV = dp(11)
            setPadding(padH, padV, padH, padV)
            setOnLongClickListener {
                toggleMessageMenu(messageId)
                true
            }
        }
        val metaRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val timeView = TextView(this).apply {
            this.text = timeText
            textSize = 12f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }
        val reactionChip = TextView(this).apply {
            this.text = ""
            textSize = 14f
            visibility = View.GONE
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.marginStart = dp(8)
            layoutParams = lp
        }
        val overflowButton = Button(this).apply {
            this.text = "⋮"
            contentDescription = getString(R.string.chat_bubble_actions_desc)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            background = pillBackground(
                R.color.jumi_surface_raised, R.color.jumi_border, 16
            )
            layoutParams = LinearLayout.LayoutParams(dp(48), dp(48))
            setOnClickListener { toggleMessageMenu(messageId) }
        }
        metaRow.addView(timeView)
        metaRow.addView(reactionChip)
        metaRow.addView(overflowButton)
        bubbleColumn.addView(bubble)
        bubbleColumn.addView(metaRow)
        row.addView(bubbleColumn)
        row.setOnLongClickListener {
            toggleMessageMenu(messageId)
            true
        }
        chatMessageViews[messageId] = row
        chatReactionChips[messageId] = reactionChip
        chatColumn.addView(row)
        TouchFeel.configureTree(row)
        // Slice 72: subtle fade/settle entrance. Visual only, so
        // no sibling shifts at 320dp; permission cards below never
        // call this and stay instantly fully visible.
        MotionFeel.animateIn(row)
        scrollChatToBottom()
        return messageId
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

    // Slice 100: returning from another screen (for example the
    // Shared Projects pairing-SAS verify step) must re-check the
    // secure sheet, or a registered one-time-code request would
    // stay invisible until the next chat turn / recreate.
    override fun onResume() {
        super.onResume()
        refreshSecureInputSheet()
    }

    override fun onBackPressed() {
        if (::detailsPanel.isInitialized &&
            detailsPanel.visibility == View.VISIBLE
        ) {
            hideDetails()
        } else {
            super.onBackPressed()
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
