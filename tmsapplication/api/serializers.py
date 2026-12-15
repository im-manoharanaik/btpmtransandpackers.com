from rest_framework import serializers
from django.db import transaction
from main.models import Shipment, Content, ShipmentStatusHistory


# =========================
# CONTENT SERIALIZER
# =========================
class ContentSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = Content
        fields = [
            "id",
            "count_of_box",
            "box_weight",
            "box_height",
            "box_length",
            "box_width",
        ]


# =========================
# CREATE SHIPMENT SERIALIZER
# =========================
class ShipmentCreateSerializer(serializers.ModelSerializer):
    boxes = ContentSerializer(many=True)

    class Meta:
        model = Shipment
        exclude = ["consignment_no", "no_article", "actual_weight", "charged_weight"]

    def create(self, validated_data):
        boxes_data = validated_data.pop("boxes")
        request = self.context.get("request")

        # ✅ Create shipment
        shipment = Shipment.objects.create(**validated_data)

        # ✅ Ensure consignment_no is generated
        shipment.save()

        # ✅ Assign customer (optional)
        if request and hasattr(request.user, "company_name"):
            shipment.billto_customer = request.user.company_name
            shipment.save()

        # ✅ Create content with UNIQUE batch_id
        content_objects = []
        for index, box in enumerate(boxes_data, start=1):
            content_objects.append(
                Content(
                    shipment=shipment,
                    batch_id=f"{shipment.consignment_no}-{index}",  # 🔥 UNIQUE
                    count_of_box=box.get("count_of_box"),
                    box_weight=box.get("box_weight"),
                    box_height=box.get("box_height"),
                    box_length=box.get("box_length"),
                    box_width=box.get("box_width"),
                )
            )

        Content.objects.bulk_create(content_objects)

        # ✅ Update calculated fields
        shipment.update_calculated_fields()

        return shipment

# =========================
# TRACKING SERIALIZERS
# =========================
class ContentTrackingSerializer(serializers.ModelSerializer):
    volume = serializers.FloatField(source="volume_per_box", read_only=True)

    class Meta:
        model = Content
        fields = [
            "batch_id",
            "count_of_box",
            "box_weight",
            "box_length",
            "box_width",
            "box_height",
            "volume",
        ]


class ShipmentTrackingSerializer(serializers.ModelSerializer):
    boxes = ContentTrackingSerializer(many=True, read_only=True)

    class Meta:
        model = Shipment
        fields = [
            "consignment_no",
            "status",
            "origin",
            "destination",
            "consignor_name",
            "consignee_name",
            "vehicle_no",
            "driver_details",
            "freight",
            "total_quantity",
            "no_article",
            "actual_weight",
            "created_at",
            "estimated_delivery_date",
            "delivery_date",
            "boxes",
        ]


from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import CreateAPIView
from .models import Webhook


class WebhookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Webhook
        fields = "__all__"


class ShipmentUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Shipment
        exclude = ["consignment_no"]  # do not allow changing this
        extra_kwargs = {
            field: {"required": False}
            for field in model._meta.fields
        }


class ShipmentHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ShipmentStatusHistory
        fields = [
            "status",
            "location",
            "remark",
            "created_at"
        ]

# from .models import Notification


# class NotificationSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Notification
#         fields = [
#             'id',
#             'notification_type',
#             'title',
#             'message',
#             'reference_type',
#             'reference_id',
#             'is_read',
#             'created_at',
#         ]
#         read_only_fields = [
#             'id',
#             'notification_type',
#             'title',
#             'message',
#             'reference_type',
#             'reference_id',
#             'is_read',
#             'created_at',
#         ]