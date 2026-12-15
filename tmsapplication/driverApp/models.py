from django.db import models
from django.conf import settings
from main.models import Shipment, Fleet

class DriverProfile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="driver_profile"
    )

    employee_code = models.CharField(max_length=20, unique=True)

    license_number = models.CharField(max_length=50)

    license_expiry = models.DateField()

    aadhaar_number = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    emergency_contact_name = models.CharField(
        max_length=100,
        blank=True
    )

    emergency_contact_number = models.CharField(
        max_length=15,
        blank=True
    )

    current_vehicle = models.ForeignKey(
        Fleet,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    joining_date = models.DateField()

    is_available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.user.get_full_name()   

class DriverAttendance(models.Model):

    STATUS = [
        ("Present", "Present"),
        ("Absent", "Absent"),
        ("Leave", "Leave"),
    ]

    LEAVE_APPROVAL_STATUS = [
        ("None", "Not Requested"),
        ("Pending", "Pending Approval"),
        ("Approved", "Approved"),
        ("Rejected", "Rejected"),
    ]

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="driver_attendances",
    )

    attendance_date = models.DateField()

    check_in = models.DateTimeField(
        null=True,
        blank=True,
    )

    check_out = models.DateTimeField(
        null=True,
        blank=True,
    )

    checkin_latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )

    checkin_longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )

    checkout_latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )

    checkout_longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )

    selfie = models.ImageField(
        upload_to="attendance/",
        blank=True,
        null=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS,
        default="Present",
    )

    # Leave application fields
    leave_approval_status = models.CharField(
        max_length=20,
        choices=LEAVE_APPROVAL_STATUS,
        default="None",
    )

    leave_reason = models.TextField(
        blank=True,
    )

    leave_admin_remark = models.TextField(
        blank=True,
    )

    leave_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="driver_attendance_leave_reviews",
    )

    leave_reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    remark = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        unique_together = (
            "driver",
            "attendance_date",
        )
        ordering = ["-attendance_date"]

    def __str__(self):
        return f"{self.driver} - {self.attendance_date}"

class DriverExpense(models.Model):

    EXPENSE_TYPE = [
        ("Diesel", "Diesel"),
        ("Toll", "Toll"),
        ("Food", "Food"),
        ("Parking", "Parking"),
        ("Repair", "Repair"),
        ("Loading", "Loading"),
        ("Unloading", "Unloading"),

    ]

    STATUS = [
        ("Pending", "Pending"),
        ("Approved", "Approved"),
        ("Rejected", "Rejected"),
        ("Paid", "Paid"),
    ]

    expense_id = models.CharField(
        max_length=20,
        unique=True,
        editable=False
    )

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    expense_date = models.DateField()

    expense_type = models.CharField(
        max_length=30,
        choices=EXPENSE_TYPE
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    remarks = models.TextField(
        blank=True
    )

    bill = models.ImageField(
        upload_to="expense_bills/",
        blank=True,
        null=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS,
        default="Pending"
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_expenses"
    )

    approved_date = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def save(self, *args, **kwargs):

        if not self.expense_id:

            last_expense = DriverExpense.objects.order_by(
                '-id'
            ).first()

            if (
                last_expense
                and last_expense.expense_id
                and last_expense.expense_id[-5:].isdigit()
            ):

                last_number = int(
                    last_expense.expense_id[-5:]
                )

                new_number = last_number + 1

            else:

                new_number = 1

            self.expense_id = (
                f"EXP-{new_number:05d}"
            )

        super().save(*args, **kwargs)

    def __str__(self):

        return (
            f"{self.expense_id} - "
            f"{self.driver} - "
            f"₹{self.amount}"
        )    

class DriverNotification(models.Model):

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    title = models.CharField(max_length=200)

    message = models.TextField()

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

class DriverDocument(models.Model):

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    document_name = models.CharField(max_length=100)

    document = models.FileField(
        upload_to="driver_documents/"
    )

    expiry_date = models.DateField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)