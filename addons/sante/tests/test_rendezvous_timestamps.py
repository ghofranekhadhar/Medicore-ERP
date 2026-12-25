"""Tests pour les nouveaux champs heure_arrivée et heure_prise_charge."""

from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, Mock
import threading
from odoo.exceptions import ValidationError

from .common import SanteTestCase


class TestRendezvousTimestamps(SanteTestCase):
    """Tests des champs et logique de timing RDV."""

    def setUp(self):
        """Préparation : créer délégation, centre, service."""
        super().setUp()
        
        # Créer une délégation
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Test Délégation',
            'code_population': '1234',
            'deleg_id': 1,
        })
        
        # Créer un centre
        self.centre = self.env['sante.centre'].create({
            'nom': 'Centre Test',
            'ville': 'Test City',
            'delegation_id': self.delegation.id,
            'accessflow_centre_id': 'CSB-999',
        })
        
        # Créer un service
        self.service = self.env['sante.service'].create({
            'code': 'MED-GEN',
            'name': 'Médecine générale',
        })

    def test_creation_rdv_sans_timestamps(self):
        """Test création RDV sans timestamps (heure_arrivee, heure_prise_charge sont vides)."""
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'John Doe',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': datetime.now(),
            'statut': 'attente',
        })
        
        self.assertEqual(rdv.nom_patient, 'John Doe')
        # En Odoo, un Datetime vide vaut False, pas None
        self.assertFalse(rdv.heure_arrivee, "heure_arrivee doit être vide initialement")
        self.assertFalse(rdv.heure_prise_charge, "heure_prise_charge doit être vide initialement")
        self.assertFalse(rdv.temps_attente, "temps_attente doit être vide si timestamps manquent")
        self.assertIsNotNone(rdv.event_id, "event_id doit être généré automatiquement")

    @patch('kafka.KafkaProducer')
    def test_ajout_timestamps_et_calcul_attente(self, mock_kafka):
        """Test ajout des timestamps et calcul automatique temps_attente."""
        # Mock Kafka pour ne pas le contacter (importé dans la fonction)
        mock_kafka.side_effect = Exception("Mock: Kafka disabled in test")
        
        maintenant = datetime.now()
        arrivee = maintenant
        prise_charge = maintenant + timedelta(minutes=15)
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Jane Smith',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': maintenant,
            'statut': 'attente',
        })
        
        rdv.write({
            'heure_arrivee': arrivee,
            'heure_prise_charge': prise_charge,
        })
        
        self.assertEqual(
            rdv.temps_attente, 15,
            f"Temps d'attente doit être 15 min, trouvé {rdv.temps_attente}"
        )

    @patch('kafka.KafkaProducer')
    def test_validation_prise_charge_avant_arrivee(self, mock_kafka):
        """Test validation : prise_charge ne peut pas être avant arrivee."""
        maintenant = datetime.now()
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Test Patient',
            'centre_id': self.centre.id,
            'service_id': self.service.id,
            'date_rdv': maintenant,
            'statut': 'attente',
        })
        
        # Essayer d'écrire prise_charge avant arrivee
        with self.assertRaises(ValidationError):
            rdv.write({
                'heure_arrivee': maintenant + timedelta(minutes=10),
                'heure_prise_charge': maintenant,  # Avant arrivee !
            })

    @patch('kafka.KafkaProducer')
    def test_refus_prise_charge_sans_arrivee(self, mock_kafka):
        """Test refus : prise_charge nécessite heure_arrivee."""
        maintenant = datetime.now()
        
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Test Patient',
            'centre_id': self.centre.id,
            'date_rdv': maintenant,
            'statut': 'attente',
        })
        
        # Essayer de remplir prise_charge SANS heure_arrivee
        with self.assertRaises(ValidationError):
            rdv.write({
                'heure_prise_charge': maintenant + timedelta(minutes=5),
                # heure_arrivee reste vide !
            })

    @patch('kafka.KafkaProducer')
    def test_event_id_unique_par_rdv(self, mock_kafka):
        """Test que chaque RDV a un event_id unique."""
        rdv1 = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient 1',
            'centre_id': self.centre.id,
            'date_rdv': datetime.now(),
            'statut': 'attente',
        })
        
        rdv2 = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient 2',
            'centre_id': self.centre.id,
            'date_rdv': datetime.now() + timedelta(hours=1),
            'statut': 'attente',
        })
        
        self.assertNotEqual(
            rdv1.event_id, rdv2.event_id,
            "event_id doit être unique pour chaque RDV"
        )
        self.assertTrue(
            len(rdv1.event_id) > 0,
            "event_id ne doit pas être vide"
        )

    @patch('kafka.KafkaProducer')
    def test_rdv_creation_sans_bloquer_si_kafka_down(self, mock_kafka):
        """Test que création RDV fonctionne même si Kafka est down (mock)."""
        # Mock KafkaProducer pour simuler un Kafka down
        mock_kafka.side_effect = Exception("Kafka connection refused")
        
        # La création doit réussir même si Kafka fail
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'No Kafka Patient',
            'centre_id': self.centre.id,
            'date_rdv': datetime.now(),
            'statut': 'attente',
        })
        
        self.assertIsNotNone(rdv.id, "RDV doit être créé même si Kafka fail")
        self.assertTrue(rdv.nom_patient == 'No Kafka Patient')

    @patch('kafka.KafkaProducer')
    def test_rdv_enregistre_meme_si_kafka_exception(self, mock_kafka):
        """Test que RDV est enregistré même si Kafka lève exception lors de l'envoi."""
        # Mock KafkaProducer : va être appelé mais lève exception
        mock_producer = Mock()
        mock_producer.send.side_effect = Exception("Kafka send failed")
        mock_producer.flush = Mock()
        mock_producer.close = Mock()
        mock_kafka.return_value = mock_producer
        
        # Configuration Kafka (pour que _envoyer_kafka_event l'utilise)
        self.env['ir.config_parameter'].sudo().set_param('sante.kafka.enabled', '1')
        self.env['ir.config_parameter'].sudo().set_param('sante.kafka.bootstrap_servers', 'localhost:9092')
        
        # Créer RDV (va tenter d'envoyer à Kafka mais fail dans le thread)
        # Attendre un peu pour que le thread s'exécute
        import time
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient Kafka Fail',
            'centre_id': self.centre.id,
            'date_rdv': datetime.now(),
            'statut': 'attente',
        })
        time.sleep(0.5)  # Laisser le thread daemon s'exécuter
        
        # RDV doit être créé et enregistré en BD malgré l'exception Kafka
        self.assertIsNotNone(rdv.id, "RDV doit être créé malgré exception Kafka")
        self.assertEqual(rdv.nom_patient, 'Patient Kafka Fail')

    @patch('kafka.KafkaProducer')
    def test_temps_attente_multiple_minutes(self, mock_kafka):
        """Test calcul temps_attente avec différentes durées."""
        maintenant = datetime.now()
        test_cases = [
            (5, timedelta(minutes=5)),
            (30, timedelta(minutes=30)),
            (120, timedelta(minutes=120)),
            (1, timedelta(minutes=1)),
        ]
        
        for expected_minutes, delta in test_cases:
            rdv = self.env['sante.rendezvous'].create({
                'nom_patient': f'Patient {expected_minutes}min',
                'centre_id': self.centre.id,
                'date_rdv': maintenant,
                'heure_arrivee': maintenant,
                'heure_prise_charge': maintenant + delta,
                'statut': 'attente',
            })
            
            self.assertEqual(
                rdv.temps_attente, expected_minutes,
                f"Temps {expected_minutes}min : trouvé {rdv.temps_attente}"
            )

    @patch('kafka.KafkaProducer')
    def test_temps_attente_null_sans_prise_charge(self, mock_kafka):
        """Test que temps_attente = null si prise_charge manquante."""
        maintenant = datetime.now()
        
        # RDV avec arrivée mais PAS prise en charge
        rdv = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient En Attente',
            'centre_id': self.centre.id,
            'date_rdv': maintenant,
            'heure_arrivee': maintenant,
            'statut': 'attente',
        })
        
        # temps_attente doit être null/vide
        self.assertFalse(rdv.temps_attente, "temps_attente doit être null si prise_charge manque")
        
        # Remplir prise en charge : temps_attente calculé
        rdv.write({'heure_prise_charge': maintenant + timedelta(minutes=10)})
        self.assertEqual(rdv.temps_attente, 10, "temps_attente calculé après prise_charge")
