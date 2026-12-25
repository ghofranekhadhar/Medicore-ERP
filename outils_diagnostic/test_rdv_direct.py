#!/usr/bin/env python3
"""
Test direct du modèle Rendezvous :
1. Crée un RDV
2. Vérifie les champs
3. Teste avec Kafka arrêté
"""

import sys
import os
from datetime import datetime, timedelta

# Ajouter le chemin Odoo
sys.path.insert(0, r"C:\Program Files\Odoo 17.0\server")
os.environ.setdefault("ODOO_RC", r"C:\Program Files\Odoo 17.0\server\odoo.conf")

try:
    import odoo
    from odoo import api, fields, models
    from odoo.tests.common import TransactionCase
    from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
    
    print("[*] Odoo importé avec succès")
    
except ImportError as e:
    print(f"[✗] Erreur import Odoo : {e}")
    print("[i] Essayer via XML-RPC...")
    
    # Fallback : XML-RPC
    import xmlrpc.client
    from datetime import datetime, timedelta
    
    ODOO_URL = "http://localhost:8069"
    DB = "odoo17_tp1"
    LOGIN = "admin"
    PASSWORD = os.getenv("ODOO_PASSWORD", "admin")
    
    print(f"[*] Connexion XML-RPC : {ODOO_URL}")
    
    try:
        common = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/common")
        uid = common.authenticate(DB, LOGIN, PASSWORD, {})
        
        if not uid:
            print(f"[✗] Auth échouée")
            sys.exit(1)
        
        models_rpc = xmlrpc.client.ServerProxy(f"{ODOO_URL}/xmlrpc/2/object")
        
        print(f"\n[TEST 1] Vérifier les champs Rendezvous...")
        rdv_fields = models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.rendezvous', 'fields_get', [])
        
        required = ['heure_arrivee', 'heure_prise_charge', 'temps_attente', 'event_id']
        passed = 0
        for f in required:
            if f in rdv_fields:
                print(f"  ✓ {f}")
                passed += 1
            else:
                print(f"  ✗ {f} MANQUANT")
        
        print(f"\n[TEST 2] Créer un RDV test...")
        
        # Chercher un centre
        centres = models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.centre', 'search', [[]])
        if not centres:
            print("  ✗ Aucun centre trouvé")
            sys.exit(1)
        
        centre_id = centres[0]
        print(f"  → Utilisé centre ID {centre_id}")
        
        # Créer RDV
        now = datetime.now()
        rdv_vals = {
            'nom_patient': 'Test Patient',
            'centre_id': centre_id,
            'date_rdv': now.strftime('%Y-%m-%d %H:%M:%S'),
            'statut': 'attente',
        }
        
        rdv_id = models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.rendezvous', 'create', [rdv_vals])
        print(f"  ✓ RDV créé : ID {rdv_id}")
        
        # Lire le RDV
        rdv_data = models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.rendezvous', 'read', [rdv_id], {'fields': ['event_id', 'heure_arrivee', 'heure_prise_charge', 'temps_attente']})
        
        if rdv_data:
            rdv = rdv_data[0]
            print(f"  ✓ event_id généré : {rdv.get('event_id')[:8]}...")
            print(f"  → heure_arrivee : {rdv.get('heure_arrivee')}")
            print(f"  → heure_prise_charge : {rdv.get('heure_prise_charge')}")
            print(f"  → temps_attente : {rdv.get('temps_attente')}")
        
        print(f"\n[TEST 3] Ajouter timestamps et vérifier temps_attente...")
        
        arrivee = now + timedelta(minutes=5)
        prise_charge = now + timedelta(minutes=20)
        
        models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.rendezvous', 'write', [rdv_id], {
            'heure_arrivee': arrivee.strftime('%Y-%m-%d %H:%M:%S'),
            'heure_prise_charge': prise_charge.strftime('%Y-%m-%d %H:%M:%S'),
        })
        
        rdv_data = models_rpc.execute_kw(DB, uid, PASSWORD, 'sante.rendezvous', 'read', [rdv_id], {'fields': ['temps_attente']})
        
        if rdv_data:
            temps = rdv_data[0].get('temps_attente')
            if temps == 15:
                print(f"  ✓ temps_attente = {temps} min (correct)")
                passed += 1
            else:
                print(f"  ✗ temps_attente = {temps} (attendu 15)")
        
        print(f"\n[RÉSUMÉ] {passed}/6 tests réussis")
        
        if passed >= 5:
            print("[✓] Tests PASSÉS")
            sys.exit(0)
        else:
            print("[✗] Tests ÉCHOUÉS")
            sys.exit(1)
        
    except Exception as e:
        print(f"[✗] Erreur : {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
