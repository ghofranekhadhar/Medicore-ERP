from odoo import api, fields, models

from . import kafka_utils


class Equipement(models.Model):
    _name = 'sante.equipement'
    _description = 'Équipement du centre de santé'

    name = fields.Char(
        string='Nom',
        required=True,
        help='Nom de l\'équipement (ex: Tensimètre, Glucomètre)'
    )

    centre_id = fields.Many2one(
        'sante.centre',
        string='Centre',
        required=True,
        ondelete='cascade',
        help='Centre de santé propriétaire de cet équipement'
    )

    etat = fields.Selection(
        [
            ('disponible', 'Disponible'),
            ('en_panne', 'En panne'),
            ('en_maintenance', 'En maintenance'),
        ],
        string='État',
        required=True,
        default='disponible',
        help='État actuel de l\'équipement'
    )

    date_changement = fields.Datetime(
        string='Date du dernier changement d\'état',
        readonly=True,
        help='Enregistre automatiquement le timestamp du dernier changement d\'état'
    )

    description = fields.Text(
        string='Description',
        help='Détails supplémentaires (localisation, modèle, notes de maintenance)'
    )

    _sql_constraints = [
        (
            'name_centre_unique',
            'unique(name, centre_id)',
            'Un équipement avec ce nom existe déjà dans ce centre.'
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        """Enregistrer date_changement à la création."""
        for vals in vals_list:
            vals['date_changement'] = fields.Datetime.now()
        
        return super().create(vals_list)

    def write(self, vals):
        """Enregistrer date_changement et envoyer un événement Kafka si l'état change."""
        anciens = {}
        if 'etat' in vals:
            vals = dict(vals, date_changement=fields.Datetime.now())
            anciens = {r.id: r.etat for r in self if r.etat != vals['etat']}
        result = super().write(vals)
        self.browse(anciens)._envoyer_kafka_event(anciens)
        return result

    def _envoyer_kafka_event(self, anciens_etats):
        """Un événement par équipement dont l'état a changé."""
        import uuid
        from datetime import datetime, timezone

        for record in self:
            centre = record.centre_id
            kafka_utils.send_event(self.env, 'sante.equipement.events', {
                'event_id': str(uuid.uuid4()),
                'equipement_id': record.id,
                'equipement_name': record.name,
                'centre_id': centre.accessflow_centre_id or 'unknown',
                'delegation_code': centre.delegation_id.code_population or 'unknown',
                'event_type': 'changement_etat',
                'ancien_etat': anciens_etats[record.id],
                'nouvel_etat': record.etat,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'source': 'odoo',
            })
