from odoo import fields, models


class Delegation(models.Model):
    _name = 'sante.delegation'
    _description = 'Délégation AccessFlow'
    _rec_name = 'name'

    name = fields.Char(string='Nom', required=True)
    code_population = fields.Char(string='Code population', required=True)
    deleg_id = fields.Integer(string='Identifiant géographique', required=True)
    adm_id = fields.Char(string='Identifiant administratif')
    hasc = fields.Char(string='Code HASC')
    centre_ids = fields.One2many(
        'sante.centre',
        'delegation_id',
        string='Centres de santé',
    )

    _sql_constraints = [
        (
            'code_population_unique',
            'unique(code_population)',
            'Le code population doit être unique.',
        ),
    ]
