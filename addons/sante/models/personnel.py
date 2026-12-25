from datetime import datetime, time, timedelta

from odoo import api, models, fields


class Personnel(models.Model):
    _name = 'sante.personnel'
    _description = 'Personnel du centre de santé'

    _rec_name = 'nom'

    nom = fields.Char(
        string='Nom',
        required=True
    )

    prenom = fields.Char(
        string='Prénom',
        required=True
    )

    fonction = fields.Selection(
        [
            ('medecin', 'Médecin'),
            ('infirmier', 'Infirmier'),
            ('secretaire', 'Secrétaire'),
            ('autre', 'Autre'),
        ],
        string='Fonction',
        required=True
    )

    telephone = fields.Char(string='Téléphone')

    centre_id = fields.Many2one(
        'sante.centre',
        string='Centre de santé',
        required=True
    )

    display_name = fields.Char(
        string='Affichage',
        compute='_compute_display_name',
        store=True,
        help='Affichage "Nom Prénom (Fonction)" pour les listes'
    )

    taux_occupation = fields.Char(
        string='Taux d\'occupation (%)',
        compute='_compute_taux_occupation',
        store=False,
        help='Rendez-vous des 7 prochains jours (30 min chacun) sur les heures disponibles d\'une semaine. NA si aucune disponibilité.'
    )

    @api.depends('nom', 'prenom', 'fonction')
    def _compute_display_name(self):
        """Calculer "Nom Prénom (Fonction)" pour l'affichage."""
        for record in self:
            # Chercher le label de la fonction
            fonction_dict = dict(self._fields['fonction'].selection)
            fonction_label = fonction_dict.get(record.fonction, record.fonction)
            # Format: "Nom Prénom (Fonction)"
            record.display_name = f"{record.nom} {record.prenom} ({fonction_label})"

    @api.depends('centre_id')
    def _compute_taux_occupation(self):
        """Calculer le taux d'occupation du personnel.
        
        Formule : (minutes de RDV non annulés sur 7 jours à partir d'aujourd'hui
        / minutes disponibles par semaine) * 100
        NA si aucune disponibilité définie.
        """
        debut = datetime.combine(fields.Date.context_today(self), time.min)
        fin = debut + timedelta(days=7)
        for record in self:
            # Récupérer les disponibilités
            disponibilites = self.env['sante.disponibilite'].search([
                ('personnel_id', '=', record.id),
            ])
            
            if not disponibilites:
                record.taux_occupation = "NA"
                continue
            
            # Calculer minutes disponibles (par semaine)
            minutes_disponibles = 0
            for dispo in disponibilites:
                duree = dispo.heure_fin - dispo.heure_debut
                minutes_disponibles += duree * 60
            
            if minutes_disponibles <= 0:
                record.taux_occupation = "NA"
                continue
            
            # Calculer minutes de RDV assignés à ce personnel (pris en charge = confirmés)
            rdvs = self.env['sante.rendezvous'].search([
                ('personnel_id', '=', record.id),
                ('statut', '!=', 'annule'),  # Exclure les annulés
                ('date_rdv', '>=', debut),
                ('date_rdv', '<', fin),
            ])
            
            # Estimer ~30 min par RDV par défaut (peut être amélioré avec temps_attente)
            minutes_rdv = len(rdvs) * 30
            
            if minutes_rdv == 0:
                record.taux_occupation = "0%"
            else:
                taux = min(100, int((minutes_rdv / minutes_disponibles) * 100))
                record.taux_occupation = f"{taux}%"