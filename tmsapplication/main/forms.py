import logging

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.forms import modelformset_factory
from .models import Shipment, Manifest, CustomUser, Content, VendorMaster, TripOutToVendor,Fleet,FleetKilometerEntry,DropdownMaster, EmployeeSalaryProfile
from django import forms
from django.db.models import Q


logger = logging.getLogger(__name__)


class DynamicShipmentDropdownMixin:

    DROPDOWN_FIELDS = {
        "payment_mode": "PAYMENT_MODE",
        "shipment_type": "SHIPMENT_TYPE",
        "shipment_mode": "SHIPMENT_MODE",
        "status": "SHIPMENT_STATUS",
        "vehicle_type": "VEHICLE_TYPE",
        "pack_type": "PACKAGE_TYPE",
        "delivery_mode": "DELIVERY_MODE",
    }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.company = company

        if not self.company and self.instance and self.instance.pk:
            self.company = self.instance.user_company

        self.load_dynamic_dropdowns()

    def load_dynamic_dropdowns(self):

        company_id = getattr(self.company, "pk", None)

        logger.info(
            "Loading shipment dropdowns. Company ID: %s",
            company_id
        )

        for field_name, category in self.DROPDOWN_FIELDS.items():

            if field_name not in self.fields:
                continue

            old_field = self.fields[field_name]

            queryset = DropdownMaster.objects.filter(
                category=category,
                is_active=True
            )

            # Global dropdowns
            global_items = queryset.filter(
                user_company__isnull=True
            ).order_by("sort_order", "name", "id")

            # Company-specific dropdowns
            company_items = DropdownMaster.objects.none()

            if company_id:
                company_items = queryset.filter(
                    user_company_id=company_id
                ).order_by("sort_order", "name", "id")

            choices_by_code = {}

            for item in global_items:
                code = str(item.code).strip()
                choices_by_code[code] = item.name

            # Company records override global records with the same code
            for item in company_items:
                code = str(item.code).strip()
                choices_by_code[code] = item.name

            # Preserve existing value when editing
            current_value = None

            if self.instance and self.instance.pk:
                current_value = getattr(
                    self.instance,
                    field_name,
                    None
                )

            if current_value not in (None, ""):
                current_value = str(current_value).strip()

                if current_value not in choices_by_code:
                    choices_by_code[current_value] = current_value

            choices = [
                ("", "---------")
            ] + [
                (code, name)
                for code, name in choices_by_code.items()
            ]

            self.fields[field_name] = forms.ChoiceField(
                choices=choices,
                required=old_field.required,
                label=old_field.label,
                help_text=old_field.help_text,
                widget=forms.Select(
                    attrs={
                        **old_field.widget.attrs,
                        "class": old_field.widget.attrs.get(
                            "class",
                            "form-control"
                        )
                    }
                )
            )

            logger.info(
                "Dropdown field=%s category=%s company=%s choices=%s",
                field_name,
                category,
                company_id,
                list(choices_by_code.keys())
            )

