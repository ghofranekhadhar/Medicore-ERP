#!/usr/bin/env python3
"""Check how many centres have empty nom_affiche after migration using SQL"""

import sys
import os
os.environ['PGCLIENTENCODING'] = 'UTF8'

import psycopg2
import psycopg2.errors

try:
    # Connect to PostgreSQL with explicit encoding
    conn = psycopg2.connect(
        host='localhost',
        database='odoo17_tp1_test',
        user='odoo',
        password='odoo',
        client_encoding='utf-8'
    )
    cur = conn.cursor()
    
    # Count empty nom_affiche
    cur.execute("""
        SELECT COUNT(*) FROM sante_centre 
        WHERE nom_affiche IS NULL OR nom_affiche = ''
    """)
    empty_count = cur.fetchone()[0]
    
    # Count total
    cur.execute("SELECT COUNT(*) FROM sante_centre")
    total_count = cur.fetchone()[0]
    
    print(f"Total centres: {total_count}")
    print(f"Centres with empty nom_affiche: {empty_count}")
    print(f"Centres with non-empty nom_affiche: {total_count - empty_count}")
    
    conn.close()
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")

