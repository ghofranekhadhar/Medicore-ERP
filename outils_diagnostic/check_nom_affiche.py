#!/usr/bin/env python3
"""Check how many centres have empty nom_affiche after migration"""

import sys
sys.path.insert(0, r'C:\Program Files\ODOO 17.0.20261016\server')

import os
os.chdir(r'C:\Program Files\ODOO 17.0.20261016\server')

import odoo
from odoo.tools import config

# Configure
config.update_misc_params({})

# Initialize registry for odoo17_tp1_test
registry = odoo.modules.registry.Registry.new('odoo17_tp1_test')

# Query
with registry.cursor() as cr:
    env = odoo.api.Environment(cr, 1, {})
    
    # Count empty nom_affiche
    empty_count = env['sante.centre'].search_count([
        '|',
        ('nom_affiche', '=', None),
        ('nom_affiche', '=', '')
    ])
    
    total_count = env['sante.centre'].search_count([])
    
    print(f"Total centres: {total_count}")
    print(f"Centres with empty nom_affiche: {empty_count}")
    print(f"Centres with non-empty nom_affiche: {total_count - empty_count}")