class BaseShipmentForm(
    DynamicShipmentDropdownMixin,
    forms.ModelForm
):

    class Meta:
        model = Shipment

        exclude = [
            "consignment_no",
            "no_article",
            "item_count",
            "actual_weight",
            "charged_weight",
            "length_ft",
            "width_ft",
            "height",
            "total_dfc",
            "delivery_date",
            "pod_scan",
            "pod_link",
            "created_at",
            "updated_at",
        ]

        widgets = {
            "date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),

            "pickedup_date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),

            "estimated_delivery_date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),

            "appointment_date": forms.DateInput(attrs={
                "type": "date",
                "class": "form-control"
            }),

            "value": forms.NumberInput(attrs={
                "step": "0.01",
                "class": "form-control"
            }),

            "pack_type": forms.Select(attrs={
                "class": "form-control"
            }),

            "total_quantity": forms.NumberInput(attrs={
                "min": 1,
                "class": "form-control manual-input",
                "placeholder": "Enter total quantity manually",
                "title": "Manual entry - not auto-calculated"
            }),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(
            *args,
            company=company,
            **kwargs
        )

        optional_fields = [
            "vendor",
            "billto_customer",
            "so_number",
            "ro_number",
            "boe_num",
            "ewaybill_number",
            "additional_ref_number",
            "consignor_gst",
            "consignee_gst",
            "consignor_contact_person",
            "consignee_contact_person",
            "consignor_contact",
            "consignee_contact",
            "estimated_delivery_date",
            "appointment_date",
            "remark",
            "pickedup_date",
        ]

        for field_name in optional_fields:
            if field_name in self.fields:
                self.fields[field_name].required = False


class ShipmentForm(BaseShipmentForm):

    class Meta(BaseShipmentForm.Meta):
        pass


class ShipmentUpdateForm(BaseShipmentForm):

    class Meta(BaseShipmentForm.Meta):

        exclude = [
            "consignment_no",
            "user_company",  # Preserve existing shipment company
            "no_article",
            "item_count",
            "actual_weight",
            "charged_weight",
            "length_ft",
            "width_ft",
            "height",
            "total_dfc",
            "created_at",
            "updated_at",
        ]

        widgets = {
            **BaseShipmentForm.Meta.widgets,

            "pod_scan": forms.FileInput(attrs={
                "accept": ".pdf,.jpg,.jpeg,.png",
                "class": "form-control"
            }),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(
            *args,
            company=company,
            **kwargs
        )

        optional_fields = [
            "pickedup_date",
            "delivery_date",
            "so_number",
            "ro_number",
            "boe_num",
            "ewaybill_number",
            "additional_ref_number",
            "consignor_gst",
            "consignee_gst",
            "vendor",
            "billto_customer",
            "remark",
            "pod_scan",
            "pod_link",
        ]

        for field_name in optional_fields:
            if field_name in self.fields:
                self.fields[field_name].required = False


class ContentForm(forms.ModelForm):
    """Form for individual content items - updated to match new model structure"""

    class Meta:
        model = Content
        fields = [
            "count_of_box", "box_weight", "box_height",
            "box_length", "box_width"
        ]

        widgets = {
            'count_of_box': forms.NumberInput(attrs={
                'min': '1',
                'step': '1',
                'class': 'form-control'
            }),
            'box_weight': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01',
                'class': 'form-control'
            }),
            'box_length': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01',
                'class': 'form-control',
                'placeholder': 'Length in cm'
            }),
            'box_width': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01',
                'class': 'form-control',
                'placeholder': 'Width in cm'
            }),
            'box_height': forms.NumberInput(attrs={
                'min': '0.01',
                'step': '0.01',
                'class': 'form-control',
                'placeholder': 'Height in cm'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Set all fields as required
        for field_name, field in self.fields.items():
            field.required = True


ContentFormSet = modelformset_factory(
    Content,
    form=ContentForm,
    extra=1,  # Start with 1 extra form
    can_delete=True,
    min_num=1,  # At least 1 content item required
    validate_min=True
)


class CustomUserCreationForm(UserCreationForm):
    """Form for creating custom users"""

    class Meta:
        model = CustomUser
        fields = [
            'username',
            'email',
            'gender',
            'phone_number',
            'usertype',
            'company_name',
            'branch',
            'role',
            'password1',
            'password2',
        ]

        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'usertype': forms.Select(attrs={'class': 'form-control'}),
            'company_name': forms.Select(attrs={'class': 'form-control'}),
            'branch': forms.Select(attrs={'class': 'form-control'}),
            'role': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Set optional fields
        optional_fields = ['company_name', 'branch']
        for field_name in optional_fields:
            if field_name in self.fields:
                self.fields[field_name].required = False

    def clean(self):
        cleaned_data = super().clean()
        usertype = cleaned_data.get('usertype')
        company_name = cleaned_data.get('company_name')

        if usertype == 'External' and not company_name:
            self.add_error('company_name', 'External users must have a company assigned.')

        if usertype == 'Internal' and company_name:
            self.add_error('company_name', 'Internal users should not have a company assigned.')

        return cleaned_data


from django import forms
from django.db.models import Case, When, Value, IntegerField, Q

class ManifestForm(forms.ModelForm):
    """Form for creating and updating manifests."""

    class Meta:
        model = Manifest

        exclude = [
            'manifest_id',
            'created_at',
            'total_freight',
            'balance_freight',
            'total_articles'
        ]

        widgets = {
            'base_freight': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter base freight',
                'step': '0.01'
            }),

            'advance_amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter advance amount',
                'step': '0.01'
            }),

            'additional_freight': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter additional freight',
                'step': '0.01'
            }),

            'origin_branch': forms.TextInput(attrs={
                'class': 'form-control'
            }),

            'destination_branch': forms.TextInput(attrs={
                'class': 'form-control'
            }),

            'vehicle_no': forms.TextInput(attrs={
                'class': 'form-control'
            }),

            'driver_name': forms.TextInput(attrs={
                'class': 'form-control'
            }),

            'driver_contact': forms.TextInput(attrs={
                'class': 'form-control'
            }),

            'shipments': forms.CheckboxSelectMultiple(),
        }

    # ==========================================================
    # INITIALIZATION
    # ==========================================================

    def __init__(self, *args, **kwargs):

        self.user = kwargs.pop('user', None)

        super().__init__(*args, **kwargs)

        # ======================================================
        # CREATE MODE
        # ======================================================

        if self.instance and self.instance.pk:

            # UPDATE MODE

            # Existing shipments assigned to current manifest
            current_shipment_ids = list(
                self.instance.shipments.values_list(
                    'pk',
                    flat=True
                )
            )

            # Shipments assigned to other manifests
            other_manifest_shipment_ids = (
                Manifest.objects
                .exclude(pk=self.instance.pk)
                .values_list(
                    'shipments__pk',
                    flat=True
                )
                .distinct()
            )

            # Existing shipments + available new shipments
            queryset = Shipment.objects.filter(
                Q(pk__in=current_shipment_ids) |
                ~Q(pk__in=other_manifest_shipment_ids)
            )

            # Company restriction
            shipment_has_company = any(
                field.name == 'company'
                for field in Shipment._meta.get_fields()
            )

            if (
                self.user
                and shipment_has_company
                and getattr(self.user, 'company_id', None)
            ):

                queryset = queryset.filter(
                    company=self.user.company
                )

            # ==================================================
            # EXISTING SELECTED SHIPMENTS FIRST
            # ==================================================

            queryset = queryset.annotate(
                selection_order=Case(
                    When(
                        pk__in=current_shipment_ids,
                        then=Value(0)
                    ),
                    default=Value(1),
                    output_field=IntegerField()
                )
            ).order_by(
                'selection_order',
                '-id'
            )

        else:

            # CREATE MODE

            # Exclude shipments already assigned to manifests
            assigned_shipment_ids = (
                Manifest.objects
                .values_list(
                    'shipments__pk',
                    flat=True
                )
                .distinct()
            )

            queryset = Shipment.objects.exclude(
                pk__in=assigned_shipment_ids
            )

            # Company restriction
            shipment_has_company = any(
                field.name == 'company'
                for field in Shipment._meta.get_fields()
            )

            if (
                self.user
                and shipment_has_company
                and getattr(self.user, 'company_id', None)
            ):

                queryset = queryset.filter(
                    company=self.user.company
                )

            queryset = queryset.order_by('-id')

        # Assign final shipment queryset
        self.fields['shipments'].queryset = queryset

        # ======================================================
        # OPTIONAL FIELDS
        # ======================================================

        optional_fields = [
            'vendor_name',
            'origin_branch',
            'destination_branch',
            'vehicle_no',
            'driver_name',
            'driver_contact',
            'document',
            'additional_freight'
        ]

        for field_name in optional_fields:

            if field_name in self.fields:

                self.fields[field_name].required = False

        # ======================================================
        # DEFAULT VALUES
        # ======================================================

        if not self.instance.pk:

            self.fields['base_freight'].initial = 0.00

            self.fields['additional_freight'].initial = 0.00

            self.fields['advance_amount'].initial = 0.00

    # ==========================================================
    # VALIDATION AND CALCULATIONS
    # ==========================================================

    def clean(self):

        cleaned_data = super().clean()

        shipments = cleaned_data.get('shipments')

        base_freight = (
            cleaned_data.get('base_freight') or 0
        )

        additional_freight = (
            cleaned_data.get('additional_freight') or 0
        )

        advance_amount = (
            cleaned_data.get('advance_amount') or 0
        )

        # ======================================================
        # SHIPMENT VALIDATION
        # ======================================================

        if not shipments or not shipments.exists():

            self.add_error(
                'shipments',
                'At least one shipment must be selected.'
            )

        # ======================================================
        # FREIGHT CALCULATION
        # ======================================================

        total_freight = (
            base_freight + additional_freight
        )

        balance_freight = (
            total_freight - advance_amount
        )

        cleaned_data['total_freight_calculated'] = (
            total_freight
        )

        cleaned_data['balance_freight_calculated'] = (
            balance_freight
        )

        # ======================================================
        # TOTAL ARTICLE CALCULATION
        # ======================================================

        if shipments:

            total_articles = sum(
                shipment.no_article or 0
                for shipment in shipments
            )

        else:

            total_articles = 0

        cleaned_data['total_articles_calculated'] = (
            total_articles
        )

        return cleaned_data

