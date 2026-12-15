from django.contrib.auth.decorators import login_required
from django.db.models.aggregates import Count
from django.shortcuts import render, redirect
from django.contrib import messages
from django.db.models import Q,Count
from django.utils import timezone

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST


from main.models import Fleet, FleetKilometerEntry, Shipment
from .models import DriverAttendance

from main.forms import PODUploadForm

# ============================================================
# DRIVER ACCESS CHECK
# ============================================================

def is_driver(user):
    """
    Check whether the logged-in user is a Driver.
    """

    return (
        user.is_authenticated
        and user.role == 'Driver'
        and user.user_status == 'Active'
    )


# ============================================================
# DRIVER DASHBOARD
# ============================================================

@login_required
def driver_dashboard(request):

    # --------------------------------------------------------
    # DRIVER ACCESS
    # --------------------------------------------------------

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access the Driver Portal.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # TODAY
    # --------------------------------------------------------

    today = timezone.localdate()


    # --------------------------------------------------------
    # DRIVER'S ASSIGNED VEHICLE
    # --------------------------------------------------------

    driver_fleet = Fleet.objects.filter(
        driver=request.user,
        status='Active'
    ).select_related(
        'driver',
        'branch'
    ).first()


    # --------------------------------------------------------
    # TODAY'S KM ENTRY
    # --------------------------------------------------------

    today_km_entry = None

    if driver_fleet:

        today_km_entry = FleetKilometerEntry.objects.filter(
            fleet=driver_fleet,
            check_in_time__date=today
        ).order_by(
            '-check_in_time'
        ).first()


    # --------------------------------------------------------
    # ALL SHIPMENTS
    # --------------------------------------------------------

    shipments = Shipment.objects.all()


    # --------------------------------------------------------
    # TODAY'S SHIPMENTS
    # --------------------------------------------------------

    today_shipments = shipments.filter(
        date=today
    ).count()


    # --------------------------------------------------------
    # PENDING POD
    # --------------------------------------------------------

    pending_pod = shipments.filter(
        status__in=[
            'Delivered',
            'Partial Delivered'
        ],
        pod_scan__isnull=True
    ).count()


    # --------------------------------------------------------
    # RECENT SHIPMENTS
    # --------------------------------------------------------

    recent_shipments = shipments.order_by(
        '-date',
        '-id'
    )[:10]


    # --------------------------------------------------------
    # ATTENDANCE
    # --------------------------------------------------------

    attendance_status = "Not Marked"


    # --------------------------------------------------------
    # EXPENSES
    # --------------------------------------------------------

    pending_expenses = 0


    # --------------------------------------------------------
    # TOTAL SHIPMENTS
    # --------------------------------------------------------

    total_shipments = shipments.count()


    # --------------------------------------------------------
    # IN TRANSIT
    # --------------------------------------------------------

    in_transit = shipments.filter(
        status='In Transit'
    ).count()


    # --------------------------------------------------------
    # DELIVERED
    # --------------------------------------------------------

    delivered_shipments = shipments.filter(
        status='Delivered'
    ).count()


    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    context = {

        'today': today,

        'total_shipments': total_shipments,

        'today_shipments': today_shipments,

        'pending_pod': pending_pod,

        'pending_expenses': pending_expenses,

        'attendance_status': attendance_status,

        'in_transit': in_transit,

        'delivered_shipments': delivered_shipments,

        'recent_shipments': recent_shipments,

        # Fleet / KM
        'driver_fleet': driver_fleet,

        'today_km_entry': today_km_entry,

    }

    return render(
        request,
        'driver/dashboard.html',
        context
    )


# ============================================================
# ATTENDANCE
# ============================================================

@login_required
def driver_attendance(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access this page.'
        )

        return redirect('login')

    today = timezone.localdate()

    # Get today's attendance
    attendance = DriverAttendance.objects.filter(
        driver=request.user,
        attendance_date=today
    ).first()

    # Get recent attendance history
    recent_attendance = DriverAttendance.objects.filter(
        driver=request.user
    ).order_by(
        '-attendance_date',
        '-check_in'
    )[:10]

    context = {
        'today': today,
        'attendance': attendance,
        'recent_attendance': recent_attendance,
    }

    return render(
        request,
        'driver/attendance.html',
        context
    )


