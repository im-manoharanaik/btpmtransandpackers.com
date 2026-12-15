from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from django.db.models import Sum, Count
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import uuid



class DropdownMaster(models.Model):

    CATEGORY_CHOICES = [
        ('PAYMENT_MODE', 'Payment Mode'),
        ('SHIPMENT_STATUS', 'Shipment Status'),
        ('SHIPMENT_TYPE', 'Shipment Type'),
        ('SHIPMENT_MODE', 'Shipment Mode'),
        ('VEHICLE_TYPE', 'Vehicle Type'),
        ('PACKAGE_TYPE', 'Package Type'),
    ]

    user_company = models.ForeignKey(
        'main.Company',
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    code = models.CharField(max_length=50)
    name = models.CharField(max_length=100)

    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['category', 'sort_order', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['user_company', 'category', 'code'],
                name='unique_dropdown_company_category_code'
            )
        ]

    def __str__(self):
        return f"{self.category} - {self.name}"


class Company(models.Model):
    name = models.CharField(max_length=200)
    logo = models.ImageField(upload_to="company/", blank=True, null=True)

    address = models.TextField(blank=True)
    gstin = models.CharField(max_length=50, blank=True)

    phone = models.CharField(max_length=30, blank=True)
    phone_secondary = models.CharField(max_length=30, blank=True)

    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)

    tracking_url = models.URLField(blank=True)

    footer_text = models.CharField(
        max_length=255,
        blank=True,
        default="Your Trusted Logistics Partner"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class CustomerMaster(models.Model):
    """Customer Master for managing customer information"""

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    customer_id = models.CharField(max_length=50, unique=True, editable=False)
    company_name = models.CharField(max_length=255, blank=True, null=True)
    billing_address = models.TextField()
    city = models.CharField(max_length=100)
    pin_code = models.CharField(max_length=10)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default='India')

    # Tax Information
    gstn = models.CharField(max_length=20, blank=True, null=True)
    pan = models.CharField(max_length=20, blank=True, null=True)
    cin = models.CharField(max_length=30, blank=True, null=True)

    # Contact Information
    contact_person = models.CharField(max_length=100)
    contact_number = models.CharField(max_length=20)
    email_id = models.EmailField()

    # Contract Information
    contract_date_from = models.DateField()
    contract_date_to = models.DateField()

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Customer"
        verbose_name_plural = "Customers"
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.customer_id:
            self.customer_id = self.generate_customer_id()
        super().save(*args, **kwargs)

    def generate_customer_id(self):
        return f"CUST-{uuid.uuid4().hex[:6].upper()}"

    def __str__(self):
        return f"{self.company_name} ({self.customer_id})"


class Branch(models.Model):
    """Branch Master for managing company branches"""

    branch_code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    address = models.TextField()
    city = models.CharField(max_length=50)
    state = models.CharField(max_length=50)
    pincode = models.CharField(max_length=10)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Branch"
        verbose_name_plural = "Branches"
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.city})"


class Fleet(models.Model):

    VEHICLE_TYPE_CHOICES = [
        ('Truck', 'Truck'),
        ('Trailer', 'Trailer'),
        ('Container', 'Container'),
        ('Tempo', 'Tempo'),
        ('Van', 'Van'),
        ('Other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    vehicle_number = models.CharField(
        max_length=20,
        unique=True
    )

    vehicle_type = models.CharField(
        max_length=20,
        choices=VEHICLE_TYPE_CHOICES
    )

    capacity_mt = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        help_text="Capacity in Metric Tons"
    )

    make = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    model = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    year_of_manufacture = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    # =====================================================
    # DRIVER ASSIGNMENT
    # =====================================================

    driver = models.ForeignKey(
        'CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_vehicles',
        limit_choices_to={'is_active': True},
        verbose_name='Assigned Driver'
)

    # Owner Information

    owner_name = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    owner_contact = models.CharField(
        max_length=15,
        blank=True,
        null=True
    )

    branch = models.ForeignKey(
        'Branch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='Active'
    )

    # Document Validity

    insurance_validity = models.DateField(
        blank=True,
        null=True
    )

    fitness_validity = models.DateField(
        blank=True,
        null=True
    )

    permit_validity = models.DateField(
        blank=True,
        null=True
    )

    pollution_validity = models.DateField(
        blank=True,
        null=True
    )

    remarks = models.TextField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = "Fleet Vehicle"
        verbose_name_plural = "Fleet Vehicles"
        ordering = ['vehicle_number']

    def __str__(self):
        return f"{self.vehicle_number} - {self.vehicle_type}"


class FleetKilometerEntry(models.Model):

    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('CLOSED', 'Closed'),
    ]

    # ---------------------------------------------------------
    # VEHICLE
    # ---------------------------------------------------------

    fleet = models.ForeignKey(
        Fleet,
        on_delete=models.PROTECT,
        related_name='kilometer_entries'
    )

    # ---------------------------------------------------------
    # DATE
    # Automatically assigned when the record is created
    # ---------------------------------------------------------

    date = models.DateField(
        default=timezone.localdate,
        editable=False
    )

    # ---------------------------------------------------------
    # CHECK-IN
    # ---------------------------------------------------------

    check_in_time = models.DateTimeField(
        null=True,
        blank=True
    )

    opening_km = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    # ---------------------------------------------------------
    # CHECK-OUT
    # ---------------------------------------------------------

    check_out_time = models.DateTimeField(
        null=True,
        blank=True
    )

    closing_km = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    # ---------------------------------------------------------
    # STATUS
    # ---------------------------------------------------------

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='OPEN'
    )

    # ---------------------------------------------------------
    # REMARKS
    # ---------------------------------------------------------

    remarks = models.TextField(
        blank=True,
        null=True
    )

    # ---------------------------------------------------------
    # AUDIT
    # ---------------------------------------------------------

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    # ---------------------------------------------------------
    # TOTAL KM
    # Calculated property - NOT stored in database
    # ---------------------------------------------------------

    @property
    def total_km(self):

        if (
            self.opening_km is not None
            and self.closing_km is not None
        ):
            return self.closing_km - self.opening_km

        return 0

    # ---------------------------------------------------------
    # DISPLAY
    # ---------------------------------------------------------

    def __str__(self):

        return (
            f"{self.fleet.vehicle_number} - "
            f"{self.date} - "
            f"{self.status}"
        )

    # ---------------------------------------------------------
    # DATABASE CONSTRAINTS
    # ---------------------------------------------------------

    class Meta:

        verbose_name = "Fleet Kilometer Entry"
        verbose_name_plural = "Fleet Kilometer Entries"
        ordering = ['-date', '-id']


