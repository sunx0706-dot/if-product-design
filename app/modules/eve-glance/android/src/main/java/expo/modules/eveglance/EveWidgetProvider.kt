package expo.modules.eveglance

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.os.SystemClock
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject

// 安卓桌面小组件：读 App 存的「她现在怎么样」（app/src/glance.ts 写进来的 JSON）
class EveWidgetProvider : AppWidgetProvider() {
  override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
    for (id in ids) manager.updateAppWidget(id, views(context))
  }

  companion object {
    const val PREFS = "eve_glance"

    fun updateAll(context: Context) {
      val m = AppWidgetManager.getInstance(context)
      val ids = m.getAppWidgetIds(ComponentName(context, EveWidgetProvider::class.java))
      for (id in ids) m.updateAppWidget(id, views(context))
    }

    private fun views(context: Context): RemoteViews {
      val g = try {
        JSONObject(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("glance", "{}") ?: "{}")
      } catch (e: Exception) {
        JSONObject()
      }
      val pending = g.optInt("pending", 0)
      val face = if (pending > 0) "confirm" else g.optString("face", "calm")
      val v = RemoteViews(context.packageName, R.layout.eve_widget)
      v.setImageViewBitmap(R.id.eve_eyes, Eyes.bitmap(face))
      v.setTextViewText(R.id.eve_title, g.optString("title", "打开伊芙 App 连接"))
      val end = g.optDouble("timerEnd", 0.0)
      val left = (end * 1000 - System.currentTimeMillis()).toLong()
      if (end > 0 && left > 0) {
        // 计时：倒着走的秒表（系统自己走，不用一直刷新）
        v.setViewVisibility(R.id.eve_timer, View.VISIBLE)
        v.setChronometerCountDown(R.id.eve_timer, true)
        v.setChronometer(R.id.eve_timer, SystemClock.elapsedRealtime() + left, null, true)
        v.setTextViewText(R.id.eve_sub, g.optString("timerLabel", "计时"))
      } else {
        v.setViewVisibility(R.id.eve_timer, View.GONE)
        val extra = listOf(g.optString("balance", ""), g.optString("pendant", "").let { if (it.isNotEmpty()) "挂坠 $it" else "" })
          .filter { it.isNotEmpty() }.joinToString(" · ")
        v.setTextViewText(R.id.eve_sub, listOf(g.optString("sub", ""), extra).filter { it.isNotEmpty() }.joinToString("\n"))
      }
      context.packageManager.getLaunchIntentForPackage(context.packageName)?.let {
        v.setOnClickPendingIntent(R.id.eve_root, PendingIntent.getActivity(context, 0, it, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
      }
      return v
    }
  }
}
