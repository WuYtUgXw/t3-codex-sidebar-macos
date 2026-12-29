#!/usr/bin/python3
"""Install a private copy outside the checkout. Never replace an existing install."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

import update as sidebar

HOME = Path.home()
DEST = HOME / '.t3/tools/codex-sidebar'
PATH = f'{HOME}/.t3/bin:{HOME}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin'
DOMAIN = f'gui/{os.getuid()}'


def install():
    os.umask(0o077)
    os.environ['PATH'] = PATH
    if not os.access(sidebar.T3, os.X_OK):
        sys.exit('未找到可执行的 ~/.t3/bin/t3，请先安装 T3 Code CLI。')
    if any(p.exists() or p.is_symlink() for p in (sidebar.PLIST, sidebar.LIVE)):
        sys.exit('已有同名主题或定时任务，已停止安装。')
    if DEST.exists() and {p.name for p in DEST.iterdir()} - {'theme-before.txt'}:
        sys.exit('安装目录非空，请先检查旧版文件。')
    before = sidebar.cli('theme', 'show')
    if not before.startswith('Environment theme: not set.'):
        sys.exit('已有环境主题，已停止安装。请先确认原主题设置。')
    if subprocess.run(['/bin/launchctl', 'print', f'{DOMAIN}/{sidebar.LABEL}'],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        sys.exit('同名定时任务正在运行，已停止安装。')

    agent = plistlib.dumps(dict(
        Label=sidebar.LABEL, RunAtLoad=True, StartInterval=60,
        WorkingDirectory=str(DEST),
        ProgramArguments=['/usr/bin/python3', '-B', str(DEST / 'update.py')],
        EnvironmentVariables={'PATH': PATH, 'HOME': str(HOME)}))
    created = []
    source = DEST / sidebar.SOURCE.name
    published = False

    def save(path, content, executable=False):
        with path.open('xb') as f:
            created.append(path)
            f.write(content)
        if executable:
            path.chmod(0o700)

    DEST.mkdir(parents=True, exist_ok=True)
    sidebar.PLIST.parent.mkdir(parents=True, exist_ok=True)
    try:
        backup = DEST / 'theme-before.txt'
        if backup.exists():
            if backup.is_symlink() or not backup.read_text().startswith('Environment theme: not set.'):
                sys.exit('已有不同的主题备份，已停止安装。')
        else:
            save(backup, before.encode())
        for name in ('update.py', 'uninstall.command'):
            save(DEST / name, (sidebar.ROOT / name).read_bytes(), True)
        save(DEST / 'agent.plist', agent)
        save(source, json.dumps(sidebar.current(), ensure_ascii=False, indent=2).encode())
        if sidebar.cli('theme', 'show') != before or sidebar.LIVE.exists():
            sys.exit('安装期间主题发生变化，已停止安装。')
        save(sidebar.PLIST, agent)
        sidebar.cli('theme', 'set', str(source))
        published = True
        if not sidebar.selected() or sidebar.read(sidebar.LIVE) != sidebar.read(source):
            raise RuntimeError('T3 未能正确发布主题。')
        subprocess.run(['/bin/launchctl', 'bootstrap', DOMAIN, str(sidebar.PLIST)], check=True)
    except BaseException:
        if published or sidebar.LIVE.exists():
            print('请检查主题状态。如需还原，请运行', DEST / 'uninstall.command', file=sys.stderr)
        else:
            for path in reversed(created):
                path.unlink(missing_ok=True)
        raise
    print('已安装 Codex 额度条，每 60 秒刷新。卸载脚本位于', DEST / 'uninstall.command')


if __name__ == '__main__':
    install()
