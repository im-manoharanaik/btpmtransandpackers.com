from django.urls import path
from . import views

urlpatterns = [
    path('', views.main, name='home'),
    path(
    "track-shipment/",
    views.public_track_shipment,
    name="public_track_shipment"
),
]