class CustomUser(AbstractUser):
    """Custom User Model extending AbstractUser"""

    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]

    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Supervisor', 'Supervisor'),
        ('Co-ordinator', 'Co-ordinator'),
        ('Executive', 'Executive'),
        ('Branch Manager', 'Branch Manager'),
        ('Customer', 'Customer'),
        ('API_user','API USER'),
        ('Driver', 'Driver'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    USERTYPE_CHOICES = [
        ('Internal', 'Internal'),
        ('External', 'External'),
    ]


    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    phone_number = models.CharField(max_length=15)
    usertype = models.CharField(
        max_length=10,
        choices=USERTYPE_CHOICES,
        default='Internal'
    )

    company_name = models.ForeignKey(
        'CustomerMaster',
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
 
    company = models.ForeignKey(
        'main.Company',
        on_delete=models.PROTECT,
        related_name='users',
        null=True,
        blank=True
    )
    branch = models.ForeignKey(
        'Branch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    user_status = models.CharField(
        max_length=8,
        choices=STATUS_CHOICES,
        default='Active'
    )

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    def save(self, *args, **kwargs):
        # Set default password for new users
        if not self.pk and not self.password:
            self.password = make_password('admin@2025')
        super().save(*args, **kwargs)

    def __str__(self):
        return self.username


class VendorMaster(models.Model):
    """Vendor Master for managing vendor information"""

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    vendor_code = models.CharField(max_length=20, unique=True, editable=False)
    vendor_name = models.CharField(max_length=255)
    billing_address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")

    # Tax Information
    gstn = models.CharField(max_length=20, blank=True, null=True)
    pan = models.CharField(max_length=20, blank=True, null=True)

    short_intro = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    active_till = models.DateField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Active")

    class Meta:
        verbose_name = "Vendor"
        verbose_name_plural = "Vendors"
        ordering = ['vendor_name']

    def save(self, *args, **kwargs):
        if not self.vendor_code:
            self.vendor_code = self._generate_vendor_code()
        super().save(*args, **kwargs)

    def _generate_vendor_code(self):
        """Generate unique vendor code"""
        last_vendor = VendorMaster.objects.order_by('-id').first()
        if last_vendor and last_vendor.vendor_code[-3:].isdigit():
            last_number = int(last_vendor.vendor_code[-3:])
            new_number = last_number + 1
        else:
            new_number = 1
        return f"VND-{new_number:03d}"

    def __str__(self):
        return f"{self.vendor_name} ({self.vendor_code})"


from django.db import models
from django.db.models import Sum, Q
from django.utils import timezone


class Shipment(models.Model):
    """Main shipment model for managing logistics consignments."""

    # --------------------------------------------------
    # COMPANY
    # --------------------------------------------------

    user_company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="shipments",
        null=True,
        blank=True
    )

    # --------------------------------------------------
    # BASIC SHIPMENT INFORMATION
    # --------------------------------------------------

    consignment_no = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        help_text="Auto-generated consignment number"
    )

    date = models.DateField(default=timezone.now)

    freight = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # Dynamic dropdown: SHIPMENT_TYPE
    shipment_type = models.CharField(max_length=15)

    # Dynamic dropdown: SHIPMENT_MODE
    shipment_mode = models.CharField(max_length=15)

    # Dynamic dropdown: PAYMENT_MODE
    payment_mode = models.CharField(max_length=10)

    # --------------------------------------------------
    # LOCATION DETAILS
    # --------------------------------------------------

    origin = models.CharField(max_length=100)
    origin_pin = models.CharField(max_length=6)

    destination = models.CharField(max_length=100)
    destination_pin = models.CharField(max_length=6)

    # --------------------------------------------------
    # VEHICLE AND VENDOR INFORMATION
    # --------------------------------------------------

    vehicle_no = models.CharField(
        max_length=50,
        null=True,
        blank=True
    )

    driver_details = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    # Dynamic dropdown: VEHICLE_TYPE
    vehicle_type = models.CharField(max_length=30)

    vendor = models.ForeignKey(
        VendorMaster,
        on_delete=models.CASCADE,
        related_name="shipments",
        null=True,
        blank=True
    )

    billto_customer = models.ForeignKey(
        CustomerMaster,
        on_delete=models.CASCADE,
        to_field="customer_id",
        db_column="billto_customer",
        related_name="shipments",
        null=True,
        blank=True
    )

    # --------------------------------------------------
    # CONSIGNOR DETAILS
    # --------------------------------------------------

    consignor_name = models.CharField(max_length=100)

    consignor_address = models.TextField()

    consignor_gst = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    # NEW: Consignor Contact Person Name
    consignor_contact_person = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Consignor Contact Person Name"
    )

    # Consignor Contact Number
    consignor_contact = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name="Consignor Contact Number"
    )

    # --------------------------------------------------
    # CONSIGNEE DETAILS
    # --------------------------------------------------

    consignee_name = models.CharField(max_length=100)

    consignee_address = models.TextField()

    consignee_gst = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    # NEW: Consignee Contact Person Name
    consignee_contact_person = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Consignee Contact Person Name"
    )

    # Consignee Contact Number
    consignee_contact = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name="Consignee Contact Number"
    )

    # --------------------------------------------------
    # REFERENCE NUMBERS
    # --------------------------------------------------

    invoice_ref_number = models.CharField(max_length=500)

    so_number = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    ro_number = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    boe_num = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    ewaybill_number = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    additional_ref_number = models.CharField(
        max_length=500,
        blank=True,
        null=True
    )

    # --------------------------------------------------
    # CARGO DETAILS
    # --------------------------------------------------

    value = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    # Manual entry only - never auto-calculated.
    total_quantity = models.IntegerField(
        default=0,
        help_text="Manual entry only - total quantity (NOT auto-calculated)",
        verbose_name="Total Quantity"
    )

    # Automatically calculated fields.
    no_article = models.IntegerField(
        default=0,
        help_text="Auto-calculated - sum of all box counts from content items"
    )

    actual_weight = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.0,
        help_text="Auto-calculated - sum of all weights from content items"
    )

    charged_weight = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.0,
        help_text="Auto-calculated - same as actual weight"
    )

    # Dynamic dropdown: PACKAGE_TYPE
    pack_type = models.CharField(
        max_length=50,
        null=True,
        blank=True
    )

    # --------------------------------------------------
    # DIMENSION DETAILS
    # --------------------------------------------------

    length_ft = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00
    )

    width_ft = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00
    )

    height = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00
    )

    total_dfc = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00
    )

    # --------------------------------------------------
    # STATUS AND TRACKING
    # --------------------------------------------------

    # Dynamic dropdown: SHIPMENT_STATUS
    status = models.CharField(max_length=30)

    pickedup_date = models.DateField(
        default=timezone.now,
        null=True,
        blank=True
    )

    estimated_delivery_date = models.DateField(
        null=True,
        blank=True
    )

    delivery_date = models.DateField(
        blank=True,
        null=True
    )

    # --------------------------------------------------
    # TIMESTAMPS
    # --------------------------------------------------

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    # --------------------------------------------------
    # PROOF OF DELIVERY
    # --------------------------------------------------

    pod_scan = models.FileField(
        upload_to='pod_scans/',
        blank=True,
        null=True
    )

    pod_link = models.URLField(
        blank=True,
        null=True
    )

    # --------------------------------------------------
    # APPOINTMENT DELIVERY
    # --------------------------------------------------

    appointment_delivery = models.BooleanField(default=False)

    appointment_date = models.DateField(
        blank=True,
        null=True
    )

    # --------------------------------------------------
    # ADDITIONAL INFORMATION
    # --------------------------------------------------

    remark = models.TextField(
        blank=True,
        null=True
    )

    # --------------------------------------------------
    # META
    # --------------------------------------------------

    class Meta:
        verbose_name = "Shipment"
        verbose_name_plural = "Shipments"
        ordering = ['-date', '-id']

    def __str__(self):
        return (
            f"{self.consignment_no} - "
            f"{self.origin} to {self.destination}"
        )

    # --------------------------------------------------
    # DYNAMIC DROPDOWN HELPER
    # --------------------------------------------------

    @classmethod
    def get_dropdown_choices(cls, category, company=None):
        """
        Fetch active global and company-specific dropdowns.
        Company-specific records override global records
        when their codes match.
        """

        from main.models import DropdownMaster

        options = DropdownMaster.objects.filter(
            Q(user_company=company) |
            Q(user_company__isnull=True),
            category=category,
            is_active=True
        ).order_by(
            'sort_order',
            'name',
            'id'
        )

        result = {}

        for item in options:
            code = str(item.code).strip()

            if (
                code not in result or
                item.user_company_id == getattr(company, 'id', None)
            ):
                result[code] = item.name

        return [('', 'Select')] + list(result.items())

    # --------------------------------------------------
    # SAVE METHOD
    # --------------------------------------------------

    def save(self, *args, **kwargs):
        """
        1. Generates consignment number for new shipments.
        2. Calculates total_dfc if not provided.
        3. Preserves manual total_quantity.
        """

        if not self.pk and not self.consignment_no:
            self.consignment_no = self._generate_consignment_number()

        if not self.total_dfc:
            self.total_dfc = (
                self.width_ft *
                self.length_ft *
                self.height
            )

        # total_quantity is manually maintained.
        super().save(*args, **kwargs)

    # --------------------------------------------------
    # CONSIGNMENT NUMBER GENERATION
    # --------------------------------------------------

    def _generate_consignment_number(self):
        """
        Format: YYYY0000001
        YYYY = Current year
        0000001 = Seven-digit sequential number
        """

        current_year = timezone.now().year
        year_prefix = str(current_year)

        existing_shipments = Shipment.objects.filter(
            consignment_no__startswith=year_prefix,
            consignment_no__regex=(
                r'^' + year_prefix + r'\d{7}$'
            )
        ).values_list(
            'consignment_no',
            flat=True
        )

        if existing_shipments:
            numeric_parts = []

            for consignment_no in existing_shipments:
                numeric_part = consignment_no[4:]

                if numeric_part.isdigit() and len(numeric_part) == 7:
                    numeric_parts.append(int(numeric_part))

            if numeric_parts:
                last_number = max(numeric_parts)
                new_number = last_number + 1

                if new_number > 9999999:
                    new_number = 1
            else:
                new_number = 1
        else:
            new_number = 1

        consignment_number = (
            f"{year_prefix}{new_number:07d}"
        )

        # Check uniqueness.
        while Shipment.objects.filter(
            consignment_no=consignment_number
        ).exists():

            new_number += 1

            if new_number > 9999999:
                new_number = 1

            consignment_number = (
                f"{year_prefix}{new_number:07d}"
            )

        return consignment_number

    # --------------------------------------------------
    # AUTOMATIC CALCULATIONS
    # --------------------------------------------------

    def update_calculated_fields(self):
        """
        Recalculate:
        - no_article
        - actual_weight
        - charged_weight

        total_quantity is NEVER auto-calculated.
        """

        contents = self.boxes.all()

        if contents.exists():

            aggregated_data = contents.aggregate(
                total_weight=Sum('box_weight'),
                total_boxes=Sum('count_of_box')
            )

            self.actual_weight = (
                aggregated_data['total_weight'] or 0
            )

            self.charged_weight = self.actual_weight

            self.no_article = (
                aggregated_data['total_boxes'] or 0
            )

        else:
            self.actual_weight = 0
            self.charged_weight = 0
            self.no_article = 0

        # Save only calculated fields.
        self.save(
            update_fields=[
                'actual_weight',
                'charged_weight',
                'no_article'
            ]
        )

        print(
            f"Updated shipment {self.id}: "
            f"articles={self.no_article}, "
            f"weight={self.actual_weight}, "
            f"total_quantity={self.total_quantity} (manual)"
        )

    def update_calculated_fields_preserve_manual(
        self,
        preserve_total_quantity=None
    ):
        """
        Recalculate automatic fields while preserving
        manually entered total_quantity.
        """

        if preserve_total_quantity is not None:
            manual_total_quantity = preserve_total_quantity
        else:
            manual_total_quantity = self.total_quantity

        self.update_calculated_fields()

        if self.total_quantity != manual_total_quantity:

            self.total_quantity = manual_total_quantity

            self.save(update_fields=['total_quantity'])

            print(
                f"Restored manual total_quantity to: "
                f"{self.total_quantity}"
            )

    # --------------------------------------------------
    # TOTAL VOLUME
    # --------------------------------------------------

    @property
    def total_volume(self):
        """Calculate total volume from all content items."""

        contents = self.boxes.all()

        if contents.exists():
            total = 0

            for content in contents:
                item_volume = content.volume_per_box or 0

                total += (
                    item_volume *
                    content.count_of_box
                )

            return round(total, 2)

        return 0.00

    # --------------------------------------------------
    # MANUAL QUANTITY HELPERS
    # --------------------------------------------------

    @property
    def is_total_quantity_manual(self):
        return True

    def get_content_items_count(self):
        return self.boxes.count()


