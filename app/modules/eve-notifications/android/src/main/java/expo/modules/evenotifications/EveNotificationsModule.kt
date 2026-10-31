package expo.modules.evenotifications

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.provider.Settings
import expo.modules.kotlin.exception.Exceptions
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class EveNotificationsModule : Module() {
  private val context: Context
    get() = appContext.reactContext ?: throw Exceptions.ReactContextLost()

  override fun definition() = ModuleDefinition {
    Name("EveNotifications")

    // 系统设置里「通知使用权」有没有给伊芙
    Function("hasAccess") {
      val me = ComponentName(context, EveNotificationListener::class.java).flattenToString()
      Settings.Secure.getString(context.contentResolver, "enabled_notification_listeners")?.split(":")?.contains(me) == true
    }

    // 打开系统设置的「通知使用权」页面（只能主人自己去点开，App 不能替主人打开开关）
    Function("openAccessSettings") {
      val i = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      context.startActivity(i)
    }

    // 转不转、转给谁：on = false 时不转（钥匙也清掉）
    Function("configure") { base: String?, uid: String?, token: String?, on: Boolean ->
      Config.save(context, if (on) base else null, if (on) uid else null, if (on) token else null, on)
    }

    Function("isOn") {
      Config.load(context) != null
    }
  }
}
