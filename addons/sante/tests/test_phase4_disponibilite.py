"""Phase 4 : Tests des Disponibilités du personnel"""
from odoo.exceptions import ValidationError

from .common import SanteTestCase
from odoo.tests import tagged


@tagged('sante', 'phase4')
class TestDisponibilite(SanteTestCase):
    """Test suite for sante.disponibilite model"""

    def setUp(self):
        super().setUp()
        # Create test centre
        self.centre = self.env['sante.centre'].create({
            'nom': 'CSB-TEST-DISPO',
            'ville': 'Nabeul',
            'accessflow_centre_id': 'CSB-TEST-DISPO',
        })
        
        # Create test delegation
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Délégation Test',
            'code_population': '9999',
            'deleg_id': 9999,
        })
        
        # Update centre delegation
        self.centre.write({'delegation_id': self.delegation.id})
        
        # Create test personnel
        self.personnel = self.env['sante.personnel'].create({
            'nom': 'Doe',
            'prenom': 'John',
            'fonction': 'medecin',
            'centre_id': self.centre.id,
        })

    def test_disponibilite_create_basic(self):
        """Test création d'une disponibilité basique"""
        dispo = self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',  # Lundi
            'heure_debut': 8.0,
            'heure_fin': 17.0,
        })
        
        self.assertEqual(dispo.personnel_id.id, self.personnel.id)
        self.assertEqual(dispo.jour_semaine, '0')
        self.assertEqual(dispo.heure_debut, 8.0)
        self.assertEqual(dispo.heure_fin, 17.0)

    def test_disponibilite_heure_fin_after_debut(self):
        """Test que heure_fin doit être après heure_debut"""
        with self.assertRaises(Exception):
            self.env['sante.disponibilite'].create({
                'personnel_id': self.personnel.id,
                'jour_semaine': '0',
                'heure_debut': 17.0,
                'heure_fin': 8.0,  # Invalid: fin avant debut
            })

    def test_disponibilite_pas_chevauchement(self):
        """Test qu'il n'y a pas de chevauchement pour le même personnel"""
        # Create first disponibilité
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '1',  # Mardi
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        # Try to create overlapping disponibilité
        with self.assertRaises(ValidationError):
            self.env['sante.disponibilite'].create({
                'personnel_id': self.personnel.id,
                'jour_semaine': '1',  # Same day
                'heure_debut': 10.0,  # Overlaps with 8-12
                'heure_fin': 14.0,
            })

    def test_disponibilite_chevauchement_different_jours(self):
        """Test que les disponibilités peuvent se chevaucher sur des jours différents"""
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',  # Lundi
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        # Same hours but different day: should be allowed
        dispo2 = self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '1',  # Mardi (different day)
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        self.assertIsNotNone(dispo2.id)

    def test_disponibilite_multiple_personnel(self):
        """Test que plusieurs personnes peuvent avoir les mêmes créneaux"""
        personnel2 = self.env['sante.personnel'].create({
            'nom': 'Smith',
            'prenom': 'Jane',
            'fonction': 'infirmier',
            'centre_id': self.centre.id,
        })
        
        dispo1 = self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '2',  # Mercredi
            'heure_debut': 9.0,
            'heure_fin': 17.0,
        })
        
        dispo2 = self.env['sante.disponibilite'].create({
            'personnel_id': personnel2.id,
            'jour_semaine': '2',  # Same day, same hours
            'heure_debut': 9.0,
            'heure_fin': 17.0,
        })
        
        self.assertEqual(len([dispo1, dispo2]), 2)

    def test_disponibilite_centre_inherited(self):
        """Test que centre_id est hérité de personnel_id"""
        dispo = self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '3',  # Jeudi
            'heure_debut': 8.0,
            'heure_fin': 16.0,
        })
        
        self.assertEqual(dispo.centre_id.id, self.centre.id)

    def test_disponibilite_all_jours_semaine(self):
        """Test création de disponibilités pour chaque jour de la semaine"""
        jours = ['0', '1', '2', '3', '4', '5', '6']
        
        for jour in jours:
            dispo = self.env['sante.disponibilite'].create({
                'personnel_id': self.personnel.id,
                'jour_semaine': jour,
                'heure_debut': 8.0,
                'heure_fin': 17.0,
            })
            self.assertEqual(dispo.jour_semaine, jour)

    def test_disponibilite_liste_personnel(self):
        """Test la liste des disponibilités pour un personnel"""
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',
            'heure_debut': 8.0,
            'heure_fin': 12.0,
        })
        
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',
            'heure_debut': 13.0,
            'heure_fin': 17.0,
        })
        
        dispos = self.env['sante.disponibilite'].search([
            ('personnel_id', '=', self.personnel.id)
        ])
        
        self.assertEqual(len(dispos), 2)

    def test_disponibilite_delete_cascade(self):
        """Test que la suppression du personnel supprime les disponibilités"""
        dispo = self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',
            'heure_debut': 8.0,
            'heure_fin': 17.0,
        })
        
        dispo_id = dispo.id
        self.personnel.unlink()
        
        # Disponibilité should be deleted
        remaining = self.env['sante.disponibilite'].search([
            ('id', '=', dispo_id)
        ])
        self.assertEqual(len(remaining), 0)

    def test_personnel_taux_occupation_sans_dispo(self):
        """Test que taux_occupation est NA sans disponibilités"""
        personnel_no_dispo = self.env['sante.personnel'].create({
            'nom': 'NoDisp',
            'prenom': 'Test',
            'fonction': 'secretaire',
            'centre_id': self.centre.id,
        })
        
        self.assertEqual(personnel_no_dispo.taux_occupation, "NA")

    def test_personnel_taux_occupation_avec_dispo(self):
        """Test le calcul du taux d'occupation avec disponibilités"""
        self.env['sante.disponibilite'].create({
            'personnel_id': self.personnel.id,
            'jour_semaine': '0',
            'heure_debut': 8.0,
            'heure_fin': 17.0,  # 9 heures = 540 minutes
        })
        
        # taux_occupation should not be NA
        self.assertNotEqual(self.personnel.taux_occupation, "NA")
        # Verify it's a percentage format
        self.assertTrue(self.personnel.taux_occupation == "0%" or "%" in self.personnel.taux_occupation)
