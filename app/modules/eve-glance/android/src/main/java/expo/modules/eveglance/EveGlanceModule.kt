package expo.modules.eveglance

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.os.Build
import expo.modules.kotlin.exception.Exceptions
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import expo.modules.kotlin.records.Field
import expo.modules.kotlin.records.Record

class ActivityState : Record {
  @Field val kind: String = "timer"
  @Field val title: String = ""
  @Field val detail: String = ""
  @Field val endsAt: Double? = null
  @Field val face: String = "calm"
}

// 伊芙 App 这边（安卓）：桌面小组件的数据；iPhone 灵动岛对应的是一条「进行中」的通知（计时就是倒着走的秒表）
class EveGlanceModule : Module() {
  private val context: Context
    get() = appContext.reactContext ?: throw Exceptions.ReactContextLost()

  private val prefs get() = context.getSharedPreferences(EveWidgetProvider.PREFS, Context.MODE_PRIVATE)
  private val nm get() = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

  override fun definition() = ModuleDefinition {
    Name("EveGlance")

    Function("setGlance") { json: String ->
      prefs.edit().putString("glance", json).apply()
      EveWidgetProvider.updateAll(context)
    }

    Function("activitiesSupported") { true }

    AsyncFunction("startActivity") { id: String, s: ActivityState ->
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        nm.createNotificationChannel(NotificationChannel("eve_live", "伊芙：正在进行的事", NotificationManager.IMPORTANCE_LOW))
      }
      val b = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) Notification.Builder(context, "eve_live") else Notification.Builder(context)
      b.setSmallIcon(context.applicationInfo.icon)
        .setContentTitle(s.title)
        .setContentText(s.detail)
        .setLargeIcon(Eyes.bitmap(if (s.kind == "confirm") "confirm" else s.face, 160, 80))
        .setColor(Eyes.color(if (s.kind == "confirm") "confirm" else s.face))
        .setOngoing(s.kind != "confirm")
        .setOnlyAlertOnce(true)
        .setShowWhen(false)
      val end = s.endsAt
      if (end != null && end * 1000 > System.currentTimeMillis()) {
        b.setUsesChronometer(true).setChronometerCountDown(true).setWhen((end * 1000).toLong()).setShowWhen(true)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) b.setTimeoutAfter((end * 1000).toLong() - System.currentTimeMillis() + 60_000)
      }
      context.packageManager.getLaunchIntentForPackage(context.packageName)?.let {
        b.setContentIntent(PendingIntent.getActivity(context, 1, it, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
      }
      try {
        nm.notify(id.hashCode(), b.build())
        prefs.edit().putStringSet("live", (prefs.getStringSet("live", emptySet()) ?: emptySet()) + id).apply()
      } catch (e: SecurityException) {
        // 没给通知权限：不显示
      }
    }

    AsyncFunction("endActivity") { id: String ->
      nm.cancel(id.hashCode())
      prefs.edit().putStringSet("live", (prefs.getStringSet("live", emptySet()) ?: emptySet()) - id).apply()
    }

    Function("activeIds") {
      (prefs.getStringSet("live", emptySet()) ?: emptySet()).toList()
    }
  }
}
