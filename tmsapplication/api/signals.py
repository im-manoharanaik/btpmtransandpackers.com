from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.db import transaction
from django.conf import settings
from main.models import Shipment, ShipmentStatusHistory, Content
from .webhooks import send_webhook_event


@receiver(pre_save, sender=Shipment)
def shipment_status_change(sender, instance, **kwargs):
    if not instance.pk:
        return

    try:
        old = Shipment.objects.get(pk=instance.pk)
    except Shipment.DoesNotExist:
        return

    if old.status != instance.status:

        # ✅ Capture required data BEFORE commit
        consignment_no = instance.consignment_no
        new_status = instance.status
        old_status = old.status
        delivery_date = str(instance.delivery_date) if instance.delivery_date else None
        destination = instance.destination

        # ✅ Fetch boxes safely BEFORE commit
        boxes = list(Content.objects.filter(shipment=instance).values(
            "batch_id",
            "count_of_box",
            "box_weight",
            "box_length",
            "box_width",
            "box_height"
        ))

        # ✅ Safe POD URL
        pod_url = None
        try:
            if instance.pod_scan:
                pod_url = settings.DOMAIN + instance.pod_scan.url
        except Exception:
            pod_url = None

        def safe_post_commit():
            # 🔹 SAVE HISTORY (independent)
            try:
                ShipmentStatusHistory.objects.create(
                    shipment=instance,
                    status=new_status,
                    location=destination,
                    remark=f"{old_status} → {new_status}"
                )
            except Exception as e:
                print("History error:", str(e))

            # 🔹 BUILD CLEAN BOX DATA
            box_data = []
            for box in boxes:
                box_data.append({
                    "batch_id": box["batch_id"],
                    "count_of_box": box["count_of_box"],
                    "weight": float(box["box_weight"] or 0),
                    "length": float(box["box_length"] or 0),
                    "width": float(box["box_width"] or 0),
                    "height": float(box["box_height"] or 0),
                })

            # 🔹 WEBHOOK PAYLOAD
            payload = {
                "consignment_no": consignment_no,
                "old_status": old_status,
                "new_status": new_status,
                "delivery_date": delivery_date,
                "pod_url": pod_url,
                "boxes": box_data
            }

            # 🔹 SEND WEBHOOK (independent)
            try:
                send_webhook_event("shipment_status_updated", payload)
            except Exception as e:
                print("Webhook error:", str(e))

        # ✅ NEVER BREAK TRANSACTION
        transaction.on_commit(safe_post_commit)