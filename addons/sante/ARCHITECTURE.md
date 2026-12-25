# Architecture du module Sante

## Diagramme de classe UML

```mermaid
classDiagram
    class Delegation {
        +String name
        +String code_population
        +Integer deleg_id
        +String adm_id
        +String hasc
    }

    class Centre {
        +String nom
        +String ville
        +String horaires
        +String accessflow_centre_id
        +String adresse
        +String telephone
        +Integer capacite
        +Float latitude
        +Float longitude
        +String source_position
        +Integer affluence_en_attente (computed)
        +String affluence_attente_moyenne (computed)
        +Datetime date_derniere_mise_a_jour (computed)
        +_get_affluence_realtime()
        +_compute_affluence_display()
    }

    class Service {
        +String code
        +String name
    }

    class Rendezvous {
        +String nom_patient
        +Date date_rdv
        +String statut
        +Datetime heure_arrivee
        +Datetime heure_prise_charge
        +Integer temps_attente (computed)
        +String event_id
        +_envoyer_kafka_event()
        +action_confirmer()
        +action_annuler()
    }

    class Personnel {
        +String nom
        +String prenom
        +String fonction
        +String telephone
        +String taux_occupation (computed)
        +_compute_taux_occupation()
    }

    class Disponibilite {
        +Integer jour_semaine
        +Float heure_debut
        +Float heure_fin
        +_validate_no_overlap()
        +_envoyer_kafka_event()
    }

    class Equipement {
        +String name
        +String etat
        +Datetime date_changement
        +String description
        +_envoyer_kafka_event()
    }

    class ResUsers {
        +Many2one sante_centre_id
    }

    %% Relations
    Delegation "1" --> "*" Centre : contains
    Centre "1" --> "*" Rendezvous : has
    Centre "1" --> "*" Personnel : employs
    Centre "1" --> "*" Equipement : owns
    Service "1" --> "*" Rendezvous : provides
    Personnel "1" --> "*" Disponibilite : schedules
    Personnel "1" --> "*" Rendezvous : treats
    ResUsers "1" --> "0..1" Centre : assigned_to
```

## Diagramme de séquence : Création RDV

```mermaid
sequenceDiagram
    actor User as Agent Accueil
    participant Odoo as Odoo 17 (sante)
    participant Kafka as Kafka Broker
    participant Spark as Spark Streaming
    participant Redis as Redis
    participant API as FastAPI

    User->>Odoo: Crée RDV (nom_patient, centre, date)
    activate Odoo
    Odoo->>Odoo: Valide date >= aujourd'hui
    Odoo->>Odoo: Vérifie unicité (centre, date, patient)
    Odoo->>Odoo: Crée event_id (UUID)
    Odoo->>Kafka: Envoie event_type=creation<br/>(async thread)
    deactivate Odoo
    
    Note over Kafka: sante.rendezvous.events<br/>event_id unique

    Spark->>Kafka: Consomme event (création)
    activate Spark
    Spark->>Spark: Agrège : en_attente++
    Spark->>Spark: Calcule attente_moyenne
    Spark->>Redis: MAJ accessflow:rdv:real:*
    deactivate Spark

    API->>Redis: GET accessflow:rdv:real:en_attente:CSB-001
    activate API
    API->>API: Formate attente_moyenne (1 décimale)
    API-->>Odoo: JSON {en_attente: 5, attente_moyenne: 7.5}
    deactivate API

    Odoo->>Odoo: Affiche sur fiche Centre<br/>affluence_en_attente = 5<br/>affluence_attente_moyenne = "7.5"
```

## Diagramme de séquence : Transition RDV statut

```mermaid
sequenceDiagram
    actor User as Responsable Centre
    participant View as Formulaire RDV
    participant Odoo as Modèle sante.rendezvous
    participant Kafka as Kafka (async)

    User->>View: Clique "Confirmer"<br/>(visible si statut='attente')
    activate Odoo
    Odoo->>Odoo: write({'statut': 'confirme'})
    Odoo->>Odoo: Crée event_id (UUID)
    Odoo->>Kafka: Envoie event_type=confirmation
    Note over Kafka: Thread asynchrone<br/>Fail-silent si erreur
    deactivate Odoo
    
    User->>View: Voit statut = "Confirmé"
    User->>View: Clique "Annuler"<br/>(visible si statut != 'annule')
    activate Odoo
    Odoo->>Kafka: Envoie event_type=annulation
    deactivate Odoo
    
    User->>View: Voit statut = "Annulé"
    Note over View: Boutons "Confirmer" et "Annuler"<br/>restent cachés
```

## Flux d'affluence temps réel

```mermaid
graph TD
    A["Odoo: Crée RDV<br/>event_type=creation"] -->|Kafka async| B["Topic: sante.rendezvous.events"]
    B -->|Consomme| C["Spark Streaming<br/>streaming_rdv_odoo.py"]
    C -->|Agrège par centre| D["État par centre:<br/>en_attente = COUNT<br/>attente_moyenne = MEDIAN"]
    D -->|Écrit| E["Redis<br/>accessflow:rdv:real:*"]
    E -->|GET| F["FastAPI<br/>GET /centre/CSB-001/affluence"]
    F -->|HTTP GET<br/>timeout 2s| G["Odoo Centre<br/>affluence_en_attente<br/>affluence_attente_moyenne"]
    G -->|Affiche sur fiche| H["Utilisateur voit<br/>Affluence: 5<br/>Attente: 7.5 min"]
    
    style A fill:#e1f5ff
    style B fill:#fff3e0
    style C fill:#f3e5f5
    style E fill:#e8f5e9
    style F fill:#fff9c4
    style H fill:#c8e6c9
```

## Architecture complète : ERP + Big Data

