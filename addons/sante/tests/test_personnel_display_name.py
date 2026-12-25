"""Tests pour display_name du personnel"""
from odoo.tests import tagged

from .common import SanteTestCase


@tagged('sante', 'personnel')
class TestPersonnelDisplayName(SanteTestCase):
    """Test display_name computation with fonction label"""

    def setUp(self):
        super().setUp()
        # Créer délégation
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Test Delegation Display',
            'code_population': '8888',
            'deleg_id': 8888,
        })
        
        # Créer centre
        self.centre = self.env['sante.centre'].create({
            'nom': 'CSB Test Display Name',
            'ville': 'Nabeul',
            'delegation_id': self.delegation.id,
            'accessflow_centre_id': 'CSB-TEST-DSP',
        })

    def test_display_name_medecin(self):
        """Test display_name avec fonction Médecin"""
        personnel = self.env['sante.personnel'].create({
            'nom': 'Dupont',
            'prenom': 'Jean',
            'fonction': 'medecin',
            'centre_id': self.centre.id,
        })
        
        self.assertEqual(
            personnel.display_name,
            'Dupont Jean (Médecin)',
            'display_name should be "Nom Prénom (Médecin)"'
        )

    def test_display_name_infirmier(self):
        """Test display_name avec fonction Infirmier"""
        personnel = self.env['sante.personnel'].create({
            'nom': 'Martin',
            'prenom': 'Marie',
            'fonction': 'infirmier',
            'centre_id': self.centre.id,
        })
        
        self.assertEqual(
            personnel.display_name,
            'Martin Marie (Infirmier)',
            'display_name should be "Nom Prénom (Infirmier)"'
        )

    def test_display_name_secretaire(self):
        """Test display_name avec fonction Secrétaire"""
        personnel = self.env['sante.personnel'].create({
            'nom': 'Lemoine',
            'prenom': 'Sophie',
            'fonction': 'secretaire',
            'centre_id': self.centre.id,
        })
        
        self.assertEqual(
            personnel.display_name,
            'Lemoine Sophie (Secrétaire)',
            'display_name should be "Nom Prénom (Secrétaire)"'
        )

    def test_display_name_update_on_field_change(self):
        """Test que display_name se met à jour quand nom/prenom/fonction change"""
        personnel = self.env['sante.personnel'].create({
            'nom': 'Old Name',
            'prenom': 'Old Prenom',
            'fonction': 'medecin',
            'centre_id': self.centre.id,
        })
        
        # Changer le nom
        personnel.nom = 'New Name'
        self.assertIn('New Name', personnel.display_name,
                     'display_name should update when nom changes')
        
        # Changer le prénom
        personnel.prenom = 'New Prenom'
        self.assertIn('New Prenom', personnel.display_name,
                     'display_name should update when prenom changes')
        
        # Changer la fonction
        personnel.fonction = 'infirmier'
        self.assertIn('Infirmier', personnel.display_name,
                     'display_name should update when fonction changes')
