import os, subprocess, urllib.request, json, sys
PAT = os.environ['PAT']
INPUT = os.environ.get('INPUT_REPOS', '').strip()
def run(c, cwd=None):
    p = subprocess.run(c, cwd=cwd, capture_output=True, text=True, timeout=900)
    if p.returncode:
        print('  !', ' '.join(c)[:120], p.stderr[-400:])
    return p
import git_filter_repo
FIL = git_filter_repo.__file__
hd = {'Authorization': 'token ' + PAT, 'Accept': 'application/vnd.github+json',
      'User-Agent': 'yuanbao'}
u = 'https://api.github.com/user/repos?per_page=100&affiliation=owner'
with urllib.request.urlopen(urllib.request.Request(u, headers=hd), timeout=30) as x:
    all_repos = sorted(r['name'] for r in json.load(x) if not r['name'].startswith('to-delete-'))
repos = [s.strip() for s in INPUT.split(',') if s.strip()] if INPUT else all_repos
print('待改写仓数:', len(repos))
for n in repos:
    d = '/tmp/rw_' + n
    url = 'https://x-access-token:%s@github.com/liuyiming2024/%s.git' % (PAT, n)
    if run(['git', 'clone', '--mirror', '--quiet', url, d]).returncode:
        continue
    q = run(['git', 'log', '--all', '--format=%an', cwd=d])
    bad = [l for l in q.stdout.splitlines() if l.strip().upper() != 'AI']
    if not bad:
        print('  %-32s already AI, skip' % n)
        continue
    r = run([sys.executable, FIL, '--force',
             '--name-callback', "return b'AI'",
             '--email-callback', "return b'ai@users.noreply.github.com'"], cwd=d)
    if r.returncode:
        print('  %-32s FILTER FAIL' % n)
        continue
    run(['git', 'remote', 'add', 'origin', url], cwd=d)
    p = run(['git', 'push', 'origin', '--mirror', '--force'], cwd=d)
    print('  %-32s rewrite %d -> %s' % (n, len(set(bad)), 'OK' if p.returncode == 0 else 'FAIL'))
