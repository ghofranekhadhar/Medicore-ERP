# MediCore ERP — Gestion des centres de santé

MediCore ERP est un module de gestion développé avec **Odoo 17** pour centraliser les informations administratives et opérationnelles des centres de santé. Il facilite le suivi des patients, des rendez-vous, du personnel et des équipements au sein d'une interface unifiée.

Le projet s'intègre dans une solution globale composée de deux parties complémentaires : **MediCore ERP**, dédié à la gestion des centres de santé, et **MediCore Big Data**, consacré au traitement et à l'analyse des données pour produire des indicateurs utiles au suivi de l'activité.

## 1. Fonctionnalités principales

- **Gestion des centres de santé :** organisation des centres et des délégations.
- **Gestion des patients :** centralisation des informations et suivi administratif.
- **Gestion des rendez-vous :** suivi des rendez-vous et de leur état.
- **Gestion du personnel :** suivi des membres du personnel et de leurs disponibilités.
- **Gestion des équipements :** inventaire et suivi de leur état.
- **Tableaux de bord :** consultation des informations et des indicateurs disponibles.
- **Sécurité :** gestion des accès selon les droits attribués aux utilisateurs.

## 2. Architecture du projet

MediCore repose sur deux projets complémentaires :

| Projet | Description |
|---|---|
| [MediCore ERP](https://github.com/ghofranekhadhar/Medicore-ERP) | Gestion administrative et opérationnelle des centres de santé avec Odoo 17. |
| [MediCore Big Data](https://github.com/ghofranekhadhar/Medicore-Bigdata) | Traitement des événements, analyse des données et visualisation des indicateurs territoriaux. |

L'intégration entre les deux projets permet de relier les opérations réalisées dans l'ERP au traitement des événements par la plateforme Big Data, afin de restituer les indicateurs disponibles dans l'interface de gestion.

Les données simulées pour les démonstrations sont distinguées des événements provenant d'Odoo.

## 3. Technologies utilisées

| Composant | Technologies |
|---|---|
| ERP | Odoo 17 |
| Backend | Python |
| Interface utilisateur | XML, JavaScript, SCSS |
| Base de données ERP | PostgreSQL |
| Traitement Big Data | Apache Spark, PySpark |
| Messagerie d'événements | Apache Kafka |
| API | FastAPI |
| Analyse et stockage | Elasticsearch, Redis |
| Visualisation | Kibana |

## 4. Structure du projet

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
├── .gitignore
├── lancer_tests.py
├── restaurer_test_db.py
├── run_dashboard_tests.bat
├── run_dashboard_tests.py
├── sauvegarde_bd.py
├── LISEZ_MOI.txt
└── README.md
```

## 5. Installation et configuration

### Prérequis

- Python ;
- Odoo 17 ;
- PostgreSQL.

### Étape 1 — Cloner le dépôt

```bash
git clone https://github.com/ghofranekhadhar/Medicore-ERP.git
cd Medicore-ERP
```

### Étape 2 — Configurer Odoo

Ajouter le répertoire `addons` au chemin des extensions d'Odoo, puis vérifier la configuration de l'environnement et les dépendances nécessaires.

### Étape 3 — Installer le module Santé

1. Redémarrer le serveur Odoo.
2. Actualiser la liste des applications.
3. Rechercher le module Santé.
4. Installer le module et vérifier son fonctionnement.

Pour configurer l'intégration Big Data, consulter également le [dépôt MediCore Big Data](https://github.com/ghofranekhadhar/Medicore-Bigdata).

## 6. Tests et validation

Le projet comprend des tests automatisés dans `addons/sante/tests/` ainsi que des scripts complémentaires pour vérifier certaines fonctionnalités et les tableaux de bord.

Les tests doivent être exécutés dans un environnement Odoo configuré avec les dépendances et la base de données nécessaires.

## 7. Objectif du projet

MediCore vise à **centraliser la gestion administrative des centres de santé et à faciliter le suivi de leurs activités**. L'association d'un ERP et d'une plateforme Big Data permet de rapprocher la gestion opérationnelle, le traitement des événements et l'analyse des indicateurs disponibles.

## 8. Projets associés

- [MediCore ERP — GitHub](https://github.com/ghofranekhadhar/Medicore-ERP)
- [MediCore Big Data — GitHub](https://github.com/ghofranekhadhar/Medicore-Bigdata)

## Auteures

**Ghofrane Khadhar et Nour Garali**
