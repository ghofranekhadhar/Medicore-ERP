#!/usr/bin/env python3
"""Restaure odoo17_tp1_test depuis le dump odoo17_tp1.dump"""

import subprocess
import sys
import os
from pathlib import Path

DUMP_FILE = Path(r"F:\Projets ODOO+ERP\Odoo\backups\odoo17_tp1.dump")
DB_NAME_ORIG = "odoo17_tp1"
DB_NAME_TEST = "odoo17_tp1_test"
DB_USER = "odoo"
DB_HOST = "localhost"
DB_PORT = "5432"

if not DUMP_FILE.exists():
    print(f"[✗] Dump not found: {DUMP_FILE}")
    sys.exit(1)

print(f"[*] Restauration du dump...")
print(f"[*] Dump : {DUMP_FILE}")
print(f"[*] Database : {DB_NAME_TEST}")

try:
    env = os.environ.copy()
    if "PGPASSWORD" not in env:
        print("[!] Erreur : PGPASSWORD non défini")
        print("[i] Définir : set PGPASSWORD=<password>")
        sys.exit(1)
    
    # Étape 1 : Supprimer DB test si elle existe
    print(f"[*] Nettoyage {DB_NAME_TEST}...")
    subprocess.run(
        ["dropdb", "-h", DB_HOST, "-U", DB_USER, "-p", DB_PORT, "--if-exists", DB_NAME_TEST],
        env=env,
        stderr=subprocess.DEVNULL,
    )
    
    # Étape 2 : Créer DB vide
    print(f"[*] Création {DB_NAME_TEST}...")
    subprocess.run(
        ["createdb", "-h", DB_HOST, "-U", DB_USER, "-p", DB_PORT, DB_NAME_TEST],
        env=env,
        check=True,
    )
    
    # Étape 3 : Restaurer depuis dump
    print(f"[*] Restauration depuis dump...")
    with open(DUMP_FILE, "r") as f:
        subprocess.run(
            ["psql", "-h", DB_HOST, "-U", DB_USER, "-p", DB_PORT, "-d", DB_NAME_TEST],
            stdin=f,
            env=env,
            check=True,
        )
    
    print(f"[✓] Restauration réussie : {DB_NAME_TEST}")
    sys.exit(0)

except FileNotFoundError as e:
    print(f"[✗] Outil manquant : {e}")
    print("[i] Installer PostgreSQL client tools")
    sys.exit(1)

except subprocess.CalledProcessError as e:
    print(f"[✗] Erreur PostgreSQL : {e}")
    sys.exit(1)

except Exception as e:
    print(f"[✗] Erreur : {e}")
    sys.exit(1)
