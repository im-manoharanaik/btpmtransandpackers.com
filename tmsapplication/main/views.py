import csv
import re
import io
import json
import base64
import logging
from decimal import Decimal
from io import BytesIO
from datetime import datetime, timedelta
from datetime import date
from typing import Counter
from django.db import models
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Case, Count, Sum, When
from django.forms import IntegerField, modelformset_factory
from django.http import JsonResponse, HttpResponse
from django.template.loader import get_template
from django.core.paginator import Paginator
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import pandas as pd
import qrcode
from num2words import num2words
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A6
from reportlab.lib.units import inch, mm
from reportlab.graphics.barcode import code128
from xhtml2pdf import pisa
import barcode
from barcode.writer import ImageWriter
from django.http import HttpResponse
from django.contrib.contenttypes.models import ContentType
from django.db.models import Sum, Q
from .models import EmployeeAdvanceRecovery, EmployeeReimbursement
from datetime import datetime, time, timedelta
from django.utils import timezone

from .models import EmployeeSalary, Shipment, Manifest, Content, CustomerMaster, TripOutToVendor, Notification, Company
from .forms import (
    ShipmentForm, ShipmentUpdateForm, ManifestForm, CustomUserCreationForm,
    PODUploadForm, ContentForm, ContentFormSet, VendorMasterForm, TripOutToVendorForm
)
from django.core.exceptions import FieldError


logger = logging.getLogger(__name__)


# ---------------------------
# QR Code Generation Functions
# ---------------------------

def generate_qr_code_base64(consignment_no):
    """Generate QR code and return as base64 string for embedding in HTML"""
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=4,
            border=2,
        )
        qr.add_data(str(consignment_no))
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        buffer = BytesIO()
        img.save(buffer, format='PNG')
        img_data = buffer.getvalue()
        buffer.close()

        qr_base64 = base64.b64encode(img_data).decode('utf-8')
        return f"data:image/png;base64,{qr_base64}"

    except Exception as e:
        logger.error(f"QR code generation error: {e}")
        return None

def generate_barcode_base64(value: str) -> str | None:
    """
    Generate Code128 barcode PNG for 'value' and return as data URI.
    Returns None if generation fails.
    """
    try:
        code128 = barcode.get_barcode_class('code128')
        bar = code128(str(value), writer=ImageWriter())
        buf = BytesIO()
        # Tuned for print clarity; adjust if needed
        bar.write(
            buf,
            options={
                "module_width": 0.45,   # bar width
                "module_height": 14,    # bar height
                "font_size": 8,         # text under bars
                "text_distance": 1,     # gap between bars and text
                "quiet_zone": 2,        # side padding
            }
        )
        data = buf.getvalue()
        buf.close()
        return "data:image/png;base64," + base64.b64encode(data).decode("utf-8")
    except Exception:
        return None


def generate_qr_code_url(request, consignment_no):
    """Generate QR code and return as image response for URL-based access"""
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=5,
            border=2,
        )
        qr.add_data(str(consignment_no))
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        response = HttpResponse(content_type='image/png')
        img.save(response, format='PNG')
        return response

    except Exception as e:
        logger.error(f"QR code URL generation error: {e}")
        return HttpResponse(status=404)


def generate_tracking_qr_code(consignment_no, tracking_url_base=None):
    """Generate QR code with full tracking URL for better user experience"""
    try:
        if tracking_url_base:
            tracking_data = f"{tracking_url_base}/track/{consignment_no}"
        else:
            tracking_data = str(consignment_no)

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=4,
            border=2,
        )
        qr.add_data(tracking_data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")

        buffer = BytesIO()
        img.save(buffer, format='PNG')
        img_data = buffer.getvalue()
        buffer.close()

        qr_base64 = base64.b64encode(img_data).decode('utf-8')
        return f"data:image/png;base64,{qr_base64}"

    except Exception as e:
        logger.error(f"Tracking QR code generation error: {e}")
        return None


# ---------------------------
# Auth & Basic Pages
# ---------------------------

def register_user(request):
    """User registration view"""
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'User registered successfully.')
            return redirect('login')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    return render(request, 'register.html', {'form': form})


def user_logout(request):
    """User logout view"""
    logout(request)
    return redirect(reverse('login'))

# ============================================================
# NOTIFICATIONS
# ============================================================

@login_required
def notification_list(request):
    """
    Display notifications for the logged-in user.
    """

    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by('-created_at')

    unread_count = notifications.filter(
        is_read=False
    ).count()

    context = {
        'notifications': notifications,
        'unread_count': unread_count,
        'pagename': 'Notifications',
    }

    return render(
        request,
        'notifications.html',
        context
    )


@login_required
@require_http_methods(["POST"])
def notification_mark_read(request, pk):
    """
    Mark a single notification as read.
    """

    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user
    )

    notification.is_read = True

    notification.save(
        update_fields=['is_read']
    )

    return redirect('notifications')


@login_required
@require_http_methods(["POST"])
def notification_mark_all_read(request):
    """
    Mark all notifications belonging to the
    logged-in user as read.
    """

    Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).update(
        is_read=True
    )

    messages.success(
        request,
        'All notifications marked as read.'
    )

    return redirect('notifications')


from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect
from django.contrib import messages


from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.shortcuts import render, redirect


def user_login(request):
    company = Company.objects.first()

    if request.method == 'POST':

        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user:

            # =====================================
            # CHECK USER STATUS
            # =====================================
            if user.user_status != 'Active':

                messages.error(
                    request,
                    'Your account is inactive. Please contact administrator.'
                )

                return render(request, 'main.html')

            # =====================================
            # LOGIN USER
            # =====================================
            login(request, user)

            # =====================================
            # DRIVER
            # =====================================
            if user.role == "Driver":

                return redirect("driver_dashboard")

            # =====================================
            # CUSTOMER
            # =====================================
            elif user.role == "Customer":

                return redirect("customer_dashboard")

            # =====================================
            # API USER
            # =====================================
            elif user.role == "API_user":

                messages.error(
                    request,
                    "API users cannot login to the web portal."
                )

                return redirect("login")

            # =====================================
            # INTERNAL USERS
            # =====================================
            elif user.usertype == "Internal":

                return redirect("dashboard")

            # =====================================
            # DEFAULT
            # =====================================
            else:

                return redirect("dashboard")

        else:

            messages.error(
                request,
                "Invalid username or password."
            )

    return render(
            request,
            'main.html',
            {
                'company': company,
            }
        )

# ---------------------------
# Dashboard & Statistics
# ---------------------------

@login_required
def dashboard(request):
    """Enhanced dashboard with real-time statistics and data"""
    today = timezone.now().date()
    current_month = today.replace(day=1)
    last_month = (current_month - timedelta(days=1)).replace(day=1)

    # Calculate shipment statistics
    shipment_stats = get_shipment_statistics(current_month, last_month)

    # Get recent shipments for quick access
    recent_shipments = Shipment.objects.order_by('-date', '-id')[:5]

    # Calculate fleet utilization
    fleet_utilization = calculate_fleet_utilization()

    # Get user-specific data
    user_permissions = get_user_permissions(request.user)
    quick_actions = get_quick_actions(request.user)

    context = {
        'shipment_stats': shipment_stats,
        'recent_shipments': recent_shipments,
        'fleet_utilization': fleet_utilization,
        'user_permissions': user_permissions,
        'quick_actions': quick_actions,
        'current_date': today,
        'user_greeting': get_time_based_greeting(),
    }

    return render(request, 'dashboard.html', context)


from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from main.models import Shipment


@login_required
def customer_dashboard(request):

    # ✅ Only customer access
    if request.user.role != "Customer":
        return redirect("dashboard")

    # ✅ Customer shipments only
    customer_shipments = Shipment.objects.filter(
        billto_customer=request.user.company_name
    ).order_by("-created_at")

    # ✅ Dashboard Counts
    total_shipments = customer_shipments.count()

    delivered = customer_shipments.filter(
        status="Delivered"
    ).count()

    in_transit = customer_shipments.filter(
        status="In Transit"
    ).count()

    pending_pod = customer_shipments.filter(
        pod_scan=""
    ).count()

    # ✅ Recent Shipments
    recent_shipments = customer_shipments[:10]

    context = {
        "shipments": recent_shipments,
        "total_shipments": total_shipments,
        "delivered": delivered,
        "in_transit": in_transit,
        "pending_pod": pending_pod,
        "pagename": "Customer Dashboard"
    }

    return render(
        request,
        "customerview.html",
        context
    )


def get_shipment_statistics(current_month, last_month):
    """Calculate comprehensive shipment statistics"""
    # Current month stats
    current_total = Shipment.objects.filter(date__gte=current_month).count()
    current_delivered = Shipment.objects.filter(
        date__gte=current_month, status__iexact='delivered'
    ).count()
    current_transit = Shipment.objects.filter(
        date__gte=current_month, status__iexact='in-transit'
    ).count()
    current_pending = Shipment.objects.filter(
        date__gte=current_month, status__iexact='booked'
    ).count()

    # Last month stats for comparison
    last_total = Shipment.objects.filter(
        date__gte=last_month, date__lt=current_month
    ).count()
    last_delivered = Shipment.objects.filter(
        date__gte=last_month, date__lt=current_month, status__iexact='delivered'
    ).count()
    last_transit = Shipment.objects.filter(
        date__gte=last_month, date__lt=current_month, status__iexact='in-transit'
    ).count()
    last_pending = Shipment.objects.filter(
        date__gte=last_month, date__lt=current_month, status__iexact='booked'
    ).count()

    def calculate_change(current, previous):
        """Calculate percentage change"""
        if previous == 0:
            return 100 if current > 0 else 0
        return round(((current - previous) / previous) * 100, 1)

    return {
        'total_shipments': {
            'current': current_total,
            'change': calculate_change(current_total, last_total),
            'trend': 'positive' if current_total >= last_total else 'negative'
        },
        'delivered': {
            'current': current_delivered,
            'change': calculate_change(current_delivered, last_delivered),
            'trend': 'positive' if current_delivered >= last_delivered else 'negative'
        },
        'in_transit': {
            'current': current_transit,
            'change': calculate_change(current_transit, last_transit),
            'trend': 'positive' if current_transit >= last_transit else 'negative'
        },
        'pending': {
            'current': current_pending,
            'change': calculate_change(current_pending, last_pending),
            'trend': 'positive' if current_pending >= last_pending else 'negative'
        }
    }


def calculate_fleet_utilization():
    """Calculate fleet utilization based on active shipments"""
    total_vehicles = 50  # Replace with actual count from fleet model
    active_shipments = Shipment.objects.filter(
        Q(status__iexact='in-transit') | Q(status__iexact='booked')
    ).count()

    utilization = min(100, round((active_shipments / total_vehicles) * 100, 1)) if total_vehicles > 0 else 0

    return {
        'rate': utilization,
        'active_vehicles': min(active_shipments, total_vehicles),
        'total_vehicles': total_vehicles
    }


def get_user_permissions(user):
    """Get user-specific permissions and access levels"""
    is_internal = hasattr(user, 'usertype') and user.usertype == 'Internal'

    return {
        'can_create_shipment': is_internal,
        'can_manage_masters': is_internal,
        'can_create_manifest': is_internal,
        'can_upload_pod': is_internal,
        'can_bulk_upload': is_internal,
        'can_view_billing': is_internal,
    }


def get_quick_actions(user):
    """Get user-specific quick actions"""
    actions = [
        {
            'name': 'Track Shipments',
            'url': 'bulk_tracking',
            'icon': 'fas fa-search-location',
            'available': True
        },
        {
            'name': 'View All Shipments',
            'url': 'shipment_list',
            'icon': 'fas fa-list',
            'available': True
        }
    ]

    # Add internal user actions
    if hasattr(user, 'usertype') and user.usertype == 'Internal':
        actions.extend([
            {
                'name': 'Create New Shipment',
                'url': 'shipment_create',
                'icon': 'fas fa-plus',
                'available': True
            },
            {
                'name': 'Create Manifest',
                'url': 'create_manifest',
                'icon': 'fas fa-file-invoice',
                'available': True
            },
            {
                'name': 'Bulk Upload',
                'url': 'shipment_bulk_upload',
                'icon': 'fas fa-upload',
                'available': True
            },
            {
                'name': 'Generate Reports',
                'url': 'shipment_report_download',
                'icon': 'fas fa-chart-bar',
                'available': True
            }
        ])

    return actions


def get_time_based_greeting():
    """Get time-based greeting message"""
    current_hour = datetime.now().hour

    if 5 <= current_hour < 12:
        return "Good Morning"
    elif 12 <= current_hour < 17:
        return "Good Afternoon"
    elif 17 <= current_hour < 21:
        return "Good Evening"
    else:
        return "Good Night"


@login_required
def dashboard_data_api(request, data_type):
    """API endpoint for real-time dashboard data updates"""
    if data_type == 'shipments':
        data = {
            'total': Shipment.objects.count(),
            'today': Shipment.objects.filter(date=timezone.now().date()).count()
        }
    elif data_type == 'status':
        data = {
            'delivered': Shipment.objects.filter(status__iexact='delivered').count(),
            'in_transit': Shipment.objects.filter(status__iexact='in-transit').count(),
            'pending': Shipment.objects.filter(status__iexact='booked').count()
        }
    elif data_type == 'recent':
        recent = Shipment.objects.order_by('-date')[:5]
        data = {
            'shipments': [
                {
                    'consignment_no': ship.consignment_no,
                    'origin': ship.origin,
                    'destination': ship.destination,
                    'status': ship.status,
                    'date': ship.date.strftime('%Y-%m-%d')
                } for ship in recent
            ]
        }
    else:
        data = {'error': 'Invalid data type'}

    return JsonResponse(data)



def customer_autocomplete(request):
    """AJAX endpoint for customer name autocomplete."""

    if request.method == 'GET':
        query = request.GET.get('term', '').strip()

        if len(query) < 2:
            return JsonResponse({'results': []})

        customers = CustomerMaster.objects.filter(
            Q(company_name__icontains=query) |
            Q(contact_person__icontains=query) |
            Q(customer_id__icontains=query),
            status='Active'
        ).values(
            'id',
            'customer_id',
            'company_name',
            'contact_person',
            'billing_address',
            'city',
            'pin_code',
            'state',
            'country',
            'gstn',
            'contact_number',
            'email_id'
        )[:10]

        results = []

        for customer in customers:
            results.append({
                'id': customer['id'],
                'customer_id': customer['customer_id'],

                'label': (
                    f"{customer['company_name']} "
                    f"({customer['contact_person'] or ''})"
                ),

                'value': customer['company_name'],
                'company_name': customer['company_name'],

                # Contact person name
                'contact_person': customer['contact_person'] or '',

                # Contact person number
                'contact_number': customer['contact_number'] or '',

                'address': customer['billing_address'] or '',
                'city': customer['city'] or '',
                'pin_code': customer['pin_code'] or '',
                'state': customer['state'] or '',
                'country': customer['country'] or '',
                'gstn': customer['gstn'] or '',
                'email_id': customer['email_id'] or ''
            })

        return JsonResponse({'results': results})

    return JsonResponse({'results': []})


def get_customer_details(request):
    """Get detailed customer information by ID."""

    if request.method == 'GET':

        customer_id = request.GET.get('id')

        try:
            customer = CustomerMaster.objects.get(
                id=customer_id,
                status='Active'
            )

            data = {
                'customer_id': customer.customer_id,
                'company_name': customer.company_name,

                # Contact person name
                'contact_person': customer.contact_person or '',

                # Contact person number
                'contact_number': customer.contact_number or '',

                'address': customer.billing_address or '',
                'city': customer.city or '',
                'pin_code': customer.pin_code or '',
                'state': customer.state or '',
                'country': customer.country or '',
                'gstn': customer.gstn or '',
                'email_id': customer.email_id or ''
            }

            return JsonResponse(data)

        except CustomerMaster.DoesNotExist:
            return JsonResponse(
                {'error': 'Customer not found'},
                status=404
            )

    return JsonResponse(
        {'error': 'Invalid request'},
        status=400
    )


def extract_content_from_request(post_data):
    """Extract content data from POST request - FIXED VERSION"""
    content_items = []
    i = 0

    print(f"\n=== EXTRACTING CONTENT DATA ===")
    print(f"POST data keys: {list(post_data.keys())}")

    # Look for content[i] data (matching template)
    while f'content[{i}][count_of_box]' in post_data:
        try:
            # Get raw values
            raw_data = {
                'count_of_box': post_data.get(f'content[{i}][count_of_box]', '0'),
                'box_weight': post_data.get(f'content[{i}][box_weight]', '0.00'),
                'box_length': post_data.get(f'content[{i}][box_length]', '0.00'),
                'box_width': post_data.get(f'content[{i}][box_width]', '0.00'),
                'box_height': post_data.get(f'content[{i}][box_height]', '0.00'),
                'id': post_data.get(f'content[{i}][id]', None),  # For updates
            }

            print(f"Raw data for content[{i}]: {raw_data}")

            # Convert and validate
            content_data = {
                'count_of_box': int(raw_data['count_of_box']) if raw_data['count_of_box'] and raw_data[
                    'count_of_box'] != '' else 0,
                'box_weight': float(raw_data['box_weight']) if raw_data['box_weight'] and raw_data[
                    'box_weight'] != '' else 0.0,
                'box_length': float(raw_data['box_length']) if raw_data['box_length'] and raw_data[
                    'box_length'] != '' else 0.0,
                'box_width': float(raw_data['box_width']) if raw_data['box_width'] and raw_data[
                    'box_width'] != '' else 0.0,
                'box_height': float(raw_data['box_height']) if raw_data['box_height'] and raw_data[
                    'box_height'] != '' else 0.0,
                'id': raw_data['id'] if raw_data['id'] and raw_data['id'] != '' else None,
            }

            print(f"Converted data for content[{i}]: {content_data}")

            # Validate - all values must be positive
            if (content_data['count_of_box'] > 0 and
                    content_data['box_weight'] > 0 and
                    content_data['box_length'] > 0 and
                    content_data['box_width'] > 0 and
                    content_data['box_height'] > 0):

                content_items.append(content_data)
                print(f"✅ Valid content item {i}: {content_data}")
            else:
                print(f"❌ Invalid content data at index {i}: {content_data}")

        except (ValueError, TypeError) as e:
            print(f'❌ Error parsing content data at index {i}: {e}')
            continue

        i += 1

    print(f"=== EXTRACTION COMPLETE ===")
    print(f"Total valid content items extracted: {len(content_items)}")
    return content_items


def create_content_from_data(shipment, content_data):
    """Create Content object from content data - FIXED VERSION"""
    try:
        print(f"\n=== CREATING CONTENT ITEM ===")
        print(f"Shipment: {shipment.consignment_no} (ID: {shipment.id})")
        print(f"Content data: {content_data}")

        # Create content item WITHOUT total_volumetric (it's now a property)
        content_item = Content.objects.create(
            shipment=shipment,
            count_of_box=content_data['count_of_box'],
            box_weight=Decimal(str(content_data['box_weight'])),
            box_length=Decimal(str(content_data['box_length'])),
            box_width=Decimal(str(content_data['box_width'])),
            box_height=Decimal(str(content_data['box_height'])),
        )

        print(f"✅ Content item created successfully:")
        print(f"   - ID: {content_item.id}")
        print(f"   - Batch ID: {content_item.batch_id}")
        print(f"   - Count: {content_item.count_of_box}")
        print(f"   - Weight: {content_item.box_weight}")
        print(f"   - Dimensions: {content_item.box_length}×{content_item.box_width}×{content_item.box_height}")
        print(f"   - Volume (property): {content_item.total_volumetric}")

        return True

    except Exception as e:
        print(f"❌ Error creating content item: {e}")
        print(f"   - Exception type: {type(e)}")
        logger.error(f"Error creating content from data: {e}")
        return False



@transaction.atomic
def shipment_create(request):
    """Create shipment with company-specific dynamic dropdowns."""

    print("\n=== SHIPMENT CREATE REQUEST ===")

    # Get logged-in user's company
    company = getattr(request.user, "company", None)

    if not company:
        messages.error(
            request,
            "Your user account is not assigned to a company. "
            "Please contact the administrator."
        )
        return redirect("shipment_list")

    print(f"User company: {company} (ID: {company.pk})")

    if request.method == "POST":

        # IMPORTANT: Pass company to dynamic dropdown form
        form = ShipmentForm(
            request.POST,
            request.FILES,
            company=company
        )

        content_data = extract_content_from_request(request.POST)

        print(f"Extracted content data: {content_data}")

        if form.is_valid():

            if not content_data:
                messages.error(
                    request,
                    "No content items were provided. "
                    "Please add at least one content item."
                )

                return render(
                    request,
                    "shipment_create.html",
                    {
                        "form": form,
                        "pagename": "Create Shipment"
                    }
                )

            # Save shipment
            shipment = form.save(commit=False)
            shipment.user_company = company

            # Assign customer when available
            if hasattr(request.user, "customer"):
                shipment.billto_customer = request.user.customer

            shipment.save()
            form.save_m2m()

            print(
                f"Shipment created: {shipment.consignment_no} "
                f"(ID: {shipment.pk})"
            )

            created_count = 0
            failed_count = 0

            # Create content items
            for index, content in enumerate(content_data):

                try:
                    # Savepoint protects the outer transaction
                    with transaction.atomic():
                        result = create_content_from_data(
                            shipment,
                            content
                        )

                    if result:
                        created_count += 1
                        print(f"Content {index + 1} created successfully")
                    else:
                        failed_count += 1
                        print(f"Content {index + 1} failed")

                except Exception as exc:
                    failed_count += 1
                    print(
                        f"Content {index + 1} error: {exc}"
                    )

            print("\n=== CONTENT CREATION SUMMARY ===")
            print(f"Total: {len(content_data)}")
            print(f"Created: {created_count}")
            print(f"Failed: {failed_count}")

            # Roll back shipment if no content was created
            if created_count == 0:

                transaction.set_rollback(True)

                messages.error(
                    request,
                    "Failed to create content items. "
                    "Please check your input data."
                )

                return render(
                    request,
                    "shipment_create.html",
                    {
                        "form": form,
                        "pagename": "Create Shipment"
                    }
                )

            # Update calculated shipment fields
            if hasattr(shipment, "update_calculated_fields"):

                shipment.update_calculated_fields()
                shipment.refresh_from_db()

                print("Calculated fields updated:")
                print(f"No of articles: {shipment.no_article}")
                print(f"Actual weight: {shipment.actual_weight}")
                print(
                    f"Total quantity (manual): "
                    f"{shipment.total_quantity}"
                )

            success_msg = (
                f"Shipment {shipment.consignment_no} "
                f"created successfully with "
                f"{created_count} content items!"
            )

            if failed_count:
                success_msg += (
                    f" ({failed_count} items failed to create)"
                )

            messages.success(request, success_msg)

            return redirect(
                "shipment_detail",
                pk=shipment.pk
            )

        else:
            print("Form validation failed:")
            print(form.errors)

            messages.error(
                request,
                "Please correct the errors below."
            )

    else:
        # IMPORTANT: Pass company on GET also
        form = ShipmentForm(company=company)

    return render(
        request,
        "shipment_create.html",
        {
            "form": form,
            "pagename": "Create Shipment"
        }
    )



def is_external_customer(user):
    """
    Identify external/customer users using the Usertype field.
    Retain compatibility with older accounts using role='Customer'.
    """

    user_type = str(
        getattr(user, "usertype", "") or ""
    ).strip().lower()

    role = str(
        getattr(user, "role", "") or ""
    ).strip().lower()

    return user_type in ("external", "customer") or role == "customer"


def get_assigned_customer_shipments(user, queryset):
    """
    Restrict external users to the customer assigned
    in their company_name field.
    """

    assigned_customer = getattr(
        user,
        "company_name",
        None
    )

    if not assigned_customer:
        return queryset.none()

    # company_name is a ForeignKey to CustomerMaster.
    customer_id = getattr(
        assigned_customer,
        "customer_id",
        None
    )

    if customer_id:
        return queryset.filter(
            billto_customer_id=customer_id
        )

    # Compatibility if company_name is stored as text.
    customer_name = str(
        assigned_customer
    ).strip()

    if customer_name:
        customer = CustomerMaster.objects.filter(
            company_name__iexact=customer_name
        ).first()

        if customer:
            return queryset.filter(
                billto_customer_id=customer.customer_id
            )

    return queryset.none()


