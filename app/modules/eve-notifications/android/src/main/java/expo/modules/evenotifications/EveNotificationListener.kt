package expo.modules.evenotifications

import android.app.Notification
import android.content.Context
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

// 安卓：收到微信、短信、电话的通知时，把「谁、说了什么」交给伊芙的大脑（POST /v1/users/{用户}/inbox），
// 主人问「谁找我」时伊芙就知道。只转这几个 App 的；只转给主人自己的伊芙；主人在 App 里关掉就不转了。
class EveNotificationListener : NotificationListenerService() {
  private val pool = Executors.newSingleThreadExecutor()

  override fun onNotificationPosted(sbn: StatusBarNotification) {
    val app = APPS[sbn.packageName] ?: return
    val n = sbn.notification ?: return
    if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return        // 「3 条新消息」这种汇总不要
    val extras = n.extras ?: return
    val sender = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.trim().orEmpty()
    val text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: extras.getCharSequence(Notification.EXTRA_TEXT))
      ?.toString()?.trim().orEmpty()
    if (sender.isEmpty() && text.isEmpty()) return
    val cfg = Config.load(this) ?: return
    pool.execute { post(cfg, app, sender, text, sbn.postTime / 1000.0) }
  }

  private fun post(cfg: Config, app: String, sender: String, text: String, at: Double) {
    try {
      val conn = URL("${cfg.base}/v1/users/${cfg.uid}/inbox").openConnection() as HttpURLConnection
      conn.requestMethod = "POST"
      conn.connectTimeout = 10_000
      conn.readTimeout = 10_000
      conn.doOutput = true
      conn.setRequestProperty("Content-Type", "application/json")
      conn.setRequestProperty("Authorization", "Bearer ${cfg.token}")
      val body = JSONObject().put("app", app).put("sender", sender).put("text", text).put("at", at)
      conn.outputStream.use { it.write(body.toString().toByteArray()) }
      val code = conn.responseCode
      if (code != 200) Log.w(TAG, "转给伊芙没成功：$code")
      conn.disconnect()
    } catch (e: Exception) {
      Log.w(TAG, "转给伊芙没成功：${e.message}")                             // 没网就算了，不重试（通知还在手机上）
    }
  }

  companion object {
    const val TAG = "EveNotifications"
    // 包名 → 告诉伊芙的 App 名字
    val APPS = mapOf(
      "com.tencent.mm" to "微信",
      "com.tencent.mobileqq" to "QQ",
      "com.android.mms" to "短信",
      "com.google.android.apps.messaging" to "短信",
      "com.samsung.android.messaging" to "短信",
      "com.android.incallui" to "电话",
      "com.google.android.dialer" to "电话",
    )
  }
}

// 大脑地址、用户、App 钥匙：App 登录后交给这里，存在 App 自己的私有存储里（别的 App 读不到）
data class Config(val base: String, val uid: String, val token: String) {
  companion object {
    private const val PREFS = "eve_notifications"

    fun load(ctx: Context): Config? {
      val p = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
      if (!p.getBoolean("on", false)) return null
      val base = p.getString("base", null) ?: return null
      val uid = p.getString("uid", null) ?: return null
      val token = p.getString("token", null) ?: return null
      return Config(base, uid, token)
    }

    fun save(ctx: Context, base: String?, uid: String?, token: String?, on: Boolean) {
      ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
        .putString("base", base).putString("uid", uid).putString("token", token).putBoolean("on", on).apply()
    }
  }
}
