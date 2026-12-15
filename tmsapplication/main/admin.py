from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.template.defaultfilters import default
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import render, redirect
from django import forms
from django.http import HttpResponse
from django.contrib.contenttypes.models import ContentType

import openpyxl
import pandas as pd

from .models import (
    CustomUser,
    EmployeeAdvanceRecovery,
    Shipment,
    Manifest,
    CustomerMaster,
    Branch,
    Fleet,
    VendorMaster,
    TripOutToVendor,
    Content,
    ShipmentStatusHistory,
    Notification,
    FleetKilometerEntry,
    DropdownMaster,

    # Employee / HR
    EmployeeSalaryProfile,
    EmployeeSalary,
    EmployeeTransaction,
    EmployeeReimbursement,

    # Vendor Payments
    VendorPayable,
    PaymentTransaction,
)

from .forms import ManifestForm, ShipmentForm, ShipmentUpdateForm, ContentForm



# ============================================================
# ADMIN SITE CONFIGURATION
# ============================================================

admin.site.site_header = "DI - TMS"
admin.site.site_title = "DI - TMS - TMS"
admin.site.index_title = "Welcome to Transport Management System"


# ============================================================
# CUSTOM USER
# ============================================================

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):

    model = CustomUser

    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'role',
        'usertype',
        'company_name',
        'company',
        'branch',
        'user_status',
        'is_staff',
        'is_active',
    )

    list_filter = (
        'role',
        'usertype',
        'user_status',
        'is_staff',
        'is_superuser',
        'is_active',
        'branch',
        'company',
    )

    search_fields = (
        'username',
        'email',
        'first_name',
        'last_name',
        'phone_number',
    )

    ordering = ('username',)

    fieldsets = (
        (None, {
            'fields': (
                'username',
                'password',
            )
        }),

        ('Personal Information', {
            'fields': (
                'company',
                'first_name',
                'last_name',
                'email',
                'gender',
                'phone_number',
            )
        }),

        ('Organization', {
            'fields': (
                'usertype',
                'company_name',
                'branch',
                'role',
                'user_status',
            )
        }),

        ('Permissions', {
            'fields': (
                'is_active',
                'is_staff',
                'is_superuser',
                'groups',
                'user_permissions',
            )
        }),

        ('Important Dates', {
            'fields': (
                'last_login',
                'date_joined',
            )
        }),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),

            'fields': (
                'username',
                'password1',
                'password2',

                'first_name',
                'last_name',
                'email',

                'gender',
                'phone_number',

                'company',


                'usertype',
                'company_name',
                'branch',

                'role',
                'user_status',

                'is_active',
                'is_staff',
                'is_superuser',

                'groups',
                'user_permissions',
            ),
        }),
    )
# ============================================================
# CUSTOMER
# ============================================================

