#!/usr/bin/env python3
"""Lance les tests du module sante via XML-RPC Odoo"""

import xmlrpc.client
import sys
import time

ODOO_URL = "http://localhost:8069"
DB_NAME = "odoo17_tp1"
LOGIN = "admin"
PASSWORD = "admin"  # Lire depuis variable d'environnement en production

print(f"[*] Connexion à {ODOO_URL} sur base {DB_NAME}...")

try:
    common = xmlrpc.client.ServerProxy(f'{ODOO_URL}/xmlrpc/2/common')
    uid = common.authenticate(DB_NAME, LOGIN, PASSWORD, {})
    
    if not uid:
        print(f"[✗] Authentification échouée : {LOGIN}")
        sys.exit(1)
    
    print(f"[✓] Connecté (uid={uid})")
    
    # Lancer les tests
    models = xmlrpc.client.ServerProxy(f'{ODOO_URL}/xmlrpc/2/object')
    
    print(f"\n[*] Lancement des tests du module sante...")
    print(f"[*] Test suite : test_rendezvous_timestamps")
    
    # Les tests doivent être exécutés via des commandes Odoo
    # On peut juste vérifier que le modèle a les bons champs
    
    rdv_model = models.execute_kw(DB_NAME, uid, PASSWORD, 'sante.rendezvous', 'fields_get', [])
    
    required_fields = ['heure_arrivee', 'heure_prise_charge', 'temps_attente', 'event_id']
    
    print(f"\n[*] Vérification champs Rendezvous...")
    for field_name in required_fields:
        if field_name in rdv_model:
            field_info = rdv_model[field_name]
            print(f"  ✓ {field_name:20} : {field_info.get('string', 'N/A')}")
        else:
            print(f"  ✗ {field_name:20} : MANQUANT")
    
    print(f"\n[*] Pour lancer les vrais tests, utiliser :")
    print(f"    odoo-bin -d {DB_NAME} -t sante --test-enable --test-tags test_rendezvous_timestamps")
    
except Exception as e:
    print(f"[✗] Erreur : {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
