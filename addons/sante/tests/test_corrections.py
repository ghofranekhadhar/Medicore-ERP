from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .common import SanteTestCase

SEND = 'odoo.addons.sante.models.kafka_utils.send_event'


@tagged('sante', 'corrections')
class TestCorrections(SanteTestCase):

    def setUp(self):
        super().setUp()
        Centre = self.env['sante.centre']
        self.centre = Centre.create({'nom': 'Centre A', 'ville': 'Nabeul'})
        self.autre = Centre.create({'nom': 'Centre B', 'ville': 'Korba'})
        self.pers = self._personnel(self.centre)

    def _personnel(self, centre):
        return self.env['sante.personnel'].create(
            {'nom': 'Ben', 'prenom': centre.nom, 'fonction': 'medecin', 'centre_id': centre.id})

    def _dispo(self, personnel, jour='0'):
        return self.env['sante.disponibilite'].create(
            {'personnel_id': personnel.id, 'jour_semaine': jour, 'heure_debut': 8, 'heure_fin': 12})

    def _rdv(self, jours=1, **vals):
        vals = dict({'centre_id': self.centre.id, 'nom_patient': 'P%s' % jours,
                     'date_rdv': fields.Datetime.now() + timedelta(days=jours)}, **vals)
        return self.env['sante.rendezvous'].create(vals)

    def _user(self, group):
        return self.env['res.users'].create({
            'name': group, 'login': group, 'sante_centre_id': self.centre.id,
            'groups_id': [(6, 0, [self.env.ref('sante.' + group).id])]})

    def test_date_passee_refusee(self):
        with self.assertRaises(ValidationError):
            self._rdv(-1)
        rdv = self._rdv(1)
        with self.assertRaises(ValidationError):
            rdv.date_rdv = fields.Datetime.now() - timedelta(days=2)

    def test_evenement_equipement(self):
        equip = self.env['sante.equipement'].create({'name': 'A', 'centre_id': self.centre.id})
        equip |= self.env['sante.equipement'].create({'name': 'B', 'centre_id': self.centre.id})
        with patch(SEND) as send:
            equip.write({'etat': 'en_panne'})
            equip.write({'etat': 'en_panne'})
        self.assertEqual(send.call_count, 2)
        event = send.call_args.args[2]
        self.assertEqual((event['ancien_etat'], event['nouvel_etat']), ('disponible', 'en_panne'))

    def test_evenements_disponibilite(self):
        with patch(SEND) as send:
            dispo = self._dispo(self.pers)
            dispo.heure_fin = 13
            dispo.unlink()
        self.assertEqual([c.args[2]['event_type'] for c in send.call_args_list],
                         ['creation_dispo', 'modification_dispo', 'suppression_dispo'])

    def test_envoi_kafka_reel(self):
        params = self.env['ir.config_parameter']
        params.set_param('sante.kafka.enabled', '1')
        params.set_param('sante.kafka.bootstrap_servers', 'localhost:9092')
        with patch('threading.Thread') as thread, patch('kafka.KafkaProducer') as producer:
            thread.side_effect = lambda target, daemon: type('T', (), {'start': lambda s: target()})()
            self._dispo(self.pers)
        self.assertEqual(producer.return_value.send.call_args.args[0], 'sante.disponibilite.events')

    def test_responsable_ne_voit_que_son_centre(self):
        mien = self._dispo(self.pers)
        autre = self._dispo(self._personnel(self.autre))
        for group in ('group_sante_responsable_centre', 'group_sante_agent_accueil'):
            vus = self.env['sante.disponibilite'].with_user(self._user(group)).search([])
            self.assertEqual(vus, mien)
        with self.assertRaises(AccessError):
            autre.with_user(self.env['res.users'].search(
                [('login', '=', 'group_sante_responsable_centre')])).write({'heure_fin': 14})

    def test_attente_moyenne(self):
        maintenant = fields.Datetime.now()
        self._rdv(1, heure_arrivee=maintenant, heure_prise_charge=maintenant + timedelta(minutes=20))
        self._rdv(2)
        data = self.env['sante.dashboard'].get_dashboard_data('all', self.centre.id)
        self.assertEqual(data['cards']['temps_attente_moyen'], 20)

    def test_occupation_sur_sept_jours(self):
        # Demain à 09:00 (heure de Tunis), puis quatre semaines plus tard
        demain = (fields.Datetime.now() + timedelta(days=1)).replace(hour=8, minute=0, second=0)
        self._dispo(self.pers, str(demain.weekday()))
        self._rdv(1, personnel_id=self.pers.id, date_rdv=demain)
        self._rdv(29, personnel_id=self.pers.id, date_rdv=demain + timedelta(days=28))
        self.assertEqual(self.pers.taux_occupation, '12%')

    def test_patient(self):
        patient = self.env['sante.patient'].create({'name': 'Amal', 'centre_id': self.centre.id})
        rdv = self.env['sante.rendezvous'].create({
            'patient_id': patient.id, 'centre_id': self.centre.id,
            'date_rdv': fields.Datetime.now() + timedelta(days=1)})
        self.assertEqual(rdv.nom_patient, 'Amal')
        patient.name = 'Amal Trabelsi'
        self.assertEqual(rdv.nom_patient, 'Amal Trabelsi')
        with self.assertRaises(ValidationError):
            rdv.centre_id = self.autre

    def test_accueil_cree_patient_et_rdv(self):
        user = self._user('group_sante_agent_accueil')
        patient = self.env['sante.patient'].with_user(user).create({'name': 'Sami'})
        rdv = self.env['sante.rendezvous'].with_user(user).create({
            'patient_id': patient.id, 'centre_id': self.centre.id,
            'date_rdv': fields.Datetime.now() + timedelta(days=1)})
        self.assertEqual(rdv.nom_patient, 'Sami')