# ============================================================
# ATTENDANCE CHECK-IN
# ============================================================

@login_required
def driver_check_in(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to perform this action.'
        )

        return redirect('login')

    if request.method != 'POST':

        return redirect('driver_attendance')

    today = timezone.localdate()

    # --------------------------------------------------------
    # CHECK EXISTING ATTENDANCE
    # --------------------------------------------------------

    attendance = DriverAttendance.objects.filter(
        driver=request.user,
        attendance_date=today
    ).first()

    if attendance:

        if attendance.check_in:

            messages.warning(
                request,
                'You have already checked in today.'
            )

        else:

            messages.warning(
                request,
                'Attendance already exists for today.'
            )

        return redirect('driver_attendance')


    # --------------------------------------------------------
    # GET GPS LOCATION
    # --------------------------------------------------------

    latitude = request.POST.get(
        'latitude',
        ''
    ).strip()

    longitude = request.POST.get(
        'longitude',
        ''
    ).strip()


    # --------------------------------------------------------
    # GET SELFIE
    # --------------------------------------------------------

    selfie = request.FILES.get(
        'selfie'
    )


    # --------------------------------------------------------
    # CREATE ATTENDANCE
    # --------------------------------------------------------

    attendance = DriverAttendance.objects.create(

        driver=request.user,

        attendance_date=today,

        check_in=timezone.now(),

        checkin_latitude=latitude
        if latitude else None,

        checkin_longitude=longitude
        if longitude else None,

        selfie=selfie
        if selfie else None,

        status='Present',

        remark=request.POST.get(
            'remark',
            ''
        ).strip()
    )


    messages.success(
        request,
        'Attendance marked successfully.'
    )


    return redirect(
        'driver_attendance'
    )


# ============================================================
# ATTENDANCE CHECK-OUT
# ============================================================

@login_required
def driver_check_out(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to perform this action.'
        )

        return redirect('login')

    if request.method != 'POST':

        return redirect('driver_attendance')

    today = timezone.localdate()


    # --------------------------------------------------------
    # FIND TODAY'S ATTENDANCE
    # --------------------------------------------------------

    attendance = DriverAttendance.objects.filter(
        driver=request.user,
        attendance_date=today
    ).first()


    # --------------------------------------------------------
    # NO CHECK-IN
    # --------------------------------------------------------

    if not attendance:

        messages.error(
            request,
            'You have not checked in today.'
        )

        return redirect(
            'driver_attendance'
        )


    # --------------------------------------------------------
    # CHECK-IN VALIDATION
    # --------------------------------------------------------

    if not attendance.check_in:

        messages.error(
            request,
            'Please check in before checking out.'
        )

        return redirect(
            'driver_attendance'
        )


    # --------------------------------------------------------
    # ALREADY CHECKED OUT
    # --------------------------------------------------------

    if attendance.check_out:

        messages.warning(
            request,
            'You have already checked out today.'
        )

        return redirect(
            'driver_attendance'
        )


    # --------------------------------------------------------
    # GET CHECKOUT GPS
    # --------------------------------------------------------

    latitude = request.POST.get(
        'latitude',
        ''
    ).strip()

    longitude = request.POST.get(
        'longitude',
        ''
    ).strip()


    # --------------------------------------------------------
    # SAVE CHECKOUT
    # --------------------------------------------------------

    attendance.check_out = timezone.now()


    if latitude:

        attendance.checkout_latitude = latitude


    if longitude:

        attendance.checkout_longitude = longitude


    # --------------------------------------------------------
    # CHECKOUT REMARK
    # --------------------------------------------------------

    remark = request.POST.get(
        'remark',
        ''
    ).strip()

    if remark:

        attendance.remark = remark


    attendance.save()


    messages.success(
        request,
        'Check-out completed successfully.'
    )


    return redirect(
        'driver_attendance'
    )


# ============================================================
# DRIVER: APPLY FOR LEAVE
# ============================================================

