# Gestion des Centres de Santé - Module Odoo 17

**Module académique** pour la gestion des centres de santé, rendez-vous, équipements, personnel et disponibilités. Intégration avec un système Big Data (AccessFlow) pour l'analyse de l'affluence en temps réel.

---

## Mise à jour du 22/12/2026 (version 17.0.2.0.0)

- **Tests** : 102 tests, 0 échec, 0 erreur (Odoo 17, PostgreSQL 16, base neuve).
- **Taux d'occupation** : RDV non annulés des 7 prochains jours (30 min chacun) / heures disponibles d'une semaine.
- **Kafka** : les trois types d'événements sont envoyés si `sante.kafka.bootstrap_servers` est renseigné, sauf si `sante.kafka.enabled` vaut `False`. Envoi vérifié avec un producteur simulé, pas avec un vrai broker.
- **Nouveautés** : modèle Patient (`sante.patient`), vue calendrier des rendez-vous.
- **Corrections** : installation sur base neuve, cloisonnement des disponibilités par centre, boutons Confirmer/Annuler, refus des dates passées (marge de 5 minutes), attente moyenne.

## 📋 Prérequis

- **Odoo 17** (17.0.20261016 ou compatible)
- **Python 3.10+**
- **PostgreSQL 12+**
- **kafka-python 3.0.13** (pour événements Kafka)
- **Docker** (optionnel, pour les services Big Data : Kafka, Spark, Redis, MongoDB, Elasticsearch)

---

## 🚀 Installation

### 1. Prérequis système

```powershell
# Windows PowerShell
# Installer Python et PostgreSQL si absent
# Vérifier Odoo 17 installé : C:\Program Files\ODOO 17.0.20261016

# Installer kafka-python
pip install kafka-python==3.0.13
```

### 2. Placer le module

```powershell
# Copier le répertoire 'sante' dans les addons d'Odoo
Copy-Item -Recurse ".\sante" "F:\Projets ODOO+ERP\Odoo\addons\"
```

### 3. Installer le module dans Odoo

```powershell
# Lancer Odoo avec -u sante (mise à jour/installation)
$odoo = "C:\Program Files\ODOO 17.0.20261016"
$conf = "$odoo\server\odoo.conf"
& "$odoo\python\python.exe" "$odoo\server\odoo-bin" -c $conf -d odoo17_tp1 -u sante
```

---

## 📊 Architecture

```
Odoo 17 (Sante module)
  ├─ Models: Centre, Rendezvous, Personnel, Equipement, Disponibilite, Delegation, Service
  ├─ Kafka Producer (async)
  │   ├─ Topics: sante.rendezvous.events
  │   ├─ Topics: sante.equipement.events
  │   └─ Topics: sante.disponibilite.events
  │
  └─ API calls (HTTP GET)
      └─ http://127.0.0.1:8090/centre/{CSB}/affluence
          ├─ Reads Redis (accessflow:rdv:real:*)
          └─ Returns: en_attente, attente_moyenne

BIG DATA Stack (Docker)
  ├─ Kafka 9092 (Message broker)
  ├─ Spark (Streaming consumer)
  │   ├─ Reads: sante.rendezvous.events
  │   ├─ Aggregates: affluence par centre
  │   └─ Writes: Redis keys
  ├─ Redis 6379 (Cache)
  ├─ MongoDB (State)
  ├─ Elasticsearch 9201 (Indices)
  └─ FastAPI 8090 (API Orientation patient)
```

---

## 🎯 Modèles de données

### Centre (sante.centre)
- `nom` : Nom du centre
- `ville` : Localité
- `delegation_id` : Délégation administrative
- `accessflow_centre_id` : Identifiant unique CSB-001..CSB-093
- `adresse`, `telephone`, `capacite`, `latitude`, `longitude`, `source_position`
- `affluence_en_attente` : Calculé depuis API (computed)
- `affluence_attente_moyenne` : Calculé depuis API, format "7.5" ou "NA"
- `date_derniere_mise_a_jour` : Timestamp dernière sync

### Rendezvous (sante.rendezvous)
- `nom_patient` : Identifiant anonyme (jamais nom réel)
- `centre_id` : Référence Centre
- `date_rdv` : Date du rendez-vous
- `heure_arrivee`, `heure_prise_charge` : Timestamps optionnels
- `temps_attente` : Calculé (minutes), NULL si non mesuré
- `statut` : attente | confirme | annule
- `event_id` : UUID unique par événement Kafka

### Equipement (sante.equipement)
- `name` : Nom (Tensimètre, Glucomètre, etc.)
- `centre_id` : Référence Centre
- `etat` : disponible | en_panne | en_maintenance
- `date_changement` : Auto-rempli à création et chaque changement

