package com.jumiqo.jumi

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jumiqo.jumi.core.AgentCore

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { JumiApp() }
    }
}

@Composable
fun JumiApp() {
    var input by remember { mutableStateOf("") }
    var messages by remember { mutableStateOf(listOf("Hey, ami Zozo. Always here with you!")) }
    var listening by remember { mutableStateOf(false) }

    MaterialTheme {
        Column(Modifier.fillMaxSize().padding(16.dp)) {
            Text("JUMI", style = MaterialTheme.typography.headlineMedium)
            Text("by Jumiqo | Zozo | Privacy First", style = MaterialTheme.typography.bodySmall)
            Spacer(Modifier.height(16.dp))
            messages.forEach { msg ->
                Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                    Text(msg, Modifier.padding(12.dp))
                }
            }
            Spacer(Modifier.weight(1f))
            Row {
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("Hey Jumi, ekta kaj kore dao...") }
                )
                Spacer(Modifier.width(8.dp))
                Button(onClick = {
                    if (input.isNotBlank()) {
                        messages = messages + "You: $input"
                        val out = AgentCore.handle(input)
                        messages = messages + "Zozo: $out"
                        input = ""
                    }
                }) { Text("Send") }
            }
            Spacer(Modifier.height(8.dp))
            Button(onClick = { listening = !listening }, Modifier.fillMaxWidth()) {
                Text(if (listening) "Listening... Hey Jumi" else "Tap to Speak - Hey Jumi")
            }
        }
    }
}
