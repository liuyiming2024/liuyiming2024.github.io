#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主页公共层内联生成 / 校验（Q-Site-S-140 的延续）。

为什么仍然是内联而不是外链：
  github.io 在国内经常被干扰，外部样式表请求失败是常态。样式表一旦
  拿不到，页面就完全裸奔（白底、默认蓝链接、黑色实心三角）。
  内联之后样式随 HTML 一起来，不可能单独失败 —— 这条约束不因为
  "抽公共层"而改变。

抽出去的是【源】，不是【加载方式】：
  assets/style.css      基础样式（404.html 特制页不用它）
  assets/fx-plus.css    效果样式，与 Cloud / Code / Chat 同源
  assets/fx-plus.js     效果所需 DOM 注入，同上

用法（在本仓库根目录）：
  python3 scripts/inline-assets.py                 # 重新生成 7 个页面的内联块
  python3 scripts/inline-assets.py --check        # 只校验，不改文件；漂移则退出码 1
  python3 scripts/inline-assets.py --check-upstream
      # 额外比对 Cloud 仓库的 fx-plus 源，防止跨仓分叉（CI 用，需联网）

幂等：重复跑结果不变。改样式请改上面三个源文件后重跑本脚本。
"""
import os, re, sys, json, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = {
    'assets/style.css': None,
    'assets/fx-plus.css': None,
    'assets/fx-plus.js': None,
}
# 404.html 是特制的轻量跳转页，有自己的一套精简 CSS，不内联基础样式
NO_BASE_CSS = {'404.html'}
UPSTREAM = {
    'assets/fx-plus.css': ('https://raw.githubusercontent.com/liuyiming2024/Cloud/'
                           'main/css/fx-plus.css'),
    'assets/fx-plus.js': ('https://raw.githubusercontent.com/liuyiming2024/Cloud/'
                          'main/js/fx-plus.js'),
}
MARK_STYLE = ('/* __INLINED__ 由 assets/style.css 生成，勿手改；'
              '改样式请改源文件后重跑 scripts/inline-assets.py */')


def read(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def pages():
    out = []
    for dirpath, dirs, files in os.walk(ROOT):
        parts = dirpath.replace('\\', '/').split('/')
        if '.git' in parts or 'assets' in parts or 'scripts' in parts:
            continue
        for f in files:
            if f.endswith('.html'):
                out.append(os.path.relpath(os.path.join(dirpath, f), ROOT))
    return sorted(out)


def render(kind, content):
    c = content.strip('\n')
    if kind == 'style.css':
        return ('<!-- @inline assets/style.css -->\n<style>\n' + MARK_STYLE + '\n' + c +
                '\n</style>\n<!-- /@inline -->')
    if kind == 'fx-plus.css':
        return ('<!-- @inline assets/fx-plus.css -->\n<style>\n/* FX-PLUS-BEGIN */\n' + c +
                '\n/* FX-PLUS-END */\n</style>\n<!-- /@inline -->')
    return ('<!-- @inline assets/fx-plus.js -->\n<script>\n/* FX-PLUS-JS-BEGIN */\n' + c +
            '\n/* FX-PLUS-JS-END */\n</script>\n<!-- /@inline -->')


PAT = re.compile(r'<!-- @inline (\S+) -->([\s\S]*?)<!-- /@inline -->')


def rebuild(t):
    def sub(m):
        key = m.group(1)
        if key not in SOURCES:
            raise SystemExit('未知的内联源: ' + key)
        return render(key.rsplit('/', 1)[-1], SOURCES[key])
    return PAT.sub(sub, t)


def normalize_upstream(s):
    """Cloud 仓库里的 fx-plus.css 自带 BEGIN/END 标记，主页源文件不带。"""
    s = re.sub(r'/\*\s*FX-PLUS-(BEGIN|END)\s*\*/\s*', '', s)
    return s.strip()


def main():
    check = '--check' in sys.argv
    upstream = '--check-upstream' in sys.argv
    for k in SOURCES:
        SOURCES[k] = read(k)

    bad, n = 0, 0
    for p in pages():
        t = read(p)
        if '@inline assets/style.css' not in t and os.path.basename(p) not in NO_BASE_CSS:
            print('✗ %s 缺少基础样式内联块' % p)
            bad += 1
            continue
        t2 = rebuild(t)
        if t2 != t:
            if check:
                print('✗ %s 内联块与源文件不一致（跑一次本脚本即可修复）' % p)
                bad += 1
            else:
                with open(os.path.join(ROOT, p), 'w', encoding='utf-8') as f:
                    f.write(t2)
                print('  已更新 %s' % p)
                n += 1
        elif check:
            print('✓ %s' % p)
    if check:
        print('✅ 校验通过' if not bad else '✗ %d 处漂移' % bad)
        return 1 if bad else 0
    print('共处理 %d 个文件' % n)

    if upstream:
        for k, url in UPSTREAM.items():
            try:
                with urllib.request.urlopen(url, timeout=20) as r:
                    remote = r.read().decode('utf-8')
            except Exception as e:
                print('⚠ 取不到上游 %s：%s（跳过）' % (url, e))
                continue
            if normalize_upstream(remote) != SOURCES[k].strip():
                print('✗ %s 与 Cloud 上游不一致，请同步后再提交' % k)
                bad += 1
            else:
                print('✓ %s 与 Cloud 上游一致' % k)
        return 1 if bad else 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