@login_required
@transaction.atomic
def shipment_update(request, pk):
    """
    Update shipment and content items.

    INTERNAL:
        Can update shipments across all companies.

    EXTERNAL CUSTOMER:
        Cannot update shipments.

    Existing user_company assignment is preserved.
    """

    print("\n========================================")
    print("       SHIPMENT UPDATE REQUEST")
    print("========================================")

    # =========================================
    # 1. EXTERNAL CUSTOMER ACCESS RESTRICTION
    # =========================================

    if is_external_customer(request.user):
        messages.error(
            request,
            "External customers are not allowed to edit shipments."
        )
        return redirect('shipment_list')

    # =========================================
    # 2. GET SHIPMENT
    # =========================================

    shipment = Shipment.objects.filter(pk=pk).first()

    if not shipment:
        messages.error(
            request,
            f"Shipment ID {pk} does not exist."
        )
        return redirect('shipment_list')

    print("Internal User:", request.user.username)
    print("User Company:", getattr(request.user, 'company_id', None))
    print("Shipment ID:", shipment.pk)
    print("Consignment:", shipment.consignment_no)
    print("Shipment Company:", shipment.user_company_id)

    print("Internal shipment access granted.")

    # =========================================
    # 3. PRESERVE ORIGINAL SHIPMENT COMPANY
    # =========================================

    original_user_company_id = shipment.user_company_id

    # Company is used for form dropdowns only.
    company = getattr(request.user, 'company', None)

    # =========================================
    # 4. POST REQUEST - UPDATE SHIPMENT
    # =========================================

    if request.method == "POST":

        form = ShipmentUpdateForm(
            request.POST,
            request.FILES,
            instance=shipment,
            company=company
        )

        if form.is_valid():

            content_data = extract_content_from_request(
                request.POST
            )

            print("\n=== EXTRACTED CONTENT DATA ===")
            print(content_data)

            if not content_data:

                messages.error(
                    request,
                    "Please add at least one content item before updating the shipment."
                )

            else:

                try:

                    with transaction.atomic():

                        # ----------------------------------
                        # 5. SAVE SHIPMENT
                        # ----------------------------------

                        updated_shipment = form.save(commit=False)

                        # Always retain the original company.
                        updated_shipment.user_company_id = (
                            original_user_company_id
                        )

                        updated_shipment.save()

                        # Save many-to-many relationships, if any.
                        form.save_m2m()

                        processed_content_ids = []

                        created_count = 0
                        updated_count = 0
                        deleted_count = 0

                        existing_ids = set(
                            Content.objects.filter(
                                shipment=updated_shipment
                            ).values_list(
                                'id',
                                flat=True
                            )
                        )

                        # ==================================
                        # 6. PROCESS CONTENT ITEMS
                        # ==================================

                        for index, item_data in enumerate(
                            content_data,
                            start=1
                        ):

                            content_id = item_data.get('id')

                            # ----------------------------------
                            # NUMERIC VALIDATION
                            # ----------------------------------

                            try:

                                count_of_box = int(
                                    item_data.get('count_of_box') or 0
                                )

                                box_weight = Decimal(
                                    str(item_data.get('box_weight') or 0)
                                )

                                box_length = Decimal(
                                    str(item_data.get('box_length') or 0)
                                )

                                box_width = Decimal(
                                    str(item_data.get('box_width') or 0)
                                )

                                box_height = Decimal(
                                    str(item_data.get('box_height') or 0)
                                )

                            except (
                                ValueError,
                                TypeError,
                                InvalidOperation
                            ):

                                raise ValueError(
                                    f"Invalid numeric values in Content Item {index}."
                                )

                            if (
                                count_of_box <= 0
                                or box_weight < 0
                                or box_length < 0
                                or box_width < 0
                                or box_height < 0
                            ):

                                raise ValueError(
                                    f"Please enter valid values in Content Item {index}."
                                )

                            # ----------------------------------
                            # UPDATE EXISTING CONTENT
                            # ----------------------------------

                            if content_id and str(content_id).isdigit():

                                content_item = Content.objects.filter(
                                    id=int(content_id),
                                    shipment=updated_shipment
                                ).first()

                                if not content_item:

                                    raise ValueError(
                                        f"Content Item ID {content_id} does not belong to this shipment."
                                    )

                                content_item.count_of_box = count_of_box
                                content_item.box_weight = box_weight
                                content_item.box_length = box_length
                                content_item.box_width = box_width
                                content_item.box_height = box_height

                                content_item.save()

                                processed_content_ids.append(
                                    content_item.id
                                )

                                updated_count += 1

                            # ----------------------------------
                            # CREATE NEW CONTENT
                            # ----------------------------------

                            else:

                                created = create_content_from_data(
                                    updated_shipment,
                                    item_data
                                )

                                if not created:

                                    raise ValueError(
                                        f"Failed to create Content Item {index}."
                                    )

                                new_content = Content.objects.filter(
                                    shipment=updated_shipment
                                ).exclude(
                                    id__in=existing_ids
                                ).order_by('-id').first()

                                if not new_content:

                                    raise ValueError(
                                        "New content record could not be located."
                                    )

                                processed_content_ids.append(
                                    new_content.id
                                )

                                existing_ids.add(
                                    new_content.id
                                )

                                created_count += 1

                        # ==================================
                        # 7. DELETE REMOVED CONTENT
                        # ==================================

                        items_to_delete = Content.objects.filter(
                            shipment=updated_shipment
                        ).exclude(
                            id__in=processed_content_ids
                        )

                        deleted_count = items_to_delete.count()

                        items_to_delete.delete()

                        # ==================================
                        # 8. RECALCULATE SHIPMENT
                        # ==================================

                        if hasattr(
                            updated_shipment,
                            'update_calculated_fields'
                        ):

                            updated_shipment.update_calculated_fields()

                            updated_shipment.refresh_from_db()

                        # total_quantity remains manually maintained.

                    # ==================================
                    # 9. SUCCESS MESSAGE
                    # ==================================

                    success_msg = (
                        f"Shipment {updated_shipment.consignment_no} "
                        f"updated successfully!"
                    )

                    if created_count:
                        success_msg += (
                            f" {created_count} content items created."
                        )

                    if updated_count:
                        success_msg += (
                            f" {updated_count} content items updated."
                        )

                    if deleted_count:
                        success_msg += (
                            f" {deleted_count} content items removed."
                        )

                    messages.success(
                        request,
                        success_msg
                    )

                    return redirect(
                        'shipment_detail',
                        pk=updated_shipment.pk
                    )

                except Exception as exc:

                    print("\n=== SHIPMENT UPDATE ERROR ===")
                    print(str(exc))

                    messages.error(
                        request,
                        f"Error updating shipment: {str(exc)}"
                    )

        else:

            print("FORM ERRORS:", form.errors)

            messages.error(
                request,
                "Please correct the errors below."
            )

    # =========================================
    # 10. GET REQUEST
    # =========================================

    else:

        form = ShipmentUpdateForm(
            instance=shipment,
            company=company
        )

    # =========================================
    # 11. LOAD CONTENT ITEMS
    # =========================================

    content_items = Content.objects.filter(
        shipment=shipment
    ).order_by(
        'batch_id',
        'id'
    )

    # =========================================
    # 12. TEMPLATE CONTEXT
    # =========================================

    context = {
        'form': form,
        'shipment': shipment,
        'content_items': content_items,
        'debug': True,
        'pagename': (
            f"Update Shipment - {shipment.consignment_no}"
        ),
    }

    return render(
        request,
        'shipment_update.html',
        context
    )


@login_required
@require_http_methods(["GET", "POST"])
def outfordelivery_scan(request):
    """
    Scan an LR/consignment number and mark the shipment
    as Out For Delivery.
    """
    scanned_lr = ""
    result = None

    if request.method == "POST":
        scanned_lr = request.POST.get("consignment_no", "").strip()

        if not scanned_lr:
            result = {
                "type": "error",
                "message": "Please scan or enter an LR number.",
            }
        else:
            try:
                with transaction.atomic():
                    shipment = Shipment.objects.select_for_update().get(
                        consignment_no__iexact=scanned_lr
                    )

                    if shipment.status == "Out For Delivery":
                        result = {
                            "type": "warning",
                            "message": f"LR {shipment.consignment_no} is already Out For Delivery.",
                            "lr": shipment.consignment_no,
                            "status": shipment.status,
                        }
                    elif shipment.status == "Delivered":
                        result = {
                            "type": "error",
                            "message": f"LR {shipment.consignment_no} is already Delivered. Status was not changed.",
                            "lr": shipment.consignment_no,
                            "status": shipment.status,
                        }
                    else:
                        shipment.status = "Out For Delivery"
                        shipment.save(update_fields=["status", "updated_at"])

                        result = {
                            "type": "success",
                            "message": f"LR {shipment.consignment_no} successfully marked Out For Delivery.",
                            "lr": shipment.consignment_no,
                            "status": shipment.status,
                        }

            except Shipment.DoesNotExist:
                result = {
                    "type": "error",
                    "message": f"LR number '{scanned_lr}' was not found. Please check and scan again.",
                }

            except Shipment.MultipleObjectsReturned:
                result = {
                    "type": "error",
                    "message": f"More than one shipment matches LR '{scanned_lr}'. Please contact your administrator.",
                }

    return render(
        request,
        "driver/ofd_scan.html",
        {
            "scanned_lr": scanned_lr,
            "result": result,
            "pagename": "Out For Delivery Scan",
        },
    )
    

# Keep your existing imports for Shipment, CustomerMaster,
# is_external_customer, and get_assigned_customer_shipments.
from main.models import DropdownMaster


@login_required
def shipment_list(request):
    # 1. Base queryset
    shipments = Shipment.objects.select_related(
        'billto_customer',
        'vendor',
        'user_company',
    ).all().order_by('-date', '-id')

    # 2. User access restriction
    external_customer = is_external_customer(request.user)
    if external_customer:
        shipments = get_assigned_customer_shipments(request.user, shipments)
    else:
        print('INTERNAL USER - ALL SHIPMENT ACCESS:', request.user.username)

    # 3. Date filters
    start_date = request.GET.get('start_date', '').strip()
    end_date = request.GET.get('end_date', '').strip()
    if start_date:
        shipments = shipments.filter(date__gte=start_date)
    if end_date:
        shipments = shipments.filter(date__lte=end_date)

    # 4. Consignment number filter
    consignment_no = request.GET.get('consignment_no', '').strip()
    if consignment_no:
        shipments = shipments.filter(consignment_no__icontains=consignment_no)

    # 5. Consignor filter
    consignor = request.GET.get('consignor', '').strip()
    if consignor:
        shipments = shipments.filter(consignor_name__icontains=consignor)

    # 6. Origin filter
    origin = request.GET.get('origin', '').strip()
    if origin:
        shipments = shipments.filter(origin__icontains=origin)

    # 7. Consignee filter
    consignee = request.GET.get('consignee', '').strip()
    if consignee:
        shipments = shipments.filter(consignee_name__icontains=consignee)

    # 8. Destination filter
    destination = request.GET.get('destination', '').strip()
    if destination:
        shipments = shipments.filter(destination__icontains=destination)

    # 9. Vehicle number filter
    vehicle_no = request.GET.get('vehicle_no', '').strip()
    if vehicle_no:
        shipments = shipments.filter(vehicle_no__icontains=vehicle_no)

    # 10. Billed-to customer filter
    selected_customer_id = (
        request.GET.get('customers', '').strip()
        or request.GET.get('customer_id', '').strip()
    )
    if selected_customer_id and not external_customer:
        customer = CustomerMaster.objects.filter(
            customer_id=selected_customer_id,
            status='Active',
        ).first()
        if customer:
            shipments = shipments.filter(billto_customer_id=customer.customer_id)
        else:
            shipments = shipments.none()

    # 11. Shipment status filter (stored code remains unchanged)
    selected_status = request.GET.get('status', '').strip()
    if selected_status:
        shipments = shipments.filter(status=selected_status)

    # 12. Customer dropdown
    if external_customer:
        assigned_customer = getattr(request.user, 'company_name', None)
        customer_id = getattr(assigned_customer, 'customer_id', None)
        if customer_id:
            billto_customers = CustomerMaster.objects.filter(
                customer_id=customer_id,
                status='Active',
            )
        else:
            billto_customers = CustomerMaster.objects.none()
    else:
        billto_customers = CustomerMaster.objects.filter(
            status='Active'
        ).order_by('company_name')

    # 13. Load status code -> readable name mappings.
    # Internal users can see shipments from multiple companies, so load
    # all active SHIPMENT_STATUS dropdown rows. For each shipment, prefer
    # its own company's label, then the global label, then another matching
    # company label as a final fallback.
    current_company = getattr(request.user, 'company', None)
    dropdown_rows = list(
        DropdownMaster.objects.filter(
            category='SHIPMENT_STATUS',
            is_active=True,
        ).select_related('user_company').order_by('sort_order', 'name', 'id')
    )

    # Build lookup maps. A code can have different labels per company.
    labels_by_company_and_code = {}
    global_labels_by_code = {}
    fallback_labels_by_code = {}

    for row in dropdown_rows:
        code = str(row.code).strip()
        label = str(row.name).strip()
        if not code or not label:
            continue

        fallback_labels_by_code.setdefault(code, label)
        if row.user_company_id is None:
            global_labels_by_code.setdefault(code, label)
        else:
            labels_by_company_and_code.setdefault(
                (row.user_company_id, code), label
            )

    # Build filter dropdown choices, prioritizing current user's company,
    # then global values, while retaining other company-specific codes.
    status_choices_map = {}
    for row in dropdown_rows:
        code = str(row.code).strip()
        label = str(row.name).strip()
        if not code or not label:
            continue

        if row.user_company_id == getattr(current_company, 'id', None):
            status_choices_map[code] = label
        elif code not in status_choices_map:
            status_choices_map[code] = global_labels_by_code.get(
                code, label
            )

    STATUS_CHOICES = [('', 'All Statuses')] + list(status_choices_map.items())

    # 14. Pagination
    paginator = Paginator(shipments, 25)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    # Attach a readable label to each shipment on this page.
    for shipment in page_obj.object_list:
        code = str(shipment.status or '').strip()
        company_id = getattr(shipment, 'user_company_id', None)
        shipment.status_display = (
            labels_by_company_and_code.get((company_id, code))
            or global_labels_by_code.get(code)
            or fallback_labels_by_code.get(code)
            or code
        )

    # 15. Template context
    context = {
        'page_obj': page_obj,
        'shipments': page_obj.object_list,
        'start_date': start_date,
        'end_date': end_date,
        'STATUS_CHOICES': STATUS_CHOICES,
        'billto_customers': billto_customers,
        'selected_customer_id': selected_customer_id,
        'pagename': 'Shipment List',
        'is_external_customer': external_customer,
    }
    return render(request, 'shipment_list.html', context)

@login_required
def shipment_detail(request, pk):
    """
    Display shipment details.

    INTERNAL:
        Can view all shipments across companies.

    EXTERNAL CUSTOMER:
        Can view only shipments assigned to their Company Name.
    """

    # =========================================
    # 1. GET SHIPMENT
    # =========================================

    shipment = get_object_or_404(
        Shipment,
        pk=pk
    )

    # =========================================
    # 2. CHECK USER ACCESS
    # =========================================

    if is_external_customer(request.user):

        # External customers can only view their assigned shipments.
        allowed_shipments = get_assigned_customer_shipments(
            request.user,
            Shipment.objects.all()
        )

        if not allowed_shipments.filter(pk=shipment.pk).exists():

            messages.error(
                request,
                "You do not have permission to view this shipment."
            )

            return redirect("shipment_list")

    else:

        # Internal users can view shipments across all companies.
        print(
            "INTERNAL USER SHIPMENT ACCESS:",
            request.user.username
        )

    # =========================================
    # 3. GET INTERNAL COMPANY
    # =========================================

    company = getattr(
        request.user,
        "company",
        None
    )

    # =========================================
    # 4. LOAD DYNAMIC SHIPMENT STATUSES
    # =========================================

    statuses = Shipment.get_dropdown_choices(
        category="SHIPMENT_STATUS",
        company=company
    )

    # =========================================
    # 5. TEMPLATE CONTEXT
    # =========================================

    context = {
        "shipment": shipment,
        "statuses": statuses,
        "pagename": (
            f"Shipment Detail of {shipment.consignment_no}"
        ),
        "is_external_customer": is_external_customer(
            request.user
        ),
    }

    return render(
        request,
        "shipment_detail.html",
        context
    )



def search_consignment(request):
    """Search consignment page"""
    return render(request, 'search_consignment.html', {'pagename': 'Search Consignment'})


# ---------------------------
# Legacy Functions (Kept for compatibility)
# ---------------------------

def extract_dimensions_from_request(post_data):
    """Legacy function - redirects to extract_content_from_request for compatibility"""
    return extract_content_from_request(post_data)


def create_content_from_dimension(shipment, dimension):
    """Legacy function - redirects to create_content_from_data for compatibility"""
    return create_content_from_data(shipment, dimension)

# ---------------------------
# Bulk Operations & Reports
# ---------------------------

@login_required
@require_http_methods(["POST"])
def bulk_update_shipments(request):
    """Handle bulk updates for shipment fields via AJAX"""
    try:
        data = json.loads(request.body)
        changes = data.get('changes', {})

        if not changes:
            return JsonResponse({'success': False, 'error': 'No changes provided'})

        updated_count = 0
        errors = []

        for shipment_id, fields in changes.items():
            try:
                shipment = Shipment.objects.get(pk=shipment_id)

                # Update each field
                for field_name, value in fields.items():
                    if field_name == 'status':
                        # Validate status if STATUS_CHOICES exists
                        shipment.status = value

                    elif field_name == 'estimated_delivery_date':
                        if value:
                            try:
                                shipment.estimated_delivery_date = datetime.strptime(value, '%Y-%m-%d').date()
                            except ValueError:
                                errors.append(f'Invalid estimated delivery date for shipment {shipment_id}')
                                continue
                        else:
                            shipment.estimated_delivery_date = None

                    elif field_name == 'delivery_date':
                        if value:
                            try:
                                shipment.delivery_date = datetime.strptime(value, '%Y-%m-%d').date()
                            except ValueError:
                                errors.append(f'Invalid delivery date for shipment {shipment_id}')
                                continue
                        else:
                            shipment.delivery_date = None

                shipment.save()
                updated_count += 1

            except Shipment.DoesNotExist:
                errors.append(f'Shipment {shipment_id} not found')
            except Exception as e:
                errors.append(f'Error updating shipment {shipment_id}: {str(e)}')

        if errors:
            return JsonResponse({
                'success': False,
                'error': f'Some updates failed. {"; ".join(errors)}',
                'updated_count': updated_count
            })

        return JsonResponse({
            'success': True,
            'updated_count': updated_count,
            'message': f'Successfully updated {updated_count} shipments'
        })

    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Server error: {str(e)}'})


import csv
from main.models import Shipment



@login_required
def download_shipment_report(request):

    user = request.user

    # =========================================
    # INTERNAL USER CHECK
    # =========================================
    is_internal_user = user.role in [
        "Admin",
        "Operations",
        "Staff",
        "SuperAdmin",
    ]

    # =========================================
    # GET FILTERS
    # =========================================
    start_date = request.GET.get('start_date', '').strip()
    end_date = request.GET.get('end_date', '').strip()

    consignment_no = request.GET.get(
        'consignment_no', ''
    ).strip()

    consignor = request.GET.get(
        'consignor', ''
    ).strip()

    origin = request.GET.get(
        'origin', ''
    ).strip()

    consignee = request.GET.get(
        'consignee', ''
    ).strip()

    destination = request.GET.get(
        'destination', ''
    ).strip()

    vehicle_no = request.GET.get(
        'vehicle_no', ''
    ).strip()

    status = request.GET.get(
        'status', ''
    ).strip()

    customer_id = request.GET.get(
        'customers', ''
    ).strip()

    # =========================================
    # BASE QUERYSET
    # =========================================
    shipments = Shipment.objects.all()

    # =========================================
    # CUSTOMER LOGIN FILTER
    # =========================================
    if user.role == "Customer":

        shipments = shipments.filter(
            billto_customer=user.company_name
        )

    # =========================================
    # DATE FILTERS
    # =========================================
    if start_date:
        try:
            start_date_parsed = datetime.strptime(
                start_date,
                '%Y-%m-%d'
            ).date()

            shipments = shipments.filter(
                date__gte=start_date_parsed
            )

        except ValueError:
            pass

    if end_date:
        try:
            end_date_parsed = datetime.strptime(
                end_date,
                '%Y-%m-%d'
            ).date()

            shipments = shipments.filter(
                date__lte=end_date_parsed
            )

        except ValueError:
            pass

    # =========================================
    # CONSIGNMENT FILTER
    # =========================================
    if consignment_no:
        shipments = shipments.filter(
            consignment_no__icontains=consignment_no
        )

    # =========================================
    # CONSIGNOR FILTER
    # =========================================
    if consignor:
        shipments = shipments.filter(
            consignor_name__icontains=consignor
        )

    # =========================================
    # ORIGIN FILTER
    # =========================================
    if origin:
        shipments = shipments.filter(
            origin__icontains=origin
        )

    # =========================================
    # CONSIGNEE FILTER
    # =========================================
    if consignee:
        shipments = shipments.filter(
            consignee_name__icontains=consignee
        )

    # =========================================
    # DESTINATION FILTER
    # =========================================
    if destination:
        shipments = shipments.filter(
            destination__icontains=destination
        )

    # =========================================
    # VEHICLE FILTER
    # =========================================
    if vehicle_no:
        shipments = shipments.filter(
            vehicle_no__icontains=vehicle_no
        )

    # =========================================
    # STATUS FILTER
    # =========================================
    if status:
        shipments = shipments.filter(
            status=status
        )

    # =========================================
    # CUSTOMER FILTER
    # =========================================
    if customer_id:
        shipments = shipments.filter(
            billto_customer_id=customer_id
        )

    # =========================================
    # ORDERING
    # =========================================
    shipments = shipments.order_by(
        '-date',
        '-id'
    )

    # =========================================
    # CSV RESPONSE
    # =========================================
    filename = (
        f"shipment_report_"
        f"{timezone.localtime().strftime('%Y%m%d_%H%M%S')}.csv"
    )

    response = HttpResponse(
        content_type='text/csv; charset=utf-8'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{filename}"'
    )

    # UTF-8 BOM for proper Excel compatibility
    response.write('\ufeff')

    writer = csv.writer(response)

    # =========================================
    # HEADERS
    # =========================================
    headers = [
        'Consignment No',
        'Date',
        'Shipment Type',
        'Shipment Mode',
        'Payment Mode',
        'Vehicle Type',
        'Vehicle No',
        'Origin',
        'Origin Pin',
        'Destination',
        'Destination Pin',
        'Bill To Customer',
        'Consignor Name',
        'Consignor Address',
        'Consignor GST',
        'Consignor Contact',
        'Consignee Name',
        'Consignee Address',
        'Consignee GST',
        'Consignee Contact',
        'Invoice Ref No',
        'SO Number',
        'RO Number',
        'BOE Number',
        'E-Waybill No',
        'Additional Ref No',
        'Value',
        'Pack Type',
        'Total Quantity',
        'No. of Articles',
        'Actual Weight',
        'Charged Weight',
    ]

    # INTERNAL USERS ONLY
    if is_internal_user:
        headers.extend([
            'Freight',
            'Vendor Name',
        ])

    headers.extend([
        'Status',
        'Pickup Date',
        'Estimated Delivery Date',
        'Delivery Date',
        'Remarks',
        'POD Scan URL',
        'Created At',
        'Updated At',
    ])

    writer.writerow(headers)

    # =========================================
    # DATA ROWS
    # =========================================
    for s in shipments:

        # =====================================
        # DYNAMIC POD URL
        # =====================================
        pod_url = ''

        try:
            if s.pod_scan and s.pod_scan.name:

                pod_url = request.build_absolute_uri(
                    s.pod_scan.url
                )

        except (ValueError, AttributeError, OSError):
            pod_url = ''

        # =====================================
        # BASIC SHIPMENT DATA
        # =====================================
        row = [

            getattr(s, 'consignment_no', '') or '',

            s.date.strftime('%Y-%m-%d')
            if s.date else '',

            getattr(s, 'shipment_type', '') or '',

            getattr(s, 'shipment_mode', '') or '',

            getattr(s, 'payment_mode', '') or '',

            getattr(s, 'vehicle_type', '') or '',

            getattr(s, 'vehicle_no', '') or '',

            getattr(s, 'origin', '') or '',

            getattr(s, 'origin_pin', '') or '',

            getattr(s, 'destination', '') or '',

            getattr(s, 'destination_pin', '') or '',

            str(getattr(s, 'billto_customer', '') or ''),

            getattr(s, 'consignor_name', '') or '',

            getattr(s, 'consignor_address', '') or '',

            getattr(s, 'consignor_gst', '') or '',

            getattr(s, 'consignor_contact', '') or '',

            getattr(s, 'consignee_name', '') or '',

            getattr(s, 'consignee_address', '') or '',

            getattr(s, 'consignee_gst', '') or '',

            getattr(s, 'consignee_contact', '') or '',

            getattr(s, 'invoice_ref_number', '') or '',

            getattr(s, 'so_number', '') or '',

            getattr(s, 'ro_number', '') or '',

            getattr(s, 'boe_num', '') or '',

            getattr(s, 'ewaybill_number', '') or '',

            getattr(s, 'additional_ref_number', '') or '',

            getattr(s, 'value', 0) or 0,

            getattr(s, 'pack_type', '') or '',

            getattr(s, 'total_quantity', 0) or 0,

            getattr(s, 'no_article', 0) or 0,

            getattr(s, 'actual_weight', 0) or 0,

            getattr(s, 'charged_weight', 0) or 0,
        ]

        # =====================================
        # INTERNAL USER DATA
        # =====================================
        if is_internal_user:

            row.extend([

                getattr(s, 'freight', 0) or 0,

                str(getattr(s, 'vendor', '') or ''),

            ])

        # =====================================
        # COMMON SHIPMENT DATA
        # =====================================
        row.extend([

            getattr(s, 'status', '') or '',

            s.pickedup_date.strftime('%Y-%m-%d')
            if getattr(s, 'pickedup_date', None)
            else '',

            s.estimated_delivery_date.strftime('%Y-%m-%d')
            if getattr(s, 'estimated_delivery_date', None)
            else '',

            s.delivery_date.strftime('%Y-%m-%d')
            if getattr(s, 'delivery_date', None)
            else '',

            getattr(s, 'remark', '') or '',

            # DYNAMIC POD URL
            pod_url,

            s.created_at.strftime('%Y-%m-%d %H:%M:%S')
            if getattr(s, 'created_at', None)
            else '',

            s.updated_at.strftime('%Y-%m-%d %H:%M:%S')
            if getattr(s, 'updated_at', None)
            else '',

        ])

        writer.writerow(row)

    # =========================================
    # RETURN CSV
    # =========================================
    return response


def shipment_bulk_upload(request):
    """Bulk upload shipments from CSV/Excel"""
    if request.method == 'POST' and request.FILES.get('file'):
        file = request.FILES['file']
        ext = file.name.split('.')[-1].lower()

        try:
            if ext == 'csv':
                df = pd.read_csv(file)
            elif ext in ['xls', 'xlsx']:
                df = pd.read_excel(file)
            else:
                return HttpResponse("Unsupported file format", status=400)
        except Exception as e:
            return HttpResponse(f"Error reading file: {str(e)}", status=400)

        generated_data = []
        for index, row in df.iterrows():
            try:
                # Process customer lookup
                customer_id = str(row['billto_customer']).strip() if pd.notnull(row.get('billto_customer')) else None
                billto_customer = None
                if customer_id:
                    billto_customer = CustomerMaster.objects.filter(customer_id=customer_id).first()
                    if not billto_customer:
                        return HttpResponse(
                            f"Row {index + 1} failed: Customer with ID '{customer_id}' not found",
                            status=400
                        )

                # Create shipment
                shipment = Shipment(
                    date=parse_date(str(row['date'])) if pd.notnull(row['date']) else None,
                    freight=float(row['freight']),
                    payment_mode=row['payment_mode'],
                    shipment_type=row['shipment_type'],
                    billto_customer=billto_customer,
                    origin=row['origin'],
                    origin_pin=str(row['origin_pin']),
                    destination=row['destination'],
                    destination_pin=str(row['destination_pin']),
                    vehicle_no=row['vehicle_no'],
                    driver_details=row['driver_details'],
                    consignor_name=row['consignor_name'],
                    consignor_address=row['consignor_address'],
                    consignor_gst=row.get('consignor_gst', ''),
                    consignor_contact=str(row['consignor_contact']),
                    consignee_name=row['consignee_name'],
                    consignee_address=row['consignee_address'],
                    consignee_gst=row.get('consignee_gst', ''),
                    consignee_contact=str(row['consignee_contact']),
                    invoice_ref_number=row['invoice_ref_number'],
                    ewaybill_number=row.get('ewaybill_number', ''),
                    value=float(row['value']),
                    no_article=int(row.get('no_article', 0)),
                    actual_weight=float(row.get('actual_weight', 0)),
                    charged_weight=float(row.get('charged_weight', 0)),
                    pack_type=row.get('pack_type', 'NA'),
                    status=row.get('status', 'Booked'),
                    estimated_delivery_date=parse_date(str(row.get('estimated_delivery_date'))) if pd.notnull(
                        row.get('estimated_delivery_date')) else None,
                    delivery_date=parse_date(str(row.get('delivery_date'))) if pd.notnull(
                        row.get('delivery_date')) else None
                )
                shipment.save()

                generated_data.append({
                    'invoice_ref_number': shipment.invoice_ref_number,
                    'consignment_no': shipment.consignment_no,
                    'date': shipment.date,
                    'origin': shipment.origin,
                    'destination': shipment.destination,
                    'freight': shipment.freight
                })

            except Exception as e:
                return HttpResponse(f"Row {index + 1} failed: {str(e)}", status=500)

        # Return CSV with generated data
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="uploaded_shipments.csv"'
        writer = csv.DictWriter(response, fieldnames=[
            'invoice_ref_number', 'consignment_no', 'date', 'origin', 'destination', 'freight'
        ])
        writer.writeheader()
        writer.writerows(generated_data)
        return response

    return render(request, 'shipment_bulk_upload.html', {'pagename': 'Bulk Upload'})


