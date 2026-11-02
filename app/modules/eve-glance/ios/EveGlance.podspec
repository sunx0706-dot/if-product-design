Pod::Spec.new do |s|
  s.name           = 'EveGlance'
  s.version        = '0.1.0'
  s.summary        = '伊芙：桌面小组件的数据、灵动岛（实时活动）'
  s.author         = 'eve'
  s.homepage       = 'https://example.invalid/eve'
  s.license        = 'UNLICENSED'
  s.platforms      = { :ios => '15.1' }
  s.source         = { git: '' }
  s.static_framework = true
  s.dependency 'ExpoModulesCore'
  s.source_files = '**/*.swift'
end