class PODUploadForm(forms.ModelForm):
    """Proof of Delivery upload form."""

    class Meta:
        model = Shipment
        fields = [
            'pod_scan',
            'pod_link',
            'delivery_date',
            'status',
        ]

        widgets = {
            'pod_scan': forms.FileInput(attrs={
                'accept': '.pdf,.jpg,.jpeg,.png',
                'class': 'form-control',
            }),
            'pod_link': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://example.com/pod-link',
            }),
            'delivery_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
            'status': forms.Select(attrs={
                'class': 'form-control',
            }),
        }

    def __init__(self, *args, **kwargs):
        company = kwargs.pop('company', None)
        super().__init__(*args, **kwargs)

        if company is None and self.instance and self.instance.pk:
            company = self.instance.user_company

        # POD link, POD file and delivery date are optional fields.
        self.fields['pod_link'].required = False
        self.fields['pod_scan'].required = False
        self.fields['delivery_date'].required = False
        self.fields['status'].required = False

        # Load all active global and company-specific statuses.
        dropdowns = DropdownMaster.objects.filter(
            category='SHIPMENT_STATUS',
            is_active=True,
        )

        if company:
            dropdowns = dropdowns.filter(
                Q(user_company=company) |
                Q(user_company__isnull=True)
            )
        else:
            dropdowns = dropdowns.filter(
                user_company__isnull=True
            )

        dropdowns = dropdowns.order_by(
            'sort_order', 'name', 'id'
        )

        # Company-specific choices override global choices.
        status_map = {}

        for item in dropdowns:
            code = str(item.code).strip()

            if (
                code not in status_map or
                (
                    company and
                    item.user_company_id == company.id
                )
            ):
                status_map[code] = item.name

        # Preserve existing status even if its dropdown is inactive.
        current_status = str(
            self.instance.status or ''
        ).strip()

        if current_status and current_status not in status_map:
            existing = DropdownMaster.objects.filter(
                category='SHIPMENT_STATUS',
                code=current_status,
            ).first()

            if existing:
                status_map[current_status] = existing.name

        self.fields['status'].choices = [
            ('', 'Select Shipment Status')
        ] + list(status_map.items())

        if current_status:
            self.initial['status'] = current_status

    def clean(self):
        cleaned_data = super().clean()

        pod_scan = cleaned_data.get('pod_scan')
        pod_link = cleaned_data.get('pod_link')
        status = cleaned_data.get('status')

        status_name = dict(
            self.fields['status'].choices
        ).get(str(status), '').strip().lower()

        # For delivered shipments, require either a POD file
        # or a POD link. The link itself is never mandatory.
        if status_name in ('delivered', 'partial delivered',
                           'partially delivered'):

            existing_file = bool(
                self.instance and self.instance.pod_scan
            )
            existing_link = bool(
                self.instance and self.instance.pod_link
            )

            if not (
                pod_scan or pod_link or
                existing_file or existing_link
            ):
                raise forms.ValidationError(
                    'Please upload a POD file or provide a POD link.'
                )

        return cleaned_data

