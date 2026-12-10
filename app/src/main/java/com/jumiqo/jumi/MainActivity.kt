package com.jumiqo.jumi

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jumiqo.jumi.core.AgentCore
import com.jumiqo.jumi.voice.VoiceManager

// MainActivity Beast V2 - Phone-first, Premium like Muse / Grok
// Clean, minimal, no cringe, no extra gradient. Zozo subtle.
// Chat + Voice + Proof in one screen. Language toggle English / Bangla.
// No fake success. Every result shows proof. Error shows honestly.

data class ChatMsg(val from: String, val text: String, val isProof: Boolean = false)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { JumiApp() }
    }
}

@Composable
fun JumiApp() {
    var input by remember { mutableStateOf("") }
    var messages by remember { mutableStateOf(listOf(ChatMsg("Zozo", "Hey, ami Zozo. Always here with you!"))) }
    var listening by remember { mutableStateOf(false) }
    var lang by remember { mutableStateOf("English") }
    var isWorking by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    val listState = rememberLazyListState()

    MaterialTheme {
        Column(Modifier.fillMaxSize().padding(16.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Column {
                    Text("JUMI", style = MaterialTheme.typography.headlineMedium)
                    Text("by Jumiqo | Zozo | Privacy First", style = MaterialTheme.typography.bodySmall)
                }
                Row {
                    Button(onClick = { lang = if (lang == "English") "Bangla" else "English" }) {
                        Text(lang)
                    }
                }
            }
            Spacer(Modifier.height(8.dp))
            Text(
                if (lang == "English") "Ask anything, I will do work and give proof."
                else "Ja iccha bolo, ami kaj kore prove dibo.",
                style = MaterialTheme.typography.bodySmall
            )
            Spacer(Modifier.height(12.dp))
            LazyColumn(state = listState, modifier = Modifier.weight(1f)) {
                items(messages) { msg ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                        Column(Modifier.padding(12.dp)) {
                            Text(msg.from, style = MaterialTheme.typography.labelSmall)
                            Spacer(Modifier.height(2.dp))
                            Text(msg.text)
                        }
                    }
                }
            }
            if (error.isNotBlank()) {
                Text(error, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                Spacer(Modifier.height(4.dp))
            }
            if (isWorking) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Spacer(Modifier.height(4.dp))
                Text("Zozo working...", style = MaterialTheme.typography.bodySmall)
            }
            Row {
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it; error = "" },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text(if (lang == "English") "Hey Jumi, do a task..." else "Hey Jumi, ekta kaj kore dao...") }
                )
                Spacer(Modifier.width(8.dp))
                Button(onClick = {
                    if (input.isBlank()) {
                        error = if (lang == "English") "Write something first" else "Age kichu likho"
                        return@Button
                    }
                    val userText = input
                    messages = messages + ChatMsg("You", userText)
                    input = ""
                    isWorking = true
                    error = ""
                    try {
                        val voice = VoiceManager.normalize(userText)
                        if (VoiceManager.needClarification(voice)) {
                            messages = messages + ChatMsg("Zozo", if (lang == "English") "Did not hear clearly, say again?" else "Valo shunte pai nai, abar bolo?")
                        } else {
                            val out = AgentCore.handle(voice.text)
                            val isProof = out.contains("Proof")
                            messages = messages + ChatMsg("Zozo", out, isProof)
                        }
                    } catch (e: Exception) {
                        messages = messages + ChatMsg("Zozo", "Error hoise, try abar: " + (e.message ?: "unknown"))
                    }
                    isWorking = false
                }) { Text("Send") }
            }
            Spacer(Modifier.height(8.dp))
            Button(
                onClick = {
                    listening = !listening
                    if (listening) {
                        val w = VoiceManager.onWakeWord("Hey Jumi")
                        if (w.isNotBlank()) messages = messages + ChatMsg("Zozo", w)
                    } else {
                        VoiceManager.stopListening()
                    }
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(if (listening) "Listening... Hey Jumi - Tap to Stop" else "Tap to Speak - Hey Jumi")
            }
            Spacer(Modifier.height(4.dp))
            Text("Privacy First: Data stays on your phone.", style = MaterialTheme.typography.bodySmall)
        }
    }
}
