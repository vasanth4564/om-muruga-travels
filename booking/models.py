# booking/models.py

from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager


# ─── Custom User Manager ────────────────────────────────────────────────────

class UserManager(BaseUserManager):
    def create_user(self, phone, name, email='', password=None):
        if not phone:
            raise ValueError('Phone number is required')
        user = self.model(phone=phone, name=name, email=email)
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, name, email='', password=None):
        user = self.create_user(phone, name, email)
        user.is_admin = True
        user.is_staff = True
        user.set_password(password)
        user.save(using=self._db)
        return user


# ─── Custom User Model ───────────────────────────────────────────────────────

class User(AbstractBaseUser):
    phone    = models.CharField(max_length=15, unique=True)
    name     = models.CharField(max_length=100)
    email    = models.EmailField(blank=True)
    is_admin = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = ['name']

    def __str__(self):
        return f"{self.name} ({self.phone})"

    def has_perm(self, perm, obj=None):
        return self.is_admin

    def has_module_perms(self, app_label):
        return self.is_admin


# ─── OTP Model ───────────────────────────────────────────────────────────────

class OTP(models.Model):
    phone      = models.CharField(max_length=15)
    otp_code   = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used    = models.BooleanField(default=False)

    def __str__(self):
        return f"OTP for {self.phone}: {self.otp_code}"


# ─── Car Category ────────────────────────────────────────────────────────────

class CarCategory(models.Model):
    SEAT_CHOICES = [('5', '5 Seater'), ('7', '7 Seater')]
    name         = models.CharField(max_length=50)
    seat_type    = models.CharField(max_length=5, choices=SEAT_CHOICES)
    description  = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} ({self.seat_type} Seater)"

    class Meta:
        verbose_name_plural = "Car Categories"


# ─── Car ─────────────────────────────────────────────────────────────────────

class Car(models.Model):
    category     = models.ForeignKey(CarCategory, on_delete=models.CASCADE, related_name='cars')
    name         = models.CharField(max_length=100)
    image        = models.ImageField(upload_to='cars/')
    price_per_day= models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    fuel_type    = models.CharField(max_length=30, blank=True)
    transmission = models.CharField(max_length=30, blank=True)
    description  = models.TextField(blank=True)
    is_available = models.BooleanField(default=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ─── Booking ─────────────────────────────────────────────────────────────────

class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending',  'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('taken',    'Taken'),
        ('returned', 'Returned'),
    ]
    BOOKING_TYPE_CHOICES = [
        ('self_driving', 'Self Driving'),
        ('rental',       'Rental'),
    ]

    user            = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings')
    car             = models.ForeignKey(Car, on_delete=models.CASCADE, related_name='bookings')
    booking_type    = models.CharField(max_length=20, choices=BOOKING_TYPE_CHOICES)

    # Passenger Info
    name            = models.CharField(max_length=100)
    phone           = models.CharField(max_length=15)
    alt_phone       = models.CharField(max_length=15, blank=True)
    email           = models.EmailField(blank=True)
    location        = models.CharField(max_length=200)

    # Dates
    from_date       = models.DateField()
    to_date         = models.DateField()

    # Documents
    aadhar_image    = models.ImageField(upload_to='documents/aadhar/')
    license_image   = models.ImageField(upload_to='documents/license/')

    # Status & Payment
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_done    = models.BooleanField(default=False)
    advance_amount  = models.DecimalField(max_digits=8, decimal_places=2, default=100.00)

    # Magic tokens for approve/reject via WhatsApp link
    approve_token   = models.CharField(max_length=64, blank=True, unique=True, null=True)
    reject_token    = models.CharField(max_length=64, blank=True, unique=True, null=True)

    # QR Code
    qr_token        = models.CharField(max_length=64, blank=True, null=True, unique=True)
    qr_code_image   = models.ImageField(upload_to='qrcodes/', blank=True, null=True)

    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Booking #{self.id} - {self.name} | {self.car.name}"

    class Meta:
        ordering = ['-created_at']