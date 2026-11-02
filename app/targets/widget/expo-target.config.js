// iPhone 桌面 / 锁屏小组件 + 灵动岛（实时活动）。Swift 写在这个文件夹里，npx expo prebuild 时由 @bacons/apple-targets 接进 Xcode 工程。
/** @type {import('@bacons/apple-targets/app.plugin').ConfigFunction} */
module.exports = (config) => ({
  type: 'widget',
  name: 'EveWidget',
  displayName: '伊芙',
  deploymentTarget: '17.0',
  frameworks: ['SwiftUI', 'WidgetKit', 'ActivityKit'],
  colors: {
    $accent: '#56DEFF',
    $widgetBackground: '#0E0E10',
  },
  entitlements: {
    // 和 App 共用一个 App Group：App 把「她现在怎么样」写进去，小组件读出来
    'com.apple.security.application-groups': config.ios.entitlements['com.apple.security.application-groups'],
  },
});