@login_required
def driver_leave_apply(request):
    if not is_driver(request.user):
        messages.error(request, "Only active drivers can apply for leave.")
        return redirect("login")

    if request.method == "POST":
        start_text = request.POST.get("start_date", "").strip()
        end_text = request.POST.get("end_date", "").strip()
        reason = request.POST.get("reason", "").strip()

        if not start_text or not end_text or not reason:
            messages.error(request, "Please complete all required fields.")
            return redirect("driver_leave_apply")

        try:
            start_date = datetime.strptime(start_text, "%Y-%m-%d").date()
            end_date = datetime.strptime(end_text, "%Y-%m-%d").date()
        except ValueError:
            messages.error(request, "Please select valid dates.")
            return redirect("driver_leave_apply")

        if start_date < timezone.localdate():
            messages.error(request, "Leave cannot start in the past.")
            return redirect("driver_leave_apply")

        if end_date < start_date:
            messages.error(request, "End date cannot be before start date.")
            return redirect("driver_leave_apply")

        # Keep the application within a reasonable range.
        if (end_date - start_date).days > 30:
            messages.error(request, "A leave application cannot exceed 31 days.")
            return redirect("driver_leave_apply")

        try:
            with transaction.atomic():
                current_date = start_date

                while current_date <= end_date:
                    attendance, created = (
                        DriverAttendance.objects.select_for_update()
                        .get_or_create(
                            driver=request.user,
                            attendance_date=current_date,
                            defaults={
                                "status": "Absent",
                                "leave_approval_status": "Pending",
                                "leave_reason": reason,
                            },
                        )
                    )

                    if not created:
                        if attendance.check_in or attendance.check_out:
                            raise ValueError(
                                f"Attendance is already recorded for "
                                f"{current_date.strftime('%d-%m-%Y')}."
                            )

                        if attendance.status == "Leave" and (
                            attendance.leave_approval_status == "Approved"
                        ):
                            raise ValueError(
                                f"Leave is already approved for {current_date}."
                            )

                        if attendance.leave_approval_status == "Pending":
                            raise ValueError(
                                f"A leave request is already pending for "
                                f"{current_date}."
                            )

                        attendance.leave_approval_status = "Pending"
                        attendance.leave_reason = reason
                        attendance.leave_admin_remark = ""
                        attendance.leave_reviewed_by = None
                        attendance.leave_reviewed_at = None
                        attendance.save(
                            update_fields=[
                                "leave_approval_status",
                                "leave_reason",
                                "leave_admin_remark",
                                "leave_reviewed_by",
                                "leave_reviewed_at",
                            ]
                        )

                    current_date += timedelta(days=1)

        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("driver_leave_apply")

        messages.success(
            request,
            "Your leave application has been submitted for admin approval."
        )
        return redirect("driver_leave_list")

    return render(request, "driver/leave_apply.html")


# ============================================================
# DRIVER: LEAVE HISTORY
# ============================================================

@login_required
def driver_leave_list(request):
    if not is_driver(request.user):
        messages.error(request, "You are not authorized to access this page.")
        return redirect("login")

    leaves = DriverAttendance.objects.filter(
        driver=request.user,
        leave_approval_status__in=["Pending", "Approved", "Rejected"],
    ).order_by("-attendance_date")

    return render(
        request,
        "driver/leave_list.html",
        {"leaves": leaves},
    )


# ============================================================
# ADMIN: VIEW LEAVE APPLICATIONS
# ============================================================

def is_leave_admin(user):
    return (
        user.is_authenticated
        and (
            user.is_superuser
            or user.is_staff
            or getattr(user, "role", None) == "Admin"
        )
    )


