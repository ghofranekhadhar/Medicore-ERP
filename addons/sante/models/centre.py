import csv
import csv
import re

from odoo import api, fields, models


class Centre(models.Model):
    _name = 'sante.centre'
    _description = 'Centre de santé'
    _rec_name = 'nom'
    _rec_names_search = ['nom', 'nom_affiche']  # Search in both fields

    nom = fields.Char(string='Nom du centre', required=True)
    nom_affiche = fields.Char(
        string='Nom affiché',
        compute='_compute_nom_affiche',
        store=True,
        readonly=False,
        help='Nom affiché à l\'écran. Reprend "nom" par défaut, modifiable à la main.'
    )
    ville = fields.Char(string='Ville', required=True)
    horaires = fields.Char(string='Horaires')
    accessflow_centre_id = fields.Char(
        string='Identifiant AccessFlow',
        copy=False,
    )
    delegation_id = fields.Many2one(
        'sante.delegation',
        string='Délégation',
    )
    accessflow_delegation_code = fields.Char(
        string='Code délégation AccessFlow',
        related='delegation_id.code_population',
        store=True,
        readonly=True,
    )

    adresse = fields.Char(string='Adresse')
    telephone = fields.Char(string='Téléphone')
    capacite = fields.Integer(string='Capacité (places)', help='Nombre de places disponibles')
    latitude = fields.Float(string='Latitude', digits=(10, 6))
    longitude = fields.Float(string='Longitude', digits=(10, 6))
    source_position = fields.Selection([
        ('gps', 'GPS'),
        ('estimation', 'Estimation'),
        ('manuel', 'Manuel'),
    ], string='Source de la position')

    affluence_en_attente = fields.Integer(
        string='Patients en attente',
        compute='_compute_affluence_display',
        help='Lus depuis Redis (API AccessFlow)'
    )

    affluence_attente_moyenne = fields.Char(
        string='Attente moyenne (min)',
        compute='_compute_affluence_display',
        help='Lus depuis Redis (API AccessFlow)'
    )

    date_derniere_mise_a_jour = fields.Datetime(
        string='Dernière mise à jour',
        compute='_compute_affluence_display',
        help='Date de dernière synchronisation avec l\'API'
    )

    _sql_constraints = [
        (
            'accessflow_centre_id_unique',
            'unique(accessflow_centre_id)',
            "L'identifiant AccessFlow du centre doit être unique.",
        ),
    ]

    @api.depends('nom')
    def _compute_nom_affiche(self):
        """Compute nom_affiche: reprendre nom seulement si vide (ne jamais écraser correction manuelle)."""
        for record in self:
            # Si nom_affiche est vide, le remplir avec nom
            if not record.nom_affiche:
                record.nom_affiche = record.nom
            # Sinon, laisser la valeur existante (correction manuelle)

    @api.model_create_multi
    def create(self, vals_list):
        """On create: if nom_affiche is not provided, use nom as default."""
        for vals in vals_list:
            if 'nom_affiche' not in vals or not vals['nom_affiche']:
                vals['nom_affiche'] = vals.get('nom', '')
        return super().create(vals_list)

    def _get_affluence_realtime(self):
        """Lire affluence depuis Redis via API AccessFlow (timeout 2s)."""
        try:
            import requests
            from datetime import datetime
            
            if not self.accessflow_centre_id:
                return None
            
            url = f"http://127.0.0.1:8090/centre/{self.accessflow_centre_id}/affluence"
            response = requests.get(url, timeout=2)
            
            if response.status_code == 200:
                data = response.json()
                return {
                    'en_attente': data.get('en_attente'),
                    'attente_moyenne': data.get('attente_moyenne'),
                    'timestamp': datetime.now(),
                }
        except Exception:
            pass
        
        return None

    @api.depends('accessflow_centre_id')
    def _compute_affluence_display(self):
        """Afficher affluence temps réel (NA si indisponible)."""
        for record in self:
            affluence = record._get_affluence_realtime()
            if affluence:
                # en_attente: afficher valeur ou "NA"
                en_attente = affluence['en_attente']
                record.affluence_en_attente = en_attente if en_attente is not None else 0
                
                # attente_moyenne: afficher avec 1 décimale ou "NA"
                attente_moyenne = affluence['attente_moyenne']
                if attente_moyenne is not None and isinstance(attente_moyenne, (int, float)):
                    try:
                        record.affluence_attente_moyenne = f"{float(attente_moyenne):.1f}"
                    except (ValueError, TypeError):
                        record.affluence_attente_moyenne = "NA"
                else:
                    record.affluence_attente_moyenne = "NA"
                
                # date_derniere_mise_a_jour
                record.date_derniere_mise_a_jour = affluence['timestamp']
            else:
                record.affluence_en_attente = 0
                record.affluence_attente_moyenne = "NA"
                record.date_derniere_mise_a_jour = None

    @api.model
    def import_accessflow_centres_reference(self, reference_path):
        """Create or update centres from the validated AccessFlow reference CSV.

        The fixed `CSB-001` to `CSB-093` identifiers are the idempotency key:
        rerunning this method updates those centres rather than creating copies.
        """
        required_columns = {
            'centre_id', 'nom', 'localite', 'delegation_code', 'delegation_nom',
        }
        with open(reference_path, encoding='utf-8-sig', newline='') as reference_file:
            rows = list(csv.DictReader(reference_file))

        if len(rows) < 93:
            raise ValueError('Le fichier de référence doit contenir au moins les 93 centres initiaux.')
        if set(rows[0]) != required_columns:
            raise ValueError('Les colonnes du fichier de référence ne sont pas conformes.')

        centre_ids = [row['centre_id'] for row in rows]
        expected_ids = ['CSB-%03d' % number for number in range(1, len(rows) + 1)]
        if sorted(centre_ids) != expected_ids:
            raise ValueError('Les identifiants de centres doivent former une séquence continue sans renumérotation.')
        if any(not re.fullmatch(r'\d{4}', row['delegation_code']) for row in rows):
            raise ValueError('Un code de délégation est invalide.')

        delegation_codes = list({row['delegation_code'] for row in rows})
        delegations = self.env['sante.delegation'].search([
            ('code_population', 'in', delegation_codes),
        ])
        delegation_by_code = {delegation.code_population: delegation for delegation in delegations}
        missing_codes = set(delegation_codes) - set(delegation_by_code)
        if missing_codes:
            raise ValueError('Délégations introuvables : %s.' % ', '.join(sorted(missing_codes)))

        created = 0
        updated = 0
        for row in rows:
            values = {
                'nom': row['nom'],
                'ville': row['localite'],
                'horaires': False,
                'accessflow_centre_id': row['centre_id'],
                'delegation_id': delegation_by_code[row['delegation_code']].id,
            }
            centre = self.search([
                ('accessflow_centre_id', '=', row['centre_id']),
            ], limit=1)
            if centre:
                centre.write(values)
                updated += 1
            else:
                self.create(values)
                created += 1

        return {'created': created, 'updated': updated, 'total': len(rows)}
