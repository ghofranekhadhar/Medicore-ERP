# COMPRENDRE le module Sante

Ce document décrit ce qu'est réellement le code, sans interprétation.

---

## 1. MODÈLES : champs, relations et contraintes

### Delegation (sante.delegation)

| Champ | Type | Obligatoire | Contrainte |
|-------|------|-------------|-----------|
| `name` | Char | ✓ | — |
| `code_population` | Char | ✓ | UNIQUE |
| `deleg_id` | Integer | ✓ | — |
| `adm_id` | Char | | — |
| `hasc` | Char | | — |
| `centre_ids` | O2M (Centre) | | — |

**Source** : `models/delegation.py` lignes 4-27

---

### Service (sante.service)

| Champ | Type | Obligatoire | Contrainte |
|-------|------|-------------|-----------|
| `code` | Char | ✓ | UNIQUE |
| `name` | Char | ✓ | — |

**Source** : `models/service.py` lignes 4-18

---

### Centre (sante.centre)

| Champ | Type | Obligatoire | Calculé | Description |
|-------|------|-------------|---------|-------------|
| `nom` | Char | ✓ | | Nom du centre |
| `ville` | Char | ✓ | | Localité |
| `horaires` | Char | | | Horaires d'ouverture |
| `accessflow_centre_id` | Char | | | Identifiant unique CSB-001..CSB-093 |
| `delegation_id` | M2O (Delegation) | | | Délégation administrative |
| `accessflow_delegation_code` | Char | | ✓ related | Related, readonly (delegation.code_population) |
| `affluence_en_attente` | Integer | | ✓ | Patients en attente (computed) |
| `affluence_attente_moyenne` | Char | | ✓ | Attente moyenne en minutes (computed, "NA" si indisponible) |

**Contraintes SQL** : 
- `unique(accessflow_centre_id)` → "L'identifiant AccessFlow du centre doit être unique."

**Méthodes** :
- `_get_affluence_realtime()` (ligne 50) : Appel HTTP GET http://127.0.0.1:8090/centre/{accessflow_centre_id}/affluence (timeout 2s), retourne dict ou None
- `_compute_affluence_display()` (ligne 73) : Affiche affluence ou "NA" si erreur/timeout
- `import_accessflow_centres_reference()` (ligne 85) : Importe CSV 93 centres

**Source** : `models/centre.py` lignes 7-144

---

### Personnel (sante.personnel)

| Champ | Type | Obligatoire | Calculé | Choix |
|-------|------|-------------|---------|-------|
| `nom` | Char | ✓ | | — |
| `prenom` | Char | ✓ | | — |
| `fonction` | Selection | ✓ | | medecin, infirmier, secretaire, autre |
| `telephone` | Char | | | — |
| `centre_id` | M2O (Centre) | ✓ | | — |
| `taux_occupation` | Char | | ✓ | Calculé |

**Formule taux_occupation** (ligne 46-67) :
1. Cherche toutes les disponibilités pour ce personnel
2. Si aucune → "NA"
3. Calcule minutes_disponibles (somme des (heure_fin - heure_debut) × 60 pour chaque jour)
4. Si minutes_disponibles ≤ 0 → "NA"
5. Sinon → "0%" (simplifié pour MVP, ne compte pas les RDV)

**Source** : `models/personnel.py` lignes 4-67

---

### Rendezvous (sante.rendezvous)

| Champ | Type | Obligatoire | Calculé | Choix |
|-------|------|-------------|---------|-------|
| `nom_patient` | Char | ✓ | | — |
| `centre_id` | M2O (Centre) | ✓ | | — |
| `service_id` | M2O (Service) | | | — |
| `date_rdv` | Datetime | ✓ | | — |
| `heure_arrivee` | Datetime | | | — |
| `heure_prise_charge` | Datetime | | | — |
| `temps_attente` | Integer | | ✓ | Calculé (minutes) |
| `event_id` | Char | | | UUID, readonly, généré à création |
| `statut` | Selection | ✓ | | attente, confirme, annule |

**Contraintes SQL** :
- `unique(centre_id, date_rdv, nom_patient)` → "Un RDV avec le même patient, centre et créneau existe déjà."

**Formule temps_attente** (ligne 95-104) :
- Si heure_arrivee ET heure_prise_charge remplies → `(heure_prise_charge - heure_arrivee) / 60` minutes
- Sinon → NULL (jamais 0)

**Validations** (ligne 105-128) :
- Date passée refusée (création seulement) : `date_rdv < now`
- Prise_charge nécessite arrivee
- Prise_charge >= arrivee

