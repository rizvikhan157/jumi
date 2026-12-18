package dev.jumi.voice

import android.app.Activity
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

/**
 * Slice 59: the minimal app-UI caller for the already-built
 * shared-project and pairing surfaces (slices 53-58).
 *
 * This screen is wiring only. Every button calls one existing
 * [JumiCoreBridge.SharedProjectTransport] wrapper on the transport
 * that `JumiRuntime.install` returns; both Kotlin hosts implement
 * that interface, so the caller needs no compile-time runtime type
 * of its own and no new passthrough was added for this slice.
 * Field text is host-supplied input exactly as the wrappers expect:
 * blank fields pass null (or blank text where a value is required)
 * and every gate downstream stays fail-closed in Python - with no
 * books or no pairing book installed the reply reason says so and
 * nothing is invented here.
 *
 * The one payload a reply may carry is the signed envelope text,
 * shown in a selectable view for manual handoff (copied text; the
 * same envelope is the QR/file payload by design). Slice 64 adds
 * QR show/scan (ZXing + Camera2, scan only fills the field) and LAN
 * start/stop/status/send buttons over the stdlib pairing server.
 * Everything else shown is content-free ids and state from the
 * reply. Nothing here is reached from transcript text; every LAN
 * or scanned access still passes the Python pairing/gateway gates.
 *
 * Slice 65 adds the outcome-first summary + metadata-only activity
 * timeline on this screen and the shared touch-feel pass.
 *
 * Calls run on a short-lived thread and the reply is rendered back
 * on the UI thread, matching the wake-word self-test pattern in
 * MainActivity. If this build has no embedded runtime the transport
 * is null and every button honestly reports unavailable instead.
 */
class SharedProjectsActivity : AppCompatActivity() {

    private var sharedTransport: JumiCoreBridge.SharedProjectTransport? = null

    // Slice 100: pairing-SAS seam on the same installed transport.
    private var secureTransport: JumiCoreBridge.SecureInputTransport? = null

    private lateinit var peerEdit: EditText
    private lateinit var projectEdit: EditText
    private lateinit var flowEdit: EditText
    private lateinit var grantEdit: EditText
    private lateinit var entryEdit: EditText
    private lateinit var kindEdit: EditText
    private lateinit var textEdit: EditText
    private lateinit var envelopeEdit: EditText
    private lateinit var peerUrlEdit: EditText
    private lateinit var resultText: TextView
    private lateinit var timelineTextView: TextView
    private lateinit var envelopeText: TextView
    private lateinit var qrImage: ImageView
    private lateinit var activeAccessList: LinearLayout

