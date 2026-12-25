"""Boutons d'arrivée, disponibilité du personnel et accès de l'agent d'accueil."""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError

from .common import SanteTestCase


class TestAccueilRdv(SanteTestCase):

    def setUp(self):
        super().setUp()
        self.centre = self.env['sante.centre'].create(
            {'nom': 'Centre Accueil', 'ville': 'Nabeul'})
        self.medecin = self.env['sante.personnel'].create(
            {'nom': 'Ben', 'prenom': 'Ali', 'fonction': 'medecin', 'centre_id': self.centre.id})
        # 08:00 UTC = 09:00 à Tunis
        self.demain = (fields.Datetime.now() + timedelta(days=1)).replace(
            hour=8, minute=0, second=0, microsecond=0)
        self.env['sante.disponibilite'].create({
            'personnel_id': self.medecin.id, 'jour_semaine': str(self.demain.weekday()),
            'heure_debut': 8, 'heure_fin': 12})
        self.agent = self.env['res.users'].create({
            'name': 'Agent', 'login': 'agent_test', 'sante_centre_id': self.centre.id,
            'groups_id': [(4, self.env.ref('sante.group_sante_agent_accueil').id)]})

    def _rdv(self, nom, date, **vals):
        return self.env['sante.rendezvous'].with_user(self.agent).create(dict(
            {'nom_patient': nom, 'centre_id': self.centre.id,
             'personnel_id': self.medecin.id, 'date_rdv': date}, **vals))

    def test_agent_lit_le_personnel_sans_le_modifier(self):
        personnel = self.medecin.with_user(self.agent)
        self.assertEqual(personnel.nom, 'Ben')
        with self.assertRaises(AccessError):
            personnel.write({'nom': 'X'})

    def test_hors_horaires_et_jour_absent(self):
        for date in (self.demain - timedelta(hours=2),        # 07:00
                     self.demain + timedelta(hours=2, minutes=45),  # 11:45, finit après 12:00
                     self.demain + timedelta(days=1)):        # jour non travaillé
            with self.assertRaises(ValidationError):
                self._rdv('P', date)
        self._rdv('Dernier créneau', self.demain + timedelta(hours=2, minutes=30))

    def test_message_explique_et_propose(self):
        with self.assertRaises(ValidationError) as erreur:
            self._rdv('P', self.demain + timedelta(days=1))
        message = str(erreur.exception)
        self.assertIn('Ben Ali ne travaille pas le', message)
        self.assertIn('Prochains créneaux libres', message)
        self.assertIn('à 08:00', message)
        self.assertIn('Collègues de même fonction', message)

    def test_chevauchement(self):
        premier = self._rdv('A', self.demain)
        for minutes in (0, 15):
            with self.assertRaises(ValidationError):
                self._rdv('B%s' % minutes, self.demain + timedelta(minutes=minutes))
        self._rdv('C', self.demain + timedelta(minutes=30))
        premier.action_annuler()
        self._rdv('D', self.demain)

    def test_boutons(self):
        rdv = self._rdv('A', self.demain)
        rdv.action_prise_en_charge()  # sans arrivée : sans effet
        self.assertFalse(rdv.heure_prise_charge)
        rdv.action_arrivee()
        arrivee = rdv.heure_arrivee
        self.assertTrue(arrivee)
        rdv.action_arrivee()
        self.assertEqual(rdv.heure_arrivee, arrivee)
        rdv.action_prise_en_charge()
        self.assertTrue(rdv.heure_prise_charge)
        self.assertGreaterEqual(rdv.temps_attente, 0)
