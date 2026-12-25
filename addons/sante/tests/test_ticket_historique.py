"""Ticket PDF et historique des rendez-vous."""

from datetime import timedelta

from odoo import fields

from .common import SanteTestCase


class TestTicketHistorique(SanteTestCase):

    def setUp(self):
        super().setUp()
        centre = self.env['sante.centre'].create({'nom': 'Centre Ticket', 'ville': 'Nabeul'})
        self.agent = self.env['res.users'].create({
            'name': 'Agent Ticket', 'login': 'agent_ticket', 'sante_centre_id': centre.id,
            'groups_id': [(4, self.env.ref('sante.group_sante_agent_accueil').id)]})
        demain = (fields.Datetime.now() + timedelta(days=1)).replace(
            hour=8, minute=0, second=0, microsecond=0)
        self.rdv = self.env['sante.rendezvous'].with_user(self.agent).create({
            'nom_patient': 'Patient Ticket', 'centre_id': centre.id, 'date_rdv': demain})
        self._valider_suivi()

    def _valider_suivi(self):
        """Le suivi est écrit juste avant le commit : on le force pendant le test."""
        self.env.flush_all()
        self.env.cr.precommit.run()

    def test_historique_qui_et_quand(self):
        for action, champ in (('action_confirmer', 'statut'),
                              ('action_arrivee', 'heure_arrivee'),
                              ('action_annuler', 'statut')):
            avant = self.rdv.message_ids
            getattr(self.rdv, action)()
            self._valider_suivi()
            message = self.rdv.message_ids - avant
            self.assertEqual(len(message), 1, action)
            self.assertEqual(message.author_id, self.agent.partner_id)
            self.assertTrue(message.date)
            self.assertIn(champ, message.sudo().tracking_value_ids.field_id.mapped('name'))

    def test_ticket(self):
        html = self.env['ir.actions.report'].with_user(self.agent)._render_qweb_html(
            'sante.report_ticket_rdv', self.rdv.ids)[0].decode()
        self.assertIn('Patient Ticket', html)
        self.assertIn('Centre Ticket', html)
        # 08:00 UTC = 09:00 à Tunis
        self.assertIn('à 09:00', html)