class Content(models.Model):
    """Content/Package details within a shipment"""

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name='boxes',
        help_text="Parent shipment for this content item"
    )
    batch_id = models.CharField(
        max_length=60,
        unique=True,
        editable=False,
        help_text="Auto-generated batch ID"
    )
    count_of_box = models.PositiveIntegerField(default=1)
    box_weight = models.DecimalField(max_digits=10, decimal_places=2)
    box_height = models.DecimalField(max_digits=8, decimal_places=2)
    box_length = models.DecimalField(max_digits=8, decimal_places=2)
    box_width = models.DecimalField(max_digits=8, decimal_places=2)

    # Timestamps
    # created_at = models.DateTimeField(auto_now_add=True)
    # updated_at = models.DateTimeField(auto_now=True)

    created_at = models.DateTimeField(default=timezone.now)  # Changed from auto_now_add=True
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Content Item"
        verbose_name_plural = "Content Items"
        ordering = ['batch_id']

    @property
    def volume_per_box(self):
        """Calculate volume per individual box in CFT"""
        if all([self.box_length, self.box_width, self.box_height]):
            # Convert from cm³ to CFT (1 CFT = 28316.8 cm³)
            # Convert all to Decimal to avoid mixing types
            from decimal import Decimal

            volume_cm3 = self.box_length * self.box_width * self.box_height
            cft_conversion = Decimal('28316.8')  # Convert to Decimal
            volume_cft = volume_cm3 / cft_conversion
            return float(volume_cft.quantize(Decimal('0.01')))  # Return as float with 2 decimal places
        return 0.0

    @property
    def total_volumetric(self):
        """Calculate total volumetric weight (cm³) for all boxes"""
        if all([self.box_length, self.box_width, self.box_height]):
            volume_per_box = self.box_length * self.box_width * self.box_height
            total_volume = volume_per_box * self.count_of_box
            return float(total_volume)  # Convert to float for consistency
        return 0.0

    def save(self, *args, **kwargs):
        # Generate batch_id if not exists
        if not self.batch_id and self.shipment:
            self.batch_id = self._generate_batch_id()

        super().save(*args, **kwargs)

        # Update parent shipment totals after save
        if hasattr(self.shipment, 'update_calculated_fields'):
            self.shipment.update_calculated_fields()

    def _generate_batch_id(self):
        """Generate unique batch ID for this content item"""
        existing_count = Content.objects.filter(shipment=self.shipment).count()
        line_number = existing_count + 1
        return f"{self.shipment.consignment_no}-{line_number:02d}"

    def delete(self, *args, **kwargs):
        shipment = self.shipment
        super().delete(*args, **kwargs)
        # Update parent shipment totals after delete
        if hasattr(shipment, 'update_calculated_fields'):
            shipment.update_calculated_fields()

    def __str__(self):
        return f"{self.batch_id} - {self.count_of_box} boxes"


