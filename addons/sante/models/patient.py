from odoo import api, fields, models


class Patient(models.Model):
    _name = 'sante.patient'
    _description = 'Patient'
    _order = 'name'

    name = fields.Char(string='Nom complet', required=True)
    centre_id = fields.Many2one(
        'sante.centre',
        string='Centre de santé',
        required=True,
        ondelete='restrict',
        default=lambda self: self.env.user.sante_centre_id,
    )
    date_naissance = fields.Date(string='Date de naissance')
    telephone = fields.Char(string='Téléphone')
    rendezvous_ids = fields.One2many('sante.rendezvous', 'patient_id', string='Rendez-vous')
