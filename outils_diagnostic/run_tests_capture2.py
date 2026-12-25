#!/usr/bin/env python
"""Run tests and capture output to file."""
import subprocess
import sys
import os
from datetime import datetime

odoo_path = r'C:\Program Files\ODOO 17.0.20261016'
python_exe = os.path.join(odoo_path, 'python', 'python.exe')
odoo_bin = os.path.join(odoo_path, 'server', 'odoo-bin')
conf = os.path.join(odoo_path, 'server', 'odoo.conf')

import tempfile
logfile = os.path.join(tempfile.gettempdir(), 'test_output.log')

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
]

print(f"[{datetime.now()}] Starting tests...")
print(f"Command: {' '.join(cmd)}")
print(f"Logging to: {logfile}")

try:
    with open(logfile, 'w', encoding='utf-8') as log:
        log.write(f"Test run started at {datetime.now()}\n")
        log.write(f"Command: {' '.join(cmd)}\n")
        log.write("=" * 80 + "\n\n")
        
        # Run with both stdout and stderr merged
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # Wait up to 120 seconds
        try:
            stdout, stderr = proc.communicate(timeout=120)
            returncode = proc.returncode
            print(f"[{datetime.now()}] Tests completed with return code: {returncode}")
            
            # Write everything to log
            log.write("STDOUT:\n")
            log.write(stdout)
            log.write("\n\nSTDERR:\n")
            log.write(stderr)
            
        except subprocess.TimeoutExpired:
            print(f"[{datetime.now()}] Tests timed out after 120s, terminating process...")
            proc.kill()
            stdout, stderr = proc.communicate()
            print(f"[{datetime.now()}] Process killed")
            
            log.write("TIMEOUT AFTER 120 SECONDS\n")
            log.write("STDOUT:\n")
            log.write(stdout if stdout else "(none)")
            log.write("\n\nSTDERR:\n")
            log.write(stderr if stderr else "(none)")
            
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)

# Now read and print last part of log
print("\n" + "=" * 80)
print("Last 150 lines of output:")
print("=" * 80)
try:
    with open(logfile, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()
        for line in lines[-150:]:
            print(line, end='')
except Exception as e:
    print(f"Could not read log: {e}")
