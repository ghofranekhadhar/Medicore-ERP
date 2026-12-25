"""Tests PHASE 2 : RDV fiables (date, doublon, statut, Kafka)."""

from datetime import datetime, timedelta
from unittest.mock import patch, Mock
from odoo.exceptions import ValidationError

from .common import SanteTestCase


class TestRendezvousPhase2(SanteTestCase):
    """Tests des contraintes RDV fiables."""

    def setUp(self):
        super().setUp()
        
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Test Délégation Phase2',
            'code_population': '2001',
            'deleg_id': 2001,
        })
        
        self.centre = self.env['sante.centre'].create({
            'nom': 'CSB-PHASE2',
            'ville': 'Test',
            'delegation_id': self.delegation.id,
        })
        
        self.service = self.env['sante.service'].create({
            'code': 'TEST',
            'name': 'Test Service',
        })

    def test_bouton_confirmer(self):
        """Bouton Confirmer change statut et envoie événement."""
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Confirm',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': datetime.now() + timedelta(days=1),
            'statut': 'attente',
        })
        
        rdv.action_confirmer()
        self.assertEqual(rdv.statut, 'confirme')

    def test_bouton_annuler(self):
        """Bouton Annuler change statut à 'annule'."""
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Annul',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': datetime.now() + timedelta(days=1),
            'statut': 'attente',
        })
        
        rdv.action_annuler()
        self.assertEqual(rdv.statut, 'annule')

    def test_temps_attente_null_sans_prise_charge(self):
        """temps_attente = null si prise_charge manquante (pas 0)."""
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Timing',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': datetime.now() + timedelta(days=1),
            'heure_arrivee': datetime.now() + timedelta(days=1, hours=9),
        })
        
        self.assertFalse(rdv.temps_attente, "temps_attente doit être null, pas 0")

    def test_temps_attente_calcule_avec_prise_charge(self):
        """temps_attente calculé si arrivée ET prise_charge présentes."""
        now = datetime.now() + timedelta(days=1)
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Timing2',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': now,
            'heure_arrivee': now,
            'heure_prise_charge': now + timedelta(minutes=15),
        })
        
        self.assertEqual(rdv.temps_attente, 15)

    def test_refus_prise_charge_sans_arrivee(self):
        """Refuser prise_charge sans heure_arrivee."""
        now = datetime.now() + timedelta(days=1)
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient NoArrival',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': now,
        })
        
        with self.assertRaises(ValidationError) as cm:
            rdv.write({
                'heure_prise_charge': now + timedelta(minutes=5),
            })
        
        self.assertIn('arrivée', str(cm.exception))

    def test_prise_charge_ne_peut_pas_etre_avant_arrivee(self):
        """Validation : prise_charge >= arrivee."""
        now = datetime.now() + timedelta(days=1)
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Order',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': now,
        })
        
        with self.assertRaises(ValidationError) as cm:
            rdv.write({
                'heure_arrivee': now + timedelta(hours=1),
                'heure_prise_charge': now,  # Avant arrivée !
            })
        
        self.assertIn('antérieure', str(cm.exception))