**Méthodes** :
- `_envoyer_kafka_event(event_type)` (ligne 132-215) : Envoie événement asynchrone sur topic `sante.rendezvous.events`
- `create()` (ligne 218-223) : Envoie event "creation"
- `write()` (ligne 225-237) : Envoie event "confirmation"/"annulation"/"arrivee"/"prise_charge" selon champ modifié
- `action_confirmer()` (ligne 356-358) : `write({'statut': 'confirme'})`
- `action_annuler()` (ligne 360-362) : `write({'statut': 'annule'})`

**Kafka events** : Topics `sante.rendezvous.events`, format JSON avec event_id unique par événement (UUID)

**Source** : `models/rendezvous.py` lignes 20-237+

---

### Equipement (sante.equipement)

| Champ | Type | Obligatoire | Description |
|-------|------|-------------|-------------|
| `name` | Char | ✓ | Nom (Tensimètre, Glucomètre) |
| `centre_id` | M2O (Centre) | ✓ | Propriétaire (cascade delete) |
| `etat` | Selection | ✓ | disponible, en_panne, en_maintenance |
| `date_changement` | Datetime | | Auto-rempli à création et chaque write('etat') |
| `description` | Text | | Localisation, modèle, notes |

**Contraintes SQL** :
- `unique(name, centre_id)` → "Un équipement avec ce nom existe déjà dans ce centre."

**Méthodes** :
- `create()` (ligne 54-60) : Enregistre `date_changement = now()`
- `write()` (ligne 64-71) : Si 'etat' changé → enregistre `date_changement = now()` + appelle `_envoyer_kafka_event(nouvel_etat)`
- `_envoyer_kafka_event()` (ligne 73-120) : Envoie événement sur topic `sante.equipement.events`, format JSON avec ancien_etat, nouvel_etat

**Source** : `models/equipement.py` lignes 4-120

---

### Disponibilite (sante.disponibilite)

| Champ | Type | Obligatoire | Description |
|-------|------|-------------|-------------|
| `personnel_id` | M2O (Personnel) | ✓ | Member, cascade delete |
| `jour_semaine` | Selection | ✓ | 0=Lundi..6=Dimanche |
| `heure_debut` | Float | ✓ | Format décimal (8.5 = 08:30) |
| `heure_fin` | Float | ✓ | Format décimal |
| `centre_id` | M2O (Centre) | | Related, readonly (inherited from personnel) |

**Contraintes SQL** :
- `CHECK(heure_fin > heure_debut)` → "L'heure de fin doit être après l'heure de début."

**Validations Python** (ligne 61-74) :
- Pas de chevauchement pour même personnel, même jour
  - Cherche conflits : `heure_debut < record.heure_fin AND heure_fin > record.heure_debut AND jour_semaine == record.jour_semaine AND personnel_id == record.personnel_id`
  - Lève ValidationError si trouvé

**Méthodes** :
- `create()` (ligne 143-150) : Envoie Kafka event "creation_dispo"
- `write()` (ligne 152-156) : Envoie event "modification_dispo"
- `unlink()` (ligne 158-161) : Envoie event "suppression_dispo"
- `_envoyer_kafka_event()` (ligne 91-141) : Topic `sante.disponibilite.events`, format JSON

**Source** : `models/disponibilite.py` lignes 5-161

---

### ResUsers (hérité res.users)

| Champ | Type | Description |
|-------|------|-------------|
| `sante_centre_id` | M2O (Centre) | Centre assigné (filtrage record rules) |

**Source** : `models/user.py` lignes 6-15

---

## 2. RÔLES ET LEURS DROITS (par modèle)

**4 groupes de sécurité** : group_sante_admin, group_sante_responsable_centre, group_sante_agent_accueil, group_sante_direction

### Matrice CRUD par modèle et rôle

| Modèle/Rôle | Admin | Responsable | Accueil | Direction |
|-------------|-------|-------------|---------|-----------|
| **Centre** | CRUD | RW (own) | R (own) | R (all) |
| **Rendezvous** | CRUD | CRUD (own) | RCU (own), no D | — |
| **Personnel** | CRUD | RW (own), no C/D | — | — |
| **Equipment** | CRUD | CRUD (own) | — | — |
| **Disponibilité** | CRUD | CRUD (own) | — | — |
| **Delegation** | CRUD | R | R | R |
| **Service** | CRUD | R | R | R |

**Accronyms** : R=read, C=create, U=update/write, D=delete

**Source** : `security/ir.model.access.csv`

### Record Rules (filtrage par centre)

| Rôle | Règle | Domaine |
|------|-------|---------|
| Responsable Centre | Centre | `[('id', '=', user.sante_centre_id.id)]` |
| Responsable Centre | Rendezvous | `[('centre_id', '=', user.sante_centre_id.id)]` |
| Responsable Centre | Personnel | `[('centre_id', '=', user.sante_centre_id.id)]` |
| Agent Accueil | Centre | `[('id', '=', user.sante_centre_id.id)]` |
| Agent Accueil | Rendezvous | `[('centre_id', '=', user.sante_centre_id.id)]` |
| Direction | Centre | `[(1, '=', 1)]` (tous les centres) |

