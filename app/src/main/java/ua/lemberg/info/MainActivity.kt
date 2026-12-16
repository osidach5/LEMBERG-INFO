package ua.lemberg.info

import android.app.Activity
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.os.Build
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.speech.tts.TextToSpeech
import java.util.Locale
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val networkExecutor = Executors.newSingleThreadExecutor()
    private var appWebView: WebView? = null
    private var textToSpeech: TextToSpeech? = null
    @Volatile private var ttsReady = false
    private var pendingSpeech: String? = null

    @Suppress("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        createNotificationChannels()
        textToSpeech = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                val languageStatus = textToSpeech?.setLanguage(Locale.forLanguageTag("uk-UA"))
                ttsReady = languageStatus != TextToSpeech.LANG_MISSING_DATA &&
                    languageStatus != TextToSpeech.LANG_NOT_SUPPORTED
                textToSpeech?.setSpeechRate(0.98f)
                textToSpeech?.setPitch(1.08f)
                if (ttsReady) {
                    pendingSpeech?.let { text ->
                        textToSpeech?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "lemberg-power-alert")
                        pendingSpeech = null
                    }
                }
            }
        }
        val web = WebView(this)
        appWebView = web
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.loadsImagesAutomatically = true
        web.addJavascriptInterface(NativePowerBridge(web), "AndroidPower")
        web.webViewClient = WebViewClient()
        web.webChromeClient = WebChromeClient()
        setContentView(web)
        web.loadUrl("file:///android_asset/index.html")
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val alarm = NotificationChannel("lemberg_alerts_v2", "Повітряна тривога та відбій", NotificationManager.IMPORTANCE_HIGH).apply {
                description = "Звукові сповіщення про тривогу та відбій у Львівській області"
                enableVibration(true)
                setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
            }
            val reminder = NotificationChannel("lemberg_reminders", "Хвилина мовчання", NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = "Щоденне нагадування о 09:00"
                setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build())
            }
            manager.createNotificationChannel(alarm)
            manager.createNotificationChannel(reminder)
        }
    }

    private fun postLocalNotification(title: String, body: String, kind: String) {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val channel = if (kind == "silence") "lemberg_reminders" else "lemberg_alerts_v2"
        val notification = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, channel)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }.setSmallIcon(android.R.drawable.ic_dialog_alert)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(Notification.BigTextStyle().bigText(body))
            .setAutoCancel(true)
            .build()
        manager.notify(kind.hashCode(), notification)
    }

    private fun controlRadio(action: String) {
        val intent = Intent(this, RadioPlaybackService::class.java).setAction(action)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && action != RadioPlaybackService.ACTION_STOP) {
            startForegroundService(intent)
        } else {
            startService(intent)
        }
    }

    override fun onResume() {
        super.onResume()
        val prefs = getSharedPreferences("lemberg_anthem", Context.MODE_PRIVATE)
        if (prefs.getBoolean("enabled", false) && AnthemScheduler.canSchedule(this)) {
            AnthemScheduler.scheduleNext(this)
            appWebView?.evaluateJavascript("window.onAnthemScheduleResult && window.onAnthemScheduleResult(true)", null)
        }
    }

    inner class NativePowerBridge(private val web: WebView) {
        @JavascriptInterface
        fun isDailyAnthemEnabled(): Boolean =
            getSharedPreferences("lemberg_anthem", Context.MODE_PRIVATE).getBoolean("enabled", false)

        @JavascriptInterface
        fun setDailyAnthem(enabled: Boolean) {
            runOnUiThread {
                val prefs = getSharedPreferences("lemberg_anthem", Context.MODE_PRIVATE)
                prefs.edit().putBoolean("enabled", enabled).apply()
                if (!enabled) {
                    AnthemScheduler.cancel(this@MainActivity)
                    web.evaluateJavascript("window.onAnthemScheduleResult && window.onAnthemScheduleResult(false)", null)
                    return@runOnUiThread
                }
                val alarmManager = getSystemService(Context.ALARM_SERVICE) as AlarmManager
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !alarmManager.canScheduleExactAlarms()) {
                    web.evaluateJavascript("window.onAnthemScheduleResult && window.onAnthemScheduleResult(false,true)", null)
                    try {
                        startActivity(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:$packageName")))
                    } catch (_: Exception) {
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                    }
                } else {
                    AnthemScheduler.scheduleNext(this@MainActivity)
                    web.evaluateJavascript("window.onAnthemScheduleResult && window.onAnthemScheduleResult(true)", null)
                }
            }
        }

        @JavascriptInterface
        fun startRadio() {
            runOnUiThread { controlRadio(RadioPlaybackService.ACTION_PLAY) }
        }

        @JavascriptInterface
        fun pauseRadio() {
            runOnUiThread { controlRadio(RadioPlaybackService.ACTION_PAUSE) }
        }

        @JavascriptInterface
        fun stopRadio() {
            runOnUiThread { controlRadio(RadioPlaybackService.ACTION_STOP) }
        }

        @JavascriptInterface
        fun enableNotifications() {
            runOnUiThread {
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 1001)
                }
            }
        }

        @JavascriptInterface
        fun showNotification(title: String, body: String, kind: String) {
            runOnUiThread { postLocalNotification(title, body, kind) }
        }

        @JavascriptInterface
        fun speakText(message: String) {
            runOnUiThread {
                val cleanMessage = message.trim()
                if (cleanMessage.isEmpty()) return@runOnUiThread
                if (ttsReady) {
                    textToSpeech?.speak(
                        cleanMessage,
                        TextToSpeech.QUEUE_FLUSH,
                        null,
                        "lemberg-power-alert"
                    )
                } else {
                    pendingSpeech = cleanMessage
                }
            }
        }

        @JavascriptInterface
        fun fetchDailyReflection() {
            networkExecutor.execute {
                var status = 0
                var body = ""
                var connection: HttpURLConnection? = null
                try {
                    val parsed = URL("https://raw.githubusercontent.com/osidach5/LEMBERG-INFO/main/docs/daily-reflection.json")
                    require(parsed.protocol == "https" && parsed.host == "raw.githubusercontent.com") { "Недозволена адреса запиту" }
                    connection = (parsed.openConnection() as HttpURLConnection).apply {
                        requestMethod = "GET"
                        connectTimeout = 15000
                        readTimeout = 15000
                        setRequestProperty("Accept", "application/json")
                        setRequestProperty("Cache-Control", "no-cache")
                        setRequestProperty("User-Agent", "LEMBERG-INFO Android")
                    }
                    status = connection.responseCode
                    val stream = if (status in 200..299) connection.inputStream else connection.errorStream
                    body = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
                } catch (e: Exception) {
                    body = e.message ?: "Помилка завантаження думки дня"
                } finally {
                    connection?.disconnect()
                }
                val resultStatus = status
                val resultBody = body
                runOnUiThread {
                    web.evaluateJavascript(
                        "window.onDailyReflectionResponse && window.onDailyReflectionResponse($resultStatus, ${JSONObject.quote(resultBody)})",
                        null
                    )
                }
            }
        }

        @JavascriptInterface
        fun fetchPower(url: String) {
            networkExecutor.execute {
                var status = 0
                var body = ""
                var connection: HttpURLConnection? = null
                try {
                    val parsed = URL(url)
                    require(parsed.protocol == "https" && ((parsed.host == "api.loe.lviv.ua" && parsed.path == "/api/menus") || (parsed.host == "gpv-ua.com" && parsed.path == "/lvivska-oblast"))) { "Недозволена адреса запиту" }
                    connection = (parsed.openConnection() as HttpURLConnection).apply {
                        requestMethod = "GET"
                        connectTimeout = 15000
                        readTimeout = 15000
                        setRequestProperty("Accept", "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8")
                        setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36")
                    }
                    status = connection.responseCode
                    val stream = if (status in 200..299) connection.inputStream else connection.errorStream
                    body = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
                } catch (e: Exception) {
                    body = e.message ?: "Помилка мережевого запиту"
                } finally {
                    connection?.disconnect()
                }
                val resultStatus = status
                val resultBody = body
                runOnUiThread {
                    web.evaluateJavascript(
                        "window.onNativePowerResponse && window.onNativePowerResponse($resultStatus, ${JSONObject.quote(resultBody)})",
                        null
                    )
                }
            }
        }
    }

    @Deprecated("Deprecated in Android API")
    override fun onBackPressed() {
        val web = (window.decorView.findViewById(android.R.id.content) as? android.view.ViewGroup)?.getChildAt(0) as? WebView
        if (web?.canGoBack() == true) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        networkExecutor.shutdownNow()
        textToSpeech?.stop()
        textToSpeech?.shutdown()
        super.onDestroy()
    }
}
