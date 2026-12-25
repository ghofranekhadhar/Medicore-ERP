import json
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import ValidationError


_logger = logging.getLogger(__name__)

# Durée d'un rendez-vous (même estimation que le taux d'occupation)
_DUREE_RDV_MIN = 30
# Les heures de disponibilité sont saisies en heure locale tunisienne
_FUSEAU = pytz.timezone('Africa/Tunis')

_JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']


def _hm(valeur):
    heures, minutes = divmod(round(valeur * 60), 60)
    return f"{heures:02d}:{minutes:02d}"


def _dans_les_plages(moment, plages):
    """Le créneau qui commence à `moment` (heure locale) tient-il dans une plage (jour, début, fin) ?"""
    debut = moment.hour + moment.minute / 60
    fin = debut + _DUREE_RDV_MIN / 60
    return any(jour == moment.weekday() and d <= debut + 0.001 and fin <= f + 0.001
               for jour, d, f in plages)


def _est_libre(moment, occupes):
    duree = timedelta(minutes=_DUREE_RDV_MIN)
    return all(abs(moment - autre) >= duree for autre in occupes)


def _creneaux_libres(plages, occupes, depart, maintenant, nombre=3):
    """Premiers créneaux libres à partir du jour `depart`, sur 14 jours (heures locales)."""
    libres = []
    for decalage in range(14):
        jour = depart + timedelta(days=decalage)
        for plage_jour, debut, fin in sorted(plages):
            if plage_jour != jour.weekday():
                continue
            minutes = round(debut * 60)
            while minutes + _DUREE_RDV_MIN <= round(fin * 60):
                moment = datetime(jour.year, jour.month, jour.day) + timedelta(minutes=minutes)
                if moment > maintenant and _est_libre(moment, occupes):
                    libres.append(moment)
                    if len(libres) == nombre:
                        return libres
                minutes += _DUREE_RDV_MIN
    return libres


_KAFKA_STATUS = {
    'attente': 'en_attente',
    'confirme': 'confirme',
    'annule': 'annule',
}