class VendorMasterForm(forms.ModelForm):
    """Form for managing vendors"""

    class Meta:
        model = VendorMaster
        fields = [
            'vendor_name', 'billing_address', 'city', 'state', 'country',
            'gstn', 'pan', 'short_intro', 'active_till', 'status'
        ]

        widgets = {
            'vendor_name': forms.TextInput(attrs={'class': 'form-control'}),
            'billing_address': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'gstn': forms.TextInput(attrs={'class': 'form-control'}),
            'pan': forms.TextInput(attrs={'class': 'form-control'}),
            'short_intro': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'active_till': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Set optional fields
        optional_fields = ['gstn', 'pan', 'short_intro', 'active_till']
        for field_name in optional_fields:
            if field_name in self.fields:
                self.fields[field_name].required = False


class TripOutToVendorForm(forms.ModelForm):
    """Form for managing trips to vendors"""

    class Meta:
        model = TripOutToVendor
        fields = [
            'vendor', 'vehicle_type', 'vehicle_capacity', 'from_location',
            'destination', 'kilometer', 'trip_charge', 'additional_charge',
            'status'
        ]

        widgets = {
            'vendor': forms.Select(attrs={'class': 'form-control'}),
            'vehicle_type': forms.TextInput(attrs={'class': 'form-control'}),
            'vehicle_capacity': forms.NumberInput(attrs={
                'step': '0.01',
                'class': 'form-control',
                'placeholder': 'Capacity in MT'
            }),
            'from_location': forms.TextInput(attrs={'class': 'form-control'}),
            'destination': forms.TextInput(attrs={'class': 'form-control'}),
            'kilometer': forms.NumberInput(attrs={
                'step': '0.01',
                'class': 'form-control'
            }),
            'trip_charge': forms.NumberInput(attrs={
                'step': '0.01',
                'class': 'form-control'
            }),
            'additional_charge': forms.NumberInput(attrs={
                'step': '0.01',
                'class': 'form-control',
                'value': '0.00'
            }),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Set optional fields
        optional_fields = ['additional_charge']
        for field_name in optional_fields:
            if field_name in self.fields:
                self.fields[field_name].required = False

        # Set default value for additional_charge
        if 'additional_charge' in self.fields:
            self.fields['additional_charge'].initial = 0.00

    def clean(self):
        cleaned_data = super().clean()
        trip_charge = cleaned_data.get('trip_charge', 0)
        additional_charge = cleaned_data.get('additional_charge', 0)

        # Auto-calculate total_bill_amount (will be handled in model save method)
        if trip_charge is not None and additional_charge is not None:
            cleaned_data['total_bill_amount'] = trip_charge + additional_charge

        return cleaned_data


class ShipmentSearchForm(forms.Form):
    """Form for searching shipments using dynamic status dropdown."""

    consignment_no = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter consignment number'
        })
    )

    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        })
    )

    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        })
    )

    status = forms.ChoiceField(
        choices=[('', 'All Statuses')],
        required=False,
        widget=forms.Select(attrs={
            'class': 'form-control'
        })
    )

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['status'].choices = (
            Shipment.get_dropdown_choices(
                category='SHIPMENT_STATUS',
                company=company
            )
        )

        # Keep the search option at the top
        self.fields['status'].choices = [
            ('', 'All Statuses')
        ] + [
            (value, label)
            for value, label in self.fields['status'].choices
            if value
        ]

