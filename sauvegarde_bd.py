#!/usr/bin/env python3
"""Sauvegarde la base odoo17_tp1 via psycopg2"""

import subprocess
import sys
import os
from datetime import datetime
from pathlib import Path

DB_NAME = "odoo17_tp1"
DB_USER = "odoo"
DB_HOST = "localhost"
DB_PORT = "5432"

timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
backup_dir = Path(r"F:\Projets ODOO+ERP\Odoo\backups")
backup_dir.mkdir(parents=True, exist_ok=True)
backup_file = backup_dir / f"{DB_NAME}_{timestamp}.sql"

print(f"[*] Sauvegarde {DB_NAME} en cours...")
print(f"[*] Destination : {backup_file}")

try:
    env = os.environ.copy()
    # Mot de passe lu depuis variable d'environnement PGPASSWORD
    # Ne pas le coder en dur !
    if "PGPASSWORD" not in env:
        print("[!] Erreur : PGPASSWORD non défini")
        print("[i] Définir : set PGPASSWORD=<password>")
        sys.exit(1)
    
    with open(backup_file, "w", encoding="utf-8") as f:
        subprocess.run(
            [
                "pg_dump",
                "-h", DB_HOST,
                "-U", DB_USER,
                "-p", DB_PORT,
                "-d", DB_NAME,
                "-F", "plain",
                "-v"
            ],
            stdout=f,
            stderr=subprocess.PIPE,
            env=env,
            check=True
        )
    
    size = backup_file.stat().st_size
    print(f"[✓] Sauvegarde réussie : {backup_file}")
    print(f"[✓] Taille : {size:,} bytes")
    sys.exit(0)
    
except FileNotFoundError:
    print("[✗] pg_dump non trouvé dans PATH")
    print("[i] Installer PostgreSQL client tools")
    sys.exit(1)

except subprocess.CalledProcessError as e:
    print(f"[✗] Erreur pg_dump : {e}")
    sys.exit(1)
    
except Exception as e:
    print(f"[✗] Erreur : {e}")
    sys.exit(1)