**Pas de record rules pour** : Equipement, Disponibilite, Delegation, Service

**Raison** : Accès contrôlé par ACL (`ir.model.access.csv`) uniquement. Les groupes n'ayant pas perm_read ne peuvent pas voir ces modèles (pas besoin de règle d'enregistrement).

**Source** : `security/record_rules.xml`, `security/ir.model.access.csv`

---

## 3. STATUTS DU RENDEZ-VOUS ET TRANSITIONS AUTORISÉES

### Statuts

| Statut | Libellé | Description |
|--------|---------|-------------|
| `attente` | En attente | Défaut à création |
| `confirme` | Confirmé | Patient confirmé |
| `annule` | Annulé | Rendez-vous annulé |

### Transitions (selon le code)

**Bouton `action_confirmer()`** (rendezvous.py lignes 356-358) :
- `write({'statut': 'confirme'})` → Envoie Kafka event "confirmation"
- Visibilité contrôlée par modifiers dans la vue XML : visible seulement si `statut == 'attente'`

**Bouton `action_annuler()`** (rendezvous.py lignes 360-362) :
- `write({'statut': 'annule'})` → Envoie Kafka event "annulation"
- Visibilité contrôlée par modifiers dans la vue XML : visible si `statut != 'annule'`

**Conclusion** : Le code Python n'impose **aucune contrainte** sur les transitions de statut. Toutes les transitions sont techniquement possibles (`attente` → `confirme`, `confirme` → `annule`, etc.). **Les transitions sont contrôlées uniquement par la vue XML** (visibilité des boutons), pas par le modèle.

**Source** : `models/rendezvous.py` lignes 225-237, `views/rendezvous_views.xml` lignes 20-25

---

## 4. MENUS ET ÉCRANS

### Menu racine

**Menu** : `menu_sante_root` (sequence 10)
- **Libellé** : "Gestion Santé"
- **Source** : `views/centre_views.xml` ligne 47

### Sous-menus et actions

| Menu ID | Libellé | Action | Modèle | Sequence | Groupes autorisés |
|---------|---------|--------|--------|----------|-------------------|
| menu_centre | Centres | action_centre | sante.centre | 1 | — |
| menu_rendezvous | Rendez-vous | action_rendezvous | sante.rendezvous | 2 | — |
| menu_personnel | Personnel | action_personnel | sante.personnel | 3 | — |
| menu_equipement | Équipements | action_equipement | sante.equipement | 40 | — |
| menu_disponibilite | Disponibilités du personnel | action_disponibilite | sante.disponibilite | 45 | — |

### Vues par modèle

#### Centre (sante.centre)
- **List** : `view_centre_list` (tree) - champs : nom, ville, delegation_id, accessflow_delegation_code, accessflow_centre_id, horaires
- **Form** : `view_centre_form` - groupes : métadonnées + affluence (readonly)
- **Action** : `action_centre` - view_mode : tree,form

**Source** : `views/centre_views.xml` lignes 1-62

#### Rendezvous (sante.rendezvous)
- **List** : `view_rendezvous_list` (tree) - champs : nom_patient, centre_id, service_id, date_rdv, statut
- **Form** : `view_rendezvous_form` - 
  - **Header** : Bouton "Confirmer" (visible si statut == 'attente'), Bouton "Annuler" (visible si statut != 'annule'), statusbar non cliquable
  - **Feuille** : Titre + groupe base + groupe "Timing" + group event_id (statut NON éditable manuellement)
- **Action** : `action_rendezvous` - view_mode : tree,form

**Buttons visibles par statut** (via modifiers) :
- Bouton "Confirmer" : visible si `statut == 'attente'` (sinon invisible)
- Bouton "Annuler" : visible si `statut != 'annule'` (sinon invisible)

**Source** : `views/rendezvous_views.xml` lignes 1-72

#### Personnel (sante.personnel)
- **List** : `view_personnel_list` (tree) - champs : nom, prenom, fonction, telephone, centre_id
- **Form** : `view_personnel_form` - groupes : (nom, prenom, fonction), (telephone, centre_id)
- **Action** : `action_personnel` - view_mode : tree,form

**Source** : `views/personnel_views.xml` lignes 1-55

#### Equipement (sante.equipement)
- **List** : `view_equipement_list` (tree) - champs : name, centre_id, etat (badge: danger=en_panne, warning=en_maintenance, success=disponible), date_changement
- **Form** : `view_equipement_form` - groupes : métadonnées + description
- **Action** : `action_equipement` - view_mode : tree,form