```
┌─────────────────────────────────────────────────────────────┐
│                     Utilisateurs Odoo                       │
│          (Administrateur, Responsable, Accueil, Direction)  │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
        ┌─────────────────────────────────┐
        │      Odoo 17 ERP (sante)        │
        │  ┌───────────────────────────┐  │
        │  │ Modèles:                  │  │
        │  │ • Centre                  │  │
        │  │ • Rendezvous              │  │
        │  │ • Personnel               │  │
        │  │ • Equipement              │  │
        │  │ • Disponibilite           │  │
        │  │ • Delegation              │  │
        │  │ • Service                 │  │
        │  └───────────────────────────┘  │
        │  ┌───────────────────────────┐  │
        │  │ Vues:                     │  │
        │  │ • Liste/Formulaire        │  │
        │  │ • Dashboard (Pivot/Graph) │  │
        │  └───────────────────────────┘  │
        │  ┌───────────────────────────┐  │
        │  │ Sécurité (record rules)   │  │
        │  │ Par centre (Responsable)  │  │
        │  └───────────────────────────┘  │
        └────┬──────────────────────┬─────┘
             │ Kafka async          │ HTTP GET timeout 2s
             │ (créer événement)    │ (afflluence temps réel)
             ▼                      ▼
    ┌────────────────────┐  ┌──────────────────────┐
    │   Kafka Broker     │  │  FastAPI (8090)      │
    │   (port 9092)      │  │  Orientation Patient │
    │                    │  │  Reads Redis keys    │
    │  Topics:           │  │  Returns JSON        │
    │  • rendezvous      │  │  en_attente,         │
    │  • equipement      │  │  attente_moyenne     │
    │  • disponibilite   │  │  date_update         │
    └─────────┬──────────┘  └──────────┬───────────┘
              │                        │
              │ Spark streaming        │
              │ consomme               │ Réponse JSON
              ▼                        │
    ┌────────────────────┐             │
    │  Spark Streaming   │─────┐       │
    │  (port 7077)       │     │       │
    │                    │     │       │
    │ streaming_rdv_     │     │       │
    │ odoo.py            │     │       │
    │                    │     │       │
    │ Agrège affluence   │     │       │
    │ par centre         │     │       │
    └─────────┬──────────┘     │       │
              │                │       │
              ▼                ▼       │
    ┌────────────────────┐             │
    │   Redis (6379)     │─────────────┘
    │                    │
    │ Keys:              │
    │ accessflow:rdv:    │
    │  real:en_attente:  │
    │   CSB-xxx          │
    │  real:attente_     │
    │   moyenne:CSB-xxx  │
    └────────────────────┘
```

## Modèle de données : Relations

```
                        Delegation
                             △
                             │ 1
                             │
                      has ───┤
                             │ *
                             │
                           Centre ──► Affluence (API)
                             △          Red is key:
                             │          en_attente
                       1  │  *         attente_moyenne
                   ├──────┼──────┤
                   │      │      │
              Personnel  RDV   Equipement
                   △      △
                   │      │
            1  │  * 1  │  *
              │      │
          Disponibilite  Service
```

## Flux de sécurité : Accès record rule

```mermaid
sequenceDiagram
    participant User as Utilisateur
    participant Odoo as Odoo (ACL)
    participant RuleEngine as Record Rules
    participant DB as PostgreSQL

    User->>Odoo: Accède Centre ID=1 (CSB-001)
    activate Odoo
    
    alt Administrateur
        Odoo->>Odoo: ACL: sante_admin = CRUD ✓
        Odoo->>DB: SELECT Centre WHERE id=1 (pas filtre)
        DB-->>Odoo: ✓ Retourne
    else Responsable Centre CSB-001
        Odoo->>Odoo: ACL: sante_responsable = READ/WRITE ✓
        Odoo->>RuleEngine: Applique record rule
        RuleEngine->>RuleEngine: Domain:<br/>[('id', '=', user.sante_centre_id.id)]
        RuleEngine->>DB: SELECT Centre WHERE<br/>id=1 AND id=42 (user.centre=42)
        DB-->>Odoo: ✗ Vide (refusé)
    else Responsable Centre CSB-002
        Odoo->>Odoo: ACL: sante_responsable = READ/WRITE ✓
        Odoo->>RuleEngine: Applique record rule
        RuleEngine->>DB: SELECT Centre WHERE<br/>id=1 AND id=42 (user.centre=42)
        DB-->>Odoo: ✗ Vide (refusé)
    else Direction
        Odoo->>Odoo: ACL: sante_direction = READ ONLY ✓
        Odoo->>RuleEngine: Applique record rule
        RuleEngine->>RuleEngine: Domain:<br/>[(1, '=', 1)] (tous les centres)
        Odoo->>DB: SELECT Centre WHERE id=1
        DB-->>Odoo: ✓ Retourne (lecture seule)
    end
    
    deactivate Odoo
```

---

## Résumé des technologies

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| **ERP** | Odoo 17 (Python) | Gestion métier (RDV, Personnel, etc.) |
| **Message broker** | Apache Kafka | Événements asynchrones (non-bloquants) |
| **Streaming** | Apache Spark | Agrégation temps quasi-réel |
| **Cache** | Redis | Clés d'état pour API |
| **Stockage état** | MongoDB | Persistence événements |
| **Indexation** | Elasticsearch | Analyses Big Data (optionnel) |
| **API temps réel** | FastAPI | Affluence patient en temps réel |
| **Orchestration** | Docker Compose | Stack Big Data |
| **Base données** | PostgreSQL | Persistence Odoo |
| **Sécurité** | Record Rules Odoo | Contrôle d'accès par centre |

---

**Dernière mise à jour** : Décembre 2026  
**Statut** : MVP académique
