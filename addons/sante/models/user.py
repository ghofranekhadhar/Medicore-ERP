"""Extension du modèle res.users pour l'assignation de centre."""

from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    sante_centre_id = fields.Many2one(
        'sante.centre',
        string='Centre de santé assigné',
        help='Centre pour lequel cet utilisateur est responsable ou agent d\'accueil.'
    )
