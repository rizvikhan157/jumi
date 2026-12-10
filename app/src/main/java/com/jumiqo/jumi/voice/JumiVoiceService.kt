package com.jumiqo.jumi.voice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.IBinder

// JumiVoiceService Beast V2 - Hey Jumi Screen Off
// Foreground service, low-power wake word only.
// Full ASR starts only after Hey Jumi, to save battery.
// Android limits background, so foreground + permission is required.

class JumiVoiceService : Service() {
    private val channelId = "jumi_voice"

    override fun onCreate() {
        super.onCreate()
        createChannel()
        val notif = buildNotification()
        startForeground(1, notif)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // Low-power wake word engine runs here in real app (Sherpa / Vosk)
        // If Hey Jumi heard, call VoiceManager.onWakeWord
        VoiceManager.onWakeWord("Hey Jumi")
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        super.onDestroy()
        VoiceManager.stopListening()
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(channelId, "Jumi Voice", NotificationManager.IMPORTANCE_LOW)
            val nm = getSystemService(NotificationManager::class.java)
            nm?.createNotificationChannel(ch)
        }
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, channelId)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        builder.setContentTitle("Jumi listening for Hey Jumi")
            .setContentText("Always here with you! Tap to open.")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
        return builder.build()
    }
}