class Rendezvous(models.Model):
    _name = 'sante.rendezvous'
    _description = 'Rendez-vous'
    # Historique : qui a fait quoi, et quand (champs marqués tracking=True)
    _inherit = ['mail.thread']
    _rec_name = 'nom_patient'

    patient_id = fields.Many2one(
        'sante.patient',
        string='Patient',
        ondelete='restrict',
        domain="[('centre_id', '=', centre_id)]",
    )

    # Repris de la fiche patient ; conservé pour les listes, les tests et les imports
    nom_patient = fields.Char(
        string='Nom du patient',
        compute='_compute_nom_patient',
        store=True,
        readonly=False,
        precompute=True,
        required=True
    )

    centre_id = fields.Many2one(
        'sante.centre',
        string='Centre de santé',
        required=True,
        tracking=True
    )

    service_id = fields.Many2one(
        'sante.service',
        string='Service',
        tracking=True,
    )

    personnel_id = fields.Many2one(
        'sante.personnel',
        string='Personnel en charge',
        help='Membre du personnel responsable de ce rendez-vous',
        domain="[('centre_id', '=', centre_id)]",
        readonly=False,
        tracking=True,
    )

    date_rdv = fields.Datetime(
        string='Date et heure',
        required=True,
        tracking=True
    )

    heure_arrivee = fields.Datetime(
        string='Heure d\'arrivée',
        tracking=True,
        help='Moment où le patient arrive au centre'
    )

    heure_prise_charge = fields.Datetime(
        string='Heure de prise en charge',
        tracking=True,
        help='Moment où le patient est pris en charge par le personnel'
    )

    # SPEC AFFLUENCE : "Patients en attente" = arrivés, pas encore pris en charge, pas annulés
    # Formule : COUNT(heure_arrivee NOT NULL AND heure_prise_charge IS NULL AND statut != 'annule')
    # Un patient sort de l'affluence quand heure_prise_charge est remplie OU statut='annule'

    temps_attente = fields.Integer(
        string='Temps d\'attente (min)',
        compute='_compute_temps_attente',
        store=True,
        help='Temps d\'attente en minutes (heure_prise_charge - heure_arrivee)'
    )

    event_id = fields.Char(
        string='Event ID RDV',
        default=lambda self: str(uuid.uuid4()),
        copy=False,
        readonly=True,
        help='Identifiant unique du RDV (généré une fois à la création)'
    )

    statut = fields.Selection(
        [
            ('attente', 'En attente'),
            ('confirme', 'Confirmé'),
            ('annule', 'Annulé'),
        ],
        string='Statut',
        default='attente',
        required=True,
        tracking=True
    )

    _sql_constraints = [
        (
            'rdv_unique_par_centre_date',
            'unique(centre_id, date_rdv, nom_patient)',
            'Un RDV avec le même patient, centre et créneau existe déjà.',
        ),
    ]

    @api.depends('patient_id.name')
    def _compute_nom_patient(self):
        for record in self:
            if record.patient_id:
                record.nom_patient = record.patient_id.name

    @api.constrains('patient_id', 'centre_id')
    def _check_patient_centre(self):
        for record in self:
            if record.patient_id and record.patient_id.centre_id != record.centre_id:
                raise ValidationError("Ce patient appartient à un autre centre.")

    @api.constrains('date_rdv')
    def _check_date_non_passee(self):
        """Refuse un RDV passé. 5 minutes de marge pour un patient enregistré sur place.

        Le contexte sante_autoriser_passe sert à reprendre un historique (démo, import).
        """
        if self.env.context.get('sante_autoriser_passe'):
            return
        limite = fields.Datetime.now() - timedelta(minutes=5)
        for record in self:
            if record.date_rdv and record.date_rdv < limite:
                raise ValidationError("Impossible d'enregistrer un rendez-vous à une date passée.")

    @api.constrains('personnel_id', 'date_rdv', 'statut')
    def _check_personnel_disponible(self):
        """Refuse un RDV hors disponibilité ou qui chevauche un autre RDV du même personnel.

        Un membre sans aucune disponibilité saisie est considéré comme non planifié :
        seul le chevauchement est alors vérifié.
        """
        if self.env.context.get('sante_autoriser_passe'):
            return
        for record in self:
            if not record.personnel_id or not record.date_rdv or record.statut == 'annule':
                continue
            personnel = record.personnel_id.sudo()
            nom = f"{personnel.nom} {personnel.prenom}"
            local = self._en_heure_locale(record.date_rdv)
            plages = self._plages_personnel(personnel)
            occupes = self._heures_occupees(personnel, record)

            raison = None
            if plages and not any(jour == local.weekday() for jour, _d, _f in plages):
                raison = f"{nom} ne travaille pas le {_JOURS[local.weekday()]}."
            elif plages and not _dans_les_plages(local, plages):
                horaires = ', '.join(
                    f"{_hm(d)} - {_hm(f)}" for jour, d, f in sorted(plages)
                    if jour == local.weekday())
                raison = (f"{nom} ne travaille pas à {local:%H:%M} le {_JOURS[local.weekday()]} "
                          f"(horaires de ce jour : {horaires} ; un rendez-vous dure "
                          f"{_DUREE_RDV_MIN} minutes).")
            elif not _est_libre(local, occupes):
                prises = ', '.join(
                    f"{h:%H:%M}" for h in sorted(occupes) if not _est_libre(local, [h]))
                raison = f"{nom} a déjà un rendez-vous à {prises}."
            if raison:
                raise ValidationError(self._message_indisponibilite(record, local, plages, occupes, raison))

    @staticmethod
    def _en_heure_locale(date_utc):
        return pytz.utc.localize(date_utc).astimezone(_FUSEAU).replace(tzinfo=None)

    def _plages_personnel(self, personnel):
        dispos = self.env['sante.disponibilite'].sudo().search([('personnel_id', '=', personnel.id)])
        return [(int(d.jour_semaine), d.heure_debut, d.heure_fin) for d in dispos]

    def _heures_occupees(self, personnel, record):
        """Heures locales des autres rendez-vous non annulés de ce membre du personnel."""
        autres = self.sudo().search([
            ('id', '!=', record.id),
            ('personnel_id', '=', personnel.id),
            ('statut', '!=', 'annule'),
            ('date_rdv', '>', record.date_rdv - timedelta(days=1)),
            ('date_rdv', '<', record.date_rdv + timedelta(days=15)),
        ])
        return [self._en_heure_locale(a.date_rdv) for a in autres]

    def _message_indisponibilite(self, record, local, plages, occupes, raison):
        """Explique le refus et propose des solutions (sans nom de patient)."""
        personnel = record.personnel_id.sudo()
        lignes = [
            "Rendez-vous impossible.",
            "",
            f"Demandé : {_JOURS[local.weekday()]} {local:%d/%m/%Y à %H:%M}",
            f"Raison : {raison}",
        ]
        if plages:
            horaires = ', '.join(f"{_JOURS[j]} {_hm(d)} - {_hm(f)}" for j, d, f in sorted(plages))
            lignes.append(f"Horaires de la semaine : {horaires}")
            libres = _creneaux_libres(
                plages, occupes, local.date(), self._en_heure_locale(fields.Datetime.now()))
            lignes += ["", f"Prochains créneaux libres de {personnel.nom} {personnel.prenom} :"]
            lignes += [f"  • {_JOURS[c.weekday()]} {c:%d/%m/%Y à %H:%M}" for c in libres] or [
                "  • aucun dans les 14 prochains jours"]

        collegues = self.env['sante.personnel'].sudo().search([
            ('id', '!=', personnel.id),
            ('centre_id', '=', record.centre_id.id),
            ('fonction', '=', personnel.fonction),
        ])
        disponibles = []
        for collegue in collegues:
            ses_plages = self._plages_personnel(collegue)
            if (_dans_les_plages(local, ses_plages)
                    and _est_libre(local, self._heures_occupees(collegue, record))):
                disponibles.append(f"  • {collegue.nom} {collegue.prenom}")
        lignes += ["", "Collègues de même fonction disponibles à cette heure :"]
        lignes += disponibles or ["  • aucun"]
        return "\n".join(lignes)

    def heure_locale_rdv(self):
        """Date du RDV en heure tunisienne, pour le ticket (indépendant du fuseau de l'utilisateur)."""
        self.ensure_one()
        local = pytz.utc.localize(self.date_rdv).astimezone(_FUSEAU)
        return local.strftime('%d/%m/%Y à %H:%M')

    @api.depends('heure_arrivee', 'heure_prise_charge')
    def _compute_temps_attente(self):
        """Calcule le temps d'attente en minutes (null si prise_charge manquante)."""
        for record in self:
            if record.heure_arrivee and record.heure_prise_charge:
                delta = record.heure_prise_charge - record.heure_arrivee
                record.temps_attente = int(delta.total_seconds() / 60)
            else:
                record.temps_attente = None

    @api.constrains('heure_arrivee', 'heure_prise_charge')
    def _check_heures_coherence(self):
        """Valide que heure_prise_charge >= heure_arrivee et que prise_charge nécessite arrivee."""
        for record in self:
            # Refuser prise en charge sans arrivée
            if record.heure_prise_charge and not record.heure_arrivee:
                raise ValidationError(
                    "Impossible de remplir l'heure de prise en charge sans heure d'arrivée."
                )
            # Vérifier cohérence des deux
            if record.heure_arrivee and record.heure_prise_charge:
                if record.heure_prise_charge < record.heure_arrivee:
                    raise ValidationError(
                        f"L'heure de prise en charge ({record.heure_prise_charge}) "
                        f"ne peut pas être antérieure à l'heure d'arrivée ({record.heure_arrivee})"
                    )

    def _send_kafka_event(self, event_type):
        """
        Méthode centrale d'envoi Kafka (async, non-bloquant).
        Vérifies d'abord si Kafka est activé avant ANY import.
        
        LOGIQUE: Paramètre absent ou '1'/'true'/'yes'/'on' = ACTIVÉ (défaut production)
                 Explicite 'False' = DÉSACTIVÉ (tests uniquement)
        """
        try:
            # VÉRIFIER si Kafka est EXPLICITEMENT DESACTIVÉ
            parameters = self.env['ir.config_parameter'].sudo()
            enabled = parameters.get_param('sante.kafka.enabled')
            
            # Si absent (None) → activé (production par défaut)
            # Si présent et 'False' → désactivé (tests)
            if enabled is not None and str(enabled).lower() in ('0', 'false', 'no', 'off'):
                _logger.debug(f"Kafka explicitly disabled, event {event_type} RDV {self.id} not sent")
                return
            
            # NOW import Kafka (si absent ou activé)
            from kafka import KafkaProducer
            import threading
            from datetime import datetime, timezone
            
            centre = self.centre_id
            delegation = centre.delegation_id
            
            if not centre.accessflow_centre_id or not delegation:
                _logger.warning(f"RDV {self.id} sans accessflow_centre_id ou delegation, event_type={event_type} non envoyé")
                return
            
            bootstrap_servers = parameters.get_param('sante.kafka.bootstrap_servers')
            if not bootstrap_servers:
                _logger.warning(f"sante.kafka.bootstrap_servers non configuré, event {event_type} RDV {self.id} non envoyé")
                return
            
            topic = parameters.get_param('sante.kafka.topic.events', default='sante.rendezvous.events')
            
            # Event ID unique PER EVENT
            event_id = str(uuid.uuid4())
            
            event = {
                'event_id': event_id,
                'rdv_id': self.id,
                'event_type': event_type,
                'centre_id': centre.accessflow_centre_id,
                'delegation_code': int(delegation.code_population),
                'heure_arrivee': self.heure_arrivee.isoformat() if self.heure_arrivee else None,
                'heure_prise_charge': self.heure_prise_charge.isoformat() if self.heure_prise_charge else None,
                'temps_attente_min': self.temps_attente,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'source': 'odoo',
            }
            
            def send_async():
                try:
                    producer = KafkaProducer(
                        bootstrap_servers=[s.strip() for s in bootstrap_servers.split(',')],
                        key_serializer=lambda k: k.encode('utf-8') if k else b'',
                        value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
                    )
                    producer.send(topic, key=event_id, value=event)
                    producer.flush(timeout=5)
                    producer.close(timeout=5)
                    _logger.info(f"Event Kafka OK : {event_type} RDV {self.id} event_id={event_id}")
                except Exception as e:
                    _logger.exception(f"Erreur envoi Kafka event {event_type} RDV {self.id} : {e}")
            
            # Envoyer async
            thread = threading.Thread(target=send_async, daemon=True)
            thread.start()
            
        except ImportError:
            _logger.warning("kafka-python non installé, events Kafka désactivés")
        except Exception as e:
            _logger.exception(f"Erreur _send_kafka_event : {e}")

    def _envoyer_kafka_event(self, event_type):
        """Wrapper pour compatibilité."""
        return self._send_kafka_event(event_type)

    @api.model_create_multi
    def create(self, vals_list):
        """Sur création RDV, envoyer event 'creation' à Kafka et recalculer taux occupation."""
        records = super().create(vals_list)
        for record in records:
            record._envoyer_kafka_event('creation')
        self.env['sante.personnel'].invalidate_model(['taux_occupation'])
        return records

    def write(self, vals):
        """Sur modification, envoyer event et recalculer taux occupation."""
        result = super().write(vals)
        
        # Détecter quel champ a changé et envoyer l'event approprié
        if 'statut' in vals:
            statut = vals['statut']
            if statut == 'confirme':
                self._envoyer_kafka_event('confirmation')
            elif statut == 'annule':
                self._envoyer_kafka_event('annulation')
        
        if 'heure_arrivee' in vals and vals['heure_arrivee']:
            self._envoyer_kafka_event('arrivee')
        
        if 'heure_prise_charge' in vals and vals['heure_prise_charge']:
            self._envoyer_kafka_event('prise_charge')
        
        if {'personnel_id', 'statut', 'date_rdv'} & set(vals):
            self.env['sante.personnel'].invalidate_model(['taux_occupation'])

        return result

    @api.model
    def _build_kafka_aggregates(self, date_from, date_to):
        """Build anonymized rendez-vous aggregates for the half-open date range.

        Patient fields are deliberately neither read nor present in the output.
        """
        date_from = fields.Date.to_date(date_from)
        date_to = fields.Date.to_date(date_to)
        start = fields.Datetime.to_string(date_from)
        end = fields.Datetime.to_string(date_to)
        rendezvous = self.search([
            ('date_rdv', '>=', start),
            ('date_rdv', '<', end),
        ])
        aggregates = defaultdict(int)

        for rendezvous_record in rendezvous:
            centre = rendezvous_record.centre_id
            delegation = centre.delegation_id
            if not centre.accessflow_centre_id or not delegation:
                continue

            service_code = rendezvous_record.service_id.code or 'non_renseigne'
            statut = _KAFKA_STATUS.get(rendezvous_record.statut)
            if not statut:
                continue

            rendezvous_date = fields.Datetime.to_datetime(
                rendezvous_record.date_rdv
            ).date().isoformat()
            aggregates[(
                rendezvous_date,
                centre.accessflow_centre_id,
                delegation.code_population,
                service_code,
                statut,
            )] += 1

        return [
            {
                'date': rendezvous_date,
                'centre_id': centre_id,
                'delegation_code': int(delegation_code),
                'type_evenement': 'rendezvous',
                'statut': statut,
                'service': service_code,
                'nombre': nombre,
            }
            for (
                rendezvous_date,
                centre_id,
                delegation_code,
                service_code,
                statut,
            ), nombre in sorted(aggregates.items())
        ]

    @api.model
    def dry_run_kafka_export(self, date_from, date_to):
        """Log and return anonymized aggregates without sending to Kafka."""
        payloads = self._build_kafka_aggregates(date_from, date_to)
        for payload in payloads:
            _logger.info('Kafka rendez-vous dry-run: %s', json.dumps(payload, sort_keys=True))
        return payloads

    @api.model
    def _send_kafka_aggregates(self, payloads):
        parameters = self.env['ir.config_parameter'].sudo()
        enabled = parameters.get_param('sante.kafka.enabled', default='False')
        if str(enabled).lower() not in ('1', 'true', 'yes', 'on'):
            _logger.info('Kafka export disabled by sante.kafka.enabled.')
            return 0

        bootstrap_servers = parameters.get_param('sante.kafka.bootstrap_servers')
        topic = parameters.get_param(
            'sante.kafka.topic', default='sante.rendezvous.agreges'
        )
        if not bootstrap_servers:
            _logger.error('Kafka export skipped: sante.kafka.bootstrap_servers is not configured.')
            return 0

        try:
            from kafka import KafkaProducer

            producer = KafkaProducer(
                bootstrap_servers=[server.strip() for server in bootstrap_servers.split(',')],
                key_serializer=lambda key: key.encode('utf-8'),
                value_serializer=lambda value: json.dumps(value, sort_keys=True).encode('utf-8'),
            )
            for payload in payloads:
                message_key = '{date}|{centre_id}|{service}|{statut}'.format(**payload)
                producer.send(topic, key=message_key, value=payload).get(timeout=10)
            producer.flush(timeout=10)
            producer.close(timeout=10)
            return len(payloads)
        except Exception:
            _logger.exception('Kafka export failed; Odoo continues without interrupting its work.')
            return 0

    @api.model
    def export_kafka_aggregates(self, date_from, date_to):
        """Build and send only anonymized, aggregated rendez-vous events."""
        payloads = self._build_kafka_aggregates(date_from, date_to)
        return self._send_kafka_aggregates(payloads)

    @api.model
    def _cron_export_kafka_yesterday(self):
        today = fields.Date.context_today(self)
        yesterday = today - timedelta(days=1)
        return self.export_kafka_aggregates(yesterday, today)

    def unlink(self):
        result = super().unlink()
        self.env['sante.personnel'].invalidate_model(['taux_occupation'])
        return result

    def action_arrivee(self):
        """Bouton : le patient arrive au centre."""
        for record in self:
            if record.statut != 'annule' and not record.heure_arrivee:
                record.heure_arrivee = fields.Datetime.now()

    def action_prise_en_charge(self):
        """Bouton : le patient est pris en charge."""
        for record in self:
            if record.statut != 'annule' and record.heure_arrivee and not record.heure_prise_charge:
                record.heure_prise_charge = fields.Datetime.now()

    def action_confirmer(self):
        """Bouton : Confirmer le RDV."""
        self.write({'statut': 'confirme'})
    
    def action_annuler(self):
        """Bouton : Annuler le RDV."""
        self.write({'statut': 'annule'})