@login_required
def admin_leave_list(request):
    user = request.user

    # Admin authorization
    if not (
        user.is_superuser
        or user.is_staff
        or getattr(user, "role", "") in ["Admin", "Supervisor", "HR"]
    ):
        messages.error(request, "You are not authorized to view leave requests.")
        return redirect("login")

    # All saved leave records
    queryset = DriverAttendance.objects.filter(
        leave_reason__isnull=False
    ).exclude(
        leave_reason__exact=""
    ).select_related(
        "driver"
    ).order_by(
        "-attendance_date", "-id"
    )

    # Search filters
    employee_search = request.GET.get("employee", "").strip()
    selected_status = request.GET.get("status", "").strip()
    from_date = request.GET.get("from_date", "").strip()
    to_date = request.GET.get("to_date", "").strip()

    if employee_search:
        queryset = queryset.filter(
            Q(driver__username__icontains=employee_search)
            | Q(driver__first_name__icontains=employee_search)
            | Q(driver__last_name__icontains=employee_search)
        )

    if selected_status in ["Pending", "Approved", "Rejected"]:
        queryset = queryset.filter(
            leave_approval_status=selected_status
        )

    if from_date:
        queryset = queryset.filter(attendance_date__gte=from_date)

    if to_date:
        queryset = queryset.filter(attendance_date__lte=to_date)

    # Counts for the selected records
    leaves = queryset

    context = {
        "leaves": leaves,
        "selected_status": selected_status,
        "employee_search": employee_search,
        "from_date": from_date,
        "to_date": to_date,
        "total_count": leaves.count(),
        "pending_count": leaves.filter(
            leave_approval_status="Pending"
        ).count(),
        "approved_count": leaves.filter(
            leave_approval_status="Approved"
        ).count(),
        "rejected_count": leaves.filter(
            leave_approval_status="Rejected"
        ).count(),
    }

    return render(
        request,
        "driver/admin_leave_list.html",
        context
    )

# ============================================================
# ADMIN: APPROVE OR REJECT LEAVE
# ============================================================


from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import DriverAttendance


@login_required
def admin_leave_update(request, attendance_id):
    user = request.user

    # Admin authorization
    if not (
        user.is_superuser
        or user.is_staff
        or getattr(user, "role", "") in ["Admin", "Supervisor", "HR"]
    ):
        messages.error(request, "You are not authorized to review leave requests.")
        return redirect("login")

    leave = get_object_or_404(
        DriverAttendance,
        id=attendance_id,
        leave_reason__isnull=False,
    )

    if request.method == "POST":
        action = request.POST.get("action", "").strip()
        remark = request.POST.get("admin_remark", "").strip()

        if action not in ["Approved", "Rejected"]:
            messages.error(request, "Invalid leave approval action.")
            return redirect("admin_leave_update", attendance_id=leave.id)

        if action == "Rejected" and not remark:
            messages.error(request, "Please enter a remark when rejecting a leave request.")
            return redirect("admin_leave_update", attendance_id=leave.id)

        leave.leave_approval_status = action
        leave.leave_admin_remark = remark
        leave.leave_reviewed_by = user
        leave.leave_reviewed_at = timezone.now()

        if action == "Approved":
            leave.status = "Leave"

        leave.save()

        messages.success(
            request,
            f"Leave request for {leave.driver.username} "
            f"on {leave.attendance_date:%d %b %Y} was {action.lower()}."
        )

        return redirect("admin_leave_list")

    return render(
        request,
        "driver/admin_leave_update.html",
        {"leave": leave},
    )


# ============================================================
# ATTENDANCE HISTORY
# ============================================================

@login_required
def driver_attendance_history(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access this page.'
        )

        return redirect('login')


    attendance_records = DriverAttendance.objects.filter(
        driver=request.user
    ).order_by(
        '-attendance_date',
        '-check_in'
    )


    context = {
        'attendance_records': attendance_records,
    }


    return render(
        request,
        'driver/attendance_history.html',
        context
    )

# ============================================================
# SHIPMENT SEARCH
# ============================================================

@login_required
def driver_shipment_search(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access shipments.'
        )

        return redirect('login')


    shipments = Shipment.objects.all().order_by(
        '-date',
        '-id'
    )


    # --------------------------------------------------------
    # SEARCH
    # --------------------------------------------------------

    search = request.GET.get(
        'search',
        ''
    ).strip()


    if search:

        shipments = shipments.filter(

            Q(
                consignment_no__icontains=search
            )

            |

            Q(
                origin__icontains=search
            )

            |

            Q(
                destination__icontains=search
            )

            |

            Q(
                vehicle_no__icontains=search
            )

            |

            Q(
                consignee_name__icontains=search
            )

            |

            Q(
                consignor_name__icontains=search
            )

        )


    context = {

        'shipments': shipments,

        'search': search,

    }


    return render(
        request,
        'driver/shipment_search.html',
        context
    )


