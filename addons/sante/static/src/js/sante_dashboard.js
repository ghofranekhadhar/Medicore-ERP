/** @odoo-module */

import { registry } from "@web/core/registry";
import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class SanteDashboard extends Component {
    static template = "sante.SanteDashboard";
    
    setup() {
        this.orm = useService("orm");
        this.user = useService("user");
        this.actionService = useService("action");
        this.state = useState({
            cards: {},
            tables: {},
            rdvBycentre: [],
            daily: [],
            equipmentStatus: [],
            personnelOccupation: [],
            loading: true,
            error: null,
            filters: {
                period: "30days",
                centre_id: null,
            },
            availablePeriods: [
                { value: "7days", label: "7 jours" },
                { value: "30days", label: "30 jours" },
                { value: "all", label: "Tout" },
            ],
            centres: [],
            userCentre: null,
            userRole: "admin", // 'admin', 'responsable', 'direction', 'accueil'
        });
        
        onWillStart(async () => {
            await this.loadInitialData();
        });
    }
    
    async loadInitialData() {
        try {
            this.state.loading = true;
            
            // Charger user info et centres
            const userId = this.user.userId;
            const userInfo = await this.orm.read("res.users", [userId], ["groups_id", "sante_centre_id"]);
            
            const user = userInfo[0];
            if (user && user.groups_id && user.groups_id.length > 0) {
                // Déterminer le rôle
                const groupNames = await this.orm.read("res.groups", user.groups_id, ["name"]);
                
                for (const group of groupNames) {
                    if (group.name && group.name.includes("Admin")) {
                        this.state.userRole = "admin";
                    } else if (group.name && group.name.includes("Responsable")) {
                        this.state.userRole = "responsable";
                        this.state.userCentre = user.sante_centre_id?.[0] || null;
                        this.state.filters.centre_id = this.state.userCentre;
                    } else if (group.name && group.name.includes("Direction")) {
                        this.state.userRole = "direction";
                    }
                }
            }
            
            // Charger les centres
            const centres = await this.orm.call("sante.centre", "search_read", [], {
                fields: ["id", "nom_affiche"],
                order: "nom asc",
            });
            this.state.centres = centres;
            
            // Charger les données du dashboard
            await this.loadDashboardData();
        } catch (err) {
            this.state.error = `Erreur: ${err.message || err}`;
            console.error("Dashboard init error:", err);
        } finally {
            this.state.loading = false;
        }
    }
    
    async loadDashboardData() {
        try {
            this.state.loading = true;
            this.state.error = null;
            
            // Appel RPC via ORM service
            const result = await this.orm.call(
                "sante.dashboard",
                "get_dashboard_data",
                [
                    this.state.filters.period,
                    this.state.filters.centre_id,
                ]
            );
            
            if (result) {
                this.state.cards = result.cards || {};
                this.state.tables = result.tables || {};
            }
            
            // Load section data
            await this.loadRDVBycentre();
            await this.loadEquipmentStatus();
            await this.loadPersonnelOccupation();
            
            // Debug: Log loaded data
            console.log("Dashboard data loaded successfully");
            console.log("RDV By Centre rows:", this.state.rdvBycentre.length);
            console.log("Equipment Status rows:", this.state.equipmentStatus.length);
            console.log("Personnel Occupation rows:", this.state.personnelOccupation.length);
        } catch (err) {
            this.state.error = `Erreur: ${err.message || err}`;
            console.error("Dashboard data error:", err);
        } finally {
            this.state.loading = false;
        }
    }
    
    async loadRDVBycentre() {
        try {
            if (this.state.userRole === 'direction') {
                this.state.rdvBycentre = [];
                this.state.daily = [];
                return;
            }
            
            // Build domain based on filters
            let domain = [];
            if (this.state.filters.centre_id) {
                domain = [['centre_id', '=', this.state.filters.centre_id]];
            } else if (this.state.userRole === 'responsable' && this.state.userCentre) {
                domain = [['centre_id', '=', this.state.userCentre]];
            }
            
            // Apply period filter if needed
            if (this.state.filters.period !== 'all') {
                const today = new Date();
                let startDate = new Date();
                if (this.state.filters.period === '7days') {
                    startDate.setDate(today.getDate() - 7);
                } else if (this.state.filters.period === '30days') {
                    startDate.setDate(today.getDate() - 30);
                }
                domain.push(['date_rdv', '>=', startDate.toISOString().split('T')[0]]);
            }
            
            const rdvs = await this.orm.call(
                "sante.rendezvous",
                "search_read",
                [domain, ["centre_id", "statut", "date_rdv"]]
            );
            
            // Group by centre
            const grouped = {};
            const centres_map = {};
            this.state.centres.forEach(c => centres_map[c.id] = c.nom_affiche);
            
            this.state.daily = this.groupByDay(rdvs);
            
            rdvs.forEach(rdv => {
                const centre_id = rdv.centre_id[0];
                if (!grouped[centre_id]) {
                    grouped[centre_id] = {
                        centre_id: centre_id,
                        centre_name: centres_map[centre_id],
                        total: 0,
                        confirmes: 0,
                        attente: 0,
                    };
                }
                grouped[centre_id].total++;
                if (rdv.statut === 'confirme') grouped[centre_id].confirmes++;
                else if (rdv.statut === 'attente') grouped[centre_id].attente++;
            });
            
            this.state.rdvBycentre = Object.values(grouped)
                .sort((a, b) => b.total - a.total)
                .slice(0, 10);
        } catch (err) {
            console.error("Error loading RDV by centre:", err);
            this.state.error = `Erreur chargement RDV: ${err.message || err}`;
            this.state.rdvBycentre = [];
        }
    }
    
    async loadEquipmentStatus() {
        try {
            if (this.state.userRole === 'direction') {
                this.state.equipmentStatus = [];
                return;
            }
            
            const domain = [['etat', 'in', ['en_panne', 'en_maintenance']]];
            if (this.state.filters.centre_id) {
                domain.push(['centre_id', '=', this.state.filters.centre_id]);
            } else if (this.state.userRole === 'responsable' && this.state.userCentre) {
                domain.push(['centre_id', '=', this.state.userCentre]);
            }
            
            const equipments = await this.orm.call(
                "sante.equipement",
                "search_read",
                [domain, ["name", "centre_id", "etat", "date_changement"]]
            );
            
            const centres_map = {};
            this.state.centres.forEach(c => centres_map[c.id] = c.nom_affiche);
            
            const etat_labels = {
                'en_panne': 'En panne',
                'en_maintenance': 'En maintenance',
                'disponible': 'Disponible',
            };
            
            this.state.equipmentStatus = equipments.map(eq => ({
                id: eq.id,
                name: eq.name,
                centre_name: centres_map[eq.centre_id[0]],
                etat: eq.etat,
                etat_label: etat_labels[eq.etat] || eq.etat,
                date_changement: eq.date_changement,
            }));
        } catch (err) {
            console.error("Error loading equipment status:", err);
            this.state.error = `Erreur chargement équipements: ${err.message || err}`;
            this.state.equipmentStatus = [];
        }
    }
    
    async loadPersonnelOccupation() {
        try {
            if (this.state.userRole === 'direction') {
                this.state.personnelOccupation = [];
                return;
            }
            
            const domain = [];
            if (this.state.filters.centre_id) {
                domain.push(['centre_id', '=', this.state.filters.centre_id]);
            } else if (this.state.userRole === 'responsable' && this.state.userCentre) {
                domain.push(['centre_id', '=', this.state.userCentre]);
            }
            
            const personnel = await this.orm.call(
                "sante.personnel",
                "search_read",
                [domain, ["nom", "prenom", "fonction", "centre_id", "taux_occupation"]]
            );
            
            const centres_map = {};
            this.state.centres.forEach(c => centres_map[c.id] = c.nom_affiche);
            
            const fonction_labels = {
                'medecin': 'Médecin',
                'infirmier': 'Infirmier',
                'secretaire': 'Secrétaire',
                'autre': 'Autre',
            };
            
            this.state.personnelOccupation = personnel.map(p => ({
                id: p.id,
                full_name: `${p.nom} ${p.prenom}`,
                fonction_label: fonction_labels[p.fonction] || p.fonction,
                centre_name: centres_map[p.centre_id[0]],
                taux_occupation: p.taux_occupation || 'N/A',
            }));
        } catch (err) {
            console.error("Error loading personnel occupation:", err);
            this.state.error = `Erreur chargement personnel: ${err.message || err}`;
            this.state.personnelOccupation = [];
        }
    }
    
    async onPeriodChange(ev) {
        this.state.filters.period = ev.target.value;
        await this.loadDashboardData();
    }
    
    async onCentreChange(ev) {
        this.state.filters.centre_id = ev.target.value === "" ? null : parseInt(ev.target.value);
        await this.loadDashboardData();
    }
    
    goToRDVView(ev) {
        ev.preventDefault();
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            res_model: 'sante.rendezvous',
            view_mode: 'pivot,graph',
            views: [[false, 'pivot'], [false, 'graph']],
            target: 'current',
        });
    }
    
    goToEquipmentView(ev) {
        ev.preventDefault();
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            res_model: 'sante.equipement',
            view_mode: 'graph,tree',
            views: [[false, 'graph'], [false, 'tree']],
            target: 'current',
        });
    }
    
    goToPersonnelView(ev) {
        ev.preventDefault();
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            res_model: 'sante.personnel',
            view_mode: 'tree,form',
            views: [[false, 'tree'], [false, 'form']],
            target: 'current',
        });
    }
    
    // 14 jours consécutifs qui se terminent au dernier rendez-vous trouvé
    groupByDay(rdvs) {
        const counts = {};
        rdvs.forEach((rdv) => {
            const day = rdv.date_rdv.slice(0, 10);
            counts[day] = (counts[day] || 0) + 1;
        });
        const last = Object.keys(counts).sort().pop();
        if (!last) return [];
        const max = Math.max(...Object.values(counts));
        return Array.from({ length: 14 }, (_, i) => {
            const date = new Date(last + "T00:00:00Z");
            date.setUTCDate(date.getUTCDate() - (13 - i));
            const key = date.toISOString().slice(0, 10);
            const total = counts[key] || 0;
            return {
                key,
                total,
                height: Math.round((total / max) * 100),
                label: key.slice(8, 10) + "/" + key.slice(5, 7),
            };
        });
    }
    
    get statusSplit() {
        const total = this.state.cards.rdv_total || 0;
        const confirmed = this.state.cards.rdv_confirmes || 0;
        const cancelled = Math.round((total * (this.state.cards.taux_annulation || 0)) / 100);
        return [
            { key: "ok", label: "Confirmés", value: confirmed },
            { key: "wait", label: "En attente", value: total - confirmed - cancelled },
            { key: "no", label: "Annulés", value: cancelled },
        ];
    }
    
    get donutStyle() {
        const total = this.state.cards.rdv_total;
        if (!total) return "background: #f2e4ea";
        const [ok, wait] = this.statusSplit;
        const a = (ok.value / total) * 100;
        const b = a + (wait.value / total) * 100;
        return `background: conic-gradient(#a8577c 0 ${a}%, #d18ba8 ${a}% ${b}%, #ecc8d6 ${b}% 100%)`;
    }
    
    get confirmationRate() {
        const total = this.state.cards.rdv_total;
        return total ? Math.round((this.state.cards.rdv_confirmes / total) * 100) : 0;
    }
    
    formatDecimal(val) {
        if (val === null || val === undefined || val === false) return "N/A";
        return Number(val).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
    }
    
    // Odoo renvoie les dates en UTC : "AAAA-MM-JJ HH:MM:SS"
    formatDate(val) {
        if (!val) return "—";
        const date = new Date(val.replace(" ", "T") + "Z");
        return date.toLocaleDateString("fr-FR", { day: "2-digit", month: "short", year: "numeric" });
    }
    
    barWidth(value) {
        const max = Math.max(1, ...this.state.rdvBycentre.map((r) => r.total));
        return Math.round((value / max) * 100);
    }
    
    // taux_occupation est un texte : "45%" ou "NA"
    occupationValue(taux) {
        const value = parseInt(taux, 10);
        return Number.isNaN(value) ? null : value;
    }
    
    occupationLevel(taux) {
        const value = this.occupationValue(taux);
        if (value >= 85) return "is-high";
        if (value >= 60) return "is-medium";
        return "is-low";
    }
    
    initials(name) {
        return (name || "").split(" ").filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
    }
    
    formatNumber(val) {
        if (val === null || val === undefined) return "0";
        return val.toString();
    }
    
    formatPercent(val) {
        if (val === null || val === undefined) return "0%";
        return Math.round(val) + "%";
    }
}

// Enregistrer le composant comme action client
registry.category("actions").add("sante.dashboard", SanteDashboard);