class Manifest(models.Model):
    """Manifest for grouping shipments"""

    manifest_id = models.CharField(
        max_length=100,
        unique=True,
        editable=False,
        help_text="Auto-generated manifest ID"
    )
    shipments = models.ManyToManyField(
        Shipment,
        related_name='manifests',
        help_text="Shipments included in this manifest"
    )

    # Summary fields
    total_articles = models.IntegerField(default=0)
    total_freight = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Financial details
    base_freight = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    additional_freight = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    balance_freight = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Vendor and route information
    vendor_name = models.ForeignKey(
        VendorMaster,
        on_delete=models.CASCADE,
        to_field="vendor_code",
        db_column="vendor_name",
        related_name="manifests",
        null=True,
        blank=True,
    )

    origin_branch = models.CharField(max_length=100, null=True, blank=True)
    destination_branch = models.CharField(max_length=100, null=True, blank=True)
    vehicle_no = models.CharField(max_length=50, null=True, blank=True)
    driver_name = models.CharField(max_length=100, blank=True)
    driver_contact = models.CharField(max_length=20, blank=True)

    document = models.FileField(
        upload_to='manifest_documents/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # created_at = models.DateTimeField(default=timezone.now)  # Changed from auto_now_add=True

    class Meta:
        verbose_name = "Manifest"
        verbose_name_plural = "Manifests"
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.manifest_id:
            self.manifest_id = self._generate_manifest_id()
        super().save(*args, **kwargs)

    def _generate_manifest_id(self):
        """Generate unique manifest ID with format: MF-YYNNN"""
        year_prefix = str(timezone.now().year)[2:]
        last_manifest = Manifest.objects.filter(
            manifest_id__startswith=f"MF-{year_prefix}"
        ).order_by('-id').first()

        if last_manifest and last_manifest.manifest_id[-3:].isdigit():
            last_number = int(last_manifest.manifest_id[-3:])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"MF-{year_prefix}{new_number:03d}"

    def calculate_totals(self):
        """Calculate total freight and balance"""
        self.total_freight = self.base_freight + self.additional_freight
        self.balance_freight = self.total_freight - self.advance_amount

        # Calculate total articles from selected shipments
        if self.pk:  # Only if manifest exists
            self.total_articles = sum(
                shipment.no_article for shipment in self.shipments.all()
            )

    def __str__(self):
        return f"{self.manifest_id} - {self.vendor_name}"


class TripOutToVendor(models.Model):
    """Trip management for vendor assignments"""

    STATUS_CHOICES = [
        ('In-Progress', 'In-Progress'),
        ('Cancelled', 'Cancelled'),
        ('Closed', 'Closed'),
        ('Hold', 'Hold'),
        ('Payment Received', 'Payment Received'),
    ]

    trip_id = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        help_text="Auto-generated trip ID"
    )
    vendor = models.ForeignKey(
        VendorMaster,
        on_delete=models.CASCADE,
        related_name="trips"
    )

    # Vehicle and route information
    vehicle_type = models.CharField(max_length=50)
    vehicle_capacity = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        help_text="Capacity in MT"
    )
    from_location = models.CharField(max_length=255)
    destination = models.CharField(max_length=255)
    kilometer = models.DecimalField(max_digits=10, decimal_places=2)

    # Financial details
    trip_charge = models.DecimalField(max_digits=12, decimal_places=2)
    additional_charge = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    total_bill_amount = models.DecimalField(max_digits=12, decimal_places=2)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="In-Progress"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Trip to Vendor"
        verbose_name_plural = "Trips to Vendors"
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.trip_id:
            self.trip_id = self._generate_trip_id()

        # Auto-calculate total bill amount
        if not self.total_bill_amount:
            self.total_bill_amount = self.trip_charge + self.additional_charge

        super().save(*args, **kwargs)

    def _generate_trip_id(self):
        """Generate unique trip ID with format: TRP-YYNNN"""
        last_trip = TripOutToVendor.objects.order_by('-id').first()
        if last_trip and last_trip.trip_id[-3:].isdigit():
            last_number = int(last_trip.trip_id[-3:])
            new_number = last_number + 1
        else:
            new_number = 1
        year_prefix = str(timezone.now().year)[2:]
        return f"TRP-{year_prefix}{new_number:03d}"

    def __str__(self):
        return f"{self.trip_id} - {self.vendor.vendor_name}"


