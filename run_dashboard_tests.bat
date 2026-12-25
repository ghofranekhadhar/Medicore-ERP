@echo off
set ODOO=C:\Program Files\ODOO 17.0.20261016
set CONF=%ODOO%\server\odoo.conf
"%ODOO%\python\python.exe" "%ODOO%\server\odoo-bin" -c "%CONF%" -d odoo17_tp1_test -u sante --test-enable --stop-after-init --max-cron-threads=0 --no-http
