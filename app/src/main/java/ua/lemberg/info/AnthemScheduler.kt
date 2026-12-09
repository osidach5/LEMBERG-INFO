package ua.lemberg.info

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import java.util.Calendar
import java.util.TimeZone

object AnthemScheduler {
    private const val REQUEST_ALARM = 9001
    private const val REQUEST_SHOW = 9002
    private val kyiv = TimeZone.getTimeZone("Europe/Kyiv")

    fun canSchedule(context: Context): Boolean {
        val manager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        return Build.VERSION.SDK_INT < Build.VERSION_CODES.S || manager.canScheduleExactAlarms()
    }

    fun scheduleNext(context: Context) {
        if (!canSchedule(context)) return
        val now = Calendar.getInstance(kyiv)
        val next = Calendar.getInstance(kyiv).apply {
            set(Calendar.HOUR_OF_DAY, 9)
            set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
            if (!after(now)) add(Calendar.DAY_OF_YEAR, 1)
        }
        val alarmIntent = PendingIntent.getBroadcast(
            context, REQUEST_ALARM,
            Intent(context, AnthemAlarmReceiver::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val showIntent = PendingIntent.getActivity(
            context, REQUEST_SHOW, Intent(context, MainActivity::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val manager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        manager.setAlarmClock(AlarmManager.AlarmClockInfo(next.timeInMillis, showIntent), alarmIntent)
    }

    fun cancel(context: Context) {
        val pending = PendingIntent.getBroadcast(
            context, REQUEST_ALARM,
            Intent(context, AnthemAlarmReceiver::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        (context.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(pending)
    }
}