# ---------------------------
# Content Management
# ---------------------------

def update_content(request, consignment_no):
    """Update content/boxes for a shipment"""
    shipment = get_object_or_404(Shipment, consignment_no=consignment_no)

    if hasattr(shipment, 'boxes'):
        queryset = shipment.boxes.all()
    else:
        queryset = Content.objects.filter(shipment=shipment)

    # Restrict editing if shipment not Booked
    if shipment.status != "Booked":
        messages.error(request, "Shipment is In-Transit. You cannot update the details.")
        return redirect("shipment_detail", pk=shipment.pk)

    ContentFormSet = modelformset_factory(Content, form=ContentForm, extra=0, can_delete=True)

    if request.method == 'POST':
        formset = ContentFormSet(request.POST, queryset=queryset)

        if formset.is_valid():
            instances = formset.save(commit=False)

            # Enforce FTL rule: only 1 box allowed
            if shipment.shipment_type in ["FTL", "FTL-RTO", "FTL-APT", "FTL-NOR"]:
                total_forms = sum(1 for f in formset.cleaned_data if not f.get("DELETE", False))
                if total_forms > 1:
                    messages.error(request, "FTL shipment can only have 1 content/box.")
                    return redirect('update_content', consignment_no=consignment_no)

            # Save instances
            for instance in instances:
                if not instance.pk:
                    instance.shipment = shipment
                instance.save()

            # Delete removed objects
            for obj in formset.deleted_objects:
                obj.delete()

            # Recalculate shipment summary fields
            if hasattr(shipment, 'update_weights_and_articles'):
                shipment.update_weights_and_articles()
            elif hasattr(shipment, 'update_calculated_fields'):
                shipment.update_calculated_fields()

            messages.success(request, "Boxes updated successfully.")
            return redirect('update_content', consignment_no=consignment_no)
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        formset = ContentFormSet(queryset=queryset)

    return render(request, 'update_content.html', {
        'shipment': shipment,
        'formset': formset,
        'pagename': f'Update Box Details for Shipment - {consignment_no}',
    })


# Keep all remaining functions exactly as they were in your original file...
# (POD functions, tracking functions, manifest functions, etc.)

# ---------------------------
# Label, Notes, POD (Updated with QR Codes)
# ---------------------------

def print_label(request):
    """Print labels page"""
    return render(request, 'shipment_print_label.html', {'pagename': 'Print Labels'})


def download_labels(request):
    """Generate and download shipping labels"""
    if request.method == 'POST':
        consignment_input = request.POST.get('consignments')
        consignment_numbers = consignment_input.strip().split()
        shipments = Shipment.objects.filter(consignment_no__in=consignment_numbers)

        buffer = BytesIO()
        width, height = 5 * inch, 4 * inch
        p = canvas.Canvas(buffer, pagesize=(width, height))

        for shipment in shipments:
            for i in range(getattr(shipment, 'no_article', 1)):
                y = height - 15 * mm
                p.setFont("Helvetica-Bold", 10)
                p.drawString(10 * mm, y, "FROM:")
                y -= 5 * mm
                p.setFont("Helvetica", 9)
                p.drawString(10 * mm, y, getattr(shipment, 'consignor_name', ''))
                y -= 5 * mm
                p.drawString(10 * mm, y, getattr(shipment, 'consignor_address', '')[:60])
                y -= 5 * mm
                p.drawString(10 * mm, y, f"Ph: {getattr(shipment, 'consignor_contact', '')}")
                y -= 10 * mm
                p.setFont("Helvetica-Bold", 10)
                p.drawString(10 * mm, y, "TO:")
                y -= 5 * mm
                p.setFont("Helvetica", 9)
                p.drawString(10 * mm, y, getattr(shipment, 'consignee_name', ''))
                y -= 5 * mm
                p.drawString(10 * mm, y, getattr(shipment, 'consignee_address', '')[:60])
                y -= 5 * mm
                p.drawString(10 * mm, y, f"Ph: {getattr(shipment, 'consignee_contact', '')}")
                y -= 10 * mm
                p.setFont("Helvetica", 9)
                p.drawString(10 * mm, y, f"Consignment No: {shipment.consignment_no}")
                y -= 5 * mm
                p.drawString(10 * mm, y, f"Package: {i + 1} of {getattr(shipment, 'no_article', 1)}")
                y -= 20 * mm

                # Add barcode
                try:
                    barcode = code128.Code128(shipment.consignment_no, barHeight=15 * mm, barWidth=0.5)
                    barcode.drawOn(p, 10 * mm, y)
                except Exception as e:
                    logger.error(f"Error generating barcode: {e}")

                p.showPage()

        p.save()
        buffer.seek(0)
        return HttpResponse(buffer, content_type='application/pdf',
                            headers={'Content-Disposition': 'attachment; filename="shipment_labels.pdf"'})

    return HttpResponse("Only POST method allowed.")


CONSIGNMENT_COPY_CHOICES = {
    'CONSIGNOR': 'CONSIGNOR COPY',
    'CONSIGNEE': 'CONSIGNEE COPY',
    'POD': 'POD COPY',
    'DRIVER': 'DRIVER COPY',
    'ACCOUNTS': 'ACCOUNTS COPY',
}

DEFAULT_CONSIGNMENT_COPIES = [
    'CONSIGNOR',
    'CONSIGNEE',
    'POD',
]


def consignment_note(request):
    """Consignment notes download page."""

    return render(
        request,
        'consignment_notes.html',
        {
            'pagename': 'Download Consignment Notes',
        }
    )


# ============================================================
# GENERATE CONSIGNMENT NOTES
# ============================================================

def generate_consignment_notes(request):
    """
    Generate Consignment Notes with selected copies.

    Supported copies:
        1. Consignor Copy
        2. Consignee Copy
        3. POD Copy
        4. Driver Copy
        5. Accounts Copy

    Supports:
        - Multiple consignment numbers
        - Space separated numbers
        - Comma separated numbers
        - Newline separated numbers
        - Dynamic company details
        - QR code generation
        - PDF download
        - HTML preview
    """

    # --------------------------------------------------------
    # GET CONSIGNMENT NUMBERS
    # --------------------------------------------------------

    consignment_input = request.GET.get(
        'consignments',
        ''
    ).strip()

    if not consignment_input:

        return HttpResponse(
            'Please provide at least one consignment number.',
            status=400
        )

    # Support spaces, commas, semicolons and new lines
    consignment_nos = list(dict.fromkeys(
        re.split(r'[\s,;]+', consignment_input)
    ))

    consignment_nos = [
        number.strip()
        for number in consignment_nos
        if number.strip()
    ]

    if not consignment_nos:

        return HttpResponse(
            'No valid consignment numbers provided.',
            status=400
        )

    # --------------------------------------------------------
    # GET SELECTED COPIES
    # --------------------------------------------------------

    selected_copies = request.GET.getlist('copies')

    # Default copies when none are selected
    if not selected_copies:

        selected_copies = DEFAULT_CONSIGNMENT_COPIES.copy()

    # Remove invalid and duplicate copy selections
    selected_copies = list(dict.fromkeys(
        copy for copy in selected_copies
        if copy in CONSIGNMENT_COPY_CHOICES
    ))

    if not selected_copies:

        return HttpResponse(
            'Please select at least one valid consignment copy.',
            status=400
        )

    # Convert selected values into printable labels
    copy_labels = [
        CONSIGNMENT_COPY_CHOICES[copy]
        for copy in selected_copies
    ]

    # --------------------------------------------------------
    # GET SHIPMENTS
    # --------------------------------------------------------

    shipments_queryset = (
        Shipment.objects
        .select_related('user_company')
        .prefetch_related('boxes')
        .filter(
            consignment_no__in=consignment_nos
        )
    )

    # Preserve the order entered by the user
    shipments_queryset = shipments_queryset.order_by(
        Case(
            *[
                When(
                    consignment_no=number,
                    then=position
                )
                for position, number in enumerate(consignment_nos)
            ],
            default=len(consignment_nos),
            output_field=IntegerField()
        )
    )

    shipments = list(shipments_queryset)

    if not shipments:

        return HttpResponse(
            'No shipments found for the supplied consignment numbers.',
            status=404
        )

    # --------------------------------------------------------
    # CHECK MISSING CONSIGNMENT NUMBERS
    # --------------------------------------------------------

    found_numbers = {
        shipment.consignment_no
        for shipment in shipments
    }

    missing_numbers = [
        number
        for number in consignment_nos
        if number not in found_numbers
    ]

    # --------------------------------------------------------
    # COMPANY INFORMATION
    # --------------------------------------------------------

    company = shipments[0].user_company

    if not company:

        return HttpResponse(
            'Company information is not assigned to this shipment.',
            status=400
        )

    # --------------------------------------------------------
    # GENERATE TRACKING QR CODES
    # --------------------------------------------------------

    tracking_base_url = (
        request.build_absolute_uri('/')
        .rstrip('/')
    )

    for shipment in shipments:

        shipment.qr_code_data = generate_tracking_qr_code(
            shipment.consignment_no,
            tracking_base_url
        )

    # --------------------------------------------------------
    # TEMPLATE CONTEXT
    # --------------------------------------------------------

    context = {

        'shipments': shipments,

        'company': company,

        'copy_labels': copy_labels,

        'selected_copies': selected_copies,

        'consignment_numbers': consignment_nos,

        'missing_numbers': missing_numbers,

        'total_shipments': len(shipments),

        'total_copies': len(copy_labels),

        'total_pages': len(shipments) * len(copy_labels),

    }

    template_path = 'consignment_notes_pdf.html'

    # --------------------------------------------------------
    # RENDER HTML
    # --------------------------------------------------------

    try:

        template = get_template(template_path)

        html = template.render(
            context,
            request=request
        )

    except Exception:

        logger.exception(
            'Error rendering consignment note template.'
        )

        return HttpResponse(
            'Unable to render consignment note template.',
            status=500
        )

    # --------------------------------------------------------
    # PDF GENERATION
    # --------------------------------------------------------

    if request.GET.get('pdf') == 'yes':

        try:

            result = io.BytesIO()

            pdf = pisa.CreatePDF(
                io.BytesIO(
                    html.encode('UTF-8')
                ),
                dest=result,
                encoding='UTF-8'
            )

            if pdf.err:

                logger.error(
                    'Consignment note PDF generation failed.'
                )

                return HttpResponse(
                    'PDF generation failed. Please check the template.',
                    status=500
                )

            response = HttpResponse(
                result.getvalue(),
                content_type='application/pdf'
            )

            response['Content-Disposition'] = (
                'attachment; '
                'filename="consignment_notes.pdf"'
            )

            response['Content-Length'] = len(
                result.getvalue()
            )

            return response

        except Exception:

            logger.exception(
                'Error generating consignment note PDF.'
            )

            return HttpResponse(
                'Unable to generate consignment note PDF.',
                status=500
            )

    # --------------------------------------------------------
    # HTML PREVIEW
    # --------------------------------------------------------

    return render(
        request,
        template_path,
        context
    )

# ---------------------------
# POD Uploads
# ---------------------------

def pod_upload_search(request):
    """POD upload search page"""
    if request.method == 'POST':
        consignment_no = request.POST.get('consignment_no')
        try:
            shipment = Shipment.objects.get(consignment_no=consignment_no)
            return redirect('pod_upload', pk=shipment.pk)
        except Shipment.DoesNotExist:
            messages.error(request, 'Consignment not found.')
    return render(request, 'pod_upload_search.html', {'pagename': "POD Upload"})


@login_required
def pod_upload(request, pk):
    shipment = get_object_or_404(Shipment, pk=pk)

    form = PODUploadForm(
        request.POST or None,
        request.FILES or None,
        instance=shipment,
        company=shipment.user_company,
    )

    if request.method == 'POST':
        action = request.POST.get('action')

        if action not in ['full', 'partial']:
            messages.error(request, 'Invalid delivery action.')

        elif form.is_valid():
            # Resolve the correct status code from DropdownMaster.
            status_name = (
                'Delivered' if action == 'full'
                else 'Partially Delivered'
            )

            status_record = DropdownMaster.objects.filter(
                category='SHIPMENT_STATUS',
                name__iexact=status_name,
                is_active=True,
            ).filter(
                Q(user_company=shipment.user_company) |
                Q(user_company__isnull=True)
            ).order_by(
                '-user_company_id'
            ).first()

            if not status_record:
                messages.error(
                    request,
                    f'{status_name} status is missing from DropdownMaster.'
                )
            else:
                shipment = form.save(commit=False)
                shipment.status = status_record.code
                shipment.save()

                messages.success(
                    request,
                    f'Shipment updated to {status_name}.'
                )

                return redirect(
                    'shipment_detail',
                    pk=shipment.pk
                )

    return render(request, 'pod_upload_form.html', {
        'form': form,
        'shipment': shipment,
        'pagename': 'POD Upload',
    })

# ---------------------------
# Tracking (Enhanced with QR Codes)
# ---------------------------

def consignment_tracking(request):
    """Consignment tracking page"""
    return render(request, 'consignment_tracking.html')


def bulk_tracking(request):
    """Internal bulk tracking view for authenticated users"""
    consignment_nos = request.GET.get('consignments', '').strip()
    shipments = []

    if consignment_nos:
        # Clean and split consignment numbers
        consignment_list = [
            cn.strip() for cn in
            consignment_nos.replace(',', ' ').replace('\n', ' ').split()
            if cn.strip()
        ]

        # Filter shipments based on user permissions
        if request.user.is_authenticated:
            if hasattr(request.user, 'usertype') and request.user.usertype == "Internal":
                shipments = Shipment.objects.filter(consignment_no__in=consignment_list)
            else:
                # External users can only see their own shipments
                shipments = Shipment.objects.filter(
                    consignment_no__in=consignment_list,
                    billto_customer=getattr(request.user, 'company_name', None)
                )
        else:
            # For unauthenticated users, redirect to public tracking
            return redirect('public_tracking')

    # Generate QR codes for tracking
    tracking_base_url = request.build_absolute_uri('/').rstrip('/')
    for shipment in shipments:
        shipment.tracking_qr_code = generate_tracking_qr_code(
            shipment.consignment_no,
            tracking_base_url
        )

    return render(request, 'bulk_tracking.html', {
        'shipments': shipments,
        'pagename': 'Bulk Consignment Tracking',
        'search_query': consignment_nos,
    })


def public_tracking(request):
    """Public tracking page - entry point for customers"""
    return render(request, 'public_tracking.html', {
        'pagename': 'Track Your Shipment'
    })


def public_tracking_status(request):
    """Public tracking results - shows shipment status to anyone"""
    consignment_nos = request.GET.get('consignments', '').strip()
    shipments = []

    if consignment_nos:
        # Clean and split consignment numbers
        consignment_list = [
            cn.strip() for cn in
            consignment_nos.replace(',', ' ').replace('\n', ' ').split()
            if cn.strip()
        ]

        # Public access - show basic tracking info only
        shipments = Shipment.objects.filter(
            consignment_no__in=consignment_list
        ).select_related()

        # Generate QR codes for public sharing
        tracking_base_url = request.build_absolute_uri('/').rstrip('/')
        for shipment in shipments:
            shipment.public_qr_code = generate_tracking_qr_code(
                shipment.consignment_no,
                tracking_base_url
            )

    return render(request, 'public_tracking.html', {
        'shipments': shipments,
        'search_query': consignment_nos,
        'pagename': 'Shipment Tracking Results'
    })


def single_shipment_tracking(request, consignment_no):
    """Direct tracking URL for individual shipments"""
    try:
        shipment = get_object_or_404(Shipment, consignment_no=consignment_no)

        # Generate QR code
        tracking_base_url = request.build_absolute_uri('/').rstrip('/')
        shipment.public_qr_code = generate_tracking_qr_code(
            shipment.consignment_no,
            tracking_base_url
        )

        return render(request, 'single_tracking.html', {
            'shipment': shipment,
            'pagename': f'Tracking - {consignment_no}'
        })
    except:
        return render(request, 'public_tracking.html', {
            'error': f'Shipment {consignment_no} not found',
            'pagename': 'Shipment Not Found'
        })


def tracking_api(request, consignment_no):
    """API endpoint for tracking data - Returns JSON response"""
    try:
        shipment = get_object_or_404(Shipment, consignment_no=consignment_no)

        data = {
            'consignment_no': shipment.consignment_no,
            'status': getattr(shipment, 'status', ''),
            'date': shipment.date.strftime('%d %b %Y') if shipment.date else None,
            'origin': getattr(shipment, 'origin', ''),
            'destination': getattr(shipment, 'destination', ''),
            'estimated_delivery': shipment.estimated_delivery_date.strftime(
                '%d %b %Y') if getattr(shipment, 'estimated_delivery_date', None) else None,
            'delivery_date': shipment.delivery_date.strftime('%d %b %Y') if getattr(shipment, 'delivery_date',
                                                                                    None) else None,
            'vehicle_no': getattr(shipment, 'vehicle_no', ''),
            'driver_details': getattr(shipment, 'driver_details', ''),
        }

        return JsonResponse({
            'success': True,
            'data': data
        })
    except:
        return JsonResponse({
            'success': False,
            'error': 'Shipment not found'
        }, status=404)


# ---------------------------
# Manifest Management
# ---------------------------
def create_manifest(request):
    """Create new manifest"""

    if request.method == 'POST':

        form = ManifestForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():

            try:
                manifest = form.save(commit=False)

                manifest.total_freight = (
                    form.cleaned_data.get(
                        'total_freight_calculated', 0
                    )
                )

                manifest.balance_freight = (
                    form.cleaned_data.get(
                        'balance_freight_calculated', 0
                    )
                )

                manifest.total_articles = (
                    form.cleaned_data.get(
                        'total_articles_calculated', 0
                    )
                )

                manifest.save()
                form.save_m2m()

                manifest.calculate_totals()
                manifest.save()

                if manifest.vendor_name:
                    VendorPayable.objects.get_or_create(
                        manifest=manifest,
                        defaults={
                            'vendor': manifest.vendor_name,
                            'payment_date': manifest.created_at.date(),
                            'amount': manifest.total_freight,
                            'status': 'PENDING',
                        }
                    )

                messages.success(
                    request,
                    f'Manifest {manifest.manifest_id} created successfully!'
                )

                return redirect('manifest_list')

            except Exception as e:
                messages.error(
                    request,
                    f'Error creating manifest: {str(e)}'
                )

        else:
            messages.error(
                request,
                'Please correct the errors below.'
            )

    else:
        form = ManifestForm(user=request.user)

    return render(
        request,
        'manifest_create.html',
        {
            'form': form,
            'pagename': 'Create Manifest'
        }
    )


def manifest_detail(request, pk):
    """Show manifest detail"""
    manifest = get_object_or_404(Manifest, pk=pk)
    shipments = manifest.shipments.all()
    total_articles = sum(getattr(s, 'no_article', 0) for s in shipments)


    return render(request, 'manifest_detail.html', {
        'manifest': manifest,
        'total_articles': total_articles,
    })

def manifest_pdf(request, pk):
    """Generate manifest PDF"""
    manifest = get_object_or_404(Manifest, pk=pk)
    template_path = 'manifest_pdf_template.html'
    context = {'manifest': manifest, 'shipments': manifest.shipments.all()}

    template = get_template(template_path)
    html = template.render(context)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="manifest_{getattr(manifest, "manifest_id", pk)}.pdf"'

    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('PDF generation failed.')
    return response

@login_required
def manifest_list(request):
    """Display list of manifests with filtering"""
    manifests = Manifest.objects.all().order_by('-created_at')

    # Apply filters
    search = request.GET.get('search')
    vehicle = request.GET.get('vehicle')
    vendor = request.GET.get('vendor')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    print(f"\n=== FILTER DEBUG ===")
    print(f"Search: {search}")
    print(f"Vehicle: {vehicle}")
    print(f"Vendor: {vendor}")
    print(f"Date From: {date_from}")
    print(f"Date To: {date_to}")

    if search:
        manifests = manifests.filter(manifest_id__icontains=search)
        print(f"✅ Applied search filter: manifest_id contains '{search}'")

    if vehicle:
        manifests = manifests.filter(vehicle_no__icontains=vehicle)
        print(f"✅ Applied vehicle filter: vehicle_no contains '{vehicle}'")

    if vendor:
        # Check your Manifest model structure for vendor field
        # Try multiple possible field lookups for vendor:

        try:
            # Option 1: If vendor_name is a ForeignKey to Vendor model
            manifests = manifests.filter(vendor_name__name__icontains=vendor)
            print(f"✅ Applied vendor filter (FK name): vendor_name__name contains '{vendor}'")
        except:
            try:
                # Option 2: If vendor_name is a ForeignKey with different field name
                manifests = manifests.filter(vendor_name__vendor_name__icontains=vendor)
                print(f"✅ Applied vendor filter (FK vendor_name): vendor_name__vendor_name contains '{vendor}'")
            except:
                try:
                    # Option 3: If vendor_name is a CharField
                    manifests = manifests.filter(vendor_name__icontains=vendor)
                    print(f"✅ Applied vendor filter (CharField): vendor_name contains '{vendor}'")
                except Exception as e:
                    print(f"❌ Vendor filter failed: {str(e)}")
                    # Print available fields for debugging
                    print(f"Available Manifest fields: {[f.name for f in Manifest._meta.fields]}")

    if date_from:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            manifests = manifests.filter(created_at__date__gte=from_date)
            print(f"✅ Applied date_from filter: created_at >= {from_date}")
        except ValueError as e:
            print(f"❌ Date from filter error: {e}")

    if date_to:
        try:
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            manifests = manifests.filter(created_at__date__lte=to_date)
            print(f"✅ Applied date_to filter: created_at <= {to_date}")
        except ValueError as e:
            print(f"❌ Date to filter error: {e}")

    print(f"Final query count: {manifests.count()}")
    print(f"=== END FILTER DEBUG ===\n")

    context = {
        'manifests': manifests,
        'pagename': 'Manifest List'
    }
    return render(request, 'manifest_list.html', context)


try:
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill

    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False

@login_required
def manifest_report_download(request):
    manifests = Manifest.objects.select_related('vendor_name').all()

    # Apply same filters as manifest_list view
    search = request.GET.get('search')
    vehicle = request.GET.get('vehicle')
    vendor = request.GET.get('vendor')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    report_format = request.GET.get('format', 'csv')

    if search:
        manifests = manifests.filter(manifest_id__icontains=search)

    if vehicle:
        manifests = manifests.filter(vehicle_no__icontains=vehicle)

    if vendor:
        manifests = manifests.filter(vendor_name__vendor_code__icontains=vendor)

    if date_from:
        try:
            start_date_parsed = datetime.strptime(date_from, '%Y-%m-%d').date()
            manifests = manifests.filter(created_at__date__gte=start_date_parsed)
        except ValueError:
            pass

    if date_to:
        try:
            end_date_parsed = datetime.strptime(date_to, '%Y-%m-%d').date()
            manifests = manifests.filter(created_at__date__lte=end_date_parsed)
        except ValueError:
            pass

    manifests = manifests.order_by('-created_at')

    if report_format == 'excel' and EXCEL_AVAILABLE:
        return generate_excel_report(manifests, request)
    else:
        return generate_csv_report(manifests, request)


from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
def generate_excel_report(manifests, request):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'manifest_report_{timestamp}.xlsx'

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Manifest Report'

    # Header styling
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='2C3E50', end_color='2C3E50', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center')

    # Enhanced Headers with new fields
    headers = [
        'Manifest ID', 'Created Date', 'Consignment Numbers', 'Total Articles',
        'Base Freight (₹)', 'Additional Freight (₹)', 'Total Freight (₹)',
        'Advance Amount (₹)', 'Balance Freight (₹)', 'Origin Branch',
        'Destination Branch', 'Vehicle Number', 'Vendor Code', 'Vendor Name',
        'Driver Name', 'Driver Contact'
    ]

    # Apply header styling
    for col, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Data rows with enhanced information
    for row, manifest in enumerate(manifests, 2):
        # Get consignment numbers from related shipments
        try:
            if hasattr(manifest, 'shipments') and manifest.shipments.exists():
                consignment_numbers = ", ".join([
                    shipment.consignment_no
                    for shipment in manifest.shipments.all()
                    if shipment.consignment_no
                ])
            else:
                consignment_numbers = "No Shipments"
        except Exception as e:
            consignment_numbers = "Error fetching shipments"
            print(f"Error getting consignments for manifest {manifest.id}: {e}")

        # Get vendor name (handle different vendor field structures)
        try:
            if manifest.vendor_name:
                if hasattr(manifest.vendor_name, 'name'):
                    vendor_name = manifest.vendor_name.name
                elif hasattr(manifest.vendor_name, 'vendor_name'):
                    vendor_name = manifest.vendor_name.vendor_name
                else:
                    vendor_name = str(manifest.vendor_name)
            else:
                vendor_name = "Not Assigned"
        except Exception as e:
            vendor_name = "Error fetching vendor"
            print(f"Error getting vendor for manifest {manifest.id}: {e}")

        # Get vendor code
        try:
            if manifest.vendor_name and hasattr(manifest.vendor_name, 'vendor_code'):
                vendor_code = manifest.vendor_name.vendor_code
            else:
                vendor_code = "N/A"
        except Exception:
            vendor_code = "N/A"

        # Get additional freight (handle if field doesn't exist)
        try:
            additional_freight = float(manifest.additional_freight or 0)
        except (AttributeError, TypeError):
            additional_freight = 0.0

        # Get base freight (handle if field doesn't exist)
        try:
            if hasattr(manifest, 'base_freight'):
                base_freight = float(manifest.base_freight or 0)
            else:
                # Calculate base freight as total - additional if base_freight doesn't exist
                total_freight = float(manifest.total_freight or 0)
                base_freight = total_freight - additional_freight
        except (AttributeError, TypeError):
            base_freight = 0.0

        # Calculate balance freight
        try:
            total_freight = float(manifest.total_freight or 0)
            advance_amount = float(manifest.advance_amount or 0)
            balance_freight = total_freight - advance_amount
        except (AttributeError, TypeError):
            balance_freight = 0.0

        # Prepare data row
        data = [
            manifest.manifest_id or 'N/A',
            manifest.created_at.strftime('%d-%m-%Y %H:%M'),
            consignment_numbers,
            manifest.total_articles or 0,
            base_freight,
            additional_freight,
            float(manifest.total_freight or 0),
            float(manifest.advance_amount or 0),
            balance_freight,
            manifest.origin_branch or 'Not Set',
            manifest.destination_branch or 'Not Set',
            manifest.vehicle_no or 'Not Assigned',
            vendor_code,
            vendor_name,
            manifest.driver_name or 'Not Assigned',
            manifest.driver_contact or 'Not Provided'
        ]

        # Write data to cells
        for col, value in enumerate(data, 1):
            cell = worksheet.cell(row=row, column=col, value=value)

            # Apply special formatting for certain columns
            if col in [5, 6, 7, 8, 9]:  # Freight amount columns
                cell.number_format = '₹#,##0.00'
            elif col == 2:  # Date column
                cell.alignment = Alignment(horizontal='center')
            elif col == 3:  # Consignment numbers column
                cell.alignment = Alignment(wrap_text=True, vertical='top')

    # Enhanced column width adjustment
    column_widths = {
        'A': 15,  # Manifest ID
        'B': 18,  # Created Date
        'C': 40,  # Consignment Numbers (wider for multiple numbers)
        'D': 12,  # Total Articles
        'E': 15,  # Base Freight
        'F': 18,  # Additional Freight
        'G': 15,  # Total Freight
        'H': 16,  # Advance Amount
        'I': 16,  # Balance Freight
        'J': 18,  # Origin Branch
        'K': 20,  # Destination Branch
        'L': 15,  # Vehicle Number
        'M': 12,  # Vendor Code
        'N': 20,  # Vendor Name
        'O': 18,  # Driver Name
        'P': 15,  # Driver Contact
    }

    # Apply column widths
    for column_letter, width in column_widths.items():
        worksheet.column_dimensions[column_letter].width = width

    # Add some styling improvements
    for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
        for cell in row:
            # Add border to all data cells
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            cell.border = thin_border

            # Alternate row coloring
            if cell.row % 2 == 0:
                cell.fill = PatternFill(start_color='F8F9FA', end_color='F8F9FA', fill_type='solid')

    # Add summary row at the end
    if manifests:
        summary_row = worksheet.max_row + 2

        # Summary headers
        worksheet.cell(row=summary_row, column=1, value='SUMMARY').font = Font(bold=True)
        worksheet.cell(row=summary_row + 1, column=1, value='Total Manifests:')
        worksheet.cell(row=summary_row + 1, column=2, value=len(manifests))

        worksheet.cell(row=summary_row + 2, column=1, value='Total Articles:')
        total_articles = sum([manifest.total_articles or 0 for manifest in manifests])
        worksheet.cell(row=summary_row + 2, column=2, value=total_articles)

        worksheet.cell(row=summary_row + 3, column=1, value='Total Freight Amount:')
        total_freight_sum = sum([float(manifest.total_freight or 0) for manifest in manifests])
        worksheet.cell(row=summary_row + 3, column=2, value=total_freight_sum).number_format = '₹#,##0.00'

        worksheet.cell(row=summary_row + 4, column=1, value='Total Advance Amount:')
        total_advance_sum = sum([float(manifest.advance_amount or 0) for manifest in manifests])
        worksheet.cell(row=summary_row + 4, column=2, value=total_advance_sum).number_format = '₹#,##0.00'

    workbook.save(response)
    return response



