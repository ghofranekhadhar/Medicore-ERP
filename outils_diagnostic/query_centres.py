#!/usr/bin/env python3
"""Query centres from odoo17_tp1_test database"""

import sys
import os

# Add Odoo to path
odoo_path = r"C:\Program Files\ODOO 17.0.20261016\server"
sys.path.insert(0, odoo_path)

os.chdir(odoo_path)

import odoo
from odoo.tools import config

# Configure
config.update_misc_params({"odoo_port": "8069"})

# Initialize
odoo.cli.server.setup_win_path()

# Start registry
registry = odoo.modules.registry.Registry.new('odoo17_tp1_test')

# Query
with registry.cursor() as cr:
    env = odoo.api.Environment(cr, 1, {})
    centres = env['sante.centre'].search([]).sorted(lambda r: r.nom)
    
    for centre in centres:
        nom_safe = centre.nom.replace('\t', ' ').replace('\n', ' ') if centre.nom else ""
        accessflow_safe = centre.accessflow_centre_id.replace('\t', ' ') if centre.accessflow_centre_id else ""
        print(f"{centre.id}\t{nom_safe}\t{accessflow_safe}")