class BulkTrackingForm(forms.Form):
    """Form for bulk tracking shipments"""

    consignments = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 5,
            'class': 'form-control',
            'placeholder': 'Enter consignment numbers (one per line or separated by commas/spaces)'
        }),
        help_text='Enter multiple consignment numbers separated by commas, spaces, or new lines'
    )

    def clean_consignments(self):
        consignments = self.cleaned_data['consignments']
        if not consignments.strip():
            raise forms.ValidationError('Please enter at least one consignment number.')

        # Clean and validate consignment numbers
        consignment_list = [
            cn.strip() for cn in
            consignments.replace(',', ' ').replace('\n', ' ').split()
            if cn.strip()
        ]

        if not consignment_list:
            raise forms.ValidationError('Please enter valid consignment numbers.')

        if len(consignment_list) > 50:
            raise forms.ValidationError('Maximum 50 consignment numbers allowed per search.')

        return ' '.join(consignment_list)

from django import forms

from .models import (
    CustomUser,
    EmployeeSalaryProfile,
)


# ============================================================
# EMPLOYEE ACCOUNT / PERSONAL FORM
# ============================================================
from django import forms
from .models import CustomUser, EmployeeSalaryProfile


# ============================================================
# EMPLOYEE ACCOUNT / PERSONAL FORM
# ============================================================

