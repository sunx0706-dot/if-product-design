// 伊芙 App 这边：把「她现在怎么样」写进 App Group 给小组件读；开、改、关灵动岛（实时活动）。
// EveActivityAttributes 必须和小组件那边（targets/widget/EveShared.swift）一模一样（系统按类型名和字段对上）。
import ActivityKit
import ExpoModulesCore
import WidgetKit

@available(iOS 16.1, *)
struct EveActivityAttributes: ActivityAttributes {
  public struct ContentState: Codable, Hashable {
    var kind: String
    var title: String
    var detail: String
    var endsAt: Double?
    var face: String
  }
  var id: String
}

struct ActivityState: Record {
  @Field var kind: String = "timer"
  @Field var title: String = ""
  @Field var detail: String = ""
  @Field var endsAt: Double? = nil
  @Field var face: String = "calm"

  @available(iOS 16.1, *)
  var content: EveActivityAttributes.ContentState {
    EveActivityAttributes.ContentState(kind: kind, title: title, detail: detail, endsAt: endsAt, face: face)
  }
}

public class EveGlanceModule: Module {
  public func definition() -> ModuleDefinition {
    Name("EveGlance")

    // 小组件的数据：一段 JSON（见 app/src/glance.ts），写完叫小组件刷新
    Function("setGlance") { (json: String) in
      UserDefaults(suiteName: "group.ai.eve.app")?.set(json, forKey: "glance")
      WidgetCenter.shared.reloadAllTimelines()
    }

    Function("activitiesSupported") { () -> Bool in
      if #available(iOS 16.2, *) { return ActivityAuthorizationInfo().areActivitiesEnabled }
      return false
    }

    // 开一个（同一个 id 已经开着就改它）
    AsyncFunction("startActivity") { (id: String, state: ActivityState) in
      guard #available(iOS 16.2, *) else { return }
      let content = ActivityContent(state: state.content, staleDate: state.endsAt.map { Date(timeIntervalSince1970: $0 + 60) })
      if let a = Activity<EveActivityAttributes>.activities.first(where: { $0.attributes.id == id }) {
        await a.update(content)
        return
      }
      _ = try? Activity.request(attributes: EveActivityAttributes(id: id), content: content, pushType: nil)
    }

    AsyncFunction("endActivity") { (id: String) in
      guard #available(iOS 16.2, *) else { return }
      for a in Activity<EveActivityAttributes>.activities where a.attributes.id == id {
        await a.end(nil, dismissalPolicy: .immediate)
      }
    }

    // 还开着的那些 id（App 用它对照：大脑那边已经没有的就关掉）
    Function("activeIds") { () -> [String] in
      if #available(iOS 16.2, *) { return Activity<EveActivityAttributes>.activities.map { $0.attributes.id } }
      return []
    }
  }
}
