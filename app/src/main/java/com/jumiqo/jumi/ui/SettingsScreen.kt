package com.jumiqo.jumi.ui

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jumiqo.jumi.memory.MemoryService
import com.jumiqo.jumi.security.PermissionManager

// Settings Beast - Privacy First Controls
// User can see memory, delete one, delete all, revoke permission, turn off memory.
// Open Source Architecture: Compose Settings pattern, no extra library.

@Composable
fun SettingsScreen() {
    var memCount by remember { mutableStateOf(MemoryService.count()) }
    var msg by remember { mutableStateOf("") }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Text("Privacy Settings", style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(12.dp))
        Text("Memory count: $memCount")
        Spacer(Modifier.height(8.dp))
        Button(onClick = {
            MemoryService.deleteAll()
            memCount = 0
            msg = "Memory deleted all"
        }, modifier = Modifier.fillMaxWidth()) {
            Text("Delete All Memory")
        }
        Spacer(Modifier.height(8.dp))
        Button(onClick = {
            MemoryService.setEnabled(false)
            msg = "Memory turned OFF"
        }, modifier = Modifier.fillMaxWidth()) {
            Text("Turn OFF Memory")
        }
        Spacer(Modifier.height(8.dp))
        Button(onClick = {
            MemoryService.setEnabled(true)
            msg = "Memory turned ON"
        }, modifier = Modifier.fillMaxWidth()) {
            Text("Turn ON Memory")
        }
        Spacer(Modifier.height(8.dp))
        Button(onClick = {
            PermissionManager.revoke("MIC")
            PermissionManager.revoke("STORAGE")
            msg = "Permissions revoked"
        }, modifier = Modifier.fillMaxWidth()) {
            Text("Revoke All Permissions")
        }
        Spacer(Modifier.height(12.dp))
        if (msg.isNotBlank()) Text(msg, style = MaterialTheme.typography.bodySmall)
        Spacer(Modifier.height(8.dp))
        Text("Jumi Network: Shared folders only. Private never shared.", style = MaterialTheme.typography.bodySmall)
        Text("Captcha: Jumi never bypasses captcha.", style = MaterialTheme.typography.bodySmall)
    }
}