from django.db import transaction
from django.core.exceptions import ValidationError
import logging
from .models import Manifest, Shipment
from .forms import ManifestForm

logger = logging.getLogger(__name__)


# ============================================================
# UPDATE MANIFEST
# ============================================================

@login_required
@transaction.atomic
def manifest_update(request, pk):
    """
    Update an existing manifest.

    Features:
    1. Only existing manifest LRs are displayed.
    2. Vendor Payable synchronization.
    3. Existing payment transactions are preserved.
    4. Prevents payable reduction below paid amount.
    5. Recalculates freight and article totals.
    6. Tracks manifest changes.
    """

    manifest = get_object_or_404(Manifest, pk=pk)

    print("\n=== MANIFEST UPDATE REQUEST ===")
    print(f"Manifest: {manifest.manifest_id}")
    print(f"Method: {request.method}")

    # ============================================================
    # POST REQUEST
    # ============================================================

    if request.method == 'POST':

        form = ManifestForm(
            request.POST,
            request.FILES,
            instance=manifest,
            user=request.user
        )

        if form.is_valid():

            try:

                # ====================================================
                # CAPTURE OLD VALUES
                # ====================================================

                old_values = {
                    'vendor_name': (
                        str(manifest.vendor_name)
                        if manifest.vendor_name else None
                    ),
                    'vehicle_no': manifest.vehicle_no,
                    'driver_name': manifest.driver_name,
                    'driver_contact': manifest.driver_contact,
                    'origin_branch': manifest.origin_branch,
                    'destination_branch': manifest.destination_branch,

                    'base_freight': float(
                        manifest.base_freight or 0
                    ),

                    'additional_freight': float(
                        manifest.additional_freight or 0
                    ),

                    'total_freight': float(
                        manifest.total_freight or 0
                    ),

                    'advance_amount': float(
                        manifest.advance_amount or 0
                    ),

                    'total_articles': manifest.total_articles or 0,

                    'document': (
                        manifest.document.name
                        if manifest.document else None
                    ),

                    'shipments_count': manifest.shipments.count(),
                }

                # ====================================================
                # CAPTURE EXISTING VENDOR PAYABLE
                # ====================================================

                try:

                    vendor_payable = (
                        VendorPayable.objects
                        .select_for_update()
                        .get(manifest=manifest)
                    )

                except VendorPayable.DoesNotExist:

                    vendor_payable = None

                # ====================================================
                # SAVE MANIFEST
                # ====================================================

                updated_manifest = form.save(commit=False)

                base_freight = (
                    form.cleaned_data.get('base_freight') or 0
                )

                additional_freight = (
                    form.cleaned_data.get('additional_freight') or 0
                )

                updated_manifest.base_freight = base_freight

                updated_manifest.additional_freight = (
                    additional_freight
                )

                updated_manifest.total_freight = (
                    base_freight + additional_freight
                )

                updated_manifest.save()

                # ====================================================
                # SAVE SHIPMENT RELATIONSHIPS
                # ====================================================

                form.save_m2m()

                # ====================================================
                # RECALCULATE MANIFEST TOTALS
                # ====================================================

                updated_manifest.calculate_totals()
                updated_manifest.save()

                print("Manifest totals recalculated.")
                print(
                    f"Total Freight: "
                    f"{updated_manifest.total_freight}"
                )

                # ====================================================
                # VENDOR PAYABLE SYNCHRONIZATION
                # ====================================================

                if updated_manifest.vendor_name:

                    if vendor_payable:

                        new_payable_amount = (
                            updated_manifest.total_freight
                        )

                        total_paid = (
                            vendor_payable.amount_paid or 0
                        )

                        # Prevent payable reduction below paid amount

                        if new_payable_amount < total_paid:

                            raise ValidationError(
                                (
                                    f"Manifest total freight "
                                    f"₹{new_payable_amount:,.2f} "
                                    f"cannot be less than the amount "
                                    f"already paid "
                                    f"₹{total_paid:,.2f}."
                                )
                            )

                        # Update existing payable

                        vendor_payable.vendor = (
                            updated_manifest.vendor_name
                        )

                        vendor_payable.amount = (
                            new_payable_amount
                        )

                        vendor_payable.save(
                            update_fields=[
                                'vendor',
                                'amount',
                                'updated_at'
                            ]
                        )

                        vendor_payable.update_status()

                        print(
                            "Vendor Payable synchronized:",
                            vendor_payable.payment_id
                        )

                    else:

                        # Create payable if it does not exist

                        VendorPayable.objects.create(
                            manifest=updated_manifest,
                            vendor=updated_manifest.vendor_name,
                            payment_date=(
                                updated_manifest.created_at.date()
                            ),
                            amount=updated_manifest.total_freight,
                            status='PENDING'
                        )

                        print(
                            "New Vendor Payable created."
                        )

                # ====================================================
                # VENDOR REMOVED
                # ====================================================

                else:

                    if vendor_payable:

                        if vendor_payable.amount_paid > 0:

                            raise ValidationError(
                                (
                                    f"Vendor cannot be removed "
                                    f"because ₹"
                                    f"{vendor_payable.amount_paid:,.2f} "
                                    f"has already been paid against "
                                    f"{vendor_payable.payment_id}."
                                )
                            )

                        # Preserve payment history.
                        # Cancel payable instead of deleting it.

                        vendor_payable.status = 'CANCELLED'

                        vendor_payable.save(
                            update_fields=[
                                'status',
                                'updated_at'
                            ]
                        )

                        print(
                            "Vendor Payable cancelled."
                        )

                # ====================================================
                # CAPTURE NEW VALUES
                # ====================================================

                new_values = {
                    'vendor_name': (
                        str(updated_manifest.vendor_name)
                        if updated_manifest.vendor_name else None
                    ),

                    'vehicle_no': updated_manifest.vehicle_no,
                    'driver_name': updated_manifest.driver_name,
                    'driver_contact': updated_manifest.driver_contact,
                    'origin_branch': updated_manifest.origin_branch,
                    'destination_branch': (
                        updated_manifest.destination_branch
                    ),

                    'base_freight': float(
                        updated_manifest.base_freight or 0
                    ),

                    'additional_freight': float(
                        updated_manifest.additional_freight or 0
                    ),

                    'total_freight': float(
                        updated_manifest.total_freight or 0
                    ),

                    'advance_amount': float(
                        updated_manifest.advance_amount or 0
                    ),

                    'total_articles': (
                        updated_manifest.total_articles or 0
                    ),

                    'document': (
                        updated_manifest.document.name
                        if updated_manifest.document else None
                    ),

                    'shipments_count': (
                        updated_manifest.shipments.count()
                    ),
                }

                # ====================================================
                # GENERATE CHANGE SUMMARY
                # ====================================================

                changes = []

                field_labels = {
                    'vendor_name': 'Vendor',
                    'vehicle_no': 'Vehicle',
                    'driver_name': 'Driver',
                    'driver_contact': 'Driver Contact',
                    'origin_branch': 'Origin',
                    'destination_branch': 'Destination',
                }

                for key, old_val in old_values.items():

                    new_val = new_values[key]

                    if old_val == new_val:
                        continue

                    if key in field_labels:

                        changes.append(
                            f'{field_labels[key]}: '
                            f'{old_val or "Not Set"} → '
                            f'{new_val or "Not Set"}'
                        )

                    elif key == 'shipments_count':

                        changes.append(
                            f'Shipments: {old_val} → {new_val}'
                        )

                    elif key == 'total_articles':

                        changes.append(
                            f'Articles: {old_val} → {new_val}'
                        )

                    elif key in [
                        'base_freight',
                        'additional_freight',
                        'total_freight',
                        'advance_amount'
                    ]:

                        field_name = key.replace(
                            '_', ' '
                        ).title()

                        changes.append(
                            f'{field_name}: '
                            f'₹{old_val:,.2f} → '
                            f'₹{new_val:,.2f}'
                        )

                    elif key == 'document':

                        if new_val:
                            changes.append('Document: Added/Updated')
                        else:
                            changes.append('Document: Removed')

                # ====================================================
                # LOG PAYABLE CHANGE
                # ====================================================

                if (
                    old_values['total_freight']
                    != new_values['total_freight']
                ):

                    changes.append(
                        'Vendor Payable updated: '
                        f'₹{old_values["total_freight"]:,.2f} → '
                        f'₹{new_values["total_freight"]:,.2f}'
                    )

                # ====================================================
                # ACTIVITY LOG
                # ====================================================

                change_summary = (
                    '; '.join(changes)
                    if changes
                    else 'No significant changes detected'
                )

                logger.info(
                    (
                        f'Manifest {updated_manifest.manifest_id} '
                        f'updated by {request.user.username}. '
                        f'Changes: {change_summary}'
                    )
                )

                # ====================================================
                # SUCCESS MESSAGE
                # ====================================================

                success_msg = (
                    f'Manifest {updated_manifest.manifest_id} '
                    f'updated successfully!'
                )

                if changes:

                    display_changes = changes[:3]

                    success_msg += (
                        ' Key changes: '
                        + '; '.join(display_changes)
                    )

                    if len(changes) > len(display_changes):

                        success_msg += (
                            f' and {len(changes) - len(display_changes)} '
                            f'more.'
                        )

                else:

                    success_msg += (
                        ' No significant changes were detected.'
                    )

                messages.success(request, success_msg)

                print(success_msg)

                # ====================================================
                # REDIRECT
                # ====================================================

                return redirect(
                    'manifest_detail',
                    pk=updated_manifest.pk
                )

            # ========================================================
            # VALIDATION ERROR
            # ========================================================

            except ValidationError as e:

                transaction.set_rollback(True)

                error_message = str(e)

                messages.error(
                    request,
                    error_message
                )

                logger.warning(
                    (
                        f'Manifest validation error '
                        f'{manifest.manifest_id}: {error_message}'
                    )
                )

                print(
                    f"Validation error: {error_message}"
                )

            # ========================================================
            # UNEXPECTED ERROR
            # ========================================================

            except Exception as e:

                transaction.set_rollback(True)

                logger.error(
                    (
                        f'Manifest update error '
                        f'{manifest.manifest_id}: {str(e)}'
                    ),
                    exc_info=True
                )

                print(
                    f"Unexpected error: {str(e)}"
                )

                messages.error(
                    request,
                    (
                        'An unexpected error occurred while '
                        'updating the manifest. Please try again.'
                    )
                )

        else:

            print("Manifest form validation failed.")
            print(form.errors)

            messages.error(
                request,
                'Please correct the errors below.'
            )

    # ============================================================
    # GET REQUEST
    # ============================================================

    else:

        form = ManifestForm(
            instance=manifest,
            user=request.user
        )

        print("Manifest update form loaded.")

        print(
            f"Manifest: {manifest.manifest_id}"
        )

        print(
            f"Assigned Shipments: "
            f"{manifest.shipments.count()}"
        )

    # ============================================================
    # CONTEXT
    # ============================================================

    context = {
        'form': form,
        'manifest': manifest,
        'pagename': (
            f'Update Manifest - {manifest.manifest_id}'
        ),
        'is_update': True,
    }

    return render(
        request,
        'manifest_update.html',
        context
    )


def print_manifest_list(request):
    """Print manifest list"""
    manifests = Manifest.objects.all()
    return render(request, 'print_manifest_list.html', {'manifests': manifests})


from django.http import HttpResponse
from django.db.models import Q
import csv

# Check if Excel libraries are available
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False


def trip_report_download(request):
    """
    Download trip report in CSV or Excel format with filtering support
    """
    # Get format parameter (default to Excel if available, otherwise CSV)
    format_type = request.GET.get('format', 'excel' if EXCEL_AVAILABLE else 'csv').lower()

    # Start with all trips
    trips = TripOutToVendor.objects.select_related('vendor').all()

    # Apply filters based on request parameters
    filters = Q()
    active_filters = {}

    # Status filter
    if request.GET.get('status'):
        status = request.GET.get('status')
        filters &= Q(status=status)
        active_filters['Status'] = status

    # Vendor name filter - CORRECTED to match template
    if request.GET.get('vendor'):
        vendor = request.GET.get('vendor')
        # Try different vendor field patterns
        try:
            filters &= Q(vendor__vendor_name__icontains=vendor)
            active_filters['Vendor'] = vendor
        except:
            try:
                filters &= Q(vendor__name__icontains=vendor)
                active_filters['Vendor'] = vendor
            except:
                try:
                    filters &= Q(vendor__icontains=vendor)
                    active_filters['Vendor'] = vendor
                except:
                    pass

    # Trip ID filter
    if request.GET.get('trip_id'):
        trip_id = request.GET.get('trip_id')
        filters &= Q(trip_id__icontains=trip_id)
        active_filters['Trip ID'] = trip_id

    # From location filter
    if request.GET.get('from_location'):
        from_location = request.GET.get('from_location')
        filters &= Q(from_location__icontains=from_location)
        active_filters['From Location'] = from_location

    # Destination filter
    if request.GET.get('destination'):
        destination = request.GET.get('destination')
        filters &= Q(destination__icontains=destination)
        active_filters['Destination'] = destination

    # Apply filters
    trips = trips.filter(filters).order_by('-created_at')

    # Generate filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    base_filename = f'trip_report_{timestamp}'

    if format_type == 'excel' and EXCEL_AVAILABLE:
        return generate_trip_excel_report(trips, active_filters, base_filename)
    else:
        return generate_trip_csv_report(trips, active_filters, base_filename)


def generate_trip_excel_report(trips, active_filters=None, base_filename='trip_report'):
    """Generate comprehensive Excel report for trips with all model fields"""
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    filename = f'{base_filename}_{timestamp}.xlsx'

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Trip Report'

    # Header styling
    header_font = Font(bold=True, color='FFFFFF', size=11)
    header_fill = PatternFill(start_color='2C3E50', end_color='2C3E50', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    # Complete headers mapping all model fields
    headers = [
        'Trip ID',
        'Vendor Name',
        'Vendor Code',
        'Vehicle Type',
        'Vehicle Capacity (MT)',
        'From Location',
        'Destination',
        'Distance (KM)',
        'Trip Charge (₹)',
        'Additional Charge (₹)',
        'Total Bill Amount (₹)',
        'Status',
        'Created Date',
        'Created Time'
    ]

    # Apply header styling and set row height
    worksheet.row_dimensions[1].height = 30
    for col, header in enumerate(headers, 1):
        cell = worksheet.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Data rows with comprehensive field mapping
    for row, trip in enumerate(trips, 2):
        # Get vendor information safely
        try:
            if trip.vendor:
                vendor_name = getattr(trip.vendor, 'vendor_name', str(trip.vendor))
                vendor_code = getattr(trip.vendor, 'vendor_code', 'N/A')
            else:
                vendor_name = "Not Assigned"
                vendor_code = "N/A"
        except Exception:
            vendor_name = "N/A"
            vendor_code = "N/A"

        # Prepare comprehensive data row
        data = [
            trip.trip_id or 'N/A',
            vendor_name,
            vendor_code,
            trip.vehicle_type or 'Not Specified',
            float(trip.vehicle_capacity or 0),
            trip.from_location or 'Not Set',
            trip.destination or 'Not Set',
            float(trip.kilometer or 0),
            float(trip.trip_charge or 0),
            float(trip.additional_charge or 0),
            float(trip.total_bill_amount or 0),
            trip.status or 'In-Progress',
            trip.created_at.strftime('%d-%m-%Y') if trip.created_at else 'N/A',
            trip.created_at.strftime('%H:%M:%S') if trip.created_at else 'N/A'
        ]

        # Write data to cells with formatting
        for col, value in enumerate(data, 1):
            cell = worksheet.cell(row=row, column=col, value=value)

            # Apply specific formatting based on data type
            if col in [5, 8, 9, 10, 11]:  # Numeric columns
                if col in [9, 10, 11]:  # Currency columns
                    cell.number_format = '₹#,##0.00'
                else:  # Other numeric columns
                    cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal='right')
            elif col in [13, 14]:  # Date and time columns
                cell.alignment = Alignment(horizontal='center')
            else:  # Text columns
                cell.alignment = Alignment(horizontal='left', vertical='center')

        # Set row height for better readability
        worksheet.row_dimensions[row].height = 20

    # Auto-adjust column widths with improved logic
    column_widths = {
        1: 15,  # Trip ID
        2: 25,  # Vendor Name
        3: 15,  # Vendor Code
        4: 20,  # Vehicle Type
        5: 18,  # Vehicle Capacity
        6: 25,  # From Location
        7: 25,  # Destination
        8: 15,  # Distance
        9: 18,  # Trip Charge
        10: 18,  # Additional Charge
        11: 18,  # Total Bill Amount
        12: 15,  # Status
        13: 15,  # Created Date
        14: 12,  # Created Time
    }

    for col, width in column_widths.items():
        column_letter = openpyxl.utils.get_column_letter(col)
        worksheet.column_dimensions[column_letter].width = width

    # Add filters applied section
    if active_filters:
        summary_start_row = worksheet.max_row + 3

        # Filter summary header
        filter_header_cell = worksheet.cell(row=summary_start_row, column=1, value='APPLIED FILTERS')
        filter_header_cell.font = Font(bold=True, size=12, color='FFFFFF')
        filter_header_cell.fill = PatternFill(start_color='34495E', end_color='34495E', fill_type='solid')
        filter_header_cell.alignment = Alignment(horizontal='center', vertical='center')

        # Merge cells for filter header
        worksheet.merge_cells(f'A{summary_start_row}:C{summary_start_row}')

        # Add individual filters
        for i, (filter_name, filter_value) in enumerate(active_filters.items(), 1):
            filter_row = summary_start_row + i
            worksheet.cell(row=filter_row, column=1, value=f'{filter_name.replace("_", " ").title()}:').font = Font(
                bold=True)
            worksheet.cell(row=filter_row, column=2, value=str(filter_value))

    # Add comprehensive summary statistics
    if trips:
        stats_start_row = worksheet.max_row + 3

        # Summary statistics header
        stats_header_cell = worksheet.cell(row=stats_start_row, column=1, value='SUMMARY STATISTICS')
        stats_header_cell.font = Font(bold=True, size=14, color='FFFFFF')
        stats_header_cell.fill = PatternFill(start_color='27AE60', end_color='27AE60', fill_type='solid')
        stats_header_cell.alignment = Alignment(horizontal='center', vertical='center')

        # Merge cells for summary header
        worksheet.merge_cells(f'A{stats_start_row}:D{stats_start_row}')

        current_row = stats_start_row + 2

        # Basic statistics
        basic_stats = [
            ('Total Trips:', len(trips)),
            ('Total Distance (KM):', sum([float(trip.kilometer or 0) for trip in trips])),
            ('Total Trip Charges (₹):', sum([float(trip.trip_charge or 0) for trip in trips])),
            ('Total Additional Charges (₹):', sum([float(trip.additional_charge or 0) for trip in trips])),
            ('Total Bill Amount (₹):', sum([float(trip.total_bill_amount or 0) for trip in trips])),
        ]

        for stat_name, stat_value in basic_stats:
            worksheet.cell(row=current_row, column=1, value=stat_name).font = Font(bold=True)
            cell = worksheet.cell(row=current_row, column=2, value=stat_value)
            cell.font = Font(bold=True)

            # Format currency cells
            if '₹' in stat_name:
                cell.number_format = '₹#,##0.00'
            elif 'KM' in stat_name:
                cell.number_format = '#,##0.00'

            current_row += 1

        current_row += 1

        # Status breakdown
        status_header_cell = worksheet.cell(row=current_row, column=1, value='STATUS BREAKDOWN')
        status_header_cell.font = Font(bold=True, color='FFFFFF')
        status_header_cell.fill = PatternFill(start_color='3498DB', end_color='3498DB', fill_type='solid')
        status_header_cell.alignment = Alignment(horizontal='center', vertical='center')

        # Merge cells for status header
        worksheet.merge_cells(f'A{current_row}:C{current_row}')
        current_row += 1

        status_counts = Counter([trip.status for trip in trips])
        for status, count in status_counts.items():
            worksheet.cell(row=current_row, column=1, value=f'{status}:').font = Font(bold=True)
            worksheet.cell(row=current_row, column=2, value=count)

            # Calculate percentage
            percentage = (count / len(trips)) * 100
            worksheet.cell(row=current_row, column=3, value=f'({percentage:.1f}%)')
            current_row += 1

        current_row += 1

        # Vehicle type breakdown
        vehicle_header_cell = worksheet.cell(row=current_row, column=1, value='VEHICLE TYPE BREAKDOWN')
        vehicle_header_cell.font = Font(bold=True, color='FFFFFF')
        vehicle_header_cell.fill = PatternFill(start_color='9B59B6', end_color='9B59B6', fill_type='solid')
        vehicle_header_cell.alignment = Alignment(horizontal='center', vertical='center')

        # Merge cells for vehicle header
        worksheet.merge_cells(f'A{current_row}:C{current_row}')
        current_row += 1

        vehicle_counts = Counter([trip.vehicle_type or 'Not Specified' for trip in trips])
        for vehicle_type, count in vehicle_counts.items():
            worksheet.cell(row=current_row, column=1, value=f'{vehicle_type}:').font = Font(bold=True)
            worksheet.cell(row=current_row, column=2, value=count)

            # Calculate percentage
            percentage = (count / len(trips)) * 100
            worksheet.cell(row=current_row, column=3, value=f'({percentage:.1f}%)')
            current_row += 1

        current_row += 1

        # Top vendors by trip count
        vendor_header_cell = worksheet.cell(row=current_row, column=1, value='TOP VENDORS BY TRIP COUNT')
        vendor_header_cell.font = Font(bold=True, color='FFFFFF')
        vendor_header_cell.fill = PatternFill(start_color='E67E22', end_color='E67E22', fill_type='solid')
        vendor_header_cell.alignment = Alignment(horizontal='center', vertical='center')

        # Merge cells for vendor header
        worksheet.merge_cells(f'A{current_row}:C{current_row}')
        current_row += 1

        vendor_names = []
        for trip in trips:
            try:
                if trip.vendor:
                    vendor_names.append(getattr(trip.vendor, 'vendor_name', str(trip.vendor)))
                else:
                    vendor_names.append('Not Assigned')
            except Exception:
                vendor_names.append('N/A')

        vendor_counts = Counter(vendor_names)
        top_vendors = vendor_counts.most_common(10)  # Top 10 vendors

        for vendor_name, count in top_vendors:
            worksheet.cell(row=current_row, column=1, value=f'{vendor_name}:').font = Font(bold=True)
            worksheet.cell(row=current_row, column=2, value=count)

            # Calculate percentage
            percentage = (count / len(trips)) * 100
            worksheet.cell(row=current_row, column=3, value=f'({percentage:.1f}%)')
            current_row += 1

    # Add generation timestamp
    timestamp_row = worksheet.max_row + 2
    worksheet.cell(row=timestamp_row, column=1, value='Report Generated:').font = Font(bold=True)
    worksheet.cell(row=timestamp_row, column=2, value=timezone.now().strftime('%d-%m-%Y %H:%M:%S'))

    # Freeze top row for better navigation
    worksheet.freeze_panes = 'A2'

    # Add autofilter to header row
    worksheet.auto_filter.ref = f'A1:{openpyxl.utils.get_column_letter(len(headers))}1'

    workbook.save(response)
    return response


def generate_trip_csv_report(trips, active_filters=None, base_filename='trip_report'):
    """Generate CSV report for trips"""
    filename = f'{base_filename}.csv'

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)

    # Write CSV headers
    writer.writerow([
        'Trip ID', 'Created Date', 'Vendor Name', 'Vehicle Type', 'Vehicle Capacity (MT)',
        'From Location', 'Destination', 'Distance (KM)', 'Total Bill Amount (₹)',
        'Status', 'Driver Name', 'Driver Contact', 'Remarks'
    ])

    # Write CSV data
    for trip in trips:
        # Get vendor name safely
        try:
            if trip.vendor:
                if hasattr(trip.vendor, 'vendor_name'):
                    vendor_name = trip.vendor.vendor_name
                elif hasattr(trip.vendor, 'name'):
                    vendor_name = trip.vendor.name
                else:
                    vendor_name = str(trip.vendor)
            else:
                vendor_name = "Not Assigned"
        except Exception:
            vendor_name = "N/A"

        writer.writerow([
            trip.trip_id or 'N/A',
            trip.created_at.strftime('%d-%m-%Y %H:%M'),
            vendor_name,
            trip.vehicle_type or 'Not Specified',
            trip.vehicle_capacity or 0,
            trip.from_location or 'Not Set',
            trip.destination or 'Not Set',
            trip.kilometer or 0,
            f'{float(trip.total_bill_amount or 0):.2f}',
            trip.status or 'In-Progress',
            getattr(trip, 'driver_name', 'Not Assigned') or 'Not Assigned',
            getattr(trip, 'driver_contact', 'Not Provided') or 'Not Provided',
            getattr(trip, 'remarks', '') or ''
        ])

    # Add filter summary as comments if filters are active
    if active_filters:
        writer.writerow([])  # Empty row
        writer.writerow(['FILTERS APPLIED:'])
        for filter_name, filter_value in active_filters.items():
            writer.writerow([f'{filter_name}: {filter_value}'])

        # Add summary statistics
        writer.writerow([])  # Empty row
        writer.writerow(['SUMMARY STATISTICS:'])
        writer.writerow([f'Total Trips: {len(trips)}'])
        total_bill_sum = sum([float(trip.total_bill_amount or 0) for trip in trips])
        writer.writerow([f'Total Bill Amount: ₹{total_bill_sum:.2f}'])

    return response