class ShipmentStatusHistory(models.Model):

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="status_history"
    )

    status = models.CharField(max_length=50)
    location = models.CharField(max_length=100, null=True, blank=True)
    remark = models.TextField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.shipment.consignment_no} - {self.status}"


class Notification(models.Model):

    NOTIFICATION_TYPES = [
        ('INFO', 'Info'),
        ('SUCCESS', 'Success'),
        ('WARNING', 'Warning'),
        ('ERROR', 'Error'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    title = models.CharField(
        max_length=200
    )

    message = models.TextField()

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        default='INFO'
    )

    reference_type = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    reference_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    is_read = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        ordering = ['-created_at']

        indexes = [
            models.Index(
                fields=['recipient', 'is_read']
            ),
            models.Index(
                fields=['created_at']
            ),
        ]

    def __str__(self):

        return f"{self.title} - {self.recipient}"


class EmployeeSalaryProfile(models.Model):

    # =====================================================
    # EMPLOYEE
    # =====================================================

    employee = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='salary_profile'
    )

    employee_code = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True
    )


    # =====================================================
    # EMPLOYMENT DETAILS
    # =====================================================

    department = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    designation = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    joining_date = models.DateField(
        blank=True,
        null=True
    )

    employment_type = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    is_active = models.BooleanField(
        default=True
    )


    # =====================================================
    # ADDRESS DETAILS
    # =====================================================

    current_address = models.TextField(
        blank=True,
        null=True
    )

    current_city = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    current_state = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    current_pincode = models.CharField(
        max_length=10,
        blank=True,
        null=True
    )

    permanent_address = models.TextField(
        blank=True,
        null=True
    )

    permanent_city = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    permanent_state = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    permanent_pincode = models.CharField(
        max_length=10,
        blank=True,
        null=True
    )


    # =====================================================
    # IDENTITY / TAX DETAILS
    # =====================================================

    pan_number = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    aadhaar_number = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    uan_number = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    pf_number = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    esi_number = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )


    # =====================================================
    # BANK DETAILS
    # =====================================================

    bank_name = models.CharField(
        max_length=150,
        blank=True,
        null=True
    )

    account_holder_name = models.CharField(
        max_length=150,
        blank=True,
        null=True
    )

    account_number = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    ifsc_code = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    bank_branch = models.CharField(
        max_length=150,
        blank=True,
        null=True
    )


    # =====================================================
    # SALARY DETAILS
    # =====================================================

    basic_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    hra = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    allowances = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    deductions = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )


    # =====================================================
    # SALARY STATUTORY SETTINGS
    # =====================================================

    pf_applicable = models.BooleanField(
        default=False
    )

    esi_applicable = models.BooleanField(
        default=False
    )

    professional_tax_applicable = models.BooleanField(
        default=False
    )


    # =====================================================
    # AUDIT
    # =====================================================

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )


    # =====================================================
    # DISPLAY
    # =====================================================

    def __str__(self):
        return f"{self.employee_code or 'Employee'} - {self.employee}"


    # =====================================================
    # CALCULATED SALARY
    # =====================================================

    @property
    def gross_salary(self):

        return (
            self.basic_salary +
            self.hra +
            self.allowances
        )


    @property
    def net_salary(self):

        return (
            self.gross_salary -
            self.deductions
        )


