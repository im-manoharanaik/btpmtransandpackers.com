from django.urls import path
from . import views


urlpatterns = [

    # =====================================================
    # DASHBOARD
    # =====================================================

    path(
        'dashboard/',
        views.driver_dashboard,
        name='driver_dashboard'
    ),


    # =====================================================
    # ATTENDANCE
    # =====================================================

    path(
        'attendance/',
        views.driver_attendance,
        name='driver_attendance'
    ),

    path(
        'attendance/check-in/',
        views.driver_check_in,
        name='driver_check_in'
    ),

    path(
        'attendance/check-out/',
        views.driver_check_out,
        name='driver_check_out'
    ),

    path(
        'attendance/history/',
        views.driver_attendance_history,
        name='driver_attendance_history'
    ),

    path(
        "driver/leave/apply/",
        views.driver_leave_apply,
        name="driver_leave_apply",
    ),
    path(
        "driver/leave/history/",
        views.driver_leave_list,
        name="driver_leave_list",
    ),
    path(
        "admin/driver-leaves/",
        views.admin_leave_list,
        name="admin_leave_list",
    ),
    path(
        "admin/driver-leaves/<int:attendance_id>/update/",
        views.admin_leave_update,
        name="admin_leave_update",
    ),

    # =====================================================
    # SHIPMENTS
    # =====================================================

    # Search / Fetch Shipment
    path(
        'shipments/',
        views.driver_shipment_search,
        name='driver_shipment_search'
    ),

    # Shipment Details
    path(
        'shipment/<str:consignment_no>/',
        views.driver_shipment_detail,
        name='driver_shipment_detail'
    ),

    # Update Shipment to OFD
    path(
        'shipment/<str:consignment_no>/status/',
        views.driver_update_status,
        name='driver_update_status'
    ),

    # Upload POD for Selected Shipment
    path(
        'shipment/<str:consignment_no>/upload-pod/',
        views.driver_upload_pod,
        name='driver_upload_pod'
    ),

    path(
        "admin/driver-leaves/",
        views.admin_leave_list,
        name="admin_leave_list",
    ),

    path(
        "admin/driver-leaves/<int:attendance_id>/update/",
        views.admin_leave_update,
        name="admin_leave_update",
    ),


    # =====================================================
    # EXPENSES
    # =====================================================

    path(
        'expenses/',
        views.driver_expenses,
        name='driver_expenses'
    ),

    path(
        'expenses/create/',
        views.driver_expense_create,
        name='driver_expense_create'
    ),

    path(
        'expenses/history/',
        views.driver_expense_history,
        name='driver_expense_history'
    ),


    # =====================================================
    # PROFILE
    # =====================================================

    path(
        'profile/',
        views.driver_profile,
        name='driver_profile'
    ),

]