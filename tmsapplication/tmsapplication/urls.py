"""
URL configuration for saarige project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from main import views
# from driverApp import views as driver_views
from tmsapplication import settings
from django.conf.urls.static import static
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework import permissions
from main import views 


schema_view = get_schema_view(
    openapi.Info(
        title="TMS API",
        default_version='v1',
        description="Transport Management System APIs",
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    path("driver/", include("driverApp.urls")),
    path('', include('website.urls')),

    # Swagger URLs
    path('api/', schema_view.with_ui('swagger', cache_timeout=0), name='swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='redoc'),


    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('register/', views.register_user, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('api/dashboard/<str:data_type>/', views.dashboard_data_api, name='dashboard_api'),

    
    # Shipment URLs
    path('shipment/create/', views.shipment_create, name='shipment_create'),
    path('search-consignment/', views.search_consignment, name='search_consignment'),
    path('update_content/<str:consignment_no>/', views.update_content, name='update_content'),
    path('shipments/', views.shipment_list, name='shipment_list'),
    path('shipment/<int:pk>/', views.shipment_detail, name='shipment_detail'),
    path('shipment/<int:pk>/update/', views.shipment_update, name='shipment_update'),
    path('shipment/bulk-upload/', views.shipment_bulk_upload, name='shipment_bulk_upload'),
    path('shipment/bulk-labels/', views.download_labels, name='download_labels'),
    path('shipments/report/download/', views.download_shipment_report, name='shipment_report_download'),
    
    path(
        "ofd-scan/",
        views.outfordelivery_scan,
        name="outfordelivery_scan",
    ),


    # Manifest URLs
    path('manifest/create/', views.create_manifest, name='create_manifest'),
    path('manifests/', views.manifest_list, name='manifest_list'),
    path('manifest/<int:pk>/', views.manifest_detail, name='manifest_detail'),
    path('manifest/<int:pk>/pdf/', views.manifest_pdf, name='manifest_pdf'),
    path('manifests/print/', views.print_manifest_list, name='print_manifest_list'),
    path('manifests/<int:pk>/update/', views.manifest_update, name='manifest_update'),
    path('manifests/report/download/', views.manifest_report_download, name='manifest_report_download'),

    # Label, Notes, POD
    path('print_label/', views.print_label, name='print_label'),
    path('consignment-note/', views.consignment_note, name='consignment_note'),
    path('shipment/consignment-note/', views.generate_consignment_notes, name='download_consignment_note'),

    # POD Upload
    path('pod-upload/', views.pod_upload_search, name='pod_upload_search'),
    path('pod-upload/<int:pk>/', views.pod_upload, name='pod_upload'),

    # Tracking
    path('consignment_tracking/', views.consignment_tracking, name='tracking'),
    path('track/bulk/', views.bulk_tracking, name='bulk_tracking'),
    path('public_tracking/', views.public_tracking_status, name='public_tracking'),
    path('public_tracking_status/', views.public_tracking_status, name='public_tracking_status'),
    path('add/', views.user_add, name='user_add'),
    path('manage/', views.user_manage, name='user_manage'),
    
    path('manage/', views.branch_manage, name='branch_manage'),
    
    path('manage/', views.fleet_manage, name='fleet_manage'),
    path("vendors/create/", views.create_vendor, name="vendor-create"),

    path("trips/", views.trip_list, name="trip-list"),
    path("trips/create/", views.create_trip, name="trip-create"),
    path("trips/", views.trip_list, name="trip-list"),
    path("trips/<int:pk>/status/", views.update_trip_status, name="trip-status-update"),
    path("trips/<int:pk>/", views.trip_detail, name="trip-detail"),
    path("trips/<int:pk>/edit/", views.trip_update, name="trip-update"),

    path('trips/', views.trip_list, name='trip-list'),
    path('trips/report/download/', views.trip_report_download, name='trip_report_download'),
    path('trips/<int:pk>/', views.trip_detail, name='trip-detail'),
    path('trips/<int:pk>/update/', views.trip_update, name='trip-update'),
    path('trips/<int:pk>/status-update/', views.trip_status_update, name='trip-status-update'),

    path('shipment/consignment-note/', views.generate_consignment_notes, name='download_consignment_note'),
    path('qrcode/<str:consignment_no>/', views.generate_qr_code_url, name='generate_qr_code'),
    path('barcode/<str:consignment_no>/', views.generate_qr_code_url, name='generate_barcode'),
    path('api/customer-autocomplete/', views.customer_autocomplete, name='customer_autocomplete'),
    path('api/customer-details/', views.get_customer_details, name='customer_details'),
    path('shipments/bulk-update/', views.bulk_update_shipments, name='bulk_update_shipments'),
    path('customer/dashboard/', views.customer_dashboard, name='customer_dashboard'),

    # =====================================================
    # ADMIN - DRIVER OPERATIONS
    # =====================================================

    path(
        'driver-attendance/',
        views.driver_attendance_admin,
        name='driver_attendance_admin'
    ),

    path(
        'driver-expenses/',
        views.driver_expenses_admin,
        name='driver_expenses_admin'
    ),

    path(
    'driver-expenses/<str:expense_id>/approve/',
    views.driver_expense_approve,
    name='driver_expense_approve'
    ),

    path(
        'driver-expenses/<str:expense_id>/reject/',
        views.driver_expense_reject,
        name='driver_expense_reject'
    ),

    path(
        'driver-expenses/<str:expense_id>/paid/',
        views.driver_expense_paid,
        name='driver_expense_paid'
    ),

    path(
        'attendance/report/download/',
        views.attendance_report_download,
        name='attendance_report_download'
    ),

    path(
        'expenses/report/download/',
        views.expenses_report_download,
        name='expenses_report_download'
    ),

    # =====================================================
    # HR OPERATIONS - EMPLOYEES & SALARY
    # =====================================================

    # Employee Database

    path(
        'employees/',
        views.employee_list,
        name='employee_list'
    ),

    path(
        'employees/add/',
        views.employee_add,
        name='employee_add'
    ),

    path(
        'employees/<int:pk>/edit/',
        views.employee_edit,
        name='employee_edit'
    ),

    path(
        'employees/<int:pk>/',
        views.employee_detail,
        name='employee_detail'
    ),


    # Salary Posting

    path(
        'salaries/',
        views.salary_list,
        name='salary_list'
    ),


    path(
        'salaries/<int:pk>/',
        views.salary_detail,
        name='salary_detail'
    ),

    # Salary Slip

    path(
        'salaries/<int:pk>/slip/',
        views.salary_slip,
        name='salary_slip'
    ),


    path(
        'salaries/report/download/',
        views.salary_report_download,
        name='salary_report_download'
    ),

    # Notifications
    path(
        'notifications/',
        views.notification_list,
        name='notifications'
    ),

    path(
        'notifications/<int:pk>/read/',
        views.notification_mark_read,
        name='notification_mark_read'
    ),

    path(
        'notifications/read-all/',
        views.notification_mark_all_read,
        name='notification_mark_all_read'
    ),




    # ============================================================
    # REIMBURSEMENT URLS
    # ============================================================

    path(
        'reimbursements/',
        views.reimbursement_list,
        name='reimbursement_list'
    ),

    path(
        'reimbursements/create/',
        views.reimbursement_create,
        name='reimbursement_create'
    ),

    path(
        'reimbursements/<str:request_id>/update/',
        views.reimbursement_update,
        name='reimbursement_update'
    ),

    path(
        'reimbursements/<str:request_id>/approve/',
        views.reimbursement_approve,
        name='reimbursement_approve'
    ),

    path(
        'reimbursements/<str:request_id>/reject/',
        views.reimbursement_reject,
        name='reimbursement_reject'
    ),

    path(
        'reimbursements/<str:request_id>/',
        views.reimbursement_detail,
        name='reimbursement_detail'
    ),

    # ============================================================
    # VENDOR PAYMENT
    # ============================================================

    path(
        'vendor-payments/',
        views.vendor_payment_list,
        name='vendor_payment_list'
    ),


    # ============================================
    # Vendor Payment
    # ============================================

    path(
        'vendor-payments/',
        views.vendor_payment_list,
        name='vendor_payment_list'
    ),

    # IMPORTANT:
    # Keep static URLs BEFORE <str:payment_id>/
    path(
        'vendor-payments/export-excel/',
        views.vendor_payment_export_csv,
        name='vendor_payment_export_excel'
    ),

    path(
        'vendor-payments/<str:payment_id>/pay/',
        views.vendor_payment_create,
        name='vendor_payment_create'
    ),

    path(
        'vendor-payments/<str:payment_id>/',
        views.vendor_payment_detail,
        name='vendor_payment_detail'
    ),

    path(
        'salary-posting/',
        views.salary_posting,
        name='salary_posting'
    ),

    path(
        'salary-payment/<str:payment_id>/',
        views.salary_payment_detail,
        name='salary_payment_detail'
    ),


    # ========================================================
    # FLEET MASTER
    # ========================================================

    path(
        '',
        views.fleet_list,
        name='fleet_list'
    ),

    path(
        'add/',
        views.add_fleet,
        name='add_fleet'
    ),

    path(
        '<int:pk>/update/',
        views.update_fleet,
        name='update_fleet'
    ),


    # ========================================================
    # FLEET KILOMETER
    # ========================================================

    path(
        'kilometer-entry/',
        views.fleet_kilometer_entry,
        name='fleet_kilometer_entry'
    ),

    path(
        'kilometer-entry/check-in/',
        views.fleet_check_in,
        name='fleet_check_in'
    ),

    path(
        'kilometer-entry/<int:pk>/check-out/',
        views.fleet_check_out,
        name='fleet_check_out'
    ),
    path(
    'kilometer-report/',
    views.fleet_kilometer_report,
    name='fleet_kilometer_report'
    ),

    # Fleet Kilometer Report Excel Download
    path(
        'kilometer-report/export/',
        views.fleet_kilometer_report_export,
        name='fleet_kilometer_report_export'
    ),



    
]
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

