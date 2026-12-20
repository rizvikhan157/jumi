package dev.jumi.voice

/**
 * Guards the Slice 123 multi-agent team Kotlin/UI parity contract.
 *
 * Slice 122 wired the Python bridge (agent_team_* flat functions);
 * this asserts the Kotlin side exists in every required place so
 * the parity cannot silently rot: reply fields and fail-closed
 * interface defaults in JumiCoreBridge, overrides onto the Python
 * names in BOTH hosts (Chaquopy direct + JumiRuntime reflective),
 * owner-tap callers in MainActivity, and the string resources.
 * Source-contract style, matching AssistantContractTest: plain
 * main(), compiled and run by the CI Kotlin job before any APK.
 */
object AgentTeamContractTest {

    private var passed = 0
    private var failed = 0

    private fun check(name: String, cond: Boolean, detail: String = "") {
        if (cond) {
            passed++
            println("  PASS  $name")
        } else {
            failed++
            println("  FAIL  $name ${if (detail.isNotEmpty()) "-> $detail" else ""}")
        }
    }

    private val teamFns = listOf(
        "agent_team_submit", "agent_team_status", "agent_team_pause",
        "agent_team_resume", "agent_team_cancel", "agent_team_reassign",
        "agent_team_archive", "agent_team_restore", "agent_team_merge",
        "agent_team_workspace",
    )
    private val teamMethods = listOf(
        "agentTeamSubmit", "agentTeamStatus", "agentTeamPause",
        "agentTeamResume", "agentTeamCancel", "agentTeamReassign",
        "agentTeamArchive", "agentTeamRestore", "agentTeamMerge",
        "agentTeamWorkspace",
    )

    @JvmStatic
    fun main(args: Array<String>) {
        val voice = "app/src/main/java/dev/jumi/voice"
        val core = read("$voice/JumiCoreBridge.kt")
        val chaq = read("$voice/ChaquopyVoiceTransport.kt")
        val runtime = read("$voice/JumiRuntime.kt")
        val main = read("$voice/MainActivity.kt")
        val strings = read("app/src/main/res/values/strings.xml")

        println("Multi-agent team parity contract")

        check("JumiCoreBridge.kt exists", core != null)
        check("ChaquopyVoiceTransport.kt exists", chaq != null)
        check("JumiRuntime.kt exists", runtime != null)
        check("MainActivity.kt exists", main != null)
        check("strings.xml exists", strings != null)

        if (core != null) {
            for (field in listOf(
                "val planId: String", "val taskId: String",
                "val taskIds: String", "val queued: Int",
                "val running: Int", "val done: Int", "val failed: Int",
                "val paused: Int", "val cancelled: Int", "val archived: Int",
                "val workspaceText: String",
            )) {
                check("reply field $field", core.contains(field))
            }
            for (method in teamMethods) {
                check(
                    "interface default $method",
                    core.contains("fun $method("),
                )
            }
        }

        for ((hostName, src) in listOf(
            "ChaquopyVoiceTransport" to chaq,
            "JumiRuntime" to runtime,
        )) {
            if (src == null) continue
            for ((fn, method) in teamFns.zip(teamMethods)) {
                check(
                    "$hostName calls python $fn",
                    src.contains("\"$fn\""),
                )
                check(
                    "$hostName overrides $method",
                    src.contains("override fun $method("),
                )
            }
            for (key in listOf(
                "\"plan_id\"", "\"task_ids\"", "\"queued\"", "\"cancelled\"", "\"workspace_text\"", "\"archived\"",
            )) {
                check("$hostName parses $key", src.contains(key))
            }
        }

        if (main != null) {
            for (method in teamMethods) {
                check("MainActivity caller $method", main.contains(".$method("))
            }
            check(
                "MainActivity renders team status",
                main.contains("renderAgentTeam"),
            )
        }

        if (strings != null) {
            for (name in listOf(
                "agent_team_plan_hint", "agent_team_submit_button",
                "agent_team_status_button", "agent_team_pause_button",
                "agent_team_resume_button", "agent_team_cancel_button",
                "agent_team_reassign_button", "agent_team_archive_button",
                "agent_team_restore_button", "agent_team_merge_button",
                "agent_team_status_line", "agent_team_workspace_button",
                "agent_team_results_unavailable",
            )) {
                check(
                    "string $name",
                    strings.contains("name=\"$name\""),
                )
            }
        }

        println()
        println("passed=$passed failed=$failed")
        if (failed > 0) {
            throw AssertionError("$failed agent-team-contract check(s) failed")
        }
    }

    private fun read(path: String): String? = try {
        java.io.File(path).readText()
    } catch (t: Throwable) {
        println("  could not read $path: ${t.message}")
        null
    }
}