class EmployeeForm(forms.ModelForm):

    class Meta:
        model = CustomUser

        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'gender',
            'phone_number',
            'usertype',
            'company_name',
            'branch',
            'role',
            'user_status',
        ]

        widgets = {
            'username': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'autocomplete': 'username',
                }
            ),

            'first_name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'last_name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'email': forms.EmailInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'gender': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),

            'phone_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'inputmode': 'tel',
                }
            ),

            'usertype': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),

            'company_name': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),

            'branch': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),

            'role': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),

            'user_status': forms.Select(
                attrs={
                    'class': 'form-select',
                }
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # ----------------------------------------------------
        # OPTIONAL FIELDS
        # ----------------------------------------------------

        for field_name in [
            'last_name',
            'email',
            'company_name',
            'branch',
        ]:

            if field_name in self.fields:
                self.fields[field_name].required = False

        # ----------------------------------------------------
        # LABELS
        # ----------------------------------------------------

        if 'phone_number' in self.fields:
            self.fields['phone_number'].label = 'Phone Number'

        if 'user_status' in self.fields:
            self.fields['user_status'].label = 'Account Status'

        if 'usertype' in self.fields:
            self.fields['usertype'].label = 'User Type'

        # ----------------------------------------------------
        # USERNAME
        # ----------------------------------------------------

        if 'username' in self.fields:
            self.fields['username'].help_text = (
                'Username must be unique.'
            )

#===========================================================
# EMPLOYEE SALARY PROFILE FORM
# ============================================================

class EmployeeSalaryProfileForm(forms.ModelForm):
    
    class Meta:

        model = EmployeeSalaryProfile

        fields = [
            'employee_code',

            'department',
            'designation',
            'joining_date',
            'employment_type',
            'is_active',

            'current_address',
            'current_city',
            'current_state',
            'current_pincode',

            'permanent_address',
            'permanent_city',
            'permanent_state',
            'permanent_pincode',

            'pan_number',
            'aadhaar_number',
            'uan_number',
            'pf_number',
            'esi_number',

            'bank_name',
            'account_holder_name',
            'account_number',
            'ifsc_code',
            'bank_branch',

            'basic_salary',
            'hra',
            'allowances',
            'deductions',

            'pf_applicable',
            'esi_applicable',
            'professional_tax_applicable',
        ]

        widgets = {

            'employee_code': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'readonly': 'readonly',
                }
            ),

            'department': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'designation': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'joining_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={
                    'type': 'date',
                    'class': 'form-control',
                }
            ),

            'employment_type': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'is_active': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input',
                }
            ),

            'current_address': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                }
            ),

            'current_city': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'current_state': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'current_pincode': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'inputmode': 'numeric',
                }
            ),

            'permanent_address': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                }
            ),

            'permanent_city': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'permanent_state': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'permanent_pincode': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'inputmode': 'numeric',
                }
            ),

            'pan_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'aadhaar_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'inputmode': 'numeric',
                }
            ),

            'uan_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'pf_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'esi_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'bank_name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'account_holder_name': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'account_number': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'inputmode': 'numeric',
                }
            ),

            'ifsc_code': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'bank_branch': forms.TextInput(
                attrs={
                    'class': 'form-control',
                }
            ),

            'basic_salary': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01',
                    'min': '0',
                }
            ),

            'hra': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01',
                    'min': '0',
                }
            ),

            'allowances': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01',
                    'min': '0',
                }
            ),

            'deductions': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01',
                    'min': '0',
                }
            ),

            'pf_applicable': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input',
                }
            ),

            'esi_applicable': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input',
                }
            ),

            'professional_tax_applicable': forms.CheckboxInput(
                attrs={
                    'class': 'form-check-input',
                }
            ),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Employee code is system identity.
        # It should not be changed accidentally.
        if 'employee_code' in self.fields:

            self.fields['employee_code'].required = False

            self.fields['employee_code'].disabled = True

        # All salary/profile fields are optional
        # because the model already supports blank/null
        # for these fields.
        for name, field in self.fields.items():

            if name not in [
                'basic_salary',
                'hra',
                'allowances',
                'deductions',
                'is_active',
                'pf_applicable',
                'esi_applicable',
                'professional_tax_applicable',
            ]:

                field.required = False

