import requests
import json
import hashlib
import hmac
from django.utils.timezone import now
from .models import Webhook, WebhookLog


def send_webhook_event(event, data):
    webhooks = Webhook.objects.filter(is_active=True)

    for webhook in webhooks:
        try:
            # ✅ Build payload
            payload = {
                "event": event,
                "timestamp": now().isoformat(),  # ✅ better than delivery_date
                "data": data
            }

            payload_json = json.dumps(payload, default=str)

            # ✅ Headers
            headers = {
                "Content-Type": "application/json"
            }

            # ✅ Add signature (industry standard 🔐)
            if webhook.secret_key:
                signature = hmac.new(
                    webhook.secret_key.encode(),
                    payload_json.encode(),
                    hashlib.sha256
                ).hexdigest()

                headers["Authorization"] = f"Bearer {webhook.secret_key}"
                headers["X-Signature"] = signature

            # ✅ Send request
            response = requests.post(
                webhook.url,
                data=payload_json,
                headers=headers,
                timeout=10
            )

            # ✅ Save log
            WebhookLog.objects.create(
                webhook=webhook,
                event=event,
                payload=payload,
                response_status=response.status_code,
                response_body=response.text[:2000],
                is_success=200 <= response.status_code < 300  # ✅ better check
            )

        except requests.exceptions.Timeout:
            WebhookLog.objects.create(
                webhook=webhook,
                event=event,
                payload=payload,
                response_body="Timeout Error",
                is_success=False
            )

        except requests.exceptions.ConnectionError:
            WebhookLog.objects.create(
                webhook=webhook,
                event=event,
                payload=payload,
                response_body="Connection Error",
                is_success=False
            )

        except Exception as e:
            WebhookLog.objects.create(
                webhook=webhook,
                event=event,
                payload=payload,
                response_body=str(e),
                is_success=False
            )