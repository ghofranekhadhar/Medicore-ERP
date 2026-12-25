"""Tests de sécurité : rôles et droits d'accès par centre."""

from odoo.exceptions import AccessError

from .common import SanteTestCase


class TestSecurityRoles(SanteTestCase):
    """Tester les rôles et les accès par centre."""

    def setUp(self):
        super().setUp()
        
        # Groupes
        self.group_admin = self.env.ref('sante.group_sante_admin')
        self.group_responsable = self.env.ref('sante.group_sante_responsable_centre')
        self.group_accueil = self.env.ref('sante.group_sante_agent_accueil')
        self.group_direction = self.env.ref('sante.group_sante_direction')
        
        # Délégation et centres
        self.delegation = self.env['sante.delegation'].create({
            'name': 'Nabeul Centre',
            'code_population': '1001',
            'deleg_id': 9001,
        })
        
        self.centre_1 = self.env['sante.centre'].create({
            'nom': 'CSB-TEST-A',
            'ville': 'Nabeul Test',
            'delegation_id': self.delegation.id,
        })
        
        self.centre_2 = self.env['sante.centre'].create({
            'nom': 'CSB-TEST-B',
            'ville': 'Nabeul Test',
            'delegation_id': self.delegation.id,
        })
        
        # Utilisateurs avec rôles
        self.user_admin = self.env['res.users'].create({
            'login': 'admin_sante',
            'name': 'Administrateur Santé',
            'email': 'admin@sante.test',
            'groups_id': [(4, self.group_admin.id)],
        })
        
        self.user_responsable_1 = self.env['res.users'].create({
            'login': 'responsable_csb001',
            'name': 'Responsable CSB-001',
            'email': 'resp1@sante.test',
            'groups_id': [(4, self.group_responsable.id)],
            'sante_centre_id': self.centre_1.id,
        })
        
        self.user_responsable_2 = self.env['res.users'].create({
            'login': 'responsable_csb002',
            'name': 'Responsable CSB-002',
            'email': 'resp2@sante.test',
            'groups_id': [(4, self.group_responsable.id)],
            'sante_centre_id': self.centre_2.id,
        })
        
        self.user_accueil = self.env['res.users'].create({
            'login': 'accueil_csb001',
            'name': 'Agent d\'accueil CSB-001',
            'email': 'accueil@sante.test',
            'groups_id': [(4, self.group_accueil.id)],
            'sante_centre_id': self.centre_1.id,
        })
        
        self.user_direction = self.env['res.users'].create({
            'login': 'direction',
            'name': 'Direction',
            'email': 'direction@sante.test',
            'groups_id': [(4, self.group_direction.id)],
        })

    def test_admin_crud_all(self):
        """Admin : CRUD tous les modèles."""
        RDV = self.env['sante.rendezvous'].with_user(self.user_admin)
        
        rdv = RDV.create({
            'nom_patient': 'Patient Admin',
            'centre_id': self.centre_1.id,
            'date_rdv': '2099-12-20 09:00:00',
        })
        self.assertIsNotNone(rdv.id)
        
        rdv.write({'nom_patient': 'Patient Admin Update'})
        rdv.unlink()

    def test_responsable_centre_access_own(self):
        """Responsable : accès à son centre uniquement."""
        Centre = self.env['sante.centre'].with_user(self.user_responsable_1)
        
        # Peut lire son centre
        self_centres = Centre.search([('id', '=', self.centre_1.id)])
        self.assertEqual(len(self_centres), 1)
        
        # Ne voit pas l'autre centre
        other_centres = Centre.search([('id', '=', self.centre_2.id)])
        self.assertEqual(len(other_centres), 0)

    def test_responsable_rdv_own_centre(self):
        """Responsable : RDV de son centre uniquement."""
        RDV = self.env['sante.rendezvous'].with_user(self.user_responsable_1)
        
        # Peut créer RDV dans son centre
        rdv1 = RDV.create({
            'nom_patient': 'Patient CSB-001',
            'centre_id': self.centre_1.id,
            'date_rdv': '2099-12-20 09:00:00',
        })
        self.assertIsNotNone(rdv1.id)
        
        # Ne peut pas voir RDV d'un autre centre
        rdv2 = self.env['sante.rendezvous'].create({
            'nom_patient': 'Patient CSB-002',
            'centre_id': self.centre_2.id,
            'date_rdv': '2099-12-20 09:00:00',
        })
        
        rdv_list = RDV.search([('id', '=', rdv2.id)])
        self.assertEqual(len(rdv_list), 0)

    def test_accueil_rdv_read_create_update_no_delete(self):
        """Agent d'accueil : RDV R/C/U sans suppression."""
        RDV = self.env['sante.rendezvous'].with_user(self.user_accueil)
        
        # Peut créer RDV
        rdv = RDV.create({
            'nom_patient': 'Patient Accueil',
            'centre_id': self.centre_1.id,
            'date_rdv': '2099-12-20 09:00:00',
        })
        
        # Peut modifier RDV
        rdv.write({'nom_patient': 'Patient Accueil Update'})
        self.assertEqual(rdv.nom_patient, 'Patient Accueil Update')
        
        # Ne peut pas supprimer RDV
        with self.assertRaises(AccessError):
            rdv.unlink()

    def test_direction_centre_read_only(self):
        """Direction : lecture des centres uniquement."""
        Centre = self.env['sante.centre'].with_user(self.user_direction)
        
        # Peut lire tous les centres
        centres = Centre.search([])
        self.assertGreater(len(centres), 0)
        
        # Ne peut pas modifier
        with self.assertRaises(AccessError):
            self.centre_1.with_user(self.user_direction).write({'nom': 'CSB-TEST-A Modifié'})

    def test_direction_no_rdv_access(self):
        """Direction : AUCUN accès aux RDV."""
        RDV = self.env['sante.rendezvous'].with_user(self.user_direction)
        
        with self.assertRaises(AccessError):
            RDV.search([])

    def test_direction_no_personnel_access(self):
        """Direction : AUCUN accès au personnel."""
        Personnel = self.env['sante.personnel'].with_user(self.user_direction)
        
        with self.assertRaises(AccessError):
            Personnel.search([])

    def test_accueil_no_centre_write(self):
        """Agent d'accueil : ne peut pas modifier son centre."""
        with self.assertRaises(AccessError):
            self.centre_1.with_user(self.user_accueil).write({'nom': 'CSB-TEST-A Modifié'})

    def test_responsable_other_centre_denied(self):
        """Responsable : ne peut pas créer RDV dans un autre centre."""
        RDV = self.env['sante.rendezvous'].with_user(self.user_responsable_1)
        
        # Essayer de créer un RDV dans l'autre centre
        with self.assertRaises(AccessError):
            RDV.create({
                'nom_patient': 'Patient CSB-002',
                'centre_id': self.centre_2.id,
                'date_rdv': '2099-12-20 09:00:00',
            })

    def test_base_admin_in_sante_admin_group(self):
        """base.user_admin doit être dans le groupe Administrateur Santé."""
        base_admin = self.env.ref('base.user_admin')
        group_admin = self.env.ref('sante.group_sante_admin')
        
        # Vérifier que base.user_admin est dans le groupe
        self.assertIn(group_admin, base_admin.groups_id)