class EmployeeSalary(models.Model):

    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Posted', 'Posted'),
        ('Paid', 'Paid'),
        ('Cancelled', 'Cancelled'),
    ]

    # ============================================================
    # SALARY PAYMENT ID
    # ============================================================

    payment_id = models.CharField(
        max_length=30,
        unique=True,
        editable=False,
        blank=True
    )

    # ============================================================
    # EMPLOYEE
    # ============================================================

    employee = models.ForeignKey(
        EmployeeSalaryProfile,
        on_delete=models.PROTECT,
        related_name='salary_records'
    )

    # ============================================================
    # SALARY MONTH
    # ============================================================

    salary_month = models.DateField()

    # ============================================================
    # SALARY DETAILS
    # ============================================================

    basic_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    total_allowance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    gross_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    total_deduction = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    net_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    # ============================================================
    # CLAIM & ADVANCE ADJUSTMENT
    # ============================================================

    claim_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    advance_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    reimbursement_adjustment = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    manual_deduction = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    # ============================================================
    # FINAL NET PAY
    # ============================================================

    final_net_pay = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    # ============================================================
    # STATUS
    # ============================================================

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Draft'
    )

    # ============================================================
    # REMARK
    # ============================================================

    hr_remark = models.CharField(max_length=50, null=True, blank=True)


    # ============================================================
    # POSTING INFORMATION
    # ============================================================

    posted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # ============================================================
    # CREATED
    # ============================================================

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    # ============================================================
    # SAVE
    # ============================================================

    def save(self, *args, **kwargs):

        if not self.payment_id:

            last_payment = EmployeeSalary.objects.order_by(
                '-id'
            ).first()

            if last_payment and last_payment.payment_id:

                try:
                    last_number = int(
                        last_payment.payment_id.replace(
                            'ESP-',
                            ''
                        )
                    )

                except ValueError:
                    last_number = 0

            else:
                last_number = 0

            self.payment_id = (
                f"ESP-{last_number + 1:05d}"
            )

        super().save(*args, **kwargs)

    # ============================================================
    # META
    # ============================================================

    class Meta:

        ordering = [
            '-salary_month',
            '-id'
        ]

        constraints = [

            models.UniqueConstraint(
                fields=[
                    'employee',
                    'salary_month'
                ],
                name='unique_employee_salary_month'
            )

        ]

    # ============================================================
    # STRING
    # ============================================================

    def __str__(self):

        return (
            f"{self.payment_id} - "
            f"{self.employee} - "
            f"{self.salary_month.strftime('%b-%Y')}"
        )


class EmployeeTransaction(models.Model):

    TRANSACTION_TYPE_CHOICES = [
        ('ADVANCE', 'Advance'),
        ('CLAIM', 'Claim'),
        # Future:
        # ('SALARY', 'Salary'),
        # ('ADJUSTMENT', 'Adjustment'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    ]

    employee = models.ForeignKey(
        EmployeeSalaryProfile,
        on_delete=models.PROTECT,
        related_name='transactions'
    )

    transaction_type = models.CharField(
        max_length=20,
        choices=TRANSACTION_TYPE_CHOICES
    )

    transaction_date = models.DateField()

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    reference_number = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    applied_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='employee_transactions_created'
    )

    approved_by = models.ForeignKey(
        CustomUser,
        on_delete=models.PROTECT,
        related_name='employee_transactions_approved',
        blank=True,
        null=True
    )

    approved_at = models.DateTimeField(
        blank=True,
        null=True
    )

    rejection_reason = models.TextField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['-transaction_date', '-created_at']

    def __str__(self):
        return (
            f"{self.employee} - "
            f"{self.transaction_type} - "
            f"{self.amount}"
        )


