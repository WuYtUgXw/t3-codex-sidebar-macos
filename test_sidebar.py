import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import install
import update as u


def account(*windows, age=0):
    return {'driver': 'codex', 'limits': {'checkedAt': 5000 - age, 'windows': windows}}


def window(kind, percent, **kw):
    return dict(kind=kind, remainingPercent=percent, **kw)


def rows(*accounts):
    return u.rows({'accounts': accounts}, 5000)


class Display(unittest.TestCase):
    def test_order_thresholds_and_zero(self):
        result = rows(account(window('weekly', 25), window('session', 0)))
        self.assertEqual([r[1] for r in result], ['0%', '25%'])
        css = u.theme(result)['css']
        for part in ['#dc6262 0 0%', '#d79839 0 25%', '88px 9px', '88px 31px']:
            self.assertIn(part, css)

    def test_first_supported_account_only(self):
        first = account(window('weekly', 40))
        other = account(window('session', 70))
        self.assertEqual(rows(dict(other, driver='other'), account(), first, other),
                         [('Codex 周剩余', '40%', 40)])

    def test_age_reset_and_missing(self):
        self.assertEqual(rows()[0][1], '—')
        self.assertEqual(rows(account(window('session', None)))[0][1], '—')
        self.assertTrue(rows(account(window('weekly', 80), age=1801))[0][0].startswith('上次'))
        self.assertEqual(rows(account(window('session', 20, resetsAt=5000)))[0][1:], ('待刷新', None))


class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.dest = home / '.t3/tools/codex-sidebar'
        self.plist = home / 'Library/LaunchAgents/local.t3.codex-sidebar.plist'
        self.live = home / '.t3/userdata/themes/codex-sidebar.json'
        self.live.parent.mkdir(parents=True)
        self.source = self.dest / self.live.name
        self.active = None
        self.running = False
        self.percent = 80
        self.sets = 0
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        for p in (patch.dict(os.environ), patch.object(install, 'DEST', self.dest),
                  patch.object(install, 'HOME', home),
                  patch.multiple(u, PLIST=self.plist, LIVE=self.live, T3=Path('/bin/sh'),
                                 cli=self.cli, current=self.current),
                  patch.object(subprocess, 'run', side_effect=self.launch)):
            p.start()
            self.addCleanup(p.stop)

    def current(self):
        return u.theme(rows(account(window('session', self.percent))))

    def cli(self, *args):
        if args == ('theme', 'show'):
            value = f'"{self.active}"' if self.active else 'not set'
            return f'Environment theme: {value}.\n'
        if args == ('theme', 'clear'):
            self.active = None
        elif args[:2] == ('theme', 'set'):
            self.sets += 1
            if args[2] == str(self.source):
                shutil.copyfile(self.source, self.live)
                self.active = 'codex-sidebar'
            else:
                self.active = args[2]
        else:
            self.fail(args)
        return ''

    def launch(self, args, **kwargs):
        self.assertEqual(args[0], '/bin/launchctl')
        if args[1] == 'print':
            return subprocess.CompletedProcess(args, int(not self.running))
        self.assertIn(args[1], ('bootstrap', 'bootout'))
        self.running = args[1] == 'bootstrap'
        return subprocess.CompletedProcess(args, 0)

    def installed(self):
        return patch.multiple(u, ROOT=self.dest, SOURCE=self.source)

    def test_install_refresh_and_restore(self):
        install.install()
        self.assertTrue(self.running)
        agent = plistlib.loads(self.plist.read_bytes())
        self.assertTrue(agent['RunAtLoad'])
        self.assertEqual(agent['StartInterval'], 60)
        self.assertEqual(agent['ProgramArguments'][-1], str(self.dest / 'update.py'))
        with self.installed():
            self.assertEqual(u.update(), 'unchanged')
            self.assertEqual(self.sets, 1)
            self.percent = 19
            self.assertEqual(u.update(), 'updated')
            self.assertEqual(u.read(self.live), self.current())
            self.assertEqual(self.sets, 2)
            u.restore()
        self.assertFalse(self.running)
        self.assertIsNone(self.active)
        self.assertFalse(self.plist.exists() or self.live.exists())
        self.assertEqual([p.name for p in self.dest.iterdir()], ['theme-before.txt'])
        install.install()
        self.assertTrue(self.running)

    def test_protect_existing_theme(self):
        self.active = 'ocean'
        with self.assertRaises(SystemExit):
            install.install()
        self.assertFalse(self.plist.exists())
        self.assertEqual(self.active, 'ocean')

    def test_respect_switch(self):
        install.install()
        self.active = 'ocean'
        self.percent = 9
        with self.installed():
            self.assertEqual(u.update(), 'inactive')
            u.restore()
        self.assertEqual(self.active, 'ocean')
        self.assertEqual(self.sets, 1)

    def test_respect_manual_edits(self):
        install.install()
        self.live.write_text('{}')
        with self.installed():
            self.assertEqual(u.update(), 'customized')
        self.assertEqual(self.live.read_text(), '{}')


if __name__ == '__main__':
    unittest.main()
