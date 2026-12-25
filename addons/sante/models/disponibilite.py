from odoo import api, fields, models
from odoo.exceptions import ValidationError

from . import kafka_utils


class Disponibilite(models.Model):
    _name = 'sante.disponibilite'
    _description = 'Disponibilité du personnel'
    _order = 'personnel_id, jour_semaine, heure_debut'

    personnel_id = fields.Many2one(
        'sante.personnel',
        string='Personnel',
        required=True,
        ondelete='cascade',
        help='Membre du personnel'
    )

    jour_semaine = fields.Selection(
        [
            ('0', 'Lundi'),
            ('1', 'Mardi'),
            ('2', 'Mercredi'),
            ('3', 'Jeudi'),
            ('4', 'Vendredi'),
            ('5', 'Samedi'),
            ('6', 'Dimanche'),
        ],
        string='Jour de la semaine',
        required=True,
    )

    heure_debut = fields.Float(
        string='Heure de début',
        required=True,
        help='Heure en format décimal (ex: 8.5 pour 08:30)'
    )

    heure_fin = fields.Float(
        string='Heure de fin',
        required=True,
        help='Heure en format décimal (ex: 17.0 pour 17:00)'
    )

    centre_id = fields.Many2one(
        'sante.centre',
        string='Centre',
        related='personnel_id.centre_id',
        store=True,
        readonly=True,
    )

    _sql_constraints = [
        (
            'check_heures_coherence',
            'CHECK(heure_fin > heure_debut)',
            'L\'heure de fin doit être après l\'heure de début.'
        ),
    ]

    @api.constrains('personnel_id', 'jour_semaine', 'heure_debut', 'heure_fin')
    def _check_pas_chevauchement(self):
        """Vérifier qu'il n'y a pas de chevauchement pour le même personnel le même jour."""
        for record in self:
            conflits = self.search([
                ('personnel_id', '=', record.personnel_id.id),
                ('jour_semaine', '=', record.jour_semaine),
                ('id', '!=', record.id),
                ('heure_debut', '<', record.heure_fin),
                ('heure_fin', '>', record.heure_debut),
            ])
            if conflits:
                raise ValidationError(
                    f"Le personnel {record.personnel_id.nom} {record.personnel_id.prenom} "
                    f"a déjà une disponibilité chevauchante le {record.get_jour_semaine_display()} "
                    f"({record.heure_debut} - {record.heure_fin})."
                )

    def get_jour_semaine_display(self):
        """Retourner le libellé du jour."""
        labels = {
            '0': 'Lundi',
            '1': 'Mardi',
            '2': 'Mercredi',
            '3': 'Jeudi',
            '4': 'Vendredi',
            '5': 'Samedi',
            '6': 'Dimanche',
        }
        return labels.get(self.jour_semaine, 'Unknown')

    def _envoyer_kafka_event(self, event_type):
        """Envoyer un événement Kafka lors d'une création/modification de disponibilité.
        
        Événement Kafka :
        {
            "event_id": "UUID unique par événement",
            "disponibilite_id": int,
            "personnel_id": int,
            "personnel_nom": str,
            "centre_id": "CSB-XXX",
            "delegation_code": "XXXX",
            "event_type": "creation_dispo|modification_dispo|suppression_dispo",
            "jour_semaine": "Lundi",
            "heure_debut": "08:30",
            "heure_fin": "17:00",
            "timestamp": "ISO8601 UTC",
            "source": "odoo"
        }
        """
        import uuid
        from datetime import datetime, timezone

        for record in self:
            centre = record.centre_id
            kafka_utils.send_event(self.env, 'sante.disponibilite.events', {
                'event_id': str(uuid.uuid4()),
                'disponibilite_id': record.id,
                'personnel_id': record.personnel_id.id,
                'personnel_nom': f"{record.personnel_id.nom} {record.personnel_id.prenom}",
                'centre_id': centre.accessflow_centre_id or 'unknown',
                'delegation_code': centre.delegation_id.code_population or 'unknown',
                'event_type': event_type,
                'jour_semaine': record.get_jour_semaine_display(),
                'heure_debut': f"{int(record.heure_debut):02d}:{int((record.heure_debut % 1) * 60):02d}",
                'heure_fin': f"{int(record.heure_fin):02d}:{int((record.heure_fin % 1) * 60):02d}",
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'source': 'odoo',
            })

    @api.model_create_multi
    def create(self, vals_list):
        """Créer et envoyer événement Kafka."""
        result = super().create(vals_list)
        result._envoyer_kafka_event('creation_dispo')
        self.env['sante.personnel'].invalidate_model(['taux_occupation'])
        return result

    def write(self, vals):
        """Modifier et envoyer événement Kafka."""
        result = super().write(vals)
        self._envoyer_kafka_event('modification_dispo')
        self.env['sante.personnel'].invalidate_model(['taux_occupation'])
        return result

    def unlink(self):
        """Supprimer et envoyer événement Kafka."""
        self._envoyer_kafka_event('suppression_dispo')
        result = super().unlink()
        self.env['sante.personnel'].invalidate_model(['taux_occupation'])
        return result
