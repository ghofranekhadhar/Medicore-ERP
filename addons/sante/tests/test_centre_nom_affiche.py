"""Tests pour le champ nom_affiche du Centre"""
from odoo.tests import tagged

from .common import SanteTestCase


@tagged('sante', 'centre')
class TestCentreNomAffiche(SanteTestCase):
    """Test suite for Centre nom_affiche field"""

    def test_nom_affiche_stored_field(self):
        """Test que nom_affiche est un champ stocké, modifiable et persisté"""
        # Créer un centre sans nom_affiche explicite
        centre = self.env['sante.centre'].create({
            'nom': 'CSB Centre Test',
            'ville': 'Nabeul',
        })
        
        # nom_affiche devrait reprendre nom par défaut (via compute)
        self.assertEqual(centre.nom_affiche, 'CSB Centre Test',
                        'nom_affiche should default to nom value')
        
        # Modifier nom_affiche directement
        centre.write({'nom_affiche': 'CSB Centre Modifié'})
        
        # Vérifier que la modification persiste en base
        centre_check = self.env['sante.centre'].browse(centre.id)
        self.assertEqual(centre_check.nom_affiche, 'CSB Centre Modifié',
                        'nom_affiche modification should persist in database')
        
        # Vérifier que nom n'a pas changé
        self.assertEqual(centre_check.nom, 'CSB Centre Test',
                        'nom should not change when modifying nom_affiche')

    def test_nom_affiche_manual_correction_persists(self):
        """Test que la correction manuelle de nom_affiche est conservée (pas écrasée par compute)"""
        centre = self.env['sante.centre'].create({
            'nom': 'CSB Original',
            'ville': 'Tunis',
        })
        
        # Corriger manuellement
        centre.write({'nom_affiche': 'CSB Centre Corrigé'})
        self.assertEqual(centre.nom_affiche, 'CSB Centre Corrigé')
        
        # Changer nom (déclenche compute de nom_affiche)
        centre.write({'nom': 'CSB Nouveau Nom'})
        
        # nom_affiche doit rester "Corrigé" (ne pas être écrasé par compute)
        # Relire depuis la BD pour voir l'état réel
        centre_check = self.env['sante.centre'].browse(centre.id)
        self.assertEqual(centre_check.nom_affiche, 'CSB Centre Corrigé',
                        'Manual correction should not be overwritten by compute')

    def test_search_by_both_nom_and_nom_affiche(self):
        """Test que search fonctionne avec nom ET nom_affiche"""
        centre1 = self.env['sante.centre'].create({
            'nom': 'CSB Nabeul',
            'ville': 'Nabeul',
        })
        centre1.write({'nom_affiche': 'CSB Centre de Nabeul'})
        
        # Chercher par nom
        found_by_nom = self.env['sante.centre'].search([
            ('nom', 'ilike', 'Nabeul')
        ])
        self.assertIn(centre1.id, found_by_nom.ids)
        
        # Chercher par nom_affiche
        found_by_affiche = self.env['sante.centre'].search([
            ('nom_affiche', 'ilike', 'Centre de Nabeul')
        ])
        self.assertIn(centre1.id, found_by_affiche.ids)
        
        # Chercher avec name_search (via _rec_names_search)
        # This should search both nom and nom_affiche
        name_search_results = self.env['sante.centre'].name_search('Centre de Nabeul')
        self.assertTrue(any(r[0] == centre1.id for r in name_search_results))

    def test_nom_affiche_empty_on_existing_centre(self):
        """Test que les centres existants avec nom_affiche vide sont remplis par compute"""
        # Simuler un centre créé avant le champ nom_affiche (vide)
        # Ce test vérifie que la migration fonctionne
        centre = self.env['sante.centre'].create({
            'nom': 'CSB Existant',
            'ville': 'Sfax',
            'nom_affiche': '',  # Simuler l'état avant migration
        })
        
        # Le compute devrait remplir nom_affiche avec nom
        centre._compute_nom_affiche()
        self.assertEqual(centre.nom_affiche, 'CSB Existant',
                        'Compute should fill empty nom_affiche with nom')








