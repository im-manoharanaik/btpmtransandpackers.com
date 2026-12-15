from django.urls import path
from .views import (
    LoginAPI,
    ShipmentCreateAPI,
    ShipmentPODFetchAPI,
    ShipmentPODUploadAPI,
    ShipmentTrackingAPI,
    ShipmentTrackingHistoryAPI,
    ShipmentUpdateAPI,
    WebhookCreateAPI,
    WebhookListAPI
)


urlpatterns = [
    path("login/", LoginAPI.as_view()),
    path("shipment/create/", ShipmentCreateAPI.as_view()),
    path("shipment/update/<str:consignment_no>/", ShipmentUpdateAPI.as_view()),
    path("shipment/track/<str:consignment_no>/", ShipmentTrackingAPI.as_view()),
    path("shipment/history/<str:consignment_no>/", ShipmentTrackingHistoryAPI.as_view()),
    path("shipment/pod/upload/<str:consignment_no>/", ShipmentPODUploadAPI.as_view()),
    path("shipment/pod/<str:consignment_no>/", ShipmentPODFetchAPI.as_view()),

    # Webhooks
    path("webhook/create/", WebhookCreateAPI.as_view()),
    path("webhook/list/", WebhookListAPI.as_view()),

   
]