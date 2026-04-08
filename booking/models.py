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
        ('cancelled', 'Cancelled'),
    ]
    BOOKING_TYPE_CHOICES = [
        ('self_driving', 'Self Driving'),
    ]

    user            = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings')
    car             = models.ForeignKey(Car, on_delete=models.CASCADE, related_name='bookings')
    booking_type    = models.CharField(max_length=20, choices=BOOKING_TYPE_CHOICES, default='self_driving')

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


# ─── Cab Booking ──────────────────────────────────────────────────────────────

class CabBooking(models.Model):
    STATUS_CHOICES = [
        ('pending',  'Pending'),
        ('approved', 'Approved'),
        ('verified', 'Verified by Driver'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    user            = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cab_bookings')
    
    # Passenger Info
    name            = models.CharField(max_length=100)
    phone           = models.CharField(max_length=15)
    alt_phone       = models.CharField(max_length=15, blank=True)
    email           = models.EmailField(blank=True)
    
    # Pickup Location (From)
    pickup_location = models.CharField(max_length=300, null=True, blank=True)
    pickup_lat      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)  # Latitude
    pickup_lng      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)  # Longitude
    pickup_map_url  = models.URLField(blank=True)  # Google Maps link
    
    # Dropoff Location (To)
    dropoff_location = models.CharField(max_length=300, null=True, blank=True)
    dropoff_lat      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)  # Latitude
    dropoff_lng      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)  # Longitude
    dropoff_map_url  = models.URLField(blank=True)  # Google Maps link
    
    # Travel Date
    travel_date     = models.DateField()
    
    # Distance & Fare Calculation (auto-calculated by API)
    distance_km     = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    fare_per_km     = models.DecimalField(max_digits=5, decimal_places=2, default=13.00)  # ₹13 per km
    total_fare      = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Status & Payment
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_done    = models.BooleanField(default=False)
    advance_amount  = models.DecimalField(max_digits=8, decimal_places=2, default=100.00)
    
    # Magic tokens for approve/reject via WhatsApp link
    approve_token   = models.CharField(max_length=64, blank=True, unique=True, null=True)
    reject_token    = models.CharField(max_length=64, blank=True, unique=True, null=True)
    
    # Booking verification code (12 digits sent to driver)
    booking_code    = models.CharField(max_length=12, blank=True, null=True, unique=True)
    
    # Verification tracking
    verified_at     = models.DateTimeField(null=True, blank=True)
    
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"CabBooking #{self.id} - {self.name} | {self.pickup_location} → {self.dropoff_location}"
    
    def calculate_fare(self):
        """Calculate fare based on distance"""
        if self.distance_km:
            self.total_fare = self.distance_km * self.fare_per_km
            return self.total_fare
        return None

    class Meta:
        ordering = ['-created_at']