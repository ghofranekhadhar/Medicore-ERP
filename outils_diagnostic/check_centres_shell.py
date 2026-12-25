#!/usr/bin/env python3
"""Check centres nom_affiche count using Odoo shell"""

import os
os.environ['PYTHONIOENCODING'] = 'utf-8'

# This will be called by Odoo shell
def shell(cr, uid, context):
    """Check empty nom_affiche count"""
    from odoo import api
    env = api.Environment(cr, uid, context)
    
    # Count empty nom_affiche
    empty = env['sante.centre'].search_count([
        '|',
        ('nom_affiche', '=', None),
        ('nom_affiche', '=', '')
    ])
    
    total = env['sante.centre'].search_count([])
    
    print(f"Total centres: {total}")
    print(f"Empty nom_affiche: {empty}")
    print(f"Non-empty nom_affiche: {total - empty}")