    companion object {
        private const val REQUEST_QR_SCAN: Int = 9102
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // The session installs its transport the same way. The
        // concrete hosts also implement SharedProjectTransport, so
        // this screen reaches the slice 53-58 wrappers through the
        // one interface both builds share.
        sharedTransport =
            JumiRuntime.install(applicationContext) as? JumiCoreBridge.SharedProjectTransport
        secureTransport =
            JumiRuntime.install(applicationContext) as? JumiCoreBridge.SecureInputTransport

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 64, 48, 48)
            // Slice 66: same pure-black tokens as MainActivity.
            setBackgroundColor(ContextCompat.getColor(context, R.color.jumi_background))
        }
        val title = TextView(this).apply {
            text = getString(R.string.shared_projects_title)
            textSize = 24f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        val intro = TextView(this).apply {
            text = getString(R.string.shared_intro)
            textSize = 13f
            setPadding(0, 8, 0, 24)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
        }

        peerEdit = field(R.string.shared_peer_hint, multiline = false)
        projectEdit = field(R.string.shared_project_hint, multiline = false)
        flowEdit = field(R.string.shared_flow_hint, multiline = false)
        grantEdit = field(R.string.shared_grant_hint, multiline = false)
        entryEdit = field(R.string.shared_entry_hint, multiline = false).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
        }
        kindEdit = field(R.string.shared_kind_hint, multiline = false)
        textEdit = field(R.string.shared_text_hint, multiline = true)
        envelopeEdit = field(R.string.shared_envelope_hint, multiline = true)
        peerUrlEdit = field(R.string.shared_peer_url_hint, multiline = false)

        val resultHeader = TextView(this).apply {
            text = getString(R.string.shared_result_header)
            textSize = 16f
            setPadding(0, 32, 0, 8)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        resultText = TextView(this).apply {
            textSize = 13f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            background = cardBackground()
            val pad = dp(14)
            setPadding(pad, pad, pad, pad)
            text = sharedTransport?.let { "" }
                ?: getString(R.string.shared_unavailable)
        }
        // Slice 65: outcome-first Jumi Network surface. The plain-
        // language summary above and this metadata-only timeline come
        // from the same content-free reply; raw ids stay below them.
        val timelineHeader = TextView(this).apply {
            text = getString(R.string.shared_timeline_header)
            textSize = 16f
            setPadding(0, 24, 0, 8)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        timelineTextView = TextView(this).apply {
            textSize = 12f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            background = cardBackground()
            val pad = dp(14)
            setPadding(pad, pad, pad, pad)
            text = getString(R.string.shared_timeline_empty)
        }
        val envelopeHeader = TextView(this).apply {
            text = getString(R.string.shared_envelope_header)
            textSize = 16f
            setPadding(0, 24, 0, 8)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        envelopeText = TextView(this).apply {
            textSize = 12f
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setTextIsSelectable(true)
            background = cardBackground()
            val pad = dp(14)
            setPadding(pad, pad, pad, pad)
        }
        qrImage = ImageView(this).apply {
            contentDescription = getString(R.string.qr_image_description)
            visibility = View.GONE
        }
        // Slice 68: Jumi Network Access Ring - the live gateway
        // grants for this phone, each with its own Revoke. Values
        // come only from permissionGatewayGrants(); empty stays
        // an honest empty state.
        val accessHeader = TextView(this).apply {
            text = getString(R.string.shared_active_access_header)
            textSize = 16f
            setPadding(0, 24, 0, 8)
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
        }
        activeAccessList = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        val accessButton = actionButton(R.string.shared_active_access_button) {
            refreshActiveAccess()
        }

        // Slice 66 logo refinement: same owner-supplied Zozo crop
        // as the MainActivity header logo, small size only.
        val logo = ImageView(this).apply {
            setImageResource(R.drawable.jumi_logo)
            contentDescription = getString(R.string.app_name)
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(dp(56), dp(56))
        }
        root.addView(logo)
        root.addView(title)
        root.addView(intro)
        root.addView(peerEdit)
        root.addView(projectEdit)
        root.addView(flowEdit)
        root.addView(grantEdit)
        root.addView(entryEdit)
        root.addView(kindEdit)
        root.addView(textEdit)
        root.addView(envelopeEdit)
        root.addView(peerUrlEdit)
        root.addView(resultHeader)
        root.addView(resultText)
        root.addView(timelineHeader)
        root.addView(timelineTextView)
        root.addView(envelopeHeader)
        root.addView(envelopeText)
        root.addView(qrImage)
        root.addView(accessHeader)
        root.addView(activeAccessList)
        root.addView(accessButton)
        refreshActiveAccess()

        // Shared-project lifecycle buttons (slices 53-56 surfaces).
        root.addView(button(R.string.shared_start_button) {
            it.startSharedProject(textValue(projectEdit), textValue(peerEdit), null)
        })
        root.addView(button(R.string.shared_check_button) {
            it.checkSharedProject(textOrNull(flowEdit))
        })
        root.addView(button(R.string.shared_approve_button) {
            it.approveSharedProject(textOrNull(flowEdit), null)
        })
        root.addView(button(R.string.shared_create_button) {
            it.createSharedSpace(textOrNull(flowEdit), null)
        })
        root.addView(button(R.string.shared_grant_button) {
            it.grantSharedProject(
                textOrNull(flowEdit), null, null, listOf("write"), null
            )
        })
        root.addView(button(R.string.shared_sync_button) {
            it.syncSharedProject(textValue(textEdit), textOrNull(flowEdit), null)
        })
        root.addView(button(R.string.shared_revoke_button) {
            it.revokeSharedProject(textOrNull(flowEdit), null)
        })
        root.addView(button(R.string.shared_revoke_grant_button) {
            it.revokeSharedGrant(textOrNull(grantEdit), null, textOrNull(flowEdit))
        })
        root.addView(button(R.string.shared_forget_button) {
            it.forgetSharedProjectEntry(entryValue(), null, textOrNull(flowEdit))
        })
        root.addView(button(R.string.shared_forget_export_button) {
            it.forgetAndExportSharedEntry(entryValue(), null, textOrNull(flowEdit))
        })
        root.addView(button(R.string.shared_status_button) {
            it.sharedProjectStatus(textOrNull(flowEdit))
        })
        root.addView(button(R.string.shared_timeline_button) {
            it.sharedActivityTimeline(textOrNull(flowEdit))
        })

        // Pairing / signed-envelope buttons (slice 58 surfaces):
        // create shows an envelope for handoff; accept, confirm and
        // import take the handed-in envelope text from the field.
        root.addView(button(R.string.shared_pairing_invite_button) {
            it.createPairingInvite(textOrNull(peerEdit), null, null, null)
        })
        root.addView(button(R.string.shared_pairing_accept_button) {
            it.acceptPairingInvite(textOrNull(envelopeEdit), null)
        })
        root.addView(button(R.string.shared_pairing_confirm_button) {
            it.confirmPairing(textOrNull(envelopeEdit))
        })
        // Slice 101: pairing-link handoff. Make-link wraps the
        // envelope field text in a jumi://pair link shown in the
        // selectable result (plain_handoff, never encrypted).
        // Check-link takes a pasted jumi://pair link, validates it
        // and, on success only, fills the envelope field with the
        // decoded envelope. Filling the field grants nothing:
        // Accept/Confirm/Import below still run their own gates.
        root.addView(pairingLinkButton(
            R.string.shared_pairing_link_encode_button, false
        ) { transport ->
            transport.pairingLinkEncode(envelopeValue().orEmpty())
        })
        root.addView(pairingLinkButton(
            R.string.shared_pairing_link_validate_button, true
        ) { transport ->
            transport.pairingLinkValidate(textValue(envelopeEdit))
        })
        // Slice 100: pairing SAS. Show reads this Jumi's own code;
        // Verify registers the secure-sheet step on the chat screen
        // (type the code shown on the other Jumi there); Status
        // reads the RAM-only verified flag. None of these gates
        // pairing confirmation - that stays the owner's later call.
        root.addView(sasButton(R.string.shared_pairing_sas_show_button) { transport ->
            transport.pairingSasDisplay(textValue(peerEdit))
        })
        root.addView(sasButton(R.string.shared_pairing_sas_verify_button) { transport ->
            transport.requestPairingSasCode(textValue(peerEdit))
        })
        root.addView(sasButton(R.string.shared_pairing_sas_status_button) { transport ->
            transport.pairingSasVerified(textValue(peerEdit))
        })
        root.addView(button(R.string.shared_export_button) {
            it.exportSharedEnvelope(
                textOrNull(kindEdit),
                textOrNull(flowEdit),
                textOrNull(textEdit),
                entryValue(),
                textOrNull(grantEdit),
                null,
            )
        })
        root.addView(button(R.string.shared_import_button) {
            it.importSharedEnvelope(textOrNull(envelopeEdit))
        })

        // Slice 64: LAN transport + QR handoff. Start/status/stop run
        // the stdlib server over installed books; send buttons POST
        // the current envelope; QR show encodes it, scan fills the
        // envelope field only (gates still decide on import/accept).
        root.addView(button(R.string.shared_lan_start_button) {
            it.startLanPairing(null, null)
        })
        root.addView(button(R.string.shared_lan_status_button) {
            it.lanPairingStatus()
        })
        // Slice 102: peer liveness check against the peer URL field
        // (plain LAN GET /v1/status; the reply is rendered by the
        // same content-free showReply path as every LAN step).
        root.addView(button(R.string.shared_lan_peer_status_button) {
            it.lanPairingPeerStatus(textOrNull(peerUrlEdit))
        })
        root.addView(button(R.string.shared_lan_stop_button) {
            it.stopLanPairing()
        })
        root.addView(button(R.string.shared_lan_invite_button) {
            it.sendLanPairingInvite(textOrNull(peerUrlEdit), envelopeValue())
        })
        root.addView(button(R.string.shared_lan_envelope_button) {
            it.sendLanEnvelope(textOrNull(peerUrlEdit), envelopeValue())
        })
        root.addView(actionButton(R.string.shared_qr_show_button) { showQr() })
        root.addView(actionButton(R.string.shared_qr_scan_button) {
            startActivityForResult(Intent(this, QrScanActivity::class.java), REQUEST_QR_SCAN)
        })

        // Slice 65: same touch-feel pass as MainActivity.
        TouchFeel.configureTree(root)
        val contentScroll = ScrollView(this).apply { addView(root) }
        TouchFeel.configureScroll(contentScroll)
        setContentView(contentScroll)
    }

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density + 0.5f).toInt()

    /** Slice 66: one dark rounded card surface for fields/results. */
    private fun cardBackground(): GradientDrawable = GradientDrawable().apply {
        shape = GradientDrawable.RECTANGLE
        cornerRadius = 16 * resources.displayMetrics.density
        setColor(ContextCompat.getColor(this@SharedProjectsActivity, R.color.jumi_surface_raised))
        setStroke(dp(1), ContextCompat.getColor(this@SharedProjectsActivity, R.color.jumi_border))
    }

    private fun field(hintRes: Int, multiline: Boolean): EditText =
        EditText(this).apply {
            hint = getString(hintRes)
            background = cardBackground()
            val padH = dp(14)
            setPadding(padH, dp(12), padH, dp(12))
            setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
            setHintTextColor(ContextCompat.getColor(context, R.color.jumi_text_muted))
            if (multiline) {
                inputType = InputType.TYPE_CLASS_TEXT or
                    InputType.TYPE_TEXT_FLAG_MULTI_LINE
                minLines = 3
            }
        }

    private fun button(
        labelRes: Int,
        call: (JumiCoreBridge.SharedProjectTransport) -> JumiCoreBridge.SharedProjectReply,
    ): Button = Button(this).apply {
        text = getString(labelRes)
        setOnClickListener { runShared(call) }
    }

    /**
     * Runs one wrapper off the UI thread and renders its reply.
     * With no runtime on this build every caller fails closed here
     * with the honest unavailable text; Python-side reasons (no
     * books, no pairing book, denied gates) pass through unchanged.
     */
    private fun runShared(
        call: (JumiCoreBridge.SharedProjectTransport) -> JumiCoreBridge.SharedProjectReply,
    ) {
        val transport = sharedTransport
        if (transport == null) {
            resultText.text = getString(R.string.shared_unavailable)
            timelineTextView.text = getString(R.string.shared_timeline_empty)
            envelopeText.text = ""
            return
        }
        Thread {
            var reply = try {
                call(transport)
            } catch (t: Throwable) {
                // The hosts already convert Python failures into a
                // reply; this keeps any surprise fail-closed too.
                JumiCoreBridge.SharedProjectReply(ok = false, reason = "caller_error")
            }
            // Slice 65: refresh the metadata-only timeline after a
            // successful step so the surface always shows the latest
            // grant/revoke/sync state at a glance. A timeline miss
            // never masks the step's own reply.
            if (reply.ok && reply.timelineText.isEmpty()) {
                val timeline = try {
                    transport.sharedActivityTimeline(textOrNull(flowEdit))
                } catch (t: Throwable) {
                    null
                }
                if (timeline != null && timeline.ok) {
                    reply = reply.copy(timelineText = timeline.timelineText)
                }
            }
            runOnUiThread { showReply(reply) }
        }.start()
    }

    /**
     * Outcome-first rendering (slice 65): one plain-language line on
     * what just happened, then the same content-free ids/state as
     * before, plus the envelope. The timeline below only ever shows
     * ids and state from the audit books - never entry text.
     */
    private fun showReply(reply: JumiCoreBridge.SharedProjectReply) {
        resultText.text =
            summaryFor(reply) + "\n" +
                "ok=${reply.ok} reason=${reply.reason}\n" +
                "flow=${reply.flowId} project=${reply.projectId}\n" +
                "state=${reply.state} grant_present=${reply.grantPresent}\n" +
                "entry=${reply.entryId} grant=${reply.grantId}\n" +
                "pairing=${reply.pairingId} kind=${reply.kind}"
        timelineTextView.text = reply.timelineText.ifBlank {
            getString(R.string.shared_timeline_empty)
        }
        envelopeText.text = reply.envelope.orEmpty()
    }

    private fun summaryFor(reply: JumiCoreBridge.SharedProjectReply): String {
        if (!reply.ok) {
            return when (reply.reason) {
                "no_shared_books" -> getString(R.string.shared_summary_no_books)
                "no_active_flow" -> getString(R.string.shared_summary_no_flow)
                else -> getString(R.string.shared_summary_failed, reply.reason)
            }
        }
        return when (reply.state) {
            "invited" -> getString(R.string.shared_summary_invited)
            "permission_checked" -> getString(R.string.shared_summary_checked)
            "approved" -> getString(R.string.shared_summary_approved)
            "shared_space_created" -> getString(R.string.shared_summary_created)
            "synced" -> getString(R.string.shared_summary_synced)
            "revoked" -> getString(R.string.shared_summary_revoked)
            "declined" -> getString(R.string.shared_summary_declined)
            "expired" -> getString(R.string.shared_summary_expired)
            else -> getString(R.string.shared_summary_ok)
        }
    }

    private fun actionButton(labelRes: Int, action: () -> Unit): Button =
        Button(this).apply {
            text = getString(labelRes)
            setOnClickListener { action() }
        }

    private fun envelopeValue(): String? =
        textOrNull(envelopeEdit) ?: envelopeText.text.toString().trim().ifEmpty { null }

    private fun showQr() {
        val bitmap = QrPairing.encode(envelopeValue())
        if (bitmap == null) {
            qrImage.visibility = View.GONE
            resultText.text = getString(R.string.shared_qr_unavailable)
        } else {
            qrImage.setImageBitmap(bitmap)
            qrImage.visibility = View.VISIBLE
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQUEST_QR_SCAN && resultCode == Activity.RESULT_OK) {
            val scanned = data?.getStringExtra(QrScanActivity.EXTRA_TEXT)
            if (!scanned.isNullOrBlank()) {
                envelopeEdit.setText(scanned)
                resultText.text = getString(R.string.shared_qr_scanned)
            }
        }
    }

    // -- Slice 68: active-access list -----------------------------------

    private fun refreshActiveAccess() {
        Thread {
            val transport = JumiRuntime.install(applicationContext)
                as? JumiCoreBridge.PermissionGatewayTransport
            val grants = transport?.permissionGatewayGrants()
            runOnUiThread {
                renderActiveAccess(
                    grants?.grantsText.orEmpty(),
                    grants?.ok == true
                )
            }
        }.start()
    }

    private fun renderActiveAccess(grantsText: String, ok: Boolean) {
        activeAccessList.removeAllViews()
        val lines = if (!ok) {
            emptyList()
        } else {
            grantsText.split(";")
                .map { it.trim() }
                .filter { it.isNotBlank() }
                .take(10)
        }
        if (lines.isEmpty()) {
            activeAccessList.addView(TextView(this).apply {
                text = getString(R.string.shared_access_empty)
                textSize = 13f
                setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
                background = cardBackground()
                val pad = dp(14)
                setPadding(pad, pad, pad, pad)
            })
            return
        }
        for (line in lines) {
            val grantId = line.substringBefore(",").trim()
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.CENTER_VERTICAL
                background = cardBackground()
                val pad = dp(10)
                setPadding(pad, pad, pad, pad)
                val lp = LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.MATCH_PARENT,
                    LinearLayout.LayoutParams.WRAP_CONTENT
                )
                lp.topMargin = dp(8)
                layoutParams = lp
            }
            val label = TextView(this).apply {
                text = line.replace(",", " \u00b7 ")
                textSize = 13f
                setTextColor(ContextCompat.getColor(context, R.color.jumi_text))
                layoutParams = LinearLayout.LayoutParams(
                    0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f
                )
            }
            val revoke = Button(this).apply {
                text = getString(R.string.shared_revoke_grant_button)
                setOnClickListener { revokeAccess(grantId) }
            }
            row.addView(label)
            row.addView(revoke)
            activeAccessList.addView(row)
        }
        TouchFeel.configureTree(activeAccessList)
    }

    private fun revokeAccess(grantId: String) {
        if (grantId.isBlank()) return
        Thread {
            val transport = JumiRuntime.install(applicationContext)
                as? JumiCoreBridge.PermissionGatewayTransport
            val reply = transport?.revokePermissionGrant(grantId)
            runOnUiThread {
                resultText.text = when {
                    reply == null -> getString(R.string.shared_unavailable)
                    reply.ok -> getString(R.string.perm_revoked_template, grantId)
                    else -> getString(
                        R.string.shared_access_revoke_failed, reply.reason
                    )
                }
                refreshActiveAccess()
            }
        }.start()
    }

    // -- Slice 100: pairing SAS ----------------------------------------

    private fun sasButton(
        labelRes: Int,
        call: (JumiCoreBridge.SecureInputTransport) -> JumiCoreBridge.PairingSasReply,
    ): Button = Button(this).apply {
        text = getString(labelRes)
        setOnClickListener { runSas(call) }
    }

    private fun runSas(
        call: (JumiCoreBridge.SecureInputTransport) -> JumiCoreBridge.PairingSasReply,
    ) {
        val transport = secureTransport
        if (transport == null) {
            resultText.text = getString(R.string.shared_unavailable)
            return
        }
        Thread {
            val reply = try {
                call(transport)
            } catch (t: Throwable) {
                JumiCoreBridge.PairingSasReply(ok = false, reason = "caller_error")
            }
            runOnUiThread { showSasReply(reply) }
        }.start()
    }

    private fun showSasReply(reply: JumiCoreBridge.PairingSasReply) {
        // The 6-digit code is grouped 3+3 for reading aloud/off
        // the screen; it appears only on the display reply.
        val rawCode = reply.code.filter { it.isDigit() }
        val shownCode = if (rawCode.length == 6) {
            rawCode.substring(0, 3) + " " + rawCode.substring(3)
        } else {
            rawCode
        }
        resultText.text = listOf(
            "ok=${reply.ok} reason=${reply.reason}",
            "pairing=${reply.pairingId}",
            if (shownCode.isNotBlank()) "code=$shownCode" else "",
            "verified_code=${reply.verified}",
            "secure_sheet_pending=${reply.hasPending}",
            if (reply.hasPending) {
                getString(R.string.shared_pairing_sas_open_chat_hint)
            } else {
                ""
            },
        ).filter { it.isNotBlank() }.joinToString("\n")
    }

    // -- Slice 101: pairing-link encode/validate ----------------------

    private fun pairingLinkButton(
        labelRes: Int,
        fillEnvelope: Boolean,
        call: (JumiCoreBridge.SharedProjectTransport) ->
            JumiCoreBridge.PairingLinkReply,
    ): Button = Button(this).apply {
        text = getString(labelRes)
        setOnClickListener { runPairingLink(call, fillEnvelope) }
    }

    private fun runPairingLink(
        call: (JumiCoreBridge.SharedProjectTransport) ->
            JumiCoreBridge.PairingLinkReply,
        fillEnvelope: Boolean,
    ) {
        val transport = sharedTransport
        if (transport == null) {
            resultText.text = getString(R.string.shared_unavailable)
            return
        }
        Thread {
            val reply = try {
                call(transport)
            } catch (t: Throwable) {
                JumiCoreBridge.PairingLinkReply(ok = false, reason = "caller_error")
            }
            runOnUiThread { showPairingLinkReply(reply, fillEnvelope) }
        }.start()
    }

    private fun showPairingLinkReply(
        reply: JumiCoreBridge.PairingLinkReply,
        fillEnvelope: Boolean,
    ) {
        // Check-link success puts the decoded envelope back into the
        // envelope field so the existing Accept/Confirm/Import
        // buttons operate on it. Encode instead shows the link in
        // the selectable result for manual copy/QR handoff and
        // leaves the envelope field untouched.
        if (fillEnvelope && reply.ok && reply.envelope.isNotBlank()) {
            envelopeEdit.setText(reply.envelope)
        }
        resultText.text = listOf(
            "ok=${reply.ok} reason=${reply.reason}",
            "kind=${reply.kind} encrypted=${reply.encrypted} e2e=${reply.e2e}",
            if (reply.link.isNotBlank()) "link=${reply.link}" else "",
            if (fillEnvelope && reply.ok && reply.envelope.isNotBlank()) {
                getString(R.string.shared_pairing_link_checked_hint)
            } else {
                ""
            },
        ).filter { it.isNotBlank() }.joinToString("\n")
    }

    private fun textValue(edit: EditText): String = edit.text.toString().trim()

    private fun textOrNull(edit: EditText): String? =
        edit.text.toString().trim().ifEmpty { null }

    private fun entryValue(): Int? = entryEdit.text.toString().trim().toIntOrNull()
}
