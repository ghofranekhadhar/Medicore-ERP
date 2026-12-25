"""Classe de base commune pour tous les tests Sante."""
from odoo.tests import TransactionCase
from unittest.mock import patch, Mock


class SanteTestCase(TransactionCase):
    """Base class for all Sante module tests with Kafka disabled."""
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        
        # DÉSACTIVER KAFKA GLOBALEMENT POUR TOUS LES TESTS
        # Cela empêche ANY import de KafkaProducer
        cls.patcher = patch('kafka.KafkaProducer', new_callable=Mock)
        cls.mock_kafka = cls.patcher.start()
        cls.mock_kafka.return_value = Mock()
    
    @classmethod
    def tearDownClass(cls):
        cls.patcher.stop()
        super().tearDownClass()
    
    def setUp(self):
        super().setUp()
        
        # DÉSACTIVER Kafka dans les paramètres système pour les tests
        self.env['ir.config_parameter'].set_param('sante.kafka.enabled', 'False')
