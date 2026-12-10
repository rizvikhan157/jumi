package com.jumiqo.jumi.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

// Zozo Icon Beast - Compose, No image file needed, Clean Premium
// Green alien, pink ears, black hoodie with J logo
// Open Source Architecture: Jetpack Compose pattern, Muse / Grok style clean UI

@Composable
fun ZozoIcon(size: Int = 64, emotion: String = "happy") {
    val green = Color(0xFF22C55E)
    val pink = Color(0xFFF472B6)
    val black = Color(0xFF111111)
    Column(
        modifier = Modifier.size(size.dp).clip(RoundedCornerShape(16.dp)).background(black),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Row {
            Box(Modifier.size(10.dp).clip(CircleShape).background(pink))
            Spacer(Modifier.width(24.dp))
            Box(Modifier.size(10.dp).clip(CircleShape).background(pink))
        }
        Spacer(Modifier.height(2.dp))
        Box(
            Modifier.size((size * 0.6).dp).clip(CircleShape).background(green),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = when (emotion) {
                    "thinking" -> "o_o"
                    "cool" -> "sunglasses"
                    "working" -> ">_<"
                    "sleepy" -> "-_-"
                    else -> "^_^"
                },
                fontSize = 14.sp,
                color = black
            )
        }
        Spacer(Modifier.height(2.dp))
        Text("J", color = Color.White, fontSize = 12.sp)
    }
}

@Composable
fun ZozoSplash() {
    Column(
        Modifier.fillMaxSize().background(Color.Black),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        ZozoIcon(size = 120, emotion = "happy")
        Spacer(Modifier.height(16.dp))
        Text("JUMI", color = Color.White, fontSize = 28.sp)
        Text("Always here with you!", color = Color(0xFF22C55E), fontSize = 14.sp)
    }
}
