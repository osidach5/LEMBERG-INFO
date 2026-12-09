package ua.lemberg.info

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.os.Build
import android.os.IBinder

class RadioPlaybackService : Service() {
    companion object {
        const val ACTION_PLAY = "ua.lemberg.info.radio.PLAY"
        const val ACTION_PAUSE = "ua.lemberg.info.radio.PAUSE"
        const val ACTION_STOP = "ua.lemberg.info.radio.STOP"
        const val ACTION_ANTHEM = "ua.lemberg.info.anthem.PLAY"
        private const val ANTHEM_URL = "https://upload.wikimedia.org/wikipedia/commons/6/6d/National_anthem_of_Ukraine%2C_instrumental.oga"
        private const val CHANNEL_ID = "lemberg_radio"
        private const val NOTIFICATION_ID = 2201
        private const val STREAM_URL = "https://online.radiorelax.ua/RadioRelax"
    }

    private var player: MediaPlayer? = null
    private var isPreparing = false
    private var isPaused = false
    private var playbackTitle = "Radio Relax"
    private var playbackUrl = STREAM_URL

    override fun onCreate() {
        super.onCreate()
        createChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action ?: ACTION_PLAY) {
            ACTION_PLAY -> startPlayback(STREAM_URL, "Radio Relax")
            ACTION_ANTHEM -> startPlayback(ANTHEM_URL, "Державний Гімн України")
            ACTION_PAUSE -> pausePlayback()
            ACTION_STOP -> stopPlayback()
        }
        return START_STICKY
    }

    private fun startPlayback(url: String, title: String) {
        val sameStream = playbackUrl == url
        playbackUrl = url
        playbackTitle = title
        startForeground(NOTIFICATION_ID, buildNotification("Підключення до аудіо…", true))
        if (player?.isPlaying == true && sameStream) return
        if (player != null && !sameStream) {
            releasePlayer()
            isPaused = false
        }
        if (isPaused && player != null) {
            player?.start()
            isPaused = false
            updateNotification("$playbackTitle · відтворення триває", true)
            return
        }
        if (isPreparing) return
        releasePlayer()
        isPreparing = true
        val media = MediaPlayer()
        player = media
        media.setWakeMode(applicationContext, android.os.PowerManager.PARTIAL_WAKE_LOCK)
        media.setAudioAttributes(
            AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                .build()
        )
        media.setOnPreparedListener {
            isPreparing = false
            it.start()
            updateNotification("$playbackTitle · відтворення триває", true)
        }
        media.setOnErrorListener { _, _, _ ->
            isPreparing = false
            updateNotification("Не вдалося завантажити аудіо", false)
            releasePlayer()
            true
        }
        try {
            media.setDataSource(playbackUrl)
            media.prepareAsync()
        } catch (_: Exception) {
            isPreparing = false
            updateNotification("Помилка підключення до аудіо", false)
            releasePlayer()
        }
    }

    private fun pausePlayback() {
        if (player?.isPlaying == true) {
            player?.pause()
            isPaused = true
            updateNotification("$playbackTitle · пауза", false)
        }
    }

    private fun stopPlayback() {
        releasePlayer()
        isPaused = false
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun releasePlayer() {
        try { player?.setOnPreparedListener(null); player?.setOnErrorListener(null); player?.release() } catch (_: Exception) {}
        player = null
        isPreparing = false
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(CHANNEL_ID, "Radio Relax", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Керування фоновим відтворенням Radio Relax"
                setShowBadge(false)
            }
            getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }

    private fun buildNotification(message: String, playing: Boolean): Notification {
        val openApp = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val actionIntent = Intent(this, RadioPlaybackService::class.java).setAction(if (playing) ACTION_PAUSE else if (playbackTitle == "Державний Гімн України") ACTION_ANTHEM else ACTION_PLAY)
        val actionPending = PendingIntent.getService(
            this, if (playing) 1 else 2, actionIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        builder.setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle("LEMBERG-INFO · $playbackTitle")
            .setContentText(message)
            .setContentIntent(openApp)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .addAction(
                if (playing) android.R.drawable.ic_media_pause else android.R.drawable.ic_media_play,
                if (playing) "Пауза" else "Продовжити",
                actionPending
            )
            .addAction(
                android.R.drawable.ic_menu_close_clear_cancel,
                "Зупинити",
                PendingIntent.getService(
                    this, 3, Intent(this, RadioPlaybackService::class.java).setAction(ACTION_STOP),
                    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
                )
            )
        return builder.build()
    }

    private fun updateNotification(message: String, playing: Boolean) {
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION_ID, buildNotification(message, playing))
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        releasePlayer()
        super.onDestroy()
    }
}
