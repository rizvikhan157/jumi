package com.jumiqo.jumi.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

// AppNavigation Beast - Compose Navigation Pattern
// Splash -> Chat -> Settings, Simple, Clean, No cringe
// Open Source Architecture: Jetpack Navigation pattern, simplified for V1

enum class Screen { SPLASH, CHAT, SETTINGS }

@Composable
fun AppNavigation() {
    var screen by remember { mutableStateOf(Screen.SPLASH) }
    var splashDone by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize()) {
        when (screen) {
            Screen.SPLASH -> {
                ZozoSplash()
                // In real app, delay 1.5 sec then go to CHAT
                // For V1, button to go
                Button(onClick = { screen = Screen.CHAT }, modifier = Modifier.fillMaxWidth().padding(16.dp)) {
                    Text("Start - Hey Jumi")
                }
            }
            Screen.CHAT -> {
                Row(Modifier.fillMaxWidth().padding(8.dp), horizontalArrangement = Arrangement.End) {
                    Button(onClick = { screen = Screen.SETTINGS }) { Text("Settings") }
                }
                Text("Chat Screen - MainActivity will be here", modifier = Modifier.padding(16.dp))
                Button(onClick = { screen = Screen.SPLASH }, modifier = Modifier.padding(16.dp)) {
                    Text("Back to Splash")
                }
            }
            Screen.SETTINGS -> {
                SettingsScreen()
                Button(onClick = { screen = Screen.CHAT }, modifier = Modifier.padding(16.dp)) {
                    Text("Back to Chat")
                }
            }
        }
    }
}
