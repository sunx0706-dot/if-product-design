// App 和小组件共用的东西：App Group 里的「她现在怎么样」、实时活动的数据格式、颜色。
// 实时活动的数据格式（EveActivityAttributes）在 App 那边（modules/eve-glance/ios/EveGlanceModule.swift）有一份一模一样的，改一边要改另一边。
import ActivityKit
import Foundation
import SwiftUI

let eveAppGroup = "group.ai.eve.app"

extension Color {
  static let eveEye = Color(red: 0x56 / 255, green: 0xDE / 255, blue: 0xFF / 255)
  static let eveAmber = Color(red: 0xFF / 255, green: 0xB5 / 255, blue: 0x47 / 255)
  static let evePink = Color(red: 0xFF / 255, green: 0x6B / 255, blue: 0x8A / 255)
  static let eveRed = Color(red: 0xFF / 255, green: 0x45 / 255, blue: 0x45 / 255)
  static let eveWarm = Color(red: 0xFF / 255, green: 0xB3 / 255, blue: 0x8A / 255)
  static let eveSub = Color(white: 0.62)
}

/// App 写进 App Group 的一份 JSON（键 "glance"），见 app/src/glance.ts
struct EveGlance: Codable {
  var face: String = "calm"
  var title: String = "打开伊芙 App 连接"
  var sub: String = ""
  var pending: Int = 0
  var balance: String = ""
  var pendant: String = ""
  var timerLabel: String? = nil
  var timerEnd: Double? = nil
  var updated: Double = 0

  static func load() -> EveGlance {
    guard let s = UserDefaults(suiteName: eveAppGroup)?.string(forKey: "glance"),
          let d = s.data(using: .utf8),
          let g = try? JSONDecoder().decode(EveGlance.self, from: d) else { return EveGlance() }
    return g
  }

  var timerEndDate: Date? {
    guard let t = timerEnd, t > Date().timeIntervalSince1970 else { return nil }
    return Date(timeIntervalSince1970: t)
  }
}

/// 实时活动（灵动岛、锁屏）：等你确认、计时、导航、放歌
struct EveActivityAttributes: ActivityAttributes {
  public struct ContentState: Codable, Hashable {
    var kind: String          // confirm / timer / nav / music
    var title: String
    var detail: String
    var endsAt: Double?       // 计时到什么时候（秒，1970 起）
    var face: String
  }
  var id: String
}
