// 桌面 / 锁屏小组件：她现在的表情 + 一句话（一切正常 / 有几件事等你点头）+ 余额、挂坠电量；在计时就显示倒计时
import SwiftUI
import WidgetKit

struct GlanceEntry: TimelineEntry {
  let date: Date
  let g: EveGlance
}

struct GlanceProvider: TimelineProvider {
  func placeholder(in context: Context) -> GlanceEntry {
    GlanceEntry(date: .now, g: EveGlance(face: "calm", title: "一切正常", sub: "伊芙在家", balance: "¥128.00", pendant: "64%"))
  }

  func getSnapshot(in context: Context, completion: @escaping (GlanceEntry) -> Void) {
    completion(context.isPreview ? placeholder(in: context) : GlanceEntry(date: .now, g: EveGlance.load()))
  }

  func getTimeline(in context: Context, completion: @escaping (Timeline<GlanceEntry>) -> Void) {
    // App 每次拿到新状态都会叫小组件刷新；这里再兜底 15 分钟刷一次（计时结束时也刷一次）
    let g = EveGlance.load()
    var next = Date().addingTimeInterval(15 * 60)
    if let end = g.timerEndDate, end < next { next = end.addingTimeInterval(1) }
    completion(Timeline(entries: [GlanceEntry(date: .now, g: g)], policy: .after(next)))
  }
}

struct GlanceView: View {
  @Environment(\.widgetFamily) var family
  let entry: GlanceEntry

  var body: some View {
    let g = entry.g
    switch family {
    case .accessoryCircular:
      ZStack {
        AccessoryWidgetBackground()
        if let end = g.timerEndDate {
          Text(timerInterval: Date.now...end, countsDown: true).font(.system(size: 12, weight: .semibold)).multilineTextAlignment(.center)
        } else {
          EveEyes(face: g.pending > 0 ? "confirm" : g.face, size: 34)
        }
      }
    case .accessoryInline:
      if let end = g.timerEndDate {
        Text("\(g.timerLabel ?? "计时") ") + Text(timerInterval: Date.now...end, countsDown: true)
      } else {
        Text(g.pending > 0 ? "伊芙：\(g.title)" : "伊芙 · \(g.title)")
      }
    case .accessoryRectangular:
      HStack(spacing: 8) {
        EveEyes(face: g.pending > 0 ? "confirm" : g.face, size: 30)
        VStack(alignment: .leading, spacing: 1) {
          Text(g.title).font(.headline).lineLimit(1)
          if let end = g.timerEndDate {
            Text(timerInterval: Date.now...end, countsDown: true).font(.caption).monospacedDigit()
          } else {
            Text(g.sub).font(.caption).lineLimit(2)
          }
        }
      }
    case .systemMedium:
      HStack(spacing: 16) {
        VStack(spacing: 8) {
          EveEyes(face: g.pending > 0 ? "confirm" : g.face, size: 74)
          Text(g.title).font(.system(size: 17, weight: .bold)).foregroundStyle(.white).lineLimit(1)
        }
        .frame(maxWidth: .infinity)
        VStack(alignment: .leading, spacing: 8) {
          if let end = g.timerEndDate {
            Label { Text(timerInterval: Date.now...end, countsDown: true).monospacedDigit() } icon: { Image(systemName: "hourglass") }
              .font(.system(size: 20, weight: .semibold)).foregroundStyle(Color.eveEye)
            Text(g.timerLabel ?? "计时").font(.caption).foregroundStyle(Color.eveSub).lineLimit(1)
          } else {
            Text(g.sub).font(.caption).foregroundStyle(Color.eveSub).lineLimit(2)
          }
          if !g.balance.isEmpty { stat("余额", g.balance) }
          if !g.pendant.isEmpty { stat("挂坠", g.pendant) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
      }
      .widgetURL(URL(string: "eve://home"))
    default:
      VStack(spacing: 8) {
        EveEyes(face: g.pending > 0 ? "confirm" : g.face, size: 70)
        Text(g.title).font(.system(size: 16, weight: .bold)).foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.7)
        if let end = g.timerEndDate {
          Text(timerInterval: Date.now...end, countsDown: true).font(.system(size: 14, weight: .semibold)).monospacedDigit()
            .foregroundStyle(Color.eveEye).multilineTextAlignment(.center)
        } else {
          Text(g.sub).font(.caption2).foregroundStyle(Color.eveSub).lineLimit(2).multilineTextAlignment(.center)
        }
      }
      .widgetURL(URL(string: "eve://home"))
    }
  }

  private func stat(_ k: String, _ v: String) -> some View {
    HStack(spacing: 6) {
      Text(k).font(.caption2).foregroundStyle(Color.eveSub)
      Text(v).font(.system(size: 15, weight: .semibold)).foregroundStyle(.white)
    }
  }
}

struct EveStatusWidget: Widget {
  var body: some WidgetConfiguration {
    StaticConfiguration(kind: "EveStatus", provider: GlanceProvider()) { entry in
      GlanceView(entry: entry).containerBackground(Color(red: 0.055, green: 0.055, blue: 0.063), for: .widget)
    }
    .configurationDisplayName("伊芙")
    .description("她现在的表情、要你点头的事、余额和挂坠电量；在计时时显示倒计时")
    .supportedFamilies([.systemSmall, .systemMedium, .accessoryCircular, .accessoryRectangular, .accessoryInline])
  }
}
