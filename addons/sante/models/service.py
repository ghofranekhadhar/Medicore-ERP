from odoo import fields, models


class Service(models.Model):
    _name = 'sante.service'
    _description = 'Service de santé'
    _rec_name = 'name'

    code = fields.Char(string='Code', required=True)
    name = fields.Char(string='Nom', required=True)

    _sql_constraints = [
        (
            'code_unique',
            'unique(code)',
            'Le code du service doit être unique.',
        ),
    ]
