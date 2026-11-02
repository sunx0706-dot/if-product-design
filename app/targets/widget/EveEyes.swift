// 伊芙的眼睛（小组件、灵动岛里用）：和球上的表情同一套样子的简化版
import SwiftUI

struct EveEyes: View {
  var face: String
  var size: CGFloat = 40               // 整个眼睛区域的宽

  private var color: Color {
    switch face {
    case "confirm": return .eveAmber
    case "error": return .evePink
    case "mute": return .eveRed
    case "happy", "joy", "content", "excited", "love", "lol", "laugh", "thanks", "relieved", "yummy", "proud", "cute": return .eveWarm
    default: return .eveEye
    }
  }

  private enum Style { case open, smile, closed, wide }
  private var style: Style {
    switch face {
    case "happy", "joy", "content", "excited", "love", "lol", "laugh", "thanks", "relieved", "yummy", "cute", "proud": return .smile
    case "sleepy", "sleeping", "charged", "yawn": return .closed
    case "surprised", "wow", "scared", "exclaim": return .wide
    default: return .open
    }
  }

  var body: some View {
    let w = size * 0.32, gap = size * 0.18
    HStack(spacing: gap) {
      eye(w)
      eye(w)
    }
    .frame(width: size, height: size * 0.5)
  }

  @ViewBuilder private func eye(_ w: CGFloat) -> some View {
    switch style {
    case .open:
      RoundedRectangle(cornerRadius: w * 0.3).fill(color).frame(width: w, height: w * 0.85)
    case .wide:
      Circle().fill(color).frame(width: w * 1.05, height: w * 1.05)
    case .closed:
      Capsule().fill(color.opacity(0.8)).frame(width: w, height: max(2, w * 0.16))
    case .smile:
      SmileArc().stroke(color, style: StrokeStyle(lineWidth: max(2, w * 0.24), lineCap: .round)).frame(width: w, height: w * 0.5)
    }
  }
}

/// 开心的眼睛：∩ 形
struct SmileArc: Shape {
  func path(in r: CGRect) -> Path {
    var p = Path()
    p.move(to: CGPoint(x: r.minX, y: r.maxY))
    p.addQuadCurve(to: CGPoint(x: r.maxX, y: r.maxY), control: CGPoint(x: r.midX, y: r.minY - r.height * 0.6))
    return p
  }
}