# ============================================================
# SHIPMENT DETAIL
# ============================================================

@login_required
def driver_shipment_detail(
    request,
    consignment_no
):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access shipments.'
        )

        return redirect('login')


    try:

        shipment = Shipment.objects.get(
            consignment_no=consignment_no
        )

    except Shipment.DoesNotExist:

        messages.error(
            request,
            'Shipment not found.'
        )

        return redirect(
            'driver_shipment_search'
        )


    context = {

        'shipment': shipment,

    }


    return render(
        request,
        'driver/shipment_detail.html',
        context
    )


# ============================================================
# DRIVER UPDATE SHIPMENT STATUS
# ============================================================

@login_required
def driver_update_status(request, consignment_no):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to update shipment status.'
        )

        return redirect('login')


    if request.method != 'POST':

        return redirect(
            'driver_shipment_detail',
            consignment_no=consignment_no
        )


    try:

        shipment = Shipment.objects.get(
            consignment_no=consignment_no
        )

    except Shipment.DoesNotExist:

        messages.error(
            request,
            f'Shipment {consignment_no} was not found.'
        )

        return redirect(
            'driver_shipment_search'
        )


    # Get status from button
    new_status = request.POST.get('status')


    # --------------------------------------------------------
    # DRIVER OFD UPDATE
    # --------------------------------------------------------

    if new_status == 'Out For Delivery':

        shipment.status = 'Out For Delivery'

        shipment.save(
            update_fields=['status', 'updated_at']
        )

        messages.success(
            request,
            f'Shipment {shipment.consignment_no} '
            f'is now Out For Delivery.'
        )

    else:

        messages.error(
            request,
            'Invalid shipment status.'
        )


    return redirect(
        'driver_shipment_detail',
        consignment_no=shipment.consignment_no
    )


# ============================================================
# DRIVER UPLOAD POD
# ============================================================

@login_required
def driver_upload_pod(request, consignment_no):

    # --------------------------------------------------------
    # DRIVER AUTHORIZATION
    # --------------------------------------------------------

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to upload POD.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # GET SHIPMENT
    # --------------------------------------------------------

    try:

        shipment = Shipment.objects.get(
            consignment_no=consignment_no
        )

    except Shipment.DoesNotExist:

        messages.error(
            request,
            f'Shipment {consignment_no} was not found.'
        )

        return redirect(
            'driver_shipment_search'
        )


    # ========================================================
    # POST
    # ========================================================

    if request.method == 'POST':

        form = PODUploadForm(
            request.POST,
            request.FILES,
            instance=shipment
        )


        # ----------------------------------------------------
        # VALIDATE FORM
        # ----------------------------------------------------

        if form.is_valid():

            action = request.POST.get(
                'action'
            )


            # =================================================
            # FULL DELIVERY
            # =================================================

            if action == 'full':

                shipment.status = 'Delivered'

                form.save()

                messages.success(
                    request,
                    'POD uploaded and shipment marked as Delivered.'
                )


            # =================================================
            # PARTIAL DELIVERY
            # =================================================

            elif action == 'partial':

                shipment.status = 'Partial Delivered'

                form.save()

                messages.info(
                    request,
                    'Shipment marked as Partially Delivered.'
                )


            # ------------------------------------------------
            # SAVE SHIPMENT
            # ------------------------------------------------

            shipment.save()


            # ------------------------------------------------
            # RETURN TO DRIVER SHIPMENT DETAILS
            # ------------------------------------------------

            return redirect(
                'driver_shipment_detail',
                consignment_no=shipment.consignment_no
            )


    # ========================================================
    # GET
    # ========================================================

    else:

        form = PODUploadForm(
            instance=shipment
        )


    # ========================================================
    # RENDER
    # ========================================================

    return render(
        request,
        'driver/upload_pod.html',
        {
            'form': form,
            'shipment': shipment,
        }
    )