def generate_csv_report(trips, active_filters, base_filename):
    """Generate CSV report"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{base_filename}.csv"'

    writer = csv.writer(response)

    # Write header with report info
    writer.writerow(['Trip Report'])
    writer.writerow(['Generated:', datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
    writer.writerow(['Total Records:', trips.count()])

    # Write active filters
    if active_filters:
        writer.writerow(['Active Filters:'])
        for filter_name, filter_value in active_filters.items():
            writer.writerow([f'  {filter_name}:', filter_value])

    writer.writerow([])  # Empty row

    # Write column headers
    headers = [
        'Trip ID',
        'Vendor Name',
        'Vehicle Type',
        'Vehicle Capacity (MT)',
        'From Location',
        'Destination',
        'Distance (KM)',
        'Trip Charge (₹)',
        'Additional Charge (₹)',
        'Total Bill Amount (₹)',
        'Status',
        'Created Date',
        'Created Time'
    ]
    writer.writerow(headers)

    # Write trip data
    for trip in trips:
        row = [
            trip.trip_id or '',
            trip.vendor.vendor_name if trip.vendor else 'Not Assigned',
            trip.vehicle_type or 'Not Specified',
            trip.vehicle_capacity or '',
            trip.from_location or '',
            trip.destination or '',
            trip.kilometer or '',
            f'{float(trip.trip_charge or 0):.2f}',
            f'{float(trip.additional_charge or 0):.2f}',
            f'{float(trip.total_bill_amount or 0):.2f}',
            trip.status or '',
            trip.created_at.strftime('%Y-%m-%d'),
            trip.created_at.strftime('%H:%M:%S')
        ]
        writer.writerow(row)

    return response



# ---------------------------
# User Management
# ---------------------------

def user_add(request):
    """Add user page"""
    return render(request, 'users/user_add.html')


def user_manage(request):
    """Manage users page"""
    return render(request, 'users/user_manage.html')


# ---------------------------
# Master Data Management
# ---------------------------

def branch_add(request):
    """Add branch page"""
    return render(request, 'main/branch_add.html')


def branch_manage(request):
    """Manage branches page"""
    return render(request, 'main/branch_manage.html')


def fleet_add(request):
    """Add fleet page"""
    return render(request, 'main/fleet_add.html')


def fleet_manage(request):
    """Manage fleet page"""
    return render(request, 'main/fleet_manage.html')


def create_vendor(request):
    """Create vendor"""
    if request.method == "POST":
        form = VendorMasterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Vendor created successfully ✅")
            return redirect("vendor-list")
    else:
        form = VendorMasterForm()
    return render(request, "vendor_form.html", {"form": form})


# ---------------------------
# Trip Management
# ---------------------------

def create_trip(request):
    """Create trip"""
    if request.method == "POST":
        form = TripOutToVendorForm(request.POST)
        if form.is_valid():
            trip = form.save(commit=False)
            # Auto-calculate total bill amount if missing
            if not getattr(trip, 'total_bill_amount', None):
                trip.total_bill_amount = getattr(trip, 'trip_charge', 0) + getattr(trip, 'additional_charge', 0)
            trip.save()
            messages.success(request, f"Trip {getattr(trip, 'trip_id', 'N/A')} created successfully ✅")
            return redirect("trip-list")
        else:
            messages.error(request, "⚠️ Please correct the errors below.")
    else:
        form = TripOutToVendorForm()
    return render(request, "trip_form.html", {"form": form, 'pagename': 'Create Trip'})


def trip_list(request):
    """List trips with filtering"""
    trips = TripOutToVendor.objects.all().order_by('-created_at')

    # Get filter parameters
    status = request.GET.get("status")
    trip_id = request.GET.get("trip_id")
    vendor = request.GET.get("vendor")  # Added vendor filter
    date_from = request.GET.get("date_from")  # Optional date filters
    date_to = request.GET.get("date_to")

    print(f"\n=== TRIP FILTER DEBUG ===")
    print(f"Status: {status}")
    print(f"Trip ID: {trip_id}")
    print(f"Vendor: {vendor}")
    print(f"Date From: {date_from}")
    print(f"Date To: {date_to}")

    # Apply filters
    if status:
        trips = trips.filter(status=status)
        print(f"✅ Applied status filter: status = '{status}'")

    if trip_id:
        trips = trips.filter(trip_id__icontains=trip_id)
        print(f"✅ Applied trip_id filter: trip_id contains '{trip_id}'")

    if vendor:
        # Handle different vendor field structures
        try:
            # Option 1: If vendor is a ForeignKey to Vendor model with 'name' field
            trips = trips.filter(vendor__name__icontains=vendor)
            print(f"✅ Applied vendor filter (FK name): vendor__name contains '{vendor}'")
        except:
            try:
                # Option 2: If vendor is a ForeignKey with 'vendor_name' field
                trips = trips.filter(vendor__vendor_name__icontains=vendor)
                print(f"✅ Applied vendor filter (FK vendor_name): vendor__vendor_name contains '{vendor}'")
            except:
                try:
                    # Option 3: If vendor is a CharField
                    trips = trips.filter(vendor__icontains=vendor)
                    print(f"✅ Applied vendor filter (CharField): vendor contains '{vendor}'")
                except:
                    try:
                        # Option 4: If field is named 'vendor_name'
                        trips = trips.filter(vendor_name__icontains=vendor)
                        print(f"✅ Applied vendor filter (vendor_name): vendor_name contains '{vendor}'")
                    except Exception as e:
                        print(f"❌ Vendor filter failed: {str(e)}")
                        # Debug: Print available fields
                        print(f"Available TripOutToVendor fields: {[f.name for f in TripOutToVendor._meta.fields]}")

    if date_from:
        try:

            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            trips = trips.filter(created_at__date__gte=from_date)
            print(f"✅ Applied date_from filter: created_at >= {from_date}")
        except ValueError as e:
            print(f"❌ Date from filter error: {e}")

    if date_to:
        try:
            
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            trips = trips.filter(created_at__date__lte=to_date)
            print(f"✅ Applied date_to filter: created_at <= {to_date}")
        except ValueError as e:
            print(f"❌ Date to filter error: {e}")

    print(f"Final query count: {trips.count()}")
    print(f"=== END TRIP FILTER DEBUG ===\n")

    context = {
        'trips': trips,
        'pagename': 'Trip List'
    }
    return render(request, "trip_list.html", context)


def update_trip_status(request, pk):
    """Update trip status"""
    trip = get_object_or_404(TripOutToVendor, pk=pk)
    if request.method == "POST":
        new_status = request.POST.get("status")
        if hasattr(TripOutToVendor, 'STATUS_CHOICES') and new_status in dict(TripOutToVendor.STATUS_CHOICES):
            trip.status = new_status
            trip.save()
            messages.success(request, f"Trip {getattr(trip, 'trip_id', 'N/A')} status updated to {new_status}")
    return redirect("trip-list")


def trip_detail(request, pk):
    """Show trip detail"""
    trip = get_object_or_404(TripOutToVendor, pk=pk)
    return render(request, "trip_detail.html", {"trip": trip, 'pagename': 'Trip Details'})


def trip_update(request, pk):
    """Update trip"""
    trip = get_object_or_404(TripOutToVendor, pk=pk)
    if request.method == "POST":
        form = TripOutToVendorForm(request.POST, instance=trip)
        if form.is_valid():
            form.save()
            messages.success(request, f"Trip {getattr(trip, 'trip_id', 'N/A')} updated successfully ✅")
            return redirect("trip-list")
    else:
        form = TripOutToVendorForm(instance=trip)
    return render(request, "trip_update.html", {"form": form, "trip": trip, 'pagename': 'Trip Update'})


from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect
from django.http import JsonResponse
from django.db import transaction
from django.utils import timezone

import logging
from .models import TripOutToVendor

logger = logging.getLogger(__name__)


@login_required
@csrf_protect
@require_http_methods(["POST"])
def trip_status_update(request, pk):
    """
    Update TripOutToVendor status with validation and logging
    """
    try:
        trip = get_object_or_404(TripOutToVendor, pk=pk)
    except:
        messages.error(request, 'Trip not found.')
        return redirect('trip-list')

    # Get the new status from POST data
    new_status = request.POST.get('status', '').strip()

    # Get valid statuses from model choices
    valid_statuses = [choice[0] for choice in TripOutToVendor.STATUS_CHOICES]

    # Validate status
    if not new_status:
        messages.error(request, 'Status is required.')
        return redirect('trip-list')

    if new_status not in valid_statuses:
        messages.error(request, f'Invalid status: {new_status}')
        return redirect('trip-list')

    # Store old status for comparison and logging
    old_status = trip.status

    # Check if status is actually changing
    if old_status == new_status:
        messages.info(request, f'Trip {trip.trip_id} status is already "{new_status}".')
        return redirect('trip-list')

    # Optional: Define business rules for status transitions
    VALID_TRANSITIONS = {
        'In-Progress': ['Closed', 'Cancelled', 'Hold'],
        'Hold': ['In-Progress', 'Cancelled', 'Closed'],
        'Cancelled': ['In-Progress'],  # Allow reactivation
        'Closed': ['In-Progress']  # Allow reopening if needed
    }

    # Check status transition rules (optional - remove if not needed)
    if old_status in VALID_TRANSITIONS:
        if new_status not in VALID_TRANSITIONS[old_status]:
            messages.warning(
                request,
                f'Status transition from "{old_status}" to "{new_status}" may require approval.'
            )
            # Note: Showing warning but allowing change - modify as per business rules

    try:
        with transaction.atomic():
            # Update the trip status
            trip.status = new_status
            trip.save(update_fields=['status'])

            # Log the status change
            logger.info(
                f'Trip {trip.trip_id} (ID: {trip.pk}) status updated from "{old_status}" to "{new_status}" '
                f'by user {request.user.username if request.user.is_authenticated else "Anonymous"} '
                f'at {timezone.now()}'
            )

            # Create success message
            success_message = (
                f'Trip {trip.trip_id} status successfully updated to "{new_status}". '
                f'Vendor: {trip.vendor.vendor_name}'
            )
            messages.success(request, success_message)

            # For AJAX requests
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'message': success_message,
                    'trip_id': trip.trip_id,
                    'trip_pk': trip.pk,
                    'old_status': old_status,
                    'new_status': new_status,
                    'vendor_name': trip.vendor.vendor_name,
                    'updated_at': timezone.now().isoformat()
                })

            # Regular form submission redirect
            return redirect('trip-list')

    except Exception as e:
        error_message = f'Failed to update trip status: {str(e)}'
        logger.error(
            f'Trip status update error for trip {trip.trip_id} (ID: {trip.pk}): {error_message}'
        )
        messages.error(request, 'An unexpected error occurred while updating the trip status.')

        # For AJAX requests
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'success': False,
                'error': 'Failed to update trip status',
                'trip_id': trip.trip_id,
                'details': str(e) if request.user.is_staff else None
            }, status=500)

        return redirect('trip-list')

# ============================================================
# ADMIN - DRIVER ATTENDANCE
# ============================================================

@login_required
def driver_attendance_admin(request):

    # --------------------------------------------------------
    # ADMIN AUTHORIZATION
    # --------------------------------------------------------

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to access driver attendance.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # IMPORT MODEL
    # --------------------------------------------------------


    from driverApp.models import DriverAttendance

    # --------------------------------------------------------
    # GET ATTENDANCE RECORDS
    # --------------------------------------------------------

    attendance = DriverAttendance.objects.select_related(
        'driver'
    ).order_by(
        '-attendance_date',
        '-check_in'
    )


    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    context = {
        'attendance': attendance,
    }


    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render(
        request,
        'driver_attendance_admin.html',
        context
    )


# ============================================================
# ADMIN - DRIVER EXPENSES
# ============================================================

@login_required
def driver_expenses_admin(request):

    # --------------------------------------------------------
    # ADMIN AUTHORIZATION
    # --------------------------------------------------------

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to access driver expenses.'
        )

        return redirect('login')


    # --------------------------------------------------------
    # IMPORT MODEL
    # --------------------------------------------------------

    from driverApp.models import DriverExpense

    # --------------------------------------------------------
    # GET EXPENSE RECORDS
    # --------------------------------------------------------

    expenses = DriverExpense.objects.select_related(
        'driver',
        'shipment',
        'approved_by'
    ).order_by(
        '-expense_date',
        '-created_at'
    )


    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    total_expenses = expenses.count()

    pending_expenses = expenses.filter(
        status='Pending'
    ).count()

    approved_expenses = expenses.filter(
        status='Approved'
    ).count()

    rejected_expenses = expenses.filter(
        status='Rejected'
    ).count()

    paid_expenses = expenses.filter(
        status='Paid'
    ).count()


    # --------------------------------------------------------
    # AMOUNT SUMMARY
    # --------------------------------------------------------

    from decimal import Decimal

    total_amount = sum(
        (expense.amount for expense in expenses),
        Decimal('0.00')
    )

    pending_amount = sum(
        (
            expense.amount
            for expense in expenses
            if expense.status == 'Pending'
        ),
        Decimal('0.00')
    )

    approved_amount = sum(
        (
            expense.amount
            for expense in expenses
            if expense.status == 'Approved'
        ),
        Decimal('0.00')
    )

    paid_amount = sum(
        (
            expense.amount
            for expense in expenses
            if expense.status == 'Paid'
        ),
        Decimal('0.00')
    )


    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    context = {

        'expenses': expenses,

        # Count
        'total_expenses': total_expenses,
        'pending_expenses': pending_expenses,
        'approved_expenses': approved_expenses,
        'rejected_expenses': rejected_expenses,
        'paid_expenses': paid_expenses,

        # Amount
        'total_amount': total_amount,
        'pending_amount': pending_amount,
        'approved_amount': approved_amount,
        'paid_amount': paid_amount,
    }


    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render(
        request,
        'driver_expenses_admin.html',
        context
    )

# ============================================================
# ADMIN - APPROVE DRIVER EXPENSE
# ============================================================

@login_required
def driver_expense_approve(request, expense_id):

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to approve expenses.'
        )

        return redirect('login')


    if request.method != 'POST':

        return redirect('driver_expenses_admin')


    from driverApp.models import DriverExpense


    try:

        expense = DriverExpense.objects.get(
            expense_id=expense_id
        )

    except DriverExpense.DoesNotExist:

        messages.error(
            request,
            'Expense claim was not found.'
        )

        return redirect('driver_expenses_admin')


    # Only Pending claims can be approved

    if expense.status != 'Pending':

        messages.error(
            request,
            f'Expense {expense.expense_id} cannot be approved '
            f'because its current status is {expense.status}.'
        )

        return redirect('driver_expenses_admin')


    # Approve

    from django.utils import timezone

    expense.status = 'Approved'
    expense.approved_by = request.user
    expense.approved_date = timezone.now()

    expense.save(
        update_fields=[
            'status',
            'approved_by',
            'approved_date'
        ]
    )


    messages.success(
        request,
        f'Expense {expense.expense_id} has been approved.'
    )


    return redirect(
        'driver_expenses_admin'
    )


# ============================================================
# ADMIN - REJECT DRIVER EXPENSE
# ============================================================

@login_required
def driver_expense_reject(request, expense_id):

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to reject expenses.'
        )

        return redirect('login')


    if request.method != 'POST':

        return redirect('driver_expenses_admin')


    from driverApp.models import DriverExpense


    try:

        expense = DriverExpense.objects.get(
            expense_id=expense_id
        )

    except DriverExpense.DoesNotExist:

        messages.error(
            request,
            'Expense claim was not found.'
        )

        return redirect('driver_expenses_admin')


    # Only Pending claims can be rejected

    if expense.status != 'Pending':

        messages.error(
            request,
            f'Expense {expense.expense_id} cannot be rejected '
            f'because its current status is {expense.status}.'
        )

        return redirect('driver_expenses_admin')


    expense.status = 'Rejected'

    expense.save(
        update_fields=['status']
    )


    messages.success(
        request,
        f'Expense {expense.expense_id} has been rejected.'
    )


    return redirect(
        'driver_expenses_admin'
    )


# ============================================================
# ADMIN - MARK DRIVER EXPENSE AS PAID
# ============================================================

@login_required
def driver_expense_paid(request, expense_id):

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to mark expenses as paid.'
        )

        return redirect('login')


    if request.method != 'POST':

        return redirect('driver_expenses_admin')


    from driverApp.models import DriverExpense


    try:

        expense = DriverExpense.objects.get(
            expense_id=expense_id
        )

    except DriverExpense.DoesNotExist:

        messages.error(
            request,
            'Expense claim was not found.'
        )

        return redirect('driver_expenses_admin')


    # Only Approved claims can be paid

    if expense.status != 'Approved':

        messages.error(
            request,
            f'Expense {expense.expense_id} cannot be marked as paid '
            f'because its current status is {expense.status}.'
        )

        return redirect('driver_expenses_admin')


    expense.status = 'Paid'

    expense.save(
        update_fields=['status']
    )


    messages.success(
        request,
        f'Expense {expense.expense_id} has been marked as Paid.'
    )


    return redirect(
        'driver_expenses_admin'
    )

@login_required
def attendance_report_download(request):

    # ---------------------------------------------------------
    # AUTHORIZATION
    # ---------------------------------------------------------

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            'You are not authorized to download attendance reports.'
        )
        return redirect('login')


    # ---------------------------------------------------------
    # IMPORTS
    # ---------------------------------------------------------

    import csv

    from django.http import HttpResponse
    from django.utils import timezone

    from driverApp.models import DriverAttendance


    # ---------------------------------------------------------
    # DATE FILTERS
    # ---------------------------------------------------------

    from_date = request.GET.get('from_date')
    to_date = request.GET.get('to_date')


    attendance_records = DriverAttendance.objects.select_related(
        'driver'
    ).order_by(
        '-attendance_date',
        '-check_in'
    )


    # ---------------------------------------------------------
    # APPLY DATE FILTER
    # ---------------------------------------------------------

    if from_date:
        attendance_records = attendance_records.filter(
            attendance_date__gte=from_date
        )

    if to_date:
        attendance_records = attendance_records.filter(
            attendance_date__lte=to_date
        )


    # ---------------------------------------------------------
    # CSV RESPONSE
    # ---------------------------------------------------------

    response = HttpResponse(
        content_type='text/csv; charset=utf-8'
    )

    response['Content-Disposition'] = (
        'attachment; '
        'filename="employee_attendance_report.csv"'
    )


    writer = csv.writer(response)


    # ---------------------------------------------------------
    # CSV HEADER
    # ---------------------------------------------------------

    writer.writerow([
        'Employee Name',
        'Employee ID',
        'Attendance Date',
        'Check In',
        'Check Out',
        'Check-in Latitude',
        'Check-in Longitude',
        'Check-out Latitude',
        'Check-out Longitude',
        'Status',
        'Remark',
    ])


    # ---------------------------------------------------------
    # CSV DATA
    # ---------------------------------------------------------

    for record in attendance_records:

        # Employee name
        if record.driver:

            employee_name = (
                record.driver.get_full_name()
                if record.driver.get_full_name()
                else record.driver.username
            )

            employee_id = getattr(
                record.driver,
                'driver_id',
                ''
            )

        else:

            employee_name = 'N/A'
            employee_id = 'N/A'


        writer.writerow([

            employee_name,

            employee_id,

            record.attendance_date.strftime(
                '%Y-%m-%d'
            ) if record.attendance_date else '',

            record.check_in.strftime(
                '%H:%M:%S'
            ) if record.check_in else '',

            record.check_out.strftime(
                '%H:%M:%S'
            ) if record.check_out else '',

            record.checkin_latitude
            if record.checkin_latitude is not None
            else '',

            record.checkin_longitude
            if record.checkin_longitude is not None
            else '',

            record.checkout_latitude
            if record.checkout_latitude is not None
            else '',

            record.checkout_longitude
            if record.checkout_longitude is not None
            else '',

            record.status or '',

            record.remark or '',

        ])


    return response

def expenses_report_download(request):
    """
    Download Employee Expenses report as CSV.

    Supports:
        ?from_date=YYYY-MM-DD
        ?to_date=YYYY-MM-DD
    """

    # ---------------------------------------------------------
    # AUTHORIZATION
    # ---------------------------------------------------------

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to download expense reports."
        )
        return redirect("login")


    # ---------------------------------------------------------
    # IMPORTS
    # ---------------------------------------------------------

    import csv
    from django.http import HttpResponse
    from driverApp.models import DriverExpense


    # ---------------------------------------------------------
    # GET FILTER VALUES
    # ---------------------------------------------------------

    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")


    # ---------------------------------------------------------
    # EXPENSE RECORDS
    # ---------------------------------------------------------

    expenses = DriverExpense.objects.select_related(
        "driver"
    ).all()


    # ---------------------------------------------------------
    # DATE FILTER
    # ---------------------------------------------------------

    if from_date:
        expenses = expenses.filter(
            expense_date__gte=from_date
        )

    if to_date:
        expenses = expenses.filter(
            expense_date__lte=to_date
        )


    # ---------------------------------------------------------
    # ORDERING
    # ---------------------------------------------------------

    expenses = expenses.order_by(
        "-expense_date",
        "-id"
    )


    # ---------------------------------------------------------
    # CSV RESPONSE
    # ---------------------------------------------------------

    response = HttpResponse(
        content_type="text/csv"
    )

    response["Content-Disposition"] = (
        'attachment; filename="employee_expenses_report.csv"'
    )


    writer = csv.writer(response)


    # ---------------------------------------------------------
    # CSV HEADER
    # ---------------------------------------------------------

    writer.writerow([
        "Expense ID",
        "Employee Name",
        "Employee ID",
        "Expense Date",
        "Expense Type",
        "Amount",
        "Status",
        "Description",
        "Admin Remark",
        "Created At",
    ])


    # ---------------------------------------------------------
    # CSV DATA
    # ---------------------------------------------------------

    for expense in expenses:

        employee = expense.driver

        writer.writerow([

            # Expense ID
            expense.expense_id
            if hasattr(expense, "expense_id")
            else expense.id,

            # Employee Name
            (
                employee.name
                if employee and hasattr(employee, "name")
                else (
                    employee.get_full_name()
                    if employee
                    else "N/A"
                )
            ),

            # Employee ID
            (
                employee.driver_id
                if employee and hasattr(employee, "driver_id")
                else (
                    employee.id
                    if employee
                    else "N/A"
                )
            ),

            # Expense Date
            (
                expense.expense_date.strftime("%Y-%m-%d")
                if expense.expense_date
                else ""
            ),

            # Expense Type
            getattr(
                expense,
                "expense_type",
                ""
            ),

            # Amount
            getattr(
                expense,
                "amount",
                ""
            ),

            # Status
            getattr(
                expense,
                "status",
                ""
            ),

            # Description
            getattr(
                expense,
                "description",
                ""
            ),

            # Admin Remark
            getattr(
                expense,
                "admin_remark",
                ""
            ),

            # Created At
            (
                expense.created_at.strftime("%Y-%m-%d %H:%M:%S")
                if getattr(expense, "created_at", None)
                else ""
            ),
        ])


    return response

# ============================================================
# SALARY - LIST
# ============================================================

@login_required
def salary_list(request):

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to access salaries."
        )
        return redirect("login")

    from .models import SalaryPosting

    salaries = SalaryPosting.objects.select_related(
        "employee"
    ).order_by(
        "-salary_year",
        "-salary_month",
        "employee__first_name"
    )

    return render(
        request,
        "hr/salary_list.html",
        {
            "salaries": salaries,
            "pagename": "Salary Management",
        }
    )

# ============================================================
# SALARY - DETAIL
# ============================================================

@login_required
def salary_detail(request, pk):

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to view salary details."
        )
        return redirect("login")

    from .models import SalaryPosting

    salary = get_object_or_404(
        SalaryPosting.objects.select_related(
            "employee"
        ),
        pk=pk
    )

    return render(
        request,
        "hr/salary_detail.html",
        {
            "salary": salary,
            "pagename": "Salary Details",
        }
    )


# ============================================================
# SALARY SLIP - HTML VIEW
# ============================================================

@login_required
def salary_slip(request, pk):

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to view salary slips."
        )
        return redirect("login")

    from .models import SalaryPosting

    salary = get_object_or_404(
        SalaryPosting.objects.select_related(
            "employee"
        ),
        pk=pk
    )

    return render(
        request,
        "hr/salary_slip.html",
        {
            "salary": salary,
            "pagename": "Salary Slip",
        }
    )


@login_required
def salary_report_download(request):

    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to download salary reports."
        )
        return redirect("login")

    import csv
    from .models import SalaryPosting

    salaries = SalaryPosting.objects.select_related(
        "employee"
    ).order_by(
        "-salary_year",
        "-salary_month"
    )

    response = HttpResponse(
        content_type="text/csv"
    )

    response["Content-Disposition"] = (
        'attachment; filename="salary_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        "Salary ID",
        "Employee ID",
        "Employee Name",
        "Month",
        "Year",
        "Basic Salary",
        "Allowances",
        "Gross Salary",
        "Deductions",
        "Advance",
        "Net Salary",
    ])

    for salary in salaries:

        employee = salary.employee

        employee_name = (
            employee.get_full_name()
            if employee
            else "N/A"
        )

        writer.writerow([
            salary.id,
            employee.id if employee else "",
            employee_name,
            salary.salary_month,
            salary.salary_year,
            salary.basic_salary,
            salary.allowances,
            salary.gross_salary,
            salary.deductions,
            salary.advance,
            salary.net_salary,
        ])

    return response



from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from django.contrib.auth import get_user_model

CustomUser = get_user_model()


@login_required
def employee_list(request):

    search = request.GET.get('search', '').strip()
    status = request.GET.get('status', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    role = request.GET.get('role', '').strip()
    usertype = request.GET.get('usertype', '').strip()

    employees = CustomUser.objects.all()

    # Employee name, ID, email and phone search
    if search:
        employees = employees.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(username__icontains=search) |
            Q(email__icontains=search) |
            Q(phone_number__icontains=search)
        )

    # Role filter
    if role:
        employees = employees.filter(role=role)

    # User type filter
    if usertype:
        employees = employees.filter(usertype=usertype)

    # Employee status
    if status == 'active':
        employees = employees.filter(is_active=True)
    elif status == 'inactive':
        employees = employees.filter(is_active=False)

    # Joining date filter
    if date_from:
        employees = employees.filter(date_joined__date__gte=date_from)

    if date_to:
        employees = employees.filter(date_joined__date__lte=date_to)

    employees = employees.order_by('first_name', 'last_name')

    context = {
        'employees': employees,
        'search': search,
        'status': status,
        'date_from': date_from,
        'date_to': date_to,
        'role': role,
        'usertype': usertype,
    }

    return render(request, 'employee_list.html', context)


@login_required
def employee_add(request):

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            "You are not authorized to add employees."
        )

        return redirect("login")

    from .forms import EmployeeForm

    if request.method == "POST":

        form = EmployeeForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            employee = form.save()

            messages.success(
                request,
                "Employee added successfully."
            )

            return redirect(
                "employee_detail",
                pk=employee.pk
            )

    else:

        form = EmployeeForm()

    context = {
        "form": form,
        "page_name": "Add Employee",
    }

    return render(
        request,
        "employee_add.html",
        context
    )


from .models import CustomUser, EmployeeSalaryProfile
from .forms import (
    EmployeeForm,
    EmployeeSalaryProfileForm,
)


@login_required
def employee_edit(request, pk):

    # =========================================================
    # AUTHORIZATION
    # =========================================================

    if not request.user.is_staff and not request.user.is_superuser:

        messages.error(
            request,
            'You are not authorized to edit employees.'
        )

        return redirect('login')

    # =========================================================
    # GET EMPLOYEE
    # =========================================================

    employee = get_object_or_404(
        CustomUser,
        pk=pk
    )

    # =========================================================
    # GET / CREATE SALARY PROFILE
    # =========================================================

    salary_profile = (
        EmployeeSalaryProfile.objects
        .filter(employee=employee)
        .first()
    )

    # =========================================================
    # POST
    # =========================================================

    if request.method == 'POST':

        employee_form = EmployeeForm(
            request.POST,
            instance=employee
        )

        salary_form = EmployeeSalaryProfileForm(
            request.POST,
            instance=salary_profile
        )

        # -----------------------------------------------------
        # USERNAME DUPLICATE CHECK
        # -----------------------------------------------------

        username = request.POST.get(
            'username',
            ''
        ).strip()

        if username:

            username_exists = (
                CustomUser.objects
                .filter(username__iexact=username)
                .exclude(pk=employee.pk)
                .exists()
            )

            if username_exists:

                employee_form.add_error(
                    'username',
                    'Username already exists.'
                )

        # -----------------------------------------------------
        # EMAIL DUPLICATE CHECK
        # -----------------------------------------------------

        email = request.POST.get(
            'email',
            ''
        ).strip()

        if email:

            email_exists = (
                CustomUser.objects
                .filter(email__iexact=email)
                .exclude(pk=employee.pk)
                .exists()
            )

            if email_exists:

                employee_form.add_error(
                    'email',
                    'Email address already exists.'
                )

        # -----------------------------------------------------
        # VALIDATION
        # -----------------------------------------------------

        if (
            employee_form.is_valid()
            and salary_form.is_valid()
        ):

            try:

                with transaction.atomic():

                    # -------------------------------------------------
                    # SAVE USER
                    # -------------------------------------------------

                    employee = employee_form.save(
                        commit=False
                    )

                    employee.save()

                    # -------------------------------------------------
                    # SAVE SALARY PROFILE
                    # -------------------------------------------------

                    salary_profile = salary_form.save(
                        commit=False
                    )

                    salary_profile.employee = employee

                    # -------------------------------------------------
                    # PRESERVE EXISTING EMPLOYEE CODE
                    # -------------------------------------------------

                    if (
                        salary_profile.pk
                        and salary_profile.employee_code
                    ):
                        pass

                    salary_profile.save()

                # -----------------------------------------------------
                # SUCCESS
                # -----------------------------------------------------

                display_name = (
                    employee.get_full_name().strip()
                    or employee.username
                )

                messages.success(
                    request,
                    f'Employee {display_name} '
                    f'updated successfully.'
                )

                return redirect(
                    'employee_detail',
                    pk=employee.pk
                )

            except Exception as exc:

                messages.error(
                    request,
                    f'Unable to update employee: {exc}'
                )

        else:

            messages.error(
                request,
                'Please correct the errors below.'
            )

    # =========================================================
    # GET
    # =========================================================

    else:

        employee_form = EmployeeForm(
            instance=employee
        )

        salary_form = EmployeeSalaryProfileForm(
            instance=salary_profile
        )

    # =========================================================
    # CONTEXT
    # =========================================================

    context = {

        'employee': employee,

        'form': employee_form,

        'salary_form': salary_form,

        'salary_profile': salary_profile,

        'page_name': 'Edit Employee',
    }

    # =========================================================
    # RENDER
    # =========================================================

    return render(
        request,
        'employee_edit.html',
        context
    )


@login_required
def employee_detail(request, pk):

    # --------------------------------------------------
    # Permission
    # --------------------------------------------------
    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(
            request,
            "You are not authorized to view employees."
        )
        return redirect("login")

    # --------------------------------------------------
    # Employee
    # --------------------------------------------------
    employee = get_object_or_404(
        CustomUser,
        pk=pk
    )

    # --------------------------------------------------
    # Salary Profile
    # --------------------------------------------------
    salary_profile = (
        EmployeeSalaryProfile.objects
        .filter(employee=employee)
        .first()
    )

    # --------------------------------------------------
    # Advances
    # --------------------------------------------------
    advances = []

    try:
        from .models import EmployeeAdvance

        if salary_profile:
            advances = (
                EmployeeAdvance.objects
                .filter(employee=salary_profile)
                .order_by("-created_at")
            )

    except (ImportError, AttributeError):
        advances = []

    # --------------------------------------------------
    # Salary Records
    # --------------------------------------------------
    salary_records = []

    if salary_profile:
        salary_records = (
            EmployeeSalary.objects
            .filter(employee=salary_profile)
            .order_by("-salary_month", "-id")
        )

    # --------------------------------------------------
    # Context
    # --------------------------------------------------
    context = {
        "employee": employee,
        "salary_profile": salary_profile,
        "advances": advances,
        "salary_records": salary_records,
        "page_name": "Employee Details",
    }

    return render(
        request,
        "employee_detail.html",
        context
    )


# ============================================================
# REIMBURSEMENT
# Advance / Claim
# ============================================================

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (
    EmployeeReimbursement,
    CustomUser,
    EmployeeSalaryProfile,
)


# ============================================================
# HELPER
# ============================================================

def is_reimbursement_admin(user):
    """
    Users who can view all reimbursement requests
    and approve requests.
    """

    return (
        user.is_superuser
        or user.is_staff
        or getattr(user, 'role', None) == 'Admin'
    )


# ============================================================
# REIMBURSEMENT LIST
# ============================================================

@login_required
def reimbursement_list(request):

    # ==================================================
    # GET FILTER VALUES
    # ==================================================

    request_id = request.GET.get('request_id', '').strip()
    employee_name = request.GET.get('employee_name', '').strip()
    date_from_value = request.GET.get('date_from', '').strip()
    date_to_value = request.GET.get('date_to', '').strip()
    request_type = request.GET.get('request_type', '').strip()
    status = request.GET.get('status', '').strip()

    # Parse dates safely
    date_from = parse_date(date_from_value) if date_from_value else None
    date_to = parse_date(date_to_value) if date_to_value else None

    # ==================================================
    # ADMIN CHECK
    # ==================================================

    is_admin = is_reimbursement_admin(request.user)

    # ==================================================
    # BASE QUERYSET
    # ==================================================

    reimbursements = EmployeeReimbursement.objects.select_related(
        'employee',
        'employee__salary_profile'
    )

    if not is_admin:
        reimbursements = reimbursements.filter(
            employee=request.user
        )

    # ==================================================
    # REQUEST ID FILTER
    # ==================================================

    if request_id:
        reimbursements = reimbursements.filter(
            request_id__icontains=request_id
        )

    # ==================================================
    # EMPLOYEE NAME FILTER
    # ==================================================

    if employee_name:
        reimbursements = reimbursements.filter(
            Q(employee__first_name__icontains=employee_name) |
            Q(employee__last_name__icontains=employee_name) |
            Q(employee__username__icontains=employee_name)
        )

    # ==================================================
    # FROM DATE FILTER
    # ==================================================

    if date_from:

        start_datetime = datetime.combine(
            date_from,
            time.min
        )

        if timezone.is_aware(timezone.now()):
            start_datetime = timezone.make_aware(
                start_datetime,
                timezone.get_current_timezone()
            )

        reimbursements = reimbursements.filter(
            created_at__gte=start_datetime
        )

    # ==================================================
    # TO DATE FILTER
    # Includes the entire selected day
    # ==================================================

    if date_to:

        end_datetime = datetime.combine(
            date_to + timedelta(days=1),
            time.min
        )

        if timezone.is_aware(timezone.now()):
            end_datetime = timezone.make_aware(
                end_datetime,
                timezone.get_current_timezone()
            )

        reimbursements = reimbursements.filter(
            created_at__lt=end_datetime
        )

    # ==================================================
    # REQUEST TYPE FILTER
    # ==================================================

    if request_type:
        reimbursements = reimbursements.filter(
            request_type=request_type
        )

    # ==================================================
    # STATUS FILTER
    # ==================================================

    if status:
        reimbursements = reimbursements.filter(
            status=status
        )

    # ==================================================
    # ORDER BY
    # ==================================================

    reimbursements = reimbursements.order_by('-created_at')

    # ==================================================
    # EMPLOYEE SUGGESTIONS
    # ==================================================

    if is_admin:

        employee_suggestions = (
            CustomUser.objects
            .filter(reimbursement_requests__isnull=False)
            .distinct()
            .order_by('first_name', 'last_name')
        )

    else:

        employee_suggestions = CustomUser.objects.filter(
            pk=request.user.pk
        )

    # ==================================================
    # CONTEXT
    # ==================================================

    context = {
        'reimbursements': reimbursements,
        'is_admin': is_admin,

        'request_id': request_id,
        'employee_name': employee_name,
        'date_from': date_from_value,
        'date_to': date_to_value,
        'request_type': request_type,
        'status': status,

        'employee_suggestions': employee_suggestions,
    }

    return render(
        request,
        'reimbursement_list.html',
        context
    )

@login_required
def reimbursement_create(request):

    is_admin = is_reimbursement_admin(request.user)

    # --------------------------------------------------------
    # Employees available for Admin/HR
    # --------------------------------------------------------

    if is_admin:

        employees = (
            CustomUser.objects
            .filter(
                usertype='Internal',
                user_status='Active'
            )
            .select_related('salary_profile')
            .order_by(
                'salary_profile__employee_id'
            )
        )

    else:

        employees = None

    # --------------------------------------------------------
    # POST
    # --------------------------------------------------------

    if request.method == 'POST':

        request_type = request.POST.get(
            'request_type'
        )

        category = request.POST.get(
            'category'
        )

        description = request.POST.get(
            'description',
            ''
        ).strip()

        amount_value = request.POST.get(
            'amount'
        )

        document_file = request.FILES.get(
            'document_file'
        )

        remarks = request.POST.get(
            'remarks',
            ''
        ).strip()

        # ----------------------------------------------------
        # Validate request type
        # ----------------------------------------------------

        if request_type not in [
            'ADVANCE',
            'CLAIM'
        ]:

            messages.error(
                request,
                'Please select Advance or Claim.'
            )

            return render(
                request,
                'reimbursement_create.html',
                {
                    'employees': employees,
                    'is_admin': is_admin,
                    'form_data': request.POST,
                }
            )

        # ----------------------------------------------------
        # Validate category
        # ----------------------------------------------------

        valid_categories = dict(
            EmployeeReimbursement.CATEGORY_CHOICES
        )

        if category not in valid_categories:

            messages.error(
                request,
                'Please select a valid expense category.'
            )

            return render(
                request,
                'reimbursement_create.html',
                {
                    'employees': employees,
                    'is_admin': is_admin,
                    'form_data': request.POST,
                }
            )

        # ----------------------------------------------------
        # Validate description
        # ----------------------------------------------------

        if not description:

            messages.error(
                request,
                'Please enter a description.'
            )

            return render(
                request,
                'reimbursement_create.html',
                {
                    'employees': employees,
                    'is_admin': is_admin,
                    'form_data': request.POST,
                }
            )

        # ----------------------------------------------------
        # Validate amount
        # ----------------------------------------------------

        try:

            amount = Decimal(
                amount_value
            )

            if amount <= 0:
                raise InvalidOperation

        except (
            InvalidOperation,
            TypeError,
            ValueError
        ):

            messages.error(
                request,
                'Please enter a valid amount.'
            )

            return render(
                request,
                'reimbursement_create.html',
                {
                    'employees': employees,
                    'is_admin': is_admin,
                    'form_data': request.POST,
                }
            )

        # ----------------------------------------------------
        # Employee determination
        # ----------------------------------------------------
        #
        # VERY IMPORTANT:
        #
        # Normal employee:
        # request.user is ALWAYS used.
        #
        # We DO NOT trust employee_id coming
        # from the browser.
        #
        # Admin:
        # Admin can select an employee.
        # ----------------------------------------------------

        if is_admin:

            employee_id = request.POST.get(
                'employee'
            )

            if not employee_id:

                messages.error(
                    request,
                    'Please select an employee.'
                )

                return render(
                    request,
                    'reimbursement_create.html',
                    {
                        'employees': employees,
                        'is_admin': is_admin,
                        'form_data': request.POST,
                    }
                )

            employee = get_object_or_404(
                CustomUser,
                pk=employee_id,
                usertype='Internal',
                user_status='Active'
            )

        else:

            employee = request.user

        # ----------------------------------------------------
        # Claim document validation
        # ----------------------------------------------------

        if request_type == 'CLAIM' and not document_file:

            messages.error(
                request,
                'Please upload the supporting document for a claim.'
            )

            return render(
                request,
                'reimbursement_create.html',
                {
                    'employees': employees,
                    'is_admin': is_admin,
                    'form_data': request.POST,
                }
            )

        # ----------------------------------------------------
        # Create request
        # ----------------------------------------------------

        with transaction.atomic():

            reimbursement = EmployeeReimbursement.objects.create(

                employee=employee,

                request_type=request_type,

                category=category,

                description=description,

                document_file=document_file,

                amount=amount,

                status='PENDING',

                remarks=remarks,
            )

        messages.success(
            request,
            f'Reimbursement request {reimbursement.request_id} '
            f'has been submitted successfully.'
        )

        return redirect(
            'reimbursement_list'
        )

    # --------------------------------------------------------
    # GET
    # --------------------------------------------------------

    return render(
        request,
        'reimbursement_create.html',
        {
            'employees': employees,
            'is_admin': is_admin,
        }
    )


@login_required
def reimbursement_detail(request, request_id):

    reimbursement = get_object_or_404(
        EmployeeReimbursement.objects.select_related(
            'employee',
            'employee__salary_profile',
            'approved_by',
            'rejected_by'
        ),
        request_id=request_id
    )

    is_admin = is_reimbursement_admin(request.user)

    # ---------------------------------------------------------
    # NORMAL USER ACCESS
    # ---------------------------------------------------------

    if not is_admin and reimbursement.employee_id != request.user.id:

        messages.error(
            request,
            'You are not authorized to view this reimbursement.'
        )

        return redirect('reimbursement_list')


    # ---------------------------------------------------------
    # EMPLOYEE LIST
    #
    # Show:
    # 1. All active internal employees
    # 2. PLUS the employee currently assigned to this request
    #
    # This guarantees that the existing employee is available
    # and can be selected automatically in the update popup.
    # ---------------------------------------------------------

    employees = CustomUser.objects.filter(
        Q(
            usertype='Internal',
            user_status='Active'
        )
        |
        Q(
            pk=reimbursement.employee_id
        )
    ).select_related(
        'salary_profile'
    ).order_by(
        'salary_profile__employee_id'
    )


    context = {
        'reimbursement': reimbursement,
        'is_admin': is_admin,
        'employees': employees,
    }

    return render(
        request,
        'reimbursement_detail.html',
        context
    )


@login_required
def reimbursement_approve(
    request,
    request_id
):

    # --------------------------------------------------------
    # Only Admin / Staff / Superuser can approve
    # --------------------------------------------------------

    if not is_reimbursement_admin(request.user):

        messages.error(
            request,
            'You are not authorized to approve reimbursement requests.'
        )

        return redirect(
            'reimbursement_list'
        )

    if request.method != 'POST':

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )

    reimbursement = get_object_or_404(
        EmployeeReimbursement,
        request_id=request_id
    )

    # --------------------------------------------------------
    # Only Pending requests can be approved
    # --------------------------------------------------------

    if reimbursement.status != 'PENDING':

        messages.warning(
            request,
            'This reimbursement request has already been processed.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )

    # --------------------------------------------------------
    # Approve
    # --------------------------------------------------------

    reimbursement.status = 'APPROVED'

    reimbursement.save(
        update_fields=[
            'status',
            'updated_at',
        ]
    )

    messages.success(
        request,
        f'{reimbursement.request_id} has been approved.'
    )

    return redirect(
        'reimbursement_detail',
        request_id=request_id
    )


@login_required
def reimbursement_approve(request, request_id):

    if not is_reimbursement_admin(request.user):

        messages.error(
            request,
            'You are not authorized to approve reimbursements.'
        )

        return redirect('reimbursement_list')


    if request.method != 'POST':

        messages.error(
            request,
            'Invalid request method.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )


    reimbursement = get_object_or_404(
        EmployeeReimbursement,
        request_id=request_id
    )


    if reimbursement.status != 'PENDING':

        messages.error(
            request,
            'Only pending reimbursement requests can be approved.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )


    reimbursement.status = 'APPROVED'
    reimbursement.approved_at = timezone.now()
    reimbursement.approved_by = request.user

    reimbursement.rejected_at = None
    reimbursement.rejected_by = None

    reimbursement.save(
        update_fields=[
            'status',
            'approved_at',
            'approved_by',
            'rejected_at',
            'rejected_by',
            'updated_at',
        ]
    )


    messages.success(
        request,
        f'Reimbursement {reimbursement.request_id} approved successfully.'
    )


    return redirect(
        'reimbursement_detail',
        request_id=request_id
    )

# ============================================================
# REJECT REIMBURSEMENT
# ============================================================

@login_required
def reimbursement_reject(request, request_id):

    if not is_reimbursement_admin(request.user):

        messages.error(
            request,
            'You are not authorized to reject reimbursements.'
        )

        return redirect('reimbursement_list')


    if request.method != 'POST':

        messages.error(
            request,
            'Invalid request method.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )


    reimbursement = get_object_or_404(
        EmployeeReimbursement,
        request_id=request_id
    )


    if reimbursement.status != 'PENDING':

        messages.error(
            request,
            'Only pending reimbursement requests can be rejected.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )


    remarks = request.POST.get(
        'remarks',
        ''
    ).strip()


    if not remarks:

        messages.error(
            request,
            'Rejection remark is required.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=request_id
        )


    reimbursement.status = 'REJECTED'
    reimbursement.remarks = remarks

    reimbursement.rejected_at = timezone.now()
    reimbursement.rejected_by = request.user

    reimbursement.approved_at = None
    reimbursement.approved_by = None

    reimbursement.save(
        update_fields=[
            'status',
            'remarks',
            'rejected_at',
            'rejected_by',
            'approved_at',
            'approved_by',
            'updated_at',
        ]
    )


    messages.success(
        request,
        f'Reimbursement {reimbursement.request_id} rejected.'
    )


    return redirect(
        'reimbursement_detail',
        request_id=request_id
    )

# ============================================================
# UPDATE REIMBURSEMENT
# ============================================================
@login_required
def reimbursement_update(request, request_id):

    reimbursement = get_object_or_404(
        EmployeeReimbursement,
        request_id=request_id
    )

    is_admin = is_reimbursement_admin(request.user)


    # ---------------------------------------------------------
    # PERMISSION
    # ---------------------------------------------------------

    if not is_admin and reimbursement.employee_id != request.user.id:

        messages.error(
            request,
            'You are not authorized to update this reimbursement.'
        )

        return redirect('reimbursement_list')


    # ---------------------------------------------------------
    # ONLY PENDING REQUESTS CAN BE UPDATED
    # ---------------------------------------------------------

    if reimbursement.status != 'PENDING':

        messages.error(
            request,
            'Only pending reimbursement requests can be updated.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # ONLY POST
    # ---------------------------------------------------------

    if request.method != 'POST':

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # FORM VALUES
    # ---------------------------------------------------------

    request_type = request.POST.get(
        'request_type',
        ''
    ).strip()

    category = request.POST.get(
        'category',
        ''
    ).strip()

    description = request.POST.get(
        'description',
        ''
    ).strip()

    amount_value = request.POST.get(
        'amount',
        ''
    ).strip()

    remarks = request.POST.get(
        'remarks',
        ''
    ).strip()

    document_file = request.FILES.get(
        'document_file'
    )


    # ---------------------------------------------------------
    # STATUS
    # ---------------------------------------------------------

    if is_admin:

        status = request.POST.get(
            'status',
            reimbursement.status
        ).strip()

    else:

        status = reimbursement.status


    # ---------------------------------------------------------
    # VALIDATE REQUEST TYPE
    # ---------------------------------------------------------

    valid_request_types = dict(
        EmployeeReimbursement.TYPE_CHOICES
    )

    if request_type not in valid_request_types:

        messages.error(
            request,
            'Invalid reimbursement request type.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # VALIDATE CATEGORY
    # ---------------------------------------------------------

    valid_categories = dict(
        EmployeeReimbursement.CATEGORY_CHOICES
    )

    if category not in valid_categories:

        messages.error(
            request,
            'Invalid reimbursement category.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # VALIDATE STATUS
    # ---------------------------------------------------------

    valid_statuses = dict(
        EmployeeReimbursement.STATUS_CHOICES
    )

    if status not in valid_statuses:

        messages.error(
            request,
            'Invalid reimbursement status.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # VALIDATE DESCRIPTION
    # ---------------------------------------------------------

    if not description:

        messages.error(
            request,
            'Description is required.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # VALIDATE AMOUNT
    # ---------------------------------------------------------

    try:

        amount = Decimal(amount_value)

    except (InvalidOperation, TypeError, ValueError):

        messages.error(
            request,
            'Please enter a valid reimbursement amount.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    if amount <= 0:

        messages.error(
            request,
            'Reimbursement amount must be greater than zero.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # CLAIM REQUIRES DOCUMENT
    # ---------------------------------------------------------

    if (
        request_type == 'CLAIM'
        and not reimbursement.document_file
        and not document_file
    ):

        messages.error(
            request,
            'A supporting document is required for a claim.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # REJECTED REQUIRES REMARK
    # ---------------------------------------------------------

    if status == 'REJECTED' and not remarks:

        messages.error(
            request,
            'A rejection remark is required.'
        )

        return redirect(
            'reimbursement_detail',
            request_id=reimbursement.request_id
        )


    # ---------------------------------------------------------
    # EMPLOYEE
    # ---------------------------------------------------------

    if is_admin:

        employee_id = request.POST.get(
            'employee_id',
            ''
        ).strip()

        if not employee_id:

            messages.error(
                request,
                'Please select an employee.'
            )

            return redirect(
                'reimbursement_detail',
                request_id=reimbursement.request_id
            )

        employee = get_object_or_404(
            CustomUser,
            id=employee_id,
            usertype='Internal',
            user_status='Active'
        )

    else:

        employee = request.user


    # ---------------------------------------------------------
    # SAVE
    # ---------------------------------------------------------

    try:

        with transaction.atomic():

            reimbursement.employee = employee
            reimbursement.request_type = request_type
            reimbursement.category = category
            reimbursement.description = description
            reimbursement.amount = amount
            reimbursement.remarks = remarks
            reimbursement.status = status


            # -------------------------------------------------
            # STATUS AUDIT
            # -------------------------------------------------

            if status == 'APPROVED':

                reimbursement.approved_at = timezone.now()
                reimbursement.approved_by = request.user

                reimbursement.rejected_at = None
                reimbursement.rejected_by = None


            elif status == 'REJECTED':

                reimbursement.rejected_at = timezone.now()
                reimbursement.rejected_by = request.user

                reimbursement.approved_at = None
                reimbursement.approved_by = None


            elif status == 'PENDING':

                reimbursement.approved_at = None
                reimbursement.approved_by = None

                reimbursement.rejected_at = None
                reimbursement.rejected_by = None


            elif status == 'Settled':

                if not reimbursement.settled_at:

                    reimbursement.settled_at = timezone.now()


            # -------------------------------------------------
            # DOCUMENT
            # -------------------------------------------------

            if document_file:

                reimbursement.document_file = document_file


            reimbursement.save()


        messages.success(
            request,
            f'Reimbursement {reimbursement.request_id} updated successfully.'
        )

    except Exception as e:

        messages.error(
            request,
            f'Unable to update reimbursement: {str(e)}'
        )


    return redirect(
        'reimbursement_detail',
        request_id=reimbursement.request_id
    )


from .models import (
    VendorPayable,
    PaymentTransaction,
)

# ============================================================
# VENDOR PAYMENT / PAYABLE VIEWS
# ============================================================


def is_vendor_payment_admin(user):
    """
    Users allowed to manage vendor payments.
    """

    return (
        user.is_superuser
        or user.is_staff
        or getattr(user, 'role', None) == 'Admin'
    )


# ============================================================
# VENDOR PAYMENT LIST
# ============================================================
from django.db.models import Sum, Q, DecimalField, Value
from django.db.models.functions import Coalesce

@login_required
def vendor_payment_list(request):

    payables = (
        VendorPayable.objects
        .select_related(
            'vendor',
            'manifest'
        )
        .annotate(
            amount_paid_calc=Coalesce(
                Sum(
                    'payment_transactions__amount',
                    filter=Q(
                        payment_transactions__payment_type='VENDOR_PAYMENT',
                        payment_transactions__status='COMPLETED',
                    )
                ),
                Value(0),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        )
        .order_by(
            '-payment_date',
            '-id'
        )
    )

    for payable in payables:

        payable.calculated_amount_paid = (
            payable.amount_paid_calc or 0
        )

        payable.calculated_balance = max(
            payable.amount - payable.calculated_amount_paid,
            0
        )

        if payable.calculated_amount_paid <= 0:
            payable.calculated_status = 'PENDING'

        elif payable.calculated_amount_paid < payable.amount:
            payable.calculated_status = 'PARTIALLY_PAID'

        else:
            payable.calculated_status = 'PAID'

    context = {
        'payables': payables,
    }

    return render(
        request,
        'vendor_payment_list.html',
        context
    )
# ============================================================
# VENDOR PAYMENT DETAIL
# ============================================================

@login_required
def vendor_payment_detail(request, payment_id):
    """
    Display complete Vendor Payable details
    and payment transaction history.
    """

    payable = get_object_or_404(
        VendorPayable.objects
        .select_related(
            'vendor',
            'manifest'
        )
        .prefetch_related(
            'payment_transactions__created_by'
        ),
        payment_id=payment_id
    )

    transactions = (
        payable.payment_transactions
        .select_related('created_by')
        .order_by(
            '-payment_date',
            '-id'
        )
    )

    amount_paid = payable.amount_paid
    balance = payable.balance

    context = {
        'payable': payable,
        'transactions': transactions,

        'amount_paid': amount_paid,
        'balance': balance,

        'pagename': (
            f'Vendor Payment - '
            f'{payable.payment_id}'
        ),
    }

    return render(
        request,
        'vendor_payment_detail.html',
        context
    )


# ============================================================
# MAKE VENDOR PAYMENT
# ============================================================

@login_required
def vendor_payment_create(request, payment_id):
    """
    Create an actual payment against a Vendor Payable.
    Supports partial payments.
    """

    # --------------------------------------------------------
    # Permission
    # --------------------------------------------------------

    if not is_vendor_payment_admin(request.user):

        messages.error(
            request,
            'You are not authorized to make vendor payments.'
        )

        return redirect(
            'vendor_payment_list'
        )

    # --------------------------------------------------------
    # Get payable
    # --------------------------------------------------------

    payable = get_object_or_404(
        VendorPayable.objects
        .select_related(
            'vendor',
            'manifest'
        ),
        payment_id=payment_id
    )

    # --------------------------------------------------------
    # Check status
    # --------------------------------------------------------

    if payable.status == 'PAID':

        messages.info(
            request,
            f'{payable.payment_id} is already fully paid.'
        )

        return redirect(
            'vendor_payment_detail',
            payment_id=payable.payment_id
        )

    if payable.status == 'CANCELLED':

        messages.error(
            request,
            f'{payable.payment_id} is cancelled and cannot be paid.'
        )

        return redirect(
            'vendor_payment_detail',
            payment_id=payable.payment_id
        )

    # --------------------------------------------------------
    # Current balance
    # --------------------------------------------------------

    current_balance = payable.balance

    # ========================================================
    # POST
    # ========================================================

    if request.method == 'POST':

        payment_date = request.POST.get(
            'payment_date'
        )

        payment_ref_number = request.POST.get(
            'payment_ref_number',
            ''
        ).strip()

        amount_paid_raw = request.POST.get(
            'amount_paid',
            ''
        ).strip()

        payment_mode = request.POST.get(
            'payment_mode',
            'BANK_TRANSFER'
        )

        remarks = request.POST.get(
            'remarks',
            ''
        ).strip()

        # ----------------------------------------------------
        # Validate date
        # ----------------------------------------------------

        if not payment_date:

            messages.error(
                request,
                'Payment date is required.'
            )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'current_balance': current_balance,
                    'today': timezone.localdate(),
                    'pagename': 'Make Vendor Payment',
                }
            )

        # ----------------------------------------------------
        # Validate payment reference
        # ----------------------------------------------------

        if not payment_ref_number:

            messages.error(
                request,
                'Payment Ref # is required.'
            )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'current_balance': current_balance,
                    'today': timezone.localdate(),
                    'pagename': 'Make Vendor Payment',
                }
            )

        # ----------------------------------------------------
        # Validate amount
        # ----------------------------------------------------

        try:

            amount_paid = Decimal(
                amount_paid_raw
            )

        except Exception:

            messages.error(
                request,
                'Please enter a valid payment amount.'
            )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'current_balance': current_balance,
                    'today': timezone.localdate(),
                    'pagename': 'Make Vendor Payment',
                }
            )

        # ----------------------------------------------------
        # Amount must be positive
        # ----------------------------------------------------

        if amount_paid <= 0:

            messages.error(
                request,
                'Payment amount must be greater than zero.'
            )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'current_balance': current_balance,
                    'today': timezone.localdate(),
                    'pagename': 'Make Vendor Payment',
                }
            )

        # ----------------------------------------------------
        # Prevent overpayment
        # ----------------------------------------------------

        if amount_paid > current_balance:

            messages.error(
                request,
                (
                    f'Payment amount cannot exceed the '
                    f'outstanding balance of '
                    f'₹{current_balance:,.2f}.'
                )
            )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'current_balance': current_balance,
                    'today': timezone.localdate(),
                    'pagename': 'Make Vendor Payment',
                }
            )

        # ====================================================
        # CREATE PAYMENT TRANSACTION
        # ====================================================

        try:

            with transaction.atomic():

                payment_transaction = (
                    PaymentTransaction.objects.create(
                        payable=payable,
                        payment_date=payment_date,
                        payment_ref_number=payment_ref_number,
                        amount_paid=amount_paid,
                        payment_mode=payment_mode,
                        remarks=remarks,
                        created_by=request.user,
                    )
                )

                # ------------------------------------------------
                # Refresh payable from database
                # ------------------------------------------------

                payable.refresh_from_db()

                # ------------------------------------------------
                # Update status
                # ------------------------------------------------

                payable.update_status()

            messages.success(
                request,
                (
                    f'Payment of ₹{amount_paid:,.2f} '
                    f'added successfully against '
                    f'{payable.payment_id}.'
                )
            )

            return redirect(
                'vendor_payment_detail',
                payment_id=payable.payment_id
            )

        except Exception as e:

            messages.error(
                request,
                f'Error recording payment: {str(e)}'
            )

    # ========================================================
    # GET
    # ========================================================

    return render(
        request,
        'vendor_payment_create.html',
        {
            'payable': payable,
            'current_balance': current_balance,
            'today': timezone.localdate(),
            'pagename': 'Make Vendor Payment',
        }
    )

from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone


def is_vendor_payment_admin(user):
    return (
        user.is_superuser
        or user.is_staff
        or getattr(user, 'role', None) == 'Admin'
    )
@login_required
def vendor_payment_create(request, payment_id):
    """
    Create a payment transaction against a Vendor Payable.

    Workflow:

        Vendor Payable
              ↓
        Payment Transaction
              ↓
        Amount Paid
              ↓
        Balance
              ↓
        Status
    """

    # ---------------------------------------------------------
    # Permission Check
    # ---------------------------------------------------------

    if not is_vendor_payment_admin(request.user):

        messages.error(
            request,
            'You are not authorized to make vendor payments.'
        )

        return redirect('vendor_payment_list')

    # ---------------------------------------------------------
    # Get Vendor Payable
    # ---------------------------------------------------------

    payable = get_object_or_404(
        VendorPayable.objects
        .select_related(
            'vendor',
            'manifest'
        )
        .prefetch_related(
            'payment_transactions'
        ),
        payment_id=payment_id
    )

    # ---------------------------------------------------------
    # Current Payment Information
    # ---------------------------------------------------------

    amount_paid = payable.amount_paid
    balance = payable.balance

    # ---------------------------------------------------------
    # Prevent Payment on Completed / Cancelled Payables
    # ---------------------------------------------------------

    if payable.status == 'PAID':

        messages.info(
            request,
            f'{payable.payment_id} is already fully paid.'
        )

        return redirect(
            'vendor_payment_detail',
            payment_id=payable.payment_id
        )

    if payable.status == 'CANCELLED':

        messages.error(
            request,
            f'{payable.payment_id} is cancelled and cannot receive payments.'
        )

        return redirect(
            'vendor_payment_detail',
            payment_id=payable.payment_id
        )

    # ---------------------------------------------------------
    # POST - Process Payment
    # ---------------------------------------------------------

    if request.method == 'POST':

        payment_date_input = request.POST.get(
            'payment_date',
            ''
        ).strip()

        payment_ref_number = request.POST.get(
            'payment_ref_number',
            ''
        ).strip()

        amount_paid_input = request.POST.get(
            'amount_paid',
            ''
        ).strip()

        payment_mode = request.POST.get(
            'payment_mode',
            'BANK_TRANSFER'
        ).strip()

        remarks = request.POST.get(
            'remarks',
            ''
        ).strip()

        errors = []

        # -----------------------------------------------------
        # Validate Payment Date
        # -----------------------------------------------------

        payment_date = parse_date(payment_date_input)

        if not payment_date:

            errors.append(
                'Please enter a valid payment date.'
            )

        elif payment_date > timezone.localdate():

            errors.append(
                'Payment date cannot be in the future.'
            )

        # -----------------------------------------------------
        # Validate Payment Reference
        # -----------------------------------------------------

        if not payment_ref_number:

            errors.append(
                'Payment reference number is required.'
            )

        # -----------------------------------------------------
        # Validate Payment Amount
        # -----------------------------------------------------

        try:

            payment_amount = Decimal(
                amount_paid_input
            )

        except (
            TypeError,
            ValueError,
            InvalidOperation
        ):

            payment_amount = Decimal('0.00')

            errors.append(
                'Please enter a valid payment amount.'
            )

        if payment_amount <= Decimal('0.00'):

            errors.append(
                'Payment amount must be greater than zero.'
            )

        elif payment_amount.as_tuple().exponent < -2:

            errors.append(
                'Payment amount cannot have more than two decimal places.'
            )

        # -----------------------------------------------------
        # Validate Payment Mode
        # -----------------------------------------------------

        valid_payment_modes = dict(
            PaymentTransaction.PAYMENT_MODE_CHOICES
        )

        if payment_mode not in valid_payment_modes:

            errors.append(
                'Please select a valid payment mode.'
            )

        # -----------------------------------------------------
        # Refresh Current Payable Information
        # -----------------------------------------------------

        payable.refresh_from_db()

        current_paid = payable.amount_paid
        current_balance = payable.balance

        # -----------------------------------------------------
        # Prevent Overpayment
        # -----------------------------------------------------

        if (
            payment_amount > Decimal('0.00')
            and payment_amount > current_balance
        ):

            errors.append(
                f'Payment amount cannot exceed the outstanding '
                f'balance of ₹{current_balance:,.2f}.'
            )

        # -----------------------------------------------------
        # Return Validation Errors
        # -----------------------------------------------------

        if errors:

            for error in errors:

                messages.error(
                    request,
                    error
                )

            return render(
                request,
                'vendor_payment_create.html',
                {
                    'payable': payable,
                    'amount_paid': current_paid,
                    'balance': current_balance,
                    'payment_modes': (
                        PaymentTransaction.PAYMENT_MODE_CHOICES
                    ),
                    'form_data': request.POST,
                    'today': timezone.localdate(),
                }
            )

        # -----------------------------------------------------
        # Save Payment Transaction
        # -----------------------------------------------------

        try:

            with transaction.atomic():

                # Lock payable to prevent concurrent payments.

                locked_payable = (
                    VendorPayable.objects
                    .select_for_update()
                    .get(
                        pk=payable.pk
                    )
                )

                # ---------------------------------------------
                # Recheck Payable Status
                # ---------------------------------------------

                if locked_payable.status == 'PAID':

                    raise ValueError(
                        'This payable is already fully paid.'
                    )

                if locked_payable.status == 'CANCELLED':

                    raise ValueError(
                        'This payable is cancelled.'
                    )

                # ---------------------------------------------
                # Recalculate Paid Amount and Balance
                # ---------------------------------------------

                locked_paid = locked_payable.amount_paid

                locked_balance = (
                    locked_payable.amount - locked_paid
                )

                # ---------------------------------------------
                # Prevent Overpayment After Locking
                # ---------------------------------------------

                if payment_amount > locked_balance:

                    raise ValueError(
                        f'Payment exceeds the current outstanding '
                        f'balance of ₹{locked_balance:,.2f}.'
                    )

                # ---------------------------------------------
                # Create Payment Transaction
                # ---------------------------------------------

                PaymentTransaction.objects.create(

                    # Payment Category
                    payment_type='VENDOR_PAYMENT',

                    # Generic Payment Recipient
                    payment_to=locked_payable.vendor,

                    # Vendor Payable Reference
                    payable=locked_payable,

                    # Payment Details
                    payment_date=payment_date,

                    amount=payment_amount,

                    payment_mode=payment_mode,

                    payment_ref_number=payment_ref_number,

                    # Transaction Status
                    status='COMPLETED',

                    # Remarks
                    remarks=remarks,

                    # Audit
                    created_by=request.user,

                )

                # ---------------------------------------------
                # Update Vendor Payable Status
                # ---------------------------------------------

                locked_payable.update_status()

                locked_payable.refresh_from_db()

                final_paid = locked_payable.amount_paid

                final_balance = locked_payable.balance

            # -------------------------------------------------
            # Success Message
            # -------------------------------------------------

            messages.success(
                request,
                (
                    f'Payment of ₹{payment_amount:,.2f} '
                    f'recorded successfully for '
                    f'{payable.payment_id}. '
                    f'Total Paid: ₹{final_paid:,.2f}. '
                    f'Outstanding: ₹{final_balance:,.2f}.'
                )
            )

            return redirect(
                'vendor_payment_detail',
                payment_id=payable.payment_id
            )

        # -----------------------------------------------------
        # Handle Validation / Transaction Errors
        # -----------------------------------------------------

        except ValueError as e:

            messages.error(
                request,
                str(e)
            )

        except Exception:

            logger.exception(
                'Error creating vendor payment for %s',
                payable.payment_id
            )

            messages.error(
                request,
                'Unable to record the payment. '
                'Please check the server logs.'
            )

        # -----------------------------------------------------
        # Refresh Form Data After Error
        # -----------------------------------------------------

        payable.refresh_from_db()

        amount_paid = payable.amount_paid
        balance = payable.balance

        return render(
            request,
            'vendor_payment_create.html',
            {
                'payable': payable,
                'amount_paid': amount_paid,
                'balance': balance,
                'payment_modes': (
                    PaymentTransaction.PAYMENT_MODE_CHOICES
                ),
                'form_data': request.POST,
                'today': timezone.localdate(),
            }
        )

    # ---------------------------------------------------------
    # GET - Display Payment Form
    # ---------------------------------------------------------

    context = {

        'payable': payable,

        'amount_paid': amount_paid,

        'balance': balance,

        'payment_modes': (
            PaymentTransaction.PAYMENT_MODE_CHOICES
        ),

        'form_data': {},

        'today': timezone.localdate(),

    }

    return render(
        request,
        'vendor_payment_create.html',
        context
    )


# =========================================================
# VENDOR PAYMENT - CSV EXPORT
# =========================================================

import csv

from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse


@login_required
def vendor_payment_export_csv(request):
    """
    Export Vendor Payment data to CSV.

    Supported filters:
        - payment_id
        - vendor
        - status
        - payment_date_from
        - payment_date_to
    """

    # =========================================================
    # BASE QUERY
    # =========================================================

    payables = (
        VendorPayable.objects
        .select_related(
            'vendor',
            'manifest'
        )
        .prefetch_related(
            'payment_transactions__created_by'
        )
        .order_by(
            '-payment_date',
            '-id'
        )
    )

    # =========================================================
    # FILTERS
    # =========================================================

    payment_id = request.GET.get(
        'payment_id',
        ''
    ).strip()

    vendor = request.GET.get(
        'vendor',
        ''
    ).strip()

    status = request.GET.get(
        'status',
        ''
    ).strip()

    payment_date_from = request.GET.get(
        'payment_date_from',
        ''
    ).strip()

    payment_date_to = request.GET.get(
        'payment_date_to',
        ''
    ).strip()

    # =========================================================
    # PAYMENT ID
    # =========================================================

    if payment_id:
        payables = payables.filter(
            payment_id__icontains=payment_id
        )

    # =========================================================
    # VENDOR
    # =========================================================

    if vendor:
        payables = payables.filter(
            Q(
                vendor__vendor_code__icontains=vendor
            )
            |
            Q(
                vendor__vendor_name__icontains=vendor
            )
        )

    # =========================================================
    # STATUS
    # =========================================================

    if status:
        payables = payables.filter(
            status=status
        )

    # =========================================================
    # DATE FROM
    # =========================================================

    if payment_date_from:
        payables = payables.filter(
            payment_date__gte=payment_date_from
        )

    # =========================================================
    # DATE TO
    # =========================================================

    if payment_date_to:
        payables = payables.filter(
            payment_date__lte=payment_date_to
        )

    # =========================================================
    # CREATE CSV RESPONSE
    # =========================================================

    response = HttpResponse(
        content_type='text/csv; charset=utf-8'
    )

    response[
        'Content-Disposition'
    ] = (
        'attachment; '
        'filename="vendor_payment_report.csv"'
    )

    # Excel compatibility
    response.write('\ufeff')

    writer = csv.writer(response)

    # =========================================================
    # CSV HEADER
    # =========================================================

    writer.writerow([
        'Payment ID',
        'Payable Date',
        'Vendor ID',
        'Vendor Name',
        'Manifest ID',
        'Vehicle No',
        'Origin',
        'Destination',
        'Payable Amount',
        'Amount Paid',
        'Balance',
        'Status',
        'Payment Ref #',
        'Payment Mode',
        'Transaction Date',
        'Transaction Amount',
        'Remarks',
        'Created By',
    ])

    # =========================================================
    # DATA
    # =========================================================

    for payable in payables:

        amount_paid = (
            payable.amount_paid
            or Decimal('0.00')
        )

        balance = (
            payable.amount
            - amount_paid
        )

        if balance < Decimal('0.00'):
            balance = Decimal('0.00')

        transactions = list(
            payable.payment_transactions.all()
        )

        # =====================================================
        # NO PAYMENT TRANSACTION
        # =====================================================

        if not transactions:

            writer.writerow([
                payable.payment_id,

                payable.payment_date,

                (
                    payable.vendor.vendor_code
                    if payable.vendor
                    else ''
                ),

                (
                    payable.vendor.vendor_name
                    if payable.vendor
                    else ''
                ),

                (
                    payable.manifest.manifest_id
                    if payable.manifest
                    else ''
                ),

                (
                    payable.manifest.vehicle_no
                    if payable.manifest
                    else ''
                ),

                (
                    payable.manifest.origin_branch
                    if payable.manifest
                    else ''
                ),

                (
                    payable.manifest.destination_branch
                    if payable.manifest
                    else ''
                ),

                payable.amount,

                amount_paid,

                balance,

                payable.get_status_display(),

                '',
                '',
                '',
                '',
                '',
                '',
            ])

        # =====================================================
        # PAYMENT TRANSACTIONS
        # =====================================================

        else:

            for transaction in transactions:

                transaction_amount = (
                    transaction.amount
                    or Decimal('0.00')
                )

                created_by = ''

                if transaction.created_by:

                    full_name = (
                        transaction.created_by
                        .get_full_name()
                    )

                    created_by = (
                        full_name
                        if full_name
                        else transaction.created_by.username
                    )

                writer.writerow([
                    payable.payment_id,

                    payable.payment_date,

                    (
                        payable.vendor.vendor_code
                        if payable.vendor
                        else ''
                    ),

                    (
                        payable.vendor.vendor_name
                        if payable.vendor
                        else ''
                    ),

                    (
                        payable.manifest.manifest_id
                        if payable.manifest
                        else ''
                    ),

                    (
                        payable.manifest.vehicle_no
                        if payable.manifest
                        else ''
                    ),

                    (
                        payable.manifest.origin_branch
                        if payable.manifest
                        else ''
                    ),

                    (
                        payable.manifest.destination_branch
                        if payable.manifest
                        else ''
                    ),

                    payable.amount,

                    amount_paid,

                    balance,

                    payable.get_status_display(),

                    transaction.payment_ref_number,

                    transaction.get_payment_mode_display(),

                    transaction.payment_date,

                    transaction_amount,

                    transaction.remarks or '',

                    created_by,
                ])

    return response

@login_required
def salary_posting(request):
    ZERO = Decimal('0.00')

    if not (request.user.is_superuser or request.user.is_staff
            or getattr(request.user, 'role', None) == 'Admin'):
        messages.error(request, 'You are not authorized to post salary.')
        return redirect('login')

    employees = (CustomUser.objects.filter(
        usertype='Internal', user_status='Active', salary_profile__isnull=False
    ).select_related('salary_profile').order_by(
        'salary_profile__employee_code', 'first_name', 'last_name'
    ))
    posted_salaries = (EmployeeSalary.objects.select_related(
        'employee', 'employee__employee'
    ).filter(status__in=['Posted', 'Paid']).order_by('-salary_month', '-id')[:50])

    context = {
        'employees': employees, 'posted_salaries': posted_salaries,
        'salary_data': None, 'claims': [], 'advances': [],
        'claim_amount': ZERO, 'advance_amount': ZERO,
        'total_outstanding_advance': ZERO, 'reimbursement_adjustment': ZERO,
        'final_net_pay': ZERO, 'manual_deduction': ZERO, 'hr_remark': '',
        'selected_employee_id': '', 'selected_month': '',
        'existing_salary': None, 'can_post': False,
    }
    if request.method == 'GET':
        return render(request, 'salary_posting.html', context)

    employee_id = request.POST.get('employee_id', '').strip()
    salary_month = request.POST.get('salary_month', '').strip()
    action = request.POST.get('action', 'preview')
    context.update({
        'selected_employee_id': employee_id,
        'selected_month': salary_month,
        'hr_remark': request.POST.get('hr_remark', '').strip(),
    })

    if not employee_id:
        messages.error(request, 'Please select an employee.')
        return render(request, 'salary_posting.html', context)

    employee = get_object_or_404(
        CustomUser.objects.select_related('salary_profile'),
        pk=employee_id, usertype='Internal', user_status='Active'
    )
    try:
        salary_profile = employee.salary_profile
    except EmployeeSalaryProfile.DoesNotExist:
        messages.error(request, 'Salary profile is not available for this employee.')
        return render(request, 'salary_posting.html', context)

    try:
        year, month = salary_month.split('-')
        salary_month_date = date(int(year), int(month), 1)
    except (ValueError, TypeError):
        messages.error(request, 'Please select a valid salary month.')
        return render(request, 'salary_posting.html', context)

    next_month = (
        date(salary_month_date.year + 1, 1, 1)
        if salary_month_date.month == 12
        else date(salary_month_date.year, salary_month_date.month + 1, 1)
    )
    existing_salary = EmployeeSalary.objects.filter(
        employee=salary_profile, salary_month=salary_month_date
    ).first()
    context['existing_salary'] = existing_salary

    basic_salary = salary_profile.basic_salary or ZERO
    hra = salary_profile.hra or ZERO
    allowances = salary_profile.allowances or ZERO
    deductions = salary_profile.deductions or ZERO
    gross_salary = basic_salary + hra + allowances
    net_salary = gross_salary - deductions
    if net_salary < ZERO:
        messages.error(request, 'Net salary cannot be negative. Check the salary profile.')
        return render(request, 'salary_posting.html', context)

    # Claims are informational and remain scoped to the selected salary month.
    claims = EmployeeReimbursement.objects.filter(
        employee=employee, request_type='CLAIM', status='APPROVED',
        created_at__gte=salary_month_date, created_at__lt=next_month
    ).order_by('created_at', 'id')
    claim_amount = claims.aggregate(total=models.Sum('amount'))['total'] or ZERO

    # Advances are lifetime records, not just advances created in the payroll month.
    advance_records = list(EmployeeReimbursement.objects.filter(
        employee=employee, request_type='ADVANCE',
        status__in=['APPROVED', 'Settled']
    ).order_by('created_at', 'id'))

    recovery_totals = dict(
        EmployeeAdvanceRecovery.objects.filter(
            advance_id__in=[a.pk for a in advance_records]
        ).values('advance_id').annotate(
            total=models.Sum('amount_recovered')
        ).values_list('advance_id', 'total')
    )

    advances = []
    total_outstanding_advance = ZERO
    selected_recovery_total = ZERO
    for advance in advance_records:
        recovered = recovery_totals.get(advance.pk) or ZERO
        outstanding = max(ZERO, advance.amount - recovered)
        if outstanding <= ZERO:
            continue
        try:
            requested = Decimal(
                request.POST.get(f'recovery_{advance.pk}', '0').strip() or '0'
            ).quantize(Decimal('0.01'))
        except (InvalidOperation, ValueError):
            requested = ZERO
            messages.error(request, f'Invalid recovery amount for {advance.request_id}.')

        advance.recovered_total = recovered
        advance.outstanding_balance = outstanding
        advance.recovery_suggested = requested
        advances.append(advance)
        total_outstanding_advance += outstanding
        selected_recovery_total += requested

    try:
        manual_deduction = Decimal(
            request.POST.get('manual_deduction', '0').strip() or '0'
        ).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        manual_deduction = ZERO
        messages.error(request, 'Please enter a valid manual deduction.')
    if manual_deduction < ZERO:
        messages.error(request, 'Manual deduction cannot be negative.')
        manual_deduction = ZERO

    advance_amount = selected_recovery_total  # This month's recovery only.
    reimbursement_adjustment = ZERO - advance_amount
    final_net_pay = net_salary - advance_amount - manual_deduction

    context.update({
        'salary_data': {
            'basic_salary': basic_salary,
            'total_allowance': hra + allowances,
            'gross_salary': gross_salary,
            'total_deduction': deductions,
            'net_salary': net_salary,
        },
        'claims': claims, 'advances': advances,
        'claim_amount': claim_amount, 'advance_amount': advance_amount,
        'total_outstanding_advance': total_outstanding_advance,
        'reimbursement_adjustment': reimbursement_adjustment,
        'final_net_pay': final_net_pay, 'manual_deduction': manual_deduction,
        'can_post': existing_salary is None,
    })

    errors = []
    for advance in advances:
        if advance.recovery_suggested < ZERO:
            errors.append(f'Recovery for {advance.request_id} cannot be negative.')
        elif advance.recovery_suggested > advance.outstanding_balance:
            errors.append(f'Recovery for {advance.request_id} exceeds its outstanding balance.')
    if advance_amount + manual_deduction > net_salary:
        errors.append('Advance recovery plus manual deduction cannot exceed net salary.')
    if len(context['hr_remark']) > 50:
        errors.append('Salary remark cannot exceed 50 characters.')
    if errors:
        for error in errors:
            messages.error(request, error)
        return render(request, 'salary_posting.html', context)

    if action != 'post':
        return render(request, 'salary_posting.html', context)
    if existing_salary:
        messages.error(request, 'Salary already exists for this employee and month.')
        return render(request, 'salary_posting.html', context)

    try:
        with transaction.atomic():
            # Lock advances, then recompute their balances to prevent duplicate recovery.
            locked_advances = list(EmployeeReimbursement.objects.select_for_update().filter(
                pk__in=[a.pk for a in advances], employee=employee,
                request_type='ADVANCE', status__in=['APPROVED', 'Settled']
            ).order_by('created_at', 'id'))

            locked_totals = dict(
                EmployeeAdvanceRecovery.objects.filter(
                    advance_id__in=[a.pk for a in locked_advances]
                ).values('advance_id').annotate(
                    total=models.Sum('amount_recovered')
                ).values_list('advance_id', 'total')
            )
            recovery_rows = []
            locked_advance_amount = ZERO
            for advance in locked_advances:
                requested = Decimal(
                    request.POST.get(f'recovery_{advance.pk}', '0').strip() or '0'
                ).quantize(Decimal('0.01'))
                recovered_before = locked_totals.get(advance.pk) or ZERO
                current_balance = max(ZERO, advance.amount - recovered_before)
                if requested < ZERO or requested > current_balance:
                    raise ValueError(
                        f'Advance {advance.request_id} balance changed. Refresh the preview.'
                    )
                if requested:
                    recovery_rows.append((advance, requested, current_balance))
                    locked_advance_amount += requested

            if locked_advance_amount + manual_deduction > net_salary:
                raise ValueError('Advance recovery plus manual deduction cannot exceed net salary.')
            if EmployeeSalary.objects.select_for_update().filter(
                employee=salary_profile, salary_month=salary_month_date
            ).exists():
                raise ValueError('Salary has already been posted for this employee and month.')

            locked_final_net_pay = net_salary - locked_advance_amount - manual_deduction
            salary = EmployeeSalary.objects.create(
                employee=salary_profile, salary_month=salary_month_date,
                basic_salary=basic_salary, total_allowance=hra + allowances,
                gross_salary=gross_salary,
                total_deduction=deductions + manual_deduction,
                net_salary=net_salary, claim_amount=claim_amount,
                advance_amount=locked_advance_amount,
                reimbursement_adjustment=ZERO - locked_advance_amount,
                final_net_pay=locked_final_net_pay,
                status='Posted', posted_at=timezone.now(),
            )

            for advance, amount, balance_before in recovery_rows:
                EmployeeAdvanceRecovery.objects.create(
                    advance=advance, salary=salary,
                    amount_recovered=amount, recovered_by=request.user,
                    remarks=f'Salary recovery for {salary_month_date:%B %Y}',
                )
                balance_after = balance_before - amount
                if balance_after <= Decimal('0.005'):
                    advance.status = 'Settled'
                    advance.settled_at = timezone.now()
                else:
                    advance.status = 'APPROVED'
                    advance.settled_at = None
                advance.save(update_fields=['status', 'settled_at', 'updated_at'])

            # Optional field: save the remark only where the model defines it.
            if context['hr_remark'] and any(
                f.name == 'hr_remark' for f in EmployeeSalary._meta.get_fields()
            ):
                salary.hr_remark = context['hr_remark']
                salary.save(update_fields=['hr_remark'])

        messages.success(
            request,
            f'Salary {salary.payment_id} posted. Advance recovered: '
            f'₹{locked_advance_amount:,.2f}. Final Net Pay: ₹{locked_final_net_pay:,.2f}.'
        )
        return redirect('salary_posting')
    except Exception as exc:
        messages.error(request, f'Unable to post salary: {exc}')
        return render(request, 'salary_posting.html', context)



@login_required
def salary_payment_detail(request, payment_id):
    """
    Generate an employee salary slip PDF with advance recovery details
    recorded against the selected salary posting.
    """

    # ---------------------------------------------------------
    # 1. Permission check
    # ---------------------------------------------------------
    if not (
        request.user.is_superuser
        or request.user.is_staff
        or getattr(request.user, "role", None) == "Admin"
    ):
        messages.error(
            request,
            "You are not authorized to view salary slips."
        )
        return redirect("login")

    # ---------------------------------------------------------
    # 2. Fetch salary, employee profile, employee and company
    # ---------------------------------------------------------
    salary = get_object_or_404(
        EmployeeSalary.objects.select_related(
            "employee",
            "employee__employee",
            "employee__employee__company",
        ),
        payment_id=payment_id,
    )

    salary_profile = salary.employee
    employee = salary_profile.employee
    company = employee.company

    # ---------------------------------------------------------
    # 3. Fetch advance recovery transactions for this salary
    # ---------------------------------------------------------
    advance_recoveries = (
        EmployeeAdvanceRecovery.objects
        .filter(salary=salary)
        .select_related("advance")
        .order_by("advance__created_at", "advance__id")
    )

    # ---------------------------------------------------------
    # 4. Calculate total advance recovery in this salary
    # ---------------------------------------------------------
    advance_recovery_total = (
        advance_recoveries.aggregate(
            total=Sum("amount_recovered")
        )["total"]
        or Decimal("0.00")
    )

    advance_recovery_total = Decimal(
        str(advance_recovery_total)
    )

    # ---------------------------------------------------------
    # 5. Final net pay and amount in words
    # ---------------------------------------------------------
    final_amount = (
        salary.final_net_pay
        if salary.final_net_pay is not None
        else Decimal("0.00")
    )

    final_amount = Decimal(str(final_amount))

    try:
        whole_amount = int(final_amount)

        decimal_part = int(
            round((final_amount - whole_amount) * 100)
        )

        if decimal_part == 100:
            whole_amount += 1
            decimal_part = 0

        amount_in_words = num2words(
            whole_amount,
            lang="en_IN",
        ).title()

        if decimal_part:
            amount_in_words += (
                " Rupees and "
                + num2words(
                    decimal_part,
                    lang="en_IN",
                ).title()
                + " Paise"
            )
        else:
            amount_in_words += " Rupees"

        amount_in_words += " Only"

    except (ValueError, TypeError, ArithmeticError):
        amount_in_words = (
            f"Rupees {final_amount:,.2f} Only"
        )

    # ---------------------------------------------------------
    # 6. Template context
    # ---------------------------------------------------------
    context = {
        "salary": salary,
        "salary_profile": salary_profile,
        "employee": employee,
        "company": company,

        "amount_in_words": amount_in_words,

        # Advance recovery details for this salary posting
        "advance_recoveries": advance_recoveries,
        "advance_recovery_total": advance_recovery_total,
    }

    # ---------------------------------------------------------
    # 7. Render HTML template
    # ---------------------------------------------------------
    template = get_template(
        "salary_payment_detail.html"
    )

    html = template.render(
        context,
        request,
    )

    # ---------------------------------------------------------
    # 8. Generate PDF response
    # ---------------------------------------------------------
    response = HttpResponse(
        content_type="application/pdf"
    )

    response["Content-Disposition"] = (
        "inline; "
        f'filename="Salary-Slip-{salary.payment_id}.pdf"'
    )

    pdf = pisa.CreatePDF(
        BytesIO(html.encode("UTF-8")),
        dest=response,
        encoding="UTF-8",
    )

    # ---------------------------------------------------------
    # 9. Handle PDF generation errors
    # ---------------------------------------------------------
    if pdf.err:
        messages.error(
            request,
            "Unable to generate salary slip PDF."
        )
        return redirect("salary_posting")

    return response

    
# ============================================================
# FLEET MANAGEMENT
# ============================================================

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Fleet, FleetKilometerEntry
from .forms import (
    FleetForm,
    FleetCheckInForm,
    FleetCheckOutForm,
)


# ============================================================
# FLEET MASTER - LIST
# ============================================================

@login_required
def fleet_list(request):
    """
    Fleet Master List

    Displays all fleet vehicles.
    """

    fleets = Fleet.objects.select_related(
        'branch'
    ).order_by(
        'vehicle_number'
    )

    context = {
        'fleets': fleets,
        'title': 'Fleet Master',
    }

    return render(
        request,
        'fleet/fleet_list.html',
        context
    )


# ============================================================
# FLEET MASTER - ADD
# ============================================================

@login_required
def add_fleet(request):
    """
    Add a new fleet vehicle.
    """

    if request.method == 'POST':

        form = FleetForm(request.POST)

        if form.is_valid():

            try:

                fleet = form.save()

                messages.success(
                    request,
                    (
                        f"✓ Fleet {fleet.vehicle_number} "
                        f"added successfully."
                    )
                )

                return redirect(
                    'fleet_list'
                )

            except IntegrityError:

                messages.error(
                    request,
                    (
                        "A fleet vehicle with this vehicle "
                        "number already exists."
                    )
                )

    else:

        form = FleetForm()

    context = {
        'form': form,
        'title': 'Add Fleet',
        'button_text': 'Save Fleet',
    }

    return render(
        request,
        'fleet/fleet_form.html',
        context
    )


# ============================================================
# FLEET MASTER - UPDATE
# ============================================================

@login_required
def update_fleet(request, pk):
    """
    Update an existing fleet vehicle.
    """

    fleet = get_object_or_404(
        Fleet,
        pk=pk
    )

    if request.method == 'POST':

        form = FleetForm(
            request.POST,
            instance=fleet
        )

        if form.is_valid():

            try:

                fleet = form.save()

                messages.success(
                    request,
                    (
                        f"✓ Fleet {fleet.vehicle_number} "
                        f"updated successfully."
                    )
                )

                return redirect(
                    'fleet_list'
                )

            except IntegrityError:

                messages.error(
                    request,
                    (
                        "Unable to update the fleet. "
                        "Vehicle number may already exist."
                    )
                )

    else:

        form = FleetForm(
            instance=fleet
        )

    context = {
        'form': form,
        'fleet': fleet,
        'title': 'Update Fleet',
        'button_text': 'Update Fleet',
    }

    return render(
        request,
        'fleet/fleet_form.html',
        context
    )



@login_required
def fleet_kilometer_entry(request):

    today = timezone.localdate()

    # Active vehicles
    fleets = Fleet.objects.filter(
        status='Active'
    ).select_related(
        'branch'
    ).order_by(
        'vehicle_number'
    )

    # Get today's entries and all OPEN entries from any date
    entries = FleetKilometerEntry.objects.filter(
        Q(date=today) | Q(status='OPEN')
    ).select_related(
        'fleet'
    ).order_by(
        'fleet_id',
        '-date',
        '-check_in_time',
        '-id'
    )

    # Latest entry for each vehicle
    entry_map = {}

    for entry in entries:
        if entry.fleet_id not in entry_map:
            entry_map[entry.fleet_id] = entry

    # Always prioritise an OPEN entry, even if it is from a previous date
    open_entries = FleetKilometerEntry.objects.filter(
        status='OPEN'
    ).select_related(
        'fleet'
    ).order_by(
        '-date',
        '-id'
    )

    for entry in open_entries:
        if entry.fleet_id not in entry_map or entry_map[entry.fleet_id].status != 'OPEN':
            entry_map[entry.fleet_id] = entry

    fleet_data = []

    for fleet in fleets:

        entry = entry_map.get(fleet.id)

        status = entry.status if entry else 'NOT_STARTED'

        fleet_data.append({
            'fleet': fleet,
            'entry': entry,
            'status': status,
        })

    # Dashboard statistics
    total_fleet = len(fleets)

    not_started_count = sum(
        1 for item in fleet_data
        if item['status'] == 'NOT_STARTED'
    )

    open_count = sum(
        1 for item in fleet_data
        if item['status'] == 'OPEN'
    )

    closed_count = sum(
        1 for item in fleet_data
        if item['status'] == 'CLOSED'
    )

    # Total KM from today's completed entries
    total_km = sum(
        (
            entry.total_km
            for entry in entries
            if entry.status == 'CLOSED'
            and entry.date == today
        ),
        0
    )

    context = {
        'today': today,
        'fleets': fleets,
        'entries': entries,
        'fleet_data': fleet_data,

        'total_fleet': total_fleet,
        'not_started_count': not_started_count,
        'open_count': open_count,
        'closed_count': closed_count,
        'total_km': total_km,

        'title': 'Fleet Kilometer Entry',
    }

    return render(
        request,
        'fleet/fleet_kilometer_entry.html',
        context
    )

# ============================================================
# FLEET KILOMETER - CHECK IN
# ============================================================

@login_required
def fleet_check_in(request):

    today = timezone.localdate()

    selected_fleet_id = request.GET.get('fleet')
    selected_fleet = None
    previous_entry = None

    if selected_fleet_id:

        selected_fleet = get_object_or_404(
            Fleet,
            pk=selected_fleet_id,
            status='Active'
        )

        previous_entry = FleetKilometerEntry.objects.filter(
            fleet=selected_fleet,
            status='CLOSED',
            closing_km__isnull=False
        ).order_by(
            '-date',
            '-id'
        ).first()

    if request.method == 'POST':

        form = FleetCheckInForm(request.POST)

        if form.is_valid():

            fleet = form.cleaned_data['fleet']
            opening_km = form.cleaned_data['opening_km']
            remarks = form.cleaned_data.get('remarks') or ''

            try:

                with transaction.atomic():

                    # Lock fleet to prevent simultaneous check-ins
                    locked_fleet = get_object_or_404(
                        Fleet.objects.select_for_update(),
                        pk=fleet.pk,
                        status='Active'
                    )

                    # Check OPEN entries irrespective of date
                    open_entry = FleetKilometerEntry.objects.filter(
                        fleet=locked_fleet,
                        status='OPEN'
                    ).order_by(
                        '-date',
                        '-id'
                    ).first()

                    if open_entry:

                        messages.error(
                            request,
                            f"Vehicle {locked_fleet.vehicle_number} "
                            f"already has an OPEN check-in from "
                            f"{open_entry.check_in_time or open_entry.date}. "
                            f"Please check out that movement first."
                        )

                        return redirect('fleet_kilometer_entry')

                    # Find the latest completed entry across all dates
                    previous_entry = FleetKilometerEntry.objects.filter(
                        fleet=locked_fleet,
                        status='CLOSED',
                        closing_km__isnull=False
                    ).order_by(
                        '-date',
                        '-id'
                    ).first()

                    # Validate opening KM
                    if (
                        previous_entry
                        and opening_km < previous_entry.closing_km
                    ):

                        form.add_error(
                            'opening_km',
                            f"Opening KM cannot be less than the "
                            f"previous closing KM "
                            f"({previous_entry.closing_km})."
                        )

                        return render(
                            request,
                            'fleet/fleet_check_in.html',
                            {
                                'form': form,
                                'today': today,
                                'previous_entry': previous_entry,
                                'selected_fleet': locked_fleet,
                                'title': 'Fleet Check-In',
                            }
                        )

                    # Create a new OPEN entry
                    # The entry date is the check-in date
                    FleetKilometerEntry.objects.create(
                        fleet=locked_fleet,
                        date=today,
                        check_in_time=timezone.now(),
                        opening_km=opening_km,
                        status='OPEN',
                        remarks=remarks,
                    )

                messages.success(
                    request,
                    f"Vehicle {fleet.vehicle_number} checked in "
                    f"successfully. Opening KM: {opening_km}"
                )

                return redirect('fleet_kilometer_entry')

            except IntegrityError:

                logger.exception(
                    "Database error during fleet check-in. Fleet ID: %s",
                    fleet.pk
                )

                messages.error(
                    request,
                    "Unable to create the check-in. Please check the "
                    "database constraints and server error logs."
                )

    else:

        initial = {}

        if selected_fleet:

            initial['fleet'] = selected_fleet

            if previous_entry:
                initial['opening_km'] = previous_entry.closing_km

        form = FleetCheckInForm(initial=initial)

    context = {
        'form': form,
        'today': today,
        'previous_entry': previous_entry,
        'selected_fleet': selected_fleet,
        'title': 'Fleet Check-In',
    }

    return render(
        request,
        'fleet/fleet_check_in.html',
        context
    )

# ============================================================
# FLEET KILOMETER - CHECK OUT
# ============================================================

@login_required
def fleet_check_out(request, pk):

    entry = get_object_or_404(
        FleetKilometerEntry.objects.select_related('fleet'),
        pk=pk
    )

    if entry.status != 'OPEN':

        messages.error(
            request,
            f"Vehicle {entry.fleet.vehicle_number} "
            f"does not have an OPEN kilometer entry."
        )

        return redirect('fleet_kilometer_entry')

    if request.method == 'POST':

        form = FleetCheckOutForm(
            request.POST,
            instance=entry
        )

        if form.is_valid():

            closing_km = form.cleaned_data.get('closing_km')
            remarks = form.cleaned_data.get('remarks') or ''

            if closing_km is None:

                form.add_error(
                    'closing_km',
                    'Closing KM is required.'
                )

            elif entry.opening_km is None:

                form.add_error(
                    'closing_km',
                    'Opening KM is missing for this entry.'
                )

            elif closing_km < entry.opening_km:

                form.add_error(
                    'closing_km',
                    f"Closing KM cannot be less than "
                    f"Opening KM ({entry.opening_km})."
                )

            if not form.errors:

                try:

                    with transaction.atomic():

                        # Lock the existing entry
                        locked_entry = get_object_or_404(
                            FleetKilometerEntry.objects.select_for_update()
                            .select_related('fleet'),
                            pk=pk
                        )

                        # Prevent duplicate checkout
                        if locked_entry.status != 'OPEN':

                            messages.error(
                                request,
                                "This movement has already been checked out."
                            )

                            return redirect('fleet_kilometer_entry')

                        # Validate KM again
                        if (
                            locked_entry.opening_km is None
                            or closing_km < locked_entry.opening_km
                        ):

                            form.add_error(
                                'closing_km',
                                'Closing KM must be greater than or equal '
                                'to Opening KM.'
                            )

                        else:

                            # Update the existing OPEN entry
                            locked_entry.closing_km = closing_km
                            locked_entry.check_out_time = timezone.now()
                            locked_entry.status = 'CLOSED'
                            locked_entry.remarks = remarks

                            # Do not change the original check-in date
                            locked_entry.save(
                                update_fields=[
                                    'closing_km',
                                    'check_out_time',
                                    'status',
                                    'remarks',
                                    'updated_at',
                                ]
                            )

                            total_km = locked_entry.total_km

                            entry = locked_entry

                    if not form.errors:

                        messages.success(
                            request,
                            f"Vehicle {entry.fleet.vehicle_number} "
                            f"checked out successfully. "
                            f"Total KM: {total_km}"
                        )

                        return redirect('fleet_kilometer_entry')

                except IntegrityError:

                    logger.exception(
                        "Database error during fleet checkout. Entry ID: %s",
                        pk
                    )

                    messages.error(
                        request,
                        "Unable to close the kilometer entry. "
                        "Please check the server logs."
                    )

    else:

        form = FleetCheckOutForm(instance=entry)

    context = {
        'form': form,
        'entry': entry,
        'today': timezone.localdate(),
        'title': 'Fleet Check-Out',
    }

    return render(
        request,
        'fleet/fleet_check_out.html',
        context
    )


@login_required
def fleet_kilometer_report(request):

    today = timezone.localdate()

    # ---------------------------------------------------------
    # DEFAULT DATES
    # ---------------------------------------------------------

    default_from_date = today.replace(day=1)
    default_to_date = today

    from_date = (
        request.GET.get('from_date')
        or default_from_date.isoformat()
    )

    to_date = (
        request.GET.get('to_date')
        or default_to_date.isoformat()
    )

    vehicle_id = request.GET.get('vehicle', '').strip()
    status = request.GET.get('status', '').strip().upper()

    # ---------------------------------------------------------
    # PARSE DATES
    # ---------------------------------------------------------

    try:

        from_date_obj = datetime.strptime(
            from_date,
            '%Y-%m-%d'
        ).date()

        to_date_obj = datetime.strptime(
            to_date,
            '%Y-%m-%d'
        ).date()

    except (ValueError, TypeError):

        from_date_obj = default_from_date
        to_date_obj = default_to_date

        from_date = from_date_obj.isoformat()
        to_date = to_date_obj.isoformat()

    # ---------------------------------------------------------
    # CORRECT REVERSED DATES
    # ---------------------------------------------------------

    if from_date_obj > to_date_obj:

        from_date_obj, to_date_obj = (
            to_date_obj,
            from_date_obj
        )

        from_date = from_date_obj.isoformat()
        to_date = to_date_obj.isoformat()

    # ---------------------------------------------------------
    # BASE QUERYSET
    # ---------------------------------------------------------

    entries = FleetKilometerEntry.objects.select_related(
        'fleet'
    ).filter(
        date__range=[
            from_date_obj,
            to_date_obj
        ]
    ).order_by(
        '-date',
        'fleet__vehicle_number'
    )

    # ---------------------------------------------------------
    # VEHICLE FILTER
    # ---------------------------------------------------------

    if vehicle_id:

        entries = entries.filter(
            fleet_id=vehicle_id
        )

    # ---------------------------------------------------------
    # STATUS FILTER
    # ---------------------------------------------------------

    if status in ['OPEN', 'CLOSED']:

        entries = entries.filter(
            status=status
        )

    # ---------------------------------------------------------
    # CONVERT TO LIST
    # ---------------------------------------------------------

    entries = list(entries)

    # ---------------------------------------------------------
    # SUMMARY
    # ---------------------------------------------------------

    total_entries = len(entries)

    total_vehicles = len(
        set(
            entry.fleet_id
            for entry in entries
        )
    )

    open_entries = sum(
        1
        for entry in entries
        if entry.status == 'OPEN'
    )

    closed_entries = sum(
        1
        for entry in entries
        if entry.status == 'CLOSED'
    )

    total_km = sum(
        float(entry.total_km or 0)
        for entry in entries
        if entry.status == 'CLOSED'
    )

    # ---------------------------------------------------------
    # VEHICLE DROPDOWN
    # ---------------------------------------------------------

    vehicles = Fleet.objects.filter(
        status='Active'
    ).order_by(
        'vehicle_number'
    )

    # ---------------------------------------------------------
    # CONTEXT
    # ---------------------------------------------------------

    context = {

        'entries': entries,

        # Vehicle dropdown
        'vehicles': vehicles,

        # IMPORTANT:
        # Your existing HTML uses "fleets"
        # for the vehicle dropdown.
        'fleets': vehicles,

        # Filters
        'from_date': from_date,
        'to_date': to_date,

        'selected_vehicle': vehicle_id,
        'selected_status': status,

        # Summary
        'total_entries': total_entries,
        'total_vehicles': total_vehicles,
        'open_entries': open_entries,
        'closed_entries': closed_entries,
        'total_km': total_km,

        # Report flag
        'report_mode': True,

        'title': 'Fleet Kilometer Report',
    }

    return render(
        request,
        'fleet/fleet_kilometer_entry.html',
        context
    )

from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.utils import timezone

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter

from .models import FleetKilometerEntry


@login_required
def fleet_kilometer_report_export(request):

    today = timezone.localdate()

    # ---------------------------------------------------------
    # DEFAULT DATE RANGE = CURRENT MONTH
    # ---------------------------------------------------------
    default_from_date = today.replace(day=1)
    default_to_date = today

    from_date = request.GET.get(
        'from_date'
    ) or default_from_date.isoformat()

    to_date = request.GET.get(
        'to_date'
    ) or default_to_date.isoformat()

    vehicle_id = request.GET.get('vehicle')
    status = request.GET.get('status')

    # ---------------------------------------------------------
    # VALIDATE DATES
    # ---------------------------------------------------------
    try:

        from_date_obj = datetime.strptime(
            from_date,
            '%Y-%m-%d'
        ).date()

        to_date_obj = datetime.strptime(
            to_date,
            '%Y-%m-%d'
        ).date()

    except (ValueError, TypeError):

        from_date_obj = default_from_date
        to_date_obj = default_to_date

    # ---------------------------------------------------------
    # CORRECT REVERSED DATE RANGE
    # ---------------------------------------------------------
    if from_date_obj > to_date_obj:

        from_date_obj, to_date_obj = (
            to_date_obj,
            from_date_obj
        )

    # ---------------------------------------------------------
    # QUERYSET
    # ---------------------------------------------------------
    entries = (
        FleetKilometerEntry.objects
        .select_related('fleet')
        .filter(
            date__range=[
                from_date_obj,
                to_date_obj
            ]
        )
        .order_by(
            '-date',
            'fleet__vehicle_number'
        )
    )

    # ---------------------------------------------------------
    # VEHICLE FILTER
    # ---------------------------------------------------------
    if vehicle_id:

        entries = entries.filter(
            fleet_id=vehicle_id
        )

    # ---------------------------------------------------------
    # STATUS FILTER
    # ---------------------------------------------------------
    if status in ['OPEN', 'CLOSED']:

        entries = entries.filter(
            status=status
        )

    # ---------------------------------------------------------
    # CREATE EXCEL WORKBOOK
    # ---------------------------------------------------------
    workbook = Workbook()

    worksheet = workbook.active
    worksheet.title = 'Fleet Kilometer Report'

    # ---------------------------------------------------------
    # HEADERS
    # ---------------------------------------------------------
    headers = [
        'S.No',
        'Date',
        'Vehicle Number',
        'Vehicle Type',
        'Check-In Time',
        'Opening KM',
        'Check-Out Time',
        'Closing KM',
        'Total KM',
        'Status',
        'Remarks',
    ]

    worksheet.append(headers)

    # Header styling
    for cell in worksheet[1]:

        cell.font = Font(
            bold=True
        )

        cell.alignment = Alignment(
            horizontal='center',
            vertical='center'
        )

    # ---------------------------------------------------------
    # DATA
    # ---------------------------------------------------------
    serial_number = 1

    for entry in entries:

        total_km = ''

        if entry.status == 'CLOSED':

            try:
                total_km = float(
                    entry.total_km or 0
                )
            except (TypeError, ValueError):
                total_km = ''

        worksheet.append([
            serial_number,

            entry.date.strftime(
                '%d-%m-%Y'
            )
            if entry.date else '',

            entry.fleet.vehicle_number
            if entry.fleet else '',

            entry.fleet.vehicle_type
            if entry.fleet else '',

            entry.check_in_time.strftime(
                '%d-%m-%Y %I:%M %p'
            )
            if entry.check_in_time else '',

            float(entry.opening_km)
            if entry.opening_km is not None
            else '',

            entry.check_out_time.strftime(
                '%d-%m-%Y %I:%M %p'
            )
            if entry.check_out_time else '',

            float(entry.closing_km)
            if entry.closing_km is not None
            else '',

            total_km,

            entry.status,

            entry.remarks or '',
        ])

        serial_number += 1

    # ---------------------------------------------------------
    # COLUMN WIDTHS
    # ---------------------------------------------------------
    column_widths = {
        'A': 8,
        'B': 14,
        'C': 20,
        'D': 18,
        'E': 24,
        'F': 15,
        'G': 24,
        'H': 15,
        'I': 15,
        'J': 12,
        'K': 40,
    }

    for column, width in column_widths.items():

        worksheet.column_dimensions[
            column
        ].width = width

    # ---------------------------------------------------------
    # ALIGNMENT
    # ---------------------------------------------------------
    for row in worksheet.iter_rows():

        for cell in row:

            cell.alignment = Alignment(
                vertical='center'
            )

    # Center selected columns
    for row in worksheet.iter_rows(
        min_row=2
    ):

        for column in ['A', 'B', 'F', 'H', 'I', 'J']:

            worksheet[
                f'{column}{row[0].row}'
            ].alignment = Alignment(
                horizontal='center',
                vertical='center'
            )

    # ---------------------------------------------------------
    # FREEZE HEADER
    # ---------------------------------------------------------
    worksheet.freeze_panes = 'A2'

    # ---------------------------------------------------------
    # AUTO FILTER
    # ---------------------------------------------------------
    worksheet.auto_filter.ref = (
        worksheet.dimensions
    )

    # ---------------------------------------------------------
    # ADD SUMMARY
    # ---------------------------------------------------------
    total_entries = entries.count()

    # Since entries is a QuerySet, calculate total KM
    # safely using the model property.
    closed_entries = entries.filter(
        status='CLOSED'
    )

    total_km = 0

    for entry in closed_entries:

        try:

            total_km += float(
                entry.total_km or 0
            )

        except (TypeError, ValueError):

            pass

    # Summary starts two rows below data
    summary_row = worksheet.max_row + 2

    worksheet.cell(
        summary_row,
        1,
        'REPORT SUMMARY'
    ).font = Font(
        bold=True
    )

    worksheet.cell(
        summary_row + 1,
        1,
        'From Date'
    )

    worksheet.cell(
        summary_row + 1,
        2,
        from_date_obj.strftime(
            '%d-%m-%Y'
        )
    )

    worksheet.cell(
        summary_row + 2,
        1,
        'To Date'
    )

    worksheet.cell(
        summary_row + 2,
        2,
        to_date_obj.strftime(
            '%d-%m-%Y'
        )
    )

    worksheet.cell(
        summary_row + 3,
        1,
        'Total Entries'
    )

    worksheet.cell(
        summary_row + 3,
        2,
        total_entries
    )

    worksheet.cell(
        summary_row + 4,
        1,
        'Closed Entries'
    )

    worksheet.cell(
        summary_row + 4,
        2,
        closed_entries.count()
    )

    worksheet.cell(
        summary_row + 5,
        1,
        'Total KM'
    )

    worksheet.cell(
        summary_row + 5,
        2,
        total_km
    )

    # ---------------------------------------------------------
    # HTTP RESPONSE
    # ---------------------------------------------------------
    response = HttpResponse(
        content_type=(
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet'
        )
    )

    # ---------------------------------------------------------
    # FILE NAME
    # ---------------------------------------------------------
    filename = (
        'Fleet_Kilometer_Report_'
        f'{from_date_obj.strftime("%d%m%Y")}_'
        f'{to_date_obj.strftime("%d%m%Y")}.xlsx'
    )

    response[
        'Content-Disposition'
    ] = (
        f'attachment; filename="{filename}"'
    )

    # ---------------------------------------------------------
    # SAVE EXCEL
    # ---------------------------------------------------------
    workbook.save(response)

    return response