class EmployeeReimbursement(models.Model):

    TYPE_CHOICES = [
        ('ADVANCE', 'Advance'),
        ('CLAIM', 'Claim'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending for Approval'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('Settled', 'Settled'),
    ]

    CATEGORY_CHOICES = [
        ('TRAVEL', 'Travel'),
        ('FOOD', 'Food'),
        ('FUEL', 'Fuel'),
        ('ACCOMMODATION', 'Accommodation'),
        ('OFFICE', 'Office Expense'),
        ('COMMUNICATION', 'Communication'),
        ('MEDICAL', 'Medical'),
        ('LOCAL_CONVEYANCE', 'Local Conveyance'),
        ('OTHER', 'Other'),
        ('SALARY_ADVANCE', 'Salary Advance'),
    ]

    request_id = models.CharField(
        max_length=30,
        unique=True,
        editable=False
    )

    employee = models.ForeignKey(
        'CustomUser',
        on_delete=models.PROTECT,
        related_name='reimbursement_requests'
    )

    request_type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    description = models.TextField()

    document_file = models.FileField(
        upload_to='employee_reimbursements/%Y/%m/',
        blank=True,
        null=True
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    # =========================================================
    # DATE & TIME TRACKING
    # =========================================================

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    approved_at = models.DateTimeField(
        blank=True,
        null=True
    )

    rejected_at = models.DateTimeField(
        blank=True,
        null=True
    )

    settled_at = models.DateTimeField(
        blank=True,
        null=True
    )

    # =========================================================
    # USER TRACKING
    # =========================================================

    approved_by = models.ForeignKey(
        'CustomUser',
        on_delete=models.PROTECT,
        related_name='reimbursements_approved',
        blank=True,
        null=True
    )

    rejected_by = models.ForeignKey(
        'CustomUser',
        on_delete=models.PROTECT,
        related_name='reimbursements_rejected',
        blank=True,
        null=True
    )

    # =========================================================
    # REMARKS
    # =========================================================

    remarks = models.TextField(
        blank=True,
        null=True
    )

    class Meta:

        ordering = ['-created_at']

        verbose_name = 'Employee Reimbursement'

        verbose_name_plural = 'Employee Reimbursements'

        indexes = [

            models.Index(
                fields=['request_id']
            ),

            models.Index(
                fields=['employee']
            ),

            models.Index(
                fields=['status']
            ),

            models.Index(
                fields=['request_type']
            ),

            models.Index(
                fields=['created_at']
            ),

        ]

    def save(self, *args, **kwargs):

        if not self.request_id:

            last_request = (
                EmployeeReimbursement.objects
                .order_by('-id')
                .first()
            )

            if (
                last_request
                and last_request.request_id
            ):

                try:

                    last_number = int(
                        last_request.request_id.replace(
                            'REQ-',
                            ''
                        )
                    )

                except ValueError:

                    last_number = 0

            else:

                last_number = 0

            self.request_id = (
                f"REQ-{last_number + 1:05d}"
            )

        super().save(
            *args,
            **kwargs
        )

    @property
    def signed_amount(self):

        """
        Advance = negative
        Claim   = positive
        """

        if self.request_type == 'ADVANCE':

            return -self.amount

        return self.amount

    def __str__(self):

        return (
            f"{self.request_id} - {self.employee}"
        )


class VendorPayable(models.Model):

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PARTIALLY_PAID', 'Partially Paid'),
        ('PAID', 'Paid'),
        ('CANCELLED', 'Cancelled'),
    ]

    payment_id = models.CharField(
        max_length=30,
        unique=True,
        editable=False
    )

    manifest = models.OneToOneField(
        'Manifest',
        on_delete=models.PROTECT,
        related_name='vendor_payable'
    )

    vendor = models.ForeignKey(
        'VendorMaster',
        on_delete=models.PROTECT,
        related_name='payables'
    )

    payment_date = models.DateField(
        default=timezone.now
    )

    # Total amount payable to vendor
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = 'Vendor Payable'
        verbose_name_plural = 'Vendor Payables'
        ordering = ['-payment_date', '-id']

        indexes = [
            models.Index(fields=['payment_id']),
            models.Index(fields=['vendor']),
            models.Index(fields=['status']),
            models.Index(fields=['payment_date']),
        ]

    @property
    def amount_paid(self):
        """
        Total amount actually paid against this vendor payable.

        PaymentTransaction is the central payment ledger.
        Only completed vendor payments are included.
        """

        total = self.payment_transactions.filter(
            payment_type='VENDOR_PAYMENT',
            status='COMPLETED'
        ).aggregate(
            total=Sum('amount')
        )['total']

        return total or 0

    @property
    def balance(self):
        """
        Outstanding amount.
        """

        balance = self.amount - self.amount_paid

        return max(balance, 0)

    def update_status(self):
        """
        Automatically update payable status
        based on completed payments.
        """

        paid = self.amount_paid

        if paid <= 0:
            new_status = 'PENDING'

        elif paid < self.amount:
            new_status = 'PARTIALLY_PAID'

        else:
            new_status = 'PAID'

        if self.status != new_status:
            self.status = new_status
            self.save(
                update_fields=[
                    'status',
                    'updated_at'
                ]
            )

    def save(self, *args, **kwargs):

        if not self.payment_id:

            last_payment = (
                VendorPayable.objects
                .order_by('-id')
                .first()
            )

            if (
                last_payment
                and last_payment.payment_id
            ):

                try:
                    last_number = int(
                        last_payment.payment_id.replace(
                            'VP-',
                            ''
                        )
                    )

                except ValueError:
                    last_number = 0

            else:
                last_number = 0

            self.payment_id = (
                f"VP-{last_number + 1:05d}"
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.payment_id} - "
            f"{self.vendor.vendor_name}"
        )


