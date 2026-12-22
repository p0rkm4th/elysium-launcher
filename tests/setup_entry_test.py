from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SetupEntry(unittest.TestCase):
    def test_windows_zip_entry_uses_same_bootstrap_and_keeps_errors_visible(self):
        cmd = (ROOT/'Setup-Elysium-Windows.cmd').read_text()
        readme = (ROOT/'README.md').read_text(encoding='utf-8')
        command = re.search(r'^powershell\.exe .*? -Command "(.*)"$',cmd,re.M).group(1)
        original = readme.split('```powershell\n',1)[1].split('\n```',1)[0]
        self.assertTrue(command.startswith(original.split('; $t=Join-Path $env:TEMP',1)[0]))
        self.assertIn("Join-Path $env:ELYSIUM_SETUP_DIR 'install-public.py'",command)
        self.assertIn('if not exist "%~dp0install-public.py"',cmd)
        self.assertIn('if errorlevel 1',cmd)
        self.assertIn('pause',cmd)
        self.assertNotIn('ExecutionPolicy',cmd)
        self.assertLess(len(command),7900)
        ps=shutil.which('pwsh') or shutil.which('powershell')
        if ps:
            # Parse only; never run package installation in test/CI.
            import os
            env=dict(os.environ,ELYSIUM_TEST_SCRIPT=command)
            subprocess.run([ps,'-NoProfile','-Command',"$t=$null;$e=$null;[System.Management.Automation.Language.Parser]::ParseInput($env:ELYSIUM_TEST_SCRIPT,[ref]$t,[ref]$e)|Out-Null;if($e.Count){$e|Out-String|Write-Error;exit 1}"],env=env,check=True)

    def test_linux_zip_entry_is_valid_and_calls_local_setup(self):
        entry=ROOT/'Setup-Elysium-Linux.sh'
        code=entry.read_text()
        self.assertIn('exec python3 "$here/install-public.py" "$@"',code)
        self.assertIn('if [ ! -f "$here/install-public.py" ]',code)
        bash=shutil.which('bash')
        if bash:
            subprocess.run([bash,'-n',str(entry)],check=True)

if __name__=='__main__': unittest.main()