# ============================================================
# DRIVER EXPENSES
# ============================================================

@login_required
def driver_expenses(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access expenses.'
        )

        return redirect('login')

    from .models import DriverExpense

    expenses = DriverExpense.objects.filter(
        driver=request.user
    ).order_by(
        '-expense_date',
        '-created_at'
    )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    total_claimed = sum(
        expense.amount
        for expense in expenses
    )

    pending_amount = sum(
        expense.amount
        for expense in expenses
        if expense.status == 'Pending'
    )

    approved_amount = sum(
        expense.amount
        for expense in expenses
        if expense.status == 'Approved'
    )

    rejected_amount = sum(
        expense.amount
        for expense in expenses
        if expense.status == 'Rejected'
    )

    context = {
        'expenses': expenses,
        'total_claimed': total_claimed,
        'pending_amount': pending_amount,
        'approved_amount': approved_amount,
        'rejected_amount': rejected_amount,
    }

    return render(
        request,
        'driver/expenses.html',
        context
    )


# ============================================================
# CREATE EXPENSE CLAIM
# ============================================================

@login_required
def driver_expense_create(request):

    # =========================================================
    # DRIVER AUTHORIZATION
    # =========================================================

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to submit expenses.'
        )

        return redirect('login')


    # =========================================================
    # IMPORT MODEL
    # =========================================================

    from .models import DriverExpense


    # =========================================================
    # GET REQUEST
    # =========================================================

    if request.method == 'GET':

        # -----------------------------------------------------
        # SHOW ALL SHIPMENTS
        # Driver can link expense to any shipment
        # -----------------------------------------------------

        shipments = Shipment.objects.all().order_by(
            '-date',
            '-id'
        )

        context = {
            'shipments': shipments,
        }

        return render(
            request,
            'driver/expense_create.html',
            context
        )


    # =========================================================
    # POST REQUEST
    # =========================================================

    if request.method == 'POST':

        # -----------------------------------------------------
        # GET FORM DATA
        # -----------------------------------------------------

        expense_date = request.POST.get(
            'expense_date',
            ''
        ).strip()

        expense_type = request.POST.get(
            'expense_type',
            ''
        ).strip()

        amount = request.POST.get(
            'amount',
            ''
        ).strip()

        shipment_id = request.POST.get(
            'shipment',
            ''
        ).strip()

        remarks = request.POST.get(
            'remarks',
            ''
        ).strip()

        bill = request.FILES.get(
            'bill'
        )


        # =====================================================
        # VALIDATE EXPENSE DATE
        # =====================================================

        if not expense_date:

            messages.error(
                request,
                'Please select the expense date.'
            )

            return redirect(
                'driver_expense_create'
            )


        # =====================================================
        # VALIDATE EXPENSE TYPE
        # =====================================================

        valid_expense_types = [
            choice[0]
            for choice in DriverExpense.EXPENSE_TYPE
        ]

        if not expense_type:

            messages.error(
                request,
                'Please select the expense type.'
            )

            return redirect(
                'driver_expense_create'
            )


        if expense_type not in valid_expense_types:

            messages.error(
                request,
                'Invalid expense type selected.'
            )

            return redirect(
                'driver_expense_create'
            )


        # =====================================================
        # VALIDATE AMOUNT
        # =====================================================

        if not amount:

            messages.error(
                request,
                'Please enter the expense amount.'
            )

            return redirect(
                'driver_expense_create'
            )


        # -----------------------------------------------------
        # Convert amount to Decimal
        # -----------------------------------------------------

        from decimal import Decimal, InvalidOperation

        try:

            amount = Decimal(amount)

        except (InvalidOperation, ValueError):

            messages.error(
                request,
                'Please enter a valid expense amount.'
            )

            return redirect(
                'driver_expense_create'
            )


        # -----------------------------------------------------
        # Check positive amount
        # -----------------------------------------------------

        if amount <= 0:

            messages.error(
                request,
                'Expense amount must be greater than zero.'
            )

            return redirect(
                'driver_expense_create'
            )


        # =====================================================
        # GET SHIPMENT
        # =====================================================

        shipment = None

        if shipment_id:

            try:

                shipment = Shipment.objects.get(
                    id=shipment_id
                )

            except Shipment.DoesNotExist:

                messages.error(
                    request,
                    'Selected shipment was not found.'
                )

                return redirect(
                    'driver_expense_create'
                )


        # =====================================================
        # CREATE EXPENSE
        # =====================================================

        try:

            expense = DriverExpense.objects.create(

                # Logged-in driver
                driver=request.user,

                # Optional shipment
                shipment=shipment,

                # Expense date
                expense_date=expense_date,

                # Expense type
                expense_type=expense_type,

                # Amount
                amount=amount,

                # Remarks
                remarks=remarks,

                # Bill / Receipt
                bill=bill,

                # Always Pending when driver submits
                status='Pending'

            )


        except Exception as e:

            messages.error(
                request,
                f'Unable to submit expense claim: {str(e)}'
            )

            return redirect(
                'driver_expense_create'
            )


        # =====================================================
        # SUCCESS MESSAGE
        # =====================================================

        messages.success(
            request,
            f'Expense {expense.expense_id} '
            f'of ₹{expense.amount} '
            f'has been submitted successfully '
            f'and is pending approval.'
        )


        # =====================================================
        # REDIRECT TO EXPENSE DASHBOARD
        # =====================================================

        return redirect(
            'driver_expenses'
        )


    # =========================================================
    # FALLBACK
    # =========================================================

    return redirect(
        'driver_expenses'
    )

