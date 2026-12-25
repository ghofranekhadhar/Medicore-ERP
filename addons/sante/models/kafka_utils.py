"""Envoi Kafka non bloquant pour les équipements et les disponibilités."""
import json
import logging
import threading

_logger = logging.getLogger(__name__)


def send_event(env, topic, event):
    """Envoie l'événement en arrière-plan. Une panne Kafka ne bloque jamais Odoo."""
    parameters = env['ir.config_parameter'].sudo()
    enabled = parameters.get_param('sante.kafka.enabled')
    if enabled and str(enabled).lower() in ('0', 'false', 'no', 'off'):
        return
    servers = parameters.get_param('sante.kafka.bootstrap_servers')
    if not servers:
        _logger.warning("sante.kafka.bootstrap_servers non configuré, événement %s non envoyé", topic)
        return

    def send():
        try:
            from kafka import KafkaProducer
            producer = KafkaProducer(
                bootstrap_servers=[s.strip() for s in servers.split(',')],
                key_serializer=lambda k: k.encode('utf-8'),
                value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
            )
            producer.send(topic, key=event['event_id'], value=event)
            producer.flush(timeout=5)
            producer.close(timeout=5)
        except Exception:
            _logger.exception("Erreur d'envoi Kafka vers %s", topic)

    threading.Thread(target=send, daemon=True).start()