class FleetForm(forms.ModelForm):
    class Meta:
        model = Fleet
        fields = [
            'vehicle_number',
            'vehicle_type',
            'capacity_mt',
            'make',
            'model',
            'year_of_manufacture',
            'owner_name',
            'owner_contact',
            'branch',
            'status',
            'insurance_validity',
            'fitness_validity',
            'permit_validity',
            'pollution_validity',
            'remarks',
        ]

        widgets = {
            'vehicle_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Vehicle Number',
            }),

            'vehicle_type': forms.Select(attrs={
                'class': 'form-control',
            }),

            'capacity_mt': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'placeholder': 'Capacity in MT',
            }),

            'make': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Make',
            }),

            'model': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Model',
            }),

            'year_of_manufacture': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Year',
            }),

            'owner_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Owner Name',
            }),

            'owner_contact': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Owner Contact',
            }),

            'branch': forms.Select(attrs={
                'class': 'form-control',
            }),

            'status': forms.Select(attrs={
                'class': 'form-control',
            }),

            'insurance_validity': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'fitness_validity': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'permit_validity': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'pollution_validity': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),

            'remarks': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Remarks',
            }),
        }

from django import forms
from .models import Fleet, FleetKilometerEntry


class FleetCheckInForm(forms.ModelForm):
    class Meta:
        model = FleetKilometerEntry
        fields = [
            'fleet',
            'opening_km',
            'remarks',
        ]
        widgets = {
            'fleet': forms.Select(attrs={
                'class': 'form-control',
            }),
            'opening_km': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0',
                'placeholder': 'Enter Opening KM',
                'autocomplete': 'off',
                'required': 'required',
            }),
            'remarks': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Remarks',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['fleet'].queryset = Fleet.objects.filter(
            status='Active'
        ).order_by('vehicle_number')
        self.fields['fleet'].empty_label = 'Select Vehicle'

        # Opening KM must be provided for every check-in.
        self.fields['opening_km'].required = True

    def clean_opening_km(self):
        opening_km = self.cleaned_data.get('opening_km')

        if opening_km is None:
            raise forms.ValidationError(
                'Opening KM is required for vehicle check-in.'
            )

        if opening_km < 0:
            raise forms.ValidationError(
                'Opening KM cannot be negative.'
            )

        return opening_km


class FleetCheckOutForm(forms.ModelForm):

    class Meta:
        model = FleetKilometerEntry
        fields = [
            'closing_km',
            'remarks',
        ]

        widgets = {
            'closing_km': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Enter closing KM',
                    'step': '0.01',
                    'min': '0',
                    'required': True,
                }
            ),

            'remarks': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Enter checkout remarks (optional)',
                    'rows': 4,
                }
            ),
        }

        labels = {
            'closing_km': 'Closing KM',
            'remarks': 'Remarks',
        }