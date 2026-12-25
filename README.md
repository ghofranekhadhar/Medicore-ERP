# MediCore ERP

### Système de gestion des centres de santé

MediCore ERP est un module de gestion développé avec **Odoo 17** pour centraliser et faciliter la gestion administrative des centres de santé.

Le projet s'intègre dans une solution globale, en complément de **MediCore Big Data**, qui permet le traitement et l'analyse des données afin de produire des indicateurs utiles au suivi de l'activité des centres.

## Fonctionnalités principales

- **Gestion des centres de santé** et des délégations.
- **Gestion des patients et des rendez-vous.**
- **Gestion du personnel** et des disponibilités.
- **Gestion des équipements** et suivi de leur état.
- **Tableau de bord** pour le suivi des activités et des indicateurs.
- **Gestion des accès** et sécurisation des données.

## Architecture du projet

MediCore est composé de deux projets complémentaires :

| Projet | Description |
|---|---|
| [MediCore ERP](https://github.com/ghofranekhadhar/Medicore-ERP) | Gestion administrative et opérationnelle des centres de santé avec Odoo. |
| [MediCore Big Data](https://github.com/ghofranekhadhar/Medicore-Bigdata) | Traitement des événements et analyse des données pour produire des indicateurs d'affluence. |

L'intégration permet de relier les opérations réalisées dans l'ERP au traitement des données par la plateforme Big Data, afin de restituer les indicateurs disponibles dans l'interface de gestion.

## Technologies utilisées

- **ERP :** Odoo 17
- **Backend :** Python
- **Interface :** XML, JavaScript, SCSS
- **Base de données :** PostgreSQL
- **Big Data :** Apache Kafka, Apache Spark, Redis
- **API :** FastAPI
- **Analyse et visualisation :** Elasticsearch, Kibana

## Structure du projet

```text
Medicore-ERP/
├── addons/
│   └── sante/
│       ├── models/
│       ├── views/
│       ├── data/
│       ├── security/
│       ├── report/
│       ├── static/
│       ├── tests/
│       └── __manifest__.py
├── outils_diagnostic/
├── lancer_tests.py
├── run_dashboard_tests.py
└── README.md
```

## Installation

**Prérequis :** Python, Odoo 17 et PostgreSQL.

1. Cloner le dépôt :

   ```bash
   git clone https://github.com/ghofranekhadhar/Medicore-ERP.git
   ```

2. Ajouter le dossier `addons` au chemin des extensions d'Odoo.
3. Configurer les dépendances et les paramètres nécessaires.
4. Redémarrer Odoo, actualiser la liste des applications et installer le module Santé.

Pour activer l'intégration Big Data, consulter également les instructions du [dépôt MediCore Big Data](https://github.com/ghofranekhadhar/Medicore-Bigdata).

## Tests

Le projet comprend des tests automatisés dans `addons/sante/tests/` pour vérifier les principales fonctionnalités du module.

## Objectif

L'objectif de MediCore est de **centraliser la gestion des centres de santé et de faciliter le suivi de leurs activités**, en associant les fonctionnalités d'un ERP à l'analyse des données.

## Auteures

**Ghofrane Khadhar et Nour Garali**

- [GitHub — MediCore ERP](https://github.com/ghofranekhadhar/Medicore-ERP)
- [GitHub — MediCore Big Data](https://github.com/ghofranekhadhar/Medicore-Bigdata)
