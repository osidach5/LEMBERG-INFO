package ua.lemberg.info

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build

class AnthemAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        val enabled = context.getSharedPreferences("lemberg_anthem", Context.MODE_PRIVATE)
            .getBoolean("enabled", false)
        if (!enabled) return
        val service = Intent(context, RadioPlaybackService::class.java)
            .setAction(RadioPlaybackService.ACTION_ANTHEM)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) context.startForegroundService(service)
        else context.startService(service)
        AnthemScheduler.scheduleNext(context)
    }
}

class AnthemBootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        val enabled = context.getSharedPreferences("lemberg_anthem", Context.MODE_PRIVATE)
            .getBoolean("enabled", false)
        if (enabled) AnthemScheduler.scheduleNext(context)
    }
}
