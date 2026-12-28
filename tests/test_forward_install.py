import sys
import shutil
import tempfile
import subprocess
from pathlib import Path
from unittest import TestCase
from lab import install


class Installer(TestCase):
    def test_integrity(self):
        self.assertEqual(set(install.PINS),{'run.py','feed.py','study.py','crosscheck.py'})
        for n in install.PINS:
            raw=(Path(install.__file__).parent/n).read_bytes()
            self.assertEqual(install.checked(n,raw),raw)
            with self.assertRaises(RuntimeError):
                install.checked(n,raw+b' ')

    def test_sandbox(self):
        self.assertEqual(len(install.units()),6)
        for m in install.MODES:
            service=install.service(m)
            for setting in ('MemoryMax=48M','MemorySwapMax=0','TasksMax=4',
                            'CPUQuota=5%', 'DynamicUser=yes','ProtectSystem=strict'):
                self.assertIn(setting,service)
            self.assertEqual('PrivateNetwork=yes' in service,m in ('offline-check','report'))
        with self.assertRaises(RuntimeError):install.service('arbitrary')

    def test_linux_verify(self):
        if not sys.platform.startswith('linux') or not shutil.which('systemd-analyze'):
            self.skipTest('systemd-analyze unavailable')
        with tempfile.TemporaryDirectory() as d:
            paths=[]
            for name,content in install.units().items():
                p=Path(d)/name
                p.write_text(content)
                paths.append(str(p))
            subprocess.run(['systemd-analyze','verify','--man=no',*paths],check=True,timeout=30)
