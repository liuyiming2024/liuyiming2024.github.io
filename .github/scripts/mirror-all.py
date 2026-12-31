#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mirror-all.py —— 全库 Gitee 镜像总控（放在 liuyiming2024.github.io 总库）

  1. 用 MIRROR_PAT 枚举账号下所有仓库（以后新建的自动包含，不用改文件）
  2. 逐个裸克隆（含全部分支、标签与完整历史）
  3. 统一改写提交署名：AI <ai@users.noreply.github.com>
  4. 确保 Gitee 侧同名仓库存在（不存在则自动创建，私有性与源仓一致）
  5. --mirror --force 推送

为什么不再用各仓自己的 sync-to-gitee.yml：
  以前 7 个仓各存一份逐字节相同的脚本，每个仓都要配 GITEE_TOKEN，
  新仓库还得再复制一份 —— 后期必改。总库定时遍历一次即可。

改写为什么是确定性的：
  git-filter-repo 用固定 callback 把所有 name/email 换成固定值；
  同一份源历史每次得到同一组 SHA，源新增提交不影响已有 SHA，
  所以 --mirror --force 是稳定的增量，不会每次把整库重推。
  GitHub 侧历史不动，历史署名照旧可查。

环境变量：
  MIRROR_PAT      能读账号下所有仓库的 GitHub PAT（必需）
  GITEE_TOKEN     Gitee 访问令牌（必需）
  GITEE_USERNAME  Gitee 用户名，反查失败时兜底
  EXCLUDE         逗号分隔的排除通配，默认 to-delete-*
  ONLY_REPOS      逗号分隔，调试时只跑这几个仓
  GITHUB_STEP_SUMMARY  由 Actions 注入，写汇总表
"""
import base64
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

PAT = os.environ.get('MIRROR_PAT', '')
GT = os.environ.get('GITEE_TOKEN', '')
GU = os.environ.get('GITEE_USERNAME', '')
EXCLUDE = [x.strip() for x in os.environ.get('EXCLUDE', 'to-delete-*').split(',') if x.strip()]
ONLY = [x.strip() for x in os.environ.get('ONLY_REPOS', '').split(',') if x.strip()]
AI_NAME, AI_EMAIL = b'AI', b'ai@users.noreply.github.com'

if not PAT or not GT:
    print('::error::缺 MIRROR_PAT 或 GITEE_TOKEN')
    sys.exit(1)


def run(cmd, cwd=None, timeout=1800):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=timeout)
    out = (p.stdout or '').replace(PAT, '***').replace(GT, '***')
    if len(out) > 4000:
        out = '...(前略)...\n' + out[-4000:]
    print(out)
    if p.returncode != 0:
        raise RuntimeError('命令失败(%d): %s\n%s' %
                           (p.returncode, ' '.join(cmd[:3]), out[-1200:]))


def gh_api(path):
    req = urllib.request.Request('https://api.github.com' + path, headers={
        'Authorization': 'Bearer ' + PAT,
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'mirror-all'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def gitee_api(path, method='GET', data=None):
    url = 'https://gitee.com/api/v5/' + path
    body = None
    if data is not None:
        d = dict(data)
        d['access_token'] = GT
        body = json.dumps(d).encode()
    else:
        url += ('&' if '?' in url else '?') + 'access_token=' + urllib.parse.quote(GT)
    req = urllib.request.Request(url, data=body, method=method, headers={
        'Content-Type': 'application/json', 'User-Agent': 'mirror-all'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.status, r.read().decode(errors='replace')


def list_repos():
    out, page = [], 1
    while True:
        rs = gh_api('/user/repos?per_page=100&page=%d&affiliation=owner' % page)
        out += rs
        if len(rs) < 100:
            break
        page += 1
    return out


def gitee_login():
    try:
        st, txt = gitee_api('user')
        if st == 200:
            login = json.loads(txt).get('login')
            if login:
                return login
    except Exception as e:
        print('反查 Gitee 用户名失败：%s' % str(e)[:150])
    if not GU:
        raise RuntimeError('Gitee 用户名解析失败，且无 GITEE_USERNAME 兜底')
    print('回退到 GITEE_USERNAME: %s' % GU)
    return GU


def ensure_repo(name, private, login):
    try:
        st, _ = gitee_api('repos/%s/%s' %
                          (urllib.parse.quote(login), urllib.parse.quote(name)))
        if st == 200:
            return
    except urllib.error.HTTPError as e:
        if e.code not in (404, 403):
            print('仓库查询异常 %d，继续尝试创建' % e.code)
    st, txt = gitee_api('user/repos', 'POST', {
        'name': name, 'private': bool(private), 'auto_init': False,
        'description': 'mirror of liuyiming2024/%s' % name})
    print('创建 Gitee 仓库 %s -> HTTP %d %s' % (name, st, txt[:200]))


def main():
    repos = list_repos()
    login = gitee_login()
    targets = [r for r in repos
               if not any(fnmatch.fnmatch(r['name'], p) for p in EXCLUDE)]
    if ONLY:
        targets = [r for r in targets if r['name'] in ONLY]
    print('检出 %d 个仓，排除 %d 个，待镜像 %d 个；Gitee 目标账号 %s' %
          (len(repos), len(repos) - len(targets), len(targets), login))

    work = tempfile.mkdtemp(prefix='mirror-all-')
    results = []
    try:
        for r in sorted(targets, key=lambda x: x['name']):
            n = r['name']
            print('\n===== %s (private=%s, size=%s KB) =====' % (n, r['private'], r['size']))
            bare = os.path.join(work, n + '.git')
            try:
                run(['git', 'clone', '--bare',
                     'https://x-access-token:%s@github.com/%s.git' % (PAT, r['full_name']),
                     bare])
                run(['git', 'filter-repo', '--force',
                     '--name-callback', 'return %r' % AI_NAME,
                     '--email-callback', 'return %r' % AI_EMAIL], cwd=bare)
                ensure_repo(n, r['private'], login)
                run(['git', 'remote', 'add', 'gitee',
                     'https://%s:%s@gitee.com/%s/%s.git' % (login, GT, login, n)], cwd=bare)
                run(['git', 'push', 'gitee', '--mirror', '--force'], cwd=bare)
                results.append((n, 'ok', ''))
                print('✅ %s 完成' % n)
            except Exception as e:
                msg = str(e).replace(PAT, '***').replace(GT, '***')
                results.append((n, 'fail', msg[-400:]))
                print('::error::%s 失败：%s' % (n, msg[-400:]))
            finally:
                shutil.rmtree(bare, ignore_errors=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    ok = sum(1 for _, s, _ in results if s == 'ok')
    bad = [(n, m) for n, s, m in results if s != 'ok']
    print('\n汇总：成功 %d / %d' % (ok, len(results)))
    for n, m in bad:
        print('  ❌ %s: %s' % (n, m[:200]))
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as f:
            f.write('## 全库 Gitee 镜像（署名统一为 AI）\n\n')
            f.write('成功 %d / %d，目标账号 `%s`\n\n' % (ok, len(results), login))
            f.write('| 仓库 | 结果 |\n|---|---|\n')
            for n, s, m in results:
                f.write('| %s | %s |\n' % (n, '✅' if s == 'ok' else '❌ ' + m[:80].replace('|', ' ')))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