class PaymentTransaction(models.Model):

    PAYMENT_TYPE_CHOICES = [
        ('SALARY', 'Salary Payment'),
        ('EMPLOYEE_ADVANCE', 'Employee Advance'),
        ('EMPLOYEE_CLAIM', 'Employee Claim / Reimbursement'),
        ('VENDOR_PAYMENT', 'Vendor Payment'),
        ('PETTY_CASH', 'Petty Cash'),
        ('EXPENSE', 'Expense Payment'),
        ('CUSTOMER_REFUND', 'Customer Refund'),
        ('OTHER', 'Other Payment'),
    ]

    PAYMENT_MODE_CHOICES = [
        ('CASH', 'Cash'),
        ('BANK_TRANSFER', 'Bank Transfer'),
        ('NEFT', 'NEFT'),
        ('RTGS', 'RTGS'),
        ('IMPS', 'IMPS'),
        ('UPI', 'UPI'),
        ('CHEQUE', 'Cheque'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('FAILED', 'Failed'),
    ]

    # ========================================================
    # TRANSACTION ID
    # ========================================================

    transaction_id = models.CharField(
        max_length=30,
        unique=True,
        editable=False
    )

    # ========================================================
    # PAYMENT TYPE
    # ========================================================

    payment_type = models.CharField(
        max_length=30,
        choices=PAYMENT_TYPE_CHOICES
    )

    # ========================================================
    # PAYMENT TO
    #
    # One field can point to:
    # EmployeeSalaryProfile
    # VendorMaster
    # ========================================================

    payment_to_content_type = models.ForeignKey(
        ContentType,
        on_delete=models.PROTECT,
        related_name='payment_transaction_recipients'
    )

    payment_to_object_id = models.PositiveBigIntegerField()

    payment_to = GenericForeignKey(
        'payment_to_content_type',
        'payment_to_object_id'
    )

    # ========================================================
    # PAYMENT DATE
    # ========================================================

    payment_date = models.DateField(
        default=timezone.now
    )

    # ========================================================
    # ACTUAL PAYMENT AMOUNT
    # ========================================================

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    # ========================================================
    # PAYMENT MODE
    # ========================================================

    payment_mode = models.CharField(
        max_length=30,
        choices=PAYMENT_MODE_CHOICES,
        default='BANK_TRANSFER'
    )

    # ========================================================
    # PAYMENT REFERENCE
    # ========================================================

    payment_ref_number = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    # ========================================================
    # SOURCE DOCUMENTS
    # ========================================================

    salary = models.ForeignKey(
        'EmployeeSalary',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='payment_transactions'
    )

    reimbursement = models.ForeignKey(
        'EmployeeReimbursement',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='payment_transactions'
    )

    payable = models.ForeignKey(
        'VendorPayable',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='payment_transactions'
    )

    # ========================================================
    # REMARKS
    # ========================================================

    remarks = models.TextField(
        blank=True,
        null=True
    )

    # ========================================================
    # STATUS
    # ========================================================

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='COMPLETED'
    )

    # ========================================================
    # CREATED BY
    # ========================================================

    created_by = models.ForeignKey(
        'CustomUser',
        on_delete=models.PROTECT,
        related_name='payment_transactions'
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = 'Payment Transaction'
        verbose_name_plural = 'Payment Transactions'
        ordering = ['-payment_date', '-id']

        indexes = [
            models.Index(
                fields=['transaction_id']
            ),
            models.Index(
                fields=['payment_type']
            ),
            models.Index(
                fields=['payment_date']
            ),
            models.Index(
                fields=['payment_mode']
            ),
            models.Index(
                fields=['status']
            ),
            models.Index(
                fields=[
                    'payment_to_content_type',
                    'payment_to_object_id'
                ]
            ),
        ]

    # ========================================================
    # SAVE
    # ========================================================

    def save(self, *args, **kwargs):

        if not self.transaction_id:

            last_transaction = (
                PaymentTransaction.objects
                .order_by('-id')
                .first()
            )

            if (
                last_transaction
                and last_transaction.transaction_id
            ):

                try:
                    last_number = int(
                        last_transaction.transaction_id.replace(
                            'PT-',
                            ''
                        )
                    )

                except ValueError:
                    last_number = 0

            else:
                last_number = 0

            self.transaction_id = (
                f"PT-{last_number + 1:06d}"
            )

        super().save(*args, **kwargs)

    # ========================================================
    # PAYMENT TO NAME
    # ========================================================

    @property
    def payment_to_name(self):

        recipient = self.payment_to

        if not recipient:
            return "—"

        # Employee
        if isinstance(
            recipient,
            EmployeeSalaryProfile
        ):

            employee = recipient.employee

            employee_name = (
                employee.get_full_name()
                or employee.username
            )

            if recipient.employee_code:
                return (
                    f"{recipient.employee_code} - "
                    f"{employee_name}"
                )

            return employee_name

        # Vendor
        if isinstance(
            recipient,
            VendorMaster
        ):

            return (
                f"{recipient.vendor_code} - "
                f"{recipient.vendor_name}"
            )

        return str(recipient)

    # ========================================================
    # PAYMENT TO TYPE
    # ========================================================

    @property
    def payment_to_type(self):

        recipient = self.payment_to

        if isinstance(
            recipient,
            EmployeeSalaryProfile
        ):
            return "Employee"

        if isinstance(
            recipient,
            VendorMaster
        ):
            return "Vendor"

        return "Other"

    def __str__(self):

        return (
            f"{self.transaction_id} - "
            f"{self.payment_to_name} - "
            f"{self.amount}"
        )


class EmployeeAdvanceRecovery(models.Model):
    advance = models.ForeignKey(
        'EmployeeReimbursement',
        on_delete=models.PROTECT,
        related_name='salary_recoveries',
    )

    salary = models.ForeignKey(
        'EmployeeSalary',
        on_delete=models.PROTECT,
        related_name='advance_recoveries',
    )

    amount_recovered = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    recovered_by = models.ForeignKey(
        'CustomUser',
        on_delete=models.PROTECT,
        related_name='advance_recoveries_recorded',
    )

    created_at = models.DateField(
        auto_now_add=True,
    )

    remarks = models.TextField(
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['advance', 'salary'],
                name='unique_advance_recovery_per_salary',
            ),
            models.CheckConstraint(
                condition=models.Q(amount_recovered__gt=0),
                name='advance_recovery_amount_positive',
            ),
        ]

    def clean(self):
        if self.advance_id and self.salary_id:
            if self.advance.request_type != 'ADVANCE':
                raise ValidationError(
                    'Only an advance can be recovered.'
                )

            if self.salary.employee_id is None:
                raise ValidationError(
                    'Salary employee is required.'
                )

    def __str__(self):
        return (
            f'{self.advance.request_id} - '
            f'{self.salary.payment_id} - '
            f'{self.amount_recovered}'
        )