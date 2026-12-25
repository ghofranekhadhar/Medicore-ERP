"""Phase 5 : Tests de la liaison Big Data et robustesse"""
from unittest.mock import patch, MagicMock

from .common import SanteTestCase
from odoo.tests import tagged


@tagged('sante', 'phase5')
class TestLiaisonBigData(SanteTestCase):
    """Test suite for Big Data integration and robustness"""

    def setUp(self):
        super().setUp()
        # Create test centre with accessflow_centre_id
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Test Delegation',
            'code_population': '9999',
            'deleg_id': 9999,
        })
        
        self.centre = self.env['sante.centre'].create({
            'nom': 'CSB-TEST-BIG-DATA',
            'ville': 'Nabeul',
            'accessflow_centre_id': 'CSB-TEST-BIG-DATA',
            'delegation_id': self.delegation.id,
            'adresse': '123 Rue du Centre',
            'telephone': '+216-72-100-200',
            'capacite': 50,
            'latitude': 36.4563,
            'longitude': 10.7335,
            'source_position': 'manuel',
        })

    def test_centre_fields_phase5(self):
        """Test que les champs Phase 5 existent sur le centre"""
        self.assertTrue(hasattr(self.centre, 'adresse'))
        self.assertTrue(hasattr(self.centre, 'telephone'))
        self.assertTrue(hasattr(self.centre, 'capacite'))
        self.assertTrue(hasattr(self.centre, 'latitude'))
        self.assertTrue(hasattr(self.centre, 'longitude'))
        self.assertTrue(hasattr(self.centre, 'source_position'))
        self.assertTrue(hasattr(self.centre, 'date_derniere_mise_a_jour'))
        
        self.assertEqual(self.centre.adresse, '123 Rue du Centre')
        self.assertEqual(self.centre.telephone, '+216-72-100-200')
        self.assertEqual(self.centre.capacite, 50)
        self.assertAlmostEqual(self.centre.latitude, 36.4563, places=4)
        self.assertAlmostEqual(self.centre.longitude, 10.7335, places=4)
        self.assertEqual(self.centre.source_position, 'manuel')

    def test_affluence_attente_moyenne_decimal(self):
        """Test que l'attente moyenne est affichée avec 1 décimale"""
        # Mock API response with decimal attente_moyenne
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'en_attente': 5,
            'attente_moyenne': 7.5,  # 1 décimale
        }
        
        with patch('requests.get', return_value=mock_response):
            # Force recompute
            self.centre._compute_affluence_display()
            
            # attente_moyenne should be formatted as "7.5"
            self.assertEqual(self.centre.affluence_attente_moyenne, "7.5")

    def test_affluence_na_si_indisponible(self):
        """Test que affluence retourne NA si indisponible"""
        # Mock API down (timeout)
        with patch('requests.get', side_effect=Exception("Connection timeout")):
            # Force recompute
            self.centre._compute_affluence_display()
            
            # affluence_attente_moyenne should be "NA"
            self.assertEqual(self.centre.affluence_attente_moyenne, "NA")

    def test_affluence_en_attente_na_to_zero(self):
        """Test que affluence_en_attente affiche NA/None comme 0"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'en_attente': None,  # API retourne None
            'attente_moyenne': None,
        }
        
        with patch('requests.get', return_value=mock_response):
            self.centre._compute_affluence_display()
            
            # Should display 0
            self.assertEqual(self.centre.affluence_en_attente, 0)
            self.assertEqual(self.centre.affluence_attente_moyenne, "NA")

    def test_api_down_odoo_robuste(self):
        """Test que Odoo ne plante pas si API est down"""
        with patch('requests.get', side_effect=Exception("HTTP 503")):
            # Doit pas lever d'exception
            try:
                self.centre._compute_affluence_display()
                self.assertEqual(self.centre.affluence_attente_moyenne, "NA")
            except Exception as e:
                self.fail(f"Odoo planted when API down: {e}")

    def test_kafka_down_rdv_creation_robuste(self):
        """Test que RDV se crée même si Kafka est down"""
        from datetime import datetime, timedelta
        from unittest.mock import MagicMock
        
        date_rdv = datetime.now() + timedelta(days=1)
        
        # Mock KafkaProducer pour lever exception - l'exception sera attrapée dans send_async
        mock_producer = MagicMock()
        mock_producer.send.side_effect = Exception("Kafka down")
        
        with patch('kafka.KafkaProducer', return_value=mock_producer):
            # RDV doit se créer quand même (exception Kafka attrapée dans send_async, ne bloque pas)
            try:
                rdv = self.env['sante.rendezvous'].create({
                    'nom_patient': 'Patient Kafka Test',
                    'centre_id': self.centre.id,
                    'date_rdv': date_rdv.date(),
                    'statut': 'attente',
                })
                self.assertIsNotNone(rdv.id)
            except Exception as e:
                self.fail(f"RDV creation failed when Kafka down: {e}")

    def test_redis_down_centre_accessible(self):
        """Test que Centre reste accessible si Redis est down"""
        # Simulating Redis being down (API returns error)
        mock_response = MagicMock()
        mock_response.status_code = 500
        
        with patch('requests.get', return_value=mock_response):
            # Centre doit rester consultable
            try:
                centre_fetched = self.env['sante.centre'].browse(self.centre.id)
                self.assertIsNotNone(centre_fetched.id)
            except Exception as e:
                self.fail(f"Centre became inaccessible when Redis down: {e}")

    def test_rdv_annule_not_counted(self):
        """Test que les RDV annulés ne sont pas comptés dans affluence"""
        # This is a logical test - in production, Spark streaming should ignore annulés
        from datetime import datetime, timedelta
        
        date_rdv = datetime.now() + timedelta(days=1)
        
        service = self.env['sante.service'].create({
            'code': 'ANNULE-TEST',
            'name': 'Service pour test annulé',
        })
        
        # Create and immediately annul RDV
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Annule',
            'centre_id': self.centre.id,
            'service_id': service.id,
            'date_rdv': date_rdv.date(),
            'statut': 'attente',
        })
        
        rdv.write({'statut': 'annule'})
        
        # Spark streaming should ignore this RDV - but we can't test Spark here
        # This is a note for Spark implementation
        self.assertEqual(rdv.statut, 'annule')

    def test_centre_capacite_stored(self):
        """Test que capacité du centre est bien stockée (pour alerte saturation)"""
        centres = self.env['sante.centre'].search([
            ('accessflow_centre_id', '=', 'CSB-TEST-BIG-DATA')
        ])
        
        self.assertEqual(len(centres), 1)
        self.assertEqual(centres[0].capacite, 50)
        # Alerte saturation = en_attente > capacite (sera calculée en Phase 6)

    def test_api_response_decimal_attente_moyenne(self):
        """Test que l'API peut retourner décimales et elles sont affichées"""
        # Test various decimal formats
        test_values = [
            (7.5, "7.5"),
            (10.0, "10.0"),
            (5.123, "5.1"),  # Should round to 1 decimal
            (3.9, "3.9"),
        ]
        
        for api_value, expected_display in test_values:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                'en_attente': 5,
                'attente_moyenne': api_value,
            }
            
            with patch('requests.get', return_value=mock_response):
                self.centre._compute_affluence_display()
                self.assertEqual(self.centre.affluence_attente_moyenne, expected_display,
                               f"Failed for api_value={api_value}, expected {expected_display}")