# ============================================================
# EXPENSE HISTORY
# ============================================================

@login_required
def driver_expense_history(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access expense history.'
        )

        return redirect('login')

    from .models import DriverExpense

    expenses = DriverExpense.objects.filter(
        driver=request.user
    ).order_by(
        '-expense_date',
        '-created_at'
    )

    context = {
        'expenses': expenses,
    }

    return render(
        request,
        'driver/expense_history.html',
        context
    )

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from main.models import Shipment

from .models import (
    DriverProfile,
    DriverAttendance,
    DriverExpense,
    DriverNotification,
    DriverDocument,
)

# ============================================================
# DRIVER SEARCH SHIPMENT
# ============================================================

@login_required
def driver_shipment_search(request):

    # --------------------------------------------------------
    # DRIVER AUTHORIZATION
    # --------------------------------------------------------

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access shipments.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # GET SEARCH VALUE
    # --------------------------------------------------------

    consignment_no = request.GET.get(
        'consignment_no',
        ''
    ).strip()


    # --------------------------------------------------------
    # DEFAULT EMPTY QUERYSET
    # --------------------------------------------------------

    shipments = Shipment.objects.none()


    # --------------------------------------------------------
    # SEARCH SHIPMENT
    # --------------------------------------------------------

    if consignment_no:

        shipments = Shipment.objects.filter(
            consignment_no__icontains=consignment_no
        ).order_by(
            '-date',
            '-id'
        )


    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    context = {
        'shipments': shipments,
        'consignment_no': consignment_no,
    }


    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render(
        request,
        'driver/search_shipment.html',
        context
    )


# ============================================================
# DRIVER SHIPMENT DETAIL
# ============================================================

@login_required
def driver_shipment_detail(request, consignment_no):

    # --------------------------------------------------------
    # DRIVER AUTHORIZATION
    # --------------------------------------------------------

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access shipments.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # GET SHIPMENT
    # --------------------------------------------------------

    try:

        shipment = Shipment.objects.get(
            consignment_no=consignment_no
        )

    except Shipment.DoesNotExist:

        messages.error(
            request,
            f'Shipment {consignment_no} was not found.'
        )

        return redirect(
            'driver_shipment_search'
        )


    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    context = {
        'shipment': shipment,
    }


    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render(
        request,
        'driver/shipment_detail.html',
        context
    )
# ============================================================
# DRIVER PROFILE
# ============================================================

@login_required
def driver_profile(request):

    if not is_driver(request.user):

        messages.error(
            request,
            'You are not authorized to access this page.'
        )

        return redirect('login')


    return render(
        request,
        'driver/profile.html'
    )