package expo.modules.eveglance

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF

// 伊芙的眼睛（小组件、通知里用）：和 iPhone 小组件（targets/widget/EveEyes.swift）同一套简化样子
object Eyes {
  private val SMILE = setOf("happy", "joy", "content", "excited", "love", "lol", "laugh", "thanks", "relieved", "yummy", "cute", "proud")
  private val CLOSED = setOf("sleepy", "sleeping", "charged", "yawn")
  private val WIDE = setOf("surprised", "wow", "scared", "exclaim")

  fun color(face: String): Int = when {
    face == "confirm" -> Color.rgb(0xFF, 0xB5, 0x47)
    face == "error" -> Color.rgb(0xFF, 0x6B, 0x8A)
    face == "mute" -> Color.rgb(0xFF, 0x45, 0x45)
    face in SMILE -> Color.rgb(0xFF, 0xB3, 0x8A)
    else -> Color.rgb(0x56, 0xDE, 0xFF)
  }

  fun bitmap(face: String, w: Int = 240, h: Int = 120): Bitmap {
    val bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = color(face) }
    val eye = w * 0.32f
    val gap = w * 0.18f
    val x0 = (w - 2 * eye - gap) / 2
    for (i in 0..1) {
      val x = x0 + i * (eye + gap)
      val cy = h / 2f
      when (face) {
        in SMILE -> {
          p.style = Paint.Style.STROKE
          p.strokeWidth = eye * 0.24f
          p.strokeCap = Paint.Cap.ROUND
          val path = Path()
          path.moveTo(x, cy + eye * 0.25f)
          path.quadTo(x + eye / 2, cy - eye * 0.55f, x + eye, cy + eye * 0.25f)
          c.drawPath(path, p)
        }
        in CLOSED -> {
          p.style = Paint.Style.FILL
          p.alpha = 200
          val t = eye * 0.16f
          c.drawRoundRect(RectF(x, cy - t / 2, x + eye, cy + t / 2), t / 2, t / 2, p)
        }
        in WIDE -> {
          p.style = Paint.Style.FILL
          c.drawCircle(x + eye / 2, cy, eye * 0.52f, p)
        }
        else -> {
          p.style = Paint.Style.FILL
          val hh = eye * 0.85f
          c.drawRoundRect(RectF(x, cy - hh / 2, x + eye, cy + hh / 2), eye * 0.3f, eye * 0.3f, p)
        }
      }
    }
    return bmp
  }
}
