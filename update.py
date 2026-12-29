#!/usr/bin/python3
import datetime as dt
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
T3 = Path.home() / '.t3/bin/t3'
NAME = 'codex-sidebar'
SOURCE = ROOT / (NAME + '.json')
LIVE = Path.home() / '.t3/userdata/themes' / SOURCE.name
LABEL = 'local.t3.codex-sidebar'
PLIST = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
FOOTER = '[data-slot="sidebar-inner"] [data-slot="sidebar-footer"]'
STYLE = '''FOOTER {position:relative;--q-track:color-mix(in srgb,var(--sidebar-foreground,currentColor) 12%,transparent);--q-good:light-dark(#168871,#50bea4)}
.dark FOOTER {--q-good:#50bea4}
FOOTER::before,FOOTER::after {display:block;flex:none;pointer-events:none;white-space:pre;font-size:12px;font-weight:500;line-height:22px;font-variant-numeric:tabular-nums;letter-spacing:normal;text-transform:none;color:var(--sidebar-foreground,currentColor)}
FOOTER::before {content:"TITLE";margin:0 6px;opacity:.88;text-align:left;background:LAYERS}
FOOTER::after {content:"VALUE";position:absolute;right:calc(var(--sidebar-content-inset,.5rem) + 6px);top:.25rem;text-align:right;font-weight:600}'''.replace('FOOTER', FOOTER)


def cli(*args):
    return subprocess.run([str(T3), *args], cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding='utf-8', check=True,
                          timeout=12).stdout


def timestamp(value):
    try:
        if type(value) in (int, float) and math.isfinite(value):
            return value / 1000 if value > 1e11 else value
        return dt.datetime.fromisoformat(str(value).replace('Z', '+00:00')).timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def rows(data, now):
    # Use one account, in T3 order. Never borrow a missing window from another.
    for acct in data.get('accounts') or []:
        if acct.get('driver') != 'codex':
            continue
        limits = acct.get('limits') or {}
        windows = {w.get('kind'): w for w in limits.get('windows') or []}
        result = []
        for kind, title in [('session', '5h剩余'), ('weekly', '周剩余')]:
            if kind not in windows:
                continue
            w = windows[kind]
            checked = timestamp(w.get('checkedAt') or limits.get('checkedAt') or acct.get('checkedAt'))
            reset = timestamp(w.get('resetsAt'))
            p = w.get('remainingPercent')
            if type(p) not in (int, float) or not 0 <= p <= 100:
                p = None
            else:
                p = int(p + 0.5)
            if reset is not None and now >= reset:
                p, value = None, '待刷新'
            else:
                value = '—' if p is None else f'{p}%'
            stale = p is not None and (checked is None or now - checked > 1800)
            result.append((('上次 ' if stale else 'Codex ') + title, value, p))
        if result:
            return result
    return [('Codex 剩余', '—', None)]


def theme(items):
    layers = []
    for i, (_, _, p) in enumerate(items):
        color = 'var(--q-good)' if p is None or p > 25 else '#dc6262' if p <= 10 else '#d79839'
        pct = p or 0
        layers.append(f'linear-gradient(to right,{color} 0 {pct}%,var(--q-track) {pct}% 100%) '
                      f'88px {9+22*i}px/calc(100% - 133px) 4px no-repeat')
    titles, values, _ = zip(*items)
    css = STYLE.replace('TITLE', r'\A '.join(titles)).replace('VALUE', r'\A '.join(values))
    return dict(version=1, name='T3 · Codex 额度', appearance='dark',
                colors={'terminalCursor': '#b4cbff'},
                variants={'light': {'terminalCursor': '#26384e'}},
                css=css.replace('LAYERS', ','.join(layers)))


def current():
    try:
        data = json.loads(cli('usage', 'limits'))
        return theme(rows(data, time.time()))
    except (ValueError, TypeError, AttributeError, OSError, subprocess.SubprocessError):
        return theme(rows({}, time.time()))


def write(obj):
    with tempfile.NamedTemporaryFile(dir=ROOT, mode='w', encoding='utf-8', delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')
    os.replace(f.name, SOURCE)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def selected():
    return 'Environment theme: "codex-sidebar".' in cli('theme', 'show').splitlines()


def update():
    if not selected():
        return 'inactive'
    before = read(SOURCE)
    if read(LIVE) != before:
        return 'customized'
    after = current()
    if before == after:
        return 'unchanged'
    if not selected() or read(LIVE) != before:
        return 'skipped'
    write(after)
    try:
        cli('theme', 'set', str(SOURCE))
    except (OSError, subprocess.SubprocessError):
        if read(LIVE) == before:
            write(before)
        raise
    if read(LIVE) != after:
        raise RuntimeError('Publication mismatch')
    return 'updated'


def restore():
    if not (ROOT / 'theme-before.txt').read_text().startswith('Environment theme: not set.'):
        sys.exit('Cannot verify the original theme state.')
    if PLIST.exists() and PLIST.read_bytes() != (ROOT / 'agent.plist').read_bytes():
        sys.exit('LaunchAgent was modified. Files preserved.')
    target = f'gui/{os.getuid()}/{LABEL}'
    def launch(*args):
        return subprocess.run(['/bin/launchctl', *args, target], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode
    if launch('print') == 0 and launch('bootout') != 0:
        sys.exit('Could not unload LaunchAgent.')
    if PLIST.exists():
        PLIST.unlink()
    if LIVE.exists() and read(LIVE) != read(SOURCE):
        sys.exit('Agent removed. Edited theme preserved.')
    if selected():
        # clear alone leaves the active client on its last theme.
        cli('theme', 'set', 't3-code')
        cli('theme', 'clear')
        if not cli('theme', 'show').startswith('Environment theme: not set.'):
            sys.exit('Check theme state before removing local files.')
    if LIVE.exists() and read(LIVE) == read(SOURCE):
        LIVE.unlink()
    for filename in ('agent.plist', 'codex-sidebar.json', 'update.py', 'uninstall.command', '.lock'):
        (ROOT / filename).unlink(missing_ok=True)
    print('已卸载。原主题记录保存在', ROOT / 'theme-before.txt')


def main():
    os.umask(0o077)
    with (ROOT / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if sys.argv[1:] == ['--prepare']:
            if SOURCE.exists() or LIVE.exists() or not cli('theme','show').startswith('Environment theme: not set.'):
                sys.exit('Theme changed before installation')
            write(current())
        elif sys.argv[1:] == ['--restore']:
            restore()
        elif not sys.argv[1:]:
            print(update())
        else:
            sys.exit(2)


if __name__ == '__main__':
    main()