### Personnel (sante.personnel)
- `nom`, `prenom`, `fonction` (medecin | infirmier | secretaire | autre)
- `centre_id` : Référence Centre
- `taux_occupation` : Calculé, format "0%" ou "NA"

### Disponibilite (sante.disponibilite)
- `personnel_id` : Référence Personnel
- `jour_semaine` : 0=Lundi..6=Dimanche
- `heure_debut`, `heure_fin` : Format décimal (8.5 = 08:30)
- Contrainte : pas de chevauchement pour même personnel/jour

---

## 🔐 Sécurité et contrôle d'accès

### 4 Rôles (Groupes)
1. **Administrateur** : CRUD tout, tous les centres
2. **Responsable du centre** : Gère son centre uniquement (RDV, personnel, équipement, disponibilités)
3. **Agent d'accueil** : Crée/met à jour RDV (pas suppression), lecture équipement et disponibilités
4. **Direction** : Lecture tableaux de bord et centres (aucun détail patient)

### Record Rules
- **Responsable centre** : Domaine `[('centre_id', '=', user.sante_centre_id.id)]` pour Centre, RDV, Personnel, Equipement, Disponibilite
- **Agent d'accueil** : Domaine `[('centre_id', '=', user.sante_centre_id.id)]` pour Centre et RDV (lecture seule autres)
- **Direction** : Lecture tous les centres, aucun RDV/personnel

---

## 📡 Événements Kafka

### Topic: `sante.rendezvous.events`
Émis lors de création, confirmation, annulation, arrivée, prise_charge de RDV.
```json
{
  "event_id": "UUID unique",
  "rdv_id": 42,
  "event_type": "creation|confirmation|annulation|arrivee|prise_charge",
  "centre_id": "CSB-001",
  "delegation_code": 1551,
  "temps_attente_min": 15 or null,
  "timestamp": "2026-12-16T10:45:00Z",
  "source": "odoo"
}
```
**Anonyme** : Pas de nom_patient, aucune donnée identifiante.

### Topic: `sante.equipement.events`
Émis lors d'un changement d'état d'équipement.
```json
{
  "event_id": "UUID unique",
  "equipement_id": 10,
  "equipement_name": "Tensimètre",
  "centre_id": "CSB-001",
  "ancien_etat": "disponible",
  "nouvel_etat": "en_panne",
  "timestamp": "2026-12-16T11:00:00Z",
  "source": "odoo"
}
```

### Topic: `sante.disponibilite.events`
Émis lors de création, modification, suppression de disponibilité.

---

## 🧪 Tests

### Lancer tous les tests
```powershell
$odoo = "C:\Program Files\ODOO 17.0.20261016"
$conf = "$odoo\server\odoo.conf"
& "$odoo\python\python.exe" "$odoo\server\odoo-bin" -c $conf -d odoo17_tp1_test -u sante `
  --test-enable --stop-after-init --max-cron-threads=0 --no-http --logfile="$env:TEMP\test_sante.log"
