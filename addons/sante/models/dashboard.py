import logging
from datetime import datetime, timedelta
from odoo import api, fields, models
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)


class SanteDashboard(models.AbstractModel):
    _name = 'sante.dashboard'
    _description = 'Dashboard Global - Santé'

    @api.model
    def get_dashboard_data(self, period='30days', centre_id=None):
        """
        Retourne les données du tableau de bord global.
        
        Paramètres:
        - period: '7days', '30days', 'all'
        - centre_id: ID du centre (None = tous les centres accessibles)
        
        Retour:
        {
            'cards': {...},
            'tables': {...},
            'access': {...},
            'filters': {...}
        }
        """
        user = self.env.user
        
        # Vérifier l'accès
        if not self._check_access(user):
            raise AccessError("Accès refusé au tableau de bord")
        
        # Déterminer la période
        today = fields.Date.today()
        if period == '7days':
            start_date = today - timedelta(days=7)
        elif period == '30days':
            start_date = today - timedelta(days=30)
        else:  # 'all'
            start_date = None
        
        # Déterminer les centres accessibles et forcer le centre_id si nécessaire
        centres = self._get_accessible_centres(user, centre_id)
        centre_ids = [c.id for c in centres]
        
        # Pour Responsable: forcer au centre assigné
        forced_centre_id = None
        group_resp = self.env.ref('sante.group_sante_responsable_centre', raise_if_not_found=False)
        if group_resp and user in group_resp.users:
            if user.sante_centre_id:
                forced_centre_id = user.sante_centre_id.id
                centre_ids = [forced_centre_id]
        
        # Construire le domaine de base
        base_domain = [('centre_id', 'in', centre_ids)]
        
        if start_date:
            base_domain.append(('date_rdv', '>=', start_date))
        
        # Calculer les cartes
        cards = self._compute_cards(base_domain, centre_ids)
        
        # Calculer les tables (si l'utilisateur a accès)
        result = {
            'cards': cards,
            'access': {
                'can_view_personnel_details': self._can_view_personnel(user),
                'can_click_through': self._can_click_through(user),
            },
            'filters': {
                'current_period': period,
                'available_periods': ['7days', '30days', 'all'],
                'current_centre_id': forced_centre_id if forced_centre_id else centre_id,
                'available_centres': [{'id': c.id, 'name': c.nom_affiche} for c in centres],
            }
        }
        
        # Ajouter les tables uniquement si l'utilisateur peut les voir
        if self._can_view_tables(user):
            result['tables'] = self._compute_tables(base_domain, centre_ids)
        
        return result
    
    def _check_access(self, user):
        """Vérifier si l'utilisateur a accès au tableau de bord."""
        group_admin = self.env.ref('sante.group_sante_admin', raise_if_not_found=False)
        group_resp = self.env.ref('sante.group_sante_responsable_centre', raise_if_not_found=False)
        group_dir = self.env.ref('sante.group_sante_direction', raise_if_not_found=False)
        
        allowed_groups = [g for g in [group_admin, group_resp, group_dir] if g]
        
        return bool(user.groups_id & self.env['res.groups'].browse([g.id for g in allowed_groups]))
    
    def _get_accessible_centres(self, user, centre_id=None):
        """Retourner les centres accessibles selon le rôle de l'utilisateur."""
        group_admin = self.env.ref('sante.group_sante_admin', raise_if_not_found=False)
        group_resp = self.env.ref('sante.group_sante_responsable_centre', raise_if_not_found=False)
        
        if group_admin and user in group_admin.users:
            # Admin voit tous les centres
            if centre_id:
                return self.env['sante.centre'].browse([centre_id])
            return self.env['sante.centre'].search([])
        
        elif group_resp and user in group_resp.users:
            # Responsable voit son centre uniquement
            if user.sante_centre_id:
                return user.sante_centre_id
            return self.env['sante.centre'].browse([])
        
        else:
            # Direction voit tous les centres (mais sans détails)
            if centre_id:
                return self.env['sante.centre'].browse([centre_id])
            return self.env['sante.centre'].search([])
    
    def _can_view_tables(self, user):
        """Vérifier si l'utilisateur peut voir les tableaux."""
        group_dir = self.env.ref('sante.group_sante_direction', raise_if_not_found=False)
        return not (group_dir and user in group_dir.users)
    
    def _can_view_personnel(self, user):
        """Vérifier si l'utilisateur peut voir les détails du personnel."""
        group_admin = self.env.ref('sante.group_sante_admin', raise_if_not_found=False)
        return group_admin and user in group_admin.users
    
    def _can_click_through(self, user):
        """Vérifier si l'utilisateur peut cliquer sur les cartes."""
        group_dir = self.env.ref('sante.group_sante_direction', raise_if_not_found=False)
        return not (group_dir and user in group_dir.users)
    
    def _compute_cards(self, domain, centre_ids):
        """Calculer les valeurs des cartes KPI."""
        rdv_model = self.env['sante.rendezvous'].sudo()
        personnel_model = self.env['sante.personnel'].sudo()
        equip_model = self.env['sante.equipement'].sudo()
        centre_model = self.env['sante.centre'].sudo()
        
        # RDV: Total
        rdv_total = rdv_model.search_count(domain)
        
        # RDV: Confirmés
        rdv_confirmes = rdv_model.search_count(domain + [('statut', '=', 'confirme')])
        
        # RDV: Taux annulation
        rdv_all = rdv_model.search_count(domain)
        rdv_annules = rdv_model.search_count(domain + [('statut', '=', 'annule')])
        taux_annulation = (rdv_annules / rdv_all * 100) if rdv_all > 0 else 0
        
        # Temps d'attente moyen
        rdv_with_wait = rdv_model.search(domain + [
            ('heure_arrivee', '!=', False),
            ('heure_prise_charge', '!=', False),
        ])
        if rdv_with_wait:
            temps_attente_moyen = sum([r.temps_attente for r in rdv_with_wait]) / len(rdv_with_wait)
        else:
            temps_attente_moyen = None
        
        # Centres
        centres = centre_model.search_count([('id', 'in', centre_ids)])
        
        # Personnel
        personnel = personnel_model.search_count([('centre_id', 'in', centre_ids)])
        
        # Équipements en panne
        equip_panne = equip_model.search_count([('centre_id', 'in', centre_ids), ('etat', '=', 'en_panne')])
        
        # Équipements en maintenance
        equip_maintenance = equip_model.search_count([('centre_id', 'in', centre_ids), ('etat', '=', 'en_maintenance')])
        
        return {
            'rdv_total': rdv_total,
            'rdv_confirmes': rdv_confirmes,
            'taux_annulation': taux_annulation,
            'temps_attente_moyen': temps_attente_moyen,
            'centres': centres,
            'personnel_total': personnel,
            'equipements_panne': equip_panne,
            'equipements_maintenance': equip_maintenance,
        }
    
    def _compute_tables(self, domain, centre_ids):
        """Calculer les données des tableaux."""
        return {
            'personnel_occupation': self._get_personnel_occupation(centre_ids),
            'equipements_panne': self._get_equipment_status(centre_ids, 'en_panne'),
        }
    
    def _get_personnel_occupation(self, centre_ids):
        """Tableau d'occupation du personnel."""
        personnel = self.env['sante.personnel'].sudo().search([('centre_id', 'in', centre_ids)])
        return [{
            'nom': p.display_name,
            'fonction': p.fonction,
            'centre': p.centre_id.nom_affiche,
            'taux_occupation': p.taux_occupation,
        } for p in personnel]
    
    def _get_equipment_status(self, centre_ids, etat=None):
        """Tableau des équipements en panne ou maintenance."""
        domain = [('centre_id', 'in', centre_ids)]
        if etat:
            domain.append(('etat', '=', etat))
        else:
            domain.append(('etat', 'in', ['en_panne', 'en_maintenance']))
        
        equipments = self.env['sante.equipement'].sudo().search(domain)
        return [{
            'nom': e.name,
            'centre': e.centre_id.nom_affiche,
            'etat': e.etat,
            'date_changement': e.date_changement,
        } for e in equipments]
