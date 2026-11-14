#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""钉死主页档案入口的几条不变式。

背景：这个入口早期用「本机口令 + localStorage 存哈希」解锁，
任何人在自己浏览器连点 5 次就能自己设口令把按钮造出来，
与站长要求的「鉴定为站长后才显示」不是一回事。2026-11-14 改成
统一身份的 owner 判定。这里挡住它被改回去或被写死进静态 DOM。

用法：python3 scripts/check-archive-entry.py    # 违反任一条退出码 1
"""
import re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
html = (ROOT / 'index.html').read_text(encoding='utf-8')

bad = 0
def ok(m):  print('  ✓ ' + m)
def fail(m):
    global bad
    print('  ✗ ' + m, file=sys.stderr)
    bad += 1

# 切出 ENTRY-ARCHIVE 脚本块，避免误判页面里其它脚本
m = re.search(r'ENTRY-ARCHIVE：档案入口（默认隐藏[\s\S]*?\n\}\)\(\);', html)
block = m.group(0) if m else ''
if not block:
    fail('找不到 ENTRY-ARCHIVE 逻辑块')
else:
    ok('ENTRY-ARCHIVE 逻辑块存在')

# ① 静态 DOM 里不能有指向 Archive 的 <a>，也不能有写死的 btnArchive 节点。
#    ⚠ 不能简单取「第一个 <script> 之前」：head 里早就有脚本，
#      而入口槽位在页脚，那样会漏检。正确做法是把所有 script 与注释
#      整段摘掉，剩下的才是真正的静态标记。
static = re.sub(r'<script\b[\s\S]*?</script>', '', html, flags=re.I)
static = re.sub(r'<!--[\s\S]*?-->', '', static)
if re.search(r'<a[^>]+href=["\'][^"\']*Archive', static, re.I):
    fail('静态 HTML 里出现了指向 Archive 的链接（入口必须动态插入）')
else:
    ok('静态 DOM 里没有 Archive 链接')
if re.search(r'<[^>]+id=["\']btnArchive["\']', static, re.I):
    fail('btnArchive 被写死成静态节点')
else:
    ok('btnArchive 只由 JS 动态创建')

# ② 判定必须来自统一身份服务，且只认 owner
for pat, msg in [
    (r'window\.SiteIdentity', '使用统一身份服务 SiteIdentity'),
    (r'SI\.whoami\(true\)', '隐蔽触发会向服务端强制复核身份'),
    (r"role\s*===\s*'owner'", '只放行 role === owner'),
    (r'function hideEntry', '有退出时移除按钮的逻辑'),
    (r'\.onChange\(', '监听身份变化（登录/退出同步显隐）'),
    (r'slot\.appendChild\(a\)', '按钮确实动态插入 slot'),
]:
    if re.search(pat, block): ok(msg)
    else: fail('缺少：' + msg)

if re.search(r"role\s*===\s*'(admin|member)'", block):
    fail('放行范围被放宽到非站长角色')
else:
    ok('未放宽到 admin / member')

# ③ 旧的本机口令机制不许回来
for pat, msg in [
    (r'window\.prompt', '不再弹口令输入框'),
    (r'archive_gate_hash', '不再读写本机口令哈希'),
    (r'crypto\.subtle\.digest', '不再自造口令哈希存储'),
    (r'设置档案入口口令', '不再有首次设置口令流程'),
]:
    if re.search(pat, block): fail('旧口令机制残留：' + msg)
    else: ok('已移除：' + msg)

# ④ 必须在注释里写明第二道门（避免后来者把这层当成安全措施）
for kw in ['Archive 那边', 'acl_require', '第二道门']:
    if kw in block: ok('注释说明了真正的闸门在 Archive：' + kw)
    else: fail('注释缺少第二道门说明：' + kw)

if bad:
    print('\n%d 条不变式被破坏。改入口前先读 scripts/check-archive-entry.py 的开头说明。' % bad,
          file=sys.stderr)
    sys.exit(1)
print('\n✅ 档案入口不变式全部成立')