@admin.register(CustomerMaster)
class CustomerAdmin(admin.ModelAdmin):

    list_display = (
        'customer_id',
        'company_name',
        'city',
        'state',
        'country',
        'contact_person',
        'contact_number',
        'email_id',
        'status',
        'contract_date_from',
        'contract_date_to',
        'created_at',
    )

    list_filter = (
        'status',
        'state',
        'country',
    )

    search_fields = (
        'customer_id',
        'company_name',
        'gstn',
        'pan',
        'cin',
        'contact_person',
        'contact_number',
        'email_id',
    )

    ordering = ('company_name',)

    date_hierarchy = 'contract_date_from'

    readonly_fields = (
        'customer_id',
        'created_at',
    )

    fieldsets = (

        ('Basic Information', {
            'fields': (
                'customer_id',
                'company_name',
                'status',
            )
        }),

        ('Address Information', {
            'fields': (
                'billing_address',
                'city',
                'pin_code',
                'state',
                'country',
            )
        }),

        ('Legal / Tax Information', {
            'fields': (
                'gstn',
                'pan',
                'cin',
            )
        }),

        ('Contact Information', {
            'fields': (
                'contact_person',
                'contact_number',
                'email_id',
            )
        }),

        ('Contract Period', {
            'fields': (
                'contract_date_from',
                'contract_date_to',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
            ),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# BRANCH
# ============================================================

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):

    list_display = (
        'branch_code',
        'name',
        'city',
        'state',
        'phone_number',
        'email',
        'is_active',
        'created_at',
    )

    list_filter = (
        'state',
        'is_active',
    )

    search_fields = (
        'branch_code',
        'name',
        'city',
        'state',
        'phone_number',
        'email',
    )

    ordering = ('branch_code',)

    readonly_fields = (
        'created_at',
        'updated_at',
    )


# ============================================================
# FLEET
# ============================================================
@admin.register(Fleet)
class FleetMasterAdmin(admin.ModelAdmin):

    list_display = (
        'vehicle_number',
        'vehicle_type',
        'capacity_mt',
        'owner_name',
        'owner_contact',
        'branch',
        'status',
        'insurance_validity',
        'fitness_validity',
        'permit_validity',
        'pollution_validity',
    )

    list_filter = (
        'vehicle_type',
        'status',
        'branch',
    )

    search_fields = (
        'vehicle_number',
        'owner_name',
        'owner_contact',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    ordering = (
        'vehicle_number',
    )


# ============================================================
# VENDOR
# ============================================================

@admin.register(VendorMaster)
class VendorAdmin(admin.ModelAdmin):

    list_display = (
        'vendor_code',
        'vendor_name',
        'city',
        'state',
        'gstn',
        'pan',
        'status',
        'active_till',
        'created_at',
    )

    search_fields = (
        'vendor_code',
        'vendor_name',
        'city',
        'state',
        'gstn',
        'pan',
    )

    list_filter = (
        'status',
        'state',
        'created_at',
    )

    ordering = (
        '-created_at',
    )

    readonly_fields = (
        'vendor_code',
        'created_at',
    )

    fieldsets = (

        ('Basic Information', {
            'fields': (
                'vendor_code',
                'vendor_name',
                'status',
                'active_till',
            )
        }),

        ('Address Information', {
            'fields': (
                'billing_address',
                'city',
                'state',
                'country',
            )
        }),

        ('Tax Information', {
            'fields': (
                'gstn',
                'pan',
            )
        }),

        ('Additional Information', {
            'fields': (
                'short_intro',
            ),
            'classes': ('collapse',)
        }),

        ('Audit', {
            'fields': (
                'created_at',
            ),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# CONTENT
# ============================================================

@admin.register(Content)
class ContentAdmin(admin.ModelAdmin):

    list_display = (
        'batch_id',
        'shipment',
        'count_of_box',
        'box_weight',
        'dimensions_display',
        'volume_per_box_display',
        'total_volumetric_display',
        'created_at',
    )

    search_fields = (
        'batch_id',
        'shipment__consignment_no',
    )

    list_filter = (
        'shipment__status',
        'count_of_box',
        'created_at',
    )

    readonly_fields = (
        'batch_id',
        'volume_per_box_display',
        'total_volumetric_display',
        'created_at',
        'updated_at',
    )

    fieldsets = (

        ('Shipment Information', {
            'fields': (
                'shipment',
                'batch_id',
                'count_of_box',
            )
        }),

        ('Dimensions & Weight', {
            'fields': (
                ('box_length', 'box_width', 'box_height'),
                'box_weight',
            )
        }),

        ('Calculated Values', {
            'fields': (
                'volume_per_box_display',
                'total_volumetric_display',
            ),
            'classes': ('collapse',)
        }),

        ('Audit', {
            'fields': (
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',)
        }),
    )

    def dimensions_display(self, obj):
        return (
            f"{obj.box_length} × "
            f"{obj.box_width} × "
            f"{obj.box_height} cm"
        )

    dimensions_display.short_description = "Dimensions (L×W×H)"

    def volume_per_box_display(self, obj):
        return f"{obj.volume_per_box} CFT"

    volume_per_box_display.short_description = "Volume / Box"

    def total_volumetric_display(self, obj):
        return f"{obj.total_volumetric} cm³"

    total_volumetric_display.short_description = "Total Volume"


# ============================================================
# SHIPMENT UPLOAD FORM
# ============================================================

class ShipmentUploadForm(forms.Form):

    file = forms.FileField()


# ============================================================
# SHIPMENT CONTENT INLINE
# ============================================================

class ContentInline(admin.TabularInline):

    model = Content

    extra = 1

    readonly_fields = (
        'batch_id',
    )

    fields = (
        'batch_id',
        'count_of_box',
        'box_weight',
        'box_length',
        'box_width',
        'box_height',
    )


# ============================================================
# SHIPMENT
# ============================================================

@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):

    inlines = [ContentInline]

    # --------------------------------------------------
    # LIST DISPLAY
    # --------------------------------------------------
    list_display = (
        'consignment_no',
        'billto_customer',
        'date',
        'origin',
        'destination',
        'vehicle_no',
        'vendor',
        'payment_mode',
        'status',
        'estimated_delivery_date',
        'delivery_date',
        'no_article',
        'actual_weight',
        'total_quantity',
        'pod_preview',
        'pod_link_display',
    )

    # --------------------------------------------------
    # FILTERS
    # --------------------------------------------------
    list_filter = (
        'user_company',
        'status',
        'payment_mode',
        'shipment_type',
        'shipment_mode',
        'origin',
        'destination',
        'vendor',
    )

    # --------------------------------------------------
    # SEARCH
    # --------------------------------------------------
    search_fields = (
        'consignment_no',
        'vehicle_no',
        'driver_details',
        'consignor_name',
        'consignee_name',
        'invoice_ref_number',
    )

    date_hierarchy = 'date'

    # --------------------------------------------------
    # READ-ONLY FIELDS
    # --------------------------------------------------
    readonly_fields = (
        'consignment_no',
        'pod_preview',
        'no_article',
        'actual_weight',
        'charged_weight',
        'created_at',
        'updated_at',
    )

    # --------------------------------------------------
    # INLINE EDITING IN LIST VIEW
    # --------------------------------------------------
    list_editable = (
        'status',
        'estimated_delivery_date',
        'delivery_date',
        'total_quantity',
    )

    # --------------------------------------------------
    # FIELDSETS
    # --------------------------------------------------
    fieldsets = (
        (
            'Shipment Identification',
            {
                'fields': (
                    'consignment_no',
                    'user_company',
                    'billto_customer',
                )
            }
        ),
        (
            'Shipment Information',
            {
                'fields': (
                    'date',
                    'freight',
                    'payment_mode',
                    'shipment_type',
                    'shipment_mode',
                    'status',
                )
            }
        ),
        (
            'Route & Vehicle',
            {
                'fields': (
                    'origin',
                    'origin_pin',
                    'destination',
                    'destination_pin',
                    'vendor',
                    'vehicle_no',
                    'vehicle_type',
                    'driver_details',
                )
            }
        ),
        (
            'Consignor / Shipper',
            {
                'fields': (
                    'consignor_name',
                    'consignor_address',
                    'consignor_contact',
                    'consignor_gst',
                )
            }
        ),
        (
            'Consignee / Receiver',
            {
                'fields': (
                    'consignee_name',
                    'consignee_address',
                    'consignee_contact',
                    'consignee_gst',
                )
            }
        ),
        (
            'Reference Numbers',
            {
                'fields': (
                    'invoice_ref_number',
                    'so_number',
                    'ro_number',
                    'boe_num',
                    'ewaybill_number',
                    'additional_ref_number',
                )
            }
        ),
        (
            'Cargo Details',
            {
                'fields': (
                    'value',
                    'pack_type',
                    'total_quantity',
                ),
                'description': 'Total Quantity is manually entered.',
            }
        ),
        (
            'Auto-calculated Fields',
            {
                'fields': (
                    'no_article',
                    'actual_weight',
                    'charged_weight',
                ),
                'classes': ('collapse',),
            }
        ),
        (
            'Delivery Information',
            {
                'fields': (
                    'pickedup_date',
                    'estimated_delivery_date',
                    'delivery_date',
                )
            }
        ),
        (
            'Appointment Details',
            {
                'fields': (
                    'appointment_delivery',
                    'appointment_date',
                )
            }
        ),
        (
            'Proof of Delivery',
            {
                'fields': (
                    'pod_scan',
                    'pod_link',
                    'pod_preview',
                )
            }
        ),
        (
            'Additional Information',
            {
                'fields': ('remark',),
                'classes': ('collapse',),
            }
        ),
        (
            'Audit',
            {
                'fields': (
                    'created_at',
                    'updated_at',
                ),
                'classes': ('collapse',),
            }
        ),
    )

    # Custom template for the shipment list page
    change_list_template = 'admin/shipment_upload.html'

    # --------------------------------------------------
    # POD PREVIEW
    # --------------------------------------------------
    @admin.display(description='POD Preview', ordering='pod_scan')
    def pod_preview(self, obj):
        if obj and obj.pod_scan:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">'
                '📄 View POD</a>',
                obj.pod_scan.url,
            )

        return 'No POD uploaded'

    # --------------------------------------------------
    # POD LINK
    # --------------------------------------------------
    @admin.display(description='POD Link')
    def pod_link_display(self, obj):
        if obj and obj.pod_link:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener">'
                '🔗 View POD</a>',
                obj.pod_link,
            )

        return '-'

    # --------------------------------------------------
    # CUSTOM ADMIN URLS
    # --------------------------------------------------
    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                'upload-shipments/',
                self.admin_site.admin_view(self.upload_shipments),
                name='upload-shipments',
            ),
            path(
                'download-template/',
                self.admin_site.admin_view(self.download_template),
                name='shipment_download_template',
            ),
        ]

        return custom_urls + urls

    # --------------------------------------------------
    # UPLOAD SHIPMENTS FROM CSV / EXCEL
    # --------------------------------------------------
    def upload_shipments(self, request):

        if request.method == 'POST':
            form = ShipmentUploadForm(
                request.POST,
                request.FILES,
            )

            if form.is_valid():
                uploaded_file = form.cleaned_data['file']

                try:
                    filename = uploaded_file.name.lower()

                    if filename.endswith('.csv'):
                        df = pd.read_csv(uploaded_file)
                    elif filename.endswith(('.xlsx', '.xls')):
                        df = pd.read_excel(uploaded_file)
                    else:
                        self.message_user(
                            request,
                            'Please upload a CSV or Excel file.',
                            level=messages.ERROR,
                        )
                        return redirect('..')

                    created_count = 0
                    skipped_count = 0

                    def optional_date(row, column):
                        value = row.get(column)

                        if pd.isna(value) or value == '':
                            return None

                        return pd.to_datetime(value).date()

                    def text_value(row, column, default=''):
                        value = row.get(column, default)

                        if pd.isna(value):
                            return default

                        return str(value).strip()

                    def number_value(row, column, default=0):
                        value = row.get(column, default)

                        if pd.isna(value) or value == '':
                            return default

                        return float(value)

                    for row_index, row in df.iterrows():

                        try:
                            appointment_value = row.get(
                                'appointment_delivery',
                                False,
                            )

                            if pd.isna(appointment_value):
                                appointment_value = False

                            elif isinstance(appointment_value, str):
                                appointment_value = (
                                    appointment_value.strip().lower()
                                    in ('1', 'true', 'yes', 'y')
                                )

                            else:
                                appointment_value = bool(
                                    appointment_value
                                )

                            Shipment.objects.create(
                                date=optional_date(row, 'date'),

                                freight=number_value(
                                    row,
                                    'freight',
                                ),

                                shipment_type=(
                                    text_value(
                                        row,
                                        'shipment_type',
                                        'PTL',
                                    ) or 'PTL'
                                ),

                                shipment_mode=(
                                    text_value(
                                        row,
                                        'shipment_mode',
                                        'By_Road',
                                    ) or 'By_Road'
                                ),

                                payment_mode=(
                                    text_value(
                                        row,
                                        'payment_mode',
                                        'TO-PAY',
                                    ) or 'TO-PAY'
                                ),

                                origin=text_value(row, 'origin'),
                                origin_pin=text_value(row, 'origin_pin'),

                                destination=text_value(
                                    row,
                                    'destination',
                                ),

                                destination_pin=text_value(
                                    row,
                                    'destination_pin',
                                ),

                                vehicle_no=text_value(
                                    row,
                                    'vehicle_no',
                                ),

                                vehicle_type=(
                                    text_value(
                                        row,
                                        'vehicle_type',
                                        'LCV',
                                    ) or 'LCV'
                                ),

                                driver_details=text_value(
                                    row,
                                    'driver_details',
                                ),

                                consignor_name=text_value(
                                    row,
                                    'consignor_name',
                                ),

                                consignor_address=text_value(
                                    row,
                                    'consignor_address',
                                ),

                                consignor_gst=text_value(
                                    row,
                                    'consignor_gst',
                                ),

                                consignor_contact=text_value(
                                    row,
                                    'consignor_contact',
                                ),

                                consignee_name=text_value(
                                    row,
                                    'consignee_name',
                                ),

                                consignee_address=text_value(
                                    row,
                                    'consignee_address',
                                ),

                                consignee_gst=text_value(
                                    row,
                                    'consignee_gst',
                                ),

                                consignee_contact=text_value(
                                    row,
                                    'consignee_contact',
                                ),

                                invoice_ref_number=text_value(
                                    row,
                                    'invoice_ref_number',
                                ),

                                so_number=text_value(row, 'so_number'),
                                ro_number=text_value(row, 'ro_number'),
                                boe_num=text_value(row, 'boe_num'),

                                ewaybill_number=text_value(
                                    row,
                                    'ewaybill_number',
                                ),

                                additional_ref_number=text_value(
                                    row,
                                    'additional_ref_number',
                                ),

                                value=number_value(row, 'value'),

                                pack_type=(
                                    text_value(
                                        row,
                                        'pack_type',
                                        'Box',
                                    ) or 'Box'
                                ),

                                total_quantity=int(
                                    number_value(
                                        row,
                                        'total_quantity',
                                    )
                                ),

                                status=(
                                    text_value(
                                        row,
                                        'status',
                                        'Booked',
                                    ) or 'Booked'
                                ),

                                pickedup_date=optional_date(
                                    row,
                                    'pickedup_date',
                                ),

                                estimated_delivery_date=optional_date(
                                    row,
                                    'estimated_delivery_date',
                                ),

                                delivery_date=optional_date(
                                    row,
                                    'delivery_date',
                                ),

                                appointment_delivery=appointment_value,

                                appointment_date=optional_date(
                                    row,
                                    'appointment_date',
                                ),

                                remark=text_value(row, 'remark'),

                                pod_link=text_value(row, 'pod_link'),
                            )

                            created_count += 1

                        except Exception as exc:
                            skipped_count += 1

                            self.message_user(
                                request,
                                (
                                    f'Excel/CSV row {row_index + 2} '
                                    f'was skipped: {exc}'
                                ),
                                level=messages.ERROR,
                            )

                    if created_count:
                        self.message_user(
                            request,
                            (
                                f'Successfully uploaded '
                                f'{created_count} shipments.'
                            ),
                            level=messages.SUCCESS,
                        )

                    if skipped_count:
                        self.message_user(
                            request,
                            (
                                f'{skipped_count} rows could not '
                                f'be imported. Check the errors above.'
                            ),
                            level=messages.WARNING,
                        )

                    return redirect('..')

                except Exception as exc:
                    self.message_user(
                        request,
                        f'Could not process the uploaded file: {exc}',
                        level=messages.ERROR,
                    )

        else:
            form = ShipmentUploadForm()

        return render(
            request,
            'admin/upload_form.html',
            {
                'form': form,
                'title': 'Upload Shipments from File',
            },
        )

    # --------------------------------------------------
    # DOWNLOAD EXCEL TEMPLATE
    # --------------------------------------------------
    def download_template(self, request):

        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        worksheet.title = 'Shipment Template'

        headers = [
            'date',
            'freight',
            'shipment_type',
            'shipment_mode',
            'payment_mode',
            'origin',
            'origin_pin',
            'destination',
            'destination_pin',
            'vehicle_no',
            'vehicle_type',
            'driver_details',
            'consignor_name',
            'consignor_address',
            'consignor_gst',
            'consignor_contact',
            'consignee_name',
            'consignee_address',
            'consignee_gst',
            'consignee_contact',
            'invoice_ref_number',
            'so_number',
            'ro_number',
            'boe_num',
            'ewaybill_number',
            'additional_ref_number',
            'value',
            'pack_type',
            'total_quantity',
            'status',
            'pickedup_date',
            'estimated_delivery_date',
            'delivery_date',
            'appointment_delivery',
            'appointment_date',
            'remark',
            'pod_link',
        ]

        worksheet.append(headers)

        worksheet.append([
            '2026-10-19',
            1500.00,
            'PTL',
            'By_Road',
            'TO-PAY',
            'Bengaluru',
            '560001',
            'Chennai',
            '600001',
            'KA01AB1234',
            'LCV',
            'John Doe',
            'ABC Corp',
            '123 Street, Bengaluru',
            '29ABCDE1234F1Z5',
            '9876543210',
            'XYZ Pvt Ltd',
            '456 Street, Chennai',
            '33FGHIJ5678L9M',
            '9876501234',
            'INV-001',
            'SO-001',
            'RO-001',
            'BOE-001',
            'EWB12345',
            'ADD-001',
            50000.00,
            'Box',
            5,
            'Booked',
            '2026-10-19',
            '2026-10-21',
            '2026-10-25',
            False,
            '',
            'Handle with care',
            '',
        ])

        response = HttpResponse(
            content_type=(
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            )
        )

        response['Content-Disposition'] = (
            'attachment; filename="shipment_template.xlsx"'
        )

        workbook.save(response)

        return response

# ============================================================
# MANIFEST
# ============================================================

@admin.register(Manifest)
class ManifestAdmin(admin.ModelAdmin):

    form = ManifestForm

    list_display = (
        'manifest_id',
        'vendor_name',
        'vehicle_no',
        'origin_branch',
        'destination_branch',
        'total_articles',
        'total_freight',
        'created_at',
    )

    search_fields = (
        'manifest_id',
        'vehicle_no',
        'driver_name',
        'origin_branch',
        'destination_branch',
        'vendor_name__vendor_name',
    )

    list_filter = (
        'vendor_name',
        'origin_branch',
        'destination_branch',
        'created_at',
    )

    filter_horizontal = (
        'shipments',
    )

    readonly_fields = (
        'manifest_id',
        'created_at',
    )


# ============================================================
# TRIP OUT TO VENDOR
# ============================================================

@admin.register(TripOutToVendor)
class TripOutToVendorAdmin(admin.ModelAdmin):

    list_display = (
        'trip_id',
        'vendor',
        'vehicle_type',
        'vehicle_capacity',
        'from_location',
        'destination',
        'kilometer',
        'trip_charge',
        'additional_charge',
        'total_bill_amount',
        'status',
        'created_at',
    )

    search_fields = (
        'trip_id',
        'vendor__vendor_name',
        'vehicle_type',
        'from_location',
        'destination',
    )

    list_filter = (
        'status',
        'vendor',
        'created_at',
    )

    ordering = (
        '-created_at',
    )

    readonly_fields = (
        'trip_id',
        'total_bill_amount',
        'created_at',
    )

    fieldsets = (

        ('Trip Information', {
            'fields': (
                'trip_id',
                'vendor',
                'status',
            )
        }),

        ('Vehicle & Route', {
            'fields': (
                'vehicle_type',
                'vehicle_capacity',
                'from_location',
                'destination',
                'kilometer',
            )
        }),

        ('Financial Details', {
            'fields': (
                'trip_charge',
                'additional_charge',
                'total_bill_amount',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
            ),
            'classes': ('collapse',)
        }),
    )

    def save_model(
        self,
        request,
        obj,
        form,
        change
    ):

        if not obj.total_bill_amount:

            obj.total_bill_amount = (
                (obj.trip_charge or 0)
                +
                (obj.additional_charge or 0)
            )

        super().save_model(
            request,
            obj,
            form,
            change
        )


# ============================================================
# SHIPMENT STATUS HISTORY
# ============================================================

@admin.register(ShipmentStatusHistory)
class ShipmentStatusHistoryAdmin(admin.ModelAdmin):

    list_display = (
        'shipment',
        'status',
        'location',
        'created_at',
    )

    search_fields = (
        'shipment__consignment_no',
        'status',
        'location',
        'remark',
    )

    list_filter = (
        'status',
        'created_at',
    )

    date_hierarchy = 'created_at'

    readonly_fields = (
        'created_at',
    )

    ordering = (
        '-created_at',
    )


# ============================================================
# NOTIFICATION
# ============================================================

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):

    list_display = (
        'title',
        'recipient',
        'notification_type',
        'reference_type',
        'reference_id',
        'is_read',
        'created_at',
    )

    list_filter = (
        'notification_type',
        'is_read',
        'created_at',
    )

    search_fields = (
        'title',
        'message',
        'recipient__username',
        'recipient__first_name',
        'recipient__last_name',
        'reference_type',
        'reference_id',
    )

    readonly_fields = (
        'created_at',
    )

    ordering = (
        '-created_at',
    )

    list_editable = (
        'is_read',
    )

    fieldsets = (

        ('Notification', {
            'fields': (
                'recipient',
                'title',
                'message',
                'notification_type',
                'is_read',
            )
        }),

        ('Reference', {
            'fields': (
                'reference_type',
                'reference_id',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
            ),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# EMPLOYEE SALARY PROFILE
# ============================================================

@admin.register(EmployeeSalaryProfile)
class EmployeeSalaryProfileAdmin(admin.ModelAdmin):

    list_display = (
        'employee_code',
        'employee',
        'department',
        'designation',
        'employment_type',
        'joining_date',
        'basic_salary',
        'hra',
        'allowances',
        'deductions',
        'gross_salary_display',
        'net_salary_display',
        'is_active',
    )

    list_filter = (
        'is_active',
        'department',
        'designation',
        'employment_type',
        'pf_applicable',
        'esi_applicable',
        'professional_tax_applicable',
    )

    search_fields = (
        'employee_code',
        'employee__username',
        'employee__first_name',
        'employee__last_name',
        'employee__email',
        'department',
        'designation',
    )

    ordering = (
        'employee_code',
    )

    readonly_fields = (
        'gross_salary_display',
        'net_salary_display',
        'created_at',
        'updated_at',
    )

    fieldsets = (

        ('Employee', {
            'fields': (
                'employee',
                'employee_code',
            )
        }),

        ('Employment Details', {
            'fields': (
                'department',
                'designation',
                'joining_date',
                'employment_type',
                'is_active',
            )
        }),

        ('Current Address', {
            'fields': (
                'current_address',
                'current_city',
                'current_state',
                'current_pincode',
            ),
            'classes': ('collapse',)
        }),

        ('Permanent Address', {
            'fields': (
                'permanent_address',
                'permanent_city',
                'permanent_state',
                'permanent_pincode',
            ),
            'classes': ('collapse',)
        }),

        ('Identity / Tax', {
            'fields': (
                'pan_number',
                'aadhaar_number',
                'uan_number',
                'pf_number',
                'esi_number',
            ),
            'classes': ('collapse',)
        }),

        ('Bank Details', {
            'fields': (
                'bank_name',
                'account_holder_name',
                'account_number',
                'ifsc_code',
                'bank_branch',
            ),
            'classes': ('collapse',)
        }),

        ('Salary Details', {
            'fields': (
                'basic_salary',
                'hra',
                'allowances',
                'deductions',
                'gross_salary_display',
                'net_salary_display',
            )
        }),

        ('Statutory Settings', {
            'fields': (
                'pf_applicable',
                'esi_applicable',
                'professional_tax_applicable',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',)
        }),
    )

    @admin.display(
        description='Gross Salary'
    )
    def gross_salary_display(self, obj):

        return f"₹ {obj.gross_salary:,.2f}"

    @admin.display(
        description='Net Salary'
    )
    def net_salary_display(self, obj):

        return f"₹ {obj.net_salary:,.2f}"


# ============================================================
# EMPLOYEE SALARY
# ============================================================

@admin.register(EmployeeSalary)
class EmployeeSalaryAdmin(admin.ModelAdmin):

    list_display = (
        'payment_id',
        'employee_code_display',
        'employee_name_display',
        'salary_month',
        'gross_salary',
        'total_deduction',
        'net_salary',
        'claim_amount',
        'advance_amount',
        'reimbursement_adjustment',
        'final_net_pay',
        'status',
        'posted_at',
    )

    list_filter = (
        'status',
        'salary_month',
        'posted_at',
    )

    search_fields = (
        'payment_id',
        'employee__employee_code',
        'employee__employee__username',
        'employee__employee__first_name',
        'employee__employee__last_name',
    )

    date_hierarchy = 'salary_month'

    ordering = (
        '-salary_month',
        '-id',
    )

    readonly_fields = (
        'payment_id',
        'posted_at',
        'created_at',
    )

    fieldsets = (

        ('Salary Payment', {
            'fields': (
                'payment_id',
                'employee',
                'salary_month',
                'status',
            )
        }),

        ('Salary Calculation', {
            'fields': (
                'basic_salary',
                'total_allowance',
                'gross_salary',
                'total_deduction',
                'net_salary',
            )
        }),

        ('Reimbursement Adjustment', {
            'fields': (
                'claim_amount',
                'advance_amount',
                'reimbursement_adjustment',
                'final_net_pay',
            )
        }),

        ('Posting Information', {
            'fields': (
                'posted_at',
                'created_at',
            ),
            'classes': ('collapse',)
        }),
    )

    @admin.display(
        description='Employee ID'
    )
    def employee_code_display(self, obj):

        return obj.employee.employee_code or '-'

    @admin.display(
        description='Employee'
    )
    def employee_name_display(self, obj):

        return obj.employee.employee.get_full_name() or (
            obj.employee.employee.username
        )


# ============================================================
# EMPLOYEE TRANSACTION
# ============================================================

@admin.register(EmployeeTransaction)
class EmployeeTransactionAdmin(admin.ModelAdmin):

    list_display = (
        'employee',
        'transaction_type',
        'transaction_date',
        'amount',
        'status',
        'reference_number',
        'applied_by',
        'approved_by',
        'approved_at',
        'created_at',
    )

    list_filter = (
        'transaction_type',
        'status',
        'transaction_date',
        'created_at',
    )

    search_fields = (
        'employee__employee_code',
        'employee__employee__username',
        'employee__employee__first_name',
        'employee__employee__last_name',
        'reference_number',
        'description',
    )

    date_hierarchy = 'transaction_date'

    ordering = (
        '-transaction_date',
        '-created_at',
    )

    readonly_fields = (
        'approved_at',
        'created_at',
        'updated_at',
    )

    fieldsets = (

        ('Transaction', {
            'fields': (
                'employee',
                'transaction_type',
                'transaction_date',
                'amount',
                'status',
            )
        }),

        ('Reference', {
            'fields': (
                'reference_number',
                'description',
            )
        }),

        ('Approval', {
            'fields': (
                'applied_by',
                'approved_by',
                'approved_at',
                'rejection_reason',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',)
        }),
    )


# ============================================================
# EMPLOYEE REIMBURSEMENT
# ============================================================

@admin.register(EmployeeReimbursement)
class EmployeeReimbursementAdmin(admin.ModelAdmin):

    list_display = (
        'request_id',
        'employee_code_display',
        'employee_name_display',
        'request_type',
        'category',
        'amount',
        'status',
        'created_at',
        'approved_at',
        'rejected_at',
        'settled_at',
    )

    # Temporarily keep only non-datetime filters
    list_filter = (
        'request_type',
        'category',
        'status',
    )

    search_fields = (
        'request_id',
        'employee__username',
        'employee__first_name',
        'employee__last_name',
        'employee__email',
        'employee__salary_profile__employee_code',
        'description',
        'remarks',
    )

    # Temporarily disable date hierarchy
    # date_hierarchy = 'created_at'

    ordering = ('-created_at',)

    readonly_fields = (
        'request_id',
        'created_at',
        'updated_at',
        'approved_at',
        'rejected_at',
        'settled_at',
    )

    fieldsets = (
        ('Request Information', {
            'fields': (
                'request_id',
                'employee',
                'request_type',
                'category',
                'amount',
                'status',
            )
        }),
        ('Description & Document', {
            'fields': (
                'description',
                'document_file',
                'remarks',
            )
        }),
        ('Approval Audit', {
            'fields': (
                'approved_by',
                'approved_at',
                'rejected_by',
                'rejected_at',
            )
        }),
        ('Settlement', {
            'fields': ('settled_at',)
        }),
        ('System Audit', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    @admin.display(description='Employee ID')
    def employee_code_display(self, obj):
        profile = getattr(obj.employee, 'salary_profile', None)
        if profile:
            return profile.employee_code or '-'
        return '-'

    @admin.display(description='Employee')
    def employee_name_display(self, obj):
        return obj.employee.get_full_name() or obj.employee.username
    
# ============================================================
# VENDOR PAYABLE
# ============================================================

@admin.register(VendorPayable)
class VendorPayableAdmin(admin.ModelAdmin):

    list_display = (
        'payment_id',
        'manifest',
        'vendor',
        'payment_date',
        'amount',
        'amount_paid_display',
        'balance_display',
        'status',
        'created_at',
        'updated_at',
    )

    list_filter = (
        'status',
        'vendor',
        'payment_date',
        'created_at',
    )

    search_fields = (
        'payment_id',
        'manifest__manifest_id',
        'vendor__vendor_code',
        'vendor__vendor_name',
    )

    date_hierarchy = 'payment_date'

    ordering = (
        '-payment_date',
        '-id',
    )

    readonly_fields = (
        'payment_id',
        'amount_paid_display',
        'balance_display',
        'created_at',
        'updated_at',
    )

    fieldsets = (

        ('Payable Information', {
            'fields': (
                'payment_id',
                'manifest',
                'vendor',
                'payment_date',
                'status',
            )
        }),

        ('Financial Details', {
            'fields': (
                'amount',
                'amount_paid_display',
                'balance_display',
            )
        }),

        ('Audit', {
            'fields': (
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',)
        }),
    )

    @admin.display(
        description='Amount Paid'
    )
    def amount_paid_display(self, obj):

        return f"₹ {obj.amount_paid:,.2f}"

    @admin.display(
        description='Balance'
    )
    def balance_display(self, obj):

        return f"₹ {obj.balance:,.2f}"

class PaymentTransactionAdminForm(forms.ModelForm):

    payment_to = forms.ChoiceField(
        label="Payment To",
        required=True,
        choices=(),
    )

    class Meta:
        model = PaymentTransaction
        fields = [
            "payment_type", 
            "payment_date",
            "amount",
            "payment_mode",
            "payment_ref_number",
            "salary",
            "reimbursement",
            "payable",
            "remarks",
            "status",
            "created_by",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        employee_choices = []

        employees = EmployeeSalaryProfile.objects.filter(
            is_active=True
        ).select_related("employee")

        for employee in employees:
            employee_name = (
                employee.employee.get_full_name()
                or employee.employee.username
            )

            employee_choices.append(
                (
                    f"employee:{employee.pk}",
                    f"{employee.employee_id} - {employee_name}",
                )
            )

        vendor_choices = []

        vendors = VendorMaster.objects.filter(
            is_active=True
        )

        for vendor in vendors:
            vendor_choices.append(
                (
                    f"vendor:{vendor.pk}",
                    f"{vendor.vendor_code} - {vendor.vendor_name}",
                )
            )

        self.fields["payment_to"].choices = [
            ("Employees", employee_choices),
            ("Vendors", vendor_choices),
        ]

        # Existing transaction
        if self.instance and self.instance.pk:

            content_type = self.instance.payment_to_content_type
            object_id = self.instance.payment_to_object_id

            if content_type and object_id:

                if content_type.model == "employeesalaryprofile":
                    self.fields["payment_to"].initial = (
                        f"employee:{object_id}"
                    )

                elif content_type.model == "vendormaster":
                    self.fields["payment_to"].initial = (
                        f"vendor:{object_id}"
                    )

    def clean_payment_to(self):

        value = self.cleaned_data.get("payment_to")

        if not value:
            raise forms.ValidationError(
                "Please select Payment To."
            )

        try:
            recipient_type, object_id = value.split(":", 1)
            object_id = int(object_id)
        except (ValueError, AttributeError):
            raise forms.ValidationError(
                "Invalid Payment To selection."
            )

        if recipient_type == "employee":

            if not EmployeeSalaryProfile.objects.filter(
                pk=object_id,
                is_active=True,
            ).exists():
                raise forms.ValidationError(
                    "Selected employee does not exist or is inactive."
                )

        elif recipient_type == "vendor":

            if not VendorMaster.objects.filter(
                pk=object_id,
                is_active=True,
            ).exists():
                raise forms.ValidationError(
                    "Selected vendor does not exist or is inactive."
                )

        else:
            raise forms.ValidationError(
                "Invalid Payment To type."
            )

        return value

    def save(self, commit=True):

        instance = super().save(commit=False)

        recipient_type, object_id = self.cleaned_data[
            "payment_to"
        ].split(":", 1)

        object_id = int(object_id)

        if recipient_type == "employee":

            instance.payment_to_content_type = (
                ContentType.objects.get_for_model(
                    EmployeeSalaryProfile
                )
            )

        elif recipient_type == "vendor":

            instance.payment_to_content_type = (
                ContentType.objects.get_for_model(
                    VendorMaster
                )
            )

        instance.payment_to_object_id = object_id

        if commit:
            instance.save()

        return instance
    
# ============================================================
# PAYMENT TRANSACTION ADMIN
# CENTRAL PAYMENT LEDGER
# ============================================================

class PaymentTransactionForm(forms.ModelForm):

    payment_to = forms.ChoiceField(
        label="Payment To",
        required=True,
        choices=[]
    )

    class Meta:
        model = PaymentTransaction

        fields = (
            'payment_type',
            'payment_date',
            'amount',
            'payment_mode',
            'payment_ref_number',
            'salary',
            'reimbursement',
            'payable',
            'remarks',
            'status',
            'created_by',
        )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        choices = [
            (
                'EMPLOYEES',
                [
                    (
                        f"employee:{employee.id}",
                        (
                            f"Employee - "
                            f"{employee.employee_code} - "
                            f"{employee.employee.get_full_name() or employee.employee.username}"
                        )
                    )
                    for employee in EmployeeSalaryProfile.objects.filter(
                        status='Active'
                    ).select_related('employee')
                ]
            ),
            (
                'VENDORS',
                [
                    (
                        f"vendor:{vendor.id}",
                        (
                            f"Vendor - "
                            f"{vendor.vendor_code} - "
                            f"{vendor.vendor_name}"
                        )
                    )
                    for vendor in VendorMaster.objects.filter(
                        status='Active'
                    )
                ]
            ),
        ]

        self.fields['payment_to'].choices = choices

        # Existing record
        if self.instance and self.instance.pk:

            recipient = self.instance.payment_to

            if isinstance(
                recipient,
                EmployeeSalaryProfile
            ):
                self.initial['payment_to'] = (
                    f"employee:{recipient.id}"
                )

            elif isinstance(
                recipient,
                VendorMaster
            ):
                self.initial['payment_to'] = (
                    f"vendor:{recipient.id}"
                )

    def clean_payment_to(self):

        value = self.cleaned_data.get(
            'payment_to'
        )

        if not value:
            raise forms.ValidationError(
                "Please select Payment To."
            )

        try:
            recipient_type, recipient_id = (
                value.split(':', 1)
            )
            recipient_id = int(recipient_id)

        except (
            ValueError,
            AttributeError
        ):
            raise forms.ValidationError(
                "Invalid Payment To."
            )

        if recipient_type == 'employee':

            try:
                recipient = (
                    EmployeeSalaryProfile.objects
                    .select_related('employee')
                    .get(
                        id=recipient_id,
                        status='Active'
                    )
                )

            except EmployeeSalaryProfile.DoesNotExist:

                raise forms.ValidationError(
                    "Selected employee does not exist."
                )

        elif recipient_type == 'vendor':

            try:
                recipient = (
                    VendorMaster.objects
                    .get(
                        id=recipient_id,
                        status='Active'
                    )
                )

            except VendorMaster.DoesNotExist:

                raise forms.ValidationError(
                    "Selected vendor does not exist."
                )

        else:

            raise forms.ValidationError(
                "Invalid Payment To type."
            )

        return value

    def save(
        self,
        commit=True
    ):

        instance = super().save(
            commit=False
        )

        value = self.cleaned_data[
            'payment_to'
        ]

        recipient_type, recipient_id = (
            value.split(':', 1)
        )

        recipient_id = int(
            recipient_id
        )

        if recipient_type == 'employee':

            recipient = (
                EmployeeSalaryProfile.objects.get(
                    id=recipient_id
                )
            )

        else:

            recipient = (
                VendorMaster.objects.get(
                    id=recipient_id
                )
            )

        instance.payment_to_content_type = (
            ContentType.objects.get_for_model(
                recipient
            )
        )

        instance.payment_to_object_id = (
            recipient.pk
        )

        if commit:
            instance.save()
            self.save_m2m()

        return instance


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):

    form = PaymentTransactionForm

    list_display = (
        'transaction_id',
        'payment_type',
        'payment_to_display',
        'payment_date',
        'amount_display',
        'payment_mode',
        'payment_ref_number',
        'status',
        'created_by',
        'created_at',
    )

    list_filter = (
        'payment_type',
        'payment_mode',
        'status',
        'payment_date',
        'created_at',
    )

    search_fields = (
        'transaction_id',
        'payment_ref_number',
        'created_by__username',
        'salary__payment_id',
        'reimbursement__request_id',
        'payable__payment_id',
        'payable__vendor__vendor_name',
        'payable__manifest__manifest_id',
    )

    date_hierarchy = 'payment_date'

    ordering = (
        '-payment_date',
        '-id',
    )

    readonly_fields = (
        'transaction_id',
        'created_at',
        'updated_at',
        'payment_to_type_display',
        'payment_to_name_display',
    )

    fieldsets = (

        (
            'Payment Information',
            {
                'fields': (
                    'transaction_id',
                    'payment_type',
                    'payment_to',
                    'payment_date',
                    'amount',
                    'payment_mode',
                    'payment_ref_number',
                )
            }
        ),

        (
            'Source Document',
            {
                'fields': (
                    'salary',
                    'reimbursement',
                    'payable',
                ),
                'classes': (
                    'collapse',
                ),
            }
        ),

        (
            'Payment To Details',
            {
                'fields': (
                    'payment_to_type_display',
                    'payment_to_name_display',
                )
            }
        ),

        (
            'Remarks',
            {
                'fields': (
                    'remarks',
                )
            }
        ),

        (
            'Status & Audit',
            {
                'fields': (
                    'status',
                    'created_by',
                    'created_at',
                    'updated_at',
                )
            }
        ),
    )

    @admin.display(
        description='Payment To'
    )
    def payment_to_display(self, obj):

        return obj.payment_to_name

    @admin.display(
        description='Amount'
    )
    def amount_display(self, obj):

        return f"₹ {obj.amount:,.2f}"

    @admin.display(
        description='Payment To Type'
    )
    def payment_to_type_display(self, obj):

        return obj.payment_to_type

    @admin.display(
        description='Payment To Name'
    )
    def payment_to_name_display(self, obj):

        return obj.payment_to_name

    form = PaymentTransactionAdminForm

    list_display = (
        'transaction_id',
        'payment_type',
        'payment_to_display',
        'payment_date',
        'amount_display',
        'payment_mode',
        'payment_ref_number',
        'status',
        'created_by',
        'created_at',
    )

    list_filter = (
        'payment_type',
        'payment_mode',
        'status',
        'payment_date',
        'created_at',
    )

    search_fields = (
        'transaction_id',
        'payment_ref_number',
        'payment_to_object_id',
        'created_by__username',

        'salary__payment_id',

        'reimbursement__request_id',

        'payable__payment_id',
        'payable__vendor__vendor_name',
        'payable__manifest__manifest_id',
    )

    date_hierarchy = 'payment_date'

    ordering = (
        '-payment_date',
        '-id',
    )

    readonly_fields = (
        'transaction_id',
        'created_at',
        'updated_at',
        'payment_to_type_display',
        'payment_to_name_display',
    )

    fieldsets = (

        # ----------------------------------------------------
        # PAYMENT
        # ----------------------------------------------------

        ('Payment Information', {
            'fields': (
                'transaction_id',
                'payment_type',
                'payment_to',
                'payment_date',
                'amount',
                'payment_mode',
                'payment_ref_number',
                'status',
            )
        }),

        # ----------------------------------------------------
        # SOURCE DOCUMENT
        # ----------------------------------------------------

        ('Source Document', {
            'fields': (
                'salary',
                'reimbursement',
                'payable',
            ),
            'description': (
                'Select the source document related to this '
                'actual payment. Only the applicable source '
                'should normally be selected.'
            )
        }),

        # ----------------------------------------------------
        # PAYMENT TO INFORMATION
        # ----------------------------------------------------

        ('Payment To Details', {
            'fields': (
                'payment_to_type_display',
                'payment_to_name_display',
            ),
            'classes': ('collapse',)
        }),

        # ----------------------------------------------------
        # REMARKS
        # ----------------------------------------------------

        ('Remarks', {
            'fields': (
                'remarks',
            )
        }),

        # ----------------------------------------------------
        # AUDIT
        # ----------------------------------------------------

        ('Audit Information', {
            'fields': (
                'created_by',
                'created_at',
                'updated_at',
            ),
            'classes': ('collapse',)
        }),
    )

    # ========================================================
    # PAYMENT TO
    # ========================================================

    @admin.display(
        description='Payment To'
    )
    def payment_to_display(self, obj):

        return obj.payment_to_name

    @admin.display(
        description='Payment To Type'
    )
    def payment_to_type_display(self, obj):

        return obj.payment_to_type or '-'

    @admin.display(
        description='Payment To Name'
    )
    def payment_to_name_display(self, obj):

        return obj.payment_to_name

    # ========================================================
    # AMOUNT
    # ========================================================

    @admin.display(
        description='Amount'
    )
    def amount_display(self, obj):

        return f"₹ {obj.amount:,.2f}"

from django.contrib import admin
from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'gstin',
        'phone',
        'email',
        'website',
        'created_at',
    )

    search_fields = (
        'name',
        'gstin',
        'phone',
        'email',
    )

    list_filter = (
        'created_at',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    fieldsets = (
        (
            'Company Information',
            {
                'fields': (
                    'name',
                    'logo',
                    'address',
                    'gstin',
                )
            }
        ),
        (
            'Contact Information',
            {
                'fields': (
                    'phone',
                    'phone_secondary',
                    'email',
                    'website',
                )
            }
        ),
        (
            'Tracking & CN Settings',
            {
                'fields': (
                    'tracking_url',
                    'footer_text',
                )
            }
        ),
        (
            'System Information',
            {
                'fields': (
                    'created_at',
                    'updated_at',
                )
            }
        ),
    )
    

@admin.register(FleetKilometerEntry)
class FleetKilometerEntryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'date',
        'fleet',
        'check_in_time',
        'opening_km',
        'check_out_time',
        'closing_km',
        'total_km',
        'status',
    )

    list_filter = (
        'date',
        'status',
        'fleet',
    )

    search_fields = (
        'fleet__vehicle_number',
    )

    ordering = (
        '-date',
        '-id',
    )

    readonly_fields = (
        'total_km',
    )


@admin.register(EmployeeAdvanceRecovery)
class EmployeeAdvanceRecoveryAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'advance',
        'salary',
        'amount_recovered',
        'recovered_by',
    )

    # Temporarily disable the date filter to diagnose
    list_filter = ()

    search_fields = (
        'advance__request_id',
        'salary__payment_id',
        'recovered_by__username',
    )

    readonly_fields = (
        'created_at',
    )

    ordering = ('-created_at',)

    list_per_page = 25



@admin.register(DropdownMaster)
class DropdownMasterAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'category',
        'code',
        'name',
        'user_company',
        'is_active',
        'sort_order',
    )

    list_filter = (
        'category',
        'user_company',
        'is_active',
    )

    search_fields = (
        'category',
        'code',
        'name',
    )

    list_editable = (
        'is_active',
        'sort_order',
    )

    ordering = (
        'category',
        'sort_order',
        'name',
    )

    list_per_page = 50