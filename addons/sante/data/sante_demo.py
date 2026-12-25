"""
Données de démonstration pour le module Santé.

IMPORTANT : Ces données sont FICTIVES et marquées 'source: simulation'.
Elles sont destinées uniquement à la démonstration et aux tests.
Ne pas interpréter comme des données réelles de santé.
"""

from datetime import datetime, timedelta, timezone
from odoo import api, models


def load_demo_data(env):
    """Charger les données de démonstration fictives."""
    
    # Délégation de test
    delegation = env['sante.delegation'].search([
        ('code_population', '=', '1551')  # NABEUL
    ], limit=1)
    
    if not delegation:
        return
    
    # Centre de test
    centre = env['sante.centre'].create({
        'nom': 'CSB Démo Nabeul',
        'ville': 'Nabeul',
        'delegation_id': delegation.id,
        'accessflow_centre_id': 'CSB-DEMO-001',
        'adresse': '123 Avenue de la Démocratie, Nabeul',
        'telephone': '+216-72-100-200',
        'capacite': 50,
        'latitude': 36.4563,
        'longitude': 10.7335,
        'source_position': 'manuel',
    })
    
    # Personnel de test
    doctor = env['sante.personnel'].create({
        'nom': 'Dupont',
        'prenom': 'Jean',
        'fonction': 'medecin',
        'centre_id': centre.id,
        'telephone': '+216-72-100-201',
    })
    
    nurse = env['sante.personnel'].create({
        'nom': 'Martin',
        'prenom': 'Marie',
        'fonction': 'infirmier',
        'centre_id': centre.id,
        'telephone': '+216-72-100-202',
    })
    
    secretary = env['sante.personnel'].create({
        'nom': 'Durand',
        'prenom': 'Sophie',
        'fonction': 'secretaire',
        'centre_id': centre.id,
        'telephone': '+216-72-100-203',
    })
    
    # Services
    service_general = env['sante.service'].search([
        ('code', '=', 'medecine_generale')
    ], limit=1)
    
    service_pediatrie = env['sante.service'].search([
        ('code', '=', 'pediatrie')
    ], limit=1)
    
    # Disponibilités (Lundi à Vendredi 08:00-17:00)
    for jour in range(5):  # 0=Lundi, 4=Vendredi
        env['sante.disponibilite'].create({
            'personnel_id': doctor.id,
            'jour_semaine': str(jour),
            'heure_debut': 8.0,
            'heure_fin': 17.0,
        })
        
        env['sante.disponibilite'].create({
            'personnel_id': nurse.id,
            'jour_semaine': str(jour),
            'heure_debut': 8.0,
            'heure_fin': 17.0,
        })
    
    # Équipements
    equipement1 = env['sante.equipement'].create({
        'name': 'Tensimètre Démo',
        'centre_id': centre.id,
        'etat': 'disponible',
        'description': 'Équipement de démonstration - Données fictives',
    })
    
    equipement2 = env['sante.equipement'].create({
        'name': 'Glucomètre Démo',
        'centre_id': centre.id,
        'etat': 'disponible',
        'description': 'Équipement de démonstration - Données fictives',
    })
    
    equipement3 = env['sante.equipement'].create({
        'name': 'Oxymètre Démo',
        'centre_id': centre.id,
        'etat': 'en_maintenance',
        'description': 'Équipement de démonstration en maintenance',
    })
    
    # Rendez-vous démonstration
    base_date = datetime.now(timezone.utc) + timedelta(days=1)
    
    # RDV en attente
    rdv1 = env['sante.rendezvous'].create({
        'nom_patient': 'PATIENT-DEMO-001',  # Anonyme (pas de nom réel)
        'centre_id': centre.id,
        'service_id': service_general.id,
        'date_rdv': base_date.date(),
        'statut': 'attente',
    })
    
    # RDV confirmé avec timings
    rdv2 = env['sante.rendezvous'].create({
        'nom_patient': 'PATIENT-DEMO-002',  # Anonyme
        'centre_id': centre.id,
        'service_id': service_pediatrie.id,
        'date_rdv': base_date.date(),
        'statut': 'confirme',
        'heure_arrivee': base_date.replace(hour=9, minute=0),
        'heure_prise_charge': base_date.replace(hour=9, minute=15),
    })
    
    # RDV annulé (ne sera pas compté par Spark)
    rdv3 = env['sante.rendezvous'].create({
        'nom_patient': 'PATIENT-DEMO-003',  # Anonyme
        'centre_id': centre.id,
        'service_id': service_general.id,
        'date_rdv': base_date.date(),
        'statut': 'annule',
    })
    
    # RDV avec attente mesurée (ancien = sans heure_arrivee/prise_charge)
    # Ces RDV seront marqués 'non_mesurés' car pas de temps_attente
    rdv_ancien = env['sante.rendezvous'].with_context(sante_autoriser_passe=True).create({
        'nom_patient': 'PATIENT-ANCIEN-001',  # Anonyme
        'centre_id': centre.id,
        'service_id': service_general.id,
        'date_rdv': (base_date - timedelta(days=30)).date(),
        'statut': 'confirme',
        # Pas de heure_arrivee, heure_prise_charge → temps_attente = NULL (non mesuré)
    })
    
    return {
        'centre_id': centre.id,
        'personnel_ids': [doctor.id, nurse.id, secretary.id],
        'equipement_ids': [equipement1.id, equipement2.id, equipement3.id],
        'rdv_ids': [rdv1.id, rdv2.id, rdv3.id, rdv_ancien.id],
    }


# Utilisation dans le manifest : post_init_hook='load_demo_data'
