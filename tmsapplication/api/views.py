from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.db import transaction
from django.contrib.auth import authenticate

from drf_yasg.utils import swagger_auto_schema
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (
    ShipmentCreateSerializer,
    ShipmentHistorySerializer,
    ShipmentTrackingSerializer,
    ShipmentUpdateSerializer,
    WebhookSerializer
)
from main.models import Shipment
from api.models import Webhook
from .webhooks import send_webhook_event

from rest_framework import serializers


# =========================
# LOGIN API
# =========================
class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()


class LoginAPI(APIView):
    permission_classes = []

    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        username = request.data.get("username", "").strip()
        password = request.data.get("password", "").strip()

        if not username or not password:
            return Response({
                "status": False,
                "message": "Username and password required"
            }, status=400)

        user = authenticate(request, username=username, password=password)

        if user:
            refresh = RefreshToken.for_user(user)

            return Response({
                "status": True,
                "message": "Login successful",
                "data": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                    "username": user.username,
                    "role": user.role
                }
            })

        return Response({
            "status": False,
            "message": "Invalid credentials"
        }, status=401)


# =========================
# CREATE SHIPMENT API
# =========================
class ShipmentCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=ShipmentCreateSerializer,
        operation_description="Create a new shipment with content boxes"
    )
    @transaction.atomic
    def post(self, request):
        serializer = ShipmentCreateSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():
            shipment = serializer.save()

            # ✅ Webhook Trigger (safe)
            try:
                send_webhook_event(
                    "shipment_created",
                    {
                        "consignment_no": shipment.consignment_no,
                        "status": shipment.status
                    }
                )
            except Exception as e:
                print("Webhook failed:", str(e))

            return Response({
                "status": True,
                "message": "Shipment created successfully",
                "data": {
                    "id": shipment.id,
                    "consignment_no": shipment.consignment_no
                }
            }, status=status.HTTP_201_CREATED)

        return Response({
            "status": False,
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


# =========================
# UPDATE SHIPMENT API
# =========================
class ShipmentUpdateAPI(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=ShipmentUpdateSerializer,
        operation_description="Update shipment using consignment number"
    )
    def patch(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment:
            return Response({
                "status": False,
                "message": "Shipment not found"
            }, status=404)

        old_status = shipment.status

        serializer = ShipmentUpdateSerializer(
            shipment,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            shipment = serializer.save()

            # ✅ Trigger webhook only if status changed
            if old_status != shipment.status:
                try:
                    send_webhook_event(
                        "shipment_status_updated",
                        {
                            "consignment_no": shipment.consignment_no,
                            "status": shipment.status
                        }
                    )
                except Exception as e:
                    print("Webhook failed:", str(e))

            return Response({
                "status": True,
                "message": "Shipment updated successfully",
                "data": {
                    "consignment_no": shipment.consignment_no,
                    "status": shipment.status
                }
            })

        return Response({
            "status": False,
            "errors": serializer.errors
        }, status=400)

# =========================
# TRACKING API
# =========================
class ShipmentTrackingAPI(APIView):
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        operation_description="Track shipment using consignment number"
    )
    def get(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment:
            return Response({
                "status": False,
                "message": "Shipment not found"
            }, status=404)

        serializer = ShipmentTrackingSerializer(shipment)

        return Response({
            "status": True,
            "message": "Shipment details fetched",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


# =========================
# WEBHOOK CREATE API
# =========================
class WebhookCreateAPI(APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(request_body=WebhookSerializer)
    def post(self, request):
        serializer = WebhookSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()

            return Response({
                "status": True,
                "message": "Webhook created successfully",
                "data": serializer.data
            }, status=201)

        return Response({
            "status": False,
            "errors": serializer.errors
        }, status=400)


# =========================
# WEBHOOK LIST API (BONUS)
# =========================
class WebhookListAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        webhooks = Webhook.objects.all()
        serializer = WebhookSerializer(webhooks, many=True)

        return Response({
            "status": True,
            "data": serializer.data
        })

# =========================
# POD UPLOAD
# =========================
class ShipmentPODUploadAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment:
            return Response({
                "status": False,
                "message": "Shipment not found"
            }, status=404)

        pod_file = request.FILES.get("pod_file")

        if not pod_file:
            return Response({
                "status": False,
                "message": "POD file is required"
            }, status=400)

        # ✅ Save POD
        shipment.pod_scan = pod_file
        shipment.status = "Delivered"
        shipment.delivery_date = shipment.delivery_date or timezone.now().date()
        shipment.save()

        # ✅ Build URL
        pod_url = request.build_absolute_uri(shipment.pod_scan.url)

        # ✅ Webhook trigger
        try:
            send_webhook_event(
                "shipment_delivered",
                {
                    "consignment_no": shipment.consignment_no,
                    "status": shipment.status,
                    "pod_url": pod_url
                }
            )
        except Exception as e:
            print("Webhook failed:", str(e))

        return Response({
            "status": True,
            "message": "POD uploaded successfully",
            "data": {
                "consignment_no": shipment.consignment_no,
                "pod_url": pod_url
            }
        })
    
# =========================
# POD FATCH
# =========================
class ShipmentPODFetchAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment or not shipment.pod_scan:
            return Response({
                "status": False,
                "message": "POD not available"
            }, status=404)

        pod_url = request.build_absolute_uri(shipment.pod_scan.url)

        return Response({
            "status": True,
            "data": {
                "consignment_no": shipment.consignment_no,
                "pod_url": pod_url
            }
        })
    permission_classes = [IsAuthenticated]

    def post(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment:
            return Response({
                "status": False,
                "message": "Shipment not found"
            }, status=404)

        pod_file = request.FILES.get("pod_file")

        if not pod_file:
            return Response({
                "status": False,
                "message": "POD file is required"
            }, status=400)

        # ✅ Save POD
        shipment.pod_scan = pod_file
        shipment.status = "Delivered"
        shipment.delivery_date = shipment.delivery_date or timezone.now().date()
        shipment.save()

        # ✅ Build URL
        pod_url = request.build_absolute_uri(shipment.pod_scan.url)

        # ✅ Webhook trigger
        try:
            send_webhook_event(
                "shipment_delivered",
                {
                    "consignment_no": shipment.consignment_no,
                    "status": shipment.status,
                    "pod_url": pod_url
                }
            )
        except Exception as e:
            print("Webhook failed:", str(e))

        return Response({
            "status": True,
            "message": "POD uploaded successfully",
            "data": {
                "consignment_no": shipment.consignment_no,
                "pod_url": pod_url
            }
        })
    
class ShipmentTrackingHistoryAPI(APIView):
    permission_classes = [AllowAny]

    def get(self, request, consignment_no):
        shipment = Shipment.objects.filter(
            consignment_no=consignment_no
        ).first()

        if not shipment:
            return Response({
                "status": False,
                "message": "Shipment not found"
            }, status=404)

        history = shipment.status_history.all().order_by("-created_at")

        serializer = ShipmentHistorySerializer(history, many=True)

        return Response({
            "status": True,
            "consignment_no": shipment.consignment_no,
            "current_status": shipment.status,
            "timeline": serializer.data
        })

    permission_classes = [IsAuthenticated]

    def post(self, request):
        Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).update(is_read=True)

        return Response({
            'message': 'All notifications marked as read.'
        })