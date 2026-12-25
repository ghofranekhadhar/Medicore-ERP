#!/usr/bin/env python3
"""Run dashboard tests and capture output."""
import subprocess
import sys

odoo_path = r'C:\Program Files\ODOO 17.0.20261016'
python_exe = fr'{odoo_path}\python\python.exe'
odoo_bin = fr'{odoo_path}\server\odoo-bin'
conf = fr'{odoo_path}\server\odoo.conf'

cmd = [
    python_exe,
    odoo_bin,
    '-c', conf,
    '-d', 'odoo17_tp1_test',
    '-u', 'sante',
    '--test-enable',
    '--stop-after-init',
    '--max-cron-threads=0',
    '--no-http',
    '--log-level=INFO',
]

print("Running tests...")
print(f"Command: {' '.join(cmd)}")
print("-" * 80)

result = subprocess.run(cmd, capture_output=False, text=True)
sys.exit(result.returncode)
