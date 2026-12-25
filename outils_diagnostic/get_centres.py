#!/usr/bin/env python3
import os
import sys
os.environ['PYTHONIOENCODING'] = 'utf-8'

import odoo
from odoo.cli import main

# Script pour extraire les centres
sys.argv = ['odoo-bin', '-d', 'odoo17_tp1_test', '--no-http']

odoo.tools.config.parse_config(['-d', 'odoo17_tp1_test', '--no-http', '--stop-after-init'])
registry = odoo.modules.registry.Registry.new('odoo17_tp1_test')

with registry.cursor() as cr:
    env = odoo.api.Environment(cr, 1, {})
    centres = env['sante.centre'].search([]).sorted('nom')
    for centre in centres:
        print(f"{centre.id}|{centre.nom}|{centre.accessflow_centre_id}")

