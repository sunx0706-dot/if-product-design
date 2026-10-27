"""由 static-html/*.html 生成 design-source/*.dc.html（两者正文相同，只是外壳不同）。

用法：python3 tools/build_dc.py            # 全部页面
      python3 tools/build_dc.py P5-Faces   # 指定页面
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700'
         '&amp;family=JetBrains+Mono:wght@400;500&amp;display=swap">')
TAIL = '''</x-dc>
<script type="text/x-dc" data-dc-script data-props='{"$preview":{"width":1600,"height":900}}'>
class Component extends DCLogic {
renderVals() {
return {};
}
}
</script>
</body>
</html>
'''


def to_dc(html: str) -> str:
    title = re.search(r'<title>(.*?)</title>', html).group(1)
    body = re.search(r'<body>\n(.*)</body>', html, re.S).group(1)
    return (f'<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<title>{title}</title>\n'
            f'<script src="./support.js"></script>\n</head>\n<body>\n<x-dc>\n<helmet>\n{FONTS}\n'
            f'<style>body{{margin:0}}</style>\n</helmet>\n{body}{TAIL}')


def main(names):
    pages = names or sorted(p.stem for p in (ROOT / 'static-html').glob('P*.html'))
    for name in pages:
        src = (ROOT / 'static-html' / f'{name}.html').read_text(encoding='utf-8')
        (ROOT / 'design-source' / f'{name}.dc.html').write_text(to_dc(src), encoding='utf-8')
        print('built', name)


if __name__ == '__main__':
    main(sys.argv[1:])
