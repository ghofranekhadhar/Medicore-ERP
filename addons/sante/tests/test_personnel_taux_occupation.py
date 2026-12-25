"""Tests pour le taux d'occupation du personnel avec RDV"""
from datetime import datetime, time, timedelta

from .common import SanteTestCase
from odoo.tests import tagged


@tagged('sante', 'personnel')
class TestPersonnelTauxOccupation(SanteTestCase):
    """Test taux d'occupation calculation with RDV"""

    def setUp(self):
        super().setUp()
        # Créer délégation
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Test Delegation',
            'code_population': '9999',
            'deleg_id': 9999,
        })
        
        # Créer centre
        self.centre = self.env['sante.centre'].create({
            'nom': 'CSB Test Occupation',
            'ville': 'Nabeul',
            'delegation_id': self.delegation.id,
            'accessflow_centre_id': 'CSB-TEST-OCC',
        })
        
        # Créer personnel
        self.personnel = self.env['sante.personnel'].create({
            'nom': 'Dr',
            'prenom': 'Test',
            'fonction': 'medecin',
            'centre_id': self.centre.id,
        })
        
        # Créer service
        self.service = self.env['sante.service'].create({
            'code': 'TEST-SVC',
            'name': 'Service Test',
        })

    def test_taux_occupation_no_disponibilite(self):
        """Test que taux = NA si pas de disponibilité"""
        self.assertEqual(self.personnel.taux_occupation, 'NA',
                        'Should be NA without disponibilite')

    def test_taux_occupation_no_rdv(self):
        """Test que taux = 0% avec disponibilité mais sans RDV"""
        # Créer disponibilité (8h-12h = 4h = 240 min)
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',  # Lundi
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        # Recalculer
        self.personnel._compute_taux_occupation()
        self.assertEqual(self.personnel.taux_occupation, '0%',
                        'Should be 0% without RDV')

    def test_taux_occupation_with_rdv(self):
        """Test que taux > 0% avec disponibilité + RDV assigné"""
        # Créer disponibilité (8h-12h = 4h = 240 min)
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': str((datetime.now() + timedelta(days=1)).weekday()),
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        # Créer RDV assigné au personnel
        date_rdv = datetime.now() + timedelta(days=1)
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Test',
            'centre_id': self.centre.id,
            'personnel_id': self.personnel.id,
            'service_id': self.service.id,
            'date_rdv': date_rdv.replace(hour=8, minute=0, second=0, microsecond=0),
            'statut': 'confirme',
        })
        
        # Recalculer taux
        self.personnel._compute_taux_occupation()
        
        # Avec 1 RDV (30 min) sur 240 min = 12.5% (entier = 12%)
        taux_str = self.personnel.taux_occupation
        self.assertNotEqual(taux_str, '0%')
        self.assertNotEqual(taux_str, 'NA')
        
        # Extraire pourcentage
        if taux_str and '%' in taux_str:
            taux_val = int(taux_str.rstrip('%'))
            self.assertGreater(taux_val, 0,
                            'Taux should be > 0% with RDV')

    def test_taux_occupation_rdv_pris_en_charge(self):
        """Test que RDV pris en charge compte dans le taux"""
        # Créer disponibilité (8h-12h = 240 min)
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': str((datetime.now() + timedelta(days=1)).weekday()),
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        # Créer RDV et le confirmer
        date_rdv = datetime.now() + timedelta(days=1)
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Pris en Charge',
            'centre_id': self.centre.id,
            'personnel_id': self.personnel.id,
            'date_rdv': date_rdv.replace(hour=8, minute=0, second=0, microsecond=0),
            'statut': 'attente',
        })
        
        # Confirmer le RDV (changement de statut)
        rdv.statut = 'confirme'
        
        # Vérifier que le taux est > 0%
        self.personnel._compute_taux_occupation()
        taux_str = self.personnel.taux_occupation
        self.assertTrue(taux_str != '0%' and taux_str != 'NA',
                       'Taux should update when RDV is confirmed')