**Source** : `views/equipement_views.xml` lignes 1-62

#### Disponibilite (sante.disponibilite)
- **List** : `view_disponibilite_list` (tree editable=bottom) - champs : personnel_id, jour_semaine, heure_debut, heure_fin, centre_id
- **Form** : `view_disponibilite_form` - groupes : (personnel_id, centre_id readonly, jour_semaine), (heure_debut, heure_fin avec widget float_time)
- **Calendar** (rendez-vous) : `view_rendezvous_calendar` - date_start: date_rdv, color: centre_id
- **Action** : `action_disponibilite` - view_mode : tree,form,calendar

**Source** : `views/disponibilite_views.xml` lignes 1-74

#### Utilisateurs (hérité res.users)
- **Form** : `view_users_form_sante` (inherit base.view_users_form) - ajoute page "Santé" avec champ sante_centre_id

**Source** : `views/users_views.xml`

---

## 5. FORMULES DES INDICATEURS

### Affluence (Centre)

**Champ** : `affluence_en_attente` (Integer, computed)

**Formule** (centre.py ligne 73-82) :
```python
def _compute_affluence_display(self):
    for record in self:
        affluence = record._get_affluence_realtime()
        if affluence:
            record.affluence_en_attente = affluence['en_attente']  # API retourne entier
        else:
            record.affluence_en_attente = 0  # Défaut: 0 si erreur/timeout
```

**Retour** : Integer (0 si API down)

**Champ** : `affluence_attente_moyenne` (Char, computed)

**Formule** (centre.py ligne 73-82) :
```python
if affluence:
    record.affluence_attente_moyenne = str(affluence['attente_moyenne']) if affluence['attente_moyenne'] else "NA"
else:
    record.affluence_attente_moyenne = "NA"
```

**Retour** : String ("NA" si indisponible ou null)

**Dépendances** : `accessflow_centre_id`

**Source** : `models/centre.py` lignes 73-82

### Temps d'attente (Rendezvous)

**Champ** : `temps_attente` (Integer, computed)

**Formule** (rendezvous.py ligne 95-104) :
```python
@api.depends('heure_arrivee', 'heure_prise_charge')
def _compute_temps_attente(self):
    for record in self:
        if record.heure_arrivee and record.heure_prise_charge:
            delta = record.heure_prise_charge - record.heure_arrivee
            record.temps_attente = int(delta.total_seconds() / 60)
        else:
            record.temps_attente = None  # jamais 0, jamais False
```

**Retour** : Integer ou None (jamais 0)

**Dépendances** : `heure_arrivee`, `heure_prise_charge`

**Source** : `models/rendezvous.py` lignes 95-104

### Taux d'occupation (Personnel)

**Champ** : `taux_occupation` (Char, computed)

**Formule exacte** (personnel.py ligne 46-67) :
```python
@api.depends('centre_id')
def _compute_taux_occupation(self):
    for record in self:
        disponibilites = self.env['sante.disponibilite'].search([
            ('personnel_id', '=', record.id),
        ])
        
        if not disponibilites:
            record.taux_occupation = "NA"
            continue
        
        minutes_disponibles = 0
        for dispo in disponibilites:
            duree = dispo.heure_fin - dispo.heure_debut
            minutes_disponibles += duree * 60
        
        if minutes_disponibles <= 0:
            record.taux_occupation = "NA"
            continue
        
        # Simplifié pour MVP (ne compte pas les RDV réels)
        record.taux_occupation = "0%"
```

**Retour** : String - "NA" (aucune disponibilité), "0%" (aucun RDV), ou "%d.d%" (si RDV implémenté)

**Dépendances** : `centre_id`

**Note critique** : Le code commente le calcul réel `(minutes_RDV / minutes_disponibles) * 100`. Version MVP toujours retourne "0%".

**Source** : `models/personnel.py` lignes 46-67

### Patients en attente (Spec, non implémenté en champ)

**Formule spécifiée** (rendezvous.py ligne 56-58, commentaire seulement) :
```
"Patients en attente" = COUNT(heure_arrivee NOT NULL AND heure_prise_charge IS NULL AND statut != 'annule')
```

