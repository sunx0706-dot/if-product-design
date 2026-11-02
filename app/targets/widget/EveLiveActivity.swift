// 灵动岛 + 锁屏实时活动：等你确认（付款、发消息）、计时（沙漏、煮面）、步行导航、正在放的歌
import ActivityKit
import SwiftUI
import WidgetKit

private func symbol(_ kind: String) -> String {
  switch kind {
  case "confirm": return "checkmark.seal"
  case "timer": return "hourglass"
  case "nav": return "figure.walk"
  case "music": return "music.note"
  default: return "sparkle"
  }
}

private func tint(_ s: EveActivityAttributes.ContentState) -> Color {
  s.kind == "confirm" ? .eveAmber : .eveEye
}

private struct Countdown: View {
  let s: EveActivityAttributes.ContentState
  var body: some View {
    if let t = s.endsAt, t > Date().timeIntervalSince1970 {
      Text(timerInterval: Date.now...Date(timeIntervalSince1970: t), countsDown: true).monospacedDigit()
    } else {
      Image(systemName: symbol(s.kind))
    }
  }
}

struct EveLiveActivity: Widget {
  var body: some WidgetConfiguration {
    ActivityConfiguration(for: EveActivityAttributes.self) { ctx in
      // 锁屏
      let s = ctx.state
      HStack(spacing: 14) {
        EveEyes(face: s.kind == "confirm" ? "confirm" : s.face, size: 46)
        VStack(alignment: .leading, spacing: 3) {
          Text(s.title).font(.headline).foregroundStyle(.white).lineLimit(1)
          Text(s.detail).font(.subheadline).foregroundStyle(Color.eveSub).lineLimit(2)
        }
        Spacer(minLength: 4)
        Countdown(s: s).font(.title2.weight(.semibold)).foregroundStyle(tint(s))
      }
      .padding(16)
      .activityBackgroundTint(Color(red: 0.055, green: 0.055, blue: 0.063))
      .activitySystemActionForegroundColor(Color.eveEye)
      .widgetURL(URL(string: "eve://home"))
    } dynamicIsland: { ctx in
      let s = ctx.state
      return DynamicIsland {
        DynamicIslandExpandedRegion(.leading) {
          EveEyes(face: s.kind == "confirm" ? "confirm" : s.face, size: 44).padding(.leading, 4)
        }
        DynamicIslandExpandedRegion(.trailing) {
          Countdown(s: s).font(.title3.weight(.semibold)).foregroundStyle(tint(s)).padding(.trailing, 4)
        }
        DynamicIslandExpandedRegion(.center) {
          Text(s.title).font(.headline).lineLimit(1)
        }
        DynamicIslandExpandedRegion(.bottom) {
          Text(s.detail).font(.subheadline).foregroundStyle(Color.eveSub).lineLimit(2)
        }
      } compactLeading: {
        EveEyes(face: s.kind == "confirm" ? "confirm" : s.face, size: 22)
      } compactTrailing: {
        Countdown(s: s).font(.caption.weight(.semibold)).foregroundStyle(tint(s)).frame(maxWidth: 52)
      } minimal: {
        EveEyes(face: s.kind == "confirm" ? "confirm" : s.face, size: 20)
      }
      .widgetURL(URL(string: "eve://home"))
      .keylineTint(tint(s))
    }
  }
}
