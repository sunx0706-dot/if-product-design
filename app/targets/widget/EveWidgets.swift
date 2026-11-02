// 小组件扩展的入口：桌面 / 锁屏小组件 + 灵动岛
import SwiftUI
import WidgetKit

@main
struct EveWidgets: WidgetBundle {
  var body: some Widget {
    EveStatusWidget()
    EveLiveActivity()
  }
}