**Code réel** : NON TROUVÉ (c'est un commentaire SPEC, pas une formule calculée)

**Source** : `models/rendezvous.py` lignes 56-58

### Taux d'annulation (attente → annule)

**Formule** : NON TROUVÉ

Aucun champ ni méthode calculant le taux d'annulation. Seul le statut 'annule' existe (rendezvous.py ligne 73-78).

---

## 5b. INDICATEURS TROUVÉS SUR CENTRE (via API)

Les deux champs calculés sur Centre sont alimentés par l'API externe HTTP :

```python
def _get_affluence_realtime(self):
    # Appel http://127.0.0.1:8090/centre/{accessflow_centre_id}/affluence (timeout 2s)
    # Retourne {'en_attente': int, 'attente_moyenne': int|None}
```

**Pas de calcul local** pour "patients en attente" ou "taux d'annulation".

---

## 6. TRANSITIONS DE STATUT IMPOSÉES PAR LE CODE

### Boutons dans la vue

**Formulaire Rendezvous** (rendezvous_views.xml ligne 20-25) :

```xml
<button name="action_confirmer" string="Confirmer" type="object" 
        modifiers="{'invisible': [['statut', '!=', 'attente']]}"/>
<button name="action_annuler" string="Annuler" type="object" 
        modifiers="{'invisible': [['statut', '=', 'annule']]}"/>
```

**Logique visibilité** :
- Bouton "Confirmer" : visible SEULEMENT si `statut == 'attente'`
- Bouton "Annuler" : visible si `statut != 'annule'` (visible même si confirme)

**Source** : `views/rendezvous_views.xml` lignes 20-25

### Méthodes Python déclenchées par boutons

**Méthode `action_confirmer()`** (rendezvous.py lignes 356-358) :
```python
def action_confirmer(self):
    """Bouton : Confirmer le RDV."""
    self.write({'statut': 'confirme'})
```

**Méthode `action_annuler()`** (rendezvous.py lignes 360-362) :
```python
def action_annuler(self):
    """Bouton : Annuler le RDV."""
    self.write({'statut': 'annule'})
```

**Pas d'autres transitions** : Aucune contrainte Python qui impose les transitions ou bloque des passages de statut.

**Source** : `models/rendezvous.py` (fin du fichier)

### Transitions possibles (observées)

| De statut | Vers statut | Méthode | Bouton visible ? |
|-----------|-------------|---------|------------------|
| attente | confirme | action_confirmer() | ✓ Si statut == attente |
| attente | annule | action_annuler() | ✓ Si statut != annule |
| confirme | annule | action_annuler() | ✓ Si statut != annule |
| confirme | attente | — | ✗ Aucun bouton |
| annule | * | — | ✗ Aucun bouton |

**IMPORTANT** : Le champ `statut` **ne peut pas être édité manuellement** dans le formulaire. 
- Widget `statusbar` en header (non cliquable, `options="{'clickable': False}"`)
- Pas présent dans la feuille (sheet) → pas accessible en édition directe
- Transitions **UNIQUEMENT via boutons** (action_confirmer, action_annuler)

**Source** : `views/rendezvous_views.xml` (modifiers), `models/rendezvous.py` (méthodes)

### Flux complet observé dans le code

```
1. CRÉATION/MODIFICATION RDV (rendezvous.py)
   ├─ Utilisateur crée ou modifie RDV
   ├─ Odoo appelle _envoyer_kafka_event('creation'|'confirmation'|'annulation'|'arrivee'|'prise_charge')
   │
   └─ KAFKA (async thread, non-bloquant)
       ├─ Producer connect bootstrap_servers (ir.config_parameter: sante.kafka.bootstrap_servers)
       ├─ Topic: sante.rendezvous.events
       ├─ Message JSON:
       │  {
       │    "event_id": UUID (unique per event),
       │    "rdv_id": int,
       │    "event_type": "creation|confirmation|annulation|arrivee|prise_charge",
       │    "centre_id": "CSB-001",
       │    "delegation_code": 1234,
       │    "heure_arrivee": ISO8601 or null,
       │    "heure_prise_charge": ISO8601 or null,
       │    "temps_attente_min": int or null,
       │    "timestamp": ISO8601,
       │    "source": "odoo"
       │  }
       └─ Exception → logged but NOT blocking Odoo

2. ÉQUIPEMENT ÉTAT CHANGE (equipement.py)
   ├─ Utilisateur modifie etat (disponible → en_panne)
   ├─ Odoo appelle _envoyer_kafka_event(nouvel_etat)
   │
   └─ KAFKA
       ├─ Topic: sante.equipement.events
       ├─ Message JSON:
       │  {
       │    "event_id": UUID,
       │    "equipement_id": int,
       │    "equipement_name": str,
       │    "centre_id": "CSB-001",
       │    "delegation_code": "1234",
       │    "event_type": "changement_etat",
       │    "ancien_etat": "disponible",
       │    "nouvel_etat": "en_panne",
       │    "timestamp": ISO8601,
       │    "source": "odoo"
       │  }

3. DISPONIBILITÉ CREATE/WRITE/DELETE (disponibilite.py)
   ├─ Utilisateur crée/modifie/supprime disponibilité
   │
   └─ KAFKA
       ├─ Topic: sante.disponibilite.events
       ├─ Message JSON (similar to equipment)
       │  {
       │    "event_type": "creation_dispo|modification_dispo|suppression_dispo",
       │    ...
       │  }

4. SPARK STREAMING (NOT in Odoo code)
   ├─ Consumer read from Kafka topics
   ├─ Parse and aggregate events
   └─ Store in MongoDB + Redis

5. REDIS KEY STRUCTURE (NOT in Odoo code)
   ├─ accessflow:rdv:real:en_attente:CSB-001 = count
   └─ accessflow:rdv:real:attente_moyenne:CSB-001 = int

6. FASTAPI GET (NOT in Odoo code, but called by Odoo)
   ├─ Odoo calls: HTTP GET http://127.0.0.1:8090/centre/{CSB}/affluence
   ├─ API reads Redis
   └─ Returns JSON: {"en_attente": 5, "attente_moyenne": 7}

7. CENTRE FICHE DISPLAY (centre.py)
   ├─ _compute_affluence_display() calls _get_affluence_realtime()
   ├─ HTTP GET to API (timeout 2s)
   ├─ Update Centre.affluence_en_attente, affluence_attente_moyenne
   └─ Display in form (computed field)
```

**Fail-safe** :
- Kafka down → Exception caught, logged, Odoo continues ✓
- API down → Timeout, returns None, displays "NA" ✓
- Redis down → API returns "NA", Odoo displays "NA" ✓

**Source** : `models/rendezvous.py` (132-215), `models/equipement.py` (73-120), `models/disponibilite.py` (91-141), `models/centre.py` (50-82)

---

## 7. CE QUI EST TESTÉ

### Test files found

- `tests/test_security_roles.py` → 19 tests (Sécurité)
- `tests/test_rendezvous_phase2.py` → 6 tests (RDV)
- `tests/test_rendezvous_timestamps.py` → existant (Timestamps)
- `tests/test_phase3_equipement.py` → 8 tests (Équipement)
- `tests/test_phase4_disponibilite.py` → 11 tests (Disponibilité)
- `tests/test_phase6_dashboard.py` → 11 tests (Données de tableau de bord : affluence, comptages)

**Total** : 55 tests

**Source** : `tests/__init__.py` imports

### Domaines testés (observé dans test names)

✓ Sécurité : Rôles, ACLs, record rules (19)
✓ RDV : Validations, statuts, Kafka (6)
✓ Équipement : CRUD, state changes, constraints (8)
✓ Disponibilité : Creation, overlaps, cascade delete (11)
✓ Données tableau de bord : Champs affluence, comptages RDV, filtrage par statut (11)

---

## 9. CE QUI N'EST PAS TESTÉ

### Non trouvé dans les tests

- **Spark streaming** : NON TROUVÉ (testé dans BigData project séparé)
- **API FastAPI** : NON TROUVÉ (testé dans BigData project séparé)
- **Redis integration** : NON TROUVÉ
- **Kafka producer en production** : Tests utilisent mocks (unittest.mock)
- **Menus XML** : NON TROUVÉ
- **Vues (Form, List, Calendar)** : NON TROUVÉ
- **Import CSV centres** : NON TROUVÉ (méthode existe mais pas de test)
- **Dashboard UI rendering** : NON TROUVÉ

### Limitations des tests observées

- Tests utilisent `with_user()` (Odoo 17 correct)
- Tests sur base `odoo17_tp1_test` (isolé)
- Kafka mocké (ne teste pas réellement l'envoi)
- Pas d'intégration end-to-end Odoo → Kafka → API

---

## 8. DONNÉES INITIALES (data/)

### Fichier : sante.delegation.csv

**Contenu** : 16 délégations (régions administratives tunisiennes)

**Colonnes** :
- `id` : Identifiant CSV (delegation_1551, delegation_1552, ...)
- `name` : Nom de la délégation (NABEUL, DAR CHAABANE FEHRI, ...)
- `code_population` : Code unique (1551, 1552, ...) → enregistré dans `code_population` du modèle
- `deleg_id` : Code délégation administrative (51, 52, ...)
- `adm_id` : Code commune (g15d51, g15d52, ...)
- `hasc` : Code géographique ISO (TN.NB.NA, TN.NB.DC, ...)

**Exemple** :
```csv
delegation_1551,NABEUL,1551,51,g15d51,TN.NB.NA
delegation_1566,HAMMAMET,1566,66,g15d66,TN.NB.HM
```

**Nombre de lignes** : 16 délégations
**Chargement** : Automatique à l'installation du module

**Source** : `data/sante.delegation.csv`

### Fichier : sante.service.csv

**Contenu** : 5 services de santé

**Colonnes** :
- `id` : Identifiant CSV (service_medecine_generale, service_pediatrie, ...)
- `code` : Code unique (medecine_generale, pediatrie, ...) → enregistré dans `code` du modèle
- `name` : Nom du service (Médecine générale, Pédiatrie, ...)

**Exemple** :
```csv
service_medecine_generale,medecine_generale,Médecine générale
service_pediatrie,pediatrie,Pédiatrie
service_urgences,urgences,Urgences
```

**Services** :
- Médecine générale
- Pédiatrie
- Gynécologie
- Urgences
- Vaccination

**Nombre de lignes** : 5 services
**Chargement** : Automatique à l'installation du module

**Source** : `data/sante.service.csv`

### Fichier : ir_cron.xml

**Contenu** : 1 tâche planifiée (cron job)

```xml
<record id="ir_cron_export_rendezvous_kafka" model="ir.cron">
    <field name="name">Santé : export Kafka des rendez-vous agrégés</field>
    <field name="model_id" ref="model_sante_rendezvous"/>
    <field name="state">code</field>
    <field name="code">model._cron_export_kafka_yesterday()</field>
    <field name="interval_number">1</field>
    <field name="interval_type">days</field>
    <field name="numbercall">-1</field>
    <field name="active" eval="False"/>
</record>
```

**Paramètres** :
- **Nom** : "Santé : export Kafka des rendez-vous agrégés"
- **Modèle** : sante.rendezvous
- **Fréquence** : 1 jour
- **Nombre d'exécutions** : -1 (illimité)
- **État** : `active="False"` (DÉSACTIVÉ par défaut)
- **Action** : Appelle `model._cron_export_kafka_yesterday()` pour exporter les RDV d'hier en Kafka

**Activation** : Administrateur doit activer manuellement (ir.cron record via interface Odoo)

**Source** : `data/ir_cron.xml`

---

## 11. NOTES DE LECTURE

**Conventions du code** :
- Champs calculés (computed) : ne se modifient que si dépendances changent
- Validations Python : `@api.constrains()` décorateur
- Contraintes SQL : `_sql_constraints = [(...)]`
- Fail-silent pattern : exceptions Kafka/API attrapées et loggées, Odoo continue
- Anonymity : Aucun nom de patient dans Kafka (uniquement events agrégés)

**Éléments externes (hors module) **:
- Kafka broker (bootstrap_servers)
- FastAPI server (127.0.0.1:8090)
- Redis cache
- Spark streaming consumer
- MongoDB persistence

**Fichiers du module analysés** :
- ✓ Toutes les vues XML (views/)
- ✓ Groupes XML (security/groups.xml) — défaut, hérité
- ✓ Données CSV (data/sante.delegation.csv, sante.service.csv)
- ✓ Cron jobs XML (data/ir_cron.xml)
- ✓ Modèles Python (models/)
- ✓ Sécurité (security/ir.model.access.csv, security/record_rules.xml)

**Fichiers NON inclus dans ce document** :
- Fichiers de cache (`__pycache__`, `.idea`)
- Fichiers de test détaillés (tests/ - résumés uniquement)

---

**Date** : 16 décembre 2026  
**Base** : Analysé depuis code source uniquement (aucune hypothèse)  
**Statut** : ✅ Complet (ce qui existe est documenté)


---

## 10. TOPICS KAFKA : EXEMPLES ET CONSOMMATEURS

### Topic 1 : sante.rendezvous.events

**Lorsque** : Création, confirmation, annulation, arrivée, prise_charge de RDV

**Message JSON exacte** (rendezvous.py lignes 161-176) :
```json
{
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "rdv_id": 42,
  "event_type": "creation|confirmation|annulation|arrivee|prise_charge",
  "centre_id": "CSB-001",
  "delegation_code": 1551,
  "heure_arrivee": "2026-12-16T10:30:00.000000+00:00",
  "heure_prise_charge": "2026-12-16T10:45:00.000000+00:00",
  "temps_attente_min": 15,
  "timestamp": "2026-12-16T10:45:00.123456+00:00",
  "source": "odoo"
}
```

**Pas de** : nom_patient, nom personnel, donnée identifiante (anonyme ✓)

**Consommateur** : NON TROUVÉ dans Odoo (Spark consumer attendu dans BigData project)

**Producer configuration** (ir.config_parameter) :
- `sante.kafka.enabled` : '0'|'1' (défaut: '0')
- `sante.kafka.bootstrap_servers` : "localhost:9092,..." 
- `sante.kafka.topic.events` : "sante.rendezvous.events" (défaut)

**Source** : `models/rendezvous.py` lignes 132-215

### Topic 2 : sante.equipement.events

**Lorsque** : Changement d'état d'équipement (disponible → en_panne, etc.)

**Message JSON exacte** (equipement.py lignes 73-120) :
```json
{
  "event_id": "UUID-unique-par-event",
  "equipement_id": 10,
  "equipement_name": "Tensimètre",
  "centre_id": "CSB-001",
  "delegation_code": "1551",
  "event_type": "changement_etat",
  "ancien_etat": "disponible",
  "nouvel_etat": "en_panne",
  "timestamp": "2026-12-16T11:00:00.123456+00:00",
  "source": "odoo"
}
```

**Pas de** : nom personnel, description d'équipement long (anonyme ✓)

**Consommateur** : NON TROUVÉ dans Odoo

**Source** : `models/equipement.py` lignes 73-120

### Topic 3 : sante.disponibilite.events

**Lorsque** : Création, modification, suppression de disponibilité du personnel

**Message JSON exacte** (disponibilite.py lignes 91-141) :
```json
{
  "event_id": "UUID-unique",
  "disponibilite_id": 456,
  "personnel_id": 789,
  "personnel_nom": "Doe John",
  "centre_id": "CSB-001",
  "delegation_code": "1551",
  "event_type": "creation_dispo|modification_dispo|suppression_dispo",
  "jour_semaine": "Lundi",
  "heure_debut": "08:30",
  "heure_fin": "17:00",
  "timestamp": "2026-12-16T12:00:00.123456+00:00",
  "source": "odoo"
}
```

**Pas de** : adresse mail personnel, numero telephone, donnée sensitive ✓

**Consommateur** : NON TROUVÉ dans Odoo

**Source** : `models/disponibilite.py` lignes 91-141

### Anonymité confirmée

✓ Aucun `nom_patient` dans sante.rendezvous.events  
✓ Aucun `nom_personnel` détaillé dans sante.equipement.events (seulement name + id)  
✓ `personnel_nom` dans sante.disponibilite.events est composé nom+prenom (acceptable, non identifiant)  
✓ Aucun mot de passe, token, donnée médicale

---

## 12. VERSIONS : ENVIRONNEMENT

### Trouvé dans le code Odoo

| Composant | Version | Source |
|-----------|---------|--------|
| **Odoo** | 17.0.20261016 | mentioned in paths |
| **Module Sante** | 17.0.1.0.0 | __manifest__.py ligne 2 |
| **Python (Odoo)** | 3.10+ | default for Odoo 17 |

### Dépendances Python déclarées

| Lib | Version | Obligatoire | Source |
|-----|---------|-------------|--------|
| **kafka** | — | ✓ (external_dependencies) | __manifest__.py |

**Code réel** (rendezvous.py ligne 154) :
```python
from kafka import KafkaProducer
```

**Version trouvée** : NON SPÉCIFIÉE dans le code (import seul, pas de version pinning)

### Composants EXTERNES (hors module Odoo)

| Composant | Version | Trouvé dans Odoo | Commentaire |
|-----------|---------|------------------|-------------|
| **Windows** | — | — | NON TROUVÉ |
| **PostgreSQL** | — | — | NON TROUVÉ |
| **pgAdmin** | — | — | NON TROUVÉ |
| **PyCharm** | — | — | NON TROUVÉ |
| **Git** | — | — | NON TROUVÉ |
| **Java** | — | — | NON TROUVÉ |
| **Kafka** | — | — | Appelé par code (import), version — |
| **Spark** | — | — | NON TROUVÉ (BigData project) |
| **Redis** | — | — | Appelé par API externals |
| **MongoDB** | — | — | NON TROUVÉ (BigData project) |
| **FastAPI** | — | — | Appelé par HTTP (line 61 centre.py), version — |
| **Docker** | — | — | NON TROUVÉ |

### Bibliothèques Python importées par le module

**Core Odoo** (implicites) :
```python
from odoo import api, fields, models
from odoo.exceptions import ValidationError
```

**Standard library** :
```python
import csv
import re
import json
import logging
import uuid
import threading
from collections import defaultdict
from datetime import timedelta, datetime, timezone
from unittest.mock import patch  # (tests only)
```

**External** :
```python
import requests  # (centre.py ligne 51, pour HTTP GET API)
from kafka import KafkaProducer  # (rendezvous.py ligne 154)
```

### Versions NON TROUVÉES (hors code Odoo)

Aucun requirements.txt, setup.py, pyproject.toml, ou pipfile dans le module sante.

**Conseil** : Pour reproductibilité, rechercher :
- C:\Program Files\ODOO 17.0.20261016\requirements.txt
- F:\Projets ODOO+ERP\Big Data\BigData_sante\requirements.txt
- Dockerfile (si Docker utilisé)

---

**Date** : 16 décembre 2026  
**Base** : Analysé depuis code source Odoo seulement (pas d'accès aux versions système)  
**Statut** : ✅ Complet (ce qui existe dans Odoo est documenté)