```

### Tests par phase
- **Phase 3** : 9 tests (Équipement CRUD, transitions, contraintes, Kafka mock)
- **Phase 4** : 11 tests (Disponibilité, contrainte chevauchement, occupation)
- **Phase 5** : 13 tests (Centre robustesse, API down, Kafka down, décimales)
- **Phase 6** : 11 tests (Dashboard, filtrages, agrégations)
- **Sécurité** : 19 tests (ACLs, record rules, refus accès)
- **RDV** : 6 tests (Validations, statuts, timestamps)

**Total attendu** : 102 tests, 0 failed, 0 error

---

## 🚨 Robustesse

### Odoo reste fonctionnel si :
- ✅ **Kafka est down** : RDV se crée quand même, événement perdu (fail-silent)
- ✅ **Redis/API est down** : Affluence affiche "NA", aucune exception
- ✅ **PostgreSQL est down** : Arrêt normal (Odoo lui-même s'arrête)

### Données garanties
- ✅ **Pas de nom patient** dans Kafka, Redis, MongoDB, rapports
- ✅ **Valeur manquante** = "NA" (jamais 0)
- ✅ **Données simulées** étiquetées "source: simulation" ou "SIMULÉ"
- ✅ **Pas de mot de passe** dans le code

---

## 📈 Indicateurs calculés

### Affluence par centre (depuis API)
- `affluence_en_attente` : Nombre entier (Integer) ou 0
- `affluence_attente_moyenne` : Format "7.5" (1 décimale) ou "NA"
- `date_derniere_mise_a_jour` : Timestamp (Datetime)

### Temps d'attente (RDV)
- Calculé : `(heure_prise_charge - heure_arrivee) / 60` en minutes
- Valeur : Integer ou NULL (jamais 0)
- Affichage : "15 min" ou vide

### Taux d'occupation (Personnel)
- Calculé : `(minutes_RDV_pris_en_charge / minutes_disponibles) * 100`
- MVP : Toujours "0%" (calcul RDV non implémenté)
- Valeur : "0%" ou "NA"

---

## 🔧 Configuration Kafka (optionnel)

Dans `Paramètres système` Odoo (Réglages → Paramètres techniques) :

| Clé | Valeur |
|-----|--------|
| `sante.kafka.enabled` | `1` (activer) ou `0` (désactiver) |
| `sante.kafka.bootstrap_servers` | `localhost:9092` ou `kafka-host:9092` |
| `sante.kafka.topic.events` | `sante.rendezvous.events` |

**Défaut** : aucun envoi tant que le serveur Kafka n'est pas configuré (Odoo fonctionne sans)

---

## 📋 Limitations connues

1. **Pas temps réel** : Affluence n'est à jour que si Spark est en cours d'exécution (lancé manuellement)
2. **Taux d'occupation** : estimation à 30 min par RDV
3. **GPS** : Positions estimées à partir des localités (pas de géolocalisation réelle)
4. **Alerte saturation** : Alerte simple "estimé", n'envoie pas notification
5. **Export** : Format CSV/Excel (aucune protection ne pas relire)
6. **RDV annulés** : Spark doit les ignorer (implémentation Spark requise)

---

## 🎓 Scénario de démonstration (10-15 min)

### 1. Connexion (1 min)
- Ouvrir http://127.0.0.1:8069
- Connexion admin ou rôles (Responsable, Accueil, Direction)
- Vérifier menu "Gestion Santé"

### 2. Création RDV (3 min)
- Créer Centre test (CSB-DEMO-001)
- Créer Personnel (Docteur, Infirmier)
- Créer Disponibilités (Lun-Ven 08:00-17:00)
- Créer RDV (statut attente)
- Confirmer RDV (voir transition bouton)
- Annuler RDV (voir transition bouton)

### 3. Équipements (2 min)
- Créer Équipement (Tensimètre, disponible)
- Changer état → en_panne (voir date_changement mise à jour)
- Changer état → en_maintenance

### 4. Dashboard (2 min)
- Ouvrir menu "Tableau de bord"
- Voir RDV par centre (pivot/graphique)
- Voir équipements par statut (pie chart)
- Voir personnel et occupation

### 5. Sécurité (2 min)
- Créer utilisateur Responsable centre CSB-DEMO-001
- Vérifier : Voit son centre, pas les autres
- Créer utilisateur Direction
- Vérifier : Voit tous les centres (lecture)

### 6. API Affluence (optionnel, 3-5 min si Spark lancé)
- Lancer Spark streaming : `docker exec elk-spark-1 spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0 /home/jovyan/work/src/streaming/streaming_rdv_odoo.py --max-seconds 90`
- Fiche Centre affiche affluence (attente_moyenne : "7.5" ou "NA")
- Si API down : vérifier affiche "NA" (pas erreur)

---

## 🛠️ Commandes utiles

### Développement
```powershell
# Réinstaller module (perte données test)
$odoo = "C:\Program Files\ODOO 17.0.20261016"
& "$odoo\python\python.exe" "$odoo\server\odoo-bin" -c "$odoo\server\odoo.conf" `
  -d odoo17_tp1_test --delete-db-after-tests -u sante --stop-after-init
```

### Sauvegarde/Restauration
```powershell
# Dump base test
"C:\Program Files\PostgreSQL\bin\pg_dump.exe" -U openpg odoo17_tp1_test `
  > "F:\Projets ODOO+ERP\Odoo\backups\odoo17_tp1_test_$(Get-Date -Format 'yyyyMMdd_HHmmss').sql"

# Restaurer base test
"C:\Program Files\PostgreSQL\bin\psql.exe" -U openpg odoo17_tp1_test `
  < "F:\Projets ODOO+ERP\Odoo\backups\odoo17_tp1_test_20261216_120000.sql"
```

---

## 📚 Documentation complémentaire

- `COMPRENDRE.md` : Spécification technique des modèles, formules, tests
- `PROGRESSION.md` : Journal des étapes d'exécution, problèmes rencontrés
- `RAPPORT_FINAL.md` : Résultats des tests, fichiers créés, limitations

---

## 👨‍💻 Support

Projet académique (PFE ITBS 2026). Aucun support production.

**Auteur** : Développement Odoo 17 + Big Data AccessFlow  
**Date** : Décembre 2026  
**Statut** : MVP académique (fonctionnel, limité)
