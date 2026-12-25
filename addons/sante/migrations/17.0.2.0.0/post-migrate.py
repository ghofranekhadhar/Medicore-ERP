from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Crée une fiche patient par (nom, centre) et la relie aux rendez-vous existants."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    cr.execute("""SELECT centre_id, nom_patient, array_agg(id)
                    FROM sante_rendezvous WHERE patient_id IS NULL
                GROUP BY centre_id, nom_patient""")
    for centre_id, nom, ids in cr.fetchall():
        patient = env['sante.patient'].create({'name': nom, 'centre_id': centre_id})
        cr.execute("UPDATE sante_rendezvous SET patient_id = %s WHERE id IN %s", (patient.id, tuple(ids)